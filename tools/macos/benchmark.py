"""Measure GTK after-paint intervals, not display scanout. No screen captures."""
import os
import statistics
import sys
import tempfile
import time

profile = tempfile.TemporaryDirectory()
os.environ['HOME'] = profile.name
from widget import Widget, Gtk, GLib

app = Widget()
samples = []
runs = []
failed = False


def painted(clock):
    if app.fullscreen.reveal.active:
        samples.append(time.perf_counter_ns())


def transition():
    stage = app.fullscreen
    samples.clear()
    if stage.visible:
        stage.dismiss()
    else:
        app.show_fullscreen()
    GLib.timeout_add(1300, completed)
    return False


def completed():
    if app.fullscreen.reveal.active or len(samples) < 3:
        return abort()
    intervals = [(b-a)/1e6 for a,b in zip(samples,samples[1:])]
    runs.append(intervals)
    print('open' if len(runs)%2 else 'close', len(samples), 'paints',
          round(1000/statistics.mean(intervals), 2), 'fps',
          'max', round(max(intervals), 2), 'ms', flush=True)
    if len(runs) < 6:
        return transition()
    all_times = sum(runs, [])
    print('Overall', round(1000/statistics.mean(all_times), 2), 'fps',
          'p95', round(statistics.quantiles(all_times, n=100)[94], 2), 'ms',
          'over 25 ms', sum(dt > 25 for dt in all_times), '/', len(all_times))
    return app.quit()


def abort():
    global failed
    failed = True
    return app.quit()


def start():
    if app.welcome:
        app.welcome.destroy()
    if not app.fullscreen:
        app.prepare_fullscreen()
    stage = app.fullscreen
    assert stage.reveal.driver, stage.reveal.error
    stage.window.get_frame_clock().connect('after-paint', painted)
    print(stage.reveal.driver.renderer, stage.window.get_scale_factor())
    return transition()


GLib.timeout_add(5100, start)
GLib.timeout_add(25000, abort)
Gtk.main()
sys.exit(failed or len(runs) != 6)
