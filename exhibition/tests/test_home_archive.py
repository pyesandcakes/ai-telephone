import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from exhibition.archive import sync_directory
from exhibition.config import Config
from exhibition.home_worker import worker_handler, choose_archive
from exhibition.queue_manager import Manager
from exhibition.remote import RemoteModels
from exhibition.server import BoundedServer
from exhibition.tests.test_exhibition import FakeModels, photo


class HomeArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name).resolve()
        self.pcwork=self.root/'pc-work';self.pcwork.mkdir()
        self.pcarchive=self.root/'pc-onedrive';self.pcarchive.mkdir()
        self.pcconfig=Config(self.pcwork,self.pcarchive,min_free_bytes=0)
        self.adapter=FakeModels();self.adapter.last_vision_options={'num_ctx':2048}
        self.key='test-private-worker-key-not-real'
        self.server=BoundedServer(('127.0.0.1',0),worker_handler(self.adapter,self.pcwork,self.key,{'gpu':'Fake CUDA'},self.pcconfig))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.configfile=self.root/'worker.json';self.configfile.write_text(json.dumps({'url':'http://127.0.0.1:'+str(self.server.server_port),'worker_token':self.key}))
        self.remote=RemoteModels(self.configfile);self.remote.remote_metadata()
        self.macconfig=Config(self.root/'mac-work',self.root/'mac-metadata',iterations=3,min_free_bytes=0,auto_accept=True,buffered=True,exclusive_session=True)
        self.manager=Manager(self.macconfig,self.remote)
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def run_job(self):
        jid=self.manager.submit(photo(),'physical-pre-entry');self.manager.tick();return jid
    def test_pc_owns_archive_mac_has_no_webp_and_button_logs_return_to_pc(self):
        jid=self.run_job();job=self.manager.jobs[jid]
        self.assertEqual(job['status'],'completed',job.get('error'))
        self.assertEqual(len(list((self.pcarchive/jid).glob('*.webp'))),3)
        self.assertFalse(list(self.macconfig.archive.rglob('*.webp')))
        self.assertTrue((self.pcarchive/'master_dataset.csv').is_file())
        record=json.loads((self.pcarchive/jid/'000001.json').read_text())
        self.assertEqual(record['quality'],92)
        self.manager.action('reveal');self.manager.last_press=0;self.manager.action('reveal')
        self.manager.action('end')
        self.assertTrue((self.pcarchive/jid/'interaction.jsonl').is_file())
        self.assertFalse(list((self.macconfig.work/jid).glob('*.png')))
        self.assertTrue(self.manager.accepting())
    def test_corrupt_pc_archive_blocks_mac_cleanup_even_after_prior_verification(self):
        jid=self.run_job()
        self.remote.verify_archive(jid,1)
        (self.pcarchive/jid/'000001.webp').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):self.manager.action('end')
        self.assertTrue((self.macconfig.work/jid/'input.png').exists())
    def test_failed_vision_is_not_archived(self):
        self.adapter.fail=True;jid=self.run_job()
        self.assertEqual(self.manager.jobs[jid]['status'],'error')
        self.assertFalse(list(self.pcarchive.rglob('*.webp')))
        self.assertTrue((self.macconfig.work/jid/'input.png').exists())
    def test_archived_frame_is_idempotent_when_rpc_metadata_changes(self):
        from app import DEFAULTS
        self.remote.job_id='a'*32
        context={'job':{'id':'a'*32,'iterations':1},'iteration':1,'input':'','source':'upload','seconds_before_vision':0}
        self.remote.frame_context=context
        self.remote.describe(photo(),DEFAULTS,42)
        self.remote.frame_context={**context,'seconds_before_vision':2}
        self.remote.describe(photo(),DEFAULTS,42)
        self.assertEqual(len(self.adapter.seen),1)
        self.assertEqual(len(list((self.pcarchive/('a'*32)).glob('*.webp'))),1)
    def test_pc_archive_choice_is_remembered(self):
        chosen=choose_archive(self.pcwork,self.pcarchive)
        self.assertEqual(chosen,self.pcarchive)
        with patch('builtins.input',side_effect=AssertionError('Should not prompt')):
            self.assertEqual(choose_archive(self.pcwork),self.pcarchive)
    def test_windows_directory_sync_is_skipped(self):
        with patch('exhibition.archive.os.open') as opened,patch('exhibition.archive.os.name','nt'):
            sync_directory(self.pcarchive)
        opened.assert_not_called()

if __name__=='__main__':unittest.main()
