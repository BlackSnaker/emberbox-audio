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


class LandscapeTests(unittest.TestCase):
    def test_skip_portrait_primary_when_landscape_available(self):
        from platforms.macos import landscape
        portrait, wide, display = Mock(), Mock(), Mock()
        portrait.get_geometry.return_value = Mock(width=1080, height=1920)
        wide.get_geometry.return_value = Mock(width=1920, height=1080)
        display.get_primary_monitor.return_value = portrait
        display.get_n_monitors.return_value = 2
        display.get_monitor.side_effect = [portrait, wide]
        self.assertIs(landscape(display), wide)
        display.get_n_monitors.return_value = 1
        display.get_monitor.side_effect = [portrait]
        self.assertIs(landscape(display), portrait)
