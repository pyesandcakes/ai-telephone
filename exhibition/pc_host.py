"""Full Windows exhibition host: upload, queue, inference, controls and archive."""
import argparse
import getpass
import json
import os
import secrets
import shutil
import signal
import subprocess
import threading
from pathlib import Path
from contextlib import contextmanager
from .archive import atomic
from .config import Config
from .home_worker import HomeModels, choose_archive
from .queue_manager import Manager
from .server import BoundedServer, handler_for


@contextmanager
def instance_lock(path):
    with path.open('a+b') as file:
        if os.name=='nt':
            import msvcrt
            file.seek(0);file.write(b'0');file.flush();file.seek(0)
            try:msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise RuntimeError('The PC exhibition host is already running') from None
            try:yield
            finally:file.seek(0);msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            try:fcntl.flock(file,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:raise RuntimeError('The PC exhibition host is already running') from None
            try:yield
            finally:fcntl.flock(file,fcntl.LOCK_UN)


class Host:
    def __init__(self,config,adapter,key,metadata,upload_port=8780,control_port=8781):
        config.display_host=True
        self.manager=Manager(config,adapter)
        self.manager.token=key
        self.manager.host_info={'mode':'pc-host','gpu':metadata.get('gpu'),'vram_bytes':metadata.get('vram_bytes'),'archive':str(config.archive),'public_url':config.public_url,'cloud_sync':'not verified'}
        self.public=BoundedServer(('127.0.0.1',upload_port),handler_for(self.manager))
        try:self.private=BoundedServer(('127.0.0.1',control_port),handler_for(self.manager,True))
        except Exception:self.public.server_close();raise
        self.threads=[]
        self.worker=threading.Thread(target=self.manager.worker,daemon=True)
    def start(self):
        for server in (self.public,self.private):
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();self.threads.append(thread)
        self.worker.start()
    def close(self):
        self.manager.paused=True;self.manager.shutdown.set();self.manager.stop.set()
        for server in (self.public,self.private):server.shutdown();server.server_close()
        self.worker.join(timeout=1220)
        for thread in self.threads:thread.join()


def configure_invitation(config, rotate=False):
    invitation=config.work/'upload-invite.key'
    if rotate or not invitation.exists():
        atomic(invitation,secrets.token_urlsafe(32).encode())
    config.invite_key=invitation.read_text().strip()
    if len(config.invite_key)<40:raise RuntimeError('Upload invitation key is invalid')
    invite_url=config.work/'nfc-url.txt'
    atomic(invite_url,(config.public_url+'/#invite='+config.invite_key+'\n').encode())
    return invite_url


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,default=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'AI-Telephone-Worker')
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--change-archive',action='store_true')
    parser.add_argument('--lossless',action='store_true')
    parser.add_argument('--iterations',type=int,default=6)
    parser.add_argument('--appearance-mode',choices=('slow-drift','text-only'),help='Saved PC policy; defaults to slow-drift for new installations')
    parser.add_argument('--configure-tunnel',action='store_true')
    parser.add_argument('--rotate-invite',action='store_true',help='Replace the NFC invitation and invalidate visitor sessions')
    args=parser.parse_args();args.work.mkdir(parents=True,exist_ok=True)
    with instance_lock(args.work/'pc-host.lock'):
        archive=choose_archive(args.work,args.archive,args.change_archive)
        config=Config(args.work,archive,lossless=args.lossless,iterations=args.iterations,auto_accept=True,buffered=True,exclusive_session=True,display_host=True)
        from .appearance import load_mode, save_mode
        config.appearance_mode=load_mode(args.work,args.appearance_mode)
        save_mode(args.work,config.appearance_mode)
        invite_url=configure_invitation(config,args.rotate_invite)
        key_file=args.work/'worker.key'
        if not key_file.exists():atomic(key_file,secrets.token_urlsafe(48).encode())
        key=key_file.read_text().strip()
        if len(key)<32:raise RuntimeError('PC control key is invalid')
        token_file=args.work/'cloudflare.token'
        if args.configure_tunnel:
            token=getpass.getpass('Existing artificeupload tunnel token (hidden; Return keeps current): ').strip()
            if token:
                if len(token)<40 or any(ch.isspace() for ch in token):raise ValueError('Paste only the tunnel token')
                atomic(token_file,token.encode())
        from pillow_heif import register_heif_opener
        register_heif_opener()
        from prepare import prepare
        metadata=prepare(check=True)
        import torch
        if not torch.cuda.is_available():raise RuntimeError('CUDA-ready PyTorch is required on the PC')
        gpu=torch.cuda.get_device_properties(0)
        metadata.update(gpu=gpu.name,vram_bytes=gpu.total_memory)
        host=Host(config,HomeModels(),key,metadata)
        connector=None
        done=threading.Event()
        signal.signal(signal.SIGINT,lambda *_:done.set());signal.signal(signal.SIGTERM,lambda *_:done.set())
        try:
            host.start()
            if token_file.exists():
                executable=shutil.which('cloudflared')
                if not executable:raise RuntimeError('Install cloudflared or run its existing Windows service before using automatic startup')
                connector=subprocess.Popen([executable,'tunnel','run','--token-file',str(token_file.resolve())],env={k:v for k,v in os.environ.items() if k not in ('TUNNEL_TOKEN','TUNNEL_TOKEN_FILE')})
            print('NFC / QR invitation URL file: '+str(invite_url)+' (keep private; use this complete URL for the tag).',flush=True)
            print('Operator dashboard: https://telephone-control.brulab.eu (configure Cloudflare Access before publishing).',flush=True)
            print('PC HOST: uploader 127.0.0.1:8780; private controls 127.0.0.1:8781.',flush=True)
            print('New visitor appearance mode: '+config.appearance_mode+' (saved; selectable in operator Settings).',flush=True)
            print('Archive: '+str(config.archive)+'; PC control key file: '+str(key_file),flush=True)
            print('SUNMI collection key file: '+str(config.work/'collection'/'terminal.key')+' (collection only; keep private).',flush=True)
            print('Use one PC-side tunnel with public upload and Access-protected control hostnames. Stop the old Mac connector before migration.',flush=True)
            if not token_file.exists():print('No saved connector token: start the configured Windows cloudflared service, or restart with --configure-tunnel.',flush=True)
            while not done.wait(1):
                if connector and connector.poll() is not None:
                    print('Cloudflare connector stopped. Local host is still running; public connectivity needs attention.',flush=True);connector=None
        finally:
            if connector:
                connector.terminate()
                try:connector.wait(timeout=40)
                except subprocess.TimeoutExpired:connector.kill();connector.wait()
            host.close()

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError) as error:raise SystemExit(str(error)) from None
