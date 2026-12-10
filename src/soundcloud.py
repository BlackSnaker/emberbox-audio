"""Public SoundCloud catalogue and the in-player audio transport."""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import re
from urllib.parse import urlsplit

from gi.repository import GLib
from local_audio import NativeLibraryAudio
from source_picker import text
from youtube_search import mpv_quoted, yt_dlp_executable


def _public_path(value):
    try:
        parsed = urlsplit(value if '://' in value else 'https://' + value)
    except ValueError:
        return ''
    if (parsed.scheme not in ('http', 'https') or
            parsed.netloc.lower() not in ('soundcloud.com', 'www.soundcloud.com', 'm.soundcloud.com')):
        return ''
    return parsed.path.rstrip('/')


def public_url(value, *, sets=False):
    path = _public_path(value)
    pattern = r'/[\w-]+/sets/[\w-]+' if sets else r'/[\w-]+/[\w-]+'
    if re.fullmatch(pattern, path) or (sets and re.fullmatch(r'/[\w-]+/[\w-]+', path)):
        return 'https://soundcloud.com' + path
    return ''


def profile_url(value, track_url=''):
    path = _public_path(value)
    if re.fullmatch(r'/[\w-]+', path):
        return 'https://soundcloud.com' + path
    if track := public_url(track_url, sets=True):
        return track.rsplit('/', 2)[0] if '/sets/' in track else track.rsplit('/', 1)[0]
    return ''


def artwork_url(value):
    try:
        parsed = urlsplit(str(value or ''))
    except ValueError:
        return ''
    if (parsed.scheme == 'https' and not parsed.username and not parsed.password
            and parsed.netloc.lower() == parsed.hostname and (parsed.hostname or '').endswith('.sndcdn.com')):
        return parsed.geturl()
    return ''


def search_command(query):
    url = public_url(query, sets=True)
    if not url and ('://' in query or query.startswith(('soundcloud.com/', 'on.soundcloud.com/', 'snd.sc/'))):
        raise ValueError(text('Use a public SoundCloud track or playlist link.',
                              'Вставь публичную ссылку SoundCloud на трек или плейлист.'))
    return catalogue_command(url or f'scsearch20:{query}', '--playlist-end', '30')


def catalogue_command(url, option, window):
    return [yt_dlp_executable(), '--ignore-config', '--flat-playlist', option, window,
            '--dump-single-json', '--no-warnings', '--socket-timeout', '10', '--retries', '1',
            '--extractor-retries', '1', '--', url]


def search_items(payload):
    return track_items(json.loads(payload))


def track_items(data, profile=None):
    profile = profile or {}
    seen = set()
    for item in data.get('entries', [data]) or []:
        if not isinstance(item, dict):
            continue
        ident = str(item.get('id') or '')
        url = next((url for key in ('webpage_url', 'url')
                    if (url := public_url(str(item.get(key) or '')))), '')
        if not url or not re.fullmatch(r'[0-9]{1,20}', ident) or ident in seen:
            continue
        seen.add(ident)
        image = str(item.get('thumbnail') or '')
        if not image:
            image = next((entry['url'] for entry in reversed(item.get('thumbnails') or [])
                          if isinstance(entry, dict) and entry.get('url')), '')
        image = artwork_url(image)
        try:
            duration = float(item.get('duration') or 0)
            duration = max(0, min(86400, duration)) if math.isfinite(duration) else 0
        except (ValueError, TypeError):
            duration = 0
        author_url = profile_url(str(item.get('uploader_url') or ''), url)
        artist = item.get('artist') or item.get('uploader') or ''
        if not artist and author_url == profile.get('url'):
            artist = profile.get('name','')
        yield dict(id=ident, uri='soundcloud:track:'+ident, url=url, source='soundcloud',
                   kind='song', title=item.get('title') or url.rsplit('/',1)[-1].replace('-',' '), artist=artist,
                   channel=artist, artistUrl=author_url, image=image, duration=duration, duration_ms=round(duration*1000))


class SoundCloudAudio(NativeLibraryAudio):
    client_name = 'Emberbox SoundCloud'
    source_name = 'SoundCloud'
    media_tags = False

    def __init__(self, changed):
        super().__init__(changed, persistent=False)
        self.cover_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='soundcloud-cover')
        self.cover_future = None

    def player_options(self):
        options = super().player_options()
        # Select among complete streams. A separate download may be lower
        # quality than the streams, and a high-bitrate preview is still a clip.
        stream = '[format_id!$=_preview][format_id!=download]'
        options['ytdl_format'] = f'bestaudio{stream}/best{stream}'
        options['ytdl_raw_options'] += ',format-sort=' + mpv_quoted('quality,abr,asr')
        options['script_opts'] += ',ytdl_hook-try_ytdl_first=yes'
        return options

    @property
    def state(self):
        return {**super().state, 'qualityPreference': {'mode':'maximum', 'applied':True}}

    def media_url(self, item):
        return public_url(item.get('url') or '')

    def play(self, item, queue=None, start=0):
        if not self.enabled or self.closed or not self.media_url(item):
            return
        if self.cover_future is not None:
            self.cover_future.cancel()
            self.cover_future = None
        super().play(dict(item, duration=item.get('duration_ms', 0)/1000), queue, start)
        if not self.current.get('image'):
            from soundcloud_artist import track_artwork
            self.cover_future = self.cover_pool.submit(track_artwork, self.current['url'])
            self.cover_future.add_done_callback(lambda future: GLib.idle_add(self.apply_cover, future))

    def apply_cover(self, future):
        if self.closed or self.cover_future is not future or future.cancelled():
            return False
        self.cover_future = None
        try:
            cover = future.result()
        except Exception:
            return False
        if cover:
            self.current['image'] = cover
            self.changed()
        return False

    def close(self):
        super().close()
        self.cover_pool.shutdown(wait=False, cancel_futures=True)
