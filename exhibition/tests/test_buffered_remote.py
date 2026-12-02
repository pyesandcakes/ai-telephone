import io
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
from exhibition.config import Config
from exhibition.queue_manager import Manager
from exhibition.home_worker import worker_handler
from exhibition.remote import RemoteModels
from exhibition.server import BoundedServer
from exhibition.tests.test_exhibition import FakeModels, photo


class BufferedRemoteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.home=self.root/'home';self.home.mkdir()
        self.adapter=FakeModels();self.adapter.last_vision_options={'num_ctx':2048}
        self.key='test-worker-key-not-a-real-credential'
        self.server=BoundedServer(('127.0.0.1',0),worker_handler(self.adapter,self.home,self.key,{'gpu':'Fake CUDA for protocol tests'}))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.url='http://127.0.0.1:'+str(self.server.server_port)
        self.file=self.root/'worker.json';self.file.write_text(json.dumps({'url':self.url,'worker_token':self.key}))
        self.remote=RemoteModels(self.file)
        self.config=Config(self.root/'mac-work',self.root/'mac-archive',iterations=3,min_free_bytes=0,auto_accept=True,buffered=True,exclusive_session=True)
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def test_auto_intake_background_generation_and_button_only_reveal(self):
        manager=Manager(self.config,self.remote)
        jid=manager.submit(photo(),'physical-pre-entry')
        self.assertEqual(manager.jobs[jid]['status'],'queued')
        self.assertFalse(manager.accepting())
        with self.assertRaises(ValueError):manager.submit(photo(),'physical-pre-entry')
        manager.tick()
        job=manager.jobs[jid]
        self.assertEqual(job['status'],'completed',job.get('error'))
        self.assertEqual(job['ready_frames'],3)
        self.assertEqual(manager.frame[1]['iteration'],1,'background outputs must stay hidden')
        self.assertEqual(len(self.adapter.seen),3)
        self.assertEqual(len(self.adapter.prompts),2)
        self.assertTrue(manager.action('reveal')['advanced'])
        self.assertEqual(manager.frame[1]['iteration'],2)
        self.assertEqual(manager.action('reveal')['reason'],'debounced')
        manager.last_press=0
        self.assertTrue(manager.action('reveal')['advanced'])
        self.assertEqual(manager.frame[1]['iteration'],3)
        self.assertEqual(len(self.adapter.seen),3,'button must not cause inference')
        self.assertFalse(manager.accepting(),'final image has a hold before next visitor')
        job['reveal_clock']=time.time()-9;manager.tick()
        self.assertTrue(manager.accepting())
        self.assertFalse(list((self.config.work/jid).glob('*.png')))
        self.assertEqual(len(list((self.config.archive/jid).glob('*.webp'))),3)
        manifest=json.loads((self.config.archive/jid/'manifest.json').read_text())
        self.assertEqual(manifest['provenance'],'Private remote home-worker inference')
    def test_restart_preserves_session_and_unrevealed_cache(self):
        manager=Manager(self.config,self.remote);jid=manager.submit(photo(),'physical-pre-entry');manager.tick()
        manager.action('reveal')
        restored=Manager(self.config,self.remote)
        self.assertEqual(restored.session_id,jid)
        self.assertFalse(restored.accepting())
        self.assertEqual(restored.frame[1]['iteration'],2)
    def test_repeat_remote_request_returns_cached_output_without_inference(self):
        from app import DEFAULTS
        self.remote.job_id='test-session'
        destination=self.root/'first.png'
        self.remote.generate('a photograph',destination,DEFAULTS,42,self.root/'unused.log')
        first=destination.read_bytes()
        self.remote.generate('a photograph',destination,DEFAULTS,42,self.root/'unused.log')
        self.assertEqual(first,destination.read_bytes())
        self.assertEqual(len(self.adapter.prompts),1)
    def test_vision_cache_key_includes_seed(self):
        from app import DEFAULTS
        self.remote.job_id='test-session'
        self.remote.describe(photo(),DEFAULTS,42)
        self.remote.describe(photo(),DEFAULTS,43)
        self.assertEqual(len(self.adapter.seen),2)
    def test_failed_worker_preserves_input_and_ownership(self):
        self.adapter.fail=True
        manager=Manager(self.config,self.remote);jid=manager.submit(photo(),'physical-pre-entry');manager.tick()
        self.assertEqual(manager.jobs[jid]['status'],'error')
        self.assertTrue((self.config.work/jid/'input.png').exists())
        self.assertFalse(manager.accepting())
        manager.action('end');self.assertTrue(manager.accepting())
        self.assertTrue((self.config.work/jid/'input.png').exists())
    def test_home_worker_auth_and_route_allowlist(self):
        for path,headers,expected in [('/health',{},401),('/api/chat',{'Authorization':'Bearer '+self.key},404),('/worker.key',{'Authorization':'Bearer '+self.key},404)]:
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(urllib.request.Request(self.url+path,headers=headers))
            self.assertEqual(error.exception.code,expected)
    def test_public_gateway_does_not_expose_display_or_home_api(self):
        from exhibition.server import handler_for
        manager=Manager(self.config,self.remote)
        public=BoundedServer(('127.0.0.1',0),handler_for(manager))
        private=BoundedServer(('127.0.0.1',0),handler_for(manager,True))
        threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (public,private)]
        for t in threads:t.start()
        try:
            base='http://127.0.0.1:'+str(public.server_port)
            for path in ('/display','/display.js','/api/presentation','/generate','/describe'):
                with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(base+path)
                self.assertEqual(error.exception.code,404)
            jid=manager.submit(photo(),'physical-pre-entry')
            with urllib.request.urlopen(base+'/health') as response:self.assertFalse(json.load(response)['accepting'])
            manager.tick()
            request=urllib.request.Request('http://127.0.0.1:'+str(private.server_port)+'/api/presentation',headers={'Authorization':'Bearer '+manager.token})
            with urllib.request.urlopen(request) as response:data=json.load(response)
            self.assertEqual(data['frame']['iteration'],1)
            self.assertTrue(data['can_reveal'])
        finally:
            for s in (public,private):s.shutdown();s.server_close()
            for t in threads:t.join()

    def test_non_loopback_plain_http_is_refused(self):
        self.file.write_text(json.dumps({'url':'http://192.168.1.2:8790','worker_token':self.key}))
        with self.assertRaises(ValueError):RemoteModels(self.file)
    def test_redirect_is_not_followed_with_credentials(self):
        from exhibition.remote import NoRedirect
        with self.assertRaises(ValueError):NoRedirect().redirect_request(None,None,None,None,None,None)

if __name__=='__main__':unittest.main()
