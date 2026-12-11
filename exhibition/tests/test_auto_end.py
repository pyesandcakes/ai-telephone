"""The host owns the final viewing window, even with operator browsers closed."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from exhibition.config import Config
from exhibition.queue_manager import Manager
from exhibition.tests.test_exhibition import FakeModels, photo


class AutoEndTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.config = Config(root/'work', root/'archive', iterations=3,
                             min_free_bytes=0, auto_accept=True,
                             buffered=True, exclusive_session=True)
        self.manager = Manager(self.config, FakeModels())
        self.jid = self.manager.submit(photo(), 'physical-pre-entry')
        with patch('exhibition.bridge.DEFAULTS', {'seed':42, 'interval':0}):
            self.manager.tick()
        self.job = self.manager.jobs[self.jid]

    def tearDown(self):
        self.temp.cleanup()

    def reveal_all(self):
        self.manager.last_press = 0
        self.manager.reveal()
        self.manager.last_press = 0
        self.manager.reveal()

    def test_forty_five_seconds_after_gallery_and_not_just_generation(self):
        self.assertNotIn('auto_end_at', self.job)
        with patch('exhibition.queue_manager.time.time', return_value=100):
            self.reveal_all()
            self.assertTrue(self.job['recap_pending'])
            self.assertNotIn('auto_end_at', self.job)
        with patch('exhibition.queue_manager.time.time', return_value=105):
            self.manager.complete_recap(self.jid)
            self.assertEqual(self.job['auto_end_at'], 150)
        for clock in (110, 149.99):
            with patch('exhibition.queue_manager.time.time', return_value=clock):
                self.manager.tick()
                self.assertEqual(self.manager.session_id, self.jid)
                self.assertEqual(self.job['auto_end_at'], 150)
        with patch('exhibition.queue_manager.time.time', return_value=150):
            self.manager.tick()
        self.assertIsNone(self.manager.session_id)
        self.assertTrue(self.job['session_closed'])
        self.assertTrue(self.manager.accepting())
        self.assertTrue((self.config.archive/self.jid/'000003.webp').exists())

    def test_operator_can_end_before_deadline(self):
        self.reveal_all()
        result = self.manager.end_session()
        self.assertTrue(result['ended'])
        self.manager.tick()
        self.assertIsNone(self.manager.session_id)

    def test_restart_keeps_deadline(self):
        with patch('exhibition.queue_manager.time.time', return_value=100):
            self.reveal_all()
            self.manager.complete_recap(self.jid)
        restored = Manager(self.config, processing_enabled=False)
        with patch('exhibition.queue_manager.time.time', return_value=105):
            restored.tick()
            self.assertEqual(restored.jobs[self.jid]['auto_end_at'], 145)
            self.assertEqual(restored.session_id, self.jid)
        with patch('exhibition.queue_manager.time.time', return_value=150):
            restored.tick()
            self.assertIsNone(restored.session_id)

    def test_single_image_and_final_generation_still_processing(self):
        self.job.update(status='processing', ready_frames=1, revealed=1)
        self.manager.arm_auto_end(self.job)
        self.assertNotIn('auto_end_at', self.job)
        self.job['status'] = 'completed'
        with patch('exhibition.queue_manager.time.time', return_value=200):
            self.manager.tick()
        self.assertNotIn('auto_end_at', self.job)
        with patch('exhibition.queue_manager.time.time', return_value=203):
            self.manager.complete_recap(self.jid)
        self.assertEqual(self.job['auto_end_at'], 248)

    def test_ack_requires_finished_sequence_and_duplicate_does_not_extend(self):
        with self.assertRaises(ValueError):
            self.manager.complete_recap(self.jid)
        self.reveal_all()
        with patch('exhibition.queue_manager.time.time', return_value=100):
            self.manager.complete_recap(self.jid)
        with patch('exhibition.queue_manager.time.time', return_value=120):
            self.assertTrue(self.manager.complete_recap(self.jid)['already_applied'])
        self.assertEqual(self.job['auto_end_at'], 145)
        with self.assertRaises(ValueError):
            self.manager.complete_recap('f'*32)

    def test_waiting_for_gallery_survives_restart(self):
        self.reveal_all()
        restored = Manager(self.config, processing_enabled=False)
        restored.tick()
        self.assertTrue(restored.jobs[self.jid]['recap_pending'])
        self.assertNotIn('auto_end_at', restored.jobs[self.jid])
        self.assertEqual(restored.session_id, self.jid)


if __name__ == '__main__':
    unittest.main()
