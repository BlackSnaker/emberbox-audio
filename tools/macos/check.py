"""Run inside the same environment as the widget, in a graphical session."""
import shutil
import ssl
import sys
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk
import widget
from graphics import check


def graphics():
    display = Gdk.Display.get_default()
    if not display or 'Quartz' not in display.__gtype__.name:
        raise SystemExit('A logged-in Quartz session is required')
    print(display.__gtype__.name, 'scale', display.get_primary_monitor().get_scale_factor())
    check()


if __name__ == '__main__':
    graphics()
    context = ssl.create_default_context()
    if not context.get_ca_certs() and not ssl.get_default_verify_paths().capath:
        raise SystemExit('Missing HTTPS trust store for artwork')
    import mpv
    from keyring.backends.macOS import Keyring
    print('Keychain priority', Keyring.priority)
    for name in ('ffmpeg', 'ffprobe', 'yt-dlp', 'deno'):
        if not shutil.which(name):
            raise SystemExit('Missing ' + name)
    print('Ember dependencies OK')
