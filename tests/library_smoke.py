"""Actual fullscreen collection/search/queue widgets with original offline media."""
import os
from datetime import datetime
from pathlib import Path
import threading
from types import SimpleNamespace
from unittest.mock import patch
import fullscreen_smoke as f
import fullscreen
import listening_library
from source_picker import text
from gi.repository import Gdk,GdkPixbuf,Gtk

tracks=[{'uri':'spotify:track:'+name,'id':name,'title':title,'artist':'Emberbox Sessions',
         'album':'Slow Evenings','image':'fixture:cover','duration_ms':(180+i*14)*1000}
        for i,(name,title) in enumerate([('A','Afterglow'),('B','Amber lines'),('C','Night drive'),('D','Тёплый воздух')])]
albums=[{'uri':'spotify:album:'+str(i),'href':'/album/'+str(i),'kind':'album','title':title,
         'subtitle':'Emberbox Sessions','image':f'fixture:album:{i}'} for i,title in enumerate(
         ['Slow Evenings','In the Warm Light','Quiet Hours','Night Drive','Amber Stories','Afterglow'])]


def album_covers():
    source=(f.ROOT/'assets/demo-cover.svg').read_text()
    colors=('#222e29','#66705a','#ffda84','#c8793e','#25392f','#1b2b24')
    variations=(('#2e241e','#8f5742','#efc78a','#bd692d','#543124','#3c2722'),
                ('#1e222d','#536f81','#bce5e2','#517fc3','#2e424b','#1f3340'),
                ('#2b1b27','#6e4658','#f6a8a8','#bc6e89','#512e48','#362439'),
                ('#211c27','#615c76','#e7d1ff','#8880b0','#443750','#342b44'),
                ('#252c1e','#5f784b','#e3d99c','#a9a65b','#344d32','#28382b'),colors)
    result={}
    for album,palette in zip(albums,variations):
        image=source.replace('AFTERGLOW',album['title'].upper())
        for old,new in zip(colors,palette):image=image.replace(old,new)
        loader=GdkPixbuf.PixbufLoader.new_with_type('svg')
        loader.write(image.encode());loader.close()
        result[album['image']]=loader.get_pixbuf()
    return result


covers=album_covers()


def image_load(loader,image,url,size,radius=8,preserve=False,on_loaded=None,**options):
    if url not in covers:
        return f.image_load(loader,image,url,size,radius,preserve,on_loaded,**options)
    pixels=covers[url].scale_simple(size,size,GdkPixbuf.InterpType.BILINEAR)
    image.set_size_request(size,size);image.set_from_pixbuf(pixels)
    if on_loaded:on_loaded(pixels)


entered,release=threading.Event(),threading.Event();calls=[];plays=[]
album_entered,album_release=threading.Event(),threading.Event()
album_release.set()
block=[False]
failure=set()
def load(source,category,term='',collection=None,offset=0):
    calls.append((source,category,term,collection,offset))
    if block[0]:entered.set();release.wait(2)
    if category in failure:
        error=RuntimeError('Fixture timeout')
        error.code='TIMEOUT'
        raise error
    if category=='whole-album':
        album_entered.set()
        if not album_release.wait(6):
            raise RuntimeError('Blocked album fixture')
        return {'items':tracks}
    if category=='release':
        return {'release':collection,'items':tracks}
    if category=='albums' and not collection:
        return {'items':[dict(album,id=str(i),uri=f'spotify:album:{i}',title=album['title']+f' · {i+1}')
                         for i,album in enumerate(albums*10)]}
    return {'tracks':tracks} if collection else {'items':tracks if category=='search' else albums}


def wait(predicate,seconds=3):
    import time
    until=time.monotonic()+seconds
    while not predicate() and time.monotonic()<until:f.settle(.03)
    assert predicate(),'GUI request never completed'
    f.settle(.2)


def fits(stage,widgets):
    width,height=stage.window.get_size()
    for child in widgets:
        assert child.get_mapped(),type(child).__name__
        x,y=child.translate_coordinates(stage.window,0,0);a=child.get_allocation()
        assert 0<=x and 0<=y and x+a.width<=width+2 and y+a.height<=height+2,(type(child).__name__,(x,y,a.width,a.height),(width,height))


def check_deck_mounting_faces():
    from math import ceil, floor
    from record_decks import NATIVE_MOUNTS, PHILIPS_CAPS
    from record_turntable import STAGE_DENSITY, imported_deck, render_asset

    # Sound Burger's controls live on its clamp, composited over the record.
    # The two other models carry their controls in the opaque cabinet render.
    for deck, mounts in NATIVE_MOUNTS.items():
        imported = imported_deck(deck)
        assert imported is not None, ('Missing imported turntable', deck)
        picture = render_asset('record-deck-portable-clamp.png') if deck == 'portable' else imported[0]
        assert picture is not None and picture.get_has_alpha()
        if deck == 'retro':
            assert 565 <= mounts['volume'][0] < 578 < 596 < mounts['volume'][2] <= 605
            assert 173 <= mounts['volume'][1] < 193 < mounts['volume'][3] <= 205
            assert 565 <= mounts['mute'][0] < 578 < mounts['mute'][2] < 591
            assert 144 <= mounts['mute'][1] < 163 < mounts['mute'][3] <= 175
            handles = render_asset('record-deck-retro-handles.png')
            assert handles is not None and handles.get_has_alpha()
            for left, top, right, bottom in PHILIPS_CAPS:
                cap = handles.new_subpixbuf(left*STAGE_DENSITY, top*STAGE_DENSITY,
                                            (right-left)*STAGE_DENSITY, (bottom-top)*STAGE_DENSITY)
                raw, stride = cap.get_pixels(), cap.get_rowstride()
                alphas = [alpha for row in range(cap.get_height())
                          for alpha in raw[row*stride+3:row*stride+cap.get_width()*4:4]]
                assert min(alphas) == 0 and max(alphas) >= 250, 'Missing separated factory fader cap'
        pixels = picture.get_pixels()
        stride, channels = picture.get_rowstride(), picture.get_n_channels()
        if deck == 'studio':
            for y in range(103*STAGE_DENSITY):
                start = y*stride+channels-1
                assert not any(pixels[start:start+picture.get_width()*channels:channels]), (
                    'Studio must have only the cabinet and lower hinges',y)
        for part, (left, top, right, bottom) in mounts.items():
            x0, y0 = (floor((edge-1)*STAGE_DENSITY) for edge in (left, top))
            x1, y1 = (ceil((edge+1)*STAGE_DENSITY) for edge in (right, bottom))
            assert 0 <= x0 < x1 <= picture.get_width() and 0 <= y0 < y1 <= picture.get_height()
            for y in range(y0, y1):
                start = y*stride+x0*channels+channels-1
                alphas = pixels[start:start+(x1-x0)*channels:channels]
                assert min(alphas) >= 250, (
                    'Control leaves its opaque factory surface', deck, part, (left, top, right, bottom), y)


def check_deck_controls(stage, cue, deck, size):
    assert not cue.hardware.get_mapped(), ('Imported deck shows the generic hardware strip', deck)
    volume = cue.native_dial if deck == 'studio' else cue.fader
    unused = cue.fader if deck == 'studio' else cue.native_dial
    assert not unused.get_mapped()
    if deck != 'studio':
        assert cue.fader.get_orientation() == Gtk.Orientation.VERTICAL and cue.fader.get_inverted()
    controls = {'transport': cue.native_play, 'mute': cue.native_mute, 'volume': volume}
    fits(stage, [cue.native_paint, *controls.values()])
    for part, control in controls.items():
        mount = cue.renderer.native_mounts[part]
        expected = cue.renderer.project_mount(*size, mount)
        x, y = control.translate_coordinates(cue, 0, 0)
        actual = x, y, control.get_allocated_width(), control.get_allocated_height()
        assert actual == expected, ('Control misses its factory mount', deck, size, part, actual, expected)
        if deck == 'portable' and part == 'volume':
            from math import pi
            left,top,right,bottom = mount
            x1,y1,x2,y2 = cue.renderer.deck_bounds(mount)
            assert (x2-x1,y2-y1) == (bottom-top,right-left)
            assert cue.renderer.pose(1.)[3] == pi/2 and actual[3] > actual[2], (
                'The disc and volume rail follow the vertical Sound Burger',actual)


def shot(stage,name):
    target=os.environ.get('EMBERBOX_LIBRARY_PREVIEW')
    if target:
        f.settle(.22)
        path=Path(target);path.mkdir(exist_ok=True,parents=True)
        width,height=stage.window.get_size()
        Gdk.pixbuf_get_from_window(stage.window.get_window(),0,0,width,height).savev(str(path/(name+'.png')),'png',[],[])


def check_spines(stage,shelf):
    wait(lambda:bool(shelf.spines) and all(spine.get_allocated_width()>1 for spine,_item in shelf.spines))
    faces=[]
    fits(stage,[spine for spine,_item in shelf.spines])
    width,height=shelf.canvas.get_allocated_width(),shelf.canvas.get_allocated_height()
    for spine,_item in shelf.spines:
        x,y=spine.translate_coordinates(shelf.canvas,0,0)
        area=spine.get_allocation()
        assert 0<=x and 0<=y and x+area.width<=width and y+area.height<=height,(
            x,y,area.width,area.height,width,height)
        if spine.print.face:faces.append(spine.print.art)
    assert faces and all(pixels is not None for pixels in faces),'Nearby sleeves must show their artwork'


def check_sleeve(stage,shelf):
    request_count,play_count=len(calls),len(plays)
    shelf.preview_key.clicked()
    inspector=shelf.inspector
    canvas=inspector.canvas
    wait(lambda:shelf.inspector_open and canvas.get_mapped())
    fits(stage,[canvas,inspector.front_button,inspector.back_button,inspector.disc_button,inspector.close_button])
    assert canvas.face=='front'
    shot(stage,'shelf-sleeve-front')

    angle=canvas.angle
    x,y=canvas.get_allocated_width()/2,canvas.get_allocated_height()/2
    canvas.drag_begin(None,x,y)
    canvas.drag_update(None,68.,0.)
    assert canvas.angle!=angle,'Dragging must turn the sleeve before release'
    shot(stage,'shelf-sleeve-turning')
    canvas.drag_end(None,68.,0.)
    wait(lambda:canvas.face=='back' and not canvas.tick)

    canvas.grab_focus()
    assert f.key(stage.window,'Right')
    wait(lambda:canvas.face=='front' and not canvas.tick)
    inspector.back_button.grab_focus()
    assert f.key(stage.window,'space')
    wait(lambda:canvas.face=='back' and not canvas.tick)
    shot(stage,'shelf-sleeve-back')
    inspector.front_button.clicked()
    wait(lambda:canvas.face=='front' and not canvas.tick)
    inspector.disc_button.clicked()
    wait(lambda:canvas.disc_position>.95)
    shot(stage,'shelf-sleeve-disc')
    inspector.disc_button.clicked()
    wait(lambda:canvas.disc_position<.05)
    f.key(stage.window,'Escape')
    wait(lambda:not shelf.inspector_open and shelf.preview_key.get_mapped())
    assert stage.page=='room' and stage.window.get_visible()
    assert len(calls)==request_count and len(plays)==play_count,'Inspecting must leave playback and browsing alone'


host=f.FixtureHost()
with patch('urllib.request.urlopen',side_effect=AssertionError('Unexpected network access')),\
     patch.object(fullscreen,'LyricsClient',f.FixtureLyrics),patch.object(fullscreen.Artwork,'load',image_load):
    stage=fullscreen.FullscreenPlayer(host);service=stage.music
    service.repository.load=load;service.repository.play=lambda item,alive:plays.append(item['uri']) if alive() else None
    try:
        stage.open();f.wait_transition(stage)
        assert not calls,'The default cover must not start collection requests'
        # A late reply must not replace the new query or navigate away.
        with patch.object(service,'play_now') as quick_play:
            stage.track_search.clicked()
            block[0]=True
            stage.search_input.set_text('Afterglow')
            wait(entered.is_set)
            stage.search_input.set_text('Night Drive')
            block[0]=False
            release.set()
            wait(lambda:len(stage.search_matches)==4)
            assert calls[-1][2]=='Night Drive' and stage.page=='playing'
            stage.search_results.get_children()[2].get_child().clicked()
            wait(lambda:not stage.search_lens.get_mapped())
            quick_play.assert_called_once_with(tracks[2])
            assert stage.page=='playing'
            stage.track_search.clicked()
            stage.search_input.set_text('Cancelled')
            stage.search_lens.popdown()
            wait(lambda:not stage.search_lens.get_mapped())
            assert not stage.search_matches
            stage.search_input.set_text('')
            entered.clear();release.clear()
        failure.add('home')
        stage.page_tabs['library'].clicked();view=stage.library_view
        wait(lambda:view.active and not view.busy)
        assert not stage.album_shelf.get_mapped() and view.scroll.get_mapped()
        assert not view.connect_button.get_visible()
        shot(stage,'collection-unavailable')
        failure.clear();view.refresh_button.clicked()
        wait(lambda:len(view.album_buttons)==6)
        assert stage.page=='library' and stage.window.get_visible()
        shot(stage,'collection-1920')
        # A slow backend leaves the GTK frame clock and transport responsive.
        block[0]=True;painted=[0]
        stage.window.get_frame_clock().connect('after-paint',lambda *_:painted.__setitem__(0,painted[0]+1))
        view.album_buttons[0][0].clicked();wait(entered.is_set)
        before=painted[0];f.settle(.25)
        assert painted[0]>before,'Album loading blocked GTK'
        release.set();block[0]=False;wait(lambda:len(view.song_buttons)==4)
        assert view.play_all_button.get_mapped() and view.add_all_button.get_mapped()
        stage.window.unfullscreen();stage.window.resize(1024,600);f.settle(.25)
        fits(stage,[view.play_all_button,view.add_all_button,view.entry,stage.knob])
        stage.window.resize(1920,1080);f.settle(.25)
        view.song_buttons[0][1].clicked();view.song_buttons[1][1].clicked();view.song_buttons[2][1].clicked()
        assert len(service.book.upcoming('spotify'))==3 and not plays,'Adding must never autoplay'
        shot(stage,'album-1920')
        stage.page_tabs['queue'].clicked();wait(lambda:stage.page=='queue');queue=stage.queue_view
        assert len(queue.rows)==3
        # Local time changes the heading without rebuilding the queue or touching playback.
        original_rows=list(queue.rows);original_plays=list(plays)
        # Returning to a prepared page must reuse its rows, including after
        # playback-only metadata changes. No expensive widget reconstruction.
        original_songs=tuple(view.song_buttons)
        stage.show_page('library');f.settle(.35)
        assert tuple(view.song_buttons)==original_songs,'Cached library rows were recreated'
        stage.show_page('queue');f.settle(.35)
        assert queue.rows==original_rows,'Reopening queue rebuilt every row'
        old_playing=host.playing;host.playing=not old_playing;queue.render();host.playing=old_playing;queue.render()
        assert queue.rows==original_rows,'Playback state alone must not rebuild queue rows'

        periods=((0,'Late hours, favourite songs.','Ночь — время любимых треков.'),
                 (4,'Late hours, favourite songs.','Ночь — время любимых треков.'),
                 (5,'Let the morning play.','Пусть утро звучит.'),
                 (11,'Let the morning play.','Пусть утро звучит.'),
                 (12,'A soundtrack for your day.','Музыка для твоего дня.'),
                 (17,'A soundtrack for your day.','Музыка для твоего дня.'),
                 (18,'Let the evening continue.','Пусть вечер продолжается.'),
                 (22,'Let the evening continue.','Пусть вечер продолжается.'),
                 (23,'Late hours, favourite songs.','Ночь — время любимых треков.'))
        with patch.object(listening_library,'datetime') as clock:
            for hour,en,ru in periods:
                clock.now.return_value=datetime(2026,10,21,hour)
                queue.render()
                assert queue.title.get_text()==text(en,ru),(hour,queue.title.get_text())
            assert queue.rows==original_rows and plays==original_plays
        queue.render()
        # The lens follows the latest selection without delaying the page.
        assert stage.pages.get_transition_type()==Gtk.StackTransitionType.NONE
        for destination in ('playing','library','queue','library','playing','queue'):
            stage.show_page(destination)
            assert stage.pages.get_visible_child_name()==destination
            assert stage.glass_navigation.current==stage.page_tabs[destination]
            assert stage.pages.get_opacity()==1.
        assert host.calls==[],'Visual navigation must not control playback'
        queue.rows[2][1].clicked()
        assert [i['id'] for _,i in service.book.upcoming('spotify')]==['A','C','B']
        queue.rows[2][3].clicked()
        assert [i['id'] for _,i in service.book.upcoming('spotify')]==['A','C']
        shot(stage,'queue-1920')
        queue.play_button.clicked();wait(lambda:not service.loading)
        assert plays==['spotify:track:A']
        # Search typing must not trigger playback/seek keyboard shortcuts.
        stage.page_tabs['library'].clicked();f.settle(.25);view.entry.set_text('Night Drive');view.entry.grab_focus()
        before=list(host.calls);f.key(stage.window,'space');f.key(stage.window,'Left')
        assert host.calls==before
        view.entry.emit('activate');wait(lambda:len(view.song_buttons)==4 and view.category=='search')
        assert calls[-1][2].strip()=='Night Drive' and stage.window.get_visible()
        # Clicking a search result creates a continuation from that row.
        view.song_buttons[1][0].clicked();wait(lambda:not service.loading)
        assert plays[-1]=='spotify:track:B'
        assert [i['id'] for _,i in service.book.upcoming('spotify')]==['C','D']
        host.title.set_text(tracks[1]['title']);host.artist.set_text(tracks[1]['artist'])
        host.length=tracks[1]['duration_ms']*1000;host.position=12_000_000;host.playing=True
        service.poll();host.position=host.length;host.playing=False;service.poll()
        wait(lambda:not service.loading)
        assert plays[-1]=='spotify:track:C','Search playback stopped after its first song'
        stage.page_tabs['queue'].clicked();f.settle(.2)
        event=Gdk.Event.new(Gdk.EventType.KEY_PRESS);event.keyval=Gdk.KEY_f;event.state=Gdk.ModifierType.CONTROL_MASK
        stage.window.emit('key-press-event',event);f.settle(.25)
        assert stage.page=='library' and isinstance(stage.window.get_focus(),Gtk.Entry)
        shot(stage,'search-1920')
        for width,height in ((1024,600),(1280,720),(1920,1080)):
            stage.window.unfullscreen();stage.window.resize(width,height);f.settle(.3)
            assert stage.window.get_size()==(width,height)
            fits(stage,[view.entry,view.refresh_button,view.scroll,stage.knob,stage.play_button,stage.page_tabs['queue']])
            stage.page_tabs['queue'].clicked();f.settle(.25)
            fits(stage,[queue.play_button,queue.clear_button,queue.scroll,stage.knob,stage.page_tabs['library']])
            if width==1024:shot(stage,'queue-1024')
            stage.page_tabs['library'].clicked();f.settle(.25)
        failure.add('albums');stage.page_tabs['room'].clicked()
        shelf=stage.album_shelf
        wait(lambda:shelf.get_mapped() and not shelf.loading)
        assert shelf.status.get_mapped() and shelf.status_retry.get_mapped()
        assert not shelf.scene.get_mapped() and not shelf.play_key.get_mapped()
        fits(stage,[stage.page_tabs['room'], shelf.status, stage.knob, stage.play_button])
        shot(stage,'shelf-unavailable')
        failure.clear();shelf.status_retry.clicked()
        wait(lambda:bool(shelf.spines) and shelf.get_mapped() and not shelf.loading)
        assert len(shelf.items)==60
        assert shelf.page==0 and shelf.following.get_sensitive() and not shelf.previous.get_sensitive()
        shelf.following.clicked();f.settle(.2)
        assert shelf.page==1 and shelf.previous.get_sensitive()
        assert shelf.current['uri']==shelf.spines[0][1]['uri']==shelf.items[shelf.capacity]['uri']
        shelf.previous.clicked();f.settle(.2)
        assert shelf.page==0 and not shelf.previous.get_sensitive()
        # A separate drawing window here would swallow clicks on the spines.
        assert not shelf.sleeve.get_has_window()
        assert shelf.sleeve.get_parent().get_overlay_pass_through(shelf.sleeve)
        shelf.spines[2][0].clicked();f.settle(.2)
        assert shelf.current['id']=='2'
        assert shelf.sleeve.art is not None
        assert shelf.spines[2][0].get_accessible().get_name()==shelf.current['title']
        assert shelf.spines[2][0].get_style_context().has_class('selected-spine')
        check_spines(stage,shelf)
        wait(lambda: not shelf.sleeve.tick)
        assert shelf.sleeve.amount == 1.
        shot(stage,'shelf-1920')
        check_sleeve(stage,shelf)
        shelf.want.clicked();shelf.filter_key.clicked()
        assert [item['id'] for item in shelf.items]==['2']
        with patch.object(Gtk,'show_uri_on_window') as open_browser:
            shelf.format.set_active_id('CD');shelf.shops['Discogs'].clicked()
            assert 'format=CD' in open_browser.call_args.args[1]
            assert 'Quiet+Hours' in open_browser.call_args.args[1]
        shelf.filter_key.clicked()
        shelf.details_key.clicked()
        wait(lambda:stage.page=='artist' and not stage.artist_view.busy)
        stage.artist_view.back()
        wait(lambda:stage.page=='room' and shelf.get_mapped())
        stage.window.resize(1024,600);f.settle(.3)
        assert stage.window.get_size()==(1024,600)
        fits(stage,[shelf.canvas,shelf.play_key,shelf.details_key,stage.knob])
        check_spines(stage,shelf)
        shot(stage,'shelf-1024')
        shelf.sleeve_key.grab_focus()
        assert f.key(stage.window,'Return')
        inspector=shelf.inspector
        wait(lambda:shelf.inspector_open and inspector.canvas.get_mapped())
        assert stage.window.get_size()==(1024,600)
        fits(stage,[inspector.canvas,inspector.close_button,inspector.front_button,inspector.back_button,
                    inspector.disc_button,stage.console,stage.knob])
        assert inspector.canvas.face=='front'
        shot(stage,'shelf-sleeve-1024')
        settings=stage.window.get_settings()
        animations=settings.get_property('gtk-enable-animations')
        settings.set_property('gtk-enable-animations',False)
        try:
            inspector.back_button.clicked()
            assert inspector.canvas.face=='back' and inspector.canvas.angle==inspector.canvas.target
        finally:
            settings.set_property('gtk-enable-animations',animations)
        inspector.close_button.clicked()
        wait(lambda:not shelf.inspector_open and shelf.play_key.get_mapped())
        assert stage.window.get_focus() is shelf.sleeve_key
        normal_book=service.book
        normal_queue=list(normal_book.upcoming('spotify'))
        old_plays=list(plays)
        failure.add('whole-album')
        shelf.play_key.clicked()
        wait(lambda:shelf.cue.status.get_text()=='Fixture timeout')
        wait(lambda:shelf.cue.landed)
        assert shelf.cue.status.get_text()=='Fixture timeout' and plays==old_plays
        failure.remove('whole-album')
        assert f.key(stage.window,'Escape') and not shelf.cue_open

        # A fast catalogue reply must wait for the cue and can still be cancelled.
        shelf.play_key.grab_focus()
        assert f.key(stage.window,'space')
        wait(lambda:shelf.pending_play is not None)
        assert shelf.cue_open and not shelf.cue.landed and plays==old_plays
        duplicate_requests=len(calls)
        shelf.play_key.clicked()
        assert len(calls)==duplicate_requests
        assert f.key(stage.window,'Escape') and stage.page=='room' and not shelf.cue_open
        assert stage.window.get_focus() is shelf.play_key

        settings.set_property('gtk-enable-animations',False)
        album_entered.clear();album_release.clear()
        try:
            shelf.play_key.clicked()
            wait(album_entered.is_set)
            assert shelf.cue.landed and shelf.cue.progress==1 and not shelf.cue.tick
            assert not service.album_listening
            shelf.cue.back.clicked()
        finally:
            album_release.set()
            settings.set_property('gtk-enable-animations',animations)
        f.settle(.2)
        assert plays==old_plays and not service.album_listening

        album_entered.clear();album_release.clear()
        shelf.sleeve_key.clicked()
        wait(lambda:shelf.inspector_open)
        inspector.play_button.clicked()
        wait(lambda:shelf.cue_open and shelf.cue.progress>.28)
        assert shelf.cue.renderer.arm is not None,'The packaged turntable must use the native tonearm atlas'
        assert not stage.header.get_mapped() and not stage.console.get_mapped()
        fits(stage,[shelf.cue.canvas,shelf.cue.back,shelf.cue.hardware,shelf.cue.lamps,
                    shelf.cue.transport,shelf.cue.mute,shelf.cue.volume])
        for part in (shelf.cue.lamps,shelf.cue.transport,shelf.cue.mute,shelf.cue.volume):
            x,y=part.translate_coordinates(shelf.cue.hardware,0,0)
            assert x>=0 and y>=0 and y+part.get_allocated_height()<=shelf.cue.hardware.get_allocated_height()+1
        assert tuple(shelf.cue.canvas.translate_coordinates(stage.window,0,0))==(0,0)
        assert (shelf.cue.canvas.get_allocated_width(),shelf.cue.canvas.get_allocated_height())==(1024,600)
        assert not shelf.cue.transport.get_sensitive()
        shot(stage,'shelf-turntable-moving-1024')
        wait(lambda:shelf.cue.landed)
        assert album_entered.is_set() and not shelf.cue.tick
        assert shelf.preparing and service.book is normal_book and plays==old_plays
        shot(stage,'shelf-turntable-seated-1024')
        stage.window.resize(1920,1080);f.settle(.3)
        fits(stage,[shelf.cue.canvas,shelf.cue.back,shelf.cue.hardware,shelf.cue.volume])
        shot(stage,'shelf-turntable-seated-1920')
        album_release.set()
        wait(lambda:service.album_listening and not service.loading)
        stage.update()
        assert plays==old_plays+['spotify:track:A']
        assert service.album_title==shelf.current['title']
        assert not stage.album_mode.get_mapped() and shelf.cue.transport.get_sensitive()
        assert not stage.progress.get_sensitive() and not stage.next_button.get_sensitive()
        assert [item['id'] for item in service.book.queues['spotify']]==['A','B','C','D']
        before=list(host.calls)
        stage.request_seek(30);stage.action('next')
        assert host.calls==before and service.book.indices['spotify']==0
        host.title.set_text(tracks[0]['title']);host.artist.set_text(tracks[0]['artist'])
        host.length=tracks[0]['duration_ms']*1000;host.position=2_000_000;host.playing=True
        import time
        host.meter.last_sample=time.monotonic()+2
        stage.update()
        wait(lambda:shelf.cue.playing and shelf.cue.spin>0)
        assert max(shelf.cue.levels)>.2
        shot(stage,'shelf-turntable-playing-1920')
        shelf.cue.transport.clicked()
        assert host.calls[-1]==('spotify','toggle')
        shelf.cue.volume.grab_focus()
        assert f.key(stage.window,'Right') and host.sound.calls[-1][0]=='volume'
        shelf.cue.mute.clicked()
        assert host.sound.calls[-1][0]=='mute'
        host.playing=False;stage.update()
        assert not shelf.cue.playing and not shelf.cue.tick,'Paused music must stop the platter animation'
        needle_paused=shelf.cue.needle
        f.settle(.25)
        assert shelf.cue.needle==needle_paused,'The needle moved while playback was paused'
        from room_showroom import RoomChoices
        shelf.cue_showroom.clicked()
        showroom=shelf.showroom
        wait(lambda:showroom.get_mapped())
        assert showroom.cards['deck']['classic'][0].get_active()
        fits(stage,[showroom.done,*[card for card,_ in showroom.cards['deck'].values()]])
        shot(stage,'vinyl-showroom-decks')
        session=(service.book,host.position,needle_paused,shelf.cue.spin,list(plays),list(host.calls))
        for deck, room in (('studio','velvet'),('portable','blue-hour'),('retro','walnut')):
            showroom.sections.set_visible_child_name('deck')
            showroom.cards['deck'][deck][0].clicked()
            showroom.sections.set_visible_child_name('room')
            showroom.cards['room'][room][0].clicked()
            assert shelf.cue.renderer.deck_id==deck and shelf.cue.renderer.room_id==room
            restored=RoomChoices(shelf.room_choices.path)
            assert (restored.deck,restored.room)==(deck,room)
            assert session==(service.book,host.position,shelf.cue.needle,shelf.cue.spin,list(plays),list(host.calls))
        showroom.cards['room']['velvet'][0].clicked()
        f.settle(.25)
        shot(stage,'vinyl-showroom-interiors')
        assert f.key(stage.window,'Escape') and not showroom.get_visible() and shelf.cue_open
        assert stage.window.get_focus() is shelf.cue_showroom
        f.settle(.12)
        cue = shelf.cue
        check_deck_controls(stage, cue, 'retro', stage.window.get_size())
        check_deck_mounting_faces()
        for size in ((1024, 600), (1920, 1080)):
            stage.window.resize(*size)
            wait(lambda: stage.window.get_size() == size)
            for deck in ('studio', 'portable', 'retro'):
                cue.apply_appearance(deck, 'velvet')
                f.settle(.12)
                check_deck_controls(stage, cue, deck, size)
        assert (cue.renderer.deck_id, cue.renderer.room_id) == ('retro', 'velvet')
        assert session==(service.book,host.position,cue.needle,cue.spin,list(plays),list(host.calls))
        previous_volume = host.sound.volume
        previous_fader = cue.fader.get_value()
        adjustment = cue.fader.get_adjustment()
        target = .27 if previous_volume > .5 else .73
        cue.fader.set_value(adjustment.get_lower()+target*(adjustment.get_upper()-adjustment.get_lower()))
        assert host.sound.calls[-1][0] == 'volume' and abs(host.sound.volume-target) < .02
        cue.fader.set_value(previous_fader)
        assert abs(host.sound.volume-previous_volume) < .02
        shot(stage,'vinyl-philips-velvet')
        assert f.key(stage.window,'Escape') and not shelf.cue_open
        assert stage.page=='room' and service.album_listening
        wait(lambda:stage.console.get_mapped() and shelf.play_key.get_mapped())
        assert stage.album_mode.get_mapped() and stage.return_to_room.get_mapped()
        room_state=(len(calls),list(plays),list(host.calls),host.position,service.book)
        stage.return_to_room.clicked()
        assert shelf.cue_open and shelf.cue.landed and not shelf.cue.playing
        assert room_state==(len(calls),list(plays),list(host.calls),host.position,service.book)
        album_seconds=sum(item['duration_ms'] for item in tracks)/1000
        assert abs(shelf.cue.needle-2/album_seconds)<.001,'A resumed room must open on the correct groove'
        assert f.key(stage.window,'Escape')
        stage.show_page('queue',force=True)
        host.playing=True;host.position=12_000_000;stage.update()
        stage.return_to_room.clicked()
        wait(lambda:shelf.cue_open and shelf.cue.playing)
        assert stage.page=='room' and host.position==12_000_000 and plays==room_state[1]
        service.step(1,automatic=True)
        wait(lambda:not service.loading)
        host.title.set_text(tracks[1]['title']);host.artist.set_text(tracks[1]['artist'])
        host.length=tracks[1]['duration_ms']*1000;host.position=21_000_000
        stage.update()
        expected=(tracks[0]['duration_ms']/1000+21)/album_seconds
        wait(lambda:abs(shelf.cue.needle-expected)<.003)
        assert shelf.cue.needle>.2,'The next track must carry forward elapsed album time'
        shot(stage,'shelf-turntable-needle-progress-1920')
        assert f.key(stage.window,'Escape')
        stage.hide()
        assert not shelf.cue_open and not shelf.cue.tick
        assert service.book.active=='spotify','Leaving fullscreen must preserve queue playback'
        service.exit_album()
        assert service.book is normal_book and normal_book.upcoming('spotify')==normal_queue
        assert not shelf.can_return()
        stage.open();f.wait_transition(stage)
        stage.show_page('library',force=True);view.select('albums')
        wait(lambda:bool(view.album_buttons) and not view.busy)
        assert not shelf.get_mapped()
        view.album_buttons[0][0].clicked()
        wait(lambda:stage.page=='artist' and stage.artist_view.release_tracks is not None)
        ordinary_plays=len(plays)
        stage.artist_view.play_all_button.clicked()
        wait(lambda:len(plays)>ordinary_plays and not service.loading)
        stage.update()
        assert not service.album_listening and service.book is normal_book and not shelf.cue_open
        assert stage.progress.get_sensitive() and stage.next_button.get_sensitive()
        stage.request_seek(42);stage.action('next');stage.action('previous')
        assert host.calls[-3:]==[('spotify','seek',42),('spotify','next'),('spotify','previous')]
        # Both entry points share a daily playlist without opening transport.
        stage.dj.memory.record('spotify',dict(tracks[0],genres=['jazz']),'listen')
        mix_tracks=[dict(tracks[0],uri=f'spotify:track:Mix{i}',title=f'Mix {i}',
                         artist=f'New artist {i}',genres=['swing']) for i in range(24)]
        recent_plays=len(plays)
        with patch.object(stage.dj.catalog,'collect',return_value=(mix_tracks,[],[])) as collect:
            stage.show_page('library',force=True)
            view.select('home')
            wait(lambda:view.daily_mix_button is not None and not view.busy)
            before=[item for _,item in view.album_buttons]
            for index in (1,0):
                view.picks_modes.get_children()[index].clicked()
                f.settle(.12)
                assert view.picks_list==bool(index)
                assert [item for _,item in view.album_buttons]==before
            daily_card=view.daily_mix_button
            assert view.content.get_children()[0].get_child() is daily_card
            assert daily_card.get_mapped() and text('For you','Для тебя') in list(f.labels(daily_card))
            daily_card.clicked()
            daily=stage.daily_mix
            wait(lambda:stage.page=='daily-mix' and daily.mix.status=='ready')
            initial={row.item['uri'] for row in daily.table.rows}
            assert len(initial)==18 and len(plays)==recent_plays
            assert daily.art.clock
            shot(stage,'daily-mix')
            daily.refresh.clicked()
            wait(lambda:daily.mix.status=='ready' and len(daily.table.rows)==6)
            refreshed={row.item['uri'] for row in daily.table.rows}
            assert not initial.intersection(refreshed) and len(plays)==recent_plays
            stage.show_page('profile',force=True)
            assert not daily.art.clock
            settings=Gtk.Settings.get_default()
            animations=settings.get_property('gtk-enable-animations')
            settings.set_property('gtk-enable-animations',False)
            try:
                stage.profile.mix.clicked()
                wait(lambda:stage.page=='daily-mix' and daily.mix.status=='ready')
                assert not daily.art.clock and daily.art.progress==1.
            finally:
                settings.set_property('gtk-enable-animations',animations)
            assert {row.item['uri'] for row in daily.table.rows}==refreshed
            daily.table.rows[0].play_button.clicked()
            wait(lambda:len(plays)>recent_plays and not service.loading)
            assert plays[-1] in refreshed
            assert collect.call_count>=2
        playlist=dict(title='Afterglow',description='',items=[
            dict(title='Touch',artist='Daft Punk',uri='apple:songs:123')])
        host.apple_web.state['authorized']=True
        stage.open_playlist_transfer(playlist,'library')
        transfer=stage.transfer_view
        wait(lambda:transfer.get_mapped())
        assert stage.page_tabs['library'].get_active() and transfer.save.get_sensitive()
        transfer.save.clicked()
        assert stage.smart_import.store.playlists[-1]['title']=='Afterglow'
        assert not transfer.save.get_sensitive()
        apple_card,_,check=transfer.checks['apple-music']
        apple_card.set_active(True)
        assert check.get_visible() and transfer.submit.get_sensitive()
        transfer.show_share('spotify')
        assert transfer.share_options.get_reveal_child()
        receipt={'id':'1234567890abcd','owner_key':'a'*48}
        with patch('playlist_transfer_view.publish_playlist',return_value=receipt):
            transfer.publish.clicked()
            wait(lambda:not transfer.pending and bool(transfer.receipt))
        assert transfer.open_link.get_visible()
        assert Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()=='https://lenuma.ru/ember/?p=1234567890abcd'
        assert stage.smart_import.store.playlists[-1]['published']==receipt
        f.key(stage.window,'Escape')
        wait(lambda:stage.page=='library' and stage.window.get_visible())
        vk_album={'id':'1:1','kind':'album','title':'VK album','image':''}
        vk_playlist={'id':'1:2','kind':'playlist','title':'VK playlist','image':''}
        vk_song={'id':'2:1','kind':'song','title':'VK recording','artist':'Fixture','image':''}
        vk_items=[vk_album,vk_playlist];vk_actions=[];vk_categories=[]
        def browse_vk(category,done):
            vk_categories.append(category)
            done(list(vk_items))
        def activate_vk(item,done):
            vk_actions.append(item['id'])
            if item['kind']!='song':vk_items[:]=[vk_song]
            done(True)
        host.vk_catalog=SimpleNamespace(scan_collection=lambda done:done(list(vk_items)),
                                        browse_collection=browse_vk,
                                        activate_collection_item=activate_vk,cancel_browse=lambda:None)
        host.source='vk-music'
        stage.show_page('library',force=True)
        assert view.category=='tracks' and vk_categories==['tracks']
        view.select('playlists')
        assert view.tabs['playlists'].get_visible() and [item['id'] for _,item in view.album_buttons]==['1:2']
        view.album_buttons[0][0].clicked()
        assert view.track_table.rows[0].play_button.get_sensitive()
        view.track_table.rows[0].play_button.clicked()
        assert vk_actions==['1:2','2:1']
        stage.close()
        assert service.closed
        print('PASS fullscreen collection, responsive album loading, in-player search, queue edits/playback and source isolation')
    finally:
        release.set();stage.close();host.window.destroy()
