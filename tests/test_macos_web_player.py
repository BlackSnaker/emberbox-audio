"""Offline account and inherited-socket tests. Never opens a real music profile."""
import json
from pathlib import Path
import socket
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from accounts import Accounts
from apple_bridge import BridgeUnavailable
from platforms.macos.web_player import ChildBridge, WebPlayer


class WebAccounts(unittest.TestCase):
    def setUp(self):
        def player():
            return SimpleNamespace(webkit=True, connected=True, state={}, error='',
                                   checking_since=None, ensure_started=Mock(), action=Mock())
        self.apple, self.spotify = player(), player()
        self.accounts = Accounts(self.apple, Mock(), Mock(), Mock(), Mock(), spotify=self.spotify)
        self.addCleanup(self.accounts.close)

    def test_requires_mounted_signed_in_player(self):
        self.accounts.connect('spotify')
        self.spotify.action.assert_called_once_with('login')
        self.spotify.state = dict(authorized=True, ready=False)
        self.accounts.update([])
        self.assertTrue(self.accounts.pending['spotify'])
        self.assertFalse(self.accounts.state('spotify')['ready'])
        self.spotify.state['ready'] = True
        self.accounts.update([])
        self.spotify.action.assert_called_with('hide')
        self.assertTrue(self.accounts.state('spotify')['ready'])
        self.assertFalse(self.accounts.state('apple-music')['ready'])
        self.accounts.connect('spotify')
        self.spotify.action.assert_called_with('show')
        self.spotify.connected = False
        self.assertFalse(self.accounts.state('spotify')['ready'])

    def test_loading_does_not_force_reauthentication(self):
        self.spotify.state = dict(loading=True, authorized=False)
        self.spotify.checking_since = time.monotonic() - 15
        self.accounts.connect('spotify')
        self.spotify.action.assert_called_once_with('show')
        self.assertFalse(self.accounts.pending['spotify'])

    def test_stalled_player_retries_only_on_click(self):
        self.spotify.state = dict(loading=True, authorized=False)
        self.spotify.checking_since = time.monotonic() - 95
        self.assertFalse(self.accounts.state('spotify')['ready'])
        self.spotify.action.assert_not_called()
        self.accounts.connect('spotify')
        self.spotify.action.assert_called_once_with('show', reload=True)
        self.assertFalse(self.accounts.pending['spotify'])
        self.assertFalse(self.accounts.retry_loading(self.spotify))

    def test_apple_does_not_use_linux_engine(self):
        self.apple.state = dict(authorized=True, ready=True)
        self.accounts.connect('apple-music')
        self.apple.action.assert_called_once_with('show')
        self.spotify.action.assert_not_called()


class LocalTransport(unittest.TestCase):
    def test_socket_pair_and_disconnect(self):
        bridge = ChildBridge('spotify', ('status',), None)
        self.addCleanup(bridge.close)
        bridge.connection, child = socket.socketpair()
        reader = threading.Thread(target=bridge._read, args=(bridge.connection,), daemon=True)
        reader.start()
        def serve():
            with child, child.makefile('rb') as stream:
                msg = json.loads(stream.readline())
                child.sendall(json.dumps({'id':msg['id'], 'result':{'ready':True}}).encode()+b'\n')
                stream.readline()
        worker = threading.Thread(target=serve, daemon=True)
        worker.start()
        self.assertTrue(bridge.request('status')['ready'])
        with self.assertRaises(ValueError):
            bridge.request('arbitrary')
        with self.assertRaises(BridgeUnavailable):
            bridge.request('status')
        reader.join(1)
        worker.join(1)
        self.assertFalse(bridge.connected)
        self.assertFalse(bridge.pending)


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.player = WebPlayer('apple-music', Mock())
        self.addCleanup(self.player.close)
        self.player.enabled = True
        self.player.bridge.request = Mock()

    @patch('platforms.macos.web_player.time.sleep', return_value=None)
    def test_requires_progress_on_the_same_track(self, _sleep):
        request = self.player.bridge.request
        request.side_effect = [
            dict(playing=True, id='a', position=1),
            dict(playing=True, id='b', position=5),
            dict(playing=True, id='b', position=5),
            dict(playing=True, id='b', position=6),
        ]
        self.assertEqual(self.player._confirm_playback('', 0), {'playing': True})
        self.assertEqual(request.call_count, 4)

    def test_pause_or_switch_supersedes_confirmation(self):
        self.player.play_generation = 1
        self.assertEqual(self.player._confirm_playback('', 0), {'skipped': True})
        self.player.enabled = False
        self.assertEqual(self.player._confirm_playback('', 1), {'skipped': True})
        self.player.bridge.request.assert_not_called()

    @patch('platforms.macos.web_player.time.sleep', return_value=None)
    @patch('platforms.macos.web_player.time.monotonic', side_effect=[0, 1, 16])
    def test_frozen_clock_is_not_a_success(self, _clock, _sleep):
        self.player.bridge.request.return_value = dict(playing=True, id='a', position=0)
        with self.assertRaisesRegex(BridgeUnavailable, 'START_FAILED'):
            self.player._confirm_playback('', 0)

    def test_loading_is_not_logout(self):
        result = Mock()
        result.result.return_value = dict(ready=False, authorized=False)
        self.player._status_done(result)
        self.assertTrue(self.player.state['loading'])
        result.result.return_value = dict(ready=True, authorized=False)
        self.player._status_done(result)
        self.assertFalse(self.player.state.get('loading'))
