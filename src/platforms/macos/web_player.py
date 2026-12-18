"""Private WebKit children using Ember's existing per-service music adapters."""
from pathlib import Path
import socket
import subprocess
import threading
import time

from gi.repository import GLib
from apple_bridge import AppleBridge, BridgeUnavailable
from apple_web import AppleWeb
from source_picker import text

ROOT = Path(__file__).resolve().parents[3]
HELPER = ROOT / '.venv/EmberWeb.app/Contents/MacOS/EmberWeb'


class ChildBridge(AppleBridge):
    """Reuse the request protocol without a listening socket or a profile export."""

    # A cold MusicKit queue can take longer than the ordinary IPC deadline.
    # Status and pause requests remain independent while it starts.
    request_timeouts = {'play': 45}

    def __init__(self, source, methods, callback):
        self.source = source
        self.methods = (*methods, 'login', 'volume', 'open', 'collection')
        self.on_connection = callback
        self.connection = self.process = None
        self.pending = {}
        self.pid = 0
        self.closed = False
        self.lock = threading.Lock()

    def start(self):
        with self.lock:
            if self.closed or self.connection:
                return
            parent, child = socket.socketpair()
            try:
                with child:
                    process = subprocess.Popen(
                        [str(HELPER), self.source, str(ROOT / 'src/apple_web_host')],
                        stdin=child, stdout=child, stderr=subprocess.DEVNULL, close_fds=True)
            except OSError:
                parent.close()
                raise
            self.connection = parent
            self.process, self.pid = process, process.pid
            threading.Thread(target=self._read, args=(parent,), daemon=True).start()
            self.on_connection()

    def close(self):
        with self.lock:
            self.closed = True
            if self.connection:
                try:
                    self.connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            for wait in self.pending.values():
                wait['result'] = {'error': 'Closed'}
                wait['event'].set()
        if self.process:
            try:
                self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.process.terminate()


class WebPlayer(AppleWeb):
    webkit = True

    def __init__(self, source, changed):
        super().__init__(changed)
        self.source = source
        self.bridge = ChildBridge(source, self.bridge.methods, self.bridge.on_connection)
        self.browse_lock = threading.Lock()
        self.last_check = 0.
        self.signing_in = False
        self.action_error = ''
        self.play_generation = 0
        self.checking_since = None
        self.pending_volume = None
        self.volume_busy = False
        self.volume_revision = 0

    def set_player_volume(self, value):
        # Serialize writes and coalesce drag events while WebKit is busy.
        self.volume_revision += 1
        self.pending_volume = value
        if not self.volume_busy:
            self._send_volume()

    def _send_volume(self, completed=None):
        self.volume_busy = False
        if completed is not None and not self.closed and completed.exception() is not None:
            self.poll()
        if self.closed or self.pending_volume is None or not self.connected:
            return False
        value, self.pending_volume = self.pending_volume, None
        self.volume_busy = True
        future = self.pool.submit(self.bridge.request, 'volume', value=value)
        future.add_done_callback(lambda done: GLib.idle_add(self._send_volume, done))
        return False

    @property
    def loading(self):
        return bool(self.state.get('loading'))

    def ensure_started(self):
        if self.closed or self.connected:
            return
        try:
            self.bridge.start()
            self.checking_since = time.monotonic()
        except OSError:
            self.error = text('WebKit player unavailable. Run tools/macos/build-web.sh.',
                              'Не удалось запустить WebKit. Запусти tools/macos/build-web.sh.')

    def set_enabled(self, enabled):
        previous = self.enabled
        self.enabled = bool(enabled)
        if enabled:
            self.ensure_started()
        if self.connected and (self.enabled or previous) and self.last_enable != self.enabled:
            self.last_enable = self.enabled
            self.action('enable', enabled=self.enabled)

    def poll(self):
        if self.closed:
            return False
        if not self.connected or self.busy:
            return True
        now = time.monotonic()
        if not self.enabled and not self.signing_in and self.state.get('ready') and now-self.last_check < 15:
            return True
        self.last_check = now
        self.busy = True
        revision = self.volume_revision if not self.volume_busy else -1
        self.pool.submit(self.bridge.request, 'status').add_done_callback(
            lambda future: GLib.idle_add(self._status_done, future, revision))
        return True

    def _status_done(self, future, revision=None):
        self.busy = False
        if self.closed:
            return False
        try:
            state = self._seek_state(future.result())
            if revision != self.volume_revision and 'playerVolume' in self.state:
                state['playerVolume'] = self.state['playerVolume']
                state['staleVolume'] = True
            self.state = state
            self.error = self.action_error
            if self.source == 'apple-music' and not self.state.get('ready'):
                self.state['loading'] = True
            if self.state.get('ready'):
                self.checking_since = None
            if self.state.get('authorized') and self.state.get('ready'):
                self.signing_in = False
        except BridgeUnavailable as exc:
            self.state = {}
            if str(exc) == 'NOT_READY':
                self.state = {'loading': True}
            else:
                self.error = text('Could not load the player. Open it again.',
                                  'Не удалось загрузить плеер. Открой его снова.')
        self.changed()
        return False

    def _confirm_playback(self, uri, generation):
        # The website may acknowledge play even while displaying an error dialog.
        # Read fresh player state, never the optimistic position shown during seek.
        deadline = time.monotonic() + 15
        first = None
        while time.monotonic() < deadline:
            if self.closed or not self.enabled or generation != self.play_generation:
                return {'skipped': True}
            state = self.bridge.request('status')
            if (state.get('playing') and state.get('id')
                    and (not uri.startswith(('spotify:track:', 'spotify:episode:')) or state.get('uri') == uri)):
                position = float(state.get('position') or 0)
                if first and first[0] == state['id'] and position > first[1] + .25:
                    return {'playing': True}
                first = (state['id'], position)
            time.sleep(.5)
        raise BridgeUnavailable('START_FAILED')

    def request(self, method, **params):
        self.ensure_started()
        if not self.connected:
            raise BridgeUnavailable(self.error)
        if method in ('play', 'transport', 'enable'):
            self.play_generation += 1
        generation = self.play_generation
        if method in ('show','hide','enable','login','status'):
            return self.bridge.request(method, **params)
        if self.source in ('soundcloud', 'vk-music') and method in ('open','seek','transport'):
            return self.bridge.request(method, **params)
        if not self.state.get('authorized'):
            raise BridgeUnavailable(text('Sign in from Accounts first.', 'Сначала войди в разделе «Аккаунты».'))
        try:
            if method in ('browse','tracks','search','artist','artistSection','release'):
                with self.browse_lock:
                    return self.bridge.request(method, **params)
            result = self.bridge.request(method, **params)
            if method == 'play' and not (result.get('skipped') or result.get('paused') or params.get('paused')):
                return self._confirm_playback(params.get('uri', ''), generation)
            return result
        except BridgeUnavailable as exc:
            messages = {
                'START_FAILED': text('Playback did not start. Check the player in Accounts.',
                                     'Воспроизведение не началось. Проверь плеер в «Аккаунтах».'),
                'PREMIUM_REQUIRED': text('Spotify requires Premium for this action.',
                                         'Для этого действия Spotify требует Premium.'),
                'PLAYBACK_RESTRICTED': text('Playback control is restricted by the service.',
                                            'Сервис ограничил управление воспроизведением.'),
                'TIMEOUT': text('Player timed out. Check your connection.',
                                'Плеер долго не отвечает. Проверь соединение.'),
            }
            code = 'TIMEOUT' if str(exc).startswith('Apple Music did not reply') else str(exc)
            raise BridgeUnavailable(messages.get(code, text(
                'Open the service in Accounts and retry.',
                'Открой сервис в разделе «Аккаунты» и повтори попытку.'))) from None

    def _action_done(self, future):
        if not self.closed:
            try:
                future.result()
                self.action_error = ''
            except BridgeUnavailable as exc:
                self.action_error = str(exc)
            except Exception:
                self.action_error = text('Open the player and retry.', 'Открой плеер и повтори попытку.')
            self.error = self.action_error
            self.poll()
            self.changed()
        return False
