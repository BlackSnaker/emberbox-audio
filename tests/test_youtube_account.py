import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import youtube_account as account
from youtube_audio import YouTubeAudio


class AccountTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile=Path(folder.name)/'test session'
        self.enterContext(patch.object(account,'PROFILE',self.profile))
        self.launch=self.enterContext(patch.object(account.subprocess,'Popen'))
        self.enterContext(patch.object(account.GLib,'timeout_add',return_value=1))
        self.updated=Mock()
        self.login=account.YouTubeAccount(Mock(),self.updated)

    def test_isolated_session_reused_then_removed(self):
        self.login.connect()
        self.login.connect()
        self.launch.assert_called_once()
        self.assertIn(str(self.profile),self.launch.call_args.args[0])
        self.assertEqual(self.profile.stat().st_mode & 0o777,0o700)
        (self.profile/'cookies.sqlite').touch()
        self.assertFalse(account.browser_profile())
        self.launch.return_value.poll.return_value=0
        self.assertFalse(self.login._poll())
        self.updated.assert_called_once_with(True)
        player=YouTubeAudio(Mock(),persistent=False)
        self.assertIn('firefox:'+str(self.profile),player.player_options()['ytdl_raw_options'])
        player.media_tags=False
        self.assertNotIn('cookies-from-browser',player.player_options()['ytdl_raw_options'])
        self.login.disconnect()
        self.updated.assert_called_with(False)
        self.assertFalse(self.profile.exists())
        self.assertFalse(account.browser_profile())

    def test_failed_launch_does_not_activate(self):
        self.launch.side_effect=OSError()
        self.login.connect()
        self.assertTrue(self.login.error)
        self.assertFalse(account.browser_profile())
        self.updated.assert_not_called()

    def test_does_not_adopt_unrelated_profile(self):
        self.profile.mkdir()
        (self.profile/'cookies.sqlite').touch()
        self.login.connect()
        self.launch.assert_not_called()
        self.login.disconnect()
        self.assertTrue(self.profile.exists())
