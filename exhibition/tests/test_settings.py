import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from exhibition import settings, start
from exhibition.launch import tunnel_command


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.config=self.root/'private-settings'
        self.archive=self.root/'archive';self.archive.mkdir()
        patcher=patch('exhibition.settings.directory',return_value=self.config)
        patcher.start();self.addCleanup(patcher.stop)
        env=patch.dict(os.environ,{},clear=True)
        env.start();self.addCleanup(env.stop)

    def test_selected_folder_is_saved_and_reused_without_picker(self):
        picker=Mock(returncode=0,stdout=str(self.archive))
        with patch('exhibition.start.subprocess.run',return_value=picker) as choose:
            self.assertEqual(start.archive_folder(),str(self.archive))
            self.assertEqual(start.archive_folder(),str(self.archive))
        self.assertEqual(choose.call_count,1)
        self.assertEqual(settings.load()['archive'],str(self.archive))

    def test_missing_saved_folder_prompts_and_force_can_change_folder(self):
        settings.update(archive=str(self.root/'gone'))
        with patch('exhibition.start.subprocess.run',return_value=Mock(returncode=0,stdout=str(self.archive))) as picker:
            start.archive_folder()
            start.archive_folder(force=True)
        self.assertEqual(picker.call_count,2)

    def test_folder_cancellation_preserves_preferences(self):
        settings.update(archive=str(self.archive))
        with patch('exhibition.start.subprocess.run',return_value=Mock(returncode=1)):
            self.assertIsNone(start.archive_folder(force=True))
        self.assertEqual(settings.load()['archive'],str(self.archive))

    def test_private_token_is_saved_separately_and_future_launch_does_not_prompt(self):
        fake='test-token-not-a-real-credential-1234567890'
        with patch('exhibition.settings.getpass.getpass',return_value=fake) as prompt:
            args=settings.tunnel_arguments()
            self.assertEqual(settings.tunnel_arguments(),args)
        self.assertEqual(prompt.call_count,1)
        file=Path(args[1])
        self.assertEqual(file.read_text(),fake)
        self.assertNotIn(fake,(self.config/'settings.json').read_text())
        self.assertEqual(stat.S_IMODE(file.stat().st_mode),0o600)
        self.assertEqual(stat.S_IMODE(self.config.stat().st_mode),0o700)
        self.assertEqual(stat.S_IMODE((self.config/'settings.json').stat().st_mode),0o600)

    def test_external_tunnel_choice_is_remembered(self):
        with patch('exhibition.settings.getpass.getpass',return_value='') as prompt:
            self.assertEqual(settings.tunnel_arguments(),[])
            self.assertEqual(settings.tunnel_arguments(),[])
        self.assertEqual(prompt.call_count,1)

    def test_full_install_command_is_not_saved_as_token(self):
        with patch('exhibition.settings.getpass.getpass',return_value='cloudflared tunnel run --token fake-token'):
            with self.assertRaises(RuntimeError):settings.tunnel_arguments()
        self.assertFalse((self.config/'cloudflare.token').exists())

    def test_environment_overrides_are_not_saved(self):
        with patch.dict(os.environ,{'EXHIBITION_TUNNEL_CONFIG':'/test/tunnel.yml'}):
            self.assertEqual(settings.tunnel_arguments(),['--tunnel-config','/test/tunnel.yml'])
        self.assertEqual(settings.load(),{})

    def test_invalid_preferences_are_not_overwritten(self):
        self.config.mkdir();(self.config/'settings.json').write_text('bad')
        with self.assertRaises(RuntimeError):settings.update(archive='new')
        self.assertEqual((self.config/'settings.json').read_text(),'bad')

    def test_remote_tunnel_command_uses_file_not_raw_token_and_handles_spaces(self):
        file=self.root/'token with spaces.txt';file.write_text('fake-secret')
        args=SimpleNamespace(tunnel_config=None,tunnel_token_file=file)
        with patch('exhibition.launch.shutil.which',return_value='/test/cloudflared'):
            command=tunnel_command(args)
        self.assertEqual(command,['/test/cloudflared','tunnel','run','--token-file',str(file)])
        self.assertNotIn('fake-secret',str(command))

    def test_missing_token_file_fails_before_tunnel_start(self):
        args=SimpleNamespace(tunnel_config=None,tunnel_token_file=self.root/'missing')
        with patch('exhibition.launch.shutil.which',return_value='/test/cloudflared'):
            with self.assertRaisesRegex(RuntimeError,'missing'):tunnel_command(args)

if __name__=='__main__':unittest.main()
