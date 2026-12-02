import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from exhibition.config import Config
from exhibition.queue_manager import Manager
from exhibition.server import BoundedServer, handler_for
from exhibition.archive import digest, atomic


def photo(size=(30,20)):
    out=io.BytesIO();Image.new('RGB',size,'orange').save(out,'PNG');return out.getvalue()

class FakeModels:
    def __init__(self): self.seen=[];self.prompts=[];self.fail=False
    def generate(self,prompt,destination,settings,seed,log_path):
        self.prompts.append((prompt,seed));destination.write_bytes(photo((12,12)))
    def describe(self,raw,settings,seed):
        self.seen.append(raw)
        if self.fail: raise RuntimeError('Model failed')
        return 'Description '+str(len(self.seen))

class ExhibitionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();base=Path(self.temp.name)
        self.config=Config(base/'work',base/'archive',min_free_bytes=0,iterations=1)
        self.adapter=FakeModels();self.manager=Manager(self.config,self.adapter)
        self.servers=[]
    def tearDown(self):
        for server,thread in self.servers:
            server.shutdown();server.server_close();thread.join()
        self.temp.cleanup()
    def submit(self,raw=None): return self.manager.submit(raw or photo(),'physical-pre-entry')
    def run_job(self,raw=None):
        jid=self.submit(raw);self.manager.action('approve',jid);self.manager.tick();return jid
    def test_upload_only_never_constructs_models_or_processes_approved_queue(self):
        with patch('exhibition.queue_manager.Bridge') as bridge:
            manager=Manager(self.config,processing_enabled=False)
        bridge.assert_not_called()
        jid=manager.submit(photo(),'physical-pre-entry')
        manager.action('approve',jid)
        manager.tick()
        self.assertEqual(manager.jobs[jid]['status'],'queued')
        self.assertIsNone(manager.frame)
        restarted=Manager(self.config,self.adapter)
        restarted.tick()
        self.assertEqual(restarted.jobs[jid]['status'],'completed')

    def test_upload_only_entrypoint_does_not_start_or_check_ollama(self):
        from exhibition.launch import main
        args=['launch','--upload-only','--archive',str(self.config.archive),'--work',str(self.config.work)]
        with patch('sys.argv',args), patch('exhibition.launch.model_service') as models, patch('exhibition.launch.serve') as serve:
            main()
        models.assert_not_called()
        self.assertTrue(serve.call_args.args[1].upload_only)

    def test_retry_failed_first_frame_preserves_input_and_identity(self):
        self.adapter.fail=True
        jid=self.run_job()
        raw=(self.config.work/jid/'input.png').read_bytes()
        self.adapter.fail=False
        self.manager.action('retry',jid)
        self.assertEqual((self.config.work/jid/'input.png').read_bytes(),raw)
        self.manager.tick()
        self.assertEqual(self.manager.jobs[jid]['status'],'completed')
        self.assertEqual(len(self.manager.jobs),1)

    def test_retry_refuses_completed_frames(self):
        with patch('exhibition.bridge.archive_frame',side_effect=OSError('archive offline')):
            jid=self.run_job()
        with self.assertRaisesRegex(ValueError,'completed frames'):
            self.manager.action('retry',jid)

    def test_requires_consent_and_real_image(self):
        with self.assertRaises(ValueError): self.manager.submit(photo(),'no')
        with self.assertRaises(ValueError): self.manager.submit(b'bad','physical-pre-entry')
        self.assertEqual(self.manager.jobs,{})
    def test_orientation_and_metadata_are_normalized(self):
        output=io.BytesIO()
        im=Image.new('RGB',(30,20),'red')
        exif=Image.Exif();exif[274]=6;exif[315]='Private author'
        im.save(output,'JPEG',exif=exif)
        jid=self.submit(output.getvalue())
        with Image.open(self.config.work/jid/'input.png') as decoded:
            self.assertEqual(decoded.size,(20,30))
            self.assertEqual(dict(decoded.getexif()),{})
    def test_stop_commits_completed_interpretation_and_retains_source(self):
        describe=self.adapter.describe
        def stop_after_describe(*args):
            result=describe(*args);self.manager.stop.set();return result
        with patch.object(self.adapter,'describe',side_effect=stop_after_describe): jid=self.run_job()
        self.assertEqual(self.manager.jobs[jid]['status'],'stopped')
        self.assertTrue((self.config.archive/jid/'000001.json').is_file())
        self.assertTrue((self.config.work/jid/'input.png').is_file())
    def test_optional_heic_decoder(self):
        try:
            from pillow_heif import register_heif_opener
        except ImportError:
            self.skipTest('Optional HEIC decoder not installed')
        register_heif_opener()
        out=io.BytesIO();Image.new('RGB',(30,20),'red').save(out,'HEIF')
        jid=self.submit(out.getvalue())
        self.assertTrue((self.config.work/jid/'input.png').is_file())
    def test_multi_picture_jpeg_uses_primary_photo_not_auxiliary_image(self):
        output=io.BytesIO()
        primary=Image.new('RGB',(30,20),'red')
        auxiliary=Image.new('RGB',(8,6),'blue')
        exif=Image.Exif();exif[274]=6;exif[315]='Private author'
        primary.save(output,'MPO',save_all=True,append_images=[auxiliary],exif=exif)
        raw=output.getvalue()
        with Image.open(io.BytesIO(raw)) as image:
            self.assertEqual(image.format,'MPO')
            from PIL import ImageOps
            expected=ImageOps.exif_transpose(image).convert('RGB').tobytes()
        jid=self.submit(raw)
        with Image.open(self.config.work/jid/'input.png') as normalized:
            self.assertEqual(normalized.size,(20,30))
            self.assertEqual(normalized.tobytes(),expected)
            self.assertEqual(dict(normalized.getexif()),{})
        job=self.manager.jobs[jid]
        self.assertEqual((job['upload_format'],job['upload_width'],job['upload_height']),('MPO',30,20))
        self.assertEqual((job['normalized_width'],job['normalized_height']),(20,30))

    def test_48_megapixel_phone_photo_keeps_full_inference_resolution(self):
        out=io.BytesIO()
        large=Image.new('RGB',(8064,6048),'orange')
        large.save(out,'JPEG');large.close()
        jid=self.submit(out.getvalue())
        with Image.open(self.config.work/jid/'input.png') as normalized:
            self.assertEqual(normalized.size,(8064,6048))
        self.assertEqual(self.manager.jobs[jid]['upload_format'],'JPEG')

    def test_format_and_resolution_rejections_are_distinct(self):
        out=io.BytesIO();Image.new('RGB',(10,10)).save(out,'BMP')
        with self.assertRaisesRegex(ValueError,r'format \(BMP\)'):
            self.submit(out.getvalue())
        self.config.max_pixels=100
        with self.assertRaisesRegex(ValueError,'limit is'):
            self.submit(photo((20,20)))
        self.assertEqual(self.manager.jobs,{})

    def test_existing_model_service_is_not_stopped(self):
        from exhibition.launch import model_service
        with patch('prepare.local_json',return_value={}), patch('prepare.prepare'), patch('exhibition.launch.subprocess.Popen') as spawn:
            with model_service(self.config): pass
            spawn.assert_not_called()
    def test_owned_model_service_stops_on_setup_failure(self):
        from exhibition.launch import model_service
        with patch('prepare.local_json',side_effect=[OSError('not running'),{}]), patch('prepare.ollama_executable',return_value='/test/ollama'), patch('prepare.prepare',side_effect=RuntimeError('missing model')), patch('exhibition.launch.subprocess.Popen') as spawn:
            with self.assertRaises(RuntimeError):
                with model_service(self.config): pass
            spawn.return_value.terminate.assert_called_once()
            spawn.return_value.wait.assert_called_once()
    def test_concurrent_uploads_respect_capacity(self):
        self.config.queue_limit=3
        results=[]
        def submit():
            try: results.append(self.submit())
            except ValueError: pass
        threads=[threading.Thread(target=submit) for _ in range(10)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(len(set(results)),3)
        self.assertEqual(len(list(self.config.work.glob('*/job.json'))),3)
    def test_interrupted_upload_does_not_create_submission(self):
        import socket
        url=self.server();port=int(url.rsplit(':',1)[1])
        with socket.create_connection(('127.0.0.1',port),timeout=3) as sock:
            sock.sendall(b'POST /upload HTTP/1.0\r\nContent-Length: 100\r\nX-Consent: physical-pre-entry\r\n\r\nx')
            sock.shutdown(socket.SHUT_WR)
            self.assertIn(b'400',sock.recv(4096))
        self.assertFalse(self.manager.jobs)
    def test_queue_is_bounded(self):
        self.config.queue_limit=1;jid=self.submit()
        with self.assertRaises(ValueError): self.submit()
        self.manager.action('reject',jid);self.submit()
    def test_pause_and_moderation(self):
        jid=self.submit();self.manager.tick();self.assertEqual(self.adapter.seen,[])
        self.manager.action('pause',value=True)
        with self.assertRaises(ValueError): self.submit()
        self.manager.action('approve',jid);self.manager.tick();self.assertEqual(self.adapter.seen,[])
    def test_full_size_input_then_archive_resize_and_safe_cleanup(self):
        self.config.upload_edge=20;jid=self.run_job(photo((100,60)))
        self.assertEqual(Image.open(io.BytesIO(self.adapter.seen[0])).size,(100,60))
        out=self.config.archive/jid
        self.assertEqual(Image.open(io.BytesIO((out/'000001.webp').read_bytes())).size,(20,12))
        r=json.loads((out/'000001.json').read_text())
        self.assertEqual(r['inference_sha256'],digest(self.adapter.seen[0]))
        self.assertEqual(r['archive_sha256'],digest((out/'000001.webp').read_bytes()))
        self.assertFalse((self.config.work/jid/'input.png').exists())
        self.assertTrue(self.manager.jobs[jid]['cleaned'])
        self.assertIn('Description 1',(self.config.archive/'master_dataset.csv').read_text())
    def test_lossless_preserves_pixels_and_dimensions(self):
        self.config.lossless=True;self.config.upload_edge=2;jid=self.run_job()
        saved=Image.open(self.config.archive/jid/'000001.webp').convert('RGB')
        original=Image.open(io.BytesIO(self.adapter.seen[0])).convert('RGB')
        self.assertEqual(saved.size,original.size);self.assertEqual(saved.tobytes(),original.tobytes())
    def test_feedback_seeds_and_generated_dimensions(self):
        self.config.iterations=2
        with patch('exhibition.bridge.DEFAULTS',{'seed':42,'interval':0}): jid=self.run_job()
        self.assertEqual(self.adapter.prompts,[('Description 1',43)])
        self.assertEqual(Image.open(io.BytesIO((self.config.archive/jid/'000002.webp').read_bytes())).size,(12,12))
    def test_model_failure_keeps_input_and_does_not_compress(self):
        self.adapter.fail=True;jid=self.run_job()
        self.assertEqual(self.manager.jobs[jid]['status'],'error')
        self.assertTrue((self.config.work/jid/'input.png').exists())
        self.assertFalse((self.config.archive/jid/'000001.webp').exists())
    def test_archive_failure_recovery_without_reinference(self):
        with patch('exhibition.bridge.archive_frame',side_effect=OSError('offline drive')): jid=self.run_job()
        self.assertTrue((self.config.work/jid/'000001.png').exists())
        self.assertEqual(self.manager.jobs[jid]['status'],'error')
        self.manager.action('recover',jid);self.assertEqual(len(self.adapter.seen),1)
        self.manager.action('cleanup',jid);self.assertFalse((self.config.work/jid/'input.png').exists())
    def test_corrupt_archive_prevents_deletion(self):
        real=self.manager.action
        def perform(action,*args,**kw):
            if action=='cleanup': raise OSError('Keep test source')
            return real(action,*args,**kw)
        with patch.object(self.manager,'action',side_effect=perform): jid=self.run_job()
        self.manager.jobs[jid]['status']='completed'
        (self.config.archive/jid/'000001.webp').write_bytes(b'bad')
        with self.assertRaises(ValueError): self.manager.action('cleanup',jid)
        self.assertTrue((self.config.work/jid/'input.png').exists())
    def test_restart_marks_processing_interrupted(self):
        jid=self.submit();self.manager.jobs[jid]['status']='processing';self.manager.save(self.manager.jobs[jid])
        restarted=Manager(self.config,self.adapter)
        self.assertEqual(restarted.jobs[jid]['status'],'interrupted');restarted.tick();self.assertEqual(self.adapter.seen,[])
    def test_clear_removes_waiting_input(self):
        jid=self.submit();self.manager.action('clear')
        self.assertEqual(self.manager.jobs[jid]['status'],'rejected')
        self.assertFalse((self.config.work/jid/'input.png').exists())
    def test_pixel_byte_and_disk_limits(self):
        self.config.max_pixels=10
        with self.assertRaises(ValueError): self.submit()
        self.config.max_bytes=3
        with self.assertRaises(ValueError): self.submit()
        self.config.max_bytes=30000;self.config.max_pixels=1000;self.config.min_free_bytes=2**63
        with self.assertRaises(ValueError): self.submit()
    def test_config_separates_storage(self):
        with self.assertRaises(ValueError): Config(self.config.work,self.config.work/'archive')
    def test_atomic_failure_retains_previous_file(self):
        target=self.config.archive/'test.json';atomic(target,b'old')
        with patch('exhibition.archive.os.replace',side_effect=OSError('failure')):
            with self.assertRaises(OSError): atomic(target,b'new')
        self.assertEqual(target.read_bytes(),b'old');self.assertFalse(list(self.config.archive.glob('*.partial')))
    def server(self,private=False):
        server=BoundedServer(('127.0.0.1',0),handler_for(self.manager,private))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();self.servers.append((server,thread))
        return 'http://127.0.0.1:'+str(server.server_port)
    def request(self,url,data=None,headers=None):
        try: return urllib.request.urlopen(urllib.request.Request(url,data=data,headers=headers or {}),timeout=3)
        except urllib.error.HTTPError as error: return error
    def test_public_allowlist(self):
        url=self.server()
        for path in ['/api/dashboard','/api/admin','/api/start','/runs','/frame.png','/preview/x','/api/chat','/../app.py']:
            with self.request(url+path,headers={'Authorization':'Bearer '+self.manager.token}) as r: self.assertEqual(r.status,404,path)
        with self.request(url+'/api/action',b'{}') as r: self.assertEqual(r.status,404)
    def test_private_requires_token(self):
        url=self.server(True)
        with self.request(url+'/api/dashboard') as r: self.assertEqual(r.status,401)
        with self.request(url+'/api/dashboard',headers={'Authorization':'Bearer '+self.manager.token}) as r: self.assertEqual(r.status,200)
    def test_upload_and_receipt_redaction(self):
        url=self.server()
        with self.request(url+'/upload',photo(),{'X-Consent':'physical-pre-entry'}) as r:
            self.assertEqual(r.status,201);jid=json.load(r)['receipt']
        with self.request(url+'/status/'+jid) as r: self.assertEqual(json.load(r),{'status':'pending','closed':False})
    def test_http_size_and_rate_limits(self):
        url=self.server();self.config.max_bytes=3
        with self.request(url+'/upload',b'1234') as r: self.assertEqual(r.status,413)
        for _ in range(30):
            with self.request(url+'/upload',b'x') as r: self.assertEqual(r.status,400)
        with self.request(url+'/upload',b'x') as r: self.assertEqual(r.status,429)

if __name__=='__main__': unittest.main()
