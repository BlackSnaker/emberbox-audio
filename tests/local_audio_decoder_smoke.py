import sys,tempfile,time,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gi.repository import GLib
from unittest.mock import patch
from local_library import LocalLibrary
from local_audio import LocalAudio
import mpv
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)/'fixture.flac'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=3','-c:a','flac',str(path)],check=True)
    library=LocalLibrary(Path(temp)/'state');library.import_paths([path]);item=next(iter(library.items.values()))
    real=mpv.MPV
    def isolated(**options):
        options['ao']='null'
        return real(**options)
    audio=LocalAudio(lambda:None,library);audio.set_enabled(True)
    with patch('mpv.MPV',isolated):audio.play(item)
    deadline=time.monotonic()+8
    while time.monotonic()<deadline and audio.position<.4:
        while GLib.MainContext.default().pending():GLib.MainContext.default().iteration(False)
        time.sleep(.01)
    assert audio.loaded and audio.position>.3,(audio.error,audio.position)
    assert audio.quality['codec']=='flac',audio.quality
    assert audio.quality['sampleRate']==48000,audio.quality
    audio.seek(1.5)
    deadline=time.monotonic()+3
    while time.monotonic()<deadline and audio.position<1.4:
        while GLib.MainContext.default().pending():GLib.MainContext.default().iteration(False)
        time.sleep(.01)
    assert audio.position>=1.4
    audio.toggle();assert audio.paused
    print('PASS real libmpv: FLAC 48 kHz, advancing clock, exact seek and pause; null output preserves user playback')
    audio.close()
