"""Offline GTK regression checks; never connect to the real player or audio."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
fixture=tempfile.TemporaryDirectory(prefix='emberbox-gui-')
os.environ['XDG_CONFIG_HOME']=str(Path(fixture.name)/'config')
os.environ['XDG_CACHE_HOME']=str(Path(fixture.name)/'cache')
os.environ['XDG_RUNTIME_DIR'] = str(Path(fixture.name) / 'runtime')
Path(os.environ['XDG_RUNTIME_DIR']).mkdir(mode=0o700)
sys.path.insert(0,str(ROOT/'src'))
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,GLib
import widget


def settle(seconds=.3):
    deadline=time.monotonic()+seconds
    context=GLib.MainContext.default()
    while time.monotonic()<deadline:
        for _ in range(8):
            if not context.pending():break
            context.iteration(False)
        time.sleep(.01)


def wait(predicate,message,limit=4):
    deadline=time.monotonic()+limit
    while not predicate() and time.monotonic()<deadline:settle(.02)
    assert predicate(),message()

class DummySound:
    def __init__(self,changed):
        self.volume=.6;self.muted=False;self.available=False;self.changed=changed
    def refresh(self,_player):self.target=_player
    def set_volume(self,_value):pass
    def toggle_mute(self):pass
    def close(self):pass
    def flush(self):self.flushed=True
widget.SpotifyVolume=DummySound
def image_load(self,image,url,size,radius=8,preserve=False,on_loaded=None,**options):
    image.set_size_request(size,size)
    current=image.get_pixbuf()
    if current:
        from gi.repository import GdkPixbuf
        image.set_from_pixbuf(current.scale_simple(size,size,GdkPixbuf.InterpType.BILINEAR))
widget.Artwork.load=image_load
from sources import Session
class DummyMonitor:
    def __init__(self, connection, changed): self.changed=changed;self.calls=[]
    def poll(self): pass
    def call(self, session, method, args=None, root=False): self.calls.append((session.name,method))
    def close(self): pass
widget.Monitor=DummyMonitor
widget.SpotifyAudioMeter.start=lambda self:None
class DummyAppleWeb:
    native=True
    def __init__(self,changed):
        self.state={};self.enabled=False;self.connected=True;self.pid=12345;self.error='';self.calls=[]
    def set_enabled(self,value):self.enabled=value
    def ensure_started(self):pass
    def poll(self):pass
    def action(self,method,**params):self.calls.append((method,params))
    def request(self,method,**params):
        self.calls.append((method,params));return {'items':[],'tracks':[],'next':None}
    def close(self):pass
widget.AppleWeb=DummyAppleWeb
widget.YandexWeb=DummyAppleWeb
widget.SpotifyWeb=DummyAppleWeb
widget.STATE.parent.mkdir(parents=True,exist_ok=True)
started=time.monotonic();app=widget.Widget()
assert app.appearance.audio_host is app,'Desktop rhythm must bind before fullscreen/settings are opened'
print('Desktop construction before background lamps:',round(time.monotonic()-started,3),'s')
try:
    settle()
    from gi.repository import Gdk
    wait(lambda: app.welcome is not None and app.welcome.get_mapped(),
         lambda: 'The welcome tour did not open on first launch')
    tour = app.welcome
    assert tour.get_mapped() and tour.get_transient_for() is app.window
    assert not app.accounts_visible and not widget.WELCOME_SEEN.exists()
    wait(lambda: tour.mark.filament.get_allocated_width() >= 132,
         lambda: 'The welcome logo did not receive its full allocation')
    tour.next.clicked()
    assert tour.pages.get_visible_child_name() == '1'
    tour.next.clicked()
    assert tour.pages.get_visible_child_name() == '2'
    tour.back.clicked()
    assert tour.pages.get_visible_child_name() == '1'
    tour.next.clicked();tour.next.clicked()
    assert app.welcome is None and not app.welcome_pending and widget.WELCOME_SEEN.is_file()
    app.show_first_welcome()
    assert app.welcome is None
    app.set_always_on_top(True)
    assert app.always_on_top and app.window.get_type_hint()==Gdk.WindowTypeHint.NORMAL
    app.show_settings(app.settings_button);settle(.1)
    assert app.settings.top_switch.get_active()
    app.settings.top_switch.set_active(False)
    assert not app.always_on_top and json.loads(widget.STATE.read_text())['always_on_top'] is False
    app.settings.popover.dismiss()
    app.change_compact()
    app.show_settings(app.compact_settings)
    app.settings.select_section('system')
    settle(.3)
    assert app.settings.tour_button.get_mapped()
    app.settings.tour_button.clicked()
    tour = app.welcome
    assert tour.get_mapped() and tour.index == 0 and app.compact
    assert not app.settings.popover.get_mapped()
    tour.skip.clicked()
    assert app.welcome is None and app.compact
    app.settings.section = 'player'
    app.change_compact()
    app.launch_mark.ignite(112)
    assert app.cover_layers.get_overlay_pass_through(app.launch_mark)
    if app.window.get_settings().get_property('gtk-enable-animations'):
        wait(lambda: 0. < app.launch_mark.filament.get_opacity() < 1. and app.launch_mark.filament.get_mapped(),
             lambda: 'The launch mark never lit up inside the cover')
    wait(lambda: not app.launch_mark.get_visible(), lambda: 'The launch mark stayed over the cover')
    assert not app.launch_mark.tick,'The launch animation kept a frame callback after ending'
    app.accounts_visible=False;app.expanded=False;app.apply_layout();settle(.3)
    app.startup_pending=False
    native=app.spotify_web;native.connected=False;app.update_loading()
    notice=app.loading_notice
    assert notice.get_visible() and notice.busy and notice.spinner.get_property('active')
    geometry=(app.window.get_size(),app.transport.translate_coordinates(app.window,0,0))
    native.connected=True;native.state={'ready':True,'authorized':False};app.update_loading()
    assert notice.get_visible() and not notice.busy and notice.action=='accounts'
    native.state={'ready':True,'authorized':True};app.music.loading=True;app.update_loading();settle(.05)
    assert notice.busy and notice.get_visible()
    after=(app.window.get_size(),app.transport.translate_coordinates(app.window,0,0))
    assert geometry==after,('Loading feedback must not resize the card or shift transport',geometry,after)
    app.music.error='Fixture playback error';app.update_loading()
    assert not notice.busy and notice.action=='track' and not notice.spinner.get_property('active')
    app.music.error=''
    deadline=time.monotonic()+8
    while not app.equalizer.frames_ready and time.monotonic()<deadline:settle(.02)
    assert app.equalizer.frames_ready,'Background lamp preparation did not finish'
    app.update_loading();notice.since=time.monotonic()-31;app.update_loading()
    assert notice.get_visible() and not notice.busy and notice.action=='retry','Slow loading must offer recovery, not spin forever'
    app.change_compact();app.update_loading();settle(.05)
    assert app.compact_notice.get_mapped() and app.compact_notice.busy,'Mini must show the same initial startup'
    assert not notice.get_visible() and not notice.spinner.get_property('active')
    app.change_compact();app.music.loading=False;app.update_loading();settle(.05)
    assert not app.startup_notice_active and not notice.get_visible()
    assert not app.compact_notice.get_visible() and not notice.spinner.get_property('active')
    for state in ({'ready':True,'authorized':True,'spatial':{'phase':'preparing'}},{}):
        native.state=state;app.music.loading=True;app.update_loading()
        assert not notice.get_visible() and not app.compact_notice.get_visible(),'Finished startup must stay quiet during track changes and reconnects'
        assert not notice.spinner.get_property('active') and not app.compact_notice.spinner.get_property('active')
    app.music.loading=False
    native.state={}
    assert app.window.get_size().width==460
    assert app.hide_button.get_visible() and app.close_button.get_visible()
    before=app.youtube.paused
    app.hide_button.clicked();settle()
    assert not app.window.get_visible() and app.youtube.paused==before
    app.show_widget();settle()
    assert app.window.get_visible() and app.window.get_size().width==460
    assert app.settings_button.get_visible()
    app.settings_button.clicked()
    settle()
    assert app.settings.popover.get_visible()
    assert app.settings.hide_button.get_visible() and app.settings.quit_button.get_visible()
    # Seasonal decoration must never alter card geometry or steal controls.
    app.settings.select_section('appearance');settle(.25)
    initial_size=app.window.get_size();app.settings.theme_switch.set_active(True);settle(1.5)
    assert app.appearance.christmas and app.winter_surface.top.get_mapped()
    app.settings.snow_switch.set_active(True)
    # Wait for the requested GTK paint, not a fixed fraction of a second on a
    # shared runner. This deadline is before the first scheduled snow shower.
    deadline=time.monotonic()+1.5
    while not any(cache.surface is not None for cache in app.winter_surface.snow.materials) and time.monotonic()<deadline:
        settle(.02)
    assert app.winter_surface.snow.materials
    assert any(cache.surface is not None for cache in app.winter_surface.snow.materials),'Live widget materials must be cached while snow is enabled'
    assert not any(cache.failed for cache in app.winter_surface.snow.materials)
    assert not app.winter_surface.tick,'Holiday entrance must stop repainting when settled'
    assert app.window.get_size().width==initial_size.width
    assert app.window.get_size().height<=initial_size.height+32
    app.settings.popover.popdown();settle(.2)
    preview=os.environ.get('EMBERBOX_WINTER_PREVIEW')
    if preview:
        from gi.repository import Gdk,GdkPixbuf
        folder=Path(preview);folder.mkdir(parents=True,exist_ok=True)
        original=app.title.get_text(),app.artist.get_text(),app.album.get_text()
        app.title.set_text('The Christmas Room');app.artist.set_text('Ember Sessions');app.album.set_text('Winter Glow · Vol. 01')
        app.cover.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ROOT/'assets/demo-cover.png'),112,112,True))
        def winter_shot(name):
            settle(.3);w,h=app.window.get_size()
            Gdk.pixbuf_get_from_window(app.window.get_window(),0,0,w,h).savev(str(folder/name),'png',[],[])
        winter_shot('winter-widget.png')
        app.change_compact();settle(.65);assert app.window.get_size().width==320
        winter_shot('winter-mini.png')
        app.change_compact();settle(.65);app.settings_button.clicked();app.settings.select_section('appearance');settle(.25)
        winter_shot('winter-settings.png');app.settings.popover.popdown()
        for label,value in zip((app.title,app.artist,app.album),original):label.set_text(value)
    if not preview:
        app.change_compact();settle(.65)
        assert app.window.get_size().width==320 and app.winter_surface.top.get_mapped()
        top_y=app.winter_surface.top.translate_coordinates(app.window,0,0)[1]
        cover_y=app.cover_layers.translate_coordinates(app.window,0,0)[1]
        assert top_y+app.winter_surface.top.get_allocated_height()<=cover_y,'Winter garland must stay above Mini cover controls'
        app.change_compact();settle(.65)
    app.appearance.set_christmas(False);settle(.1)
    assert not app.winter_surface.top.get_visible()
    # Mirror glass is a thin inlay above controls, never a floating ball.
    app.appearance.set_theme('mirrorball');settle(.7)
    mirror=app.winter_surface.mirror
    wait(lambda:mirror.painter is not None,lambda:'Mirror inlay did not prepare')
    assert mirror.area.get_allocated_height()<30 and mirror.area.get_mapped()
    mirror_target=os.environ.get('EMBERBOX_MIRROR_WIDGET_PREVIEW')
    for mini in (False,True):
        if app.compact!=mini:app.change_compact();settle(.65)
        assert app.window.get_size().width==(320 if mini else 460)
        if mirror_target:
            from gi.repository import Gdk
            directory=Path(mirror_target);directory.mkdir(parents=True,exist_ok=True)
            width,height=app.window.get_size()
            Gdk.pixbuf_get_from_window(app.window.get_window(),0,0,width,height).savev(str(directory/('mirrorball-mini.png' if mini else 'mirrorball-widget.png')),'png',[],[])
    app.change_compact();settle(.65);app.appearance.set_theme('classic');settle(.1)
    assert not mirror.tick and not mirror.painter and not mirror.area.get_visible()
    app.settings_button.clicked();settle(.1)
    app.settings.select_section('player');settle(.25)
    app.settings.mode_button.clicked()
    settle(.6)
    assert app.compact and app.compact_settings.get_visible()
    assert app.window.get_size().width==320
    app.music.loading=True;app.update_loading();settle(.05)
    assert not app.compact_notice.get_visible() and not app.compact_notice.spinner.get_property('active'),'Mini must not rearm startup feedback'
    assert app.window.get_size().width==320
    app.music.loading=False;app.update_loading()
    app.compact_settings.clicked()
    settle()
    assert app.settings.popover.get_visible()
    app.settings.select_section('player');settle(.25)
    app.settings.mode_button.clicked()
    settle(.6)
    assert not app.compact
    app.toggle_compact(None)
    settle(.6)
    assert app.window.get_size().width==320
    assert not app.title.get_visible()
    app.toggle_compact(None)
    settle(.6)
    assert app.window.get_size().width==460
    app.toggle_compact(None);settle(.08)
    assert app.layout_transition.active and not app.layout_transition.root.get_mapped()
    app.toggle_compact(None);settle(.6)
    assert not app.compact and not app.layout_transition.active
    assert app.layout_transition.root.get_mapped() and not app.layout_transition.frames
    app.toggle_compact(None);settle(.08)
    app.hide_widget()
    assert not app.layout_transition.active and not app.layout_transition.frames
    app.show_widget();app.toggle_compact(None);settle(.6)
    assert not app.compact and app.window.get_size().width==460
    app.show_accounts()
    assert app.library_stack.get_visible_child() is app.account_panel
    app.accounts.spotify=['fixture-spotify'];app.accounts.spotify_checked=True
    with patch.object(app.accounts,'open_spotify') as open_spotify, patch('accounts.launch') as external:
        app.accounts.connect('spotify')
        open_spotify.assert_not_called()
        assert app.spotify_web.calls[-1]==('show',{})
        assert 'desktop client' in app.accounts.state('spotify')['description']
        external.assert_not_called()
    before=app.source
    app.accounts.connect('apple-music')
    assert app.apple_web.calls[-1]==('show',{})
    app.apple_web.state={'ready':True,'authorized':True}
    app.on_apple_changed()
    assert app.apple_web.calls[-1]==('hide',{}) and not app.accounts.pending['apple-music']
    assert app.source==before  # Signing in never pauses or switches playback.
    app.account_panel.update()
    assert app.account_panel.cards['apple-music']['listen'].get_visible()
    app.account_panel.cards['apple-music']['listen'].clicked()
    assert app.apple_native() and not app.accounts_visible
    spotify=Session('org.mpris.MediaPlayer2.spotify', 'Spotify', 'spotify', 1,
        {'PlaybackStatus':'Playing','CanSeek':True,'Metadata':{'xesam:title':'Spotify track',
        'mpris:trackid':'/org/fixture/spotify','mpris:length':200000000}})
    browser=Session('org.mpris.MediaPlayer2.firefox.instance123', 'Firefox', 'firefox', 2,
        {'PlaybackStatus':'Paused','Metadata':{'xesam:title':'Apple track'}})
    app.select_source('spotify',spotify)
    app.on_sessions([spotify,browser])
    assert app.title.get_text()=='Spotify track'
    assert not app.album_button.get_sensitive()
    spotify.properties['Metadata']['xesam:album']='Original album'
    app.on_sessions([spotify,browser]);assert app.album_button.get_sensitive()
    # The desktop and Mini cover must follow confirmed playback without any
    # extra transport command or shift of neighbouring controls.
    app.expanded=False;app.apply_layout();settle(.4)
    from gi.repository import GdkPixbuf
    art=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,True,8,112,112);art.fill(0x71875aff)
    spotify.properties['Metadata']['mpris:artUrl']='fixture:pause-cover'
    app.on_sessions([spotify,browser]);app.cover.set_from_pixbuf(art);app.sync_cover_pause()
    settle(.2)
    original_size=tuple(app.window.get_size());original_calls=list(app.monitor.calls)
    cover_y=app.cover.translate_coordinates(app.window,0,0)[1]
    assert app.favorite.translate_coordinates(app.window,0,0)[1]>=cover_y+app.cover.get_allocated_height(),'Favourite button must sit below the photograph'
    def pause_state():
        return {'compact':app.compact,'morph':app.layout_transition.active,
                'size':app.cover_pause.size,'depth':app.cover_pause.depth,
                'target':app.cover_pause.target,'tick':app.cover_pause.tick,
                'preparing':app.cover_pause.frame_job is not None}
    spotify.properties['PlaybackStatus']='Paused';app.on_sessions([spotify,browser])
    # The worker owns cold cover preparation. A fixed 200ms delay can observe
    # target=1 before its first drawable frame has reached GTK. Slow sampling
    # may instead observe the already settled endpoint; both are valid here.
    # Dedicated cover_pause_smoke checks intermediate pixels and frame cadence.
    wait(lambda:app.cover_pause.target==1 and app.cover_pause.painter.surface is not None and
         (bool(app.cover_pause.tick) or app.cover_pause.depth==1),
         lambda:('Pause did not present a prepared cover',pause_state()))
    assert tuple(app.window.get_size())==original_size,(original_size,tuple(app.window.get_size()))
    # Both the frame-clock morph and the pause spring can still be in flight
    # after 600ms on a shared/software renderer. Keep checking their real end
    # state, with a hard deadline that still catches a stuck animation.
    app.toggle_compact(None)
    wait(lambda:not app.layout_transition.active and app.cover_pause.size==64 and
         app.cover_pause.depth==1 and not app.cover_pause.tick,
         lambda:('Mini paused cover did not settle',pause_state()))
    app.toggle_compact(None)
    wait(lambda:not app.layout_transition.active and app.cover_pause.size==112 and
         app.cover_pause.depth==1 and not app.cover_pause.tick,
         lambda:('Desktop paused cover did not settle',pause_state()))
    spotify.properties['PlaybackStatus']='Playing';app.on_sessions([spotify,browser])
    wait(lambda:app.cover_pause.target==0 and bool(app.cover_pause.tick),
         lambda:('Resume did not start its cover animation',pause_state()))
    assert app.monitor.calls==original_calls,'Cover animation must not dispatch playback commands'
    assert not app.album_button.get_has_tooltip()
    transport_count=len(app.monitor.calls)
    with patch.object(widget.FullscreenPlayer,'open_album') as album:
        app.album_button.clicked();album.assert_called_once()
    assert len(app.monitor.calls)==transport_count,'The widget album link must not start or pause music'
    app.seek_to(17)
    assert app.monitor.calls[-1]==(spotify.name,'SetPosition')
    spotify.properties['CanSeek']=False
    count=len(app.monitor.calls);app.seek_to(22)
    assert len(app.monitor.calls)==count
    spotify.properties['CanSeek']=True
    with patch.object(app.music.repository,'play') as queued_play:
        app.music.play_all([{'uri':'spotify:track:QUEUEA','title':'Queue A'},
                            {'uri':'spotify:track:QUEUEB','title':'Queue B'}])
        settle(.15)
        transport_count=len(app.monitor.calls)
        app.on_action(None,'next');settle(.15)
        assert [call.args[0]['id'] for call in queued_play.call_args_list]==['QUEUEA','QUEUEB']
        assert len(app.monitor.calls)==transport_count,'Managed Next must use the custom queue'
        app.music.stop()
    with patch('widget.launch_desktop') as launch:
        app.open_spotify_login()
        assert app.monitor.calls[-1]==(spotify.name,'Raise')
        launch.assert_not_called()
    app.monitor.calls.clear()
    app.select_source('apple-music',browser)
    assert app.title.get_text()=='Apple track'
    assert app.monitor.calls==[(spotify.name,'Pause')]
    app.on_action(None,'next')
    assert app.monitor.calls[-1]==(browser.name,'Next')
    app.toggle_compact(None)
    settle(.6)
    assert app.window.get_size().width==320
    assert app.compact_source.get_visible()
    app.show_sources(app.compact_source)
    settle()
    assert app.source_picker.popover.get_visible()
    app.source_picker.popover.popdown()
    app.toggle_compact(None)
    settle(.6)
    app.select_source('spotify',spotify)
    assert app.title.get_text()=='Spotify track'
    assert not app.source_picker.popover.get_visible()
    app.expanded=True;app.apply_layout()
    app.select_source('apple-music',browser)
    assert app.drawer.get_reveal_child()
    assert app.library_stack.get_visible_child() is app.apple_panel
    assert 'library' in app.discovery_name.get_text().lower()
    vk = Session(
        'org.mpris.MediaPlayer2.firefox.instance99', 'Firefox', 'firefox', pid=24680,
        properties={'PlaybackStatus': 'Playing', 'CanGoNext': False, 'CanSeek': True,
                    'Metadata': {'xesam:url': 'https://vk.com/audio',
                                 'xesam:title': 'VK fixture', 'xesam:artist': ['Emberbox Sessions'],
                                 'mpris:length': 120_000_000, 'mpris:trackid': '/vk/current'}})
    app.sessions.append(vk)
    apple_binding = app.browser_binding
    app.select_source('vk-music')
    assert app.title.get_text() == 'VK fixture' and app.playing
    assert app.sound.target.source == 'vk-music' and app.sound.target.pid == 24680
    assert not app.next.get_sensitive() and app.progress_event.get_sensitive()
    assert app.library_stack.get_visible_child_name() == 'vk-music'
    vk_buttons = [button for button in app.library_stack.get_visible_child().get_children()
                  if isinstance(button, Gtk.Button)]
    with patch.object(app.vk_catalog,'browse_collection') as browse, \
            patch.object(app.vk_catalog,'show') as show:
        app.prepare_vk_catalog()
        assert browse.call_count == 1 and browse.call_args.args[0] == 'tracks'
        show.assert_not_called()
    with patch.object(app,'show_vk_collection') as collection, patch.object(app.vk_catalog,'show') as show:
        vk_buttons[0].clicked()
        collection.assert_called_once_with()
        show.assert_not_called()
    with patch.object(app.vk_catalog,'show',return_value=False) as show, patch('widget.launch_desktop') as launch:
        vk_buttons[1].clicked()
        show.assert_called_once_with()
        launch.assert_not_called()
    assert app.compact_source.get_label() == 'VK⌄'
    app.on_action(None, 'toggle')
    assert app.monitor.calls[-1] == (vk.name, 'PlayPause')
    app.select_source('vk-music', vk)
    assert app.vk_binding == vk.binding and app.browser_binding == apple_binding
    from vk_catalog import media_snapshot
    app.vk_catalog._set_session(media_snapshot({'title':'Embedded VK fixture','artist':'Fixture artist',
        'playing':True,'position':18,'duration':120,'canToggle':True,'canNext':True,'canSeek':True}))
    assert app.title.get_text() == 'Embedded VK fixture' and app.position == 18_000_000
    assert app.next.get_sensitive() and app.progress_event.get_sensitive()
    with patch.object(app.vk_catalog,'action') as action:
        app.on_action(None,'next')
        action.assert_called_once_with('Next',None)
    app.vk_catalog._set_session(None)
    assert app.title.get_text() == 'VK fixture'
    with patch.object(app,'show_vk_collection') as collection:
        app.on_action(None, 'open')
        collection.assert_called_once_with()
    app.sessions.remove(vk)
    app.select_source('spotify')
    assert app.drawer.get_reveal_child()
    panel=app.panel
    panel.data={'shelves':[{'title':'Evening','items':[]},{'title':'Morning','items':[]}]}
    panel.render_filters()
    chips=panel.filters.get_children()
    panel.select_shelf(chips[1],1)
    assert panel._active_shelf==1
    assert chips[1].get_active() and not chips[0].get_active()
    panel.select_shelf(chips[0],0)
    assert panel._active_shelf==0
    assert chips[0].get_active() and not chips[1].get_active()
    app.select_source('youtube')
    settle()
    assert app.youtube_native() and app.expanded and not app.compact
    assert app.library_stack.get_visible_child() is app.youtube_panel
    first={'id':'jNQXAC9IVRw','url':'https://www.youtube.com/watch?v=jNQXAC9IVRw',
           'title':'YouTube fixture','channel':'Fixture','duration':19}
    with patch.object(app.youtube,'_ensure_player',return_value=False), patch('widget.launch_desktop') as launch:
        app.youtube_panel.on_results([first],None)
        app.youtube_panel.buttons[0][0].clicked()
        assert app.youtube.current['id']==first['id']
        assert app.title.get_text()=='YouTube fixture'
        launch.assert_not_called()
        app.youtube_panel.entry.set_text('https://youtu.be/jNQXAC9IVRw?t=4')
        app.youtube_panel.submit()
        assert app.youtube.position==4
        launch.assert_not_called()
    app.toggle_compact(None)
    settle(.6)
    assert app.window.get_size().width==320 and app.compact_source.get_label()=='Y⌄'
    app.select_source('spotify')
    assert not app.youtube.enabled and app.youtube.paused
    app.select_source('apple-music')
    settle()
    assert app.apple_native() and app.apple_web.enabled
    assert app.apple_panel.bridge is app.apple_web and app.apple_panel.native
    assert app.library_stack.get_visible_child() is app.apple_panel and app.expanded
    app.apple_web.state={'ready':True,'authorized':True,'title':'Apple fixture','artist':'Fixture artist',
                         'duration':200,'position':20,'playing':True,'canNext':True,'canPrevious':True,
                         'audioQuality':{'codec':'aac','sampleRate':44100,'channels':2,'evidence':'decoder'},
                         'availableFormats':['dolby-atmos','lossless']}
    app.render_apple()
    assert app.title.get_text()=='Apple fixture' and app.playing
    assert app.sound.target.pid==12345 and app.sound.target.source=='apple-music'
    assert app.sound.target.family==''
    settle(.6)  # The source change may still be revealing the full widget.
    assert app.quality.get_mapped() and 'AAC' in app.quality.get_label()
    assert not app.quality.get_has_tooltip()
    app.quality.clicked();settle(.15)
    assert app.quality.popover.get_visible()
    assert app.quality.model['available']==['Dolby Atmos','Lossless']
    assert 'Atmos' not in app.quality.get_label()
    app.quality.popover.popdown()
    app.apple_web.state['playing']=False
    app.render_apple()
    wait(lambda: not app.frame_health.tick, lambda: 'Paused lamps kept their frame callback')
    frames=app.frame_health.frames
    app.frame_health.check();settle()
    assert app.frame_health.frames==frames, 'Watchdog woke intentionally idle lamps'
    app.apple_web.state['playing']=True
    app.render_apple()
    wait(lambda: app.frame_health.frames>frames, lambda: 'Playback did not wake the frame callback')
    # Natural track changes briefly report empty/paused metadata. Cached cover
    # replacement, tint transitions and spectrum updates must keep painting.
    paints=app.frame_health.paints
    cover=widget.GdkPixbuf.Pixbuf.new(widget.GdkPixbuf.Colorspace.RGB,False,8,24,24)
    for index in range(3):
        app.apple_web.state={'ready':True,'authorized':True,'playing':False}
        app.render_apple();settle()
        app.apple_web.state={'ready':True,'authorized':True,'playing':True,
            'title':f'Next fixture {index}','duration':180,'position':1,
            'image':f'fixture:{index}','canNext':True,'canPrevious':True}
        app.render_apple()
        cover.fill((0xd79921ff,0x83a598ff,0xb16286ff)[index])
        app.on_cover_loaded(cover)
        settle()
        assert app.title.get_text()==f'Next fixture {index}' and app.playing
        assert app.frame_health.paints>paints
        paints=app.frame_health.paints
    # A stalled frame callback is repaired by a GLib timer, while fully obscured
    # desktop windows are left asleep. This works without pycairo installed.
    app.frame_health.last_frame=time.monotonic()-3
    app.frame_health.obscured=True
    recovered=app.frame_health.recoveries
    app.frame_health.check()
    assert app.frame_health.recoveries==recovered
    app.frame_health.obscured=False
    app.frame_health.check()
    settle()
    assert app.frame_health.recoveries>=recovered+1
    assert app.frame_health.paints>paints
    assert time.monotonic()-app.frame_health.last_frame<.3
    with patch('widget.launch_desktop') as launch:
        app.on_action(None,'toggle');app.on_action(None,'next')
        assert app.apple_web.calls[-2:]==[('transport',{'action':'toggle'}),('transport',{'action':'next'})]
        app.apple_panel.category='songs'
        song={'id':'i.fixture','kind':'library-songs','title':'Fixture song','artist':'Artist',
              'duration_ms':200000,'uri':'apple:library-songs:i.fixture','image':''}
        app.apple_panel.pages={'songs':{'items':[song],'next':None}}
        app.apple_panel.render_page()
        app.apple_panel.track_buttons[0][0].clicked()
        settle()
        assert ('play',{'kind':'library-songs','id':'i.fixture'}) in app.apple_web.calls
        launch.assert_not_called()
    app.toggle_compact(None);settle(.6)
    assert app.window.get_size().width==320 and app.compact_source.get_label()=='A⌄'
    app.select_source('spotify')
    assert not app.apple_web.enabled
    # API-backed Yandex is connected only after account/status succeeds;
    # unlike the old browser bridge, an empty session is disconnected.
    app.yandex_web.connected=False
    app.accounts.connect('yandex-music')
    assert app.yandex_web.calls[-1]==('show',{})
    assert app.accounts.pending['yandex-music']
    assert app.source=='spotify'
    app.yandex_web.state={'ready':True,'authorized':True,'subscribed':True,'title':'Wave fixture',
        'artist':'Fixture artist','duration':180,'position':2,'playing':True,'canNext':True,'wave':True}
    app.yandex_web.connected=True
    app.on_yandex_changed()
    assert app.yandex_web.calls[-1]==('hide',{})
    assert not app.accounts.pending['yandex-music']
    app.accounts.connect('yandex-music')
    assert app.yandex_web.calls[-1]==('show',{})
    assert not app.accounts.pending['yandex-music'],'Reopening a connected account must not start another sign-in'
    app.select_source('yandex-music');settle()
    assert app.native_web() is app.yandex_web and app.yandex_web.enabled
    assert not app.apple_web.enabled and not app.youtube.enabled
    assert app.title.get_text()=='Wave fixture' and app.playing
    assert app.sound.target.source=='yandex-music' and app.sound.target.pid==12345
    app.on_action(None,'next');app.seek_to(42)
    assert app.yandex_web.calls[-2:]==[('transport',{'action':'next'}),('seek',{'position':42})]
    app.show_yandex();settle()
    assert app.library_stack.get_visible_child() is app.yandex_panel
    app.yandex_panel.wave_button.clicked();settle()
    assert ('wave',{}) in app.yandex_web.calls
    app.yandex_panel.entry.set_text('Fixture');app.yandex_panel.search();settle()
    assert ('search',{'term':'Fixture'}) in app.yandex_web.calls
    result={'id':'123','uri':'yandex:track:123','title':'Fixture','artist':'Artist','image':''}
    app.yandex_panel.render([result,dict(result,id='456',uri='yandex:track:456',title='Next fixture')])
    original_request=app.yandex_web.request
    def queue_request(method,**params):
        if method=='search':
            app.yandex_web.calls.append((method,params));return {'items':[result]}
        return original_request(method,**params)
    with patch.object(app.yandex_web,'request',side_effect=queue_request):
        app.yandex_panel.track_buttons[0].clicked();settle()
    assert ('play',{'id':'123'}) in app.yandex_web.calls
    assert app.music.book.current('yandex-music')['id']=='123'
    assert [v['id'] for _,v in app.music.book.upcoming('yandex-music')]==['456']
    # Personal picks and owned playlists now have separate return destinations.
    for category in ('personal','collection'):
        app.yandex_panel.browse(category);settle()
        app.yandex_panel.render([{'id':'99:1000','kind':'playlist','title':'Evening','image':''}])
        app.yandex_panel.track_buttons[0].clicked();settle()
        assert ('tracks',{'id':'99:1000'}) in app.yandex_web.calls
        assert app.yandex_panel.back.get_visible()
        app.yandex_panel.back.clicked();settle()
        assert app.yandex_panel.category==category and not app.yandex_panel.back.get_visible()
    app.toggle_compact(None);settle(.6)
    assert app.window.get_size().width==320 and app.compact_source.get_label()=='Я⌄'
    app.toggle_compact(None);settle(.6)
    app.select_source('apple-music')
    assert not app.yandex_web.enabled and app.apple_web.enabled
    app.source='apple-music';app.browser_binding='firefox';app.compact=True
    prepared=app.fullscreen
    assert prepared is not None,'Prepare the fullscreen scene before the first click'
    prepared.open()
    wait(lambda: not prepared.reveal.active, lambda: 'Fullscreen entrance never finished')
    podcasts = prepared.podcasts
    show = {'id':'42','kind':'show','title':'Example show','feed':'https://example.org/feed',
            'language':'en','categories':['history']}
    episode = {'id':'43','kind':'episode','title':'Example episode','url':'https://example.org/episode.mp3',
               'description':'Episode notes.\n\nSecond paragraph.'}
    with (patch('podcast_view.showcase', return_value=[]),
          patch.object(podcasts.discovery, 'browse', return_value=[show]),
          patch.object(podcasts.discovery, 'search', return_value=[show]) as search,
          patch.object(podcasts.catalogue, 'open_show', return_value=(dict(show,description='Show notes.'),[episode])) as load):
        prepared.show_page('podcasts', force=True)
        wait(lambda: podcasts.results == [show],
             lambda: 'The podcast wall did not load')
        assert podcasts.wall.get_mapped() and podcasts.wall.get_children()
        podcasts.language_menu.set_active_id('en')
        podcasts.categories['history'].clicked()
        podcasts.entry.set_text('Example')
        podcasts.entry.emit('activate')
        wait(lambda: podcasts.results == [show],
             lambda: ('Podcast search returned no show', search.call_args_list, podcasts.note.get_text()))
        search.assert_called_once_with('apple-podcasts', 'Example', 'en', 'history')
        podcasts.wall.get_children()[0].get_child().clicked()
        wait(lambda: podcasts.results == [episode], lambda: 'Opening a show returned no episodes')
        with patch.object(app, 'play_podcast') as play:
            podcasts.show_info.clicked();settle()
            assert podcasts.reader and podcasts.reader.get_mapped()
            podcasts.reader.popdown();settle(.3)
            listen, read = podcasts.list.get_children()[0].get_children()
            read.clicked();settle()
            assert podcasts.reader and podcasts.reader.get_mapped()
            play.assert_not_called()
            podcasts.reader.popdown();settle(.3)
            listen.clicked()
            play.assert_called_once_with('apple-podcasts', episode, [episode])
        load.assert_called_once_with('apple-podcasts', show)
        podcasts.entry.set_text('')
        podcasts.discovery.browse.return_value = [show, dict(show, id='44', title='Another show')]
        podcasts.back_to_shows()
        wait(lambda: len(podcasts.news)==2 if getattr(podcasts, 'news', None) else False,
             lambda: 'Missing featured episodes')
        assert podcasts.front.get_mapped()
        with patch.object(app, 'play_podcast') as play:
            podcasts.quick[0].clicked()
            assert play.call_args.args[1]['id'] == episode['id']
            podcasts.rows.get_children()[0].get_children()[0].clicked()
            assert play.call_count == 2
    with patch('podcast_view.showcase', return_value=[]):
        podcasts.providers['spotify'].clicked()
    assert podcasts.provider == 'spotify' and podcasts.sign_in.get_visible()
    assert prepared.pages.get_visible_child_name()=='podcasts'
    prepared.show_settings()
    app.settings.select_section('system')
    app.settings.tour_button.clicked()
    assert app.welcome.get_transient_for() is prepared.window
    prepared.hide()
    assert app.welcome is None
    with patch.object(prepared,'open') as opening:
        app.fullscreen_button.clicked();app.show_settings(app.settings_button)
        app.settings.fullscreen_button.clicked()
        assert opening.call_count==2,'Both entry points reuse the prepared scene'
    prepared.close();app.fullscreen=None
    with patch('widget.FullscreenPlayer') as stage:
        app.fullscreen_button.clicked();app.show_settings(app.settings_button)
        app.settings.fullscreen_button.clicked()
        assert stage.call_count==1 and stage.return_value.open.call_count==2
        app.fullscreen=None
    app.show_settings(app.settings_button)
    app.settings.select_section('system');settle(.25)
    with patch('widget.widget_restart.service_restart',return_value=True) as restart:
        app.settings.restart_button.clicked()
        assert restart.call_count==1
        assert app.sound.flushed
        app.restart_widget()
        assert restart.call_count==1
    saved=json.loads(widget.STATE.read_text())
    assert saved['source']=='apple-music' and saved['apple_browser']=='firefox' and saved['compact']
    print('PASS settings, restart retention, Apple transitions, Yandex My Wave routing and compact source switching')
finally:
    # Gtk.main() is not entered by this synchronous harness.
    app.frame_health.close()
    app.cover_pause.close()
    app.music.close()
    app.appearance.close()
    app.yandex_panel.close();app.yandex_web.close()
    app.accounts.close();app.mpris.close()
    app.youtube_panel.close();app.youtube.close();app.apple.close();app.apple_web.close();app.monitor.close();app.meter.stop();app.sound.close()
    app.artwork.pool.shutdown(wait=False,cancel_futures=True)

