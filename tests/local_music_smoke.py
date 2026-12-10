"""Offline GTK integration of the local source; no account or audio output."""
import os
import sys
import tempfile
from threading import Event
import time
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import PropertyMock, patch
ROOT=Path(__file__).resolve().parents[1]
tmp=tempfile.TemporaryDirectory(prefix='ember-local-ui-',ignore_cleanup_errors=True)
os.environ['XDG_CONFIG_HOME']=tmp.name+'/config';os.environ['XDG_CACHE_HOME']=tmp.name+'/cache'
os.environ['XDG_RUNTIME_DIR']=tmp.name+'/runtime';Path(os.environ['XDG_RUNTIME_DIR']).mkdir(mode=0o700)
sys.path.insert(0,str(ROOT/'src'))
import widget
from gi.repository import GLib, Gtk, Gdk
class Sound:
    def __init__(self,changed):self.volume=.7;self.muted=False;self.available=False;self.changed=changed
    def refresh(self,target):self.target=target
    def close(self):pass
    def toggle_mute(self):self.muted=not self.muted
    def set_volume(self,value):self.volume=value
    def flush(self):pass
class Web:
    native=True
    def __init__(self,changed):self.enabled=False;self.state={};self.connected=True;self.pid=999999;self.error=''
    def set_enabled(self,value):self.enabled=value
    def ensure_started(self):pass
    def poll(self):pass
    def request(self,*a,**kw):return {'items':[]}
    def action(self,*a,**kw):pass
    def close(self):pass
class Monitor:
    def __init__(self,*args):pass
    def poll(self):pass
    def call(self,*args,**kwargs):pass
    def close(self):pass
widget.SpotifyVolume=Sound;widget.AppleWeb=widget.SpotifyWeb=widget.YandexWeb=Web;widget.Monitor=Monitor
widget.SpotifyAudioMeter.start=lambda _self:None
widget.WELCOME_SEEN.parent.mkdir(parents=True,exist_ok=True);widget.WELCOME_SEEN.write_text('1')
app=widget.Widget()
def settle(seconds=.3):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        for _ in range(20):
            if GLib.MainContext.default().pending():GLib.MainContext.default().iteration(False)
        time.sleep(.005)
def wait(predicate):
    until=time.monotonic()+6
    while not predicate() and time.monotonic()<until:settle(.03)
    assert predicate()
try:
    app.select_source('local');settle()
    assert app.native_web() is app.local_audio and app.local_audio.enabled
    assert 'LOCAL' in app.source_button.get_label() or 'ЛОКАЛЬ' in app.source_button.get_label()
    folder=Path(tmp.name)/'Album';folder.mkdir()
    for name in ('First.wav','Second.wav'):
        with wave.open(str(folder/name),'wb') as f:
            f.setnchannels(2);f.setsampwidth(2);f.setframerate(48000);f.writeframes(b'\0'*48000*4)
    app.local_panel.import_paths([str(folder)]);wait(lambda:not app.local_panel.busy)
    assert len(app.local_library.items)==2
    item=next(iter(app.local_library.items.values()))
    player=SimpleNamespace(calls=[],mpv_version_tuple=(0,38,0))
    player.command_async=lambda *args:player.calls.append(args)
    player.terminate=lambda:None
    app.local_audio.mpv=player
    app.music.play_now(item,context=list(app.local_library.items.values()));settle()
    app.local_audio._loaded();app.local_audio._on_property('duration',1.);app.render_apple()
    assert app.playing and app.title.get_text()=='First'
    assert app.sound.target.player=='local-native'
    app.music.poll()
    app.local_audio._on_property('eof-reached',True);app.render_apple();app.music.poll();settle()
    assert app.local_audio.current['title']=='Second'
    app.local_audio._loaded();app.render_apple()
    app.on_action(None,'toggle');assert app.local_audio.paused
    app.seek_to(.4);assert any(c[0]=='seek' for c in player.calls)
    app.show_fullscreen();settle()
    stage=app.fullscreen;stage.open_tab('library',stage.library_view.refresh_button);settle()
    view=stage.library_view;wait(lambda:stage.page=='library' and view.active and not view.busy)
    assert view.local_import.get_visible() and view.local_folder.get_visible()
    assert len(view.song_buttons)==2
    assert len(view.track_table.rows[0].action_buttons)==2
    from local_panel import choose_cover
    dialog=choose_cover(app,item,stage.window);settle()
    assert dialog.get_visible()
    dialog_window=dialog.get_window();dw,dh=dialog.get_size()
    cover_preview=Gdk.pixbuf_get_from_window(dialog_window,0,0,dw,dh)
    if cover_preview:cover_preview.savev('/tmp/ember-local-cover-preview.png','png',[],[])
    dialog.response(Gtk.ResponseType.CLOSE)
    app.local_library.set_cover(item['id'],preset='aurora',album=True);app.local_library_changed();settle()
    assert all(v['image'].endswith('aurora.png') for v in app.local_library.items.values())
    app.select_source('youtube');settle();assert not app.local_audio.enabled
    app.select_source('local');app.change_compact();settle();assert app.compact
    app.show_sources(app.compact_source);settle();assert 'local' in app.source_picker.service_buttons
    app.source_picker.popover.destroy()
    app.change_compact();app.show_local_music();settle()
    app.window.resize(620,650);settle()
    gdk=app.window.get_window();w,h=app.window.get_size()
    image=Gdk.pixbuf_get_from_window(gdk,0,0,w,h)
    if image:image.savev('/tmp/ember-local-music-preview.png','png',[],[])
    app.fullscreen.hide()
    # Exercise SoundCloud through its source picker, public metadata and native queue.
    import json
    from soundcloud import search_items
    app.select_source('soundcloud');settle()
    assert app.native_web() is app.soundcloud_audio and not app.local_audio.enabled
    app.show_sources(app.source_button);settle()
    assert 'soundcloud' in app.source_picker.service_buttons
    app.source_picker.popover.destroy()
    tracks=list(search_items(json.dumps({'entries':[
        {'id':'101','title':'Cloud fixture','url':'https://soundcloud.com/fixture/one','duration':1},
        {'id':'102','title':'Next fixture','url':'https://soundcloud.com/fixture/two','duration':1}]})))
    cloud=SimpleNamespace(calls=[],mpv_version='mpv 0.37.0')
    cloud.command_async=lambda *args:cloud.calls.append(args)
    cloud.terminate=lambda:None
    app.soundcloud_audio.mpv=cloud
    app.soundcloud_panel.on_results(tracks,None)
    reveal_cover=Event()
    cover=(ROOT/'assets/demo-cover.png').as_uri()
    def cover_from_track(url):
        return cover if url==tracks[0]['url'] and reveal_cover.wait(5) else ''
    with patch('soundcloud_artist.track_artwork',side_effect=cover_from_track):
        app.soundcloud_panel.buttons[0][0].clicked()
        assert cloud.calls[0] == ('loadfile',tracks[0]['url'],'replace','start=0.0,pause=yes')
        assert 'ytdl_hook-try_ytdl_first=yes' in app.soundcloud_audio.player_options()['script_opts']
        app.soundcloud_audio._loaded();app.render_apple()
        assert app.playing and app.sound.target.player=='soundcloud-native' and not app.art_url
        app.show_fullscreen();wait(lambda:stage.visible and not stage.reveal.active)
        stage.show_page('playing')
        reveal_cover.set()
        wait(lambda:app.art_url==cover and stage.art_key and stage.art_key[0]==cover)
        wait(lambda:stage.cover.get_pixbuf() != stage.artwork.placeholders[stage.art_size] and
             bool(stage.artwork.cached_uri(stage.cover)))
        app.on_action(None,'next');assert app.soundcloud_audio.current['id']=='102' and not app.art_url
    web=app.soundcloud_web
    def enable_web(value):web.enabled=value
    with patch.object(web,'ensure_started'), patch.object(web,'set_enabled',side_effect=enable_web), \
         patch.object(type(web),'connected',new_callable=PropertyMock,return_value=True), \
         patch.object(web,'action') as command, patch('widget.launch_desktop') as launch:
        app.show_accounts();app.account_panel.cards['soundcloud']['connect'].clicked()
        command.assert_called_with('open',url='')
        launch.assert_not_called()
        assert app.source=='soundcloud' and app.soundcloud_site() and app.native_web() is web
        web.state={'ready':True,'authorized':True,'title':'Website track','artist':'SoundCloud artist',
                   'playing':True,'url':tracks[0]['url'],'image':cover,'duration':30}
        app.on_soundcloud_changed();assert app.session is None and app.playing
        assert app.title.get_text()=='Website track' and app.art_url==cover
        app.on_action(None,'toggle');command.assert_called_with('transport',action='toggle')
        app.music.play_now(tracks[1],context=tracks)
        command.assert_called_with('open',url=tracks[1]['url']);assert app.music.book.active is None
        launch.assert_not_called()
        app.select_source('soundcloud');assert app.soundcloud_mode=='native' and app.session is None
        assert app.native_web() is app.soundcloud_audio and not web.enabled
    app.select_source('local')
    assert not app.soundcloud_audio.enabled and cloud.calls[-1]==('set','pause','yes')
    print('PASS SoundCloud source card, results, old mpv compatibility, native transport, late cover in Listen and source isolation')
    print('PASS SoundCloud sign-in, in-app window, web transport and return to native playback')
    print('PASS local import, queue/EOF, transport, full and compact UI, cover editing, stream isolation')
finally:
    app.close_resources();app.window.destroy();tmp.cleanup()
