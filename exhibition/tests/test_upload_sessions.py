"""Exercise phone contention and lost acknowledgements through the real HTTP gateway."""
import concurrent.futures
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
from exhibition.server import BoundedServer, handler_for
from exhibition.tests.test_exhibition import photo

class UploadSessionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name)
        self.config=Config(root/'work',root/'archive',min_free_bytes=0,auto_accept=True,buffered=True,exclusive_session=True)
        self.manager=Manager(self.config,processing_enabled=False)
        self.server=BoundedServer(('127.0.0.1',0),handler_for(self.manager))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.url='http://127.0.0.1:'+str(self.server.server_port)
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def request(self,path,key=None,data=None):
        headers={'X-Upload-Key':key} if key else {}
        if path=='/upload':headers['X-Consent']='physical-pre-entry'
        req=urllib.request.Request(self.url+path,data,headers,method='POST' if path in ('/claim-upload','/release-upload','/upload') else 'GET')
        try:
            with urllib.request.urlopen(req,timeout=3) as response:return response.status,json.load(response)
        except urllib.error.HTTPError as response:return response.code,json.load(response)
    def test_two_phones_only_one_claims_and_loser_cannot_upload(self):
        barrier=threading.Barrier(2)
        def claim(key):barrier.wait();return key,self.request('/claim-upload',key)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:results=list(pool.map(claim,['a'*64,'b'*64]))
        self.assertEqual(sorted(r[1][0] for r in results),[200,409])
        winner=next(k for k,r in results if r[0]==200);loser=next(k for k,r in results if r[0]==409)
        self.assertFalse(self.request('/health')[1]['accepting'])
        self.assertEqual(self.request('/upload',loser,photo())[0],409)
        self.assertEqual(self.request('/upload',winner,photo())[0],201)
        self.assertEqual(len(self.manager.jobs),1)
    def test_lost_ack_retry_and_restart_keep_same_receipt(self):
        key='c'*64;self.request('/claim-upload',key)
        code,result=self.request('/upload',key,photo());self.assertEqual(code,201)
        # A phone can discover the committed receipt without retransferring the photo.
        self.assertEqual(self.request('/upload-state',key)[1]['receipt'],result['receipt'])
        self.assertEqual(self.request('/upload',key,photo())[1]['receipt'],result['receipt'])
        restored=Manager(self.config,processing_enabled=False)
        self.assertEqual(restored.upload_receipt(key),result['receipt'])
        self.assertEqual(len(restored.jobs),1)
        self.assertNotIn(key,json.dumps(restored.jobs))
    def test_invalid_photo_releases_turn_and_hides_no_success(self):
        key='d'*64;self.request('/claim-upload',key)
        self.assertEqual(self.request('/upload',key,b'invalid')[0],400)
        self.assertTrue(self.request('/health')[1]['accepting'])
        self.assertEqual(self.manager.jobs,{})
    def test_abandoned_claim_expires_other_phone_can_take_turn(self):
        self.request('/claim-upload','a'*64)
        self.manager.upload_lease['expires']=time.monotonic()-1
        self.assertEqual(self.request('/claim-upload','b'*64)[0],200)
        self.assertEqual(self.request('/upload','a'*64,photo())[0],409)
    def test_release_cannot_cancel_another_phone_or_committed_job(self):
        key='a'*64;self.request('/claim-upload',key)
        self.request('/release-upload','b'*64)
        self.assertFalse(self.manager.accepting())
        result=self.request('/upload',key,photo())[1]
        self.request('/release-upload',key)
        self.assertEqual(self.manager.session_id,result['receipt'])
        self.assertFalse(self.manager.accepting())
    def test_status_tracks_turn_end_and_phone_can_start_again(self):
        key='e'*64;self.request('/claim-upload',key)
        jid=self.request('/upload',key,photo())[1]['receipt']
        self.assertFalse(self.request('/status/'+jid)[1]['closed'])
        self.manager.end_session()
        self.assertTrue(self.request('/status/'+jid)[1]['closed'])
        self.assertTrue(self.request('/health')[1]['accepting'])
        self.assertEqual(self.request('/claim-upload','f'*64)[0],200)
    def test_image_decode_does_not_block_health_or_operator_lock(self):
        key='a'*64;self.request('/claim-upload',key)
        started=threading.Event();proceed=threading.Event()
        from PIL import Image
        original=Image.open
        def slow(*args,**kwargs):
            started.set();proceed.wait(2);return original(*args,**kwargs)
        raw=photo()
        with patch('exhibition.queue_manager.Image.open',side_effect=slow):
            with concurrent.futures.ThreadPoolExecutor(1) as pool:
                pending=pool.submit(self.request,'/upload',key,raw)
                self.assertTrue(started.wait(1))
                try:
                    before=time.monotonic()
                    self.assertFalse(self.request('/health')[1]['accepting'])
                    self.assertLess(time.monotonic()-before,.5)
                finally:proceed.set()
                self.assertEqual(pending.result()[0],201)

    def test_operator_can_cancel_a_stuck_transfer_reservation(self):
        key='a'*64;self.request('/claim-upload',key)
        self.manager.end_session()
        self.assertTrue(self.manager.accepting())
        self.assertEqual(self.request('/upload',key,photo())[0],409)

    def test_pause_intake_does_not_stall_an_accepted_automatic_turn(self):
        from exhibition.tests.test_exhibition import FakeModels
        manager=Manager(self.config,FakeModels())
        jid=manager.submit(photo(),'physical-pre-entry')
        manager.action('pause',value=True)
        manager.tick()
        self.assertEqual(manager.jobs[jid]['status'],'completed')
        self.assertFalse(manager.accepting())

    def unlock_invitation(self, key):
        request=urllib.request.Request(self.url+'/unlock',headers={'X-Invitation':key,'Host':'telephone.brulab.eu'},method='POST')
        with urllib.request.urlopen(request) as response:
            self.assertEqual(response.status,204)
            cookie=response.headers['Set-Cookie']
            self.assertIn('HttpOnly',cookie)
            self.assertIn('SameSite=Strict',cookie)
            self.assertIn('Secure',cookie)
            return cookie.split(';')[0]

    def test_invitation_locks_all_upload_routes_until_nfc_unlock(self):
        self.config.invite_key='private-upload-only-invitation'
        with urllib.request.urlopen(self.url) as response:
            page=response.read()
            self.assertIn(b'Tap the exhibition NFC',page)
            self.assertNotIn(b'Choose Photo',page)
            self.assertNotIn(self.config.invite_key.encode(),page)
        for path in ('/health','/client.js','/upload-state','/status/'+'a'*32):
            self.assertEqual(self.request(path)[0],401)
        self.assertEqual(self.request('/claim-upload','a'*64)[0],401)
        self.assertEqual(self.request('/upload',None,photo())[0],401)
        cookie=self.unlock_invitation(self.config.invite_key)
        request=urllib.request.Request(self.url,headers={'Cookie':cookie})
        with urllib.request.urlopen(request) as response:self.assertIn(b'Choose Photo',response.read())
        request=urllib.request.Request(self.url+'/claim-upload',headers={'Cookie':cookie,'X-Upload-Key':'a'*64},method='POST')
        with urllib.request.urlopen(request) as response:self.assertTrue(json.load(response)['reserved'])
        request=urllib.request.Request(self.url+'/upload',photo(),headers={'Cookie':cookie,'X-Upload-Key':'a'*64,'X-Consent':'physical-pre-entry'})
        with urllib.request.urlopen(request) as response:self.assertEqual(response.status,201)

    def test_wrong_invitation_forged_expired_and_rotated_cookies_fail(self):
        self.config.invite_key='private-upload-only-invitation'
        with self.assertRaises(urllib.error.HTTPError) as error:self.unlock_invitation('wrong')
        self.assertEqual(error.exception.code,403)
        cookie=self.unlock_invitation(self.config.invite_key)
        def health(candidate):
            request=urllib.request.Request(self.url+'/health',headers={'Cookie':candidate})
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
            self.assertEqual(error.exception.code,401)
        health(cookie+'forged')
        health('telephone-visitor=1.'+'a'*64)
        self.config.invite_key='replacement-upload-only-invitation'
        health(cookie)
        self.assertIsNotNone(self.unlock_invitation(self.config.invite_key))

    def test_visitor_cookie_never_unlocks_operator_api(self):
        self.config.invite_key='private-upload-only-invitation'
        cookie=self.unlock_invitation(self.config.invite_key)
        private=BoundedServer(('127.0.0.1',0),handler_for(self.manager,True))
        thread=threading.Thread(target=private.serve_forever,daemon=True);thread.start()
        try:
            request=urllib.request.Request('http://127.0.0.1:'+str(private.server_port)+'/api/dashboard',headers={'Cookie':cookie,'X-Invitation':self.config.invite_key})
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
            self.assertEqual(error.exception.code,401)
        finally:private.shutdown();private.server_close();thread.join()

    def test_pc_invitation_is_saved_reused_and_can_be_replaced(self):
        from exhibition.pc_host import configure_invitation
        path=configure_invitation(self.config)
        first=self.config.invite_key
        self.assertIn('/#invite='+first,path.read_text())
        self.assertNotIn(first,repr(self.config))
        configure_invitation(self.config)
        self.assertEqual(self.config.invite_key,first)
        configure_invitation(self.config,rotate=True)
        self.assertNotEqual(self.config.invite_key,first)
        self.assertNotIn(first,path.read_text())

    def test_hdr_jpeg_is_accepted_over_http_and_metadata_reaches_operator(self):
        import io
        from PIL import Image
        out=io.BytesIO()
        Image.new('RGB',(32,24),'orange').save(out,'MPO',save_all=True,append_images=[Image.new('RGB',(8,6),'grey')])
        key='a'*64;self.request('/claim-upload',key)
        code,result=self.request('/upload',key,out.getvalue())
        self.assertEqual(code,201,result)
        job=self.manager.jobs[result['receipt']]
        self.assertEqual(job['upload_format'],'MPO')
        self.assertEqual((job['upload_width'],job['upload_height']),(32,24))
