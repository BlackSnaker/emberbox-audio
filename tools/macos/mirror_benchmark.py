"""Time Mirrorball in the real player, including local FLAC and spectrum decoding."""
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile
import time
from unittest.mock import patch

profile = tempfile.TemporaryDirectory()
os.environ['HOME'] = profile.name
from widget import Widget, Gtk, GLib
import mpv

folder = Path(profile.name)
track = folder / 'Mirrorball.flac'
subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                'anoisesrc=color=pink:duration=60:seed=42', str(track)], check=True)
shutil.copyfile(Path(__file__).resolve().parents[2] / 'assets/demo-cover.png', folder / 'cover.png')
player = mpv.MPV


def silent_player(**options):
    options['ao'] = 'null'
    return player(**options)


def wait(milliseconds):
    loop = GLib.MainLoop()
    GLib.timeout_add(milliseconds, loop.quit)
    loop.run()


def measure(app):
    stage = app.fullscreen
    layer = stage.winter_surface.mirror.facets
    area = layer.gl
    window = stage.window
    screen = window.get_display().get_monitor_at_window(window.get_window())
    bounds = screen.get_geometry()
    assert bounds.width > bounds.height, 'Expected a landscape display'
    assert layer.driver and area.transfer, 'Expected accelerated Mirrorball'
    assert app.local_audio.loaded and max(app.meter.levels) > 0
    print(layer.driver.renderer, area.size, 'scale', area.pixel_scale, flush=True)
    clock = window.get_frame_clock()
    frames = []
    last = layer.draws

    def painted(*_):
        nonlocal last
        if layer.draws != last:
            frames.append(time.perf_counter())
            last = layer.draws

    after = clock.connect('after-paint', painted)
    position = app.local_audio.position
    try:
        wait(15000)
    finally:
        clock.disconnect(after)
    assert app.local_audio.position - position > 14
    assert len(frames) > 2 and area.transfer and layer.driver
    times = [(b-a)*1000 for a,b in zip(frames, frames[1:])]
    print(len(times), 'intervals', round(1000/statistics.mean(times), 2), 'fps',
          'p95', round(statistics.quantiles(times, n=100)[94], 2), 'ms',
          'max', round(max(times), 2), 'ms', 'over 25 ms', sum(t > 25 for t in times),
          flush=True)


with patch.object(mpv, 'MPV', silent_player):
    app = Widget()
    try:
        wait(3600)
        if app.welcome:
            app.welcome.destroy()
        app.local_library.import_paths([track])
        app.local_audio.play(next(iter(app.local_library.items.values())))
        wait(1500)
        app.show_fullscreen()
        wait(1800)
        app.appearance.set_theme('mirrorball')
        wait(4000)
        measure(app)
    finally:
        GLib.idle_add(app.quit)
        Gtk.main()
