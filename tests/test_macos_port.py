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


@unittest.skipUnless(sys.platform == 'darwin', 'Quartz cover image')
class CachedArtwork(unittest.TestCase):
    def test_file_replaces_placeholder_for_pause_and_tint(self):
        import tempfile
        import gi
        gi.require_version('Gtk', '3.0')
        from gi.repository import GdkPixbuf
        from platforms.images import CoverImage
        from PIL import Image

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'cover.png'
            Image.new('RGB', (34, 34), (11, 42, 75)).save(target)
            cover = CoverImage()
            self.addCleanup(cover.destroy)
            placeholder = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 34, 34)
            placeholder.fill(0x000000ff)
            cover.set_from_pixbuf(placeholder)
            cover.set_from_file(str(target))
            self.assertEqual(bytes(cover.get_pixbuf().get_pixels()[:3]), bytes((11, 42, 75)))
            cover.clear()
            self.assertIsNone(cover.get_pixbuf())


@unittest.skipUnless(sys.platform == 'darwin', 'Quartz shortcuts')
class DesktopKeys(unittest.TestCase):
    def test_stage_shortcuts(self):
        import gi
        gi.require_version('Gtk', '3.0')
        gi.require_version('Gdk', '3.0')
        from gi.repository import Gdk
        from types import SimpleNamespace
        from fullscreen import FullscreenPlayer
        stage = Mock(page='playing', position=30)
        stage.host.settings = None
        stage.album_shelf.showroom = None
        stage.album_shelf.cue_open = False
        stage.podcasts.video.mode = 'inline'
        stage.search_lens.get_mapped.return_value = False
        stage.window.get_focus.return_value = None
        stage.progress.get_sensitive.return_value = True
        stage.mashup_active.return_value = False
        stage.host.length = 100
        def press(name, state=0):
            event = SimpleNamespace(keyval=Gdk.keyval_from_name(name), state=state)
            self.assertTrue(FullscreenPlayer.on_key(stage, None, event))
        press('f', Gdk.ModifierType.CONTROL_MASK)
        press('f', Gdk.ModifierType.META_MASK)
        self.assertEqual(stage.open_track_search.call_count, 2)
        press('space')
        stage.action.assert_called_once_with('toggle')
        press('Right')
        stage.request_seek.assert_called_with(40)
        press('Left')
        stage.request_seek.assert_called_with(20)
        press('Escape')
        press('F11')
        self.assertEqual(stage.dismiss.call_count, 2)


class MusicKitVolumeTests(unittest.TestCase):
    def test_web_volume_mute_duck_and_detach(self):
        from platforms.macos.lamps import glow
        web = Mock(source='apple-music', webkit=True, enabled=True, state={'playerVolume': .42})
        control = PlayerVolume(Mock(), lambda: web)
        control.refresh('apple-music')
        self.assertTrue(control.available)
        self.assertEqual(control.volume, .42)
        control.set_volume(.6)
        control.set_ducking(.5)
        web.set_player_volume.assert_called_with(.3)
        self.assertNotEqual(glow(control, 1), glow(control, 2))
        control.toggle_mute()
        web.set_player_volume.assert_called_with(0.)
        self.assertFalse(any(glow(control, 2)))
        control.toggle_mute()
        web.set_player_volume.assert_called_with(.3)
        web.enabled = False
        web.mpv = None
        control.refresh(None)
        self.assertFalse(control.available)
        web.set_player_volume.reset_mock()
        control.set_volume(.8)
        web.set_player_volume.assert_not_called()
