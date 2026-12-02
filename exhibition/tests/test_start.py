import io
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from exhibition import start
from exhibition.inference_lock import exclusive


class StartTests(unittest.TestCase):
    def setUp(self):
        prefs=patch('exhibition.settings.load',return_value={})
        prefs.start();self.addCleanup(prefs.stop)
        tunnel=patch('exhibition.settings.tunnel_arguments',return_value=[])
        tunnel.start()
        self.addCleanup(tunnel.stop)

    def test_menu_reprompts_and_accepts_all_three_options(self):
        for selection in ('1', '2', '3'):
            with patch('builtins.input', side_effect=['wrong', selection]), patch('sys.stdout', new=io.StringIO()):
                self.assertEqual(start.choose(), selection)
        with patch('builtins.input', side_effect=EOFError), patch('sys.stdout', new=io.StringIO()):
            self.assertIsNone(start.choose())

    def test_original_option_uses_original_bootstrap_without_archive_prompt(self):
        with patch('exhibition.start.subprocess.call', return_value=0) as call, patch('exhibition.start.archive_folder') as folder:
            self.assertEqual(start.run('1'), 0)
        folder.assert_not_called()
        self.assertEqual(call.call_args.args[0][1], str(start.BASE / 'launch.py'))

    def test_cancelled_folder_starts_nothing(self):
        with patch('exhibition.start.archive_folder', return_value=None), patch('exhibition.start.subprocess.call') as call:
            self.assertEqual(start.run('3'), 0)
        call.assert_not_called()

    def test_failed_setup_does_not_start_either_app(self):
        with patch('exhibition.start.archive_folder', return_value='/test/archive'), patch('exhibition.start.subprocess.call', return_value=1), patch('exhibition.start.supervise') as supervise:
            self.assertEqual(start.run('3'), 1)
        supervise.assert_not_called()

    def test_uploader_and_both_preserve_archive_and_tunnel_settings(self):
        for selection, count in [('2', 1), ('3', 2)]:
            with patch('exhibition.settings.tunnel_arguments',return_value=['--tunnel-config','/test/tunnel.yml']), patch.dict(os.environ, {'EXHIBITION_TUNNEL_CONFIG':'/test/tunnel.yml'}, clear=True), patch('exhibition.start.archive_folder', return_value='/test/archive'), patch('exhibition.start.subprocess.call', return_value=0), patch('exhibition.start.uploader_python', return_value='/test/python'), patch('launch.choose_environment', return_value=Path('/test/python')), patch('exhibition.start.supervise', return_value=0) as supervise:
                self.assertEqual(start.run(selection), 0)
            commands, env = supervise.call_args.args
            self.assertEqual(len(commands), count)
            self.assertEqual(env['EXHIBITION_ARCHIVE'], '/test/archive')
            self.assertIn('/test/tunnel.yml', commands[-1])
            self.assertEqual('EXHIBITION_INFERENCE_LOCK' in env, selection == '3')
            self.assertEqual('--upload-only' in commands[-1], selection == '2')

    def test_uploader_option_skips_all_model_setup(self):
        with patch('exhibition.start.archive_folder', return_value='/test/archive'), patch('exhibition.start.uploader_python', return_value='/test/python'), patch('exhibition.start.subprocess.call') as setup, patch('exhibition.start.supervise', return_value=0) as supervise:
            self.assertEqual(start.run('2'), 0)
        setup.assert_not_called()
        self.assertIn('--upload-only', supervise.call_args.args[0][0])

    def test_uploader_environment_installs_only_image_dependencies_when_needed(self):
        with patch('launch.choose_environment',return_value=Path('/test/python')), patch('exhibition.start.subprocess.run',return_value=Mock(returncode=1)), patch('launch.run') as install:
            self.assertEqual(start.uploader_python(),'/test/python')
        command=install.call_args.args[0]
        self.assertEqual(command[:4],['/test/python','-m','pip','install'])
        self.assertEqual(command[-1], start.BASE / 'exhibition/requirements-upload.txt')

    def test_remote_both_mode_never_sets_up_local_models(self):
        with patch('pathlib.Path.read_text',return_value='{"mode":"legacy-worker"}'), patch('exhibition.settings.load',return_value={'worker_config':'/test/worker.json'}), patch('exhibition.start.archive_folder',return_value='/test/archive'), patch('exhibition.start.uploader_python',return_value='/test/python'), patch('exhibition.start.subprocess.call') as setup, patch('exhibition.start.supervise',return_value=0) as supervise:
            self.assertEqual(start.run('3'),0)
        setup.assert_not_called()
        commands,env=supervise.call_args.args
        self.assertEqual(len(commands),1)
        self.assertIn('--worker-config',commands[0])
        self.assertNotIn('--upload-only',commands[0])

    def test_pc_host_profile_starts_only_thin_client_no_archive_tunnel_or_models(self):
        with patch('pathlib.Path.read_text',return_value='{"mode":"pc-host"}'), patch('exhibition.settings.load',return_value={'worker_config':'/test/host.json'}), patch('exhibition.start.archive_folder') as folder, patch('exhibition.settings.tunnel_arguments') as tunnel, patch('exhibition.start.uploader_python') as setup, patch('exhibition.start.subprocess.call',return_value=0) as call:
            self.assertEqual(start.run('3'),0)
        folder.assert_not_called();tunnel.assert_not_called();setup.assert_not_called()
        self.assertIn('exhibition.display_client',call.call_args.args[0])

    def test_pc_host_uploader_option_opens_site_without_mac_services(self):
        with patch('pathlib.Path.read_text',return_value='{"mode":"pc-host"}'), patch('exhibition.settings.load',return_value={'worker_config':'/test/host.json'}), patch('webbrowser.open') as browser, patch('exhibition.start.subprocess.call') as call, patch('exhibition.settings.tunnel_arguments') as tunnel:
            self.assertEqual(start.run('2'),0)
        browser.assert_called_once_with('https://telephone.brulab.eu');call.assert_not_called();tunnel.assert_not_called()

    def test_second_app_failure_stops_first_app(self):
        first = Mock()
        first.poll.return_value = None
        second = Mock()
        second.poll.return_value = 1
        with patch('exhibition.start.subprocess.Popen', side_effect=[first, second]), patch('sys.stdout', new=io.StringIO()):
            self.assertEqual(start.supervise([['first'], ['second']], {}), 1)
        first.send_signal.assert_called_once_with(start.signal.SIGINT)
        first.wait.assert_called_once()
        second.send_signal.assert_not_called()

    def test_startup_exception_stops_already_started_app(self):
        first = Mock()
        first.poll.return_value = None
        with patch('exhibition.start.subprocess.Popen', side_effect=[first, OSError('cannot start')]), patch('sys.stdout', new=io.StringIO()):
            with self.assertRaises(OSError): start.supervise([['first'], ['second']], {})
        first.send_signal.assert_called_once_with(start.signal.SIGINT)
        first.wait.assert_called_once()

    def test_model_lock_prevents_overlap_and_releases_after_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / 'inference.lock'
            active = 0
            peak = 0
            mutex = threading.Lock()
            def inference():
                nonlocal active, peak
                with exclusive(lock):
                    with mutex:
                        active += 1
                        peak = max(peak, active)
                    time.sleep(.02)
                    with mutex: active -= 1
            threads = [threading.Thread(target=inference) for _ in range(4)]
            for t in threads: t.start()
            for t in threads: t.join()
            self.assertEqual(peak, 1)
            with self.assertRaises(RuntimeError):
                with exclusive(lock): raise RuntimeError('failed inference')
            with exclusive(lock): pass

    def test_mac_package_contains_menu_and_excludes_python_caches(self):
        import stat
        import zipfile
        from build_downloads import build
        with tempfile.TemporaryDirectory() as folder:
            archive = build('Mac', Path(folder))
            with zipfile.ZipFile(archive) as package:
                self.assertIn('AI-Telephone/exhibition/start.py', package.namelist())
                self.assertIn('AI-Telephone/exhibition/inference_lock.py', package.namelist())
                self.assertFalse(any('__pycache__' in name for name in package.namelist()))
                info = package.getinfo('AI-Telephone/Start-AI-Telephone.command')
                self.assertTrue((info.external_attr >> 16) & stat.S_IXUSR)
                self.assertNotIn('AI-Telephone/Start-Exhibition.command', package.namelist())

    def test_mac_entrypoint_shows_menu_and_exits_on_closed_input(self):
        result = subprocess.run(['bash', str(start.BASE / 'Start-AI-Telephone.command')], input='', text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        labels = ('Standalone AI Telephone on this Mac', 'Open PC upload website', 'Exhibition screens and button') if 'paired with home PC' in result.stdout else ('AI Telephone only', 'Exhibition uploader only', 'Both')
        for label in labels:
            self.assertIn(label, result.stdout)


if __name__ == '__main__': unittest.main()
