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
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler
from PIL import Image
from app import DEFAULTS, settings_from, now
from models import VISION_INSTRUCTION
from .config import Config
from .archive import atomic, write_json, archive_frame, digest
from .server import BoundedServer
from .vision import ExhibitionModels

MAX_BODY=128*1024*1024


class HomeModels(ExhibitionModels):
    """Keep SD weights in host RAM, release CUDA before Qwen to bound 12-GB usage."""
    def __init__(self):
        self.pipe=None;self.reference_pipe=None;self.model_key=None
        self.reference_key=None;self.reference_image=None;self.reference_metadata=None
        self.last_generation_options=None

    def generate(self,prompt,destination,settings,seed,log_path):
        return self._generate(prompt,destination,settings,seed)

    def generate_reference(self,prompt,destination,settings,seed,log_path,reference_png,strength):
        if isinstance(strength,bool) or not isinstance(strength,(int,float)) or not .25 <= strength <= 1:
            raise ValueError('Reference strength must be between 0.25 and 1 for SD-Turbo')
        from .appearance import prepare_reference
        identity=hashlib.sha256(reference_png).hexdigest()
        if identity!=self.reference_key:
            self.reference_image,self.reference_metadata=prepare_reference(reference_png)
            self.reference_key=identity
        return self._generate(prompt,destination,settings,seed,strength)

    def _generate(self,prompt,destination,settings,seed,strength=None):
        started=time.monotonic()
        self.last_generation_options=None
        import torch
        from diffusers import AutoPipelineForText2Image, AutoPipelineForImage2Image
        if not torch.cuda.is_available():raise RuntimeError('CUDA GPU is not available on the home worker')
        key=(settings['image_model'],settings['revision'])
        if self.pipe is None or self.model_key!=key:
            self.reference_pipe=None
            self.pipe=AutoPipelineForText2Image.from_pretrained(settings['image_model'],revision=settings['revision'],torch_dtype=torch.float16,use_safetensors=True,variant='fp16')
            # PyTorch 2 SDPA is the default; slicing overrides it and can be slower.
            self.model_key=key
        loaded=time.monotonic()
        options={'method':'text-to-image','steps':settings['steps'],'guidance_scale':0.0,'dimensions':[512,512]}
        arguments={'prompt':prompt,'num_inference_steps':settings['steps'],'guidance_scale':0.0,'width':512,'height':512,
                   'generator':torch.Generator(device='cpu').manual_seed(seed),'output_type':'latent'}
        pipe=self.pipe
        if strength is not None:
            if self.reference_pipe is None:
                # Reuse the same checkpoint components; no second model download/allocation.
                self.reference_pipe=AutoPipelineForImage2Image.from_pipe(self.pipe)
            pipe=self.reference_pipe
            arguments.pop("width");arguments.pop("height")
            arguments.update(image=self.reference_image,strength=strength,num_inference_steps=4)
            options.update(method='image-to-image',steps=4,strength=strength,effective_denoise_steps=int(4*strength),**self.reference_metadata)
        try:
            torch.cuda.reset_peak_memory_stats()
            pipe=pipe.to('cuda')
            torch.cuda.synchronize()
            moved=time.monotonic()
            from .prompt_encoding import prompt_arguments
            conditioning,encoding=prompt_arguments(pipe,prompt,'cuda')
            arguments.pop('prompt');arguments.update(conditioning)
            options['prompt_encoding']=encoding
            options['attention_processors']=sorted({type(processor).__name__ for processor in getattr(getattr(pipe,'unet',None),'attn_processors',{}).values()})
            latents=pipe(**arguments).images
            torch.cuda.synchronize()
            denoised=time.monotonic()
            if not torch.isfinite(latents).all():raise ValueError('Image model produced non-finite latents')
            with torch.no_grad():pixels=pipe.vae.decode(latents/pipe.vae.config.scaling_factor,return_dict=False)[0]
            if not torch.isfinite(pixels).all():raise ValueError('Image decoder produced non-finite pixels')
            image=pipe.image_processor.postprocess(pixels,output_type='pil')[0].convert('RGB')
            Image.frombytes('RGB',image.size,image.tobytes()).save(destination,'PNG')
            torch.cuda.synchronize()
            options['timings']={'load_seconds':round(loaded-started,4),'to_gpu_seconds':round(moved-loaded,4),
                                'conditioning_and_denoise_seconds':round(denoised-moved,4),
                                'decode_and_save_seconds':round(time.monotonic()-denoised,4)}
            options['torch_peak_allocated_bytes']=torch.cuda.max_memory_allocated()
            self.last_generation_options=options
        finally:
            # Both pipelines share components. Free CUDA before the vision call as before.
            offload_started=time.monotonic()
            self.pipe.to('cpu',silence_dtype_warnings=True)
            torch.cuda.empty_cache()
            if self.last_generation_options is not None:
                options['timings']['offload_seconds']=round(time.monotonic()-offload_started,4)


def worker_handler(adapter,work,key,metadata,archive_config=None):
    metadata={**metadata,'archive_configured':archive_config is not None,
              'archive_path':str(archive_config.archive) if archive_config else None}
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
            if self.path not in ('/generate','/describe','/verify-archive','/interactions'):return self.send(404,{'error':'Not found'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if self.headers.get('Transfer-Encoding') or not 0<length<=(MAX_BODY if self.path=='/describe' else 1024*1024):raise ValueError('Invalid request size')
                request_id=self.headers.get('X-Request-ID','')
                if not re.fullmatch('[a-f0-9]{64}',request_id):raise ValueError('Invalid request ID')
                raw=self.rfile.read(length)
                if len(raw)!=length:raise ValueError('Incomplete request')
                fingerprint=hashlib.sha256(self.path.encode()+self.headers.get('X-Vision-Settings','').encode()+raw).hexdigest()
                with lock:
                    record_path=work/(request_id+'.json')
                    output=work/(request_id+'.result')
                    if record_path.is_file() and self.path!='/verify-archive':
                        saved=json.loads(record_path.read_text())
                        if saved['fingerprint']!=fingerprint:raise ValueError('Request ID conflict')
                        result=output.read_bytes()
                        if hashlib.sha256(result).hexdigest()!=saved['sha256']:raise ValueError('Cached worker result is corrupt')
                        return self.send(200,result,saved['kind'])
                    if shutil.disk_usage(work).free < MAX_BODY+512*1024*1024:
                        raise OSError('Worker disk space is low; existing results retained')
                    if self.path in ('/verify-archive','/interactions'):
                        if archive_config is None:raise ValueError('Home archival folder is not configured')
                        data=json.loads(raw);jid=data.get('job_id','')
                        if not re.fullmatch('[a-f0-9]{32}',jid):raise ValueError('Invalid session ID')
                        folder=archive_config.archive/jid
                        if self.path=='/verify-archive':
                            index=data.get('iteration')
                            if isinstance(index,bool) or not isinstance(index,int) or not 1<=index<=100:raise ValueError('Invalid frame')
                            saved=json.loads((folder/f'{index:06d}.json').read_text())
                            if digest((folder/saved['archive_image']).read_bytes())!=saved['archive_sha256']:raise ValueError('PC archive checksum mismatch')
                            return self.send(200,saved)
                        events=data.get('events')
                        if not isinstance(events,str) or len(events)>900000:raise ValueError('Invalid interaction log')
                        for line in events.splitlines():
                            if not isinstance(json.loads(line),dict):raise ValueError('Invalid event')
                        atomic(folder/'interaction.jsonl',events.encode())
                        manifest=folder/'manifest.json'
                        if manifest.exists():
                            value=json.loads(manifest.read_text());value['presentation']={'state':data.get('status'),'updated':now(),'event_count':len(events.splitlines())};write_json(manifest,value)
                        result=b'{"saved":true}';kind='application/json'
                    elif self.path=='/generate':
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
                                if image.format!='PNG' or image.width*image.height>64_000_000:raise ValueError('Invalid inference PNG')
                                image.verify()
                        context=data.get('frame_context')
                        receipt=None
                        if archive_config:
                            if not isinstance(context,dict):raise ValueError('PC archival frame context is required')
                            job=context.get('job',{});jid=job.get('id','');index=context.get('iteration')
                            if not re.fullmatch('[a-f0-9]{32}',jid):raise ValueError('Invalid archive session ID')
                            if isinstance(index,bool) or not isinstance(index,int) or not 1<=index<=100:raise ValueError('Invalid archive iteration')
                            if context.get('source') not in ('upload','generated') or not isinstance(context.get('input'),str) or len(context['input'])>4000:raise ValueError('Invalid frame metadata')
                            folder=archive_config.archive/jid;record_file=folder/f'{index:06d}.json'
                            if record_file.exists():
                                receipt=json.loads(record_file.read_text())
                                if receipt['inference_sha256']!=digest(raw) or receipt['seed']!=seed or receipt['input']!=context['input']:raise ValueError('Committed archive frame conflicts with this request')
                                if digest((folder/receipt['archive_image']).read_bytes())!=receipt['archive_sha256']:raise ValueError('Existing PC archive is corrupt; source retained')
                        started=time.monotonic()
                        caption=receipt['caption'] if receipt else adapter.describe(raw,settings,seed)
                        if archive_config:
                            if receipt is None:
                                record={'archive_location':'home_pc','iteration':index,'time':now(),'seed':seed,'source':context['source'],'input':context['input'],'caption':caption,
                                        'vision_options':getattr(adapter,'last_vision_options',None),
                                        'seconds':round(float(context.get('seconds_before_vision',0))+time.monotonic()-started,3)}
                                receipt=archive_frame(archive_config,folder,raw,record)
                            manifest_file=folder/'manifest.json'
                            manifest=json.loads(manifest_file.read_text()) if manifest_file.exists() else {**job,'settings':settings,'vision_instruction':VISION_INSTRUCTION,'environment':metadata,'format':'exhibition-archive-v1','replay_compatible':False,'provenance':'Home CUDA inference and archival','cloud_sync':'not verified'}
                            manifest['frames_archived']=max(index,manifest.get('frames_archived',0))
                            manifest['status']='completed' if manifest['frames_archived']>=job.get('iterations',100) else 'running'
                            write_json(manifest_file,manifest)
                            from .research import export
                            export(archive_config)
                        result=json.dumps({'caption':caption,'vision_options':receipt['vision_options'] if receipt else getattr(adapter,'last_vision_options',None),'archive_receipt':receipt}).encode();kind='application/json'
                    atomic(output,result)
                    write_json(record_path,{'fingerprint':fingerprint,'sha256':hashlib.sha256(result).hexdigest(),'kind':kind})
                    return self.send(200,result,kind)
            except (ValueError,TypeError,KeyError,OSError) as error:
                return self.send(400,{'error':str(error)[:400]})
            except Exception as error:
                return self.send(503,{'error':type(error).__name__+': '+str(error)[:300]})
    return Handler


def choose_archive(work,provided=None,change=False):
    preferences=work/'preferences.json'
    data=json.loads(preferences.read_text()) if preferences.exists() else {}
    selected=provided
    if selected is None and not change and data.get('archive') and Path(data['archive']).is_dir():
        return Path(data['archive'])
    if selected is None:
        try:
            import tkinter
            from tkinter import filedialog
            window=tkinter.Tk();window.withdraw()
            try:
                value=filedialog.askdirectory(title='Choose the local OneDrive exhibition archive folder on this PC',initialdir=os.environ.get('OneDriveCommercial') or os.environ.get('OneDrive') or str(Path.home()))
            finally:window.destroy()
            if not value:raise SystemExit('Archive selection cancelled; worker was not started')
        except Exception:
            value=input('Local OneDrive archive folder on this PC: ').strip().strip('"')
        selected=Path(value)
    selected=Path(selected).expanduser().resolve()
    if not selected.is_dir():raise ValueError('Choose an existing local OneDrive folder')
    # Validate separation before remembering it.
    Config(work,selected)
    write_json(preferences,{**data,'archive':str(selected)})
    return selected


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,default=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'AI-Telephone-Worker')
    parser.add_argument('--port',type=int,default=8790)
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--change-archive',action='store_true')
    parser.add_argument('--lossless',action='store_true')
    args=parser.parse_args();args.work.mkdir(parents=True,exist_ok=True)
    archive=choose_archive(args.work,args.archive,args.change_archive)
    archive_config=Config(args.work,archive,lossless=args.lossless)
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
    server=BoundedServer(('127.0.0.1',args.port),worker_handler(HomeModels(),args.work,key,metadata,archive_config))
    server.slots=threading.BoundedSemaphore(2)
    server.daemon_threads=False  # Wait for an active inference/result commit on clean shutdown.
    print('OneDrive archive on this PC: '+str(archive_config.archive)+'. Local writes verified; cloud sync not verified.',flush=True)
    print(f'Private worker listening on 127.0.0.1:{args.port}. Key file: {keyfile}. Do not expose Ollama directly.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
