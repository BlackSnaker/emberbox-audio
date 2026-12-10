"""Profile persistence, source boundaries and actual monthly listening."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dj_memory import ListeningMemory
from dj_catalog import rank
from dj_intent import Intent
from dj_service import DJService
from profile_preferences import ProfilePreferences


def song(number=1,**extra):
    return {'uri':f'spotify:track:{number}','title':f'Song {number}','artist':'A',
            'duration_ms':180000,**extra}


class ProfilePersonalization(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.path=Path(self.temp.name)
        self.now=time.time()
        self.memory=ListeningMemory(self.path/'taste.json',lambda:self.now)
        self.prefs=ProfilePreferences(self.path/'profile.json')

    def tearDown(self):
        self.temp.cleanup()

    def test_pins_resume_and_hidden_artists_are_persisted_per_source(self):
        album={'title':'Album','id':'123','kind':'albums','cookie':'must never be saved'}
        self.assertTrue(self.prefs.toggle_pin('spotify',album))
        self.prefs.hide_artist('spotify','A')
        value={'track':song(),'position':42,'queue':[song(),song(2)]}
        self.prefs.update('spotify',resume=value)
        restored=ProfilePreferences(self.prefs.path)
        self.assertEqual(restored.state('spotify')['resume']['position'],42)
        self.assertEqual(restored.state('spotify')['hidden'],['A'])
        self.assertEqual(restored.state('apple-music')['pins'],[])
        self.assertNotIn('cookie',self.prefs.path.read_text())
        self.assertEqual(self.prefs.path.stat().st_mode & 0o777,0o600)
        self.assertTrue(self.prefs.toggle_pin('spotify',album))
        self.assertEqual(self.prefs.state('spotify')['pins'],[])

    def test_failed_write_preserves_previous_preferences(self):
        self.prefs.hide_artist('spotify','A')
        with patch.object(Path,'replace',side_effect=OSError('read only')):
            self.assertFalse(self.prefs.hide_artist('spotify','B'))
        self.assertEqual(self.prefs.state('spotify')['hidden'],['A'])

    def test_month_only_counts_actual_listening_and_rolls_over(self):
        self.memory.import_recent('spotify',[song(1)])
        self.assertFalse(self.memory.profile('spotify')[song()['uri']].get('month_listen'))
        self.memory.record('spotify',song(1),'listen')
        self.assertEqual(self.memory.profile('spotify')[song()['uri']]['month_listen'],1)
        self.assertFalse(self.memory.profile('spotify')[song()['uri']].get('first'))
        self.memory.record('spotify',song(2),'listen')
        item=self.memory.profile('spotify')[song(2)['uri']]
        self.assertEqual(item['first'],self.now)
        self.now+=40*86400
        self.memory.record('spotify',song(2),'listen')
        self.assertEqual(self.memory.profile('spotify')[song(2)['uri']]['month_listen'],1)
        self.memory.save()
        self.assertEqual(ListeningMemory(self.memory.path).profile('spotify')[song(2)['uri']]['first'],item['first'])

    def test_exclusion_and_restore_change_recommendations_without_removing_history(self):
        self.memory.record('spotify',song(),'dislike')
        self.assertFalse(rank([song()],'spotify',Intent(),self.memory.profile('spotify'),{}))
        self.memory.restore('spotify',song()['uri'])
        self.assertTrue(rank([song()],'spotify',Intent(),self.memory.profile('spotify'),{}))
        self.memory.record('spotify',song(),'listen')
        self.memory.exclude('spotify',song()['uri'],True)
        self.assertEqual(self.memory.artist_affinity('spotify'),{})
        self.assertTrue(self.memory.profile('spotify')[song()['uri']]['listen'])
        self.memory.save()
        self.assertTrue(ListeningMemory(self.memory.path).profile('spotify')[song()['uri']]['excluded'])

    def test_resume_waits_for_matching_recording_and_cancels_on_another_selection(self):
        item=song()
        self.prefs.update('spotify',resume={'track':item,'position':42,'queue':[item,song(2)]})
        service=DJService.__new__(DJService)
        service.profile_preferences=self.prefs;service.closed=False;service.resume_timer=0
        service.host=SimpleNamespace(source='spotify',playing=False,seek_to=lambda position:calls.append(position))
        service.music=SimpleNamespace(loading=True,error='',play_generation=4,
                                     play_now=lambda *args,**kw:None)
        calls=[]
        service.state=lambda:{'uri':'spotify:track:9'}
        with patch('dj_service.GLib.timeout_add',return_value=9) as timer:
            service.resume_listening()
        callback=timer.call_args.args[1]
        self.assertTrue(callback())
        service.music.loading=False
        self.assertTrue(callback(), 'An unrelated track must not be sought')
        service.state=lambda:{'uri':item['uri']}
        self.assertFalse(callback());self.assertEqual(calls,[42])
        service.resume_timer=0
        service.state=lambda:{'uri':'spotify:track:9'}
        with patch('dj_service.GLib.timeout_add',return_value=10) as timer:
            service.resume_listening()
        service.music.play_generation+=1
        self.assertFalse(timer.call_args.args[1]());self.assertEqual(calls,[42])
