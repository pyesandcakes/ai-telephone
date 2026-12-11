"""Mac display/button station. Standard library only; no uploader, models or OneDrive."""
import argparse
import hashlib
import json
import re
import secrets
import shutil
import threading
import time
import uuid
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
from .remote import RemoteModels, RemoteHTTPError
from .server import BoundedServer, WEB
from .settings import private_write
from .typography import Typography, MAX_FONT


class DisplayCache:
    def __init__(self,config,work):
        self.remote=RemoteModels(config)
        self.work=Path(work);self.work.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.lock=threading.RLock();self.last_press=0;self.online=False;self.error=None;self.verified_host=False;self.dashboard={'jobs':[],'paused':False,'iterations':6,'submissions':0,'generated_images':0,'current_iteration':0,'archive_bytes':0,'free_bytes':0,'archive':'On the PC','archive_status':'PC connection pending','gateway':'On the PC','cloud_sync':'not verified','processing_enabled':True}
        file=self.work/'state.json'
        self.state=json.loads(file.read_text()) if file.exists() else {'session':None,'revealed':0,'status':'idle','frames':{},'outbox':[]}
        self.typography=Typography(self.work/'typography')
        self.typography_sync_lock=threading.RLock();self.next_typography_sync=0
        self.done=threading.Event()
    def save(self):private_write(self.work/'state.json',json.dumps(self.state).encode())
    def frame_path(self,jid,index):
        if not isinstance(jid,str) or not re.fullmatch('[a-f0-9]{32}',jid) or isinstance(index,bool) or not isinstance(index,int) or not 1<=index<=100:
            raise ValueError('Invalid display frame identity')
        return self.work/'frames'/jid/f'{index:06d}.webp'
    def advance(self):
        with self.lock:
            if time.monotonic()-self.last_press<.65:return {'advanced':False,'reason':'debounced'}
            target=self.state.get('revealed',0)+1
            if target<2 or str(target) not in self.state['frames']:return {'advanced':False,'reason':'buffering'}
            self.frame_bytes(target)
            self.last_press=time.monotonic()
            event={'action':'reveal','session':self.state['session'],'iteration':target,'event_id':uuid.uuid4().hex,'client_time':datetime.now(timezone.utc).isoformat()}
            self.state['outbox'].append(event);self.state['revealed']=target
            self.save()
            return {'advanced':True,'iteration':target,'offline':not self.online}
    def frame_bytes(self,index=None):
        with self.lock:
            index=index or self.state.get('revealed',0)
            meta=self.state['frames'].get(str(index))
            if not meta:raise ValueError('No cached image')
            raw=self.frame_path(self.state['session'],index).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=meta['display_sha256']:raise ValueError('Playback cache checksum mismatch')
            return raw
    def presentation(self):
        with self.lock:
            current=self.state.get('revealed',0)
            ready=current>=1 and str(current+1) in self.state['frames']
            phase='idle' if not self.state['session'] else 'ready' if ready else 'complete' if self.state['status']=='completed' and current>=self.state.get('expected_frames',len(self.state['frames'])) and current>0 else 'buffering'
            return {'phase':phase,'recap_enabled':self.state.get('recap_enabled',False),'can_reveal':ready,'session':self.state['session'],'frame':self.state['frames'].get(str(current)),'connected':self.online}
    def sync_once(self):
        if not self.verified_host:
            info=json.loads(self.remote.request('/api/host-info',timeout=5))
            if info.get('mode')!='pc-host':raise ValueError('Start the full exhibition host on the PC, not the legacy inference worker')
            self.verified_host=True
        with self.lock:pending=list(self.state['outbox'])
        for event in pending:
            try:
                self.remote.request('/api/display-action',json.dumps(event).encode(),timeout=5)
            except RemoteHTTPError as error:
                if error.code!=409:raise
                private_write(self.work/('stale-'+event['event_id']+'.json'),json.dumps(event).encode())
            with self.lock:
                self.state['outbox']=[e for e in self.state['outbox'] if e['event_id']!=event['event_id']];self.save()
        data=json.loads(self.remote.request('/api/buffer',timeout=5))
        jid=data['session']
        if jid is not None and not re.fullmatch('[a-f0-9]{32}',jid):raise ValueError('Invalid PC session identity')
        with self.lock:
            if jid!=self.state['session']:
                if self.state['outbox']:return  # A press arrived while fetching state; synchronize it first.
                old=self.state['session']
                self.state={'session':jid,'revealed':data.get('revealed',0),'status':data['status'],'frames':{},'outbox':[]};self.save()
                if old and re.fullmatch('[a-f0-9]{32}',old):shutil.rmtree(self.work/'frames'/old,ignore_errors=True)
            self.state['status']=data['status']
            self.state['recap_enabled']=data.get('recap_enabled',False)
            self.state['expected_frames']=len(data['frames'])
            self.state['revealed']=max(self.state['revealed'],data.get('revealed',0))
        for meta in data['frames']:
            index=meta['iteration'];file=self.frame_path(jid,index)
            if not re.fullmatch('[a-f0-9]{64}',meta.get('display_sha256','')) or not 0<meta.get('display_bytes',0)<=16*1024*1024:
                raise ValueError('Invalid PC display asset')
            with self.lock:cached=self.state['frames'].get(str(index))
            if cached and cached['display_sha256']==meta['display_sha256'] and file.is_file():continue
            if shutil.disk_usage(self.work).free<256*1024*1024:raise RuntimeError('Mac playback cache disk space is low')
            raw=self.remote.request(f'/cache/{jid}/{index:06d}.webp',timeout=15)
            if len(raw)!=meta['display_bytes'] or hashlib.sha256(raw).hexdigest()!=meta['display_sha256']:raise ValueError('PC display asset checksum mismatch')
            with self.lock:
                if self.state['session']!=jid:return
                private_write(file,raw);self.state['frames'][str(index)]=meta;self.save()
        dashboard_clock=time.monotonic()
        dashboard=json.loads(self.remote.request('/api/dashboard',timeout=5))
        self.sync_typography()
        with self.lock:self.dashboard=dashboard;self.dashboard_clock=dashboard_clock;self.online=True;self.error=None;self.save()
    def sync_typography(self,force=False):
        with self.typography_sync_lock:
            if not force and time.monotonic()<self.next_typography_sync:return
            self._sync_typography()
            self.next_typography_sync=time.monotonic()+3
    def _sync_typography(self):
        data=json.loads(self.remote.request('/api/typography',timeout=5))
        if data==self.typography.snapshot():return
        for font in data['fonts']:
            if font['source']!='upload':continue
            name=font['file']
            if not re.fullmatch(r'[a-f0-9]{64}\.(ttf|otf|woff)',name):raise ValueError('Invalid PC font asset')
            file=self.typography.root/'fonts'/name
            if not file.exists() or hashlib.sha256(file.read_bytes()).hexdigest()!=name.split('.')[0]:
                raw=self.remote.request('/fonts/'+name,timeout=15)
                if len(raw)>MAX_FONT or hashlib.sha256(raw).hexdigest()!=name.split('.')[0]:raise ValueError('Font checksum mismatch')
                private_write(file,raw)
        with self.typography.lock:
            self.typography.data=data;self.typography.persist()
    def typography_action(self,path,raw):
        result=json.loads(self.remote.request(path,raw,'application/octet-stream' if path=='/api/fonts' else 'application/json',timeout=30))
        self.sync_typography(force=True)
        return result
    def worker(self):
        while not self.done.is_set():
            try:self.sync_once()
            except Exception as error:
                with self.lock:self.online=False;self.error=str(error)
            self.done.wait(.5)
    def action(self,data):
        action=data.get('action')
        if action=='reveal':return self.advance()
        if action=='recap_ready':
            with self.lock:
                if data.get('session')!=self.state['session']:raise ValueError('Stale display session')
            return json.loads(self.remote.request('/api/display-action',json.dumps({'action':action,'session':data['session']}).encode(),timeout=5))
        if action=='end':
            with self.lock:jid=self.state['session']
            if not jid:return {'ended':True}
            result=json.loads(self.remote.request('/api/display-action',json.dumps({'action':'end','session':jid}).encode(),timeout=5))
        elif action in ('pause','iterations','appearance','retry','recover','reset'):
            result=json.loads(self.remote.request('/api/action',json.dumps(data).encode(),timeout=5))
        else:raise ValueError('Unsupported display control')
        return result


def handler_for(cache,token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def setup(self):super().setup();self.connection.settimeout(10)
        def send(self,code,raw,kind='application/json'):
            if not isinstance(raw,bytes):raw=json.dumps(raw).encode()
            self.send_response(code)
            for k,v in {'Content-Type':kind,'Content-Length':str(len(raw)),'Cache-Control':'public, max-age=31536000, immutable' if kind.startswith('font/') else 'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; img-src 'self' blob:; style-src 'self' https://use.typekit.net https://p.typekit.net; font-src 'self' https://use.typekit.net; script-src 'self'; frame-ancestors 'none'"}.items():self.send_header(k,v)
            self.end_headers();self.wfile.write(raw)
        def admin(self):return secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+token)
        def do_GET(self):
            path=urlparse(self.path).path
            static={'/':'dashboard.html','/display':'display.html','/image':'display.html','/text':'display.html','/combined':'display.html','/client.js':'dashboard.js','/display.js':'display.js','/fullscreen.js':'fullscreen.js','/style.css':'style.css','/exhibition-background.png':'exhibition-background.png'}
            if path=='/typography-state':return self.send(200,{'revision':cache.typography.snapshot()['revision']})
            if path=='/typography.css':return self.send(200,cache.typography.css(),'text/css')
            if path.startswith('/fonts/'):
                try:return self.send(200,cache.typography.asset(path[7:]),'font/'+path.rsplit('.',1)[-1])
                except (OSError,ValueError):return self.send(404,{'error':'Font not found'})
            if path=='/typography.js':return self.send(200,(WEB/'typography.js').read_bytes(),'text/javascript')
            if path in static:
                file=WEB/static[path];kind='image/png' if file.suffix=='.png' else 'text/html' if file.suffix=='.html' else 'text/css' if file.suffix=='.css' else 'text/javascript'
                return self.send(200,file.read_bytes(),kind)
            if not self.admin():return self.send(401,{'error':'Open the local display link from the launcher'})
            try:
                if path=='/api/typography':return self.send(200,cache.typography.snapshot())
                if path=='/api/buffer':
                    with cache.lock:
                        return self.send(200,{'session':cache.state['session'],'revealed':cache.state['revealed'],
                                              'frames':list(cache.state['frames'].values())})
                match=re.fullmatch(r'/cache/([a-f0-9]{32})/([0-9]{6})\.webp',path)
                if match:
                    with cache.lock:
                        if match[1]!=cache.state['session'] or not 1<=int(match[2])<=100:return self.send(404,{'error':'Inactive session or invalid frame'})
                        return self.send(200,cache.frame_bytes(int(match[2])),'image/webp')
                if path=='/api/presentation':return self.send(200,cache.presentation())
                if path=='/api/frame':return self.send(200,cache.presentation()['frame'] or {})
                if path=='/frame.png':return self.send(200,cache.frame_bytes(),'image/webp')
                if path=='/api/dashboard':
                    with cache.lock:
                        data=dict(cache.dashboard)
                        remaining=data.get('auto_end_remaining_seconds')
                        if remaining is not None:data['auto_end_remaining_seconds']=max(0,remaining-(time.monotonic()-getattr(cache,'dashboard_clock',time.monotonic())))
                        session=dict(data.get('session') or {}) if cache.state['session'] else None
                        if session is not None:session.update(id=cache.state['session'],revealed=cache.state['revealed'],generation_ready_frames=session.get('ready_frames',0),cached_frames=len(cache.state['frames']),ready_frames=len(cache.state['frames']))
                        data.update(session=session,auto_accept=True,runtime_error=cache.error,display_client=True,display_connected=cache.online)
                        return self.send(200,data)
                self.send(404,{'error':'Not found'})
            except (OSError,ValueError) as error:self.send(503,{'error':str(error)})
        def do_POST(self):
            path=urlparse(self.path).path
            if path not in ('/api/action','/api/display-action','/api/typography','/api/fonts','/api/fonts/refresh'):return self.send(404,{'error':'Not found'})
            if not self.admin():return self.send(401,{'error':'Private display controls'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if self.headers.get('Transfer-Encoding') or not 0<length<=(MAX_FONT if path=='/api/fonts' else 4096):raise ValueError('Invalid request')
                raw=self.rfile.read(length)
                if len(raw)!=length:raise ValueError('Incomplete upload')
                if path not in ('/api/action','/api/display-action'):return self.send(200,cache.typography_action(path,raw))
                data=json.loads(raw)
                if not isinstance(data,dict):raise ValueError('Invalid action')
                if path=='/api/display-action' and data.get('action')!='recap_ready':raise ValueError('Unsupported display action')
                return self.send(200,{'ok':True,**cache.action(data)})
            except (OSError,ValueError,RuntimeError) as error:self.send(503,{'error':str(error)})
    return Handler


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--cache',type=Path,default=Path.home()/'Library/Application Support/AI-Telephone-DisplayCache')
    parser.add_argument('--port',type=int,default=8781)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    cache=DisplayCache(args.config,args.cache);token=secrets.token_urlsafe(32)
    server=BoundedServer(('127.0.0.1',args.port),handler_for(cache,token))
    worker=threading.Thread(target=cache.worker,daemon=True);worker.start()
    url=f'http://127.0.0.1:{server.server_port}/#token={token}'
    print('MAC DISPLAY ONLY — no uploader, models, OneDrive or cloudflared. Open: '+url,flush=True)
    if not args.no_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:cache.done.set();server.server_close();worker.join(timeout=20)

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError) as error:raise SystemExit(str(error)) from None
