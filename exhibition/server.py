"""Separate route allowlists and sockets: tunnel only port 8780, never 8781."""
import ipaddress
import hashlib
import hmac
from http.cookies import SimpleCookie, CookieError
import re
import json
import mimetypes
import secrets
import threading
import time
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

WEB = Path(__file__).parent / 'web'

class BoundedServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, address, handler):
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(address, handler)
    def process_request(self, request, address):
        if not self.slots.acquire(False):
            request.close()
            return
        try:
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            raise
    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def handler_for(manager, private=False):
    from .collection import Collection, ticket_code, ticket_svg
    if not hasattr(manager, 'collection'):
        manager.collection = Collection(manager)
    from .typography import Typography, MAX_FONT
    typography = getattr(manager, 'typography', None)
    if typography is None:
        typography = manager.typography = Typography(manager.config.work / 'typography')
    rates = OrderedDict()
    rate_lock = threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(15)
        def log_message(self, *args):
            pass
        def send(self, code, body, kind='application/json'):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            for k, v in {'Content-Type': kind, 'Content-Length': str(len(body)), 'X-Content-SHA256': hashlib.sha256(body).hexdigest(), 'Cache-Control': 'public, max-age=31536000, immutable' if kind.startswith('font/') else 'no-store',
                         'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer',
                         'Content-Security-Policy': "default-src 'self'; img-src 'self' blob: data:; style-src 'self' https://use.typekit.net https://p.typekit.net; font-src 'self' https://use.typekit.net; script-src 'self'; frame-ancestors 'none'"}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        def admin(self):
            return (private and ipaddress.ip_address(self.client_address[0]).is_loopback and
                    secrets.compare_digest(self.headers.get('Authorization', ''), 'Bearer '+manager.token))
        def visitor(self):
            key = manager.config.invite_key
            if not key:
                return True
            try:
                cookies = SimpleCookie(self.headers.get('Cookie', ''))
                value = cookies['telephone-visitor'].value
                expires, signature = value.split('.')
                if not expires.isdigit() or not time.time() < int(expires) <= time.time()+14400:
                    return False
                expected = hmac.new(key.encode(), ('visitor:'+expires).encode(), hashlib.sha256).hexdigest()
                return hmac.compare_digest(signature, expected)
            except (KeyError, ValueError, TypeError, CookieError):
                return False

        def unlock(self):
            # This invitation is scoped to the public uploader, never operator authentication.
            key = self.headers.get('X-Invitation', '')
            expected = manager.config.invite_key
            with rate_lock:
                t = time.monotonic()
                count, start = rates.get('unlock', (0, t))
                if t-start >= 60: count, start = 0, t
                rates['unlock'] = (count+1, start)
            if count >= 60:
                return self.send(429, {'error': 'Please wait one minute and tap the NFC tag again.'})
            if not expected or not hmac.compare_digest(key.encode(), expected.encode()):
                return self.send(403, {'error': 'Tap the exhibition NFC tag to unlock this page.'})
            expires = str(int(time.time())+14400)
            signature = hmac.new(expected.encode(), ('visitor:'+expires).encode(), hashlib.sha256).hexdigest()
            self.send_response(204)
            # Local HTTP testing is allowed only on literal loopback hosts.
            host = urlparse('http://'+self.headers.get('Host','')).hostname
            secure = '' if host in ('127.0.0.1', 'localhost', '::1') else '; Secure'
            self.send_header('Set-Cookie', 'telephone-visitor='+expires+'.'+signature+'; Path=/; Max-Age=14400; HttpOnly; SameSite=Strict'+secure)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_GET(self):
            path = urlparse(self.path).path
            if path == '/typography-state':
                return self.send(200, {'revision':typography.snapshot()['revision']})
            if path == '/typography.css':
                return self.send(200, typography.css(), 'text/css')
            if path.startswith('/fonts/'):
                try:return self.send(200, typography.asset(path[7:]), 'font/'+path.rsplit('.',1)[-1])
                except (ValueError,OSError):return self.send(404, {'error':'Font not found'})
            if not private and manager.config.invite_key and not self.visitor():
                allowed = {'/': 'locked.html', '/unlock.js': 'unlock.js', '/style.css': 'style.css', '/typography.js':'typography.js'}
                if path in allowed:
                    file = WEB / allowed[path]
                    return self.send(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or 'text/plain')
                return self.send(401, {'error': 'Tap the exhibition NFC tag to unlock uploads.'})
            static = {'/': 'dashboard.html' if private else 'upload.html', '/style.css': 'style.css', '/typography.js':'typography.js',
                      '/client.js': 'dashboard.js' if private else 'upload.js'}
            if not private:
                static['/unlock.js'] = 'unlock.js'
            if private:
                static.update({'/display':'display.html','/image':'display.html','/text':'display.html','/combined':'display.html','/display.js':'display.js','/fullscreen.js':'fullscreen.js','/exhibition-background.png':'exhibition-background.png'})
            if path in static:
                p = WEB / static[path]
                return self.send(200, p.read_bytes(), mimetypes.guess_type(p.name)[0] or 'text/plain')
            ticket = re.fullmatch(r'/ticket/([a-f0-9]{32})(\.svg)?', path)
            if not private and ticket:
                with manager.lock:
                    if ticket[1] not in manager.jobs:
                        return self.send(404, {'error':'Ticket not found'})
                if ticket[2]:
                    return self.send(200, ticket_svg(ticket[1]), 'image/svg+xml')
                return self.send(200, {'ticket':ticket_code(ticket[1])})
            if not private and path == '/upload-state':
                try:
                    with manager.lock:
                        receipt = manager.upload_receipt(self.headers.get('X-Upload-Key'))
                        return self.send(200, {'receipt': receipt, 'ticket':ticket_code(receipt) if receipt else None})
                except ValueError as exc:
                    return self.send(400, {'error': str(exc)})
            if path == '/health':
                with manager.lock:
                    from .queue_manager import ACTIVE
                    accepting = manager.accepting()
                    return self.send(200, {'accepting': accepting, 'cloud_sync': 'not verified'})
            if private and not self.admin():
                return self.send(401, {'error': 'Open the private control link on this Mac'})
            if private and path == '/api/typography':
                return self.send(200, typography.snapshot())
            if private and path == '/api/host-info':
                return self.send(200,getattr(manager,'host_info',{'mode':'local'}))
            if private and path == '/api/buffer':
                with manager.lock:
                    job=manager.jobs.get(manager.session_id) if manager.session_id else None
                    frames=[]
                    if job:
                        for file in sorted((manager.config.work/job['id']).glob('*.display.json')):
                            frames.append(json.loads(file.read_text()))
                    return self.send(200,{'session':job['id'] if job else None,'revealed':job.get('revealed',0) if job else 0,'status':job['status'] if job else 'idle','recap_enabled':True,'frames':frames})
            cache=re.fullmatch(r'/cache/([a-f0-9]{32})/([0-9]{6})\.webp',path)
            if private and cache:
                with manager.lock:
                    if cache[1]!=manager.session_id:return self.send(404,{'error':'Inactive session'})
                    file=manager.config.work/cache[1]/(cache[2]+'.display.webp')
                    if file.is_file():return self.send(200,file.read_bytes(),'image/webp')
                return self.send(404,{'error':'Frame not ready'})
            if private and path == '/api/dashboard':
                import shutil
                try:
                    records = [json.loads(p.read_text()) for p in manager.config.archive.glob('*/[0-9][0-9][0-9][0-9][0-9][0-9].json')]
                    archive_bytes = 0 if getattr(manager.config,'home_archive',False) else sum(p.stat().st_size for p in manager.config.archive.rglob('*') if p.is_file())
                    archive_status = 'local files available' if manager.config.archive.is_dir() else 'unavailable'
                except (OSError, ValueError):
                    records, archive_bytes, archive_status = [], 0, 'unavailable or invalid metadata'
                with manager.lock:
                    return self.send(200, {'jobs': list(manager.jobs.values()), 'paused': manager.paused, 'accepting': manager.accepting(), 'uploading': bool(manager.live_lease()),
                                          'auto_end_remaining_seconds': max(0, manager.jobs[manager.session_id]['auto_end_at']-time.time()) if manager.session_id and manager.jobs[manager.session_id].get('auto_end_at') is not None else None,
                                          'session': manager.jobs.get(manager.session_id) if manager.session_id else None, 'auto_accept': manager.config.auto_accept,
                                          'iterations': manager.config.iterations, 'appearance_mode': manager.config.appearance_mode,
                                          'appearance_modes': ['text-only','slow-drift'] if manager.bridge and callable(getattr(manager.bridge.adapter,'generate_reference',None)) else ['text-only'], 'processing_enabled': manager.processing_enabled,
                                          'submissions': len(manager.jobs), 'generated_images': sum(r['source'] == 'generated' for r in records),
                                          'archive_bytes': sum(r.get('archive_bytes',0) for r in records) if getattr(manager.config,'home_archive',False) else archive_bytes, 'archive_status': 'home PC configured; cloud sync not verified' if getattr(manager.config,'home_archive',False) else archive_status, 'runtime_error': manager.runtime_error, 'gateway': 'listening on 127.0.0.1:8780', 'archived_frames': len(records),
                                          'current_iteration': manager.frame[1]['iteration'] if manager.frame else 0,
                                          'free_bytes': shutil.disk_usage(manager.config.work).free,
                                          'archive': getattr(manager.config,'archive_display_path',str(manager.config.archive)), 'cloud_sync': 'not verified'})
            if private and path.startswith('/preview/'):
                jid = path.removeprefix('/preview/')
                with manager.lock:
                    if jid in manager.jobs:
                        p = manager.config.work / jid / 'input.png'
                        if p.is_file():
                            return self.send(200, p.read_bytes(), 'image/png')
            if private and path == '/api/presentation':
                with manager.lock:
                    job = manager.jobs.get(manager.session_id) if manager.session_id else None
                    ready = bool(job and job.get('ready_frames',0) > max(1,job.get('revealed',0)))
                    phase = 'idle' if not job else 'ready' if ready else 'complete' if job['status']=='completed' and job.get('revealed',0)>=job.get('ready_frames',1) else 'error' if job['status'] in ('error','interrupted') else 'buffering'
                    return self.send(200, {'phase':phase,'recap_enabled':True,'can_reveal':ready,'session':job['id'] if job else None,'frame':manager.frame[1] if manager.frame else None})
            if private and path == '/api/frame':
                with manager.lock:
                    return self.send(200, manager.frame[1] if manager.frame else {})
            if private and path == '/frame.png':
                with manager.lock:
                    if manager.frame:
                        return self.send(200, manager.frame[0], 'image/png')
            if not private and path.startswith('/status/'):
                jid = path.removeprefix('/status/')
                with manager.lock:
                    if jid in manager.jobs:
                        # Receipt is an unguessable capability. No photo, metadata or errors exposed.
                        return self.send(200, {'status': manager.jobs[jid]['status'], 'closed': bool(manager.jobs[jid].get('session_closed'))})
            self.send(404, {'error': 'Not found'})
        def do_POST(self):
            path = urlparse(self.path).path
            if not private and path == '/unlock':
                return self.unlock()
            if not private and not self.visitor():
                return self.send(401, {'error': 'Tap the exhibition NFC tag to unlock uploads.'})
            if private:
                collection_request = path == '/api/collection'
                collection_auth = secrets.compare_digest(self.headers.get('Authorization',''), 'Bearer '+manager.collection.key)
                if not (collection_request and collection_auth) and (path not in ('/api/action','/api/display-action','/api/typography','/api/fonts','/api/fonts/refresh') or not self.admin()):
                    return self.send(403, {'error': 'Private controls'})
            elif path not in ('/upload', '/claim-upload', '/release-upload'):
                return self.send(404, {'error': 'Not found'})
            upload_key = self.headers.get('X-Upload-Key')
            try:
                if not private and path in ('/claim-upload', '/release-upload'):
                    if path == '/release-upload':
                        manager.release_upload(upload_key)
                        return self.send(200, {'released': True})
                    try:
                        result = manager.claim_upload(upload_key)
                        if result.get('receipt'): result['ticket'] = ticket_code(result['receipt'])
                        return self.send(200, result)
                    except ValueError as exc:
                        return self.send(409, {'error': str(exc)})
                if not private:
                    try:
                        receipt = manager.check_upload(upload_key)
                    except ValueError as exc:
                        return self.send(409, {'error': str(exc)})
                    if receipt:
                        return self.send(201, {'receipt': receipt, 'ticket':ticket_code(receipt), 'status': manager.jobs[receipt]['status']})
                if self.headers.get('Transfer-Encoding'):
                    raise ValueError('Chunked requests are unsupported')
                length = int(self.headers.get('Content-Length', '0'))
                limit = MAX_FONT if private and path == '/api/fonts' else 4096 if private else manager.config.max_bytes
                if not 0 < length <= limit:
                    return self.send(413, {'error': 'Font exceeds the 12 MB upload limit' if path=='/api/fonts' else 'Request exceeds the upload limit' if private else 'Photo exceeds the upload limit'})
                if not private:
                    # No trust in forwarded headers: bounded global origin budget plus per-peer budget.
                    # Cloudflare traffic shares loopback; configure edge rate rules for per-visitor limits.
                    peer = self.client_address[0]
                    with rate_lock:
                        t = time.monotonic()
                        count, start = rates.get(peer, (0, t))
                        if t-start >= 60:
                            count, start = 0, t
                        rates[peer] = (count+1, start)
                        rates.move_to_end(peer)
                        while len(rates) > 1024:
                            rates.popitem(last=False)
                        if count >= 30:
                            return self.send(429, {'error': 'Too many uploads; wait one minute'})
                chunks = []
                remaining = length
                deadline = time.monotonic() + (15 if private else 120)
                while remaining:
                    budget = deadline - time.monotonic()
                    if budget <= 0:
                        raise ValueError('Upload timed out')
                    self.connection.settimeout(budget)
                    chunk = self.rfile.read1(min(65536, remaining))
                    if not chunk:
                        raise ValueError('Incomplete upload')
                    chunks.append(chunk)
                    remaining -= len(chunk)
                raw = b''.join(chunks)
                if private and path == '/api/collection':
                    import base64
                    data = json.loads(raw)
                    if not isinstance(data, dict): raise ValueError('Expected an object')
                    collection = manager.collection
                    operation, code = data.get('operation'), data.get('ticket')
                    if operation == 'history':
                        return self.send(200, collection.history())
                    if operation == 'resolve':
                        return self.send(200, collection.resolve(code))
                    if operation == 'image':
                        _, _, image = collection.frame(code, data.get('iteration'))
                        return self.send(200, {'image':base64.b64encode(image).decode()})
                    if operation == 'preview':
                        return self.send(200, collection.preview(code, data.get('iterations', data.get('iteration'))))
                    if operation == 'print-bitmap':
                        return self.send(200, collection.print_bitmap(code, data.get('job')))
                    if operation == 'state':
                        return self.send(200, collection.print_state(code, data.get('job'), data.get('state')))
                    raise ValueError('Unknown collection operation')
                if private and path == '/api/fonts':
                    return self.send(201, typography.upload(raw))
                if private and path == '/api/fonts/refresh':
                    return self.send(200, typography.refresh_adobe())
                if private:
                    data = json.loads(raw)
                    if not isinstance(data, dict):
                        raise ValueError('Expected an object')
                    if path=='/api/typography':
                        return self.send(200, typography.save(data))
                    if path=='/api/display-action':
                        with manager.lock:
                            try:
                                if data.get('action')=='reveal':
                                    result=manager.acknowledge_display(data)
                                elif data.get('action')=='recap_ready':
                                    result=manager.complete_recap(data.get('session'))
                                elif data.get('action')=='end':
                                    jid=data.get('session')
                                    if jid!=manager.session_id:
                                        if jid in manager.jobs and manager.jobs[jid].get('session_closed'):result={'ended':True}
                                        else:raise ValueError('Stale display session')
                                    else:result=manager.end_session()
                                else:raise ValueError('Unsupported display action')
                            except ValueError as error:
                                return self.send(409,{'error':str(error)})
                    else:
                        result = manager.action(data.get('action'), data.get('id'), data.get('value'))
                    return self.send(200, {'ok': True, **(result or {})})
                jid = manager.submit(raw, self.headers.get('X-Consent'), upload_key)
                return self.send(201, {'receipt': jid, 'ticket':ticket_code(jid), 'status': manager.jobs[jid]['status']})
            except (ValueError, TypeError) as exc:
                if not private: manager.release_upload(upload_key)
                self.send(400, {'error': str(exc)})
            except OSError:
                if not private: manager.release_upload(upload_key)
                self.send(503, {'error': 'Storage unavailable; ask the operator'})
    return Handler
