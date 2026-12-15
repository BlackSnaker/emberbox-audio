"""Play publisher audio and video with the existing asynchronous libmpv transport."""
from concurrent.futures import ThreadPoolExecutor
import os

from gi.repository import GLib

from podcast_catalog import public_network, public_url
from source_picker import text
from youtube_audio import YouTubeAudio
from youtube_search import mpv_quoted


class PodcastAudio(YouTubeAudio):
    client_name = 'Emberbox Apple Podcasts'
    source_name = 'Apple Podcasts'
    media_tags = False

    def __init__(self, changed):
        super().__init__(changed, persistent=False)
        self.resolver = ThreadPoolExecutor(max_workers=2, thread_name_prefix='podcast-stream')
        self.resolve_generation = 0
        self.last_video_update = 0
        self.recent = {}
        self.surface = None
        self.video_size = None
        self.resolve_job = None

    def _on_property(self, name, value):
        if self.enabled and self.current and self.loaded and not self.loading:
            key = self.current['id']
            if name == 'eof-reached' and value:
                self.recent.pop(key, None)
            elif name == 'time-pos' and value is not None and not self.eof:
                # Keep the clock accurate without rebuilding the music UI for each video frame.
                if self.current.get('video') and not self.paused:
                    now = GLib.get_monotonic_time()
                    if now - self.last_video_update < 125000 and abs(value-self.position) < .5:
                        self.position = max(0., float(value))
                        return False
                    self.last_video_update = now
                self.recent.pop(key, None)
                if value >= 3 and (not self.duration or value < self.duration-2):
                    item = dict(self.current, duration_ms=int(self.duration*1000))
                    self.recent[key] = item, value
                    if len(self.recent) > 3:
                        del self.recent[next(iter(self.recent))]
        return super()._on_property(name, value)

    def display_options(self):
        return dict(vid='no', vo='libmpv', input_vo_keyboard=False, osc=False)

    def resize_video(self, size):
        if self.video_size == size:
            return
        self.video_size = size
        if size and self.surface and self.surface.target:
            self.surface.resize(size)
            return
        self.sync_video()

    def sync_video(self):
        if not self.mpv or self.closed:
            return
        item = self.current or {}
        visible = (self.enabled and self.loaded and self.video_size and
                   item.get('video') and not item.get('audio_only'))
        if visible and not self.surface:
            try:
                from podcast_video import VideoSurface
                self.surface = VideoSurface(self.mpv)
            except (ImportError, AttributeError, RuntimeError, ValueError, OSError):
                self.error = text('Video unavailable. Playing audio.', 'Видео недоступно. Включён звук.')
                return
        if self.surface:
            self.surface.resize(self.video_size if visible else None)
        self.mpv.command_async('set', 'vid', 'auto' if visible else 'no')

    def player_options(self):
        return dict(ytdl=False, network_timeout=12,
                    demuxer_lavf_o='protocol_whitelist='+mpv_quoted('https,http,tls,tcp,crypto'))

    def media_url(self, item):
        return public_url(item.get('url'))

    def play(self, item, queue=None, start=0):
        if not self.enabled or self.closed:
            return
        self.resolve_generation += 1
        if self.resolve_job:
            self.resolve_job.cancel()
        generation = self.resolve_generation
        if self.surface:
            self.surface.resize(None)
        self.current = item
        if queue is not None:
            self.queue = list(queue)[:200]
        self.index = next((i for i, value in enumerate(self.queue) if value['id'] == item['id']), -1)
        self.position, self.duration = start, float(item.get('duration_ms') or 0) / 1000
        self.loading, self.loaded, self.eof, self.paused, self.failed = True, False, False, False, False
        self.error = ''
        self.quality = {}
        if self.watchdog:
            GLib.source_remove(self.watchdog)
            self.watchdog = 0
        if self.mpv:
            self.mpv.command_async('set', 'pause', 'yes')
            self.mpv.command_async('set', 'vid', 'no')
        self.changed()
        self.resolve_job = self.resolver.submit(public_network, item.get('url'))
        self.resolve_job.add_done_callback(lambda future: GLib.idle_add(
            self._resolved, generation, item, start, future, priority=GLib.PRIORITY_DEFAULT))

    def _resolved(self, generation, item, start, future):
        if self.closed or not self.enabled or generation != self.resolve_generation:
            return False
        self.resolve_job = None
        try:
            url = future.result()
        except (OSError, ValueError):
            return self._failure(text('Could not reach the podcast publisher.', 'Не удалось подключиться к издателю подкаста.'))
        paused = self.paused
        episodes = self.queue
        # The music transport normally retains 50 items. Keep the publisher's
        # entire visible episode list in the podcast session.
        super().play(dict(item, url=url, duration=self.duration), None, start)
        self.queue = episodes or [self.current]
        self.index = next((i for i, value in enumerate(self.queue) if value['id'] == item['id']), 0)
        self.paused = paused or self.failed
        return False

    def set_video(self, visible):
        if self.enabled and self.mpv and self.loaded and (self.current or {}).get('video'):
            self.current['audio_only'] = not visible
            self.sync_video()

    def _loaded(self):
        if self.resolve_job is not None or not self.enabled:
            return False
        result = super()._loaded()
        self.sync_video()
        return result

    def set_enabled(self, enabled):
        if not enabled:
            if self.mpv:
                self.mpv.command_async('set', 'vid', 'no')
            self.resolve_generation += 1
            if self.resolve_job:
                self.resolve_job.cancel()
                self.resolve_job = None
            if self.watchdog:
                GLib.source_remove(self.watchdog)
                self.watchdog = 0
            self.loading = False
        super().set_enabled(enabled)

    @property
    def connected(self):
        return bool(self.mpv)

    @property
    def pid(self):
        return os.getpid()

    @property
    def state(self):
        item = self.current or {}
        return {**item, 'url': '', 'ready': True, 'authorized': True, 'kind': 'episode',
                'duration': self.duration, 'position': self.position, 'ended': self.eof,
                'playing': bool(self.loaded and not self.paused and not self.eof),
                'canNext': bool(item and self.index + 1 < len(self.queue)),
                'canPrevious': bool(item and (self.index > 0 or self.position > 3)),
                'canSeek': bool(self.loaded and self.duration)}

    def action(self, method, **values):
        if method == 'seek':
            self.seek(values['position'])
        elif method == 'transport':
            action = values.get('action')
            if action == 'toggle':
                if self.loading:
                    self.paused = not self.paused
                else:
                    self.toggle()
            elif action in ('previous', 'next'):
                self.skip(-1 if action == 'previous' else 1)
            elif action == 'pause' and not self.paused:
                self.paused = True
                if self.mpv:
                    self.mpv.command_async('set', 'pause', 'yes')

    def restart(self):
        if self.current:
            self.play(self.current, start=self.position)

    def close(self):
        self.set_enabled(False)
        self.resolver.shutdown(wait=False, cancel_futures=True)
        if self.surface:
            self.surface.close()
            self.surface = None
        super().close()
