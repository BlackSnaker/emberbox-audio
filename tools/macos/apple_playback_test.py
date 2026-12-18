"""Opt-in live Apple Music transport test. Plays music in the signed-in WebKit store."""
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace

import widget
from widget import GLib, Gtk, Widget


def wait_for(predicate, label, timeout=15):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= deadline:
            raise TimeoutError(label)
        loop = GLib.MainLoop()
        GLib.timeout_add(200, loop.quit)
        loop.run()
    print(label, flush=True)


def exercise(app):
    wait_for(app.window.get_mapped, 'Window mapped')
    screen = app.window.get_display().get_monitor_at_window(app.window.get_window()).get_geometry()
    if screen.width <= screen.height:
        raise RuntimeError('Expected a landscape display')
    print('Display', screen.width, screen.height, flush=True)
    if app.welcome:
        app.welcome.destroy()
    player = app.apple_web
    player.ensure_started()
    wait_for(lambda: player.state.get('authorized') and player.state.get('ready'), 'Apple Music ready', 90)
    app.select_source('apple-music')
    wait_for(lambda: player.enabled and not player.busy, 'Source enabled')

    def read():
        return player.bridge.request('status')

    if read().get('playing'):
        raise RuntimeError('Already playing')
    songs = player.request('browse', category='songs', offset=0)['items']
    queue = [song for song in songs if song.get('playable') and song['duration_ms'] > 35000][:5]
    if len(queue) < 2:
        raise RuntimeError('Two playable library songs required')
    app.apple_panel.track_data = {'tracks': queue}
    try:
        app.play_apple_uri(queue[0]['uri'])
        wait_for(lambda: app.playing and app.position > 1500000, 'Playback advancing', 60)
        first = read()['id']
        if not first:
            raise RuntimeError('Missing track identity')
        app.play.clicked()
        wait_for(lambda: not app.playing and not read()['playing'], 'Pause')
        app.play.clicked()
        wait_for(lambda: app.playing and read()['playing'], 'Resume')
        width = app.progress_event.get_allocated_width()
        if not app.progress_event.get_sensitive() or not app.length:
            raise RuntimeError('Seek unavailable')
        app.on_seek(None, SimpleNamespace(button=1, x=width * 18e6 / app.length))
        # Query the service directly. The GTK progress bar anticipates a seek.
        wait_for(lambda: 18 <= read()['position'] < 26, 'Seek to 18 seconds')
        if not app.next.get_sensitive():
            raise RuntimeError('Next unavailable')
        app.next.clicked()
        wait_for(lambda: app.playing and player.state.get('id') not in ('', None, first)
                 and 0 < app.position < 10000000 and read()['id'] != first, 'Next track', 35)
        if not app.previous.get_sensitive():
            raise RuntimeError('Previous unavailable')
        app.previous.clicked()
        wait_for(lambda: app.playing and player.state.get('id') == first
                 and read()['id'] == first, 'Previous track', 35)
    finally:
        player.request('transport', action='pause')
        wait_for(lambda: not read()['playing'], 'Final pause')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        widget.STATE = Path(folder) / 'window.json'
        app = Widget()
        try:
            exercise(app)
        finally:
            GLib.idle_add(app.quit)
            Gtk.main()
