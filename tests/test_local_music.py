"""Local import, cover persistence, transport isolation and real decoder checks."""
from pathlib import Path
import sys
import tempfile
import unittest
import shutil
import subprocess
import wave
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from PIL import Image
from local_library import LocalLibrary, identifier, audio_path
from local_audio import LocalAudio
from listening_queue import QueueBook, track
from stream_target import Target, matches


class LocalMusicTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.audio=self.root/'Album'/'song.wav';self.audio.parent.mkdir()
        with wave.open(str(self.audio),'wb') as f:
            f.setnchannels(2);f.setsampwidth(2);f.setframerate(48000);f.writeframes(b'\0'*48000*4)
        self.library=LocalLibrary(self.root/'state')
    def tearDown(self):self.temp.cleanup()
    def import_one(self):
        self.assertEqual(self.library.import_paths([self.audio]),(1,0))
        return next(iter(self.library.items.values()))
    def test_import_metadata_dedup_restore_and_missing_path(self):
        item=self.import_one();self.assertEqual(item['title'],'song');self.assertEqual(item['album'],'Album')
        if shutil.which('ffprobe'):self.assertEqual(item['duration_ms'],1000)
        self.assertEqual(self.library.import_paths([self.audio.parent,self.audio]),(0,0))
        restored=LocalLibrary(self.library.folder);self.assertEqual(restored.get(item['id']),item)
        self.audio.unlink()
        with self.assertRaises(ValueError):audio_path(item['path'])
    def test_custom_cover_survives_original_deletion_and_reset(self):
        item=self.import_one();before=self.audio.read_bytes()
        cover=self.root/'cover.png';Image.new('RGB',(800,400),'red').save(cover)
        self.library.set_cover(item['id'],path=cover);uri=self.library.get(item['id'])['image']
        cover.unlink();copied=Path(uri.removeprefix('file://'));self.assertTrue(copied.exists())
        with Image.open(copied) as image:self.assertEqual(image.size,(800,400))
        self.assertEqual(self.audio.read_bytes(),before)
        self.assertEqual(LocalLibrary(self.library.folder).get(item['id'])['image'],uri)
        self.library.set_cover(item['id']);self.assertEqual(self.library.get(item['id'])['image'],item['original_image'])
        with self.assertRaises(ValueError):self.library.set_cover(item['id'],preset='../../secret')
    def test_album_covers_and_paging_and_queue(self):
        first=self.import_one();other=dict(first,id='b'*64,title='Second',track=2,uri='local:track:'+'b'*64)
        self.library.items[other['id']]=other
        self.library.set_cover(first['id'],preset='velvet',album=True)
        self.assertTrue(all(v['image'].endswith('velvet.png') for v in self.library.items.values()))
        albums=self.library.browse('albums')['items'];self.assertEqual(len(albums),1);self.assertEqual(albums[0]['trackCount'],2)
        self.assertEqual(len(self.library.browse(collection=albums[0])['items']),2)
        self.assertEqual(self.library.browse(term='Second')['items'][0]['title'],'Second')
        book=QueueBook(self.root/'queue.json');self.assertEqual(book.add('local',[first,other]),2)
        book.select('local',0);self.assertEqual(QueueBook(book.path).current('local')['id'],first['id'])
        self.assertIsNone(track(dict(first,uri='local:track:../../bad'),'local'))
    def test_complete_local_album_and_release_reference(self):
        from music_library import MusicRepository
        from album_shelf_data import release_reference
        from artist_catalog import ArtistRepository
        self.import_one()
        for name in ('second.wav','third.wav'):
            shutil.copyfile(self.audio,self.audio.with_name(name))
        self.library.import_paths([self.audio.parent])
        album=self.library.browse('albums')['items'][0]
        ref=release_reference('local',album);self.assertIsNotNone(ref)
        host=SimpleNamespace(local_library=self.library)
        release=MusicRepository(host).load_whole_album('local',ref)
        self.assertEqual(len(release['items']),3)
        self.assertEqual(len(ArtistRepository(host).load('local','release',ref)['items']),3)

    def test_local_transport_cannot_load_arbitrary_or_network_uri(self):
        item=self.import_one();audio=LocalAudio(lambda:None,self.library)
        player=SimpleNamespace(calls=[],mpv_version_tuple=(0,38,0))
        player.command_async=lambda *args:player.calls.append(args)
        audio.mpv=player;audio.set_enabled(True)
        audio.play(dict(item,url='https://example.com/evil',path='/etc/passwd'))
        load=[args for args in player.calls if args[0]=='loadfile'][-1]
        self.assertEqual(load[1],str(self.audio.resolve()))
        audio.play({'id':'unknown','title':'Gone'})
        self.assertTrue(audio.failed);self.assertIn(('stop',),player.calls)
        audio.watchdog and __import__('gi').repository.GLib.source_remove(audio.watchdog)
    def test_local_and_other_inprocess_streams_never_overlap(self):
        local=Target('local',42,'','local-native');youtube=Target('youtube',42,'','youtube-native')
        with patch('stream_target.descendant',return_value=True):
            props={'application.process.id':'42','application.name':'Emberbox Local Music'}
            self.assertTrue(matches(props,local));self.assertFalse(matches(props,youtube))
            self.assertFalse(matches(dict(props,**{'application.name':'Emberbox Apple Podcasts'}),local))
            self.assertFalse(matches(dict(props,**{'application.name':'Emberbox Audio YouTube'}),local))
    @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg needed for tag fixture')
    def test_tagged_flac(self):
        flac=self.audio.with_suffix('.flac')
        subprocess.run(['ffmpeg','-v','error','-i',str(self.audio),'-metadata','title=Тёплый свет',
                        '-metadata','artist=Ember','-metadata','album=Sessions','-metadata','track=3',str(flac)],check=True)
        self.library.import_paths([flac]);item=self.library.get(identifier(flac.resolve()))
        self.assertEqual((item['title'],item['artist'],item['album'],item['track']),('Тёплый свет','Ember','Sessions',3))

if __name__=='__main__':unittest.main()
