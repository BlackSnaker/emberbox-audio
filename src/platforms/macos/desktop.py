"""Finder, Dock and command-line controls for the running Quartz widget."""
import ctypes
import os
from pathlib import Path
import socket
from gi.repository import GLib
from paths import CACHE_DIR
from source_picker import text

ROOT = Path(__file__).resolve().parents[3]
ENDPOINT = CACHE_DIR / 'desktop' / 'widget.sock'
ACTIONS = (b'--show', b'--hide', b'--quit')
Handler = ctypes.CFUNCTYPE(None, ctypes.c_int)


def send(action):
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        try:
            client.sendto(action.encode(), str(ENDPOINT))
            return True
        except (FileNotFoundError, ConnectionRefusedError):
            return False


class Desktop:
    def __init__(self, host):
        self.host = host
        ENDPOINT.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        ENDPOINT.unlink(missing_ok=True)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.sock.bind(str(ENDPOINT))
        self.watch = GLib.io_add_watch(self.sock.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN, self.receive)
        self.callback = Handler(lambda index: GLib.idle_add(self.perform, index))
        self.lib = ctypes.CDLL(str(ROOT / '.venv/EmberMenu.dylib'))
        self.lib.ember_menu.argtypes = [Handler, ctypes.c_char_p, ctypes.c_int]
        self.lib.ember_menu.restype = None
        icon = ROOT.parent / 'Ember.icns' if os.getenv('EMBER_BUNDLED') else ROOT / 'dist/Ember.app/Contents/Resources/Ember.icns'
        self.lib.ember_menu(self.callback, os.fsencode(icon),
                            int(text('en', 'ru') == 'ru'))

    def receive(self, *_):
        action = self.sock.recv(32)
        if action in ACTIONS:
            GLib.idle_add(self.perform, ACTIONS.index(action))
        return True

    def perform(self, index):
        h = self.host
        if h.resources_closed:
            return False
        stage = h.fullscreen
        if index == 0:
            if stage and stage.visible:
                stage.window.present()
            else:
                h.show_widget()
                h.window.deiconify()
                h.window.present()
        elif index == 1:
            h.hide_widget()
        elif index == 2:
            h.quit()
        elif index == 3:
            if stage and stage.visible:
                stage.dismiss()
            else:
                h.show_fullscreen()
        elif index == 4:
            if stage and stage.visible:
                stage.hide()
            self.perform(0)
            h.show_accounts()
        return False

    def close(self):
        GLib.source_remove(self.watch)
        self.sock.close()
        ENDPOINT.unlink(missing_ok=True)
