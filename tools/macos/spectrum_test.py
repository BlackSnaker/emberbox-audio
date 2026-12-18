"""Check real PCM bands and seek handling without touching the output device."""
import subprocess
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from platforms.macos.spectrum import LocalSpectrum
from stream_target import Target


def wait_band(index):
    limit = time.monotonic() + 3
    while time.monotonic() < limit:
        if meter.levels[index] > .4 and max(meter.levels) == meter.levels[index]:
            return
        time.sleep(.01)
    raise AssertionError(meter.levels)


with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / 'bands.flac'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=440:d=2',
                    '-f', 'lavfi', '-i', 'sine=f=4000:d=2', '-filter_complex',
                    '[0:a][1:a]concat=n=2:v=0:a=1', str(path)], check=True)
    audio = SimpleNamespace(current={'path':str(path)}, loaded=True, position=.5)
    meter = LocalSpectrum(lambda: audio)
    meter.set_target(Target('local'))
    try:
        meter.start()
        wait_band(3)
        audio.position = 2.5
        wait_band(7)
        audio.position = .8
        wait_band(3)
    finally:
        meter.stop()
        meter.thread.join(2)
    assert not meter.thread.is_alive()
    assert not any(meter.levels)
    print('Local spectrum: 440 Hz, 4 kHz, reverse seek and shutdown OK')
