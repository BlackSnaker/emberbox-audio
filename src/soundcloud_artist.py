"""Public SoundCloud profiles, uploads and published playlists."""
from collections import OrderedDict
import json
import re
import subprocess
from threading import Lock
from time import monotonic
from urllib.request import Request, urlopen

from soundcloud import artwork_url, catalogue_command, profile_url, public_url, track_items
from source_picker import text

PAGE_SIZE = 24
TRACK_ARTWORK = OrderedDict()
TRACK_ARTWORK_LOCK = Lock()


def page_resource(url, kind, normalize):
    request = Request(url, headers={'User-Agent':'Mozilla/5.0', 'Accept':'text/html'})
    try:
        with urlopen(request, timeout=6) as response:
            if not (resolved := normalize(response.geturl())):
                return {},url
            html = response.read(2_000_000).decode('utf-8', 'replace')
        marker = re.search(r'window\.__sc_hydration\s*=\s*', html)
        if marker:
            records, _ = json.JSONDecoder().raw_decode(html[marker.end():])
            for record in records:
                if isinstance(record,dict) and record.get('hydratable')==kind:
                    data = record.get('data')
                    if isinstance(data,dict) and normalize(str(data.get('permalink_url') or ''))==resolved:
                        return data,resolved
    except (OSError, ValueError, TypeError):
        pass
    return {},url


def profile_details(url):
    user, resolved = page_resource(url,'user',profile_url)
    if not user:
        return {}
    return {'id':str(user.get('id') or ''),'url':resolved,'name':user.get('username') or '',
            'image':artwork_url(user.get('avatar_url')), 'bio':user.get('description') or ''}


def track_artwork(url):
    """Find the cover on the public track page when the flat listing omits it."""
    url = public_url(url)
    if not url:
        return ''
    with TRACK_ARTWORK_LOCK:
        cached = TRACK_ARTWORK.get(url)
        if cached and monotonic()-cached[0]<3600:
            TRACK_ARTWORK.move_to_end(url)
            return cached[1]
    sound, _ = page_resource(url, 'sound', public_url)
    if sound.get('sharing') == 'private' or sound.get('public') is False:
        return ''
    cover = artwork_url(sound.get('artwork_url'))
    if cover:
        with TRACK_ARTWORK_LOCK:
            TRACK_ARTWORK[url] = monotonic(), cover
            TRACK_ARTWORK.move_to_end(url)
            if len(TRACK_ARTWORK)>256:
                TRACK_ARTWORK.popitem(last=False)
    return cover


def playlist_url(value):
    url = public_url(value, sets=True)
    return url if '/sets/' in url else ''


def published_tracks(entries, metadata):
    """Flat playlist entries may only have a URL and ID. Fill public facts by ID."""
    details = {str(item.get('id')): item for item in (metadata.get('tracks') or []) if isinstance(item,dict)}
    for entry in entries:
        if not isinstance(entry,dict):
            continue
        item = details.get(str(entry.get('id')), {})
        user = item.get('user') or {}
        extras = {'title':item.get('title'),'webpage_url':item.get('permalink_url'),
                  'thumbnail':item.get('artwork_url'),'uploader':user.get('username'),
                  'uploader_url':user.get('permalink_url')}
        if isinstance(item.get('duration'),(int,float)):
            extras['duration'] = item['duration']/1000
        yield {**entry, **{key:value for key,value in extras.items() if value is not None}}


def catalogue_page(url, offset, size=PAGE_SIZE):
    # Read one extra slot to distinguish an exact-size last page.
    command = catalogue_command(url, '--playlist-items', f'{offset+1}:{offset+size+1}')
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=22, check=True)
        data = json.loads(result.stdout)
        entries = data.get('entries')
        if not isinstance(entries,list):
            raise ValueError('Missing SoundCloud catalogue entries')
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError) as error:
        raise RuntimeError(text('SoundCloud could not load this page. Refresh to try again.',
                                'SoundCloud не загрузил страницу. Попробуй обновить.')) from error
    return data, entries[:size], offset+size if len(entries)>size else None


def playlists(entries, profile):
    for item in entries:
        if not isinstance(item,dict):
            continue
        url = public_url(str(item.get('webpage_url') or item.get('url') or ''), sets=True)
        ident = str(item.get('id') or '')
        if '/sets/' not in url or not ident:
            continue
        yield {'id':ident,'uri':'soundcloud:playlist:'+ident,'url':url,'kind':'playlist',
               'title':item.get('title') or 'SoundCloud','artist':profile.get('name',''),
               'artistUrl':profile['url'],'image':artwork_url(item.get('thumbnail')) or profile.get('image',''),
               'subtitle':text('Playlist','Плейлист')}


def load_artist(category, ref, offset=0):
    if category == 'release':
        url = playlist_url(str(ref.get('url') or ''))
        if not url:
            raise ValueError(text('Invalid SoundCloud playlist link.','Неверная ссылка на плейлист SoundCloud.'))
        data, entries, following = catalogue_page(url,offset)
        metadata, url = page_resource(url,'playlist',playlist_url)
        if metadata.get('sharing')=='private' or metadata.get('public') is False:
            metadata = {}
        owner = {'url':profile_url(str(data.get('uploader_url') or ''),url),
                 'name':data.get('uploader') or ref.get('artist','')}
        release = {**ref,'title':data.get('title') or ref.get('title',''),
                   'description':data.get('description') or '', 'artist':owner['name'],
                   'artistUrl':owner['url'],'image':artwork_url(metadata.get('artwork_url')) or artwork_url(data.get('thumbnail')) or ref.get('image','')}
        tracks = published_tracks(entries,metadata)
        return {'release':release,'items':list(track_items({'entries':tracks},owner)),'next':following}

    url = profile_url(str(ref.get('url') or ''),str(ref.get('trackUrl') or ''))
    if not url:
        raise ValueError(text('Open an artist from a SoundCloud track with a public link.',
                              'Открой артиста из трека SoundCloud с публичной ссылкой.'))
    profile = {key:ref.get(key,'') for key in ('id','name','image')}
    profile['url'] = url
    if category == 'artist':
        profile.update(profile_details(url))
        try:
            data, entries, _ = catalogue_page(profile['url']+'/tracks',0,size=8)
        except RuntimeError as error:
            if not profile.get('id'):
                raise
            return {'artist':profile,'sections':[], 'note':str(error)}
        profile['id'] = profile.get('id') or str(data.get('id') or '')
        catalogue_name = str(data.get('title') or '').removesuffix(' (Tracks)')
        profile['name'] = profile.get('name') or catalogue_name or url.rsplit('/',1)[1]
        profile.setdefault('bio','')
        return {'artist':profile,'sections':[{'id':'top-songs','items':list(track_items({'entries':entries},profile))}]}

    section = ref.get('section')
    if section not in ('tracks','playlists'):
        return {'items':[]}
    _, entries, following = catalogue_page(url+('/sets' if section=='playlists' else '/tracks'),offset)
    items = playlists(entries,profile) if section=='playlists' else track_items({'entries':entries},profile)
    return {'items':list(items),'next':following}
