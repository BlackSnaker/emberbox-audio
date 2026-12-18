"""Load VK's catalogue in the background using a persistent WebKit profile."""

import json
from pathlib import Path
import time
from urllib.parse import urlsplit

import gi
gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk

from paths import CACHE_DIR, CONFIG_DIR
from source_picker import text
from sources import Session


VK_HOME = 'https://vk.com/'
VK_SITE = 'https://vk.ru/audio'
VK_CATALOG_PLAYER = 'org.mpris.MediaPlayer2.emberbox_vk_catalog'
MEDIA_HOSTS = frozenset({'vk.com', 'vk.ru', 'www.vk.com', 'www.vk.ru', 'm.vk.com', 'm.vk.ru', 'music.vk.com'})
ARTWORK_DOMAINS = ('vk.com', 'vk.ru', 'userapi.com', 'vkuseraudio.net', 'vkuserphoto.ru', 'vk-cdn.net')
VK_HOSTS = frozenset({
    'vk.com', 'vk.ru', 'www.vk.com', 'www.vk.ru', 'm.vk.com', 'm.vk.ru',
    'id.vk.com', 'id.vk.ru', 'login.vk.com', 'login.vk.ru',
    'oauth.vk.com', 'oauth.vk.ru', 'music.vk.com',
})
CATALOG_CSS = b'''
    .vk-catalog, headerbar.vk-catalog {
        background: #23211e;
        color: #ebdbb2;
    }
    .vk-catalog headerbar, headerbar.vk-catalog {
        background-image: linear-gradient(to bottom, #302a24, #1d1b19);
        border-bottom: 1px solid #494034;
        box-shadow: none;
    }
    .vk-catalog button {
        background: #312a22;
        color: #ebdbb2;
        border: 1px solid #504133;
        border-radius: 12px;
        box-shadow: none;
    }
    .vk-catalog button:hover { background: #453628; color: #fabd68; }
    .vk-catalog button:disabled { opacity: 0.45; }
    .vk-load-status {
        background: #26221e;
        border: 1px solid #514435;
        border-radius: 16px;
        color: #ebdbb2;
        padding: 18px 24px;
    }
'''


def allowed_page(uri):
    try:
        url = urlsplit(uri)
        return (url.scheme == 'https' and url.hostname in VK_HOSTS and url.port in (None, 443)
                and url.username is None and url.password is None)
    except ValueError:
        return False


def allowed_artwork(uri):
    if not isinstance(uri, str) or len(uri) > 2048:
        return False
    try:
        url = urlsplit(uri)
        host = url.hostname or ''
        return (url.scheme == 'https' and url.port in (None, 443) and url.username is None and url.password is None
                and any(host == domain or host.endswith('.' + domain) for domain in ARTWORK_DOMAINS))
    except ValueError:
        return False


class VKCatalog:
    def __init__(self, open_browser, changed=lambda: None, show_collection=None):
        self.open_browser = open_browser
        self.changed = changed
        self.show_collection = show_collection
        self.window = None
        self.view = None
        self.session = None
        self.reading = False
        self.watch = 0
        self.load_id = 0
        self.browse_generation = 0
        self.browse_timer = 0
        self.prepare_failed = False
        self.page_failed = False
        self.committed = False

    def prepare(self):
        if self.prepare_failed:
            return False
        if self.window is None:
            try:
                self.build()
            except (ImportError, OSError, RuntimeError, ValueError):
                self.close()
                self.prepare_failed = True
                return False
            self.view.load_uri(VK_SITE)
        return True

    def show(self):
        self.prepare_failed = False
        if not self.prepare():
            return False
        self.window.present()
        return True

    def build(self):
        gi.require_version('WebKit2', '4.1')
        from gi.repository import WebKit2

        profile = CONFIG_DIR / 'vk-web-profile'
        cache = CACHE_DIR / 'vk-web-profile'
        for folder in (profile, cache):
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        manager = WebKit2.WebsiteDataManager(base_data_directory=str(profile), base_cache_directory=str(cache))
        context = WebKit2.WebContext.new_with_website_data_manager(manager)
        context.set_sandbox_enabled(True)
        manager.get_cookie_manager().set_persistent_storage(str(profile / 'cookies.sqlite'),
                                                            WebKit2.CookiePersistentStorage.SQLITE)

        window = self.window = Gtk.Window(title='Emberbox Audio · VK')
        window.set_default_size(1100, 760)
        window.connect('destroy', self._destroyed)
        window.connect('delete-event', lambda widget, _event: widget.hide_on_delete())
        window.get_style_context().add_class('vk-catalog')
        self.view = WebKit2.WebView.new_with_context(context)
        self.view.get_settings().set_enable_developer_extras(False)
        for name in ('vk_media_session.js', 'vk_collections.js'):
            script = WebKit2.UserScript.new(Path(__file__).with_name(name).read_text(encoding='utf-8'),
                                            WebKit2.UserContentInjectedFrames.TOP_FRAME,
                                            WebKit2.UserScriptInjectionTime.START,
                                            [f'https://{host}/*' for host in sorted(MEDIA_HOSTS)], None)
            self.view.get_user_content_manager().add_script(script)
        background = Gdk.RGBA()
        background.parse('#191715')
        self.view.set_background_color(background)

        header = Gtk.HeaderBar(title=text('VK Music', 'VK Музыка'), subtitle='Emberbox Audio', show_close_button=True)
        header.get_style_context().add_class('vk-catalog')
        window.set_titlebar(header)
        self.back = Gtk.Button.new_from_icon_name('go-previous-symbolic', Gtk.IconSize.BUTTON)
        self.back.get_accessible().set_name(text('Back', 'Назад'))
        self.back.set_sensitive(False)
        self.back.connect('clicked', lambda _button: self.view.go_back())
        header.pack_start(self.back)
        reload_button = Gtk.Button.new_from_icon_name('view-refresh-symbolic', Gtk.IconSize.BUTTON)
        reload_button.get_accessible().set_name(text('Reload', 'Обновить'))
        reload_button.connect('clicked', lambda _button: self.view.reload())
        header.pack_start(reload_button)
        browser_button = Gtk.Button(label=text('Open in browser', 'Открыть в браузере'))
        browser_button.connect('clicked', lambda _button: self.open_browser())
        header.pack_end(browser_button)
        if self.show_collection:
            collection_button = Gtk.Button(label=text('Show in Ember', 'Показать в Ember'))
            collection_button.connect('clicked', lambda _button: self._show_collection())
            header.pack_end(collection_button)

        body = Gtk.Overlay()
        self.status = Gtk.Label(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.status.set_line_wrap(True)
        self.status.set_max_width_chars(44)
        self.status.set_no_show_all(True)
        self.status.get_style_context().add_class('vk-load-status')
        body.add(self.view)
        body.add_overlay(self.status)
        body.set_overlay_pass_through(self.status, True)
        window.add(body)

        css = Gtk.CssProvider()
        css.load_from_data(CATALOG_CSS)
        def style(widget):
            widget.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
            if isinstance(widget, Gtk.Container):
                widget.forall(style)
        style(window)
        style(header)

        self.view.connect('decide-policy', self._decide_policy, WebKit2)
        self.view.connect('permission-request', self._deny_permission)
        self.view.connect('load-changed', self._load_changed, WebKit2)
        self.view.connect('load-failed', self._load_failed)
        self.view.connect('web-process-terminated', lambda *_args: self._show_failure())
        body.show_all()
        header.show_all()
        window.realize()

    def _decide_policy(self, view, decision, kind, webkit):
        if kind not in (webkit.PolicyDecisionType.NAVIGATION_ACTION, webkit.PolicyDecisionType.NEW_WINDOW_ACTION):
            return False
        uri = decision.get_navigation_action().get_request().get_uri()
        if not allowed_page(uri):
            decision.ignore()
            return True
        if kind == webkit.PolicyDecisionType.NEW_WINDOW_ACTION:
            decision.ignore()
            view.load_uri(uri)
            return True
        return False

    @staticmethod
    def _deny_permission(_view, request):
        request.deny()
        return True

    def _load_changed(self, view, event, webkit):
        self.back.set_sensitive(view.can_go_back())
        if event == webkit.LoadEvent.STARTED:
            self._stop_watch()
            self.load_id += 1
            self.reading = False
            self._set_session(None)
            self.deadline = time.monotonic() + 15
            self.probing = self.committed = self.page_failed = False
            self.status.set_text(text('Loading VK…', 'Загружаю ВКонтакте…'))
            self.status.show()
            self.watch = GLib.timeout_add(500, self._watch_page)
        elif event == webkit.LoadEvent.COMMITTED:
            resource = view.get_main_resource()
            response = resource.get_response() if resource else None
            code = response.get_status_code() if response else 0
            if code >= 400:
                self._show_failure(text(f'VK returned HTTP {code}.', f'ВКонтакте ответил ошибкой HTTP {code}.'))
            else:
                self.committed = True

    def _watch_page(self):
        if time.monotonic() >= self.deadline:
            self.watch = 0
            self._show_failure(text('VK opened a blank page.', 'ВКонтакте открыл пустую страницу.') if self.committed
                               else text('VK took too long to respond.', 'ВКонтакте слишком долго отвечает.'))
            return GLib.SOURCE_REMOVE
        if self.committed and not self.probing:
            self.probing = True
            self.view.evaluate_javascript(
                'Boolean(document.body?.innerText.trim() || document.querySelector("video, input, canvas"))',
                -1, None, None, None, self._page_checked, self.load_id)
        return GLib.SOURCE_CONTINUE

    def _page_checked(self, view, result, load_id):
        if view is not self.view or load_id != self.load_id or not self.watch:
            return
        self.probing = False
        try:
            visible = view.evaluate_javascript_finish(result).to_boolean()
        except GLib.Error:
            return
        if visible:
            self._stop_watch()
            self.status.hide()

    def _stop_watch(self):
        if self.watch:
            GLib.source_remove(self.watch)
            self.watch = 0

    def _load_failed(self, _view, _event, _uri, _error):
        self._show_failure()
        return True

    def _show_failure(self, detail=None):
        self._stop_watch()
        self.page_failed = True
        message = detail or text('VK did not load.', 'ВКонтакте не загрузился.')
        self.status.set_text(message + '\n' + text('Try reloading or open it in your browser.',
                                                    'Обнови страницу или открой её в браузере.'))
        self.status.show()

    def _destroyed(self, _window):
        self._stop_watch()
        self.window = self.view = self.status = self.back = None
        self.reading = False
        self._set_session(None)

    def _show_collection(self):
        self.window.hide()
        self.show_collection()

    def _active_media_page(self):
        uri = self.view.get_uri() if self.view else None
        return bool(uri and allowed_page(uri) and urlsplit(uri).hostname in MEDIA_HOSTS)

    def poll(self):
        if self.reading or not self._active_media_page():
            return
        self.reading = True
        self.view.evaluate_javascript('JSON.stringify(window.emberboxVKMedia?.snapshot() ?? null)',
                                      -1, None, None, None, self._media_checked, self.load_id)

    def _media_checked(self, view, result, load_id):
        if view is not self.view or load_id != self.load_id:
            return
        self.reading = False
        try:
            state = json.loads(view.evaluate_javascript_finish(result).to_string())
        except (GLib.Error, ValueError):
            return
        self._set_session(media_snapshot(state))

    def _set_session(self, session):
        if session != self.session:
            self.session = session
            self.changed()

    def action(self, method, args=None):
        actions = {'PlayPause': 'toggle', 'Play': 'play', 'Pause': 'pause',
                   'Next': 'nexttrack', 'Previous': 'previoustrack', 'SetPosition': 'seekto'}
        if method not in actions or not self._active_media_page():
            return
        position = args.unpack()[1] / 1_000_000 if method == 'SetPosition' else 0
        command = json.dumps([actions[method], position])
        self.view.evaluate_javascript(f'window.emberboxVKMedia?.command(...{command})',
                                      -1, None, None, None, None, None)

    def scan_collection(self, done):
        def loaded(values):
            if not isinstance(values, list):
                done(None)
                return
            items = []
            for value in values[:200]:
                if not isinstance(value, dict):
                    continue
                key, title, kind = (value.get(field) for field in ('key', 'title', 'kind'))
                if not isinstance(key, str) or not key.isascii() or not key.isdecimal() or len(key) > 10:
                    continue
                if not isinstance(title, str) or not title.strip() or kind not in ('album', 'playlist', 'collection', 'song'):
                    continue
                artist, image = value.get('artist'), value.get('image')
                items.append({'id': f'{self.load_id}:{key}', 'title': title[:250], 'kind': kind,
                              'artist': artist[:250] if isinstance(artist, str) else '',
                              'image': image if allowed_artwork(image) else ''})
            done(items)
        self.query('scan', None, loaded)

    def browse_collection(self, category, done):
        self.cancel_browse()
        generation = self.browse_generation
        if not self.prepare():
            done(None)
            return
        if self.page_failed:
            self.view.load_uri(VK_SITE)
        retry_at = time.monotonic() + 15
        cutoff = retry_at + 12
        retried = False

        def finish(items):
            nonlocal retried
            if generation != self.browse_generation:
                return
            now = time.monotonic()
            if items or now >= cutoff:
                done(items)
            else:
                # Retry a stalled landing page once. Leave an open release or player alone.
                if not retried and now >= retry_at and not self.session and self.view.get_uri() == VK_SITE:
                    retried = True
                    self.view.reload()
                self.browse_timer = GLib.timeout_add(500, step)

        def opened(status):
            if generation != self.browse_generation:
                return
            if status == 'ready':
                self.scan_collection(finish)
            else:
                finish(None)

        def step():
            self.browse_timer = 0
            if generation != self.browse_generation:
                return GLib.SOURCE_REMOVE
            if not self.committed or not self._active_media_page():
                finish(None)
            else:
                self._collection_query(f'openSection({json.dumps(category)})', opened)
            return GLib.SOURCE_REMOVE

        step()

    def cancel_browse(self):
        self.browse_generation += 1
        if self.browse_timer:
            GLib.source_remove(self.browse_timer)
            self.browse_timer = 0

    def back_to_collection(self):
        if not self._active_media_page() or not self.view.can_go_back():
            return False
        self.view.go_back()
        return True

    def activate_collection_item(self, item, done):
        generation, _, key = item.get('id', '').partition(':')
        if generation != str(self.load_id) or not key.isascii() or not key.isdecimal():
            done(False)
            return
        self.query('activate', key, done)

    def query(self, op, value, done):
        arg = '' if value is None else json.dumps(value)
        self._collection_query(f'{op}({arg})', done)

    def _collection_query(self, command, done):
        if not self._active_media_page():
            done(None)
            return
        generation = self.load_id
        def completed(view, result, _data):
            if view is not self.view:
                done(None)
                return
            try:
                value = json.loads(view.evaluate_javascript_finish(result).to_string())
            except (GLib.Error, ValueError):
                value = None
            # Opening a card may navigate while the script reply is in flight.
            done(value if generation == self.load_id or command.startswith('activate(') else None)
        expression = f'JSON.stringify(window.emberboxVKCollections?.{command} ?? null)'
        self.view.evaluate_javascript(expression, -1, None, None, None, completed, None)

    def close(self):
        self.cancel_browse()
        if self.window is not None:
            self.window.destroy()


def media_snapshot(state):
    if not isinstance(state, dict):
        return None

    def label(key):
        value = state.get(key, '')
        return value[:512].strip() if isinstance(value, str) else ''

    def microseconds(key):
        value = state.get(key, 0)
        return int(value * 1_000_000) if type(value) in (int, float) and 0 <= value <= 604800 else 0

    duration = microseconds('duration')
    if not label('title') and not duration and not state.get('playing'):
        return None
    image = state.get('image', '')
    metadata = {'xesam:title': label('title'), 'xesam:artist': [label('artist')] if label('artist') else [],
                'xesam:album': label('album'), 'mpris:length': duration, 'mpris:trackid': '/emberbox/vk/current'}
    if allowed_artwork(image):
        metadata['mpris:artUrl'] = image
    return Session(VK_CATALOG_PLAYER, identity='Emberbox VK', properties={
        'Metadata': metadata, 'Position': microseconds('position'),
        'PlaybackStatus': 'Playing' if state.get('playing') is True else 'Paused',
        'CanControl': state.get('canToggle') is True, 'CanSeek': state.get('canSeek') is True,
        'CanGoNext': state.get('canNext') is True, 'CanGoPrevious': state.get('canPrevious') is True,
    })
