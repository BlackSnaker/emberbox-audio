import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from platforms.macos import directories, LocalSessions, PlayerVolume


class MacPort(unittest.TestCase):
    def test_directories(self):
        support, cache, logs = directories('/Users/Test User')
        root = Path('/Users/Test User/Library')
        self.assertEqual((support, cache, logs), tuple(root / name / 'Ember'
                         for name in ('Application Support', 'Caches', 'Logs')))

    def test_session_poll_stops_on_close(self):
        changed = Mock()
        sessions = LocalSessions(changed)
        sessions.poll()
        sessions.close()
        sessions.poll()
        changed.assert_called_once_with([])

    def test_volume_follows_player(self):
        transport = Mock()
        volume = PlayerVolume(Mock(), lambda: transport)
        volume.set_volume(.4)
        volume.refresh('local')
        transport.mpv.command_async.assert_any_call('set', 'volume', '40.0')
        volume.toggle_mute()
        transport.mpv.command_async.assert_called_with('set', 'mute', 'yes')
        old = transport.mpv
        old.reset_mock()
        transport.mpv = None
        volume.refresh(None)
        volume.set_volume(.9)
        self.assertFalse(volume.available)
        old.command_async.assert_not_called()
