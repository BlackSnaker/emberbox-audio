"""SoundCloud's signed-in web player in a dedicated Ember window."""
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlsplit, urlunsplit

from apple_bridge import BridgeUnavailable
from apple_web import AppleWeb
import apple_setup
from gui_session import systemd_environment
from paths import APP_ID, CONFIG_DIR
from source_picker import text


HOME = 'https://soundcloud.com/'
ENGINE_CONFIG = CONFIG_DIR/'soundcloud-engine.json'
SITES = frozenset(('soundcloud.com', 'www.soundcloud.com', 'm.soundcloud.com'))


def site_url(value):
    try:
        url = urlsplit(value)
    except ValueError:
        return ''
    if url.scheme != 'https' or url.netloc.lower() not in SITES:
        return ''
    return urlunsplit(('https', url.netloc.lower(), url.path or '/', '', ''))


class SoundCloudWeb(AppleWeb):
    socket_filename = 'soundcloud-player.sock'
    extra_methods = ('open',)

    @property
    def loading(self):
        return self.starting and not self.error

    def ensure_started(self):
        if not self.closed and not self.starting and not self.connected:
            self.error = ''
        super().ensure_started()

    def _start_engine(self):
        unit = APP_ID+'-soundcloud'
        with self.start_lock:
            if subprocess.run(['systemctl','--user','is-active','--quiet',unit],
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode == 0:
                return
            profile = CONFIG_DIR/'soundcloud-web-profile'
            for path in (ENGINE_CONFIG, CONFIG_DIR/'apple-engine.json', CONFIG_DIR/'spotify-engine.json',
                         CONFIG_DIR/'yandex-engine.json'):
                config = apple_setup.configured(path)
                if config:
                    break
            else:
                config = apple_setup.prepare(config_path=ENGINE_CONFIG, profile_name=profile.name)
            command = [sys.executable,str(Path(__file__).with_name('apple_engine_launcher.py')),
                       '--service','soundcloud','--runtime',config['runtime'],'--cdm-module',config['cdm_module'],
                       '--profile',str(profile),'--socket',str(self.bridge.path)]
            subprocess.run(['systemd-run','--user','--collect','--service-type=exec','--unit='+unit,
                            *systemd_environment(),*command],check=True,timeout=5,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

    def _started(self,future):
        self.starting = False
        if not self.closed:
            try:
                future.result()
                self.error = ''
            except Exception:
                self.error = text('SoundCloud needs a compatible playback engine and Widevine.',
                                  'Для SoundCloud нужны совместимый движок и Widevine.')
            self.changed()
        return False

    def request(self,method,**params):
        deadline = time.monotonic()+70
        while not self.connected and not self.closed and time.monotonic()<deadline:
            if self.error:
                raise BridgeUnavailable(self.error)
            time.sleep(.1)
        return self.bridge.request(method,**params)

    def _action_done(self,future):
        if not self.closed:
            try:
                future.result()
                self.error = ''
            except Exception:
                self.error = self.error or text('SoundCloud did not respond. Open its player again.',
                                               'SoundCloud не ответил. Открой его плеер ещё раз.')
            self.poll()
            self.changed()
        return False

    def _status_done(self,future):
        self.busy = False
        if not self.closed:
            try:
                self.state = self._seek_state(future.result())
            except Exception:
                self.state = {}
            self.changed()
        return False
