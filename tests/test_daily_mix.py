"""Regression coverage for strictly grounded daily discovery and repeat avoidance."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

from daily_mix import select_daily
from dj_memory import ListeningMemory
from profile_preferences import ProfilePreferences


def song(number, artist='Fixture', album='First press', **extra):
    return dict(uri=f'spotify:track:{number}', title=f'Song {number}', artist=artist,
                album=album, **extra)


class DailyMixTests(unittest.TestCase):
    def test_only_direct_genres_and_verifiable_album_neighbors(self):
        listened = song(1, genres=['dream pop'], listen=2)
        candidates = [
            song(2, 'Another artist', genres=['shoegaze']),
            song(3, 'Remote artist', genres=['rock']),
            song(4, 'Mixed genres', genres=['dream pop','metal']),
            song(5, 'Unknown genres', _context='dream pop', _dj_related='Fixture'),
            song(6, genres=[]),
            song(7, album='Different album'),
        ]
        result = select_daily('spotify', candidates, {listened['uri']:listened}, {}, set(), [], 'today')
        self.assertEqual({item['uri'] for item in result}, {song(2)['uri'], song(6)['uri']})

    def test_refresh_and_hidden_tracks_cannot_leak_into_the_mix(self):
        listened = song(1, genres=['jazz'], listen=2)
        blocked = song(2, 'Blocked', vote=-1)
        previous = song(3, 'Previous')
        variants = [dict(blocked, uri=song(9)['uri'], genres=['jazz']),
                    dict(previous, uri=song(10)['uri'], genres=['jazz']),
                    song(4, 'Hidden', genres=['jazz']), song(5, 'New', genres=['swing'])]
        result = select_daily('spotify', variants, {v['uri']:v for v in (listened,blocked)}, {},
                              {'hidden'}, [previous], 'new')
        self.assertEqual([item['uri'] for item in result], [song(5)['uri']])

    def test_old_history_can_learn_genres_from_the_same_recording(self):
        listened = song(1, listen=2)
        candidates = [song(1, genres=['house']), song(2, 'Discovery', genres=['deep house'])]
        result = select_daily('spotify', candidates, {listened['uri']:listened}, {}, set(), [], 'today')
        self.assertEqual([item['uri'] for item in result], [song(2)['uri']])

    def test_daily_tracks_and_genre_history_survive_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            prefs = Path(folder)/'profile.json'
            memory = Path(folder)/'history.json'
            item = song(1, genres=['soul'])
            history = ListeningMemory(memory)
            history.record('spotify',item,'listen')
            history.save()
            self.assertEqual(ListeningMemory(memory).profile('spotify')[item['uri']]['genres'], ['soul'])
            ProfilePreferences(prefs).update('spotify',daily_mix={'day':'2026-12-10','items':[item]})
            restored = ProfilePreferences(prefs)
            self.assertEqual(restored.state('spotify')['daily_mix']['items'][0]['uri'], item['uri'])
            self.assertFalse(restored.state('apple-music').get('daily_mix'))
            restored.clear_daily_mixes()
            self.assertFalse(ProfilePreferences(prefs).state('spotify')['daily_mix'])
