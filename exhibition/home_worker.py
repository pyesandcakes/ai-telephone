"""Authenticated loopback inference worker for a Windows CUDA PC."""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import secrets
import threading
import warnings
import shutil
from pathlib import Path
from http.server import BaseHTTPRequestHandler
from PIL import Image
from app import DEFAULTS, settings_from
from .archive import atomic, write_json
from .server import BoundedServer
from .vision import ExhibitionModels

MAX_BODY=128*1024*1024


class HomeModels(ExhibitionModels):
    """Keep SD weights in host RAM, release CUDA before Qwen to bound 12-GB usage."""
    def __init__(self):self.pipe=None
    def generate(self,prompt,destination,settings,seed,log_path):
        import torch
        from diffusers import AutoPipelineForText2Image
        if not torch.cuda.is_available():raise RuntimeError('CUDA GPU is not available on the home worker')
        if self.pipe is None:
            self.pipe=AutoPipelineForText2Image.from_pretrained(settings['image_model'],revision=settings['revision'],torch_dtype=torch.float16,use_safetensors=True,variant='fp16')
            self.pipe.enable_attention_slicing()
        pipe=self.pipe.to('cuda')
        try:
            latents=pipe(prompt=prompt,num_inference_steps=settings['steps'],guidance_scale=0.0,width=512,height=512,generator=torch.Generator(device='cpu').manual_seed(seed),output_type='latent').images
            if not torch.isfinite(latents).all():raise ValueError('Image model produced non-finite latents')
            with torch.no_grad():pixels=pipe.vae.decode(latents/pipe.vae.config.scaling_factor,return_dict=False)[0]
            if not torch.isfinite(pixels).all():raise ValueError('Image decoder produced non-finite pixels')
            image=pipe.image_processor.postprocess(pixels,output_type='pil')[0].convert('RGB')
            Image.frombytes('RGB',image.size,image.tobytes()).save(destination,'PNG')
        finally:
            self.pipe.to('cpu')
            torch.cuda.empty_cache()


def worker_handler(adapter,work,key,metadata):
    lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def setup(self):super().setup();self.connection.settimeout(30)
        def log_message(self,*args):pass
        def send(self,code,raw,kind='application/json'):
            if not isinstance(raw,bytes):raw=json.dumps(raw).encode()
            self.send_response(code)
            self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-SHA256',hashlib.sha256(raw).hexdigest())
            self.end_headers();self.wfile.write(raw)
        def authorized(self):return secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+key)
        def do_GET(self):
            if not self.authorized():return self.send(401,{'error':'Unauthorized'})
            if self.path=='/health':return self.send(200,metadata)
            self.send(404,{'error':'Not found'})
        def do_POST(self):
            if not self.authorized():return self.send(401,{'error':'Unauthorized'})
            if self.path not in ('/generate','/describe'):return self.send(404,{'error':'Not found'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if self.headers.get('Transfer-Encoding') or not 0<length<=(16384 if self.path=='/generate' else MAX_BODY):raise ValueError('Invalid request size')
                request_id=self.headers.get('X-Request-ID','')
                if not re.fullmatch('[a-f0-9]{64}',request_id):raise ValueError('Invalid request ID')
                raw=self.rfile.read(length)
                if len(raw)!=length:raise ValueError('Incomplete request')
                fingerprint=hashlib.sha256(self.path.encode()+self.headers.get('X-Vision-Settings','').encode()+raw).hexdigest()
                with lock:
                    record_path=work/(request_id+'.json')
                    output=work/(request_id+'.result')
                    if record_path.is_file():
                        saved=json.loads(record_path.read_text())
                        if saved['fingerprint']!=fingerprint:raise ValueError('Request ID conflict')
                        result=output.read_bytes()
                        if hashlib.sha256(result).hexdigest()!=saved['sha256']:raise ValueError('Cached worker result is corrupt')
                        return self.send(200,result,saved['kind'])
                    if shutil.disk_usage(work).free < MAX_BODY+512*1024*1024:
                        raise OSError('Worker disk space is low; existing results retained')
                    if self.path=='/generate':
                        data=json.loads(raw)
                        prompt=data.get('prompt')
                        if not isinstance(prompt,str) or not 0<len(prompt)<=4000:raise ValueError('Invalid prompt')
                        settings=settings_from(data.get('settings',{}));seed=data.get('seed')
                        if isinstance(seed,bool) or not isinstance(seed,int) or not 0<=seed<2**31:raise ValueError('Invalid seed')
                        pending=work/(request_id+'.png')
                        adapter.generate(prompt,pending,settings,seed,work/'worker.log')
                        result=pending.read_bytes();pending.unlink(missing_ok=True);kind='image/png'
                    else:
                        data=json.loads(base64.b64decode(self.headers.get('X-Vision-Settings',''),validate=True))
                        settings=settings_from(data.get('settings',{}));seed=data.get('seed')
                        if isinstance(seed,bool) or not isinstance(seed,int) or not 0<=seed<2**31:raise ValueError('Invalid seed')
                        with warnings.catch_warnings():
                            warnings.simplefilter('error',Image.DecompressionBombWarning)
                            with Image.open(io.BytesIO(raw)) as image:
                                if image.format!='PNG' or image.width*image.height>40_000_000:raise ValueError('Invalid inference PNG')
                                image.verify()
                        caption=adapter.describe(raw,settings,seed)
                        result=json.dumps({'caption':caption,'vision_options':getattr(adapter,'last_vision_options',None)}).encode();kind='application/json'
                    atomic(output,result)
                    write_json(record_path,{'fingerprint':fingerprint,'sha256':hashlib.sha256(result).hexdigest(),'kind':kind})
                    return self.send(200,result,kind)
            except (ValueError,TypeError,KeyError,OSError) as error:
                return self.send(400,{'error':str(error)[:400]})
            except Exception as error:
                return self.send(503,{'error':type(error).__name__+': '+str(error)[:300]})
    return Handler


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,default=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'AI-Telephone-Worker')
    parser.add_argument('--port',type=int,default=8790)
    args=parser.parse_args();args.work.mkdir(parents=True,exist_ok=True)
    keyfile=args.work/'worker.key'
    if not keyfile.exists():
        fd=os.open(keyfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as file:file.write(secrets.token_urlsafe(48))
    key=keyfile.read_text().strip()
    if len(key)<32:raise SystemExit('Worker key file is invalid')
    from prepare import prepare
    metadata=prepare(check=True)
    import torch
    if not torch.cuda.is_available():raise SystemExit('A CUDA-ready PyTorch environment is required')
    gpu=torch.cuda.get_device_properties(0)
    metadata.update(worker='AI Telephone home worker v1',gpu=gpu.name,vram_bytes=gpu.total_memory)
    server=BoundedServer(('127.0.0.1',args.port),worker_handler(HomeModels(),args.work,key,metadata))
    server.slots=threading.BoundedSemaphore(2)
    server.daemon_threads=False  # Wait for an active inference/result commit on clean shutdown.
    print(f'Private worker listening on 127.0.0.1:{args.port}. Key file: {keyfile}. Do not expose Ollama directly.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
