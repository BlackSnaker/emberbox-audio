"""Private, source-specific discovery anchored in meaningful listening."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import threading
from uuid import uuid4

from gi.repository import GLib

from dj_catalog import artist_key, genre_match, normalized, rank
from dj_intent import GENRES, Intent
from listening_queue import SOURCES, genre_labels, track

# Direct neighbours only. A recommendation never opens another branch of the map.
NEIGHBOURS = (
    ('indie', 'dream pop', 'shoegaze'), ('indie', 'rock', 'psychedelic', 'post rock'),
    ('rock', 'punk', 'post punk'), ('ambient', 'lofi', 'electronic'),
    ('electronic', 'synthwave', 'trip hop'), ('dance', 'house', 'deep house', 'disco'),
    ('electronic', 'techno', 'house'), ('soul', 'funk', 'r&b', 'disco'),
    ('jazz', 'blues', 'swing', 'bossa nova'), ('folk', 'acoustic', 'country'),
    ('hip hop', 'trip hop', 'lofi'),
)
SUBGENRES = {'dream pop': 'pop', 'post rock': 'rock', 'deep house': 'house', 'post punk': 'punk'}


def styles(item):
    result = set()
    for label in genre_labels(item):
        key = normalized(label)
        if not key or key in ('music', 'other', 'unknown', 'various', 'музыка'):
            continue
        found = {genre for genre in GENRES if genre_match(genre, label)}
        result.update(found or {key})
    return result - {parent for child, parent in SUBGENRES.items() if child in result}


def recording(item):
    return artist_key(item.get('artist', '')), normalized(item.get('title', ''))


def album(item):
    return artist_key(item.get('artist', '')), normalized(item.get('album', ''))


def positive_history(profile, hidden):
    return [item for item in profile.values() if item.get('listen', 0) > 0
            and not item.get('excluded') and item.get('vote', 0) >= 0
            and artist_key(item.get('artist', '')) not in hidden]


def listening_styles(heard, candidates=()):
    evidence = {style for item in heard for style in styles(item)}
    uris = {item.get('uri') for item in heard if item.get('uri')}
    recordings = {(recording(item), album(item)) for item in heard if all(album(item))}
    for item in candidates:
        if item.get('uri') in uris or (recording(item), album(item)) in recordings:
            evidence.update(styles(item))
    return evidence


def select_daily(source, candidates, profile, affinity, hidden, previous, seed):
    heard = positive_history(profile, hidden)
    evidence = listening_styles(heard, candidates)
    known = {recording(item) for item in profile.values() if item.get('listen') or
             item.get('excluded') or item.get('vote', 0) < 0}
    omitted = {recording(item) for item in previous}
    blocked_uris = {item.get('uri') for item in profile.values() if
                    item.get('listen') or item.get('excluded') or item.get('vote', 0) < 0}
    albums = {album(item) for item in heard if all(album(item))}
    # Playlist titles and similarity scores are not genre evidence.
    heard_uris = {item.get('uri') for item in heard if item.get('uri')}
    allowed = evidence | {genre for group in NEIGHBOURS if evidence.intersection(group) for genre in group}
    eligible = []
    for item in candidates:
        key = recording(item)
        if not all(key) or key[0] in hidden or key in known or key in omitted or item.get('uri') in blocked_uris:
            continue
        kinds = styles(item)
        if (kinds and kinds <= allowed) or (not kinds and album(item) in albums):
            eligible.append(item)
    return rank(eligible, source, Intent(mode='taste', familiarity=.25), profile, affinity,
                {v.get('uri') for v in previous} | heard_uris, limit=18, seed=seed)


class DailyMix:
    def __init__(self, dj):
        self.dj = dj
        self.source = None
        self.items = []
        self.status = ''
        self.job = None
        self.closed = False
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='ember-daily')

    def visible_items(self):
        hidden = self.hidden(self.source)
        rejected = {recording(item) for item in self.dj.memory.profile(self.source).values()
                    if item.get('excluded') or item.get('vote', 0) < 0}
        return [v for v in self.items if recording(v)[0] not in hidden and recording(v) not in rejected]

    def hidden(self, source):
        return {artist_key(v) for v in self.dj.profile_preferences.state(source)['hidden']}

    def prepare(self, source, notify, *, refresh=False):
        if self.closed or (self.job and self.source == source):
            return
        self.cancel()
        day = date.today().isoformat()
        stored = self.dj.profile_preferences.state(source).get('daily_mix') or {}
        self.source = source
        self.items = stored.get('items', []) if stored.get('day') == day else []
        self.status = ''
        if source not in SOURCES:
            self.status = 'unsupported'
        elif not refresh and self.visible_items():
            self.status = 'ready'
        if self.status:
            notify()
            return
        profile = self.dj.memory.profile(source)
        hidden = self.hidden(source)
        heard = positive_history(profile, hidden)
        if not heard:
            self.items = []
            self.status = 'history'
            notify()
            return
        affinity = self.dj.memory.artist_affinity(source)
        names = {str(item.get('artist', '')).casefold().strip() for item in heard}
        affinity = {name: max(.1, affinity.get(name, 0)) for name in sorted(names) if name}
        previous = stored.get('seen', []) + stored.get('items', []) if stored.get('day') == day else stored.get('items', [])
        cancelled = self.job = threading.Event()
        self.status = 'building'
        seed = uuid4().hex if refresh else f'{source}:{day}'
        alive = lambda: not cancelled.is_set() and not self.closed and self.dj.host.source == source

        def build():
            if source == 'local':
                # Prefer actual neighbouring recordings from the listener's albums.
                values = []
                for name in sorted(affinity, key=affinity.get, reverse=True)[:5]:
                    if not alive():break
                    values.extend(self.dj.host.local_library.browse('tracks', term=name).get('items', []))
            else:
                values, recent, warnings = self.dj.catalog.collect(source, Intent(mode='taste'), affinity, alive)
                if 'pending' in warnings and alive():
                    extra, recent, _ = self.dj.catalog.collect(source, Intent(mode='taste'), affinity, alive)
                    values.extend(extra)
                values.extend(recent)
            selected = select_daily(source, values, profile, affinity, hidden, previous, seed)
            if len(selected) < 6 and alive() and source in ('apple-music', 'spotify', 'yandex-music'):
                # Give genres in actual listening one bounded catalogue lookup.
                genres = sorted(listening_styles(heard, values) & (GENRES.keys() | {'dance'}))
                if genres:
                    genre = genres[int(seed[-4:], 16) % len(genres)] if refresh else genres[int(day[-2:]) % len(genres)]
                    try:
                        extra, _, _ = self.dj.catalog.collect(source, Intent(genres=(genre,)), affinity, alive)
                    except (OSError, RuntimeError):
                        return selected
                    selected = select_daily(source, values + extra, profile, affinity, hidden, previous, seed)
            return selected

        def finish(future):
            if self.job is not cancelled or self.closed:
                return False
            self.job = None
            if not alive():
                return False
            if not positive_history(self.dj.memory.profile(source), self.hidden(source)):
                self.items = []
                self.status = 'history'
                notify()
                return False
            try:
                items = [clean for item in future.result() if (clean := track(item, source))]
            except Exception:
                self.status = 'error'
            else:
                self.status = 'ready' if items else 'exhausted' if self.items else 'empty'
                if items:
                    self.items = items
                    seen = {v['uri']: v for v in previous + items}
                    self.dj.profile_preferences.update(source, daily_mix={
                        'day': day, 'items': items, 'seen': list(seen.values())[-90:],
                    })
            notify()
            return False

        self.pool.submit(build).add_done_callback(lambda future: GLib.idle_add(finish, future))
        notify()

    def cancel(self):
        if self.job:
            self.job.set()
            self.job = None

    def close(self):
        self.closed = True
        self.cancel()
        self.pool.shutdown(wait=False, cancel_futures=True)
