"""Public channel metadata for the YouTube listening room."""
import json
import re
import subprocess
from urllib.parse import urlsplit, quote
from urllib.request import urlopen

from source_picker import text
from youtube_search import video_url, yt_dlp_executable

CHANNEL = re.compile(r'UC[\w-]{22}', re.ASCII)


def reference(value, name):
    key = str(value.get('id') or value.get('uri','').split(':')[-1])
    if not re.fullmatch(r'[\w-]{11}', key, re.ASCII):
        try:
            url = video_url(str(value.get('url') or ''))
        except ValueError:
            url = None
        key = url[0][-11:] if url else ''
    channel = str(value.get('channel_id') or '')
    return dict(name=str(value.get('channel') or value.get('artist') or name)[:300],
                id=channel if CHANNEL.fullmatch(channel) else '', songId=key,
                title=str(value.get('title') or '')[:500])


def channel_path(channel, video):
    if CHANNEL.fullmatch(channel):
        return 'channel/' + channel
    if not video:
        return ''
    # Pasted links and older queue entries lack a channel ID. Resolve the
    # publisher of this exact video, never a similarly named search result.
    url = 'https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v=' + video
    with urlopen(url, timeout=4) as response:
        author = urlsplit(json.loads(response.read(65536)).get('author_url',''))
    path = author.path.strip('/')
    if author.hostname in ('www.youtube.com','youtube.com') and re.fullmatch(
            r'(?:channel/UC[\w-]{22}|user/[\w.-]+|@[\w.%\-]+)', path):
        return quote(path, safe='/@%')
    return ''


def catalogue(path):
    command = [yt_dlp_executable(), '--ignore-config', '--flat-playlist', '--dump-single-json',
               '--no-warnings', '--playlist-end', '12', '--socket-timeout', '5',
               '--retries', '0', '--extractor-retries', '0', '--',
               'https://www.youtube.com/' + path + '/videos']
    return json.loads(subprocess.check_output(command, timeout=12, stderr=subprocess.DEVNULL))


def load(ref):
    from music_library import youtube_item
    video = str(ref.get('songId') or '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', video):
        video = ''
    channel = str(ref.get('id') or '')
    data = {}
    try:
        path = channel_path(channel, video)
        if path:
            data = catalogue(path)
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
    if not isinstance(data, dict) or (CHANNEL.fullmatch(channel) and data.get('channel_id') != channel):
        data = {}
    name = str(data.get('channel') or ref.get('name') or 'YouTube')[:300]
    channel = str(data.get('channel_id') or channel)
    channel = channel if CHANNEL.fullmatch(channel) else ''
    image = next((t['url'] for t in data.get('thumbnails') or [] if isinstance(t,dict)
                  and t.get('id') == 'avatar_uncropped' and
                  re.match(r'https://yt3\.(googleusercontent\.com|ggpht\.com)/',str(t.get('url')))), '')
    items = {}
    for entry in (data.get('entries') or [])[:12]:
        if not isinstance(entry,dict) or not entry.get('title'):
            continue
        key = str(entry.get('id'))
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', key) or entry.get('availability') in ('private','premium_only','subscriber_only'):
            continue
        if entry.get('live_status') == 'is_upcoming' or (entry.get('channel_id') and entry['channel_id'] != channel):
            continue
        seconds = entry.get('duration')
        items[key] = youtube_item(dict(id=key, title=str(entry['title'])[:500], channel=name,
            channel_id=channel, url='https://www.youtube.com/watch?v='+key,
            duration=seconds if isinstance(seconds,(int,float)) and 0 < seconds < 86400 else 0))
    if not image and (video or items):
        image = 'https://i.ytimg.com/vi/' + (video or next(iter(items))) + '/hqdefault.jpg'
    return {'artist':dict(name=name, id=channel, image=image, bio=str(data.get('description') or '')[:10000],
                          genres=[data.get('uploader_id') or 'YouTube']),
            'sections':[{'id':'top-songs','items':list(items.values())}] if items else [],
            'searchOnly':not items, 'note':'' if items else text(
                'Channel videos are unavailable. Try searching YouTube.',
                'Не удалось загрузить видео канала. Можно найти треки через поиск YouTube.')}
