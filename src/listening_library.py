"""Fullscreen collection and queue pages, rendered from typed music metadata."""
from datetime import datetime
from math import exp, sin, tau
from gi.repository import Gdk,GLib,Gtk,Pango,GdkPixbuf
from source_picker import text
from discovery_panel import clear
from listening_queue import track,LIMIT
from music_library import NAMES,snapshot
from track_list import RecordList,RecordRow,CSS as RECORD_CSS
from flow_editor import FlowEditor,CSS as FLOW_CSS
from flow_plans import playlist_key
from album_shelf import CSS as SHELF_CSS, ShelfDrawing
from cover_pause_paint import gradient,rounded
from album_shelf_data import release_reference

CSS=b'''
.ember-stage button.picks-banner {
  padding: 0; border-radius: 17px; border: 1px solid rgba(239,193,142,.23);
  background-color: #211014; background-image: none; box-shadow: none;
}
.smoked-glass-theme button.picks-banner {
  border-color: rgba(249,194,127,.56); box-shadow: 0 2px 8px rgba(8,10,9,.33);
}
.ember-stage button.picks-banner:hover, .ember-stage button.picks-banner:focus,
.ember-stage button.picks-track:hover, .ember-stage button.picks-track:focus {
  border-color: rgba(253,194,116,.76);
}
.ember-stage .picks-feature-row button.picks-banner {
  border-color: rgba(253,193,140,.57); border-top-color: rgba(255,215,176,.76);
  box-shadow: inset 0 0 0 1px rgba(248,168,111,.18), 0 0 11px rgba(231,112,83,.19), 0 4px 12px rgba(37,13,9,.22);
}
.ember-stage button.picks-create {
  padding: 0; border-radius: 17px; border: 1px solid rgba(255,215,160,.57);
  border-top-color: rgba(255,228,190,.75); border-bottom-color: rgba(241,172,99,.58);
  background-color: #29211b; background-image: none;
  box-shadow: inset 0 0 0 1px rgba(255,218,162,.15), 0 0 12px rgba(229,161,96,.19), 0 4px 14px rgba(31,20,12,.25);
}
.ember-stage .picks-feature-row button.picks-banner:hover, .ember-stage .picks-feature-row button.picks-banner:focus,
.ember-stage button.picks-create:hover, .ember-stage button.picks-create:focus {
  border-color: #f0c083; box-shadow: inset 0 0 0 1px rgba(255,227,180,.30), 0 3px 14px rgba(225,139,62,.20);
}
.smoked-glass-theme.ember-stage button.picks-create,
.smoked-glass-theme.ember-stage .picks-feature-row button.picks-banner {
  border-color: rgba(255,228,193,.87);
}
.picks-create-title { color: #fff1da; font-size: 25px; font-weight: bold; }
.picks-create-action {
  color: #2a1b10; background-color: #f0bc76;
  background-image: linear-gradient(to bottom,#f8d59b,#e2a353);
  border-radius: 17px; font-size: 13px; font-weight: bold; padding: 7px 13px;
  box-shadow: inset 0 1px rgba(255,238,200,.55), 0 2px 6px rgba(34,18,8,.35);
}
.ember-stage button.picks-create:hover .picks-create-action,
.ember-stage button.picks-create:focus .picks-create-action { background-image: linear-gradient(to bottom,#ffe3ad,#ecb46c); }
.library-dense .picks-create-title { font-size: 18px; }
.library-dense .picks-create-action { font-size: 11px; padding: 4px 9px; }
.library-dense .picks-create .picks-subtitle { font-size: 11px; }
.picks-title { color: #fff1d9; font-size: 32px; font-weight: bold; letter-spacing: -.5px; }
.picks-subtitle { color: #f0dfc8; font-size: 14px; }
.picks-divider { background-color: rgba(238,212,190,.30); min-width: 1px; min-height: 28px; }
.picks-section { color: #f1e4ce; font-weight: bold; font-size: 25px; }
.picks-scope { padding: 2px; border-radius: 18px; border: 1px solid rgba(240,219,179,.14);
  background-color: rgba(19,21,21,.29); }
.picks-scope button.stage-tab { background-image: none; }
.ember-stage button.picks-track {
  padding: 12px; border-radius: 18px; border: 1px solid rgba(238,218,184,.17);
  background-color: rgba(23,25,24,.65);
  background-image: linear-gradient(130deg,rgba(251,218,173,.075),rgba(251,218,173,0) 58%);
  box-shadow: inset 0 1px rgba(255,235,202,.055);
  transition: border-color 180ms ease-out, box-shadow 180ms ease-out;
}
.smoked-glass-theme button.picks-track {
  background-color: rgba(19,27,23,.66); border-top-color: rgba(235,211,167,.31);
  box-shadow: inset 0 1px rgba(247,223,181,.10);
}
.ember-stage button.picks-play { padding: 2px 6px; border-color: rgba(238,192,119,.40); font-size: 10px; }
.picks-open { color: #2f2216; background-color: #efc587;
  min-height: 32px; min-width: 32px; border-radius: 16px; font-size: 17px; font-weight: bold; }
.library-dense .picks-title { font-size: 24px; }
.library-dense .picks-section { font-size: 18px; }
.stage-nav { background-color: rgba(13,21,16,.48); border-radius: 21px; padding: 3px; }
.ember-stage button.stage-tab { background-image: none; background-color: transparent; border: none;
  border-radius: 17px; box-shadow: none; padding: 8px 14px; color: #a89984; font-size: 11px; }
.ember-stage button.stage-tab:checked { background-image: linear-gradient(to bottom right,#3a4030,#282d23);
  color: #f5d68c; box-shadow: inset 0 1px rgba(255,241,206,.05); }
.stage-library-title { color: #fbf1c7; font-weight: bold; font-size: 29px; letter-spacing: -.6px; }
.stage-library-note { color: #a89984; font-size: 11px; }
.stage-library-source { color: #d3b976; font-size: 10px; letter-spacing: 1px; }
.ember-stage entry.stage-search { background-image: none; background-color: rgba(10,18,13,.5); color: #ebdbb2;
  border: 1px solid rgba(189,174,147,.11); border-radius: 19px; padding: 10px 16px; font-size: 13px;
  box-shadow: inset 1px 2px 5px rgba(0,0,0,.16); outline-width: 0; }
.ember-stage entry.stage-search:focus { border-color: rgba(215,153,33,.4); }
.stage-library-scroll, .stage-library-scroll viewport, .stage-library-scroll flowbox { background: transparent; border: none; }
.stage-library-scroll flowboxchild { padding: 0; border: none; outline: none; background: transparent; }
.stage-library-scroll scrollbar { background: transparent; }
.stage-library-scroll scrollbar slider { background: rgba(189,174,147,.18); min-width: 4px; border-radius: 4px; }
.ember-stage button.stage-album { background-image: linear-gradient(to bottom right,rgba(48,56,42,.7),rgba(26,34,25,.7));
  border: 1px solid rgba(235,219,178,.035); border-radius: 18px; padding: 12px; box-shadow: none; }
.ember-stage button.stage-album:hover { border-color: rgba(250,189,47,.22); background-color: rgba(250,189,47,.025); }
.stage-card-title { color: #ebdbb2; font-weight: bold; font-size: 15px; }
.stage-card-subtitle { color: #a89984; font-size: 11px; }
.stage-track-row { background-color: rgba(18,26,18,.42); border-radius: 15px; padding: 3px 8px 3px 3px; }
.ember-stage button.stage-song { background: transparent; border: none; border-radius: 12px; padding: 7px 9px; box-shadow: none; }
.ember-stage button.stage-song:hover { background-color: rgba(235,219,178,.035); }
.ember-stage button.stage-add { background-image: linear-gradient(to bottom right,#353d2c,#242c21);
  color: #e2c578; border: none; border-radius: 15px; min-height: 22px; min-width: 24px; padding: 6px 9px; box-shadow: none; font-size: 15px; }
.ember-stage button.stage-add:disabled { color: #646b59; background-color: transparent; background-image: none; }
.ember-stage button.stage-accent { background-image: linear-gradient(to bottom right,#f6cf70,#cf9b37);
  color: #282b21; border: none; border-radius: 17px; padding: 9px 17px; font-size: 12px; font-weight: bold; }
.stage-row-number { color: #bc9855; font-size: 11px; }
.stage-section-label { color: #bbbd9f; font-size: 11px; font-weight: bold; letter-spacing: 1px; }
.stage-queue-current { background-image: linear-gradient(to right,rgba(88,76,40,.4),rgba(36,46,30,.6));
  border: 1px solid rgba(235,219,178,.06); border-radius: 19px; padding: 13px 18px; }
.stage-queue-empty { color: #d5d4b8; font-size: 25px; font-weight: bold; }
.ember-stage .small-screen .stage-library-title { font-size: 23px; }
.ember-stage .library-dense .stage-library-title { font-size: 20px; }
.ember-stage .library-dense button.stage-tab { min-height: 0; padding: 5px 9px; font-size: 10px; }
.ember-stage .library-dense button.stage-quiet { min-height: 16px; padding: 5px 9px; font-size: 10px; }
.ember-stage .library-dense button.stage-accent { min-height: 16px; padding: 6px 11px; font-size: 10px; }
.ember-stage .library-dense entry.stage-search { padding: 6px 12px; }
.library-dense .stage-queue-current { padding: 8px 12px; }
.library-dense .record-header { padding: 6px 12px; }
.library-dense .record-list row.record-row { padding-top: 6px; padding-bottom: 6px; }
'''
CSS+=RECORD_CSS+FLOW_CSS+SHELF_CSS


def label(value,style,width=0):
    item=Gtk.Label(label=str(value));item.set_xalign(0)
    item.get_style_context().add_class(style)
    if width:
        item.set_max_width_chars(width);item.set_width_chars(1)
        item.set_line_wrap(True);item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    return item


def button(value,action,style='stage-quiet',accessible=''):
    item=Gtk.Button(label=value);item.get_style_context().add_class(style)
    item.set_has_tooltip(False);item.connect('clicked',lambda _b:action())
    if accessible:item.get_accessible().set_name(accessible)
    return item


def prime_on_hover(widget,service,item):
    if not hasattr(service,'prime'):return
    widget.connect('enter-notify-event',lambda *_:service.prime(item))
    widget.connect('focus-in-event',lambda *_:service.prime(item))
    widget.connect('leave-notify-event',lambda *_:service.cancel_prime())
    widget.connect('focus-out-event',lambda *_:service.cancel_prime())


def scroll(content):
    item=Gtk.ScrolledWindow();item.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    item.set_overlay_scrolling(True);item.set_min_content_height(0);item.set_propagate_natural_height(False)
    item.get_style_context().add_class('stage-library-scroll');item.add(content)
    return item


def collection(item):
    return item.get('kind') in ('playlist','album','albums','collection','library-playlists','library-albums') or any(
        value in item.get('uri','') for value in (':album:',':albums:',':playlist:',':library-albums:',':library-playlists:'))


def duration(item):
    seconds=int(item.get('duration_ms') or 0)//1000
    return f'{seconds//60}:{seconds%60:02d}' if seconds else ''


def song_count(count):
    ending='композиция' if count%10==1 and count%100!=11 else 'композиции' if count%10 in (2,3,4) and count%100 not in (12,13,14) else 'композиций'
    return text(f'{count} '+('track' if count==1 else 'tracks'),f'{count} {ending}')


def fit_art(image,size,pixels=None):
    if pixels is not None:image._record_original=pixels
    original=getattr(image,'_record_original',None) or image.get_pixbuf()
    if original and (image.get_pixbuf() is not original or original.get_width()!=size):
        image.set_from_pixbuf(original.scale_simple(size,size,GdkPixbuf.InterpType.BILINEAR))
    image.set_size_request(size,size)


def queue_greeting():
    hour=datetime.now().hour
    if 5<=hour<12:return text('Let the morning play.','Пусть утро звучит.')
    if 12<=hour<18:return text('A soundtrack for your day.','Музыка для твоего дня.')
    if 18<=hour<23:return text('Let the evening continue.','Пусть вечер продолжается.')
    return text('Late hours, favourite songs.','Ночь — время любимых треков.')


class PicksLift(Gtk.EventBox):
    """Move a card inside its allocated slot without shifting nearby cards."""
    AMPLITUDE=4

    def __init__(self, content, *controls):
        super().__init__()
        self.set_visible_window(False)
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.add(content)
        self.controls=controls
        self.pointer_inside=False
        self.connect('enter-notify-event',self.crossing,True)
        self.connect('leave-notify-event',self.crossing,False)
        self.lift=0.
        self.target=0.
        self.tick=0
        self.started_at=None
        self.start_lift=0.
        self.settings=self.get_settings()
        self.settings_handler=self.settings.connect('notify::gtk-enable-animations',self.sync)
        for control in controls:
            control.connect('state-flags-changed',self.sync)
        self.connect('map',self.sync)
        self.connect('unmap',self.unmapped)
        self.connect('destroy',self.close)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_get_preferred_width(self):
        return self.get_child().get_preferred_width()

    def do_get_preferred_height(self):
        minimum,natural=self.get_child().get_preferred_height()
        return minimum+self.AMPLITUDE,natural+self.AMPLITUDE

    def do_get_preferred_height_for_width(self,width):
        minimum,natural=self.get_child().get_preferred_height_for_width(width)
        return minimum+self.AMPLITUDE,natural+self.AMPLITUDE

    def do_size_allocate(self,allocation):
        Gtk.EventBox.do_size_allocate(self,allocation)
        self.position_card()

    def position_card(self):
        allocation=self.get_allocation()
        child=self.get_child()
        if child is None or not child.get_visible():
            return
        area=Gdk.Rectangle()
        area.x=allocation.x
        area.y=allocation.y+self.AMPLITUDE-round(self.lift)
        area.width=allocation.width
        area.height=max(1,allocation.height-self.AMPLITUDE)
        child.size_allocate(area)
        self.set_clip(allocation)

    def crossing(self,_widget,event,entered):
        if event.detail!=Gdk.NotifyType.INFERIOR:
            self.pointer_inside=entered
            self.sync()
        return False

    def sync(self,*_):
        if not self.get_mapped() or not self.settings.get_property('gtk-enable-animations'):
            self.stop()
            return
        emphasis=Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.FOCUSED
        highlighted=self.pointer_inside or any(control.get_state_flags() & emphasis for control in self.controls)
        target=self.AMPLITUDE if highlighted else 0
        if target!=self.target:
            self.target=target
            self.start_lift=self.lift
            self.started_at=None
        if not self.tick and self.lift!=self.target:
            self.tick=self.add_tick_callback(self.advance)

    def advance(self,_widget,clock):
        now=clock.get_frame_time()
        if self.started_at is None:
            self.started_at=now
        duration=285_000 if self.target else 325_000
        fraction=min(1.,max(0.,(now-self.started_at)/duration))
        eased=fraction*fraction*(3-2*fraction)
        previous=round(self.lift)
        self.lift=self.start_lift+(self.target-self.start_lift)*eased
        if round(self.lift)!=previous:
            self.position_card()
            self.queue_draw()
        if fraction>=1.:
            self.tick=0
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def stop(self,*_):
        if self.tick:
            self.remove_tick_callback(self.tick)
            self.tick=0
        self.started_at=None
        self.start_lift=self.target=0.
        if self.lift:
            self.lift=0.
            if self.get_mapped():
                self.position_card()
                self.queue_draw()

    def unmapped(self,*_):
        self.pointer_inside=False
        self.stop()

    def close(self,*_):
        self.stop()
        self.settings.disconnect(self.settings_handler)


class LibraryView(Gtk.Box):
    def __init__(self,service,artwork,accounts,open_artist=None,open_album=None, *, open_daily_mix=None, open_smart_import=None, saved_imports=None, transfer_playlist=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=13)
        self.service,self.artwork,self.accounts=service,artwork,accounts
        self.open_artist,self.open_album=open_artist,open_album
        self.open_daily_mix=open_daily_mix
        self.saved_imports=saved_imports
        self.rendered_imports=[]
        self.daily_mix_button=None
        self.open_smart_import=open_smart_import
        self.picks_scope='all'
        self.source=service.host.source;self.category='tracks' if self.source=='vk-music' else 'home';self.selected=None;self.items=[]
        self.cache={};self.next_offset=None;self.busy=False;self.active=False;self.updating=False
        self.editor=None;self.card_size=160;self.request=0;self.song_buttons=[];self.album_buttons=[]
        self.track_table=None;self.playback_key=None;self.list_width=1000;self.dense=False
        hero=self.hero=Gtk.Box(spacing=24);names=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        self.hero_image=Gtk.Image();self.hero_image.set_no_show_all(True);hero.pack_start(self.hero_image,False,False,0)
        self.title=label(text('A little more discovery.','Ещё немного открытий.'),'stage-library-title',35)
        self.subtitle=label('','stage-library-note',65)
        names.pack_start(self.title,False,False,0);names.pack_start(self.subtitle,False,False,0)
        hero.pack_start(names,True,True,0)
        self.entry=Gtk.SearchEntry();self.entry.set_width_chars(34);self.entry.set_max_length(200)
        self.entry.get_style_context().add_class('stage-search');self.entry.set_valign(Gtk.Align.CENTER)
        self.entry.set_placeholder_text(text('Song, artist or album','Трек, исполнитель, альбом'))
        for p in (Gtk.EntryIconPosition.PRIMARY,Gtk.EntryIconPosition.SECONDARY):self.entry.set_icon_tooltip_text(p,None)
        self.entry.connect('activate',lambda _e:self.search())
        hero.pack_end(self.entry,False,False,0);self.pack_start(hero,False,False,0)
        filters=self.filters=Gtk.Box(spacing=7);self.tabs={}
        for key,name in [('home',text('For you','Подборки')),('albums',text('Albums','Альбомы')),('favorites',text('Favourites','Избранное')),('search',text('Search','Поиск'))]:
            b=Gtk.ToggleButton(label=name);b.get_style_context().add_class('stage-tab');b.set_has_tooltip(False)
            b.connect('clicked',lambda _b,k=key:self.select(k));self.tabs[key]=b;filters.pack_start(b,False,False,0)
        playlists=Gtk.ToggleButton(label=text('Playlists','Плейлисты'))
        playlists.get_style_context().add_class('stage-tab')
        playlists.set_no_show_all(True)
        playlists.connect('clicked',lambda _button:self.select('playlists'))
        self.tabs['playlists']=playlists
        filters.pack_start(playlists,False,False,0)
        filters.reorder_child(playlists,1)
        my_music=Gtk.ToggleButton(label=text('My music','Моя музыка'))
        my_music.get_style_context().add_class('stage-tab')
        my_music.set_no_show_all(True)
        my_music.connect('clicked',lambda _button:self.select('tracks'))
        self.tabs['tracks']=my_music
        filters.pack_start(my_music,False,False,0)
        filters.reorder_child(my_music,0)
        self.source_badge=label('','stage-library-source');filters.pack_start(self.source_badge,True,True,14)
        self.source_badge.set_no_show_all(True);self.source_badge.show()
        self.spinner=Gtk.Spinner();filters.pack_start(self.spinner,False,False,0)
        self.refresh_button=button('↻',lambda:self.load(refresh=True),accessible=text('Refresh collection','Обновить коллекцию'))
        filters.pack_end(self.refresh_button,False,False,0);self.pack_start(filters,False,False,0)
        self.smart_import_button=None
        if open_smart_import:
            self.smart_import_button=button(text('Import text','Импорт текста'),open_smart_import,'stage-quiet')
            self.smart_import_button.set_no_show_all(True)
            filters.pack_end(self.smart_import_button,False,False,0)
        self.context=Gtk.Box(spacing=9);self.context.set_no_show_all(True)
        self.back_button=button('‹ '+text('Collections','Коллекции'),self.back)
        self.play_all_button=button('▶ '+text('Play','Слушать'),lambda:self.service.play_all(self.songs()),'stage-add')
        self.play_all_button.get_style_context().add_class('stage-accent')
        self.add_all_button=button('+ '+text('Add tracks','Добавить треки'),lambda:self.add(self.songs()))
        self.context.pack_start(self.back_button,False,False,0)
        self.transition_button=button('EmberFlow · '+text('Transitions','Переходы'),self.open_transitions)
        self.transition_button.set_no_show_all(True)
        self.context.pack_start(self.transition_button,False,False,0)
        self.transfer_button=None
        if transfer_playlist:
            self.transfer_button=button(text('Transfer or share…','Перенести или поделиться…'),
                                        lambda:transfer_playlist(self.selected['id']))
            self.transfer_button.set_no_show_all(True)
            self.context.pack_start(self.transfer_button,False,False,0)
        if open_artist:
            self.artist_button=button(text('Artist','Артист')+'  ›',lambda:open_artist(self.selected))
            self.context.pack_start(self.artist_button,False,False,0)
        self.context.pack_end(self.add_all_button,False,False,0);self.context.pack_end(self.play_all_button,False,False,0)
        for child in self.context.get_children():child.show_all()
        self.pack_start(self.context,False,False,0)
        self.content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9)
        self.scroll=scroll(self.content);self.pack_start(self.scroll,True,True,0)
        foot=Gtk.Box(spacing=12);self.notice=label('','stage-library-note',95)
        self.notice.set_line_wrap(True);self.notice.set_lines(2)
        self.notice.set_no_show_all(True)
        self.notice.connect('notify::label',lambda label,_p:label.set_visible(bool(label.get_text())))
        foot.pack_start(self.notice,True,True,0)
        self.connect_button=button(text('Accounts','Аккаунты'),accounts)
        self.connect_button.set_no_show_all(True);foot.pack_end(self.connect_button,False,False,0)
        self.vk_catalog_button=button(text('Sign in to VK','Войти в VK'),
                                      lambda:self.service.host.open_vk_catalog())
        self.vk_catalog_button.set_no_show_all(True)
        foot.pack_end(self.vk_catalog_button,False,False,0)
        self.local_import=button(text('＋ Files','＋ Файлы'),lambda:self.service.host.local_panel.choose_import(parent=self.get_toplevel()))
        self.local_folder=button(text('＋ Folder','＋ Папка'),lambda:self.service.host.local_panel.choose_import(True,parent=self.get_toplevel()))
        for control in (self.local_import,self.local_folder):
            control.set_no_show_all(True);foot.pack_end(control,False,False,0)
        self.pack_end(foot,False,False,0)
        self.unsubscribe=service.subscribe(self.service_changed)
        self.favorite_revision=-1;self.favorite_tables=[];self.favorite_limit=200;self.rendered_key=None
        self.unsubscribe_favorites=service.favorites.subscribe(self.favorites_changed)
        self.show_all();self.context.hide();self.connect_button.hide();self.sync_tabs()

    def sync_tabs(self):
        self.updating=True
        for key,b in self.tabs.items():b.set_active(key==self.category)
        self.updating=False

    def activate(self):
        self.active=True
        if self.source!=self.service.host.source:
            self.source=self.service.host.source;self.selected=None;self.items=[]
            if self.source=='vk-music':self.category='tracks'
            elif self.source=='soundcloud':self.category='search'
            elif self.category not in ('favorites','albums'):self.category='home'
            self.sync_tabs()
            self.next_offset=None;self.render()
        self.source_badge.set_text(NAMES[self.source].upper())
        self.vk_catalog_button.set_visible(self.source=='vk-music')
        self.local_import.set_visible(self.source=='local')
        self.local_folder.set_visible(self.source=='local')
        self.tabs['playlists'].set_visible(self.source=='vk-music')
        self.tabs['tracks'].set_visible(self.source=='vk-music')
        self.tabs['albums'].set_visible(self.source!='soundcloud')
        self.entry.set_placeholder_text(text('Filter open VK section','Фильтр открытого раздела VK') if self.source=='vk-music'
                                        else text('Track, artist or SoundCloud link','Трек, исполнитель или ссылка SoundCloud') if self.source=='soundcloud'
                                        else text('Song, artist or album','Трек, исполнитель, альбом'))
        self.load()

    def deactivate(self):
        if not self.active:return
        self.close_editor(render=False)
        self.active=False;self.request+=1;self.busy=False;self.spinner.stop();self.service.cancel_browse()
        if self.source=='vk-music':self.service.host.vk_catalog.cancel_browse()

    def select(self,category):
        if self.updating:return
        self.category=category;self.selected=None;self.sync_tabs()
        if category=='search':
            self.entry.grab_focus()
            if not self.entry.get_text().strip():
                self.items=[];self.next_offset=None;self.render();return
        self.load()

    def search(self):
        if not self.entry.get_text().strip():return
        self.category='search';self.selected=None;self.sync_tabs();self.load(refresh=True)

    def key(self):
        if self.selected:
            return self.source,self.selected.get('kind',''),'',self.selected.get('uri') or self.selected.get('id','')
        return self.source,self.category,self.entry.get_text().strip() if self.category=='search' else '',''

    def load(self,refresh=False,append=False):
        if not self.active:return
        if self.selected and self.selected.get('kind')=='ember-playlist':
            self.request+=1;self.service.cancel_browse();self.busy=False;self.spinner.stop()
            self.connect_button.hide();self.notice.set_text('')
            self.items=self.selected['tracks'];self.next_offset=None
            self.render()
            return
        if self.category=='favorites':
            values=list(self.service.favorites.items.values())[::-1]
            if self.rendered_key==self.key() and self.favorite_revision==self.service.favorites.revision and self.items==values:
                self.favorites_changed();return
            self.request+=1;self.service.cancel_browse();self.busy=False;self.spinner.stop()
            self.notice.set_text('');self.connect_button.hide();self.items=values
            self.next_offset=None;self.favorite_revision=self.service.favorites.revision;self.render();return
        if self.source=='vk-music':
            self.load_vk()
            return
        key=self.key()
        if self.category=='search' and not key[2] and not self.selected:
            self.request+=1;self.service.cancel_browse();self.busy=False;self.spinner.stop()
            self.notice.set_text('');self.connect_button.hide()
            self.items=[];self.next_offset=None;self.render();return
        if not refresh and not append and key in self.cache:
            self.request+=1;self.service.cancel_browse();self.busy=False;self.spinner.stop();self.connect_button.hide()
            values,self.next_offset,note=self.cache[key]
            unchanged=self.rendered_key==key and self.items==values and self.rendered_imports==self.import_cards()
            self.items=values
            if unchanged:self.update_playback()
            else:self.render()
            self.notice.set_text(note);return
        self.request+=1;request=self.request
        self.busy=True;self.spinner.start();self.notice.set_text(text('Finding your music…','Ищу твою музыку…'))
        self.connect_button.hide()
        if key!=self.rendered_key:
            self.items=[];self.next_offset=None;self.render()
        elif not self.items or self.rendered_imports!=self.import_cards():self.render()
        def done(result,error):
            if not self.active or request!=self.request or key!=self.key():return
            self.busy=False;self.spinner.stop()
            if error:
                has_content=bool(self.items or self.rendered_imports)
                if not has_content and not self.daily_mix_button:
                    self.show_load_error(error)
                self.notice.set_text(str(error) if has_content or self.daily_mix_button else '')
                self.connect_button.set_visible(getattr(error,'code',None) not in ('TIMEOUT','NETWORK_ERROR'))
                return
            values=result.get('tracks',result.get('items',[]))
            self.items=(self.items if append else [])+values
            if self.category=='albums' and not self.selected:self.next_offset=result.get('next')
            else:
                self.items=self.items[:LIMIT];self.next_offset=result.get('next') if len(self.items)<LIMIT else None
            note=result.get('note','')
            if result.get('total',len(self.items))>len(self.items) and self.next_offset is None:
                note=text(f"Showing {len(self.items)} of {result['total']} loaded tracks",f"Показано треков: {len(self.items)} из {result['total']}")
            elif self.next_offset is None and result.get('next') is not None and len(self.items)>=LIMIT:
                note=text(f'Showing the first {LIMIT} tracks',f'Показаны первые {LIMIT} треков')
            self.cache[key]=(list(self.items),self.next_offset,note)
            self.render();self.notice.set_text(note)
        self.service.load(self.category,done,term=key[2],collection=self.selected,offset=self.next_offset or 0 if append else 0)

    def load_vk(self, opening=False):
        self.request+=1;request=self.request;key=self.key()
        self.next_offset=None;self.connect_button.hide()
        self.busy=True;self.spinner.start()
        self.notice.set_text(text('Loading VK Music…','Загружаю VK Музыку…'))
        previous={item['id'] for item in self.items}
        term=self.entry.get_text().strip().casefold() if self.category=='search' else ''
        def loaded(values, retries=8):
            if not self.active or request!=self.request or key!=self.key():
                return
            if opening and retries and (not values or all(item['id'] in previous for item in values)):
                def retry():
                    if self.active and request==self.request:
                        self.service.host.vk_catalog.scan_collection(lambda items:loaded(items,retries-1))
                    return GLib.SOURCE_REMOVE
                GLib.timeout_add(450,retry)
                return
            self.busy=False;self.spinner.stop()
            if values is None:
                message=text('VK did not load this section. Refresh to try again.',
                             'VK не загрузил этот раздел. Попробуй обновить коллекцию.')
            elif not values or opening and all(item['id'] in previous for item in values):
                message=text('No supported cards or tracks found on this VK page.',
                             'На этой странице VK пока не найдено карточек или треков, которые можно показать.')
                values=[]
            else:
                message=''
            values=values or []
            if self.selected and self.selected['kind']!='collection':
                values=[item for item in values if item['kind']=='song']
            elif not self.selected and self.category in ('albums','playlists'):
                kind='album' if self.category=='albums' else 'playlist'
                values=[item for item in values if item['kind']==kind]
            if self.category=='tracks' and not self.selected:
                values=[item for item in values if item['kind']=='song']
            if term:
                values=[item for item in values if term in (item['title']+' '+item['artist']).casefold()]
                if not values and not message:
                    message=text('No matches in the open VK section.','В открытом разделе VK совпадений нет.')
            if not values and not message:
                message=text('VK did not return any items for this section.', 'VK пока не вернул данные для этого раздела.')
            self.items=values
            self.render();self.notice.set_text(message)
        catalog=self.service.host.vk_catalog
        if opening or self.selected:
            catalog.cancel_browse()
            catalog.scan_collection(loaded)
        else:
            catalog.browse_collection('current' if self.category=='search' else self.category,loaded)

    def play_vk_row(self,item):
        def complete(activated):
            if self.active and self.source=='vk-music' and not activated:
                self.notice.set_text(text('This track is no longer on the open VK page. Refresh the collection.',
                                          'Этот трек уже ушёл с открытой страницы VK. Обнови коллекцию.'))
        self.service.host.vk_catalog.activate_collection_item(item,complete)

    def show_load_error(self,error):
        clear(self.content)
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,halign=Gtk.Align.CENTER)
        box.set_margin_top(30)
        box.pack_start(label(text('Could not load music','Не удалось загрузить музыку'),'stage-queue-empty',40),False,False,0)
        box.pack_start(label(str(error),'stage-library-note',58),False,False,0)
        retry=button(text('Try again','Повторить'),lambda:self.load(refresh=True))
        retry.set_halign(Gtk.Align.START)
        box.pack_start(retry,False,False,0)
        self.content.pack_start(box,False,False,0);box.show_all()

    def open_collection(self,item):
        if self.source=='vk-music':
            def opened(activated):
                if not self.active or self.source!='vk-music':return
                if activated:
                    self.selected=item
                    self.load_vk(opening=True)
                else:
                    self.notice.set_text(text('Refresh the collection to open this item.',
                                              'Обнови коллекцию, чтобы открыть эту карточку.'))
            self.service.host.vk_catalog.activate_collection_item(item,opened)
            return
        ref=release_reference(self.source,item)
        if (self.source!='local' and self.category=='albums' and self.open_album and ref and
                (self.source!='apple-music' or self.service.host.apple_mode=='native')):
            self.open_album(ref)
            return
        self.selected=item;self.load();self.scroll.get_vadjustment().set_value(0)

    def back(self):
        previous=self.selected
        self.selected=None
        if self.source=='vk-music' and previous and self.service.host.vk_catalog.back_to_collection():
            self.load_vk(opening=True)
        else:self.load()

    def songs(self):
        values=[v for v in self.items if not collection(v) and track(v,self.source)]
        if self.is_playlist():
            key=playlist_key(self.source,self.selected)
            return [dict(v,flow_playlist=key,**({'playlistId':str(self.selected['id'])} if self.source=='yandex-music' and self.selected.get('id') else {})) for v in values]
        return values

    def is_playlist(self):
        return bool(self.selected and ('playlist' in self.selected.get('kind','') or ':playlist:' in self.selected.get('uri','')))

    def open_transitions(self):
        values=self.songs()
        if not self.is_playlist() or len(values)<2:return
        self.close_editor(render=False);clear(self.content);self.track_table=None;self.song_buttons=[]
        self.editor=FlowEditor(self.service,self.artwork,playlist_key(self.source,self.selected),values,self.close_editor)
        self.hero.hide();self.filters.hide();self.context.hide()
        self.editor.resize(self.dense)
        self.content.pack_start(self.editor,False,False,0);self.content.show_all();self.scroll.get_vadjustment().set_value(0)

    def close_editor(self,render=True):
        if self.editor:self.editor.destroy();self.editor=None
        if render:self.render()


    def add(self,items):
        count=self.service.add(items)
        self.notice.set_text(text(f'Added {count} to your queue',f'В очередь добавлено: {count}') if count else
                             text('Queue is full or these tracks cannot be queued.', 'Очередь заполнена или эти треки нельзя добавить.'))

    @staticmethod
    def animate_feature(canvas,card):
        settings=canvas.get_settings()
        canvas.light_phase=0.
        canvas.light_focus=0.
        tick_id=0
        previous=None

        def advance(widget,clock):
            nonlocal previous
            now=clock.get_frame_time()
            elapsed=(now-previous)/1_000_000 if previous is not None else .033
            if elapsed<.030:
                return GLib.SOURCE_CONTINUE
            previous=now
            step=min(.08,elapsed)
            widget.light_phase=(widget.light_phase+step*tau/15)%tau
            highlighting=bool(card.get_state_flags() & (Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.FOCUSED))
            widget.light_focus+=(float(highlighting)-widget.light_focus)*(1-exp(-8*step))
            widget.queue_draw()
            return GLib.SOURCE_CONTINUE

        def stop(*_):
            nonlocal tick_id,previous
            if tick_id:
                canvas.remove_tick_callback(tick_id)
                tick_id=0
            previous=None

        def sync(*_):
            nonlocal tick_id
            if canvas.get_mapped() and settings.get_property('gtk-enable-animations'):
                if not tick_id:
                    tick_id=canvas.add_tick_callback(advance)
            else:
                stop()

        handler=settings.connect('notify::gtk-enable-animations',sync)
        canvas.connect('map',sync)
        canvas.connect('unmap',stop)
        canvas.connect('destroy',lambda *_:settings.disconnect(handler))

    @staticmethod
    def paint_feature_rim(canvas,cr,width,height,color):
        c=canvas.c
        red,green,blue=color
        focus=canvas.light_focus
        phase=canvas.light_phase
        travel=.50+.32*sin(phase)
        edge=gradient(c,0,0,width,height,((0,red,green,blue,.83),(.25,red,green,blue,.36),
            (travel*.44+.29,1,.87,.70,.41+.16*focus),(.80,red,green,blue,.42),(1,red,green,blue,.86)))
        rounded(c,cr,1.1,1.1,width-2.2,height-2.2,15)
        c.cairo_set_source(cr,edge);c.cairo_pattern_destroy(edge)
        c.cairo_set_line_width(cr,1.3);c.cairo_stroke(cr)

        for x,y,strength in ((13,7,.94),(width-13,height-7,.90),(width-8,8,.50),(9,height-7,.38)):
            radius=min(86,height*.64)
            for stroke,alpha in ((18,.13),(10,.17),(5,.25),(1.2,.73)):
                glow=c.cairo_pattern_create_radial(x,y,0,x,y,radius)
                for stop in ((0,1,.88,.72,alpha*strength*(1+.18*focus)),
                             (.32,red,green,blue,alpha*strength*.72),
                             (.70,red,green,blue,alpha*strength*.23),(1,red,green,blue,0)):
                    c.cairo_pattern_add_color_stop_rgba(glow,*stop)
                inset=1.1 if stroke<=1.2 else 1.5
                rounded(c,cr,inset,inset,width-2*inset,height-2*inset,15)
                c.cairo_set_source(cr,glow);c.cairo_pattern_destroy(glow)
                c.cairo_set_line_width(cr,stroke);c.cairo_stroke(cr)

    def daily_banner(self):
        title=text('For you','Для тебя')
        subtitle=text('Daily playlist','Плейлист дня')
        card=button('',self.open_daily_mix,'picks-banner',f'{title} · {subtitle}')
        card.remove(card.get_child())
        cover=Gtk.Overlay()
        def paint(cr):
            width,height=canvas.get_allocated_width(),canvas.get_allocated_height()
            c=canvas.c
            c.cairo_save(cr)
            rounded(c,cr,0,0,width,height,16)
            c.cairo_clip(cr)
            base=gradient(c,0,0,width,height,((0,.086,.038,.057,1),(.34,.14,.052,.075,1),
                (.72,.19,.043,.074,1),(1,.12,.028,.052,1)))
            c.cairo_set_source(cr,base);c.cairo_pattern_destroy(base);c.cairo_paint(cr)
            c.cairo_save(cr)
            c.cairo_scale(cr,width,height)
            # Coordinates are proportional to the banner, so its highlights stay on the right.
            drift=(.07+.024*canvas.light_focus)*sin(canvas.light_phase)
            ribbons=(
                ((.24,1.22),(.48,.91+drift,.52,-.30,.72,.24),(.89,.84,.93,.01,1.03,-.20),
                 ((0,.84,.22,.24,.0),(.39,.75,.19,.25,.32),(.61,1,.48,.21,.65),(.83,.51,.07,.17,.19),(1,.90,.19,.25,.70))),
                ((.38,1.19),(.59,.80,.62,-.51+drift,.77,.53),(.87,1.07,.93,.11,1.08,-.14),
                 ((0,.87,.13,.23,.0),(.46,.79,.11,.21,.28),(.68,.53,.04,.16,.60),(.86,1,.49,.19,.81),(1,.35,.035,.15,.25))),
                ((.47,1.20),(.63,.91,.72,1.35,.84,.11+drift),(.93,-.62,1.01,.22,1.09,.31),
                 ((0,.84,.13,.25,.0),(.51,.68,.10,.27,.25),(.74,1,.34,.12,.68),(.93,1,.67,.29,.80),(1,.56,.05,.22,.42))),
            )
            for start,curve,tail,colors in ribbons:
                c.cairo_move_to(cr,*start);c.cairo_curve_to(cr,*curve);c.cairo_curve_to(cr,*tail)
                c.cairo_line_to(cr,1.1,1.32);c.cairo_line_to(cr,start[0],1.32);c.cairo_close_path(cr)
                tint=gradient(c,.40,.98,1,.05,colors)
                c.cairo_set_source(cr,tint);c.cairo_pattern_destroy(tint);c.cairo_fill(cr)
                c.cairo_move_to(cr,*start);c.cairo_curve_to(cr,*curve);c.cairo_curve_to(cr,*tail)
                edge=gradient(c,.38,0,1,0,((0,.98,.44,.28,0),(.32,.96,.29,.26,.23),
                    (.63,1,.65,.31,.89),(.82,1,.30,.24,.32),(1,1,.68,.34,.94)))
                c.cairo_set_source(cr,edge);c.cairo_pattern_destroy(edge)
                c.cairo_set_line_width(cr,.013);c.cairo_stroke(cr)
            c.cairo_restore(cr)
            self.paint_feature_rim(canvas,cr,width,height,(1,.68,.57))
            c.cairo_restore(cr)

        canvas=ShelfDrawing(paint)
        canvas.set_size_request(220,67 if self.dense else 94)
        self.animate_feature(canvas,card)
        cover.add(canvas)
        words=Gtk.Box(spacing=15,valign=Gtk.Align.CENTER,halign=Gtk.Align.START)
        words.set_margin_start(16 if self.dense else 25)
        words.pack_start(label(title,'picks-title'),False,False,0)
        divider=Gtk.Box(valign=Gtk.Align.CENTER)
        divider.get_style_context().add_class('picks-divider')
        words.pack_start(divider,False,False,0)
        words.pack_start(label(subtitle,'picks-subtitle'),False,False,0)
        mark=Gtk.Label(label='›',valign=Gtk.Align.CENTER)
        mark.get_style_context().add_class('picks-open')
        words.pack_start(mark,False,False,0)
        cover.add_overlay(words);cover.set_overlay_pass_through(words,True)
        card.add(cover)
        return card

    def create_playlist_card(self):
        title=text('Make your own playlist','Собери свой плейлист')
        details=text('From a track list or description','Из списка треков или описания')
        card=button('',self.open_smart_import,'picks-create',text('Create a playlist','Создать плейлист'))
        card.get_accessible().set_description(details)
        card.remove(card.get_child())
        cover=Gtk.Overlay()
        def paint(cr):
            width,height=canvas.get_allocated_width(),canvas.get_allocated_height()
            c=canvas.c
            c.cairo_save(cr)
            rounded(c,cr,0,0,width,height,16);c.cairo_clip(cr)
            base=gradient(c,0,0,width,height,((0,.18,.13,.092,1),(.48,.099,.085,.075,1),
                (.80,.16,.115,.084,1),(1,.29,.17,.09,1)))
            c.cairo_set_source(cr,base);c.cairo_pattern_destroy(base);c.cairo_paint(cr)

            edge=min(height*.66,width*.17)
            phase=canvas.light_phase
            focus=canvas.light_focus
            right=width*.825
            floor=height*.90
            reflection=right+edge*.20*sin(phase)
            shine=c.cairo_pattern_create_radial(reflection,floor,3,reflection,floor,edge*1.55)
            for stop in ((0,1,.62,.27,.39+.12*focus),(.49,.93,.40,.12,.17),(1,.91,.40,.09,0)):
                c.cairo_pattern_add_color_stop_rgba(shine,*stop)
            c.cairo_set_source(cr,shine);c.cairo_pattern_destroy(shine);c.cairo_paint(cr)

            for layer in (2,1,0):
                c.cairo_save(cr)
                drift=sin(phase-layer*.34)
                c.cairo_translate(cr,right+(layer-1)*edge*.26,height*.57-layer*edge*.16+drift*edge*.025)
                c.cairo_rotate(cr,.105+layer*.048+drift*.019)
                side=edge*.50
                radius=edge*.13
                rounded(c,cr,-side,2-side,edge,edge,radius)
                c.cairo_set_source_rgba(cr,.07,.040,.026,.55);c.cairo_fill(cr)
                rounded(c,cr,-side,-side,edge,edge,radius)
                glaze=gradient(c,-side,-side,side,side,((0,1,.67,.34,.31),
                    (.35,.28,.19,.12,.72),(.72,.24,.14,.08,.54),(1,1,.51,.15,.46)))
                c.cairo_set_source(cr,glaze);c.cairo_pattern_destroy(glaze);c.cairo_fill(cr)
                rounded(c,cr,-side,-side,edge,edge,radius)
                bevel=gradient(c,-side,-side,side,side,((0,1,.82,.57,.97),(.39,.97,.56,.23,.47),
                    (.66,1,.65,.27,.29+.10*focus),(1,1,.73,.35,.94)))
                c.cairo_set_source(cr,bevel);c.cairo_pattern_destroy(bevel)
                c.cairo_set_line_width(cr,1.3);c.cairo_stroke(cr)
                if layer==0:
                    c.cairo_set_source_rgba(cr,1,.83,.62,.57)
                    for line in (-.22,0,.22):
                        y=edge*line
                        c.cairo_move_to(cr,-edge*.31,y-3);c.cairo_line_to(cr,-edge*.31+5,y)
                        c.cairo_line_to(cr,-edge*.31,y+3);c.cairo_close_path(cr);c.cairo_fill(cr)
                        c.cairo_move_to(cr,-edge*.20,y);c.cairo_line_to(cr,edge*.29,y)
                        c.cairo_set_line_width(cr,1.4);c.cairo_stroke(cr)
                c.cairo_restore(cr)
            self.paint_feature_rim(canvas,cr,width,height,(1,.78,.53))
            c.cairo_restore(cr)

        canvas=ShelfDrawing(paint)
        canvas.set_size_request(270,105 if self.dense else 157)
        self.animate_feature(canvas,card)
        cover.add(canvas)
        words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4,valign=Gtk.Align.CENTER)
        words.set_margin_start(15 if self.dense else 24)
        words.set_margin_end(81 if self.dense else 145)
        heading=label(title,'picks-create-title',27)
        heading.set_lines(2)
        words.pack_start(heading,False,False,0)
        words.pack_start(label(details,'picks-subtitle',33),False,False,0)
        action=Gtk.Label(label=text('＋ Create','＋ Создать'),halign=Gtk.Align.START)
        action.get_style_context().add_class('picks-create-action')
        action.set_margin_top(5)
        words.pack_start(action,False,False,0)
        cover.add_overlay(words);cover.set_overlay_pass_through(words,True)
        card.add(cover)
        return card

    def collection_card(self,item,caption,*,playlist=False):
        entry=button('',lambda:self.open_collection(item),'picks-track' if playlist else 'stage-album',item['title'])
        entry.remove(entry.get_child())
        entry.set_tooltip_text(item['title'])
        content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        cover=Gtk.Image(halign=Gtk.Align.CENTER)
        self.artwork.load(cover,item.get('image',''),self.card_size,12,high_quality=playlist)
        content.pack_start(cover,False,False,0)
        name=label(item['title'],'stage-card-title',22)
        name.set_lines(2);name.set_ellipsize(Pango.EllipsizeMode.END)
        content.pack_start(name,False,False,0)
        subtitle=label(caption,'stage-card-subtitle',24)
        subtitle.set_lines(2);subtitle.set_ellipsize(Pango.EllipsizeMode.END)
        content.pack_start(subtitle,False,False,0)
        entry.add(content)
        return entry

    def picks_card(self,item):
        own=item.get('kind')=='ember-playlist'
        caption=(item['subtitle']+' · '+song_count(len(item['tracks']))) if own else NAMES[self.source]
        entry=self.collection_card(item,caption,playlist=True)
        tile=Gtk.Overlay()
        tile.add(entry)
        controls=[entry]
        if own:
            play=button('▶',lambda:self.play_picks_playlist(item),'stage-quiet',
                        text('Play '+item['title'],'Слушать '+item['title']))
            play.get_style_context().add_class('picks-play')
            play.set_halign(Gtk.Align.END);play.set_valign(Gtk.Align.START)
            play.set_margin_end(17);play.set_margin_top(17)
            tile.add_overlay(play)
            controls.append(play)
        return PicksLift(tile,*controls),entry

    def picks_home(self,collections):
        available=self.import_available()
        self.daily_mix_button=self.daily_banner()
        daily=PicksLift(self.daily_mix_button,self.daily_mix_button)
        if available:
            create_button=self.create_playlist_card()
            create=PicksLift(create_button,create_button)
            if self.list_width>=690:
                feature_row=Gtk.Grid(column_spacing=12,column_homogeneous=True)
                daily.set_hexpand(True)
                create.set_hexpand(True)
                feature_row.attach(daily,0,0,4,1)
                feature_row.attach(create,4,0,3,1)
            else:
                feature_row=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10)
                feature_row.pack_start(daily,False,False,0)
                feature_row.pack_start(create,False,False,0)
            feature_row.get_style_context().add_class('picks-feature-row')
            self.content.pack_start(feature_row,False,False,0)
        else:
            self.content.pack_start(daily,False,False,0)
        header=Gtk.Box(spacing=12)
        header.pack_start(label(text('Playlists','Плейлисты'),'picks-section',23),False,False,0)
        self.content.pack_start(header,False,False,5)
        flow=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=True,column_spacing=16,row_spacing=16,
                         min_children_per_line=1,max_children_per_line=6,valign=Gtk.Align.START)
        empty=label('','stage-library-note',56)
        empty.set_no_show_all(True)
        if not available:self.picks_scope='all'
        if available:
            scopes=Gtk.Box(spacing=1)
            scopes.get_style_context().add_class('picks-scope')
            header.pack_start(scopes,False,False,0)
            first=None
            for key,caption in (('all',text('All','Все')),('own',text('Mine','Мои')),('source',NAMES[self.source])):
                option=Gtk.RadioButton.new_with_label_from_widget(first,caption)
                if first is None:first=option
                option.set_mode(False)
                option.get_style_context().add_class('stage-tab')
                scopes.pack_start(option,False,False,0)
                option.set_active(key==self.picks_scope)
                def choose(control,key=key):
                    if control.get_active():
                        self.picks_scope=key
                        flow.invalidate_filter()
                        empty_state()
                option.connect('toggled',choose)

        def matching(own):
            return self.picks_scope=='all' or own==(self.picks_scope=='own')

        def empty_state():
            visible=(bool(self.rendered_imports) and matching(True)) or (bool(collections) and matching(False))
            caption=(text('Import a track list to start your collection.','Импортируй список треков, чтобы создать плейлист.')
                     if self.picks_scope=='own' else text('No playlists here yet.','Здесь пока нет плейлистов.'))
            empty.set_text(caption);empty.set_visible(not visible and not self.busy)

        for item in self.rendered_imports+collections:
            tile,entry=self.picks_card(item)
            tile.ember_playlist=item.get('kind')=='ember-playlist'
            flow.add(tile);self.album_buttons.append((entry,item))
        flow.set_filter_func(lambda child:matching(child.get_child().ember_playlist))
        self.content.pack_start(flow,False,False,0)
        self.content.pack_start(empty,False,False,0)
        empty_state()

    def play_picks_playlist(self,item):
        key=playlist_key(self.source,item)
        self.service.play_all([dict(track,flow_playlist=key) for track in item['tracks']])

    def import_available(self):
        return bool(self.open_smart_import and self.source=='apple-music' and
                    getattr(self.service.host,'apple_mode',None)=='native')

    def import_cards(self):
        if (not self.saved_imports or self.selected or self.category!='home' or self.source!='apple-music'
                or getattr(self.service.host,'apple_mode',None)!='native'):
            return []
        cards=[]
        for playlist in reversed(self.saved_imports()):
            tracks=playlist['items']
            caption=playlist['description'] or text('Saved in Ember','Сохранено в Ember')
            cover=next((item['image'] for item in tracks if item.get('image')), '')
            cards.append(dict(id=playlist['id'],uri='ember:playlist:'+playlist['id'],kind='ember-playlist',
                title=playlist['title'],subtitle=caption,image=cover,tracks=tracks,export=playlist['export']))
        return cards

    def render(self):
        self.rendered_key=self.key()
        self.rendered_card_size=self.card_size
        self.rendered_imports=self.import_cards()
        self.close_editor(render=False)
        self.daily_mix_button=None
        self.hero.show();self.filters.show()
        picks=self.open_daily_mix and self.category=='home' and not self.selected and self.source not in ('vk-music','local')
        if self.smart_import_button:
            self.smart_import_button.set_visible(self.import_available() and not self.selected and not picks)
        if self.category=='favorites':self.render_favorites();return
        self.favorite_tables=[];self.source_badge.set_text(NAMES[self.source].upper())
        vk=self.source=='vk-music'
        clear(self.content);self.song_buttons=[];self.album_buttons=[];self.track_table=None;self.playback_key=None
        if self.selected:
            self.artwork.load(self.hero_image,self.selected.get('image',''),68,10,
                              on_loaded=lambda pixels:fit_art(self.hero_image,48 if self.dense else 68,pixels));self.hero_image.show()
            self.title.set_text(self.selected['title'])
            seconds=sum(int(v.get('duration_ms') or 0) for v in self.songs())//1000
            hours,minutes=divmod(seconds//60,60)
            length=text(f'{hours} hr {minutes} min',f'{hours} ч {minutes} мин') if hours else text(f'{minutes} min',f'{minutes} мин')
            count=sum(not collection(item) for item in self.items) if vk else len(self.songs())
            owner=self.selected.get('artist') or self.selected.get('subtitle') or NAMES[self.source]
            self.subtitle.set_text(owner+'  ·  '+song_count(count)+('  ·  '+length if seconds else ''))
            if self.open_artist:self.artist_button.set_visible(self.source!='local' and self.selected.get('kind') in ('album','library-albums') and bool(self.selected.get('artist')))
            if self.transfer_button:
                self.transfer_button.set_visible(self.selected.get('kind')=='ember-playlist')
            self.transition_button.set_visible(not vk and self.is_playlist())
            self.transition_button.set_sensitive(len(self.songs())>1)
            self.context.show();count=len(self.songs());self.add_all_button.set_label('+ '+text(f'Queue {count}',f'В очередь · {count}'))
            self.play_all_button.set_label('▶ '+text(f'Play {count}',f'Слушать · {count}'))
            self.play_all_button.set_sensitive(bool(count));self.add_all_button.set_sensitive(bool(count))
            self.play_all_button.set_visible(not vk)
            self.add_all_button.set_visible(not vk)
        else:
            self.hero_image.hide()
            self.context.hide()
            headings={'home':(text('A little more discovery.','Ещё немного открытий.'),text('Collections from your connected source','Подборки из подключённого источника')),
                'albums':(text('Give an album its evening.','Вечер для целого альбома.'),text('Open a cover. Stay for the whole story.','Открой обложку. Послушай историю целиком.')),
                'search':(text('Filter open VK section','Фильтр открытого раздела VK'), '') if vk else
                    (text('Find your next favourite.','Найди свой следующий трек.'),text('Search the selected source','Поиск в выбранном источнике')),
                'playlists':(text('VK Playlists','Плейлисты VK'),''),
                'tracks':(text('My VK music','Моя музыка VK'),'')}
            title,note=headings[self.category]
            if self.source=='local' and self.category=='home':title,note=text('Your music, close by','Твоя музыка рядом'),text('Albums and songs on this computer','Альбомы и песни на этом компьютере')
            self.title.set_text(text('Picks','Подборки') if picks else title);self.subtitle.set_text('' if picks else note)
        exported={item['export'] for item in self.rendered_imports if item['export'] not in ('','pending')}
        collections=[item for item in self.items if collection(item)
            and not (item.get('kind')=='library-playlists' and item.get('id') in exported)]
        if picks:
            self.picks_home(collections)
        elif collections:
            flow=Gtk.FlowBox();flow.set_selection_mode(Gtk.SelectionMode.NONE);flow.set_homogeneous(True)
            flow.set_min_children_per_line(1);flow.set_max_children_per_line(6)
            flow.set_column_spacing(16);flow.set_row_spacing(16);flow.set_valign(Gtk.Align.START)
            for item in collections:
                subtitle=item.get('subtitle') or item.get('artist') or text('Open collection','Открыть коллекцию')
                card=self.collection_card(item,subtitle)
                flow.add(card);self.album_buttons.append((card,item))
            self.content.pack_start(flow,False,False,0)
        tracks=[i for i in self.items if not collection(i)]
        context=tuple(self.songs())
        if tracks and (collections or picks):self.content.pack_start(label(text('TRACKS','ТРЕКИ'),'stage-section-label'),False,False,10)
        if tracks:
            self.track_table=RecordList(action_count=0 if vk else 2 if self.source=='local' else 1);self.content.pack_start(self.track_table,False,False,0)
            for index,item in enumerate(tracks):
                actions=[('list-add-symbolic',text('Add to queue: ','Добавить в очередь: ')+item.get('title',''),
                          lambda value=item:self.add([value]),bool(track(item,self.source)))]
                if self.source=='local':actions.append(('insert-image-symbolic',text('Change cover','Изменить обложку'),lambda value=item:self.service.host.edit_local_cover(value,self.get_toplevel()),True))
                play=(lambda value=item:self.play_vk_row(value)) if self.source=='vk-music' else (
                    lambda value=item,items=context:self.service.play_now(value,context=items))
                row=RecordRow(item,index,self.source,self.artwork,play,
                              (lambda value=item:self.open_artist(value)) if self.open_artist and not vk and self.source!='local' else None,
                              [] if vk else actions,page_playable=vk)
                prime_on_hover(row.play_button,self.service,item)
                prime_on_hover(row,self.service,item)
                self.track_table.append(row)
                if not vk:self.song_buttons.append((row.play_button,row.action_buttons[0],item))
        if not self.items and not picks and not self.busy:
            empty=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12);empty.set_margin_top(25)
            empty.pack_start(label('✦','stage-queue-empty'),False,False,0)
            empty.pack_start(label(text('Nothing to show in this section yet','В этом разделе пока нечего показать') if vk
                                   else text('Add your first album.','Добавь свой первый альбом.') if self.source=='local' else text('Music is one search away.','Музыка начинается с поиска.'),'stage-queue-empty',55),False,False,0)
            if not vk:
                empty.pack_start(label(text('Use Files or Folder below to add music from your computer.','Нажми «Файлы» или «Папка» внизу, чтобы добавить музыку с компьютера.') if self.source=='local' else text('Enter a name above or refresh your collections.','Введи название выше или обнови подборки.'),'stage-library-note',85),False,False,0)
            self.content.pack_start(empty,False,False,0)
        if self.next_offset is not None:
            more=button(text('Load more','Загрузить ещё'),lambda:self.load(append=True))
            more.set_halign(Gtk.Align.CENTER);self.content.pack_start(more,False,False,8)
        self.content.show_all()
        if self.track_table:self.track_table.resize(self.list_width)
        self.update_playback()

    def update_playback(self):
        if self.category=='favorites':
            state=snapshot(self.service.host)
            key=(self.service.host.source,state.get('id'),state.get('uri'),state.get('title'),state.get('artist'),state.get('playing'))
            if key==self.playback_key:return
            self.playback_key=key
            for source,table in self.favorite_tables:table.set_state(state if self.service.host.source==source else {})
            return
        if not self.track_table:return
        state=snapshot(self.service.host)
        pending=self.service.book.current(self.source) if self.service.loading and self.service.book.active==self.source else None
        key=(self.service.host.source,state.get('id'),state.get('uri'),state.get('catalogId'),state.get('title'),state.get('artist'),state.get('playing'),state.get('valid'),pending and pending.get('entry'))
        if key==self.playback_key:return
        self.playback_key=key
        self.track_table.set_state(state if self.service.host.source==self.source else {},pending)

    def resize(self,width,height=1080):
        changed_feature_width=(width>=690)!=(self.list_width>=690)
        self.list_width=width
        dense=height<740
        changed_density=dense!=self.dense
        if changed_density:
            self.dense=dense
            context=self.get_style_context()
            context.add_class('library-dense') if dense else context.remove_class('library-dense')
            self.set_spacing(7 if dense else 13);self.context.set_spacing(5 if dense else 9)
            self.context.get_parent().remove(self.context)
            if dense:self.filters.pack_end(self.context,False,False,4)
            else:self.pack_start(self.context,False,False,0);self.reorder_child(self.context,2)
            self.source_badge.set_visible(not dense)
            fit_art(self.hero_image,48 if dense else 68)
        if self.active and not self.editor and (
                ((changed_density or changed_feature_width) and self.daily_mix_button) or
                (self.album_buttons and self.rendered_card_size!=self.card_size)):
            self.render()
        if self.editor:self.editor.resize(dense)
        if self.track_table:self.track_table.resize(width)
        for _source,table in self.favorite_tables:table.resize(width)

    def favorites_changed(self):
        if self.active and self.category=='favorites':
            if self.favorite_revision!=self.service.favorites.revision:self.load()
            else:self.update_playback()
            for _source,table in self.favorite_tables:
                for row in table.rows:row.action_buttons[0].set_sensitive(row.item['uri'] not in self.service.favorites.pending)

    def render_favorites(self):
        clear(self.content);self.favorite_tables=[];self.track_table=None;self.song_buttons=[];self.playback_key=None
        self.source_badge.set_text(text('EMBER FAVOURITES','ИЗБРАННОЕ EMBER'))
        self.context.hide();self.hero_image.hide()
        self.title.set_text(text('Favourites, together.','Любимое — рядом.'))
        self.subtitle.set_text(text(f'{len(self.items)} saved tracks · All sources',f'Сохранено треков: {len(self.items)} · Все источники'))
        for source,name in NAMES.items():
            values=[v for v in self.items if v['source']==source]
            if not values:continue
            self.content.pack_start(label(name.upper(),'stage-library-source'),False,False,8)
            table=RecordList();self.content.pack_start(table,False,False,0);self.favorite_tables.append((source,table))
            for index,item in enumerate(values[:self.favorite_limit]):
                row=RecordRow(item,index,source,self.artwork,
                    lambda value=item,context=tuple(values):self.service.favorites.play(value,context),None,
                    [('list-remove-symbolic',text('Remove from favourites','Удалить из избранного'),
                      lambda value=item:self.service.favorites.set(value,False),item['uri'] not in self.service.favorites.pending)])
                table.append(row);self.song_buttons.append((row.play_button,row.action_buttons[0],item))
        if any(sum(v['source']==source for v in self.items)>self.favorite_limit for source in NAMES):
            def more():self.favorite_limit+=200;self.render_favorites()
            self.content.pack_start(button(text('Show more favourites','Показать ещё избранное'),more),False,False,8)
        if not self.items:
            self.content.pack_start(label('♡','stage-queue-empty'),False,False,25)
            self.content.pack_start(label(text('A place for the songs you love.','Здесь будет музыка, которую хочется сохранить.'),'stage-library-title',65),False,False,0)
            self.content.pack_start(label(text('Tap the heart on a cover. Ember keeps your favourites from every source.',
                'Нажми сердечко на обложке. Ember соберёт избранное из всех источников.'),'stage-library-note',85),False,False,0)
        self.content.show_all()
        for _source,table in self.favorite_tables:table.resize(self.list_width)
        self.update_playback()

    def service_changed(self):
        if self.active and self.service.error:
            self.notice.set_text(self.service.error)
        if self.active:self.update_playback()

    def close(self):self.deactivate();self.unsubscribe();self.unsubscribe_favorites()


class QueueView(Gtk.Box):
    def __init__(self,service,artwork,open_artist=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=14)
        self.service,self.artwork=service,artwork;self.active=False;self.rows=[];self.key=None
        self.track_table=None;self.list_width=1000;self.dense=False;self.rows_key=None
        self.open_artist=open_artist
        hero=Gtk.Box(spacing=15);names=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        self.title=label(queue_greeting(),'stage-library-title',40)
        names.pack_start(self.title,False,False,0)
        self.subtitle=label('','stage-library-note',80);names.pack_start(self.subtitle,False,False,0)
        hero.pack_start(names,True,True,0)
        self.clear_button=button(text('Clear upcoming','Очистить далее'),self.clear)
        self.play_button=button('▶ '+text('Play queue','Слушать очередь'),lambda:service.start(),'stage-add')
        self.play_button.get_style_context().add_class('stage-accent')
        hero.pack_end(self.play_button,False,False,0);hero.pack_end(self.clear_button,False,False,0)
        self.pack_start(hero,False,False,0)
        self.current=Gtk.Box(spacing=14);self.current.get_style_context().add_class('stage-queue-current')
        self.current_image=Gtk.Image();self.current.pack_start(self.current_image,False,False,0)
        current_names=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        self.current_status=label('','stage-library-source');self.current_title=label('','stage-card-title',75)
        self.current_artist=label('','stage-card-subtitle',85)
        for v in (self.current_status,self.current_title):current_names.pack_start(v,False,False,0)
        if open_artist:
            self.artist_button=button('',lambda:open_artist(),'stage-artist-link',text('Open current artist','Открыть текущего артиста'))
            self.artist_button.set_halign(Gtk.Align.START);self.artist_button.remove(self.artist_button.get_child());self.artist_button.add(self.current_artist)
            current_names.pack_start(self.artist_button,False,False,0)
        else:current_names.pack_start(self.current_artist,False,False,0)
        self.current.pack_start(current_names,True,True,0);self.pack_start(self.current,False,False,0)
        self.content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        self.scroll=scroll(self.content);self.pack_start(self.scroll,True,True,0)
        self.notice=label('','stage-library-note',95);self.notice.set_line_wrap(True);self.pack_end(self.notice,False,False,0)
        self.notice.set_no_show_all(True)
        self.notice.connect('notify::label',lambda label,_p:label.set_visible(bool(label.get_text())))
        self.unsubscribe=service.subscribe(self.changed)
        self.show_all()

    def activate(self):self.active=True;self.render()
    def deactivate(self):self.active=False
    def changed(self):
        if self.active:self.render()
    def clear(self):
        if not self.service.album_listening:
            self.service.book.clear(self.service.host.source);self.service.changed()
    def edit(self,index,direction):
        if self.service.album_listening:return
        book=self.service.book;source=self.service.host.source
        book.remove(source,index) if direction==0 else book.move(source,index,direction)
        self.service.changed()

    def render(self,force=False):
        greeting=queue_greeting()
        if self.title.get_text()!=greeting:self.title.set_text(greeting)
        h=self.service.host;book=self.service.book;source=h.source
        title,artist=h.title.get_text(),h.artist.get_text()
        locked=self.service.album_listening
        key=id(book),book.revision,source,title,artist,h.art_url,h.playing,self.service.loading,self.service.error,book.active
        if key==self.key and not force:return
        self.key=key;pending=book.upcoming(source)
        self.subtitle.set_text(NAMES[source]+' · '+text(f'{len(pending)} up next',f'Далее: {len(pending)}')+' · '+text('Saved on this device','Сохраняется на этом устройстве'))
        self.current_status.set_text(text('STARTING…','ЗАПУСКАЮ…') if self.service.loading else text('NOW PLAYING','СЕЙЧАС ИГРАЕТ') if h.playing else text('CURRENT TRACK','ТЕКУЩИЙ ТРЕК'))
        self.current_title.set_text(title);self.current_artist.set_text(artist)
        self.artwork.load(self.current_image,h.art_url or '',58,9,
                          on_loaded=lambda pixels:fit_art(self.current_image,44 if self.dense else 58,pixels))
        running=book.active==source
        self.play_button.set_label(text('Playing in order','Играет по порядку') if running and h.playing else
                                   '▶ '+text('Play queue','Слушать очередь'))
        self.play_button.set_sensitive(not locked and bool(pending or self.service.error) and not self.service.loading and not (running and h.playing))
        self.clear_button.set_sensitive(bool(pending) and not locked);self.notice.set_text(self.service.error)
        rows_key=(id(book),book.revision,source)
        if not force and rows_key==self.rows_key:return
        self.rows_key=rows_key
        clear(self.content);self.rows=[]
        table=self.track_table=RecordList(action_count=3) if pending else None
        if table:self.content.pack_start(table,False,False,0)
        for number,(index,item) in enumerate(pending):
            actions=[('go-up-symbolic',text('Move up','Выше'),lambda i=index:self.edit(i,-1),not locked and number>0),
                     ('go-down-symbolic',text('Move down','Ниже'),lambda i=index:self.edit(i,1),not locked and number<len(pending)-1),
                     ('list-remove-symbolic',text('Remove from queue','Убрать из очереди'),lambda i=index:self.edit(i,0),not locked)]
            row=RecordRow(dict(item,playable=False) if locked else item,number,source,self.artwork,lambda i=index:self.service.start(i),
                          (lambda value=item:self.open_artist(value)) if self.open_artist else None,actions)
            table.append(row);up,down,remove=row.action_buttons
            self.rows.append((row.play_button,up,down,remove,item))
        if not pending:
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12);box.set_margin_top(25)
            box.pack_start(label('＋','stage-queue-empty'),False,False,0)
            box.pack_start(label(text('Make room for your favourites.','Здесь будут твои следующие песни.'),'stage-queue-empty',65),False,False,0)
            box.pack_start(label(text('Use + beside a track in Collection. Adding never interrupts playback.',
                'Нажимай + у треков в Коллекции. Добавление не прерывает музыку.'),'stage-library-note',95),False,False,0)
            self.content.pack_start(box,False,False,0)
        self.content.show_all()
        if table:table.resize(self.list_width)

    def resize(self,width,height=1080):
        self.list_width=width
        dense=height<740
        if dense!=self.dense:
            self.dense=dense;context=self.get_style_context()
            context.add_class('library-dense') if dense else context.remove_class('library-dense')
            self.set_spacing(8 if dense else 14)
            fit_art(self.current_image,44 if dense else 58)
        if self.track_table:self.track_table.resize(width)

    def close(self):self.unsubscribe()
