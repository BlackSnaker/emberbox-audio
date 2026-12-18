"""Opt-in YouTube playback session, isolated from the user's default browser."""
import shutil
import sys
from pathlib import Path
import subprocess
from gi.repository import GLib
from paths import CONFIG_DIR
from source_picker import text

PROFILE = CONFIG_DIR / 'youtube-firefox'


def browser_profile():
    # Only the dedicated, explicitly enabled profile is eligible. Never fall
    # back to Firefox's default profile or export a cookie file.
    if (not PROFILE.is_symlink() and (PROFILE / 'ember-enabled').is_file()
            and (PROFILE / 'cookies.sqlite').is_file()):
        return 'firefox:' + str(PROFILE.absolute())
    return ''


class YouTubeAccount:
    def __init__(self, changed, updated):
        self.changed, self.updated = changed, updated
        self.process = None
        self.timer = 0
        self.error = ''

    def state(self):
        enabled = bool(browser_profile())
        busy = bool(self.process)
        description = text(
            'Sign in on YouTube and close the window. Ember uses this separate Firefox profile for playback via yt-dlp. YouTube may restrict your account.',
            'Войди на YouTube и закрой окно. Для музыки yt-dlp использует только этот профиль Firefox. YouTube может ограничить аккаунт.')
        if sys.platform == 'darwin':
            description = text(
                'Sign in, then quit the separate Firefox instance with ⌘Q. Ember uses only this profile for yt-dlp. YouTube may restrict your account.',
                'Войди и заверши отдельный экземпляр Firefox через ⌘Q. Для yt-dlp Ember использует только этот профиль. YouTube может ограничить аккаунт.')
        return dict(ready=enabled and not busy, busy=busy, details=False,
                    status=text('Signing in', 'Вход') if busy else
                    text('Session enabled', 'Сеанс включён') if enabled else text('Guest', 'Без входа'),
                    button=text('Manage account', 'Открыть аккаунт') if enabled else
                    text('Sign in to YouTube', 'Войти в YouTube'),
                    description=self.error or description)

    def connect(self):
        if self.process:
            return
        self.error = ''
        try:
            if PROFILE.exists() and not (PROFILE / 'ember-owned').is_file():
                raise OSError
            PROFILE.mkdir(mode=0o700, parents=True, exist_ok=True)
            if PROFILE.is_symlink():
                raise OSError
            PROFILE.chmod(0o700)
            (PROFILE / 'ember-owned').touch(mode=0o600)
            browser = 'firefox'
            if sys.platform == 'darwin':
                for root in (Path('/Applications'), Path.home()/'Applications'):
                    executable = root/'Firefox.app/Contents/MacOS/firefox'
                    if executable.is_file():
                        browser = str(executable)
                        break
            self.process = subprocess.Popen(
                [browser, '-no-remote', '-profile', str(PROFILE.absolute()),
                 'https://www.youtube.com/signin'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.timer = GLib.timeout_add(500, self._poll)
        except OSError:
            self.error = text('Cannot open Firefox.', 'Не удалось открыть Firefox.')
        self.changed()

    def _poll(self):
        result = self.process.poll()
        if result is None:
            return True
        self.process = None
        self.timer = 0
        try:
            if result or not (PROFILE / 'cookies.sqlite').is_file():
                raise OSError
            (PROFILE / 'ember-enabled').touch(mode=0o600)
        except OSError:
            self.error = text('Check sign-in in Firefox.', 'Проверь вход в Firefox.')
        else:
            self.updated(True)
        self.changed()
        return False

    def disconnect(self):
        if self.process:
            return
        self.error = ''
        try:
            (PROFILE / 'ember-enabled').unlink(missing_ok=True)
            self.updated(False)
            if (PROFILE / 'ember-owned').is_file() and not PROFILE.is_symlink():
                shutil.rmtree(PROFILE)
        except OSError:
            self.error = text('Could not remove the session.', 'Не удалось удалить сеанс.')
        self.changed()

    def close(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
