"""Exercise the real widget, fullscreen and shutdown with a disposable profile."""
import os
import sys
import tempfile
import traceback

profile = tempfile.TemporaryDirectory()
os.environ['HOME'] = profile.name
from widget import Widget, Gtk, GLib
from platforms.macos import landscape

errors = []


def failed(*exc):
    errors.append(exc)
    traceback.print_exception(*exc)


sys.excepthook = failed
app = Widget()


def exercise():
    assert app.window.get_mapped()
    monitor = landscape(app.window.get_display())
    bounds = monitor.get_geometry()
    x, y = app.window.get_position()
    assert bounds.x <= x < bounds.x + bounds.width
    assert bounds.y <= y < bounds.y + bounds.height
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
        stage = app.fullscreen
        bounds = landscape(stage.window.get_display()).get_geometry()
        assert tuple(stage.window.get_size()) == (bounds.width, bounds.height)
        from platforms.macos.gl_area import NoAcceleratedFormat
        if isinstance(stage.reveal.area.get_error(), NoAcceleratedFormat):
            assert stage.reveal.fallback and not stage.reveal.driver
            assert stage.layout.get_opacity() > .99
            print('Cairo fallback completed without accelerated CGL')
        elif stage.window.get_settings().get_property('gtk-enable-animations'):
            assert stage.reveal.driver and not stage.reveal.fallback, stage.reveal.error
            assert stage.motion_image.driver and stage.cover_change.surface.driver
            assert stage.artist_view.entrance.driver
        nav = stage.glass_navigation
        x, y = nav.translate_coordinates(stage.header, 0, 0)
        assert y >= 0 and y + nav.get_allocated_height() <= stage.header.get_allocated_height()
        assert abs(2*x + nav.get_allocated_width() - stage.header.get_allocated_width()) <= 2
        print('Listening room', app.fullscreen.window.get_size(), flush=True)
    finally:
        app.quit()
    return False


GLib.timeout_add(5000, exercise)
GLib.timeout_add(9500, finish)
GLib.timeout_add(18000, lambda: (errors.append('timeout'), Gtk.main_quit(), False)[-1])
Gtk.main()
sys.exit(bool(errors) or not app.resources_closed)
