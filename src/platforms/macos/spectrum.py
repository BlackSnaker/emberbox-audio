"""Analyse the current local recording, before output DSP, without a system tap."""
import logging
import os
import select
import subprocess
import threading
import time

from audio_meter import SpotifyAudioMeter, RATE, FRAMES, HOP_FRAMES, HOP_BYTES, WINDOW_BYTES
from local_library import audio_path


class LocalSpectrum(SpotifyAudioMeter):
    def __init__(self, transport):
        super().__init__()
        self.transport = transport
        self.cancel = None
        self.track = None
        self.suspended = False

    def start(self):
        audio = self.transport()
        item = audio.current or {}
        path = item.get('path')
        if self.suspended or self.target.source != 'local' or not path or not audio.loaded:
            self.stop()
            return
        if self.track == path:
            return
        self.stop()
        self.track = path
        self.cancel = threading.Event()
        self.thread = threading.Thread(target=self._analyse, args=(audio, path, self.cancel),
                                       daemon=True, name='ember-local-spectrum')
        self.thread.start()

    def stop(self):
        if self.cancel:
            self.cancel.set()
            self.cancel = self.track = None
        super().stop()

    def _analyse(self, audio, path, cancel):
        try:
            source = str(audio_path(path))
            while not cancel.is_set():
                start = max(0., audio.position - FRAMES / RATE / 2)
                command = ['ffmpeg', '-nostdin', '-v', 'error', '-ss', str(start),
                           '-protocol_whitelist', 'file', '-i', source, '-map', '0:a:0',
                           '-ac', '2', '-ar', str(RATE), '-f', 'f32le', 'pipe:1']
                with subprocess.Popen(command, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, bufsize=0) as decoder:
                    try:
                        if not self._follow(decoder.stdout, audio, start, cancel):
                            return
                    finally:
                        if decoder.poll() is None:
                            decoder.terminate()
                            try:decoder.wait(timeout=.5)
                            except subprocess.TimeoutExpired:decoder.kill()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            logging.warning('Local spectrum unavailable: %s', type(error).__name__)

    def _follow(self, pipe, audio, start, cancel):
        # Pace from libmpv, not decoder throughput. Reopen after a seek.
        data = bytearray()
        centre = start + FRAMES / RATE / 2
        while not cancel.is_set():
            drift = centre - audio.position
            if abs(drift) > .3:
                return True
            if drift > .01:
                cancel.wait(min(.02, drift))
                continue
            if len(data) < WINDOW_BYTES:
                if not select.select([pipe], [], [], .1)[0]:
                    continue
                chunk = os.read(pipe.fileno(), 65536)
                if not chunk:
                    return False
                data.extend(chunk)
                continue
            if drift > -.05:
                self._measure(bytes(data[:WINDOW_BYTES]), time.monotonic()+drift, hop=HOP_FRAMES)
            del data[:HOP_BYTES]
            centre += HOP_FRAMES / RATE
        return False
