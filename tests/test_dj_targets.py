"""One name can refer to a genre, a saved set, an artist or one recording."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dj_brain import LocalBrain
from dj_catalog import DJCatalog, PlaylistChoices, rank
from dataclasses import replace
from dj_intent import local_intent
from dj_semantics import decode
from smart_import import PlaylistStore


def song(index, title='Jazz', artist='Example'):
    return {'uri':f'apple:songs:{index}', 'title':title, 'artist':artist}


class RequestRouting(unittest.TestCase):
    def setUp(self):
        self.brain=LocalBrain()
        self.addCleanup(self.brain.close)

    def wish(self,prompt,previous=None):
        intent,engine=self.brain.interpret(prompt,previous,enabled=False)
        self.assertEqual(engine,'local',prompt)
        return intent

    def test_change_the_meaning_without_repeating_the_name(self):
        genre=self.wish('Включи Джаз')
        self.assertEqual(genre.genres,('jazz',))
        playlist=self.wish('Нет, именно плейлист',genre)
        self.assertEqual((playlist.mode,playlist.query),('playlist','Джаз'))
        track=self.wish('Я имел в виду песню',playlist)
        self.assertEqual((track.target_kind,track.query),('track','Джаз'))
        self.assertEqual(self.wish('Нет, именно жанр',track).genres,('jazz',))
        self.assertEqual(self.wish('Включи мой плейлист').action,'clarify')

    def test_titles_are_not_commands(self):
        for prompt,name in [('Включи подборку «Для сна»','Для сна'),('Play my playlist Jazz','Jazz'),
                            ('Включи мой плейлист Без вокала','Без вокала'),('плейлист Пауза','Пауза')]:
            i=self.wish(prompt)
            self.assertEqual((i.mode,i.query,i.genres,i.instrumental),('playlist',name,(),None))
        self.assertEqual(self.wish('песня Как раньше').target_kind,'track')
        self.assertEqual(self.wish('Поставь песню Три белых коня, пожалуйста').query,'Три белых коня')

    def test_descriptions_are_not_titles(self):
        for prompt in ('Подбери плейлист с джазом','Включи джазовый плейлист','play a jazz playlist',
                       'собери подборку спокойного джаза','Поставь трек в стиле джаз'):
            i=self.wish(prompt)
            self.assertEqual((i.mode,i.genres,i.query),('mix',('jazz',),''),prompt)
        self.assertEqual(self.wish('собери подборку спокойного джаза').mood,'relax')
        self.assertEqual(self.wish('поставь подборку для тренировки').mood,'energy')
        self.assertTrue(self.wish('включи плейлист без вокала').instrumental)

    def test_title_artist_and_similar_music(self):
        for prompt in ('Daft Punk — One More Time','Поставь песню «One More Time» от Daft Punk',
                       'play One More Time by Daft Punk','песню One More Time группы Daft Punk'):
            i=self.wish(prompt)
            self.assertEqual((i.target_kind,i.artists,i.query,i.genres),('track',('Daft Punk',),'One More Time',()))
        refined=self.wish('Нет, в исполнении Daft Punk',self.wish('Поставь песню One More Time'))
        self.assertEqual((refined.query,refined.artists),('One More Time',('Daft Punk',)))
        self.assertEqual(self.wish('Песни Daft Punk').mode,'artist')
        self.assertEqual(self.wish('что-нибудь от Daft Punk').mode,'artist')
        self.assertEqual(self.wish('что-нибудь в стиле Daft Punk').mode,'similar')
        self.assertEqual(self.wish('поставь трек в стиле Daft Punk').mode,'similar')
        self.assertEqual(self.wish('play a song by Daft Punk').mode,'artist')
        self.assertEqual(self.wish('включи плейлист дня').target_kind,'daily')

    def test_model_cannot_invent_a_playlist_or_replace_a_genre(self):
        for phrase in ('Включи рок','найди плейлист Тишина','собери плейлист для сна'):
            with self.assertRaises(ValueError):
                decode({'kind':'playlist','query':'рок' if 'рок' in phrase else 'сна'},phrase,None,local_intent(phrase))
        prompt='Я вчера слушал плейлист Космос, поставишь?'
        self.assertEqual(decode({'kind':'playlist','query':'Космос'},prompt,None,local_intent(prompt)).query,'Космос')


class CatalogueRouting(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        config=patch('paths.CONFIG_DIR',self.path)
        config.start()
        self.addCleanup(config.stop)
        self.load=Mock()
        self.host=SimpleNamespace(apple_mode='native',apple_web=Mock())
        self.catalog=DJCatalog(SimpleNamespace(host=self.host,repository=SimpleNamespace(load=self.load)))
        self.addCleanup(self.catalog.close)

    def select(self,prompt,source='apple-music'):
        i=local_intent(prompt)
        values,recent,warnings=self.catalog.collect(source,i,{})
        self.assertEqual(recent,[])
        return rank(values,source,i,{},{'example':10}),warnings

    def test_smart_import_is_first_and_uses_current_version(self):
        store=PlaylistStore(self.path/'smart-playlists.json')
        store.add('Ёлка','',[song(2),song(1)])
        items,warnings=self.select('мой плейлист елка')
        self.assertEqual([x['uri'] for x in items],['apple:songs:2','apple:songs:1'])
        self.assertFalse(warnings)
        store.add('Ёлка','',[song(3)])
        items,warnings=self.select('мой плейлист елка')
        self.assertFalse(items)
        self.assertIsInstance(warnings[0],PlaylistChoices)
        choice=replace(local_intent('мой плейлист елка'),playlist_id=warnings[0].options[1][0])
        store.add('Ёлка','',[song(4)])
        self.assertEqual([x['uri'] for x in self.catalog.collect('apple-music',choice,{})[0]],
                         ['apple:songs:2','apple:songs:1'])
        self.load.assert_not_called()

    def test_playlist_pages_keep_order_repeats_and_source(self):
        records=[song(i) for i in range(46)]+[song(2)]
        self.load.side_effect=[{'items':[{'kind':'album','title':'Jazz','id':'a'}],'next':1},
            {'items':[{'kind':'library-playlists','title':'Jazz','id':'p'}]},
            {'tracks':records[:10],'next':10},
            {'tracks':records[10:]+[dict(song(99),playable=False),dict(song(100),uri='spotify:track:1')]}]
        items,warnings=self.select('Включи плейлист Jazz')
        self.assertFalse(warnings)
        self.assertEqual([x['uri'] for x in items],[x['uri'] for x in records])
        self.assertEqual(self.load.call_args.kwargs['collection']['id'],'p')
        self.assertEqual(self.load.call_args.kwargs['offset'],10)

    def test_never_substitute_personal_radio_or_a_public_namesake(self):
        self.load.return_value={'items':[{'kind':'playlist','title':'Jazz live','id':'1'}]}
        self.assertEqual(self.select('включи мой плейлист Jazz'),([],[]))
        self.host.apple_web.request.assert_not_called()
        self.host.apple_web.request.return_value={'items':[{'kind':'playlists','title':'Jazz','id':str(i)} for i in range(2)]}
        items,warnings=self.select('включи подборку Jazz')
        self.assertFalse(items)
        self.assertIsInstance(warnings[0],PlaylistChoices)
        self.host.apple_web.request.assert_called_once_with('search',term='Jazz',types='playlists')
        self.assertEqual(self.select('playlist Jazz','local'),([],['playlist-unsupported']))

    def test_artist_is_part_of_cache_key_and_exact_recording_wins(self):
        self.load.return_value={'items':[song(1,'Jazz Remix'),song(2,'Jazz','Other'),song(3,'Jazz'),
            song(4,'Jazz Night'),song(5,'Jazz (Live)')]}
        for artist,expected in [('Example',3),('Other',2),('Unknown',None)]:
            items,warnings=self.select('play track Jazz by '+artist)
            self.assertEqual([x['uri'] for x in items],[f'apple:songs:{expected}'] if expected else [])
            self.load.assert_called_with('apple-music','search',term='Jazz '+artist)
            self.assertFalse(warnings)

    def test_yandex_playlist_context_and_youtube_video_labels(self):
        self.load.side_effect=[{'items':[{'kind':'playlist','id':'123:45','title':'Jazz'}]},
                              {'tracks':[dict(song(1),uri='yandex:track:25')]}]
        items,_=self.select('playlist Jazz','yandex-music')
        self.assertEqual(items[0]['playlistId'],'123:45')
        video=dict(song(1,'Example - Jazz (Official Video)','Label'),uri='youtube:abcdefghijk')
        i=local_intent('play track Jazz by Example')
        self.assertEqual(len(rank([video],'youtube',i,{},{})),1)
