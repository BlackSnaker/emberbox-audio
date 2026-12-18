"""Account connection flow. Authentication stays in the services' official UI."""
from concurrent.futures import ThreadPoolExecutor
import sys
import shutil
import subprocess
import time
from gi.repository import GLib
import apple_setup
import yandex_web
import spotify_web
from desktop_launch import launch
from youtube_account import YouTubeAccount
from source_picker import text


def spotify_command():
    executable = shutil.which('spotify')
    if executable:
        return [executable]
    flatpak = shutil.which('flatpak')
    if flatpak:
        try:
            result = subprocess.run([flatpak,'info','com.spotify.Client'],timeout=4,
                                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if result.returncode == 0:
                return [flatpak,'run','--command=spotify','com.spotify.Client']
        except (OSError,subprocess.SubprocessError):
            pass
    return None


class Accounts:
    def __init__(self, apple, changed, open_spotify, open_picks, choose_source, yandex=None, spotify=None,
                 *, youtube_updated=lambda enabled:None, soundcloud=None, soundcloud_ready=None):
        self.apple,self.yandex,self.changed = apple,yandex,changed
        self.spotify_web=spotify
        self.youtube=YouTubeAccount(changed,youtube_updated)
        self.soundcloud=soundcloud
        self.soundcloud_ready=soundcloud_ready
        self.soundcloud_error=False
        self.open_spotify,self.open_picks,self.choose_source = open_spotify,open_picks,choose_source
        self.pool = ThreadPoolExecutor(max_workers=2,thread_name_prefix='accounts')
        self.spotify = None
        self.spotify_checked = False
        self.sessions = []
        self.pending = {'spotify':False,'apple-music':False,'yandex-music':False}
        self.preparing_source = self.error_source = ''
        self.error = ''
        self.preparing = False
        self.closed = False
        self.checking = False
        self.runtime,self.module = None,None
        self.waiting_since = 0.

    def refresh(self):
        if sys.platform == 'darwin':
            for player in (self.apple, self.spotify_web):
                if getattr(player, 'webkit', False):
                    player.ensure_started()
                    player.poll()
            return
        if not self.checking and not self.closed:
            self.checking = True
            future = self.pool.submit(spotify_command)
            future.add_done_callback(lambda item:GLib.idle_add(self._checked,item))

    def _checked(self,future):
        self.checking = False
        if not self.closed:
            try:self.spotify = future.result()
            except Exception:self.spotify = None
            self.spotify_checked = True
            self.changed()
        return False

    def update(self,sessions):
        self.sessions = sessions
        spotify = self.spotify_session()
        if not self.spotify_web and spotify and spotify.metadata.get('xesam:title'):
            self.pending['spotify'] = False
        for source,service in (('spotify',self.spotify_web),('apple-music',self.apple),('yandex-music',self.yandex)):
            if not service:continue
            needs_player = source == 'yandex-music' or getattr(service, 'webkit', False)
            if (self.pending[source] and service.connected and service.state.get('authorized')
                    and (not needs_player or service.state.get('ready'))):
                self.pending[source] = False
                service.action('hide')
            elif self.pending[source] and not service.connected and time.monotonic()-self.waiting_since>30:
                self.pending[source] = False
                self.error,self.error_source = 'START_FAILED',source
        self.changed()

    def spotify_session(self):
        return next((s for s in self.sessions if s.name.startswith('org.mpris.MediaPlayer2.spotify')),None)

    def web_player(self, source):
        player = {'apple-music': self.apple, 'spotify': self.spotify_web}.get(source)
        return player if getattr(player, 'webkit', False) else None

    @staticmethod
    def retry_loading(player):
        return (player.state.get('loading') and not player.state.get('authorized')
                and player.checking_since is not None and time.monotonic() - player.checking_since >= 90)

    def state(self,source):
        player = self.web_player(source)
        if player:
            ready = bool(player.connected and player.state.get('authorized') and player.state.get('ready'))
            name = 'Spotify' if source == 'spotify' else 'Apple Music'
            waiting = not ready and bool(player.state.get('loading'))
            checking = player.checking_since is not None and time.monotonic()-player.checking_since < 8
            if self.retry_loading(player):
                return dict(ready=False, busy=False, details=False,
                            status=text('Slow connection', 'Долгая загрузка'),
                            description=text('Reload the player to check your saved session.',
                                             'Перезагрузи плеер, чтобы проверить сохранённый вход.'),
                            button=text('Reload ', 'Перезагрузить ') + name)
            status = (text('Connected', 'Подключён') if ready else
                      text('Retry', 'Повтори попытку') if player.error else
                      text('Finish sign-in', 'Заверши вход') if self.pending[source] else
                      text('Checking…', 'Проверяю…') if checking else
                      text('Loading…', 'Загрузка…') if waiting else
                      text('Not connected', 'Не подключён'))
            description = player.error or (
                text('Your session is active. Choose Listen to use this player.',
                     'Сеанс активен. Нажми «Слушать», чтобы выбрать этот плеер.') if ready else
                text('Waiting for the web player. Open it to check the connection.',
                     'Жду загрузки плеера. Открой его, чтобы проверить соединение.') if waiting else
                text('Sign in on the official site in the Ember window.',
                     'Войди на официальном сайте сервиса в окне Ember.'))
            return dict(ready=ready, busy=checking and not player.error and not self.pending[source], details=False, status=status,
                        description=description, button=text('Open ', 'Открыть ') + name if ready or waiting
                        else text('Sign in to ', 'Войти в ') + name)
        if sys.platform == 'darwin' and source not in ('yandex-music', 'spotify', 'apple-music'):
            return dict(ready=False, busy=False, details=False, unavailable=True,
                        status=text('macOS preview', 'Предварительная версия для macOS'),
                        description=text('Sign-in is not available in this build.',
                                         'Вход в аккаунт в этой сборке пока недоступен.'),
                        button=text('Unavailable', 'Недоступно'))
        if source=='youtube':return self.youtube.state()
        if source=='soundcloud':
            ready=bool(self.soundcloud_ready and self.soundcloud_ready())
            return {'ready':ready,'busy':False,'details':False,
                    'status':text('Player connected','Плеер подключён') if ready else text('Official player','Официальный плеер'),
                    'button':text('Open SoundCloud','Открыть SoundCloud') if ready else text('Sign in to SoundCloud','Войти в SoundCloud'),
                    'description':text('Could not open the SoundCloud player. Try again.','Не удалось открыть плеер SoundCloud. Повтори попытку.')
                    if self.soundcloud_error else text('Sign in and play a track in the SoundCloud window inside Ember.',
                        'Войди и включи трек в окне SoundCloud внутри Ember.')}
        if source == 'spotify' and not self.spotify_web:
            session = self.spotify_session()
            ready = bool(session and session.metadata.get('xesam:title'))
            installed = bool(self.spotify or session)
            return {'ready':ready,'busy':not self.spotify_checked and not installed,'status':text('Connected','Подключён') if ready else
                    text('Finish sign-in','Заверши вход') if self.pending[source] else
                    text('Client found','Клиент найден') if installed else
                    text('Install Spotify','Нужен Spotify') if self.spotify_checked else text('Checking…','Проверяю…'),
                    'description':text('Music controls and your personal picks, together.','Управление музыкой и личные подборки рядом.') if ready else
                    text('Sign in in the Spotify window, then play a song. Emberbox will connect automatically.',
                         'Войди в окне Spotify и включи трек. Emberbox подключится автоматически.') if installed else
                    text('Install the official Spotify app, then return here to sign in.',
                         'Установи официальный Spotify, затем вернись сюда для входа.'),
                    'button':text('Open Spotify','Открыть Spotify') if ready else
                    text('Sign in to Spotify','Войти в Spotify') if installed else text('Get Spotify','Установить Spotify'),
                    'details':False}
        service = self.spotify_web if source=='spotify' else self.yandex if source=='yandex-music' else self.apple
        is_yandex = source=='yandex-music'
        name = 'Spotify' if source=='spotify' else text('Yandex Music','Яндекс Музыка') if is_yandex else 'Apple Music'
        ready = bool(service and service.connected and service.state.get('authorized'))
        signed_in=ready
        if is_yandex:ready=ready and bool(service.state.get('ready'))
        preparing = self.preparing and self.preparing_source==source
        error = self.error if not self.error_source or self.error_source==source else ''
        if is_yandex and service and service.error:error=service.error
        errors = {
            'NEEDS_ENGINE':text('Choose a compatible playback engine below.','Выбери совместимый движок воспроизведения ниже.'),
            'NEEDS_DRM':text('Choose an installed Widevine module below.','Выбери установленный модуль Widevine ниже.'),
            'INCOMPATIBLE_ENGINE':text('This engine cannot play protected audio. Choose another engine.',
                                       'Этот движок не воспроизводит защищённую музыку. Выбери другой.'),
            'START_FAILED':text('Could not open '+name+'. Check the playback setup and retry.',
                                'Не удалось открыть '+name+'. Проверь настройку воспроизведения и повтори.')}
        return {'ready':ready,'busy':preparing,'status':text('Connected','Подключён') if ready else
                text('Signed in · connecting player','Вход выполнен · подключаю плеер') if is_yandex and signed_in else
                text('Preparing…','Подготавливаю…') if preparing else
                text('Finish sign-in','Заверши вход') if self.pending[source] else text('Not connected','Не подключён'),
                'description':errors.get(error) or (error if is_yandex else '') or (text('Sign-in succeeded. Waiting for the site player; open its window if this persists.',
                    'Вход выполнен. Ожидаю плеер сайта; если это не проходит, открой его окно.') if is_yandex and signed_in and not ready else
                    text('Your library, search and music are ready inside Emberbox.',
                    'Медиатека, поиск и музыка доступны внутри Emberbox.') if ready else
                    text('Sign in by code at ya.ru/device. Your password stays on Yandex; the token is saved in your desktop keyring. Yandex Plus is required.',
                         'Войди по коду на ya.ru/device. Пароль остаётся у Яндекса; токен хранится в системной связке ключей. Нужен Яндекс Плюс.') if is_yandex else
                    text('Sign in to Spotify inside Ember. No desktop client needed; playback follows your account plan.', 'Войди в Spotify прямо в Ember. Отдельный клиент не нужен; воспроизведение зависит от тарифного плана.') if source=='spotify' else
                    text('Sign in to your Apple Account. Your library will appear here. A subscription is needed for full songs.',
                         'Войди в Apple Account — медиатека появится здесь. Для полных треков нужна подписка.')),
                'button':text('Yandex Music account','Аккаунт Яндекс Музыки') if is_yandex and ready else
                text(name+' account','Аккаунт '+name) if ready else
                text('Retry connection','Повторить подключение') if error else text('Sign in to Yandex Music','Войти в Яндекс Музыку') if is_yandex else text('Sign in to '+name,'Войти в '+name),
                'details':bool(error) and not is_yandex}

    def connect(self,source):
        player = self.web_player(source)
        if player and not self.closed:
            player.ensure_started()
            if player.connected:
                login = not self.state(source)['ready'] and not player.state.get('loading')
                self.pending[source] = player.signing_in = login
                self.waiting_since = time.monotonic()
                if self.retry_loading(player):
                    player.checking_since = self.waiting_since
                    player.action('show', reload=True)
                else:
                    player.action('login' if login else 'show')
            self.changed()
            return
        if sys.platform == 'darwin' and source not in ('yandex-music', 'spotify', 'apple-music'):
            return
        if self.closed:
            return
        if source=='youtube':return self.youtube.connect()
        if source=='soundcloud':
            self.soundcloud_error=not (self.soundcloud and self.soundcloud())
            self.changed()
            return
        if source == 'spotify' and not self.spotify_web:
            if not self.spotify and not self.spotify_session():
                launch(['xdg-open','https://www.spotify.com/download/linux/'])
                return
            self.pending[source] = True
            self.open_spotify()
            self.changed()
            return
        if self.preparing:
            return
        service=self.spotify_web if source=='spotify' else self.yandex if source=='yandex-music' else self.apple
        if not service:return
        if source=='yandex-music':
            self.pending[source] = not service.connected
            self.waiting_since = time.monotonic()
            service.action('show')
            self.changed()
            return
        if service.connected:
            self.pending[source] = not bool(service.state.get('authorized'))
            self.waiting_since = time.monotonic()
            service.action('show')
            self.changed()
            return
        self.preparing = True
        self.preparing_source = self.error_source = source
        self.error = ''
        self.changed()
        self.pool.submit(spotify_web.prepare if source=='spotify' else apple_setup.prepare,self.runtime,self.module).add_done_callback(
            lambda item:GLib.idle_add(self._prepared,item,source))

    def _prepared(self,future,source='apple-music'):
        self.preparing = False
        if self.closed:
            return False
        try:
            future.result()
            self.pending[source] = True
            self.waiting_since = time.monotonic()
            service=self.spotify_web if source=='spotify' else self.yandex if source=='yandex-music' else self.apple
            service.error = ''
            service.action('show')
        except apple_setup.SetupError as error:self.error = str(error)
        except Exception:self.error = 'START_FAILED'
        self.changed()
        return False

    def listen(self,source):
        self.choose_source(source)

    def close(self):
        self.closed = True
        self.youtube.close()
        self.pool.shutdown(wait=False,cancel_futures=True)
