"""Audio-only YouTube transport. Optional dedicated YouTube session."""
import sys
import json
import re
from pathlib import Path
import threading
from types import SimpleNamespace
from gi.repository import GLib
from paths import CONFIG_DIR
from youtube_account import browser_profile
from source_picker import text
from youtube_search import yt_dlp_executable, ytdl_raw_options, mpv_quoted, video_url

STATE = CONFIG_DIR / 'youtube.json'
CLIENT_NAME = 'Emberbox Audio YouTube'


class YouTubeAudio:
    client_name = CLIENT_NAME
    source_name = 'YouTube'
    media_tags = True

    def __init__(self, changed, *, persistent=True):
        self.changed = changed
        self.persistent=persistent;self.flow_cancel=None
        self.mpv = self.open_player = None
        self.prepared = self.next_item = None
        self.next_timer = self.expiry = 0
        self.retried = self.login_required = self.unavailable = False
        self.closed = False
        self.enabled = False
        self.current = None
        self.queue = []
        self.index = -1
        self.position = self.duration = 0.
        self.paused, self.loaded, self.loading = True, False, False
        self.failed = self.eof = False
        self.error = ''
        self.watchdog = 0
        self.save_timer = 0
        self.open_request = 0
        self.quality = {}
        try:
            if not persistent:return
            saved = json.loads(STATE.read_text())
            for item in saved.get('queue', [])[:50]:
                parsed = video_url(str(item.get('url', '')))
                if parsed:
                    self.queue.append({**item, 'url': parsed[0]})
            index = int(saved.get('index', -1))
            if 0 <= index < len(self.queue):
                self.index = index
                self.current = self.queue[index]
                self.position = max(0., float(saved.get('position', 0)))
                self.duration = float(self.current.get('duration') or 0)
        except (OSError, ValueError, TypeError, KeyError):
            pass

    def player_options(self):
        options = ytdl_raw_options()
        if self.media_tags and (profile := browser_profile()):
            options += ',cookies-from-browser=' + mpv_quoted(profile)
        return dict(ytdl=True,ytdl_format='bestaudio/best',
                    script_opts='ytdl_hook-ytdl_path='+mpv_quoted(yt_dlp_executable()),
                    ytdl_raw_options=options)

    def media_url(self, item):
        parsed = video_url(str(item.get('url', '')))
        return parsed[0] if parsed else ''

    def display_options(self):
        return dict(vid='no', vo='null', input_vo_keyboard=False, osc=False)

    def _ensure_player(self):
        if self.mpv:
            return True
        try:
            self.mpv = self._make_player()
            return True
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            self.mpv = None
            self.error = text('{} needs libmpv and python-mpv. See installation notes.',
                              'Для {} нужны libmpv и python-mpv. См. инструкцию установки.').format(self.source_name)
            self.failed = True
            self.changed()
            return False

    def _make_player(self):
        import mpv
        def log(level, prefix, message):
            detail = message.lower()
            if 'sign in' in detail:
                emit('login')
            elif any(reason in detail for reason in (
                    'requested format is not available', 'this video is unavailable',
                    'private video', 'the page needs to be reloaded')):
                emit('unavailable')

        player = mpv.MPV(
            **(dict(log_handler=log, loglevel='warn', cache_secs=12) if self.media_tags else {}),
            config=False, idle=True, keep_open=True, **self.display_options(),
            audio_display='no', force_window=False, input_default_bindings=False,
            terminal=False, osd_level=0,
            ao='coreaudio' if sys.platform == 'darwin' else 'pulse', volume=100, volume_max=100, mute=False,
            audio_client_name=self.client_name,
            demuxer_max_bytes=16*1024*1024,demuxer_max_back_bytes=1024*1024,
            **self.player_options())
        def emit(kind, *args):
            request = self.open_request if player is self.mpv else None
            GLib.idle_add(self._dispatch, player, request, kind, *args,
                          priority=GLib.PRIORITY_DEFAULT)

        for name in ('time-pos', 'duration', 'pause', 'eof-reached',
                     'paused-for-cache', 'media-title', 'metadata',
                     'audio-codec-name','audio-params','audio-out-params','audio-bitrate'):
            player.observe_property(name, lambda key, value: emit('property', key, value))

        @player.event_callback('file-loaded')
        def file_loaded(_event):
            emit('loaded')

        @player.event_callback('end-file')
        def end_file(event):
            if event.data and event.data.reason == mpv.MpvEventEndFile.ERROR:
                emit('error')
        return player

    def _dispatch(self, player, request, kind, *args):
        if self.closed:
            return False
        if player is self.mpv:
            if request is not None and request != self.open_request:
                return False
            if kind == 'property':
                return self._on_property(*args)
            if kind == 'loaded':
                return self._loaded()
            if kind == 'error':
                return self._stream_error()
            if kind == 'login':
                self.login_required = True
            if kind == 'unavailable':
                self.unavailable = True
        elif self.prepared and player is self.prepared.player:
            if kind == 'error':
                self._discard()
            elif kind == 'loaded':
                self.prepared.ready = True
            elif kind == 'property' and args[0] in (
                    'duration', 'media-title', 'metadata', 'audio-codec-name',
                    'audio-params','audio-out-params', 'audio-bitrate'):
                self.prepared.properties[args[0]] = args[1]
        return False

    def _discard(self):
        for timer in (self.expiry, self.next_timer):
            if timer:
                GLib.source_remove(timer)
        self.expiry = self.next_timer = 0
        if self.prepared:
            player, self.prepared = self.prepared.player, None
            threading.Thread(target=player.terminate, daemon=True).start()
        return False

    def _expire(self):
        self.expiry = 0
        return self._discard()

    def prime(self, item):
        if not self.media_tags or self.closed or not self.enabled or self.loading or item.get('live'):
            return
        url = self.media_url(item)
        if not url or (self.current and url == self.current.get('url') and self.loaded):
            return
        if self.prepared and self.prepared.url == url:
            return
        self._discard()
        try:
            player = self._make_player()
            self.prepared = SimpleNamespace(player=player, url=url, ready=False, properties={})
            self._load_file(player, url, 0)
            self.expiry = GLib.timeout_add_seconds(600, self._expire)
        except (ImportError, OSError, RuntimeError, ValueError):
            self._discard()

    def _prime_next(self):
        self.next_timer = 0
        if self.next_item:
            self.prime(self.next_item)
        return False

    def _stream_error(self):
        if self.closed or self.failed:
            return False
        if self.media_tags and self.login_required:
            return self._failure(text('Sign in to YouTube ›', 'Войти в YouTube ›'))
        if self.media_tags and self.unavailable:
            return self._failure(text('YouTube did not provide an audio stream.',
                                      'YouTube не предоставил аудиопоток для этого трека.'))
        if self.media_tags and self.enabled and not self.retried and self.current:
            self.retried = True
            self.open_request += 1
            self.loading, self.loaded = True, False
            self._load_file(self.mpv, self.current['url'], self.position)
            self._watch()
            self.changed()
            return False
        return self._failure(text('This audio stream could not be played.',
                                  'Не удалось воспроизвести аудиопоток.'))

    def set_enabled(self, enabled):
        if not enabled and self.flow_cancel:self.flow_cancel()
        self.enabled = enabled
        if not enabled:
            self._discard()
            self.paused = True
            if self.mpv:
                self.mpv.command_async('set', 'pause', 'yes')
            self.save()

    def _set_queue(self, item, queue):
        if queue is not None:
            self.queue = [dict(entry) for entry in queue][:50]
        if not any(entry.get('id') == item.get('id') for entry in self.queue):
            self.queue = [self.current]
        self.index = next((i for i, entry in enumerate(self.queue)
                           if entry.get('id') == self.current.get('id')), 0)
        self.next_item = self.queue[self.index+1] if self.index+1 < len(self.queue) else None

    def play(self, item, queue=None, start=0):
        if self.flow_cancel:self.flow_cancel()
        url = self.media_url(item)
        if not url:
            return
        # Repeated clicks must not restart extraction or lose its callbacks.
        if (self.media_tags and self.current and self.current.get('url') == url
                and self.mpv and self.mpv is self.open_player and not self.failed and not item.get('live') and not start
                and ((self.loading and not self.position) or (self.loaded and self.duration))):
            self._set_queue(item, queue)
            self.paused = not self.enabled
            if self.loaded:
                self.eof = False
                self.position = 0.
                self.mpv.command_async('seek', 0., 'absolute+exact')
                self.mpv.command_async('set', 'pause', 'yes' if self.paused else 'no')
                if not self.next_timer:
                    self.next_timer = GLib.timeout_add(900, self._prime_next)
            self.save()
            self.changed()
            return
        self.open_request += 1
        warm = self.prepared
        if warm and warm.url == url and not start:
            self.prepared = None
            old, self.mpv = self.mpv, warm.player
            if old:
                old.command_async('set', 'pause', 'yes')
                threading.Thread(target=old.terminate, daemon=True).start()
        else:
            warm = None
        self._discard()
        self.retried = self.login_required = self.unavailable = False
        self.current = dict(item, url=url)
        self._set_queue(item, queue)
        self.position, self.duration = float(start), float(item.get('duration') or 0)
        self.loaded, self.loading, self.failed, self.eof = False, True, False, False
        self.quality = {}
        self.paused = not self.enabled
        self.error = ''
        self.save()
        if not self._ensure_player():
            self.loading = False
            return
        self.open_player = self.mpv
        self._watch()
        if warm:
            for name, value in warm.properties.items():
                self._on_property(name, value)
            if warm.ready:
                self._loaded()
                return
        else:
            self._load_file(self.mpv, url, start)
        self.changed()

    def _load_file(self, player, url, start):
        # A player can outlive a login/logout. Refresh before every load.
        if self.media_tags and hasattr(player, '__setitem__'):
            player['ytdl-raw-options'] = self.player_options()['ytdl_raw_options']
        args = ['loadfile', url, 'replace']
        try:
            version = player.mpv_version_tuple
        except AttributeError:
            match = re.search(r'(\d+)\.(\d+)', player.mpv_version)
            version = tuple(map(int, match.groups())) if match else ()
        if version >= (0, 38):
            args.append(-1)
        # Extraction can finish after a source switch: start paused, then let
        # _loaded use the current source choice before enabling any sound.
        args.append(f'start={max(0., float(start))},pause=yes')
        player.command_async(*args)

    def _watch(self):
        if self.watchdog:
            GLib.source_remove(self.watchdog)
        self.watchdog = GLib.timeout_add_seconds(20 if self.media_tags else 50, self._load_timeout, self.open_request)

    def _loaded(self):
        if self.closed or self.failed:
            return False
        self.unavailable = self.login_required = False
        self.loading, self.loaded, self.failed = False, True, False
        if self.watchdog:
            GLib.source_remove(self.watchdog)
            self.watchdog = 0
        if self.media_tags and self.enabled and not self.next_timer:
            self.next_timer = GLib.timeout_add(900, self._prime_next)
        # Initial 'pause=yes' notifications are ignored while loading.
        self.mpv.command_async('set', 'pause', 'yes' if self.paused or not self.enabled else 'no')
        self.changed()
        return False

    def _property(self, name, value):
        GLib.idle_add(self._on_property, name, value, priority=GLib.PRIORITY_DEFAULT)

    def _on_property(self, name, value):
        if self.closed:
            return False
        if name in ('audio-codec-name','audio-params','audio-out-params','audio-bitrate'):
            if not (self.loading or self.loaded) or self.failed:return False
            self.quality['evidence']='mpv'
            if name=='audio-codec-name':self.quality['codec']=str(value or '').lower()
            elif name=='audio-params':
                params=value if isinstance(value,dict) else {}
                self.quality.update(sampleRate=params.get('samplerate',0),channels=params.get('channel-count',0))
                if (self.current or {}).get('source')=='local':
                    self.quality['bitDepth']=self.current.get('bitDepth',0)
            elif name=='audio-out-params':
                params=value if isinstance(value,dict) else {}
                self.quality.update(outputSampleRate=params.get('samplerate',0),outputChannels=params.get('channel-count',0))
            else:self.quality['bitrate']=value or 0
        if name == 'time-pos' and value is not None:
            self.position = max(0., float(value))
            if not self.save_timer:
                self.save_timer = GLib.timeout_add_seconds(5, self.save)
        elif name == 'duration' and value:
            self.duration = float(value)
        elif name == 'pause' and not self.loading:
            self.paused = bool(value)
        elif name == 'eof-reached':
            self.eof = bool(value)
            if value and self.enabled and not self.loading and not self.failed:
                if self.index + 1 < len(self.queue):
                    self.play(self.queue[self.index+1])
                else:
                    self.paused = True
        elif name == 'media-title' and value and self.current and self.media_tags:
            title = str(value).strip()
            if (title and title != self.current.get('id') and
                    not re.match(r'^(?:watch[?]|videoplayback|https?://|ytdl://)', title, re.I)):
                self.current['title'] = title
        elif name == 'metadata' and value and self.current and self.media_tags:
            metadata = {key.lower(): item for key, item in value.items()}
            channel = metadata.get('uploader') or metadata.get('artist') or metadata.get('channel')
            if channel:
                self.current['channel'] = str(channel)
        self.changed()
        return False

    def _load_timeout(self, request):
        self.watchdog = 0
        if not self.closed and request == self.open_request and self.loading:
            self.mpv.command_async('stop')
            self._failure(text('{} took too long. Try again.', '{} долго отвечает. Попробуй ещё раз.').format(self.source_name))
        return False

    def _failure(self, message):
        if self.closed:
            return False
        self.error = message
        self.loading, self.loaded, self.paused, self.failed = False, False, True, True
        self.quality = {}
        if self.watchdog:
            GLib.source_remove(self.watchdog)
            self.watchdog = 0
        self.changed()
        return False

    def toggle(self):
        if self.flow_cancel:self.flow_cancel()
        if not self.current:
            return
        if self.media_tags and self.loading:
            self.paused = not self.paused
        elif not self.loaded or self.failed:
            self.play(self.current, start=0 if self.failed else self.position)
        elif self.eof:
            self.seek(0)
            self.paused = False
            self.mpv.command_async('set', 'pause', 'no')
        else:
            self.paused = not self.paused
            self.mpv.command_async('set', 'pause', 'yes' if self.paused else 'no')
        self.changed()

    def skip(self, direction):
        if direction < 0 and self.position > 3 and self.loaded:
            self.seek(0)
        elif 0 <= self.index+direction < len(self.queue):
            self.play(self.queue[self.index+direction])

    def seek(self, position):
        if self.flow_cancel:self.flow_cancel()
        if self.mpv and self.loaded and self.duration:
            self.mpv.command_async('seek', max(0.,min(self.duration,float(position))), 'absolute+exact')

    def save(self):
        self.save_timer = 0
        if not self.persistent:return False
        STATE.parent.mkdir(parents=True, exist_ok=True)
        temporary = STATE.with_suffix('.next.json')
        temporary.write_text(json.dumps({'queue':self.queue,'index':self.index,'position':self.position}))
        temporary.replace(STATE)
        return False

    def close(self):
        self.closed = True
        self.open_player = None
        self._discard()
        for timer in (self.watchdog, self.save_timer):
            if timer:
                GLib.source_remove(timer)
        self.watchdog = self.save_timer = 0
        self.save()
        if self.mpv:
            player, self.mpv = self.mpv, None
            # libmpv shutdown may wait for an extractor; never block GTK.
            threading.Thread(target=player.terminate, daemon=True).start()
