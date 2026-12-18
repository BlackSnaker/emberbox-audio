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

    def __init__(self, source, methods, callback):
        self.source = source
        self.methods = (*methods, 'login')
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
        self.checking_since = None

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
        self.pool.submit(self.bridge.request, 'status').add_done_callback(
            lambda future: GLib.idle_add(self._status_done, future))
        return True

    def _status_done(self, future):
        self.busy = False
        if self.closed:
            return False
        try:
            self.state = self._seek_state(future.result())
            self.error = ''
            if self.state.get('ready'):
                self.checking_since = None
            if self.state.get('authorized') and self.state.get('ready'):
                self.signing_in = False
        except BridgeUnavailable as exc:
            self.state = {}
            if str(exc) != 'NOT_READY':
                self.error = text('Could not load the player. Open it again.',
                                  'Не удалось загрузить плеер. Открой его снова.')
        self.changed()
        return False

    def request(self, method, **params):
        self.ensure_started()
        if not self.connected:
            raise BridgeUnavailable(self.error)
        if method in ('show','hide','enable','login','status'):
            return self.bridge.request(method, **params)
        if not self.state.get('authorized'):
            raise BridgeUnavailable(text('Sign in from Accounts first.', 'Сначала войди в разделе «Аккаунты».'))
        try:
            if method in ('browse','tracks','search','artist','artistSection','release'):
                with self.browse_lock:
                    return self.bridge.request(method, **params)
            return self.bridge.request(method, **params)
        except BridgeUnavailable:
            raise BridgeUnavailable(text('Open the service in Accounts and retry.',
                                         'Открой сервис в разделе «Аккаунты» и повтори попытку.')) from None

    def _action_done(self, future):
        if not self.closed:
            try:
                future.result()
            except Exception:
                self.error = text('Open the player and retry.', 'Открой плеер и повтори попытку.')
            self.poll()
            self.changed()
        return False
