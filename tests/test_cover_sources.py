"""Original cover selection and exact-release motion lookup, with no network."""
from pathlib import Path
import io
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gi
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GLib
from cover_sources import still_candidates, apple_page, is_motion_url, motion_rendition, ApplePage, AppleMotion
from artwork import Artwork

SONG='https://music.apple.com/us/song/12345'
ALBUM='https://music.apple.com/us/album/fixture/45678'
VIDEO='https://mvod.itunes.apple.com/itunes-assets/HLSMusic/fixture/default.m3u8'


def drain(predicate, seconds=2):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        while GLib.MainContext.default().pending():
            GLib.MainContext.default().iteration(False)
        if predicate():return True
        time.sleep(.005)
    return False


class Covers(unittest.TestCase):
    def test_shared_download_survives_navigation_and_reuses_decoded_pixels(self):
        loader=Artwork()
        with tempfile.TemporaryDirectory() as folder:
            loader.folder=Path(folder)
            first,second,third=[Mock(_art_destroy_connected=False) for _ in range(3)]
            received=[]
            raw=io.BytesIO()
            Image.new('RGB',(80,80),'red').save(raw,format='PNG')
            raw.seek(0)
            try:
                with patch('artwork.urllib.request.urlopen',return_value=raw) as download:
                    for widget in (first,second):
                        loader.load(widget,'https://example.org/shared',48,on_loaded=received.append)
                    loader._detach(first)
                    self.assertTrue(drain(lambda:bool(received)))
                    loader.load(third,'https://example.org/shared',48,on_loaded=received.append)
                    self.assertEqual(len(received),2)
                    self.assertIs(received[0],received[1])
                    download.assert_called_once()
                    first.set_from_pixbuf.assert_called_once()  # placeholder only
            finally:loader.close()

    def test_known_sizes_upgrade_without_corrupting_signed_or_unknown_urls(self):
        url='https://is1-ssl.mzstatic.com/image/thumb/Music123/fixture/cover.jpg/180x180bb.webp?test=1'
        result=still_candidates(url)
        self.assertEqual(result,[url.replace('180x180bb.webp','1200x1200bb.jpg'),url])
        self.assertIn('/1200x1200',still_candidates(url.replace('180x180bb.webp','{w}x{h}bb.{f}'))[0])
        spotify='https://i.scdn.co/image/ab67616d00004851abcdef'
        self.assertIn('ab67616d0000b273abcdef',still_candidates(spotify)[0])
        self.assertTrue(still_candidates('https://avatars.yandex.net/get-music-content/123/id/400x400')[0].endswith('/1000x1000'))
        self.assertTrue(still_candidates('https://i.ytimg.com/vi/abcdefghijk/hqdefault.jpg')[0].endswith('/maxresdefault.jpg'))
        unknown='https://example.invalid/image/180x180.jpg?signature=unchanged'
        self.assertEqual(still_candidates(unknown),[unknown])
        self.assertEqual(still_candidates('file:///tmp/cover.jpg'),['file:///tmp/cover.jpg'])

    def test_spotify_library_sizes_and_cdn_hosts_preserve_album_identity(self):
        for host in ('i.scdn.co','image-cdn-ak.spotifycdn.com','image-cdn-fa.spotifycdn.com'):
            for size in ('000011eb','00004851','00001e02'):
                url=f'https://{host}/image/ab67616d{size}662ca2ebec199607ebf37ce0'
                self.assertEqual(still_candidates(url)[0],f'https://{host}/image/ab67616d0000b273662ca2ebec199607ebf37ce0')
        artist='https://i.scdn.co/image/ab67616100005174abc'
        self.assertEqual(still_candidates(artist),[artist])

    def test_spotify_thumbnail_bypasses_the_previously_upscaled_cache(self):
        import hashlib
        loader=Artwork()
        try:
            with tempfile.TemporaryDirectory() as folder:
                loader.folder=Path(folder)
                url='https://i.scdn.co/image/ab67616d000011eb662ca2ebec199607ebf37ce0'
                old=loader.folder/(hashlib.sha256(repr((url,280,0)).encode()).hexdigest()+'.png')
                Image.new('RGB',(280,280),'red').save(old)
                widget=SimpleNamespace(set_size_request=Mock(),connect=Mock(),set_from_file=Mock(),set_from_pixbuf=Mock())
                raw=io.BytesIO();Image.new('RGB',(640,640),'green').save(raw,format='PNG');raw.seek(0)
                ready=[]
                with patch('artwork.urllib.request.urlopen',return_value=raw) as request:
                    loader.load(widget,url,280,0,on_loaded=ready.append)
                    self.assertTrue(drain(lambda:bool(ready)))
                widget.set_from_file.assert_not_called()
                self.assertIn('spotify-original-v2',widget._art_token)
                self.assertEqual(request.call_args.args[0],still_candidates(url)[0])
                new=next(path for path in loader.folder.glob('*.png') if path!=old)
                with Image.open(new) as image:self.assertEqual(image.getpixel((140,140))[:3],(0,128,0))
        finally:loader.close()

    def test_soundcloud_thumbnail_resolves_on_worker_and_caches_image(self):
        from soundcloud_artist import track_artwork

        track='https://soundcloud.com/fixture/track'
        cover='https://i1.sndcdn.com/artworks-fixture-large.jpg'
        page=io.BytesIO((f'window.__sc_hydration = [{{"hydratable":"sound","data":{{'
                         f'"permalink_url":"{track}","artwork_url":"{cover}"}}}}];').encode())
        page.geturl=lambda:track
        raw=io.BytesIO();Image.new('RGB',(90,90),'green').save(raw,format='PNG');raw.seek(0)
        widget=Mock()
        widget._art_destroy_connected=False
        loader=Artwork()
        try:
            with tempfile.TemporaryDirectory() as folder, patch.object(loader.thumbnails,'submit',wraps=loader.thumbnails.submit) as submit, \
                    patch('soundcloud_artist.urlopen',return_value=page) as metadata, \
                    patch('artwork.urllib.request.urlopen',return_value=raw) as download:
                loader.folder=Path(folder)
                ready=[]
                loader.load(widget,track,30,6,resolve_url=track_artwork,on_loaded=ready.append)
                self.assertTrue(drain(lambda:bool(ready)))
                self.assertEqual(metadata.call_args.args[0].full_url,track)
                self.assertEqual(download.call_args.args[0],cover)
                with Image.open(next(loader.folder.glob('*.png'))) as image:
                    self.assertEqual(image.getpixel((15,15))[:3],(0,128,0))
                submit.reset_mock()
                loader.load(widget,track,30,6,resolve_url=track_artwork)
                widget.set_from_file.assert_not_called()
                self.assertIs(widget.set_from_pixbuf.call_args.args[0],ready[0])
                submit.assert_not_called()
        finally:
            loader.close()

    def test_public_url_checks_and_song_schema_ignore_recommendations(self):
        page=ApplePage()
        page.feed('<script type="application/ld+json">'+
            '{"@type":"MusicComposition","audio":{"inAlbum":{"url":"'+ALBUM+'"}}}</script>'+
            '<a href="https://music.apple.com/us/album/wrong/99999">Related release</a>'+
            '<video src="'+VIDEO+'"></video>')
        self.assertEqual(page.album,ALBUM)
        self.assertEqual(page.motion,'')
        page.feed('<amp-ambient-video class="editorial-video editorial-video--cover" src="'+VIDEO+'"></amp-ambient-video>')
        self.assertEqual(page.motion,VIDEO)
        self.assertEqual(apple_page(SONG+'?anything=discard'),SONG)
        for bad in ('https://music.apple.com.evil.invalid/us/song/12345','https://user:password@music.apple.com/us/song/12345',
                    'https://music.apple.com/us/artist/12345','file:///tmp/cover.m3u8'):
            self.assertFalse(apple_page(bad))
        for bad in ('file:///tmp/cover.mp4','https://example.invalid/clip.mp4',
                    'https://mvod.itunes.apple.com:9000/clip.mp4'):
            self.assertFalse(is_motion_url(bad))
        self.assertTrue(is_motion_url(VIDEO))
        unrelated=ApplePage()
        unrelated.feed('<h1>Album without motion</h1><amp-ambient-video class="editorial-video--cover" src="'+VIDEO+'">')
        self.assertEqual(unrelated.motion,'')

    def test_hls_uses_one_sufficient_square_sdr_stream_instead_of_probing_all(self):
        manifest='''#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=200000,CODECS="avc1.64001f",RESOLUTION=360x360
small.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=1000000,CODECS="hvc1.2",RESOLUTION=2160x2160
hdr.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2000000,CODECS="avc1.64001f",RESOLUTION=768x768
square.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=3000000,CODECS="avc1.64001f",RESOLUTION=768x1024
portrait.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=900000,CODECS="avc1.64001f",RESOLUTION=768x768
https://unrelated.invalid/injected.m3u8
'''
        self.assertEqual(motion_rendition(manifest,VIDEO),VIDEO.replace('default.m3u8','square.m3u8'))
        self.assertEqual(motion_rendition('#EXTM3U\n#EXTINF:5\nsegment.ts',VIDEO),VIDEO)

    def test_exact_album_lookup_cancel_and_cache_keep_gui_thread_safe(self):
        changes=[]
        client=AppleMotion(lambda value:changes.append((threading.get_ident(),value)))
        entered,release=threading.Event(),threading.Event()
        calls=[]
        def page(url,generation):
            calls.append(url)
            if url==SONG:
                entered.set();release.wait(1)
                return SimpleNamespace(album=ALBUM,motion='')
            return SimpleNamespace(album='',motion=VIDEO)
        try:
            with patch.object(client,'_page',side_effect=page):
                client.set_track(SONG,'fixture-cover')
                self.assertTrue(entered.wait(1))
                client.set_track('')
                release.set()
                client.future.result(timeout=1)
                drain(lambda:False,.04)
                self.assertNotIn(VIDEO,[v for _,v in changes])
                client.set_track(ALBUM,'fixture-cover')
                self.assertTrue(drain(lambda:changes[-1][1]==VIDEO))
                before=len(calls)
                client.set_track('')
                client.set_track(SONG,'fixture-cover')
                self.assertEqual(changes[-1][1],VIDEO)
                self.assertEqual(len(calls),before)
                self.assertTrue(all(ident==threading.get_ident() for ident,_ in changes))
        finally:
            release.set();client.close()

    def test_failed_motion_is_optional_and_preserves_still(self):
        changes=[]
        client=AppleMotion(changes.append)
        try:
            with patch.object(client,'_page',side_effect=OSError('offline')):
                client.set_track(SONG,'fixture-cover')
                self.assertTrue(drain(lambda:bool(client.cache)))
                self.assertEqual(changes[-1],'')
        finally:client.close()

    def test_artist_photo_cache_keeps_aspect_and_source_edges(self):
        loader=Artwork()
        try:
            with tempfile.TemporaryDirectory() as folder:
                loader.folder=Path(folder)/'cache';loader.folder.mkdir()
                photo=Image.new('RGB',(200,400),'green')
                for y in range(20):
                    for x in range(200):photo.putpixel((x,y),(255,0,0));photo.putpixel((x,399-y),(0,0,255))
                path=Path(folder)/'portrait.png';photo.save(path)
                token=(path.as_uri(),400,0,'original-v1','aspect-v1')
                loader._fetch(token)
                saved=next(loader.folder.glob('*.png'))
                with Image.open(saved) as output:
                    self.assertEqual(output.size,(200,400))
                    self.assertEqual(output.getpixel((100,0)),(255,0,0,255))
                    self.assertEqual(output.getpixel((100,399)),(0,0,255,255))
        finally:loader.close()

    def test_high_quality_fetch_uses_original_and_falls_back_to_larger_response(self):
        def png(size,color):
            buffer=io.BytesIO();Image.new('RGB',size,color).save(buffer,format='PNG');return buffer.getvalue()
        loader=Artwork()
        with tempfile.TemporaryDirectory() as folder:
            loader.folder=Path(folder)
            url='https://i.ytimg.com/vi/abcdefghijk/hqdefault.jpg'
            token=(url,400,22,'original-v1')
            image=SimpleNamespace(_art_token=token)
            requested=[]
            def request(candidate,**options):
                requested.append(candidate)
                # A 200 response may still be a missing-HD thumbnail.
                return io.BytesIO(png((120,90),'red') if 'maxresdefault' in candidate else png((640,480),'green'))
            with patch('artwork.urllib.request.urlopen',side_effect=request),patch('artwork.GLib.idle_add'):
                loader._fetch(token)
            self.assertEqual(len(requested),2)
            saved=next(Path(folder).glob('*.png'))
            with Image.open(saved) as output:
                self.assertEqual(output.size,(400,400))
                self.assertEqual(output.getpixel((200,200))[:3],(0,128,0))
                self.assertEqual(output.getpixel((0,0))[3],0)
            loader.close()

    def test_high_resolution_aspect_request_does_not_enlarge_a_small_original(self):
        loader = Artwork()
        try:
            with tempfile.TemporaryDirectory() as folder:
                loader.folder = Path(folder)
                path = Path(folder)/'small.png'
                Image.new('RGB', (144, 120), 'blue').save(path)
                token = (path.as_uri(), 1280, 0, 'original-v1', 'aspect-v1')
                widget = Mock(_art_destroy_connected=False)
                result=[]
                threads=[]
                fetch=loader._fetch
                def traced(*args):
                    threads.append(threading.get_ident())
                    return fetch(*args)
                with patch.object(loader,'_fetch',side_effect=traced):
                    loader.load(widget,path.as_uri(),1280,0,high_quality=True,keep_aspect=True,on_loaded=result.append)
                    self.assertTrue(drain(lambda:bool(result)))
                self.assertEqual(len(threads),1)
                self.assertNotIn(threading.get_ident(),threads)
                self.assertEqual(widget._art_token,token)
                pixels=result[0]
                self.assertEqual((pixels.get_width(), pixels.get_height()), (144, 120))
        finally:
            loader.close()


if __name__=='__main__':unittest.main()
