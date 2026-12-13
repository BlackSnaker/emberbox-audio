"""Offline DJ room: real keyboard events, asynchronous selection and cancellation."""
import os,threading,time
from pathlib import Path
from unittest.mock import patch
import fullscreen_smoke as f
import fullscreen
from source_picker import text
from dj_intent import local_intent
import json
from gi.repository import Gdk,Gtk
from widget_settings import SettingsMenu

tracks=[{'uri':'spotify:track:'+str(i),'id':str(i),'title':name,'artist':'Ember Sessions '+str(i),
         'image':'fixture:cover','duration_ms':180000,'_personal':True,'genres':['ambient']}
        for i,name in enumerate(('Amber Air','Evening Orbit','Quiet Voltage','Warm Horizons','Still Here','After the Rain','A New Room','Soft Signal'))]
entered,release=threading.Event(),threading.Event();plays=[];slow=[False]
def collect(source,intent,affinity,alive=lambda:True,progress=lambda *_:None):
    entered.set();progress('personal')
    if slow[0]:release.wait(2)
    return tracks,[],[]
def wait(predicate,seconds=4):
    until=time.monotonic()+seconds
    while not predicate() and time.monotonic()<until:f.settle(.03)
    assert predicate(),'DJ did not finish';f.settle(.08)
def fits(stage,widgets):
    width,height=stage.window.get_allocated_width(),stage.window.get_allocated_height()
    for widget in widgets:
        assert widget.get_mapped(),type(widget).__name__
        x,y=widget.translate_coordinates(stage.window,0,0);a=widget.get_allocation()
        assert x>=0 and y>=0 and x+a.width<=width+2 and y+a.height<=height+2,(type(widget).__name__,(x,y,a.width,a.height),(width,height))
def shot(stage,name):
    target=os.environ.get('EMBERBOX_DJ_PREVIEW')
    if target:
        f.settle(.2);p=Path(target);p.mkdir(parents=True,exist_ok=True)
        width,height=stage.window.get_allocated_width(),stage.window.get_allocated_height();Gdk.pixbuf_get_from_window(stage.window.get_window(),0,0,width,height).savev(str(p/(name+'.png')),'png',[],[])

host=f.FixtureHost()
with patch('urllib.request.urlopen',side_effect=AssertionError('Unexpected network')),patch.object(fullscreen,'LyricsClient',f.FixtureLyrics),patch.object(fullscreen.Artwork,'load',f.image_load):
    stage=fullscreen.FullscreenPlayer(host)
    s=stage.dj;v=stage.dj_view;host.fullscreen=stage
    real_collect=s.catalog.collect
    real_interpret=s.brain.interpret
    s.memory.settings['voice']=False;s.probed=True;s.catalog.collect=collect
    s.brain.interpret=lambda prompt,previous,*_args:(local_intent(prompt,previous),'local')
    stage.music.repository.play=lambda item,alive:plays.append(item['uri']) if alive() else None
    try:
        stage.open();f.wait_transition(stage);stage.page_tabs['dj'].clicked();f.settle(.2)
        assert stage.page=='dj'
        with patch.object(s,'ask') as ask:
            for chip,mood in zip(v.presets,('relax','energy','discover')):
                chip.clicked()
                request=local_intent(ask.call_args.args[0])
                assert request.mode=='mix' and request.mood==mood
        wait(lambda:v.signal.frame is not None)
        first_frame=v.signal.frame
        wait(lambda:v.signal.frame is not first_frame)
        settings=v.get_settings()
        motion=settings.get_property('gtk-enable-animations')
        try:
            settings.set_property('gtk-enable-animations',False)
            wait(lambda:not v.signal.rendering)
            frozen=v.signal.frame
            f.settle(.1)
            assert frozen and v.signal.frame is frozen and not v.signal.tick
        finally:
            settings.set_property('gtk-enable-animations',motion)
        wait(lambda:v.signal.frame is not frozen)
        s.option('nickname','Олег')
        assert 'Олег' in v.greeting.get_text()
        assert isinstance(v.entry,Gtk.Entry) and v.entry.get_max_length()==500
        before=list(host.calls);v.entry.grab_focus();v.entry.set_text('Relaxing music')
        f.key(stage.window,'space');f.key(stage.window,'Left');assert host.calls==before,'Keyboard typing triggered transport'
        slow[0]=True;painted=[0];stage.window.get_frame_clock().connect('after-paint',lambda *_:painted.__setitem__(0,painted[0]+1))
        stage.music.add([dict(tracks[0],uri='spotify:track:Manual',title='Manual selection')])
        v.entry.emit('activate');wait(entered.is_set);assert s.busy and v.entry.get_text()=='Relaxing music'
        assert v.wish.get_mapped() and 'Relaxing music' in v.wish.get_text()
        frames=painted[0];f.settle(.2);assert painted[0]>frames,'DJ blocked GTK'
        release.set();slow[0]=False;wait(lambda:not s.busy and len(v.rows)>0);wait(lambda:not stage.music.loading)
        assert plays and s.session and any(i['uri']=='spotify:track:Manual' for _,i in stage.music.book.upcoming('spotify'))
        assert s.prompt=='Relaxing music';shot(stage,'dj-1920')
        # A taste mix is one click and never needs the prompt model.
        favorite=dict(tracks[0],source='spotify')
        stage.music.favorites.items[favorite['uri']]=favorite
        for item in tracks[1:4]:
            s.memory.record('spotify',item,'listen')
        s.memory.record('apple-music',{'uri':'apple:songs:80','title':'Other source','artist':'Private Artist'},'listen')
        stage.profile_button.clicked()
        wait(lambda:stage.page=='profile' and not stage.page_transition.active)
        assert stage.profile.timer and stage.profile_button.get_active()
        profile=stage.profile
        assert profile.pages.get_visible_child_name()=='for-you'
        assert profile.hero_art.light_tick
        wait(lambda:profile.hero_art.photo is not None and profile.avatar.photo is not None)
        assert profile.avatar.get_allocated_width()==profile.avatar.get_allocated_height()
        nickname=s.memory.settings.get('nickname','')
        try:
            account=profile.avatar.get_parent()
            account.set_active(True)
            wait(lambda:profile.nickname_entry.get_mapped())
            assert profile.nickname_entry.get_text()==nickname
            profile.nickname_entry.set_text('  Oleg  ')
            profile.nickname_entry.emit('activate')
            assert s.memory.settings['nickname']=='Oleg'
            assert 'Oleg' in profile.home_title.get_text()
            wait(lambda:not profile.nickname_entry.get_mapped())
            account.set_active(True)
            wait(lambda:profile.nickname_entry.get_mapped())
            assert profile.nickname_entry.get_text()=='Oleg'
            profile.nickname_entry.set_text('   ')
            profile.nickname_entry.emit('activate')
            assert not s.memory.settings['nickname']
            assert 'Oleg' not in profile.home_title.get_text()
        finally:
            s.memory.settings['nickname']=nickname
            profile.refresh()
        mood_button=profile.mood_buttons[0]
        mood=mood_button.get_child().get_child()
        mood_button.set_state_flags(Gtk.StateFlags.PRELIGHT,False)
        wait(lambda:mood.hover>.95 and not mood.light_tick)
        settings=Gtk.Settings.get_default()
        motion=settings.get_property('gtk-enable-animations')
        settings.set_property('gtk-enable-animations',False)
        try:
            assert not profile.hero_art.light_tick and not profile.hero_art.motion and mood.hover==0.
        finally:
            mood_button.unset_state_flags(Gtk.StateFlags.PRELIGHT)
            settings.set_property('gtk-enable-animations',motion)
        wait(lambda:bool(profile.hero_art.light_tick))
        assert len(profile.data['history'])==3, 'Listening history must follow the selected source'
        assert sum(isinstance(row,Gtk.Button) for row in profile.rows['for-you'].get_children())==3
        for key,count in (('favorites',1),('history',3),('artists',4)):
            profile.tabs[key].clicked()
            assert profile.pages.get_visible_child_name()==key
            assert sum(isinstance(row,Gtk.Button) for row in profile.rows[key].get_children())==count
        profile.tabs['favorites'].clicked()
        with patch.object(stage.music.favorites,'play') as play:
            profile.fill()
            profile.rows['favorites'].get_children()[0].clicked()
            play.assert_called_once_with(favorite)
        # A discovery preview never starts playback or edits the queue.
        wait(lambda:not s.discovery_busy)
        queue_before=[item['uri'] for item in stage.music.book.queues['spotify']]
        discovery=dict(tracks[5],uri='spotify:track:Fresh',_dj_related=favorite['artist'])
        s.catalog.collect=lambda *_a,**_k:([discovery],[],[])
        s.prepare_discoveries(refresh=True)
        wait(lambda:not s.discovery_busy)
        assert [item['uri'] for item in s.discoveries]==[discovery['uri']]
        assert [item['uri'] for item in stage.music.book.queues['spotify']]==queue_before
        s.catalog.collect=collect
        with patch('profile_view.album_ref',return_value={'title':'Fixture album','id':'123','kind':'albums'}):
            profile.pin_album()
        assert s.profile_preferences.state('spotify')['pins'][0]['title']=='Fixture album'
        assert len(profile.pin_box.get_children())==1
        profile.tabs['month'].clicked();f.settle(.2)
        month_labels=set(f.labels(profile.month_content))
        assert {'3',text('Listens','Прослушивания'),text('Unique tracks','Разные треки'),
                text('Heard for the first time','Впервые услышал')} <= month_labels
        assert 'Private Artist' not in month_labels
        assert len(profile.month_panels.get_children())==2
        shot(stage,'profile-month')
        profile.tabs['preferences'].clicked();f.settle(.2)
        assert profile.preference_content.get_children()
        profile.tabs['for-you'].clicked();f.settle(.25)
        # Cards keep real playable listening visible while discoveries are loading.
        s.discoveries=[];s.discovery_busy=True;profile.service_changed()
        familiar=profile.discovery_grid.get_children()
        assert familiar and all(isinstance(item,Gtk.Button) for item in familiar)
        with patch.object(stage.music.favorites,'play') as play:
            familiar[0].clicked();assert play.call_count==1
        s.discovery_busy=False
        # Resuming uses the saved source-owned session, not a new random mix.
        s.profile_preferences.update('spotify',resume={'track':favorite,'position':42,'queue':[favorite]})
        profile.update_resume(s.profile_preferences.state('spotify'))
        with patch.object(s,'resume_listening') as resume:
            profile.resume_button.clicked();resume.assert_called_once_with()
        # Another account/source must not keep the previous source's resume artwork.
        original_source=host.source;host.source='apple-music'
        profile.data={};profile.update_resume(s.profile_preferences.state('apple-music'))
        assert not profile.has_bookmark and profile.resume_item=={}
        assert profile.resume_image.get_pixbuf() is None
        host.source=original_source;profile.signature=None;profile.refresh()
        s.discoveries=[discovery];profile.service_changed()
        profile.discovery_refresh.clicked();f.settle(.2)
        assert profile.pages.get_visible_child_name()=='discoveries'
        assert profile.discovery_all.get_children(), 'See all must open playable recommendations'
        with patch.object(stage.music.favorites,'play') as play:
            profile.discovery_all.get_children()[0].clicked();assert play.call_count==1
        profile.tabs['for-you'].clicked();f.settle(.2)
        viewport=profile.scrollers['for-you']
        bottom=viewport.translate_coordinates(stage.window,0,0)[1]+viewport.get_allocated_height()
        for card in profile.discovery_grid.get_children():
            assert card.translate_coordinates(stage.window,0,0)[1]+card.get_allocated_height()<=bottom+1, (stage.window.get_size(),card.translate_coordinates(stage.window,0,0),card.get_allocated_height(),bottom)
        shot(stage,'profile-1920')
        stage.window.unfullscreen();stage.window.resize(1024,600);f.settle(.35)
        fits(stage,[stage.profile_button,stage.profile.mix,stage.play_button])
        shot(stage,'profile-1024')
        stage.window.resize(1920,1080);f.settle(.3)
        taste_calls=[]
        def taste_collect(source,intent,affinity,*_args):
            assert source=='spotify' and intent.mode=='taste'
            assert affinity[favorite['artist'].casefold()]>0
            taste_calls.append(intent)
            discovery=dict(tracks[3],_dj_related=favorite['artist'])
            return [*tracks,discovery],[],[]
        s.catalog.collect=taste_collect
        profile.mix.clicked()
        wait(lambda:stage.page=='daily-mix')
        wait(lambda:not profile.hero_art.get_mapped())
        assert not profile.hero_art.motion and not profile.hero_art.light_tick
        assert profile.hero_art.foreground is None
        stage.show_page('dj',force=True)
        with patch.object(s.brain,'interpret',side_effect=AssertionError('Taste does not need a model')):
            s.play_taste();wait(lambda:not s.busy)
        assert not stage.profile.timer and not stage.profile_button.get_active()
        assert taste_calls and s.intents['spotify'].mode=='taste' and v.title.get_text() in ('Для тебя','Made for you')
        assert not s.prompt and not v.wish.get_visible()
        shot(stage,'dj-for-you')
        assert v.stop_button.get_child().get_mapped()
        with patch.object(s,'play_taste') as refresh:
            v.refresh.clicked()
            refresh.assert_called_once_with('any')
        # A late cache result finishes the SAME wish without asking the user
        # to submit it again or running the interpreter for a second time.
        pending_calls=[]
        def delayed(*_a,**_kw):
            pending_calls.append(1)
            return ([],[],['pending']) if len(pending_calls)==1 else (tracks,[],[])
        s.catalog.collect=delayed
        v.entry.set_text('Relaxing music');v.entry.emit('activate')
        wait(lambda:not s.busy and len(pending_calls)==2)
        assert s.phase=='playing' and s.items
        s.catalog.collect=collect
        # Keyboard and microphone send into the same request pipeline.
        with patch.object(s,'ask') as ask:
            s.voice.transcript('Хочу спокойную музыку');ask.assert_called_once_with('Хочу спокойную музыку')
        with patch('dj_service.ready',return_value=True),patch.object(s.voice,'launch') as launch:
            v.mic.clicked();launch.assert_called_once_with('listen',s.language)
        s.voice.mode='listen';s.voice.phase='listening';s.changed();assert v.mic_caption.get_text() in ('FINISH RECORDING','ЗАКОНЧИТЬ ЗАПИСЬ')
        s.voice.level=1.
        wait(lambda:v.signal.level>.6)
        stage.page_tabs['playing'].clicked();assert not s.voice.mode,'Leaving DJ did not close microphone'
        assert not v.signal.tick,'Leaving DJ must stop its frame clock before the stack crossfade finishes'
        v.signal.mapped();assert not v.signal.tick,'A late GTK map signal must not restart an inactive DJ dial'
        f.settle(.2);assert s.session and not v.signal.tick,'Hidden DJ kept drawing'
        stage.page_tabs['dj'].clicked();v.toggle_settings();f.settle(.3)
        assert v.signal.active and v.signal.tick,'Returning to DJ must restart its visible dial'
        for width,height in ((1024,600),(1280,720),(1920,1080)):
            stage.window.unfullscreen();stage.window.resize(width,height);f.settle(.3)
            assert stage.window.get_size()==(width,height),stage.window.get_size()
            fits(stage,[stage.play_button,stage.knob,stage.page_tabs['dj'],v.entry,v.mic,v.send,v.scroll])
            if width==1024:shot(stage,'dj-1024-settings')
        v.toggle_settings();f.settle(.3)
        menu=SettingsMenu(lambda:None,lambda:None,lambda:None,fullscreen=host.show_accounts)
        with patch.object(stage,'open_dj') as launch:menu.dj();launch.assert_called_once_with()
        # A cancelled late result must not replace the queue or start a new track.
        slow[0]=True;release.clear();entered.clear();count=len(plays)
        v.entry.set_text('Energetic music');v.send.clicked();wait(entered.is_set)
        v.cancel_button.clicked();release.set();f.settle(.35);assert len(plays)==count
        assert not s.busy
        # The reported case: Beatles gets a full artist block and a visible, specific answer.
        beatles=[dict(tracks[0],uri='spotify:track:B'+str(i),id='B'+str(i),artist='The Beatles',
            title='Original Beatles fixture '+str(i),_requested_artist='The Beatles',_requested_artist_id='136975') for i in range(24)]
        s.catalog.collect=lambda *_a,**_kw:(beatles,[],[])
        v.entry.set_text('Beatles');v.entry.emit('activate');wait(lambda:not s.busy and s.intents.get('spotify').mode=='artist')
        assert len(s.items)==14 and all(i['artist']=='The Beatles' for i in s.items)
        assert v.entry.get_text()=='Beatles' and v.wish.get_mapped() and 'Beatles' in v.wish.get_text()
        assert 'The Beatles' in v.reply.get_text() and '14' in v.reply.get_text()
        assert 'The Beatles' in v.understanding.get_text()
        for width,height in ((1024,600),(1920,1080)):
            stage.window.resize(width,height);f.settle(.3)
            fits(stage,[v.wish,v.reply,v.understanding,v.entry,stage.knob])
        shot(stage,'dj-beatles-1920')
        s.refill();wait(lambda:not s.busy)
        tail=[i for _,i in stage.music.book.upcoming('spotify')]
        assert len(tail)>14 and all(i['artist']=='The Beatles' for i in tail[:-1])
        assert tail[-1]['uri']=='spotify:track:Manual','Artist refill lost the user tail'
        # Real interpreter + catalogue + ranking + asynchronous queue changes:
        # a mood after an artist releases artist scope and loads playlist songs.
        queries=[]
        def load(source,category,term='',collection=None,**_kw):
            if category=='search':
                queries.append(term)
                return {'items':[{'id':term,'kind':'playlist','title':term,'uri':'spotify:playlist:Fixture','href':'/playlist/Fixture'}]}
            assert collection
            return {'tracks':[dict(tracks[0],uri='spotify:track:'+collection['id'].replace(' ','')+str(i),
                artist='Session '+str(i),title='Original '+collection['id']+' recording '+str(i)) for i in range(40)]}
        s.catalog.collect=real_collect
        with patch.object(stage.music.repository,'load',side_effect=load),patch.object(s.catalog,'personal',return_value={'tracks':[]}):
            v.entry.set_text('давай что-нибудь повеселее');v.entry.emit('activate')
            wait(lambda:not s.busy and s.intents['spotify'].mood=='happy')
            assert s.intents['spotify'].mode=='mix' and not s.intents['spotify'].artists
            assert len(s.items)==14 and all(i.get('_dj_mood')=='happy' for i in s.items)
            assert queries[-1]=='feel good' and 'повеселее' in v.wish.get_text()
            v.entry.set_text('а теперь поспокойнее');v.send.clicked()
            wait(lambda:not s.busy and s.intents['spotify'].mood=='relax')
            assert queries[-1]=='chill' and len(s.items)==14
            first={i['uri'] for i in s.items}
            v.entry.set_text('ещё');v.send.clicked();wait(lambda:not s.busy and s.prompt=='ещё')
            assert len(s.items)==14 and not first.intersection(i['uri'] for i in s.items)
            assert queries==['feel good','chill'],'Continuation did not reuse the bounded metadata cache'
            # Preserve the exact visible text, but interpret the entire phrase
            # as a mood: the spaced hyphen must not create a literal song query.
            prompt='что - нибудь погрустнее'
            v.entry.set_text(prompt);v.entry.emit('activate')
            wait(lambda:not s.busy and s.intents['spotify'].mood=='melancholy')
            assert s.intents['spotify'].mode=='mix' and not s.intents['spotify'].query
            assert queries[-1]=='sad' and len(s.items)==14
            assert v.entry.get_text()==prompt and prompt in v.wish.get_text()
            assert 'Точный поиск' not in v.understanding.get_text() and 'Exact search' not in v.understanding.get_text()
            assert all(i.get('_dj_mood')=='melancholy' for i in s.items)
        fixture_interpret=s.brain.interpret;s.brain.interpret=real_interpret
        def generation(_url,data,*_args,**_kw):
            payload=json.loads(data['messages'][-1]['content']);wish=payload['wish']
            if 'принтер' in wish:return {'message':{'content':json.dumps({'kind':'clarify','query':'Which music?'})}}
            return {'message':{'content':json.dumps({'kind':'mix','query':'vintage jazz lounge'})}}
        with patch('dj_brain.ready',return_value=False),patch.object(s.brain,'models',return_value=['fixture']),patch.object(s.brain,'generate',side_effect=generation),patch.object(stage.music.repository,'load',side_effect=load),patch.object(s.catalog,'personal',return_value={'tracks':[]}):
            s.memory.settings['ai']=True
            v.entry.set_text('Хочу джаз с ощущением заброшенной обсерватории');v.entry.emit('activate')
            wait(lambda:not s.busy and s.intents['spotify'].search=='vintage jazz lounge')
            assert s.engine=='ai' and len(s.items)==14 and queries[-1]=='vintage jazz lounge'
            assert s.intents['spotify'].caption in v.understanding.get_text()
            v.entry.set_text('А теперь в этом же духе, но чтобы никто не пел');v.send.clicked()
            wait(lambda:not s.busy and s.intents['spotify'].instrumental is True)
            assert queries[-1]=='vintage jazz lounge instrumental'
            current=stage.music.book.current('spotify')['uri'];before_queries=len(queries)
            v.entry.set_text('почини принтер');v.send.clicked();wait(lambda:not s.busy and s.phase=='clarify')
            assert stage.music.book.current('spotify')['uri']==current and len(queries)==before_queries
            assert v.reply.get_text().endswith('?')
        # A miss may be corrected without losing the live queue. Exact requests
        # are finite, even when the previous session was a continuous mix.
        def targeted(source,category,term='',collection=None,**_kw):
            if category=='home':
                return {'items':[{'title':'Jazz','kind':'playlist','uri':'spotify:playlist:'+n,'subtitle':n}
                                 for n in ('Morning','Evening')]}
            if category=='tracks':
                assert collection['subtitle']=='Evening'
                return {'tracks':[dict(tracks[0],uri=f'spotify:track:J{i}',title=f'Jazz {i}') for i in range(43)]}
            assert category=='search'
            return {'items':[dict(tracks[0],title='Jazz (Live)'),dict(tracks[1],title='Jazz')]}
        with patch.object(stage.music.repository,'load',side_effect=targeted):
            v.entry.set_text('Включи мой плейлист Jazz');v.send.clicked();wait(lambda:not s.busy)
            assert s.phase=='clarify' and 'Morning' in v.reply.get_text() and 'Evening' in v.reply.get_text()
            s.changed()
            assert not v.footer.get_visible() and len(v.list.get_children())==2 and v.title.get_text()=='Jazz'
            s.ask('7');assert s.phase=='clarify' and not s.busy
            s.ask('второй');wait(lambda:not s.busy)
            assert s.intents['spotify'].mode=='playlist' and len(s.items)==len(v.rows)==43
            assert v.rows[0][-1]['title']=='Jazz 0' and v.rows[-1][-1]['title']=='Jazz 42'
            s.refill();assert not s.busy
            v.entry.set_text('Нет, я имел в виду песню');v.send.clicked();wait(lambda:not s.busy)
            assert len(s.items)==1 and s.items[0]['title']=='Jazz'
            s.refill();assert not s.busy
            with patch.object(s,'ask') as repeat:
                v.refresh.clicked()
                repeat.assert_called_once_with(s.last_request['spotify'],repeat=s.intents['spotify'])
            old_queue=list(stage.music.book.queues['spotify'])
            s.ask('Поставь мой плейлист Unknown');wait(lambda:not s.busy)
            assert s.phase=='empty' and stage.music.book.queues['spotify']==old_queue
        s.brain.interpret=fixture_interpret
        successful=s.intents['spotify'];s.catalog.collect=lambda *_a,**_kw:([],[],[])
        v.entry.set_text('Unknown recording');v.entry.emit('activate');wait(lambda:not s.busy and s.phase=='empty')
        assert s.intents['spotify']==successful,'Failed lookup poisoned the conversation context'
        s.stop();assert all(i.get('origin')!='dj' for _,i in stage.music.book.upcoming('spotify'))
        assert any(i['uri']=='spotify:track:Manual' for _,i in stage.music.book.upcoming('spotify'))
        assert not v.rows and not v.footer.get_visible() and v.personal_button.get_visible()
        stage.close();assert s.closed and not s.voice.process
        assert not v.signal.tick and v.signal.frame is None
        print('PASS DJ keyboard Enter/button, microphone routing, live GTK, stale requests, preserved queue and responsive settings')
    finally:release.set();stage.close();host.window.destroy()
