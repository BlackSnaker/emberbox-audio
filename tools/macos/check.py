"""Run inside the same environment as the widget, in a graphical session."""
import shutil
import sys
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk
import widget
from reveal_gl import RevealGL
from artist_reveal import ArtistDriver
from cover_ripple_gl import CoverRippleGL
from mirror_pan_gl import MirrorPanGL


def graphics():
    display = Gdk.Display.get_default()
    if not display or 'Quartz' not in display.__gtype__.name:
        raise SystemExit('A logged-in Quartz session is required')
    window = Gtk.Window()
    area = Gtk.GLArea()
    area.set_required_version(3, 2)
    window.add(area)
    window.realize()
    print(display.__gtype__.name, 'scale', window.get_scale_factor())
    try:
        area.realize()
        area.make_current()
        if area.get_error():
            print('GL unavailable, GTK/Cairo fallback:', area.get_error(), file=sys.stderr)
            return
        for driver in (RevealGL, ArtistDriver, CoverRippleGL, MirrorPanGL):
            program = driver()
            print(driver.__name__, program.renderer)
            program.close()
    finally:
        window.destroy()


if __name__ == '__main__':
    graphics()
    import mpv
    from keyring.backends.macOS import Keyring
    print('Keychain priority', Keyring.priority)
    for name in ('ffmpeg', 'ffprobe', 'yt-dlp', 'deno'):
        if not shutil.which(name):
            raise SystemExit('Missing ' + name)
    print('Ember dependencies OK')
