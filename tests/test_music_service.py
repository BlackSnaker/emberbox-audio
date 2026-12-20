"""Source adapters and asynchronous queue playback with no account access."""
from pathlib import Path
from types import SimpleNamespace
import sys,tempfile,threading,time,unittest
from unittest.mock import MagicMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gi
gi.require_version('Gtk','3.0')
from gi.repository import GLib
from music_library import MusicRepository,MusicService
from test_listening_queue import song


class Name:
    def __init__(self,value):self.value=value
    def get_text(self):return self.value


def host():
    return SimpleNamespace(source='spotify',title=Name('Song A'),artist=Name('Artist'),playing=True,
        length=180_000_000,position=12_000_000,session=None,sessions=[],browser_binding='',youtube_binding='',
        apple_mode='native',youtube_mode='native',monitor=MagicMock(),seek_to=MagicMock(),
        apple_web=MagicMock(),apple=MagicMock(),yandex_web=MagicMock(),
        youtube=SimpleNamespace(queue=[],current=None,eof=False,paused=True,mpv=None))


def drain(predicate,seconds=2):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        while GLib.MainContext.default().pending():GLib.MainContext.default().iteration(False)
        if predicate():return True
        time.sleep(.005)
    return False


class Adapters(unittest.TestCase):
    def test_apple_transport_is_not_blocked_by_a_catalogue_read(self):
        h=host();r=MusicRepository(h);entered=threading.Event();release=threading.Event()
        def browse():
            with r.locks['apple-music']:entered.set();release.wait(2)
        worker=threading.Thread(target=browse);worker.start();self.assertTrue(entered.wait(1))
        try:
            done=threading.Event()
            transport=threading.Thread(target=lambda:(r.play({'source':'apple-music','kind':'songs','id':'123'},lambda:True),done.set()))
            transport.start()
            self.assertTrue(done.wait(.3),'Transport waited for the catalogue lock')
        finally:release.set();worker.join();transport.join()
        h.apple_web.request.assert_called_once_with('play',kind='songs',id='123')
    def test_apple_library_album_and_catalogue_requests(self):
        h=host();r=MusicRepository(h)
        for category,expected in [('home','playlists'),('albums','albums')]:
            r.load('apple-music',category)
            h.apple_web.request.assert_called_with('browse',category=expected,offset=0)
        r.load('apple-music','search','Song')
        h.apple_web.request.assert_called_with('search',term='Song')
        r.load('apple-music','albums',collection={'kind':'library-albums','id':'l.fixture'},offset=100)
        h.apple_web.request.assert_called_with('tracks',kind='library-albums',id='l.fixture',offset=100)
        h.apple_mode='browser'
        with self.assertRaises(RuntimeError):r.load('apple-music','search','Song')
    def test_spotify_search_album_filter_and_background_play(self):
        h=host();r=MusicRepository(h)
        with patch('music_library.LocalSpotify') as api:
            client=api.return_value.__enter__.return_value
            client.home.return_value={'shelves':[{'items':[
                {'uri':'spotify:album:ALB','title':'Album'},{'uri':'spotify:playlist:PL','title':'Mix'}]}]}
            client.saved_albums.return_value={'items':[{'kind':'album','id':'ALB','title':'Album'}]}
            self.assertEqual([i['kind'] for i in r.load('spotify','albums')['items']],['album'])
            client.saved_albums.assert_called_once_with()
            r.load('spotify','search','Song');client.search.assert_called_once_with('Song')
            r.play(dict(song(),source='spotify'),lambda:False);client.play.assert_not_called()
            r.play(dict(song(),source='spotify'),lambda:True);client.play.assert_called_once_with('spotify:track:A')
    def test_yandex_queue_plays_exact_api_id_without_search(self):
        h=host();h.source='yandex-music';r=MusicRepository(h)
        item={'source':'yandex-music','id':'123','title':'Evening','artist':'Artist'}
        r.play(item,lambda:False)
        h.yandex_web.request.assert_not_called()
        r.play(item,lambda:True)
        h.yandex_web.request.assert_called_once_with('play',id='123')

    def test_whole_album_keeps_release_order_and_rejects_partial_paging(self):
        repository=MusicRepository(host())
        saved={'kind':'library-albums','id':'l.demo','title':'Record','trackCount':1}
        release={'kind':'albums','id':'123','title':'Record','trackCount':2}
        provider=repository.host.apple_web.request
        provider.side_effect=[{'release':release,'items':[song('A')],'next':1},
                              {'items':[song('B')],'next':None}]
        result=repository.load('apple-music','whole-album',collection=saved)
        self.assertEqual([item['uri'] for item in result['items']],['spotify:track:A','spotify:track:B'])
        self.assertEqual([(access.args[0],access.kwargs['id'],access.kwargs['offset'])
                          for access in provider.call_args_list],[('release','l.demo',0),('release','123',1)])
        provider.side_effect=[{'release':release,'items':[song('A')],'next':None}]
        with self.assertRaises(ValueError):
            repository.load('apple-music','whole-album',collection=saved)
        provider.side_effect=[{'libraryOnly':True,'items':[],'next':None}]
        with self.assertRaises(ValueError):
            repository.load('apple-music','whole-album',collection=saved)
        provider.side_effect=[{'libraryOnly':True,'items':[],'next':None}, {'tracks':[song('A')]}]
        self.assertEqual(repository.load('apple-music','release',collection=saved)['items'],[song('A')])


class QueueSnapshot(unittest.TestCase):
    def test_current_and_upcoming_keep_playlist_order_without_history(self):
        service=MusicService.__new__(MusicService)
        values=[{'id':'1','title':'I Will Run'}, {'id':'2','title':'Avalon Dust'},
                {'id':'3','title':'London Bridge Is Falling Down My Fair Lady'}]
        service.book=SimpleNamespace(active='yandex-music',queues={'yandex-music':values},
                                     indices={'yandex-music':1})
        result=service.queue_snapshot('yandex-music')
        self.assertEqual([v['id'] for v in result],['2','3'])
        result[0]['title']='Changed'
        self.assertEqual(values[1]['title'],'Avalon Dust')
        service.book.indices['yandex-music']=2
        self.assertEqual([v['id'] for v in service.queue_snapshot('yandex-music')],['3'])
        service.book.active=None
        self.assertIsNone(service.queue_snapshot('yandex-music'))


class Playback(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.host=host();self.service=MusicService(self.host,Path(self.folder.name)/'queue.json')
        self.addCleanup(self.service.close)
        self.calls=[];self.service.repository.play=lambda item,alive:self.calls.append(item['id']) if alive() else None

    def test_playback_dispatched_before_expensive_ui_listeners(self):
        service=self.service
        started=threading.Event()
        service.repository.play=lambda item,alive:started.set()
        def listener():
            if service.loading:self.assertTrue(started.wait(1))
        service.subscribe(listener)
        service.play_now(song('A'))
        self.assertTrue(drain(lambda:not service.loading))
        self.assertTrue(started.is_set())

    def test_album_only_advances_on_natural_end_and_preserves_queue(self):
        s=self.service;h=self.host
        s.add([song('D')]);ordinary=s.book
        self.assertEqual(s.play_album('Record',[song('A'),song('B')]),2)
        self.assertTrue(drain(lambda:not s.loading))
        s.step(1);s.step(-1);s.start(1)
        self.assertEqual(self.calls,['A'])
        self.assertEqual(s.book.indices['spotify'],0)
        s.add([song('E')])
        h.position=12_000_000;h.playing=True;s.poll()
        h.position=h.length;h.playing=False;s.poll()
        self.assertTrue(drain(lambda:not s.loading))
        self.assertEqual(self.calls,['A','B'])
        h.title.value='Song B';h.position=12_000_000;h.playing=True;s.poll()
        h.position=h.length;h.playing=False;s.poll()
        self.assertFalse(s.album_listening)
        self.assertIs(s.book,ordinary)
        self.assertEqual([item['id'] for _,item in s.book.upcoming('spotify')],['D','E'])

    def test_vinyl_room_uses_flow_without_changing_the_normal_preference(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        h.apple_web.state={'id':'101','emberFlow':True,'emberBeatSync':False}
        tracks=[{'uri':f'apple:songs:{i}','title':f'Track {i}'} for i in (101,102,103)]
        deck=MagicMock(ready=True,failed=False)
        deck.result.side_effect=[None,{'started':True,'duration':1.5}]
        self.assertFalse(s.flow.enabled)
        with patch('flow_apple.AppleDecks',return_value=deck):
            s.play_album('Record',tracks)
            self.assertTrue(drain(lambda:not s.loading))
            h.position=154_000_000;s.poll()
            deck.prepare.assert_called_once_with(s.book.queues[h.source][1])
            self.assertFalse(deck.beat_sync)
            s.flow.last_time-=22.5
            h.position=176_500_000;s.poll()
            deck.transition.assert_called_once_with(1.5)
            h.position=h.length;h.playing=False;h.apple_web.state['ended']=True
            s.poll()
            self.assertEqual(s.book.current(h.source)['id'],'101')
            s.poll()
            self.assertEqual(s.book.current(h.source)['id'],'102')
            self.assertEqual([item['id'] for _,item in s.book.upcoming(h.source)],['103'])
            self.assertEqual(self.calls,['101'])
            self.assertTrue(s.album_listening)
            s.exit_album()
            self.assertFalse(s.flow.mixing_enabled)
            self.assertFalse(s.flow.path.exists())

    def test_vinyl_flow_failure_at_end_plays_the_next_track_once(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        h.apple_web.state={'id':'101','emberFlow':True,'emberBeatSync':False}
        tracks=[{'uri':f'apple:songs:{i}','title':f'Track {i}'} for i in (101,102)]
        deck=MagicMock(ready=True,failed=False)
        deck.result.side_effect=[None,RuntimeError('FLOW_NOT_READY')]
        with patch('flow_apple.AppleDecks',return_value=deck):
            s.play_album('Record',tracks)
            self.assertTrue(drain(lambda:not s.loading))
            h.length=9_000_000;h.position=2_000_000;s.poll()
            s.flow.last_time-=3.5
            h.position=5_500_000;s.poll()
            deck.transition.assert_called_once_with(1.5)
            h.position=h.length;h.playing=False;h.apple_web.state['ended']=True
            s.poll()
            self.assertEqual(self.calls,['101'])
            h.position=0;h.length=0;h.apple_web.state={'emberFlow':True}
            s.poll()
            self.assertTrue(drain(lambda:not s.loading))
            s.poll()
            self.assertEqual(self.calls,['101','102'])
            self.assertTrue(s.album_listening)

    def test_album_license_failure_retries_the_same_track_and_keeps_next(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        h.apple_web.state={'id':'101','spatial':{'phase':'playing'}}
        tracks=[{'uri':f'apple:songs:{i}','title':f'Track {i}'} for i in (101,102,103)]
        calls=[]
        def play(item,alive,**options):
            calls.append((item['id'],options))
            return {'preparing':True} if item['id']=='102' and not options else {}
        s.repository.play=play
        s.play_album('Record',tracks);self.assertTrue(drain(lambda:not s.loading))
        album_book=s.book
        s.poll()
        h.playing=False;h.position=h.length;h.apple_web.state['ended']=True;s.poll()
        self.assertTrue(drain(lambda:s.awaiting_native is not None))
        h.apple_web.state={'id':'101','spatial':{'phase':'idle','error':'SPATIAL_LICENSE_REJECTED',
                                               'switchError':{'id':'102'}}}
        s.poll();self.assertTrue(drain(lambda:not s.loading))
        s.poll() # The last native status can linger while the web bridge starts.
        self.assertIs(s.book,album_book);self.assertIsNone(s.playback_failed_at)
        self.assertEqual(calls,[('101',{}),('102',{}),('102',{'web_fallback':True,'position':0.})])
        h.apple_web.state={'id':'102','spatial':{'phase':'idle','error':'SPATIAL_LICENSE_REJECTED'}}
        h.playing=True;h.position=10_000_000;s.poll()
        h.playing=False;h.position=25_000_000;s.poll()
        self.assertEqual(s.book.indices[h.source],1)
        h.position=h.length;h.apple_web.state['ended']=True;s.poll()
        self.assertTrue(drain(lambda:not s.loading));self.assertEqual(calls[-1],('103',{}))

    def test_album_recovery_preserves_position_and_allows_manual_retry(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        h.apple_web.state={'id':'101','spatial':{'phase':'playing'}}
        calls=[]
        def play(item,alive,**options):
            calls.append(options)
            if options.get('web_fallback'):raise RuntimeError('Playback interrupted')
            return {'preparing':True} if options.get('position') else {}
        s.repository.play=play
        s.play_album('Record',[{'uri':'apple:songs:101','title':'Track 101'}]);drain(lambda:not s.loading)
        h.position=54_000_000;s.poll()
        h.playing=False;h.position=0;h.apple_web.state['spatial']={'phase':'idle','error':'SPATIAL_LICENSE_REJECTED'}
        s.poll();self.assertTrue(drain(lambda:s.playback_failed_at is not None))
        self.assertEqual(s.playback_failed_at,54.);self.assertEqual(len(calls),2)
        self.assertTrue(s.resume_interrupted());self.assertTrue(drain(lambda:s.awaiting_native is not None))
        self.assertEqual(calls[-1],{'web_fallback':False,'position':54.})
        s.poll();self.assertTrue(drain(lambda:s.playback_failed_at is not None))
        self.assertEqual(calls[-1],{'web_fallback':True,'position':54.})

    def test_ordinary_album_keeps_its_queue_on_a_native_error(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        h.apple_web.state={'id':'101','spatial':{'phase':'playing'}}
        calls=[]
        s.repository.play=lambda item,alive,**options:calls.append((item['id'],options))
        s.play_all([{'uri':f'apple:songs:{i}','title':f'Track {i}'} for i in (101,102)],album=True)
        self.assertTrue(drain(lambda:not s.loading));s.poll()
        h.playing=False;h.apple_web.state['spatial']={'phase':'idle','error':'SPATIAL_LICENSE_REJECTED'}
        s.poll();self.assertTrue(drain(lambda:not s.loading))
        self.assertFalse(s.album_listening);self.assertEqual(s.book.active,'apple-music')
        self.assertEqual([item['id'] for _,item in s.book.upcoming(h.source)],['102'])
        self.assertEqual(calls[-1],('101',{'web_fallback':True,'position':12.}))
    def test_next_and_natural_playlist_end_start_its_wave(self):
        s=self.service;h=self.host;h.source='yandex-music';h.yandex_web.state={}
        s.source_changed()
        values=[{'uri':'yandex:track:12','title':'First','playlistId':'99:1000'},
                {'uri':'yandex:track:13','title':'Last','playlistId':'99:1000'}]
        s.book.replace('yandex-music',values)
        s.start(0);self.assertTrue(drain(lambda:not s.loading))
        s.step(1);self.assertTrue(drain(lambda:not s.loading))
        self.assertEqual(s.book.indices['yandex-music'],1)
        h.yandex_web.action.assert_not_called()
        s.step(1)
        h.yandex_web.action.assert_called_once_with('wave',id='99:1000')
        self.assertIsNone(s.book.active)
        s.book.active='yandex-music';h.yandex_web.action.reset_mock()
        with patch.object(s.watch,'observe',return_value='next'):
            s.poll()
        h.yandex_web.action.assert_called_once_with('wave',id='99:1000')
        self.assertIsNone(s.book.active)

    def test_next_after_search_track_does_not_invent_playlist_wave(self):
        s=self.service;h=self.host;h.source='yandex-music';h.yandex_web.state={}
        s.source_changed()
        s.book.replace('yandex-music',[{'uri':'yandex:track:12','title':'Search result'}])
        s.start(0);self.assertTrue(drain(lambda:not s.loading))
        s.step(1)
        self.assertNotIn('wave',[call.args[0] for call in h.yandex_web.action.call_args_list])

    def test_hover_is_debounced_and_selection_cancels_it(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        first={'uri':'apple:songs:123','title':'First','artist':'Artist'}
        second={'uri':'apple:songs:456','title':'Second','artist':'Artist'}
        s.prime(first);s.prime(second)
        self.assertTrue(drain(lambda:h.apple_web.action.called))
        h.apple_web.action.assert_called_once_with('spatial',operation='prime',kind='songs',id='456')
        h.apple_web.action.reset_mock();s.prime(first);s.cancel_prime()
        self.assertFalse(drain(lambda:h.apple_web.action.called,.25))
        s.prime(first);s.play_now(second)
        self.assertTrue(drain(lambda:not s.loading));self.assertEqual(s.prime_timer,0)
        self.assertFalse(h.apple_web.action.called)

    def test_native_selection_keeps_starting_state_until_audible_confirmation(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        h.title.value='Outgoing';h.apple_web.state={'id':'old','spatial':{'phase':'playing','switching':True}}
        s.add([{'uri':'apple:songs:123','title':'Chosen','artist':'Artist','duration_ms':180000}])
        s.repository.play=lambda *_:{'ok':True,'preparing':True}
        s.start();self.assertTrue(drain(lambda:s.awaiting_native is not None));self.assertTrue(s.loading)
        s.poll();self.assertTrue(s.loading)
        h.apple_web.state={'id':'123','spatial':{'phase':'playing','switching':True}}
        s.poll();self.assertTrue(s.loading,'Metadata acknowledgement is not an audible handover')
        h.apple_web.state['spatial']['switching']=False;s.poll()
        self.assertFalse(s.loading);self.assertIsNone(s.awaiting_native)

    def test_later_native_choice_replaces_pending_indicator_and_pause_clears_it(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        h.apple_web.state={'id':'old','spatial':{'phase':'playing','switching':True}}
        s.add([{'uri':'apple:songs:'+i,'title':'Chosen '+i,'artist':'Artist'} for i in ('123','456')])
        s.repository.play=lambda *_:{'ok':True,'preparing':True}
        s.start(0);self.assertTrue(drain(lambda:s.awaiting_native is not None))
        s.start(1);self.assertTrue(drain(lambda:s.awaiting_native is not None));self.assertEqual(s.awaiting_native[1]['id'],'456')
        h.apple_web.state={'id':'123','spatial':{'phase':'playing','switching':False}};s.poll();self.assertTrue(s.loading)
        s.stop(pause_pending=True);self.assertFalse(s.loading);self.assertIsNone(s.awaiting_native)
    def test_add_does_not_play_natural_end_advances_without_a_view(self):
        s=self.service;s.add([song('A'),song('B')]);self.assertFalse(self.calls)
        s.start();self.assertTrue(drain(lambda:not s.loading));self.assertEqual(self.calls,['A'])
        s.poll();self.host.position=180_000_000;self.host.playing=False;s.poll()
        self.assertTrue(drain(lambda:not s.loading));self.assertEqual(self.calls,['A','B'])
    def test_pause_does_not_consume_next_and_manual_next_uses_queue(self):
        s=self.service;s.add([song('A'),song('B')]);s.start();drain(lambda:not s.loading);s.poll()
        self.host.playing=False;s.poll();self.assertEqual(self.calls,['A'])
        s.step(1);drain(lambda:not s.loading);self.assertEqual(self.calls,['A','B'])
    def test_previous_during_selection_does_not_seek_the_outgoing_song(self):
        s=self.service;s.book.replace('spotify',[song('A'),song('B'),song('C')]);s.book.select('spotify',2)
        s.loading=True;self.host.title.value='Song B';self.host.position=90_000_000
        s.step(-1);drain(lambda:not s.loading)
        self.host.seek_to.assert_not_called();self.assertEqual(s.book.current('spotify')['id'],'B')
    def test_previous_ignores_stale_position_after_the_request_was_acknowledged(self):
        s=self.service;s.book.replace('spotify',[song('A'),song('B'),song('C')]);s.book.select('spotify',2)
        self.host.title.value='Song B';self.host.position=90_000_000
        s.step(-1);drain(lambda:not s.loading)
        self.host.seek_to.assert_not_called();self.assertEqual(s.book.current('spotify')['id'],'B')
    def test_repeated_previous_can_go_back_while_rewind_is_still_preparing(self):
        s=self.service;s.book.replace('spotify',[song('A'),song('B')]);s.book.select('spotify',1)
        self.host.title.value='Song B';self.host.position=90_000_000
        with patch('music_library.time.monotonic',return_value=100):s.step(-1)
        self.host.seek_to.assert_called_once_with(0)
        with patch('music_library.time.monotonic',return_value=103):s.step(-1)
        drain(lambda:not s.loading)
        self.assertEqual(s.book.current('spotify')['id'],'A');self.host.seek_to.assert_called_once()
    def test_confirmed_rewind_restores_the_normal_restart_behavior(self):
        s=self.service;s.book.replace('spotify',[song('A'),song('B')]);s.book.select('spotify',1)
        self.host.title.value='Song B';self.host.position=90_000_000;s.step(-1)
        self.host.position=0;s.poll();self.host.position=12_000_000;s.step(-1)
        self.assertEqual(self.host.seek_to.call_count,2);self.assertEqual(s.book.indices['spotify'],1)
    def test_failed_native_selection_does_not_silently_consume_the_queue(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        s.book.replace('apple-music',[{'uri':'apple:songs:123','title':'Requested song'}]);s.book.select('apple-music',0)
        h.apple_web.state={'id':'456','spatial':{'switchError':{'id':'123','code':'SPATIAL_NETWORK'}}}
        calls=[]
        s.repository.play=lambda item,alive,**options:calls.append((item['id'],options))
        s.poll();self.assertTrue(drain(lambda:not s.loading))
        self.assertEqual(s.book.active,'apple-music')
        self.assertEqual(calls,[('123',{'web_fallback':True,'position':0.})])
        self.assertEqual(s.book.current('apple-music')['id'],'123')

    def test_engine_recovers_mid_track_without_replacing_the_queue(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        tracks=[{'uri':f'apple:songs:{i}','title':f'Track {i}'} for i in (101,102)]
        s.play_all(tracks)
        self.assertTrue(drain(lambda:not s.loading))
        h.apple_web.state={'id':'101','spatial':{'phase':'playing'}}
        h.position=57_000_000;s.poll()
        for phase in ('native','web'):
            h.apple_web.state={'spatial':{'recovery':phase}}
            h.length=0;h.playing=False;s.poll()
            self.assertTrue(s.watch.seen)
        h.length=180_000_000;h.position=58_000_000;h.playing=True
        h.apple_web.state={'id':'101','spatial':{'phase':'idle','recovery':'restored'}}
        s.poll()
        self.assertEqual(self.calls,['101'])
        self.assertEqual(s.book.current(h.source)['id'],'101')
        self.assertEqual(s.book.upcoming(h.source)[0][1]['id'],'102')
        self.assertEqual(s.watch.previous['position'],58.)

    def test_engine_recovery_failure_retries_same_position_only_on_play(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        calls=[]
        s.repository.play=lambda item,alive,**options:calls.append((item['id'],options))
        s.play_all([{'uri':'apple:songs:101','title':'Track 101'}])
        self.assertTrue(drain(lambda:not s.loading))
        h.position=57_000_000;h.playing=False
        h.apple_web.state={'id':'101','spatial':{'recovery':'failed','recoveryToken':1}}
        s.poll()
        self.assertEqual(s.playback_failed_at,57.)
        self.assertTrue(s.resume_interrupted())
        s.poll()
        self.assertIsNone(s.playback_failed_at)
        self.assertTrue(drain(lambda:not s.loading))
        self.assertEqual(calls,[('101',{}),('101',{'position':57.,'web_fallback':False})])

    def test_pending_track_is_inserted_without_replaying_history(self):
        s=self.service;s.add([song('A'),song('B'),song('C')]);s.book.select('spotify',1)
        s.play_now(song('A'));drain(lambda:not s.loading)
        self.assertEqual(s.book.current('spotify')['id'],'A')
        self.assertEqual([i['id'] for _,i in s.book.upcoming('spotify')],['C'])
    def test_search_click_starts_at_selection_and_continues_after_end(self):
        s=self.service;items=[song('A'),song('B'),song('C')]
        s.play_now(items[1],context=items);self.assertTrue(drain(lambda:not s.loading))
        self.assertEqual(self.calls,['B']);self.assertEqual(s.book.current('spotify')['id'],'B')
        self.assertEqual([i['id'] for _,i in s.book.upcoming('spotify')],['C'])
        self.host.title.value='Song B';s.poll()
        self.host.position=180_000_000;self.host.playing=False;s.poll()
        self.assertTrue(drain(lambda:not s.loading));self.assertEqual(self.calls,['B','C'])
    def test_new_search_replaces_automatic_tail_and_keeps_explicit_additions(self):
        s=self.service;first=[song('A'),song('B'),song('C')]
        s.play_now(first[0],context=first);drain(lambda:not s.loading)
        s.add([song('D')]);second=[song('E'),song('F'),song('G')]
        s.play_now(second[1],context=second);drain(lambda:not s.loading)
        self.assertEqual(s.book.current('spotify')['id'],'F')
        self.assertEqual([i['id'] for _,i in s.book.upcoming('spotify')],['D','G'])
        restored=type(s.book)(s.book.path)
        self.assertEqual([i['origin'] for _,i in restored.upcoming('spotify')],['manual','context'])
        self.assertIsNone(restored.active)
    def test_context_capacity_preserves_selection_and_manual_tracks(self):
        s=self.service;s.add([song('M'+str(i)) for i in range(200)])
        items=[song(str(i)) for i in range(250)]
        s.play_now(items[220],context=items)
        self.assertEqual(self.calls,[]);self.assertTrue(s.error)
        self.assertEqual(s.book.queues['spotify'][-1]['id'],'M199')
        s.book.remove('spotify',199)
        s.play_now(items[220],context=items);drain(lambda:not s.loading)
        self.assertEqual(len(s.book.queues['spotify']),200)
        self.assertEqual(s.book.current('spotify')['id'],'220')
        self.assertEqual(len(s.book.upcoming('spotify')),199)
    def test_context_keeps_the_clicked_duplicate_occurrence(self):
        s=self.service;items=[song('A'),song('B'),song('A'),song('C')]
        s.play_now(items[2],context=items);drain(lambda:not s.loading)
        self.assertEqual(s.book.indices['spotify'],2)
        self.assertEqual([i['id'] for _,i in s.book.upcoming('spotify')],['C'])
    def test_youtube_without_duration_advances_from_real_eof(self):
        s=self.service;h=self.host;h.source='youtube';s.source_changed()
        items=[{'uri':'youtube:jNQXAC9IVRw','title':'Live first'}, {'uri':'youtube:mNLJMTRvyj8','title':'Next'}]
        h.play_youtube=MagicMock()
        s.play_now(items[0],context=items)
        h.youtube.current={'id':'jNQXAC9IVRw'};h.length=0;h.playing=True;s.poll()
        h.youtube.eof=True;h.playing=False;s.poll()
        self.assertEqual(h.play_youtube.call_args.args[0]['id'],'mNLJMTRvyj8')
        self.assertEqual(h.play_youtube.call_count,2)
    def test_apple_catalogue_search_uses_catalogue_id_for_continuation(self):
        s=self.service;h=self.host;h.source='apple-music';s.source_changed()
        items=[{'uri':'apple:songs:'+id,'title':'Apple '+id,'artist':'Artist'} for id in ('123','456')]
        s.play_now(items[0],context=items);drain(lambda:not s.loading)
        h.apple_web.state={'id':'i.library','catalogId':'123'}
        h.title.value='Localised title';s.poll()
        self.assertTrue(s.watch.seen)
        h.position=h.length;h.playing=False;s.poll();drain(lambda:not s.loading)
        self.assertEqual(self.calls,['123','456'])
    def test_late_browse_result_cannot_replace_new_source(self):
        entered=threading.Event();release=threading.Event();results=[]
        def load(*args):entered.set();release.wait(1);return {'items':[song()]}
        self.service.repository.load=load
        self.service.load('home',lambda *args:results.append(args));self.assertTrue(entered.wait(1))
        self.host.source='apple-music';self.service.source_changed();release.set()
        drain(lambda:False,.08);self.assertFalse(results)
    def test_failed_play_can_retry_current_item(self):
        s=self.service;s.add([song('A'),song('B')])
        def failed(*_):raise RuntimeError('fixture unavailable')
        s.repository.play=failed;s.start();drain(lambda:not s.loading)
        self.assertIn('fixture unavailable',s.error)
        s.repository.play=lambda item,alive:self.calls.append(item['id'])
        s.start();drain(lambda:not s.loading);self.assertEqual(self.calls,['A'])
    def test_cancelled_queue_does_not_pause_a_new_manual_selection(self):
        entered=threading.Event();release=threading.Event();s=self.service
        s.repository.play=lambda *_:(entered.set(),release.wait(1))
        s.add([song()]);s.start();self.assertTrue(entered.wait(1))
        s.pause=MagicMock();s.stop();release.set()
        self.assertTrue(drain(lambda:s.play_future.done()));drain(lambda:False,.04)
        s.pause.assert_not_called()
    def test_explicit_pause_cancels_late_playback(self):
        entered=threading.Event();release=threading.Event();s=self.service
        s.repository.play=lambda *_:(entered.set(),release.wait(1))
        s.add([song()]);s.start();self.assertTrue(entered.wait(1))
        s.pause=MagicMock();s.stop(pause_pending=True);release.set()
        self.assertTrue(drain(lambda:s.pause.called))
        s.pause.assert_called_once_with('spotify')

if __name__=='__main__':unittest.main()
