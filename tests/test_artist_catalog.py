"""Source identity and prose boundaries for the fullscreen artist journal."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from artist_catalog import ArtistRepository,artist_ref,album_ref,plain,sanitize,ReleaseCatalog


class Artists(unittest.TestCase):
    def test_motion_belongs_to_the_requested_artist_header(self):
        from artist_catalog import artist_motion
        url='https://mvod.itunes.apple.com/artwork/master.m3u8'
        header={'wideVideoArtwork':{'dictionary':{'motionArtistWide16x9':{'video':url}}}}
        descriptor={'kind':'artist','identifiers':{'storeAdamID':'551695'}}
        record={'intent':{'contentDescriptor':descriptor},'data':{'sections':[{'items':[header]}]}}
        page='<script id="serialized-server-data">'+json.dumps({'data':[record]})+'</script>'
        self.assertEqual(artist_motion(page,'551695'),url)
        self.assertFalse(artist_motion(page,'123'))
        self.assertFalse(artist_motion(page.replace('mvod.itunes.apple.com','invalid.example'),'551695'))
        self.assertFalse(artist_motion(page.replace('wideVideoArtwork','videoArtwork'),'551695'))
        self.assertFalse(artist_motion(page[:90],'551695'))

    def test_album_click_captures_source_recording_and_rejects_status_text(self):
        host=SimpleNamespace(source='apple-music',apple_mode='native',length=180000000,
            album=MagicMock(),artist=MagicMock(),apple_web=SimpleNamespace(state={
                'id':'i.original','catalogId':'123','album':'Original edition'}))
        host.album.get_text.return_value='Original edition';host.artist.get_text.return_value='Original Artist'
        ref=album_ref(host);self.assertEqual(ref['songId'],'123');self.assertEqual(ref['title'],'Original edition')
        host.apple_web.state={'id':'456','album':'Next edition'}
        self.assertEqual(ref['songId'],'123','Changing songs must not mutate a clicked reference')
        self.assertIsNone(album_ref(host),'Connection/error labels must not act as an album title')
        host.apple_mode='browser';self.assertIsNone(album_ref(host))
        host.source='youtube';self.assertIsNone(album_ref(host))

    def test_album_uses_source_album_id_or_spotify_track_identity(self):
        host=SimpleNamespace(source='yandex-music',length=180000000,album=MagicMock(),artist=MagicMock(),
            yandex_web=SimpleNamespace(state={'id':'123','album':'Edition','albumId':'456'}))
        host.album.get_text.return_value='Edition';host.artist.get_text.return_value='Artist'
        self.assertEqual(album_ref(host)['id'],'456')
        host.source='spotify';host.session=None;host.track_id='/org/mpris/MediaPlayer2/Track/ABC'
        self.assertEqual(album_ref(host)['songUri'],'spotify:track:ABC')
        host.length=0;self.assertIsNone(album_ref(host))

    def test_prose_is_text_and_preserves_paragraphs(self):
        value=plain('<p>A &amp; B</p><script>credential</script><p><b>Second</b> line</p>')
        self.assertEqual(value,'A & B\n\nSecond line')
        self.assertEqual(plain('x'*100000,20),'x'*20)

    def test_capture_current_recording_and_clicked_recording_separately(self):
        host=SimpleNamespace(source='apple-music',apple_mode='native',artist=MagicMock(),
            apple_web=SimpleNamespace(state={'id':'i.old','catalogId':'123'}))
        host.artist.get_text.return_value='A & B'
        current=artist_ref(host);self.assertEqual(current['songId'],'123');self.assertTrue(current['current'])
        clicked=artist_ref(host,{'id':'456','uri':'apple:albums:456','kind':'albums','artist':'Another artist'})
        self.assertEqual(clicked['songId'],'456');self.assertEqual(clicked['songKind'],'albums')
        self.assertEqual(clicked['name'],'Another artist')
        self.assertNotIn('current',clicked)

    def test_apple_uses_existing_engine_and_only_typed_params(self):
        host=SimpleNamespace(apple_mode='native',apple_web=MagicMock())
        host.apple_web.request.return_value={'artist':{'id':'100','bio':'<b>Story</b>'}}
        repo=ArtistRepository(host)
        result=repo.load('apple-music','artist',{'songId':'123','name':'Artist','unrelated':'NEVER_EXPORT'})
        host.apple_web.request.assert_called_once_with('artist',songId='123',name='Artist',offset=0)
        self.assertEqual(result['artist']['bio'],'Story')
        host.apple_mode='browser'
        with self.assertRaises(RuntimeError):repo.load('apple-music','artist',{'id':'100'})

    def test_yandex_and_youtube_do_not_borrow_another_catalogue(self):
        host=SimpleNamespace(yandex_web=MagicMock())
        host.yandex_web.request.return_value={'items':[]}
        repo=ArtistRepository(host)
        repo.load('yandex-music','artist-section',{'id':'321','section':'compilations'},24)
        host.yandex_web.request.assert_called_once_with('artistSection',id='321',section='compilations',offset=24)
        result=repo.load('youtube','artist',{'name':'A channel'})
        self.assertTrue(result['searchOnly']);self.assertEqual(result['sections'],[])

    def test_soundcloud_uses_account_link_and_keeps_artist_identity_in_queue(self):
        from listening_queue import track
        from music_library import MusicRepository
        from soundcloud import search_items

        current = {'id':'1','url':'https://soundcloud.com/first/track','artist':'Same name'}
        host = SimpleNamespace(source='soundcloud',artist=MagicMock(),
                               soundcloud_audio=SimpleNamespace(current=current))
        host.artist.get_text.return_value='Same name'
        # Existing saved tracks have URLs but no stored uploader profile.
        self.assertEqual(artist_ref(host)['url'],'https://soundcloud.com/first')
        result = next(search_items('{"id":"2","title":"A track","uploader":"Same name",'
                                   '"webpage_url":"https://soundcloud.com/second/track",'
                                   '"uploader_url":"https://soundcloud.com/second?tracking=1"}'))
        saved = track(result,'soundcloud')
        reference = artist_ref(host,saved)
        self.assertEqual(reference['url'],'https://soundcloud.com/second')

        with patch('soundcloud_artist.profile_details',return_value={'name':'Same name','bio':'<p>Biography</p>'}), \
             patch('soundcloud_artist.catalogue_page',return_value=({'id':'42'}, [
                 {'id':'2','url':result['url'],'title':'A track'}],None)) as page:
            artist = MusicRepository(host).load('soundcloud','artist',collection=reference)
        page.assert_called_once_with('https://soundcloud.com/second/tracks',0,size=8)
        self.assertEqual(artist['artist']['bio'],'Biography')
        self.assertEqual(track(artist['sections'][0]['items'][0],'soundcloud')['artist'],'Same name')

    def test_soundcloud_playlist_uses_public_metadata_by_track_id(self):
        from soundcloud_artist import load_artist

        url='https://soundcloud.com/author/sets/mix'
        flat=[{'id':'7','url':'https://soundcloud.com/other/first'}]
        metadata={'public':True,'tracks':[{'id':7,'title':'The first track','duration':91000,
            'artwork_url':'https://i1.sndcdn.com/artworks-fixture-large.jpg',
            'user':{'username':'Other','permalink_url':'https://soundcloud.com/other'}}]}
        with patch('soundcloud_artist.catalogue_page',return_value=({'title':'Mix','uploader':'Author'},flat,24)), \
             patch('soundcloud_artist.page_resource',return_value=(metadata,url)):
            page=load_artist('release',{'url':url,'kind':'playlist'})
        item=page['items'][0]
        self.assertEqual((item['title'],item['artist'],item['duration_ms']),('The first track','Other',91000))
        self.assertEqual(item['artistUrl'],'https://soundcloud.com/other')
        self.assertEqual(page['next'],24)
        with self.assertRaises(ValueError):
            load_artist('artist',{'name':'Same name','url':'https://unrelated.example/same-name'})

    def test_response_sizes_are_bounded(self):
        with self.assertRaises(ValueError):sanitize({'items':[{}]*500})
        result=sanitize({'items':[{}]*100,'choices':[{}]*100,'sections':[{'items':[{}]*200}],
                         'release':{'description':'<i>Original notes</i>'}})
        self.assertEqual(len(result['items']),100);self.assertEqual(len(result['choices']),20)
        self.assertEqual(len(result['sections'][0]['items']),30)
        self.assertEqual(result['release']['description'],'Original notes')

    def test_complete_catalogue_retains_large_discographies_and_editions(self):
        catalog=ReleaseCatalog()
        for offset in range(0,1100,100):
            items=[{'id':str(i),'uri':'apple:albums:'+str(i),'title':'Same title',
                    'isSingle':i%3==0,'isCompilation':i%3==1} for i in range(offset,offset+100)]
            if offset:items.insert(0,dict(items[0],id='0',uri='apple:albums:0'))
            catalog.accept({'catalog':True,'storefront':'us','items':items,'next':offset+100 if offset<1000 else None},offset)
        self.assertTrue(catalog.complete);self.assertEqual(len(catalog.items),1100)
        self.assertEqual(len(catalog.seen),1100,'Deduplicate IDs, never titles/editions')
        self.assertEqual(sum(len(catalog.selection(k)) for k in ('albums','singles','compilations')),1100)

    def test_empty_intermediate_pages_retry_and_storefront_identity(self):
        catalog=ReleaseCatalog()
        catalog.accept({'catalog':True,'storefront':'us','items':[],'next':100},0)
        for result in ({'catalog':True,'storefront':'us','items':[],'next':100},
                       {'catalog':True,'storefront':'gb','items':[],'next':200}):
            with self.assertRaises(ValueError):catalog.accept(result,100)
        self.assertFalse(catalog.complete);self.assertEqual(catalog.offset,100)
        catalog.accept({'catalog':True,'storefront':'us','items':[{'id':'one','title':'Session - EP'}],'next':None},100)
        self.assertTrue(catalog.complete);self.assertEqual(len(catalog.selection('singles')),1)
        self.assertFalse(catalog.selection('albums'))
        catalog.items.append({'id':'two','title':'An EP with no title suffix'})
        catalog.single_ids.add('two')
        self.assertEqual(len(catalog.selection('singles')),2,'Retain category evidence when preview shelves are replaced')

    def test_catalogue_continuation_keeps_its_storefront(self):
        host=SimpleNamespace(apple_mode='native',apple_web=MagicMock())
        host.apple_web.request.return_value={'catalog':True,'storefront':'us','items':[],'next':None}
        ArtistRepository(host).load('apple-music','artist-section',{'id':'100','section':'discography','storefront':'us'},300)
        host.apple_web.request.assert_called_once_with('artistSection',id='100',section='discography',storefront='us',offset=300)

    def test_nonadvancing_contents_do_not_scan_forever(self):
        catalog=ReleaseCatalog()
        page={'catalog':True,'storefront':'us','items':[{'id':'1'}]}
        for offset in range(3):catalog.accept(dict(page,next=offset+1),offset)
        with self.assertRaises(ValueError):catalog.accept(dict(page,next=4),3)
        self.assertFalse(catalog.complete);self.assertEqual(len(catalog.items),1)
        self.assertEqual(catalog.offset,3)
        catalog.accept(dict(page,items=[{'id':'2'}],next=None),3)
        self.assertTrue(catalog.complete);self.assertEqual(len(catalog.items),2)


class ReleaseFactsTests(unittest.TestCase):
    def test_missing_album_artist_does_not_inherit_a_compilation_track_or_artist_room(self):
        from artist_catalog import release_details
        items=[{'artist':'One performer'},{'artist':'Another performer'}]
        value=release_details({'title':'Compilation'}, {'current':True,'artist':'One performer'},items)
        self.assertFalse(value['artist']);self.assertNotIn('artistId',value)

    def test_source_release_reference_and_single_artist_facts_are_retained(self):
        from artist_catalog import release_details
        source={'title':'Album','artist':'Album artist','artistId':'123'}
        value=release_details({'title':'Resolved album'},source,[{'artist':'Guest'}])
        self.assertEqual(value['artist'],'Album artist');self.assertEqual(value['artistId'],'123')
        value=release_details({}, {'current':True,'artist':'Stale track'},[{'artist':'Actual artist'}]*2)
        self.assertEqual(value['artist'],'Actual artist')
        actual=release_details({'artist':'Provider artist','artistId':'456'},source,[])
        self.assertEqual(actual['artist'],'Provider artist');self.assertEqual(actual['artistId'],'456')


if __name__=='__main__':unittest.main()
