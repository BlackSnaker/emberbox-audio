"""Portable playlist formats and conservative matching for catalogue transfers."""
import json
import re
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request as HttpRequest, build_opener

from smart_import import Request, compare, normalize, share_receipt

SHARE_SITE = 'https://lenuma.ru/ember/'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def share_request(operation, value):
    body = json.dumps(value, ensure_ascii=False).encode()
    request = HttpRequest(SHARE_SITE + '?api=' + operation, data=body,
                          headers={'Content-Type': 'application/json', 'Accept': 'application/json'})
    with build_opener(NoRedirect).open(request, timeout=12) as response:
        return json.loads(response.read(4096))


def publish_playlist(playlist):
    tracks = [{
        'title': item['title'][:140],
        'artist': (item.get('artist') or '')[:100],
        'cover': item.get('image', ''),
        'apple': item['id'] if item.get('kind') == 'songs' else '',
    } for item in playlist['items']]
    value = share_request('share', {
        'title': playlist['title'], 'description': playlist['description'],
        'cover': next((item['image'] for item in playlist['items'] if item.get('image')), ''),
        'tracks': tracks,
    })
    receipt = share_receipt(value)
    if not receipt:
        raise ValueError('Share receipt missing')
    return receipt


def share_url(receipt):
    return SHARE_SITE + '?p=' + receipt['id']


def revoke_share(receipt):
    try:
        if share_request('revoke', receipt).get('revoked') is not True:
            raise ValueError('Share revocation could not be confirmed')
    except HTTPError as error:
        if error.code != 404:
            raise
        # A previous revocation may have completed after the client timed out.



PLATFORMS = (
    ('apple-music', 'Apple Music'),
    ('spotify', 'Spotify'),
    ('youtube', 'YouTube'),
    ('yandex-music', 'Яндекс Музыка'),
    ('vk-music', 'VK Музыка'),
    ('soundcloud', 'SoundCloud'),
)


def match_recordings(items, search):
    """Keep order and repetitions, and skip competing or mismatched recordings."""
    matches, missing, cache = [], [], {}
    for original in items:
        request = Request(original['title'], original['artist'], original.get('album', ''))
        key = (request, original.get('duration_ms', 0))
        if key not in cache:
            candidates = {}
            for item in search(request):
                duration = int((item.get('duration') or 0) * 1000)
                if key[1] and duration and abs(key[1] - duration) > max(9000, key[1] * .06):
                    continue
                if not request.artist or normalize(request.title) != normalize(item['title']):
                    continue
                if normalize(request.artist) != normalize(item['artist']):
                    continue
                if not all(re.fullmatch(r'[0-9]{1,20}', str(item.get(k, ''))) for k in ('id', 'albumId')):
                    continue
                score, _ = compare(request, item)
                if score and (item['id'] not in candidates or candidates[item['id']][0] < score):
                    candidates[item['id']] = (score, item)
            ranked = sorted(candidates.values(), key=lambda pair: pair[0], reverse=True)
            cache[key] = ranked[0][1] if ranked and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]) else None
        match = cache[key]
        if match:
            matches.append(match)
        else:
            missing.append(original)
    return matches, missing
