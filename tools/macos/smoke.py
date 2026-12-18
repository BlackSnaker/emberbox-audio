"""Exercise the real widget, fullscreen and shutdown with a disposable profile."""
import os
import sys
import tempfile
import traceback

profile = tempfile.TemporaryDirectory()
os.environ['HOME'] = profile.name
from widget import Widget, Gtk, GLib

errors = []


def failed(*exc):
    errors.append(exc)
    traceback.print_exception(*exc)


sys.excepthook = failed
app = Widget()


def exercise():
    assert app.window.get_mapped()
    assert app.source == 'local'
    print('Widget', app.window.get_size(), app.window.get_scale_factor(), flush=True)
    if app.welcome:
        app.welcome.destroy()
    app.show_fullscreen()
    return False


def finish():
    try:
        assert app.fullscreen and app.fullscreen.window.get_mapped()
        assert not app.fullscreen.reveal.active and app.fullscreen.layout.get_mapped()
        print('Listening room', app.fullscreen.window.get_size(), flush=True)
    finally:
        app.quit()
    return False


GLib.timeout_add(5000, exercise)
GLib.timeout_add(9500, finish)
GLib.timeout_add(18000, lambda: (errors.append('timeout'), Gtk.main_quit(), False)[-1])
Gtk.main()
sys.exit(bool(errors) or not app.resources_closed)
