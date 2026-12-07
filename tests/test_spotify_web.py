"""Spotify native routing must not depend on a desktop client or its profile."""
import sys,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from accounts import Accounts
from music_library import MusicRepository,snapshot,MusicService
from artist_catalog import ArtistRepository,artist_ref,album_ref
from spotify_web import SpotifyClient,SpotifyWeb,prepare
from stream_target import Target,matches

class SpotifyWebTests(unittest.TestCase):
    def host(self):
        player=SimpleNamespace(state={'ready':True,'authorized':True,'id':'TRACK','uri':'spotify:track:TRACK','albumId':'ALBUM','album':'Release','artists':[{'id':'ARTIST','name':'Artist'}]},request=Mock(return_value={'items':[],'tracks':[]}),action=Mock(),connected=True)
        return SimpleNamespace(spotify_mode='native',spotify_web=player,source='spotify',title=SimpleNamespace(get_text=lambda:'Song'),artist=SimpleNamespace(get_text=lambda:'Artist'),album=SimpleNamespace(get_text=lambda:'Release'),length=240000000,position=2000000,playing=False)
    def test_accounts_opens_embedded_login_without_installing_or_launching_spotify(self):
        h=self.host();a=Accounts(None,Mock(),Mock(),Mock(),Mock(),spotify=h.spotify_web)
        try:
            with patch('accounts.spotify_command',return_value=None),patch('accounts.launch') as launch:
                a.connect('spotify');h.spotify_web.action.assert_called_once_with('show');launch.assert_not_called()
                state=a.state('spotify');self.assertTrue(state['ready']);self.assertIn('Spotify',state['button'])
        finally:a.close()
    def test_collections_search_play_and_pause_use_native_transport(self):
        h=self.host();r=MusicRepository(h)
        with patch('music_library.LocalSpotify',side_effect=AssertionError('Desktop client used')):
            r.load('spotify','search',term='Fixture');h.spotify_web.request.assert_called_with('search',term='Fixture')
            r.load('spotify','home',collection={'uri':'spotify:playlist:LIST'},offset=50);h.spotify_web.request.assert_called_with('tracks',uri='spotify:playlist:LIST',offset=50)
            r.play({'source':'spotify','uri':'spotify:track:TRACK'},lambda:True);h.spotify_web.request.assert_called_with('play',uri='spotify:track:TRACK')
            MusicService.pause(SimpleNamespace(host=h),'spotify');h.spotify_web.action.assert_called_with('transport',action='pause')
        self.assertEqual(snapshot(h)['uri'],'spotify:track:TRACK')
    def test_artist_and_album_references_stay_tied_to_native_recording(self):
        h=self.host();self.assertEqual(artist_ref(h)['id'],'ARTIST');self.assertEqual(album_ref(h)['id'],'ALBUM')
        ArtistRepository(h).load('spotify','release',album_ref(h));self.assertEqual(h.spotify_web.request.call_args.args[0],'release')
        self.assertEqual(h.spotify_web.request.call_args.kwargs['id'],'ALBUM')
    def test_shared_components_never_reuse_another_sources_signed_in_profile(self):
        shared={'runtime':'fixture-engine','cdm_module':'fixture-module','profile':'apple-private-profile'}
        with patch('spotify_web.apple_setup.configured',side_effect=[None,shared]),patch('spotify_web.apple_setup.save') as save:
            result=prepare();self.assertNotEqual(result['profile'],shared['profile']);self.assertTrue(result['profile'].endswith('spotify-web-profile'));save.assert_called_once()
    def test_native_stream_does_not_fall_back_to_all_spotify_client_outputs(self):
        target=Target('spotify',123,'','spotify-native')
        props={'application.name':'Spotify','application.process.id':'456'}
        with patch('stream_target.descendant',return_value=False):self.assertFalse(matches(props,target))
        with patch('stream_target.descendant',return_value=True):self.assertTrue(matches(props,target))
    def test_artist_response_replaces_a_decorative_image_with_the_owned_portrait(self):
        player=SpotifyWeb.__new__(SpotifyWeb);player.closed=False;player.ensure_started=Mock()
        player.bridge=SimpleNamespace(connected=True,request=Mock(return_value={'artist':{'id':'ARTIST','name':'Artist','image':'https://cdn.invalid/loading-strip.png'},'sections':[]}))
        with patch('spotify_web.artist_image',return_value='https://i.scdn.co/image/portrait') as photo:
            result=player._request('artist',id='ARTIST')
            self.assertEqual(result['artist']['image'],'https://i.scdn.co/image/portrait')
            self.assertEqual(result['artist']['name'],'Artist')
            photo.assert_called_once_with('ARTIST','https://cdn.invalid/loading-strip.png')
            player._request('status');self.assertEqual(photo.call_count,1)

    def test_shelves_interface_uses_typed_requests_only(self):
        h=self.host();c=SpotifyClient(h.spotify_web);c.home();h.spotify_web.request.assert_called_with('browse',category='home')
        c.play('spotify:track:TRACK');h.spotify_web.request.assert_called_with('play',uri='spotify:track:TRACK')

    def test_slow_catalogue_retries_once_but_playback_does_not(self):
        from spotify_web import BridgeUnavailable
        app=SpotifyWeb.__new__(SpotifyWeb);app.ensure_started=Mock();app.closed=False
        app.bridge=Mock(connected=True)
        app.bridge.request.side_effect=[BridgeUnavailable('NOT_READY'),{'items':[{'id':'ALBUM'}]}]
        with patch('spotify_web.time.sleep'):
            self.assertEqual(app._request('browse',category='albums')['items'][0]['id'],'ALBUM')
        self.assertEqual(app.bridge.request.call_count,2)
        app.bridge.request.reset_mock();app.bridge.request.side_effect=BridgeUnavailable('NOT_READY')
        with self.assertRaises(BridgeUnavailable):app._request('play',uri='spotify:track:TRACK')
        self.assertEqual(app.bridge.request.call_count,1)
        app.bridge.request.reset_mock()
        with patch('spotify_web.time.sleep'),self.assertRaises(BridgeUnavailable):app._request('tracks',uri='spotify:album:ALBUM')
        self.assertEqual(app.bridge.request.call_count,2)

    def test_favourites_adapter_upgrade_restores_the_recording_position_and_pause(self):
        app=SpotifyWeb.__new__(SpotifyWeb);app.closed=False;app.enabled=True;app._start_engine=Mock()
        states=[{'ready':True,'authorized':False,'integrationVersion':7},
                {'ready':True,'authorized':True,'integrationVersion':7}]
        def request(method,**params):
            if method=='status':return states.pop(0)
            self.assertFalse(states,'Playback must wait for the signed-in engine')
            return {}
        app.bridge=Mock(connected=True);app.bridge.request.side_effect=request
        with patch('spotify_web.subprocess.run') as run,patch('spotify_web.time.sleep'):
            app._upgrade_adapter({'uri':'spotify:track:TRACK','authorized':True,'position':42,'playing':False})
        self.assertTrue(run.call_args.args[0][-1].endswith('-spotify.service'))
        app.bridge.request.assert_any_call('play',uri='spotify:track:TRACK')
        app.bridge.request.assert_any_call('seek',position=42)
        app.bridge.request.assert_any_call('transport',action='pause')

if __name__=='__main__':unittest.main()
