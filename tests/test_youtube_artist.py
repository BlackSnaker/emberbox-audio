"""YouTube channel identity, playback and unavailable feeds."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from artist_catalog import artist_ref, ArtistRepository
from listening_queue import track
from youtube_search import Search
from music_library import youtube_item
from youtube_artist import load

CHANNEL = 'UC'+'a'*22
VIDEO = 'abc01234567'


class YouTubeArtistTests(unittest.TestCase):
    def test_channel_survives_search_queue_and_open(self):
        item = next(Search.youtube_items(json.dumps({'entries':[
            {'id':VIDEO,'channel_id':CHANNEL,'channel':'Test','title':'Example'}]})))
        queued = track(youtube_item(item),'youtube')
        host = SimpleNamespace(source='youtube')
        ref = artist_ref(host, queued)
        self.assertEqual((ref['id'],ref['songId']), (CHANNEL,VIDEO))
        with patch('youtube_artist.catalogue',return_value={
                'channel':'Test','channel_id':CHANNEL,'description':'About us',
                'thumbnails':[{'id':'avatar_uncropped','url':'https://yt3.googleusercontent.com/portrait'}],
                'entries':[{'id':VIDEO,'title':'Example','duration':31},
                           {'id':VIDEO,'title':'Example','duration':31},
                           {'id':'bad','title':'Invalid'},
                           {'id':'z'*11,'title':'Different channel','channel_id':'UC'+'b'*22}]}) as fetch:
            page = ArtistRepository(host).load('youtube','artist',ref)
        fetch.assert_called_once_with('channel/'+CHANNEL)
        self.assertEqual(page['artist']['bio'],'About us')
        self.assertEqual(len(page['sections'][0]['items']),1)
        song = track(page['sections'][0]['items'][0],'youtube')
        self.assertEqual(song['channel_id'],CHANNEL)
        self.assertEqual(song['duration_ms'],31000)

    def test_no_channel_does_not_invent_discography(self):
        with patch('youtube_artist.catalogue',side_effect=OSError):
            result=load({'id':CHANNEL,'songId':VIDEO,'name':'Uploader'})
        self.assertTrue(result['searchOnly'])
        self.assertIn(VIDEO,result['artist']['image'])
        self.assertEqual(result['sections'],[])

    def test_pasted_video_resolves_its_publisher(self):
        with patch('youtube_artist.urlopen') as response, patch('youtube_artist.catalogue',return_value={}) as fetch:
            response.return_value.__enter__.return_value.read.return_value=b'{"author_url":"https://www.youtube.com/@artist"}'
            load({'songId':VIDEO})
            fetch.assert_called_once_with('@artist')


if __name__ == '__main__':
    unittest.main()
