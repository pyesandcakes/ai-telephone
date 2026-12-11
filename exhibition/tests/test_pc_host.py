import json
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
from exhibition.config import Config
from exhibition.pc_host import Host
from exhibition.display_client import DisplayCache, handler_for as client_handler
from exhibition.server import BoundedServer
from exhibition.tests.test_exhibition import FakeModels, photo


class PCHostTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name).resolve()
        self.adapter=FakeModels();self.key='test-pc-control-key-not-a-real-credential'
        self.config=Config(self.root/'pc-work',self.root/'pc-onedrive',iterations=3,min_free_bytes=0,auto_accept=True,buffered=True,exclusive_session=True)
        self.host=Host(self.config,self.adapter,self.key,{'gpu':'Fake CUDA for tests'},0,0);self.host.start()
        self.public='http://127.0.0.1:'+str(self.host.public.server_port)
        self.private='http://127.0.0.1:'+str(self.host.private.server_port)
        self.profile=self.root/'host.json';self.profile.write_text(json.dumps({'mode':'pc-host','url':self.private,'worker_token':self.key}))
        self.cache=DisplayCache(self.profile,self.root/'mac-cache')
    def tearDown(self):self.host.close();self.temp.cleanup()
    def upload(self):
        request=urllib.request.Request(self.public+'/upload',photo((100,60)),{'X-Consent':'physical-pre-entry'})
        with urllib.request.urlopen(request) as response:jid=json.load(response)['receipt']
        deadline=time.monotonic()+3
        while time.monotonic()<deadline and self.host.manager.jobs[jid]['status']!='completed':time.sleep(.02)
        self.assertEqual(self.host.manager.jobs[jid]['status'],'completed',self.host.manager.jobs[jid].get('error'))
        return jid
    def test_pc_generates_and_archives_mac_only_downloads_and_reveals(self):
        jid=self.upload();self.cache.sync_once()
        self.assertEqual(self.cache.presentation()['frame']['iteration'],1)
        self.assertEqual(len(self.cache.state['frames']),3)
        self.assertEqual(len(list((self.config.archive/jid).glob('*.webp'))),3)
        self.assertEqual(len(self.adapter.seen),3)
        self.assertTrue(self.cache.advance()['advanced'])
        self.assertEqual(self.cache.presentation()['frame']['iteration'],2)
        self.assertEqual(self.host.manager.jobs[jid]['revealed'],1,'local reveal must not wait for the PC')
        self.cache.sync_once()
        self.assertEqual(self.host.manager.jobs[jid]['revealed'],2)
        self.assertEqual(len(self.adapter.seen),3,'button must not cause inference')
        self.assertFalse(self.host.manager.accepting())
    def test_offline_cached_reveals_replay_exactly_once_and_survive_restart(self):
        jid=self.upload();self.cache.sync_once()
        self.cache.online=False
        self.cache.advance();self.cache.last_press=0;self.cache.advance()
        pending=list(self.cache.state['outbox'])
        with patch.object(self.cache.remote,'request',side_effect=RuntimeError('offline')):
            with self.assertRaises(RuntimeError):self.cache.sync_once()
        self.assertEqual(len(self.cache.state['outbox']),2)
        restored=DisplayCache(self.profile,self.root/'mac-cache')
        self.assertEqual(restored.presentation()['frame']['iteration'],3)
        restored.sync_once()
        self.assertEqual(self.host.manager.jobs[jid]['revealed'],3)
        self.assertEqual(restored.state['outbox'],[])
        restored.remote.request('/api/display-action',json.dumps(pending[0]).encode())
        self.assertEqual(self.host.manager.jobs[jid]['revealed'],3)
        events=[json.loads(line) for line in (self.config.archive/jid/'interaction.jsonl').read_text().splitlines()]
        self.assertEqual([e['iteration'] for e in events if e['event']=='frame_revealed'],[2,3])
    def test_stale_end_cannot_stop_a_different_visitor(self):
        old=self.upload();self.cache.sync_once();self.cache.action({'action':'end'})
        new=self.upload()
        self.cache.remote.request('/api/display-action',json.dumps({'action':'end','session':old}).encode())
        self.assertEqual(self.host.manager.session_id,new)
    def test_public_port_cannot_access_control_or_cached_images(self):
        jid=self.upload()
        for path in ('/api/buffer','/api/host-info',f'/cache/{jid}/000002.webp','/display'):
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(self.public+path)
            self.assertEqual(error.exception.code,404)
        with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(self.private+'/api/buffer')
        self.assertEqual(error.exception.code,401)
    def test_empty_buffer_does_not_queue_presses(self):
        self.assertEqual(self.cache.advance()['reason'],'buffering')
        self.assertEqual(self.cache.state['outbox'],[])
    def test_cache_corruption_does_not_reveal_or_send_a_press(self):
        jid=self.upload();self.cache.sync_once()
        self.cache.frame_path(jid,2).write_bytes(b'bad')
        with self.assertRaises(ValueError):self.cache.advance()
        self.assertEqual(self.cache.state['revealed'],1)
        self.assertEqual(self.cache.state['outbox'],[])
    def test_closing_gallery_acknowledgement_starts_host_timer_once(self):
        jid=self.upload();self.cache.sync_once()
        self.cache.advance();self.cache.sync_once()
        self.cache.last_press=0;self.cache.advance();self.cache.sync_once()
        self.assertEqual(self.cache.presentation()['phase'],'complete')
        self.assertTrue(self.cache.presentation()['recap_enabled'])
        self.assertTrue(self.host.manager.jobs[jid]['recap_pending'])
        self.assertNotIn('auto_end_at',self.host.manager.jobs[jid])
        result=self.cache.action({'action':'recap_ready','session':jid})
        self.assertTrue(result['accepted'])
        deadline=self.host.manager.jobs[jid]['auto_end_at']
        self.assertGreater(deadline-time.time(),44)
        self.cache.action({'action':'recap_ready','session':jid})
        self.assertEqual(self.host.manager.jobs[jid]['auto_end_at'],deadline)

    def test_client_imports_no_image_or_model_runtime(self):
        code="import exhibition.display_client,sys; assert not any(n in sys.modules for n in ('PIL','torch','diffusers','prepare','app','exhibition.queue_manager'))"
        result=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
    def test_local_client_upload_blocked_and_browser_cache_requires_authentication(self):
        server=BoundedServer(('127.0.0.1',0),client_handler(self.cache,'local-token'))
        import threading
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base='http://127.0.0.1:'+str(server.server_port)
        try:
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(urllib.request.Request(base+'/upload',b'photo'))
            self.assertEqual(error.exception.code,404)
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(base+'/api/presentation')
            self.assertEqual(error.exception.code,401)
            jid=self.upload();self.cache.sync_once()
            for path in ('/api/buffer',f'/cache/{jid}/000002.webp'):
                with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(base+path)
                self.assertEqual(error.exception.code,401)
                request=urllib.request.Request(base+path,headers={'Authorization':'Bearer local-token'})
                with urllib.request.urlopen(request) as response:
                    data=response.read()
                if path=='/api/buffer':
                    self.assertEqual(json.loads(data)['session'],jid)
                else:self.assertEqual(data,self.cache.frame_bytes(2))
            self.assertEqual(self.cache.state['revealed'],1,'preloading must not reveal frames')
            request=urllib.request.Request(base+'/cache/'+'f'*32+'/000002.webp',headers={'Authorization':'Bearer local-token'})
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
            self.assertEqual(error.exception.code,404)
        finally:server.shutdown();server.server_close();thread.join()

    def test_adobe_font_on_public_private_and_mac_pages_has_required_policy(self):
        import threading
        server=BoundedServer(('127.0.0.1',0),client_handler(self.cache,'local-token'))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base='http://127.0.0.1:'+str(server.server_port)
        try:
            for url in (self.public+'/',self.private+'/',self.private+'/display',base+'/',base+'/display'):
                with urllib.request.urlopen(url) as response:
                    html=response.read().decode();policy=response.headers['Content-Security-Policy']
                self.assertIn('href="https://use.typekit.net/iks5fbc.css"',html)
                self.assertIn("style-src 'self' https://use.typekit.net https://p.typekit.net",policy)
                self.assertIn("font-src 'self' https://use.typekit.net",policy)
                self.assertIn("script-src 'self'",policy)
                self.assertNotIn("'unsafe-inline'",policy)
        finally:server.shutdown();server.server_close();thread.join()

    def test_operator_browser_unlock_keeps_api_private_and_mac_follows_remote_reveal(self):
        with urllib.request.urlopen(self.private) as response:
            self.assertIn(b'id="unlock"', response.read())
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(urllib.request.Request(self.private+'/api/dashboard',headers={'CF-Access-Authenticated-User-Email':'forged@example.com'}))
        self.assertEqual(error.exception.code,401,'Access identity headers alone must never replace application authentication')
        jid=self.upload();self.cache.sync_once()
        self.cache.remote.request('/api/display-action',json.dumps({'action':'reveal','session':jid,'iteration':2}).encode())
        self.cache.sync_once()
        self.assertEqual(self.cache.presentation()['frame']['iteration'],2)

    def test_control_key_rejection_is_distinct_from_access_or_browser_rejection(self):
        import io
        self.assertEqual(self.cache.remote.headers['User-Agent'],'AI-Telephone-Exhibition/1.0')
        self.cache.remote.headers['Authorization']='Bearer wrong-key'
        with self.assertRaisesRegex(ValueError,'PC control key rejected'):
            self.cache.remote.request('/api/host-info',timeout=2)
        for message,expected in ((b'Forbidden','Cloudflare Access rejected'),(b'error code: 1010','browser-integrity')):
            error=urllib.error.HTTPError(self.private,403,'Forbidden',{},io.BytesIO(message))
            with patch.object(self.cache.remote.opener,'open',side_effect=error):
                with self.assertRaisesRegex(ValueError,expected):self.cache.remote.request('/api/host-info',timeout=2)

    def test_operator_progress_distinguishes_pc_completion_from_mac_cache(self):
        jid=self.upload();self.cache.sync_once()
        with self.cache.lock:
            self.cache.state['frames']={key:value for key,value in self.cache.state['frames'].items() if key=='1'}
        server=BoundedServer(('127.0.0.1',0),client_handler(self.cache,'local-token'))
        import threading
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base='http://127.0.0.1:'+str(server.server_port)
        try:
            request=urllib.request.Request(base+'/api/dashboard',headers={'Authorization':'Bearer local-token'})
            with urllib.request.urlopen(request) as response:data=json.load(response)
            self.assertEqual(data['session']['generation_ready_frames'],3)
            self.assertEqual(data['session']['cached_frames'],1)
            self.assertEqual(data['session']['iterations'],3)
            self.assertEqual(data['session']['ready_frames'],1,'reveal must still wait for downloaded images')
            with urllib.request.urlopen(base+'/fullscreen.js') as response:self.assertIn(b'requestFullscreen',response.read())
            with urllib.request.urlopen(self.private+'/fullscreen.js') as response:self.assertIn(b'requestFullscreen',response.read())
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(self.public+'/fullscreen.js')
            self.assertEqual(error.exception.code,404)
        finally:server.shutdown();server.server_close();thread.join()

if __name__=='__main__':unittest.main()
