"""Decode silence through the real output device without playing a test tone."""
import subprocess
import tempfile
import time
from pathlib import Path
from gi.repository import GLib
from local_library import LocalLibrary
from local_audio import LocalAudio
from platforms.macos.coreaudio import output


def wait_for(position):
    deadline = time.monotonic() + 8
    context = GLib.MainContext.default()
    while time.monotonic() < deadline and audio.position < position:
        context.iteration(False)
        time.sleep(.005)
    assert audio.loaded and audio.position >= position, (audio.error, audio.position)


with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / 'silence.flac'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                    'anullsrc=r=48000:cl=stereo:d=4', '-c:a', 'flac', str(path)], check=True)
    library = LocalLibrary(Path(folder) / 'state')
    library.import_paths([path])
    audio = LocalAudio(lambda: None, library)
    try:
        audio.set_enabled(True)
        audio.play(next(iter(library.items.values())))
        wait_for(.4)
        assert audio.mpv.current_ao == 'coreaudio'
        assert audio.quality['codec'] == 'flac' and audio.quality['sampleRate'] == 48000
        assert audio.quality['bitDepth'] == 16 and audio.quality['outputChannels'] == 2
        device, rate = output()
        assert device and rate > 0
        print('Default output', device, rate)
        audio.seek(2)
        wait_for(1.9)
        audio.toggle()
        assert audio.paused
        print(audio.mpv.current_ao, audio.quality, 'seek and pause OK')
    finally:
        audio.close()
