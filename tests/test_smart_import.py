"""Smart Import ranks catalogue recordings and preserves playlist order."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

from smart_import import PlaylistStore, Request, Resolver, from_description, parse_text
from playlist_transfer import match_recordings, publish_playlist, share_url
from yandex_api import API


def apple(number,title='Touch',artist='Daft Punk',**extra):
    return dict(id=str(number),uri=f'apple:songs:{number}',title=title,artist=artist,
                album='Random Access Memories',kind='songs',**extra)


class SmartImportTest(unittest.TestCase):
    def test_lists_tables_csv_and_apple_link(self):
        requests=parse_text('# Recommendations\nHere are a few favourites.\n1. **Daft Punk** — *Touch*\n- Air – La femme d’argent\nhttps://music.apple.com/us/album/ram/1?i=30')
        self.assertEqual([(r.title,r.artist,r.catalog_id) for r in requests],
                         [('Touch','Daft Punk',''),('La femme d’argent','Air',''),('','','30')])
        self.assertEqual(parse_text('| Track | Artist |\n| --- | --- |\n| Touch | Daft Punk |'),[Request('Touch','Daft Punk')])
        self.assertEqual(parse_text('Artist,Track,Year\nDaft Punk,Touch,2013'),[Request('Touch','Daft Punk',year='2013')])

    def test_best_match_is_included_and_alternate_versions_remain_available(self):
        repository=Mock()
        repository.load.return_value={'items':[apple(3,'Touch (Live)'),apple(1),apple(1),apple(2)]}
        resolver=Resolver(repository,Mock())
        ambiguous=resolver.resolve(Request('Touch','Daft Punk'))
        self.assertEqual((ambiguous.state,ambiguous.chosen,len(ambiguous.candidates)),('suggested',0,3))
        self.assertEqual([item['id'] for item in ambiguous.candidates],['1','2','3'])
        resolver.resolve(Request('Touch','Daft Punk'))
        repository.load.assert_called_once()
        exact=resolver.resolve(Request('Touch (Live)','Daft Punk'))
        self.assertEqual(exact.candidates[exact.chosen]['id'],'3')
        closest=resolver.resolve(Request('Touch (Demo)','Daft Punk'))
        self.assertEqual((closest.state,closest.chosen),('suggested',0))
        missing=resolver.resolve(Request('Completely different song','Unknown artist'))
        self.assertEqual((missing.state,missing.chosen,missing.candidates),('missing',-1,[]))

    def test_safe_link_lookup_uses_exact_catalogue_id(self):
        lookup=Mock(return_value={'items':[apple(20),apple(19)]})
        result=Resolver(Mock(),lookup).resolve(Request('',catalog_id='19'))
        lookup.assert_called_once_with('smartImport',action='lookup',id='19')
        self.assertEqual(result.candidates[result.chosen]['id'],'19')
        self.assertFalse(parse_text('https://music.apple.com.evil.example/us/song/touch/19'))

    def test_private_local_playlist_round_trips_in_order(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'imports.json'
            store=PlaylistStore(path)
            value=store.add('Quiet set','From a friend',[apple(2),apple(1,hidden='private')])
            store.exported(value['id'],'pending')
            restored=PlaylistStore(path).playlists[0]
            self.assertEqual([item['id'] for item in restored['items']],['2','1'])
            self.assertEqual(restored['export'],'pending')
            self.assertNotIn('private',path.read_text())
            self.assertEqual(path.stat().st_mode & 0o777,0o600)

    def test_transfer_keeps_old_apple_status_and_separate_yandex_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'imports.json'
            store=PlaylistStore(path)
            item=store.add('Late Set','',[apple(1)])
            store.exported(item['id'],'p.apple')
            store.exported(item['id'],'123:456','yandex-music')
            restored=PlaylistStore(path).playlists[0]
            self.assertEqual((restored['export'],restored['yandex_export']),('p.apple','123:456'))
            self.assertEqual(restored['items'][0]['id'],'1')

    def test_yandex_matches_edition_and_order_without_guessing_an_ambiguous_song(self):
        originals=[apple(1),apple(2,'Aerodynamic'),apple(1)]
        results={'Touch':[
            dict(id='8',albumId='8',title='Touch (Live)',artist='Daft Punk',album='Live'),
            dict(id='9',albumId='9',title='Touch',artist='Daft Punk',album='Random Access Memories'),
        ],'Aerodynamic':[
            dict(id=ident,albumId='2',title='Aerodynamic',artist='Daft Punk',album='Discovery')
            for ident in ('12','13')
        ]}
        search=Mock(side_effect=lambda request:results[request.title])
        found,missing=match_recordings(originals,search)
        self.assertEqual([item['id'] for item in found],['9','9'])
        self.assertEqual(missing,[originals[1]])
        self.assertEqual(search.call_count,2)

    def test_yandex_creates_a_private_copy_and_sends_one_ordered_update(self):
        api=API('test-only-token')
        api.call=Mock(side_effect=[{'kind':42,'revision':3},{'kind':42,'trackCount':2}])
        identifiers=[{'id':'2','albumId':'8'},{'id':'1','albumId':'4'}]
        self.assertEqual(api.create_private_playlist('7','Quiet set',identifiers),'7:42')
        first,second=api.call.call_args_list
        self.assertEqual(first.args,('users/7/playlists/create',{'title':'Quiet set','visibility':'private'}))
        self.assertEqual(second.args[1]['revision'],3)
        self.assertEqual(json.loads(second.args[1]['diff']),[{'op':'insert','at':0,'tracks':identifiers}])

    def test_web_share_only_sends_public_playlist_metadata_and_restores_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'imports.json'
            store=PlaylistStore(path)
            item=store.add('Late Set','',[apple(1,url='https://private.example/session')])
            response={'id':'1234567890abcd','owner_key':'a'*48}
            with patch('playlist_transfer.share_request',return_value=response) as send:
                receipt=publish_playlist(item)
            send.assert_called_once_with('share',{'title':'Late Set','description':'','cover':'',
                                                   'tracks':[{'title':'Touch','artist':'Daft Punk','cover':'','apple':'1'}]})
            store.set_published(item['id'],receipt)
            self.assertEqual(PlaylistStore(path).playlists[0]['published'],response)
            self.assertEqual(share_url(receipt),'https://lenuma.ru/ember/?p=1234567890abcd')
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            store.set_published(item['id'],{})
            self.assertFalse(PlaylistStore(path).playlists[0]['published'])

    def test_local_description_outputs_names_for_catalogue_matching(self):
        brain=Mock()
        brain.models.return_value=['example:cloud','qwen3:1.7b']
        brain.generate.return_value={'message':{'content':json.dumps({'tracks':[
            {'title':'Touch','artist':'Daft Punk'},{'title':'Incomplete'}]})}}
        with patch('dj_setup.ready',return_value=False):
            self.assertEqual(from_description(brain,'A quiet mix',lambda:True),[Request('Touch','Daft Punk')])
        url,payload,_alive=brain.generate.call_args.args
        self.assertEqual(url,'http://127.0.0.1:11434/api/chat')
        self.assertEqual(payload['model'],'qwen3:1.7b')
