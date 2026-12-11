"""Fullscreen collection and queue pages, rendered from typed music metadata."""
from datetime import datetime
from gi.repository import GLib,Gtk,Pango,GdkPixbuf
from source_picker import text
from discovery_panel import clear
from listening_queue import track,LIMIT
from music_library import NAMES,snapshot
from track_list import RecordList,RecordRow,CSS as RECORD_CSS
from flow_editor import FlowEditor,CSS as FLOW_CSS
from flow_plans import playlist_key
from album_shelf import CSS as SHELF_CSS
from album_shelf_data import release_reference
from profile_art import ASSETS as PROFILE_ASSETS

CSS=b'''
.ember-stage button.stage-album.daily-card { border-color: rgba(253,160,103,.38); }
.ember-stage button.stage-album.daily-card:hover,
.ember-stage button.stage-album.daily-card:focus { border-color: rgba(255,197,135,.83); }
.ember-stage .daily-cover-title { color: #fff3d4; font-weight: bold; font-size: 24px;
  padding: 12px; text-shadow: 0 2px 6px rgba(62,8,35,.95); }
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


class LibraryView(Gtk.Box):
    def __init__(self,service,artwork,accounts,open_artist=None,open_album=None, *, open_daily_mix=None, open_smart_import=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=13)
        self.service,self.artwork,self.accounts=service,artwork,accounts
        self.open_artist,self.open_album=open_artist,open_album
        self.open_daily_mix=open_daily_mix
        self.daily_mix_button=None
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
            unchanged=self.rendered_key==key and self.items==values
            self.items=values
            if unchanged:self.update_playback()
            else:self.render()
            self.notice.set_text(note);return
        self.request+=1;request=self.request
        self.busy=True;self.spinner.start();self.notice.set_text(text('Finding your music…','Ищу твою музыку…'))
        self.connect_button.hide()
        if key!=self.rendered_key:
            self.items=[];self.next_offset=None;self.render()
        elif not self.items:self.render()
        def done(result,error):
            if not self.active or request!=self.request or key!=self.key():return
            self.busy=False;self.spinner.stop()
            if error:
                if not self.items:
                    self.show_load_error(error)
                self.notice.set_text(str(error) if self.items else '')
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

    def daily_card(self):
        title=text('For you','Для тебя')
        card=button('',self.open_daily_mix,'stage-album',text('For you · Daily playlist','Для тебя · Плейлист дня'))
        card.get_style_context().add_class('daily-card')
        card.remove(card.get_child())
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        card.add(box)
        cover=Gtk.Overlay(halign=Gtk.Align.CENTER)
        image=Gtk.Image()
        self.artwork.load(image,(PROFILE_ASSETS/'daily-for-you.jpg').as_uri(),self.card_size,12)
        cover.add(image)
        caption=label(title,'daily-cover-title')
        font=Pango.FontDescription.from_string(caption.get_settings().get_property('gtk-font-name'))
        if family:=font.get_family():
            attrs=Pango.AttrList()
            attrs.insert(Pango.attr_family_new(family))
            caption.set_attributes(attrs)
        caption.set_halign(Gtk.Align.START);caption.set_valign(Gtk.Align.START)
        cover.add_overlay(caption);cover.set_overlay_pass_through(caption,True)
        box.pack_start(cover,False,False,0)
        box.pack_start(label(text('Daily playlist','Плейлист дня'),'stage-card-title',22),False,False,0)
        box.pack_start(label(text('From your listening','По твоим прослушиваниям'),'stage-card-subtitle',24),False,False,0)
        return card

    def render(self):
        self.rendered_key=self.key()
        self.close_editor(render=False)
        self.daily_mix_button=None
        self.hero.show();self.filters.show()
        if self.smart_import_button:self.smart_import_button.set_visible(not self.selected)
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
            self.title.set_text(title);self.subtitle.set_text(note)
        collections=[i for i in self.items if collection(i)]
        show_daily=self.open_daily_mix and self.category=='home' and not self.selected and not vk
        if collections or show_daily:
            flow=Gtk.FlowBox();flow.set_selection_mode(Gtk.SelectionMode.NONE);flow.set_homogeneous(True)
            flow.set_min_children_per_line(1);flow.set_max_children_per_line(6)
            flow.set_column_spacing(16);flow.set_row_spacing(16);flow.set_valign(Gtk.Align.START)
            if show_daily:
                self.daily_mix_button=self.daily_card()
                flow.add(self.daily_mix_button)
            for item in collections:
                b=button('',lambda value=item:self.open_collection(value),'stage-album',item['title'])
                box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
                image=Gtk.Image();image.set_halign(Gtk.Align.CENTER);self.artwork.load(image,item.get('image',''),self.card_size,12)
                box.pack_start(image,False,False,0)
                name=label(item['title'],'stage-card-title',22);name.set_line_wrap(True);name.set_lines(2)
                box.pack_start(name,False,False,0)
                box.pack_start(label(item.get('subtitle') or item.get('artist') or text('Open collection','Открыть коллекцию'),'stage-card-subtitle',24),False,False,0)
                b.remove(b.get_child());b.add(box);flow.add(b);self.album_buttons.append((b,item))
            self.content.pack_start(flow,False,False,0)
        tracks=[i for i in self.items if not collection(i)]
        context=tuple(self.songs())
        if tracks and (collections or show_daily):self.content.pack_start(label(text('TRACKS','ТРЕКИ'),'stage-section-label'),False,False,10)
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
        if not self.items and not self.busy:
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
        self.list_width=width
        dense=height<740
        if dense!=self.dense:
            self.dense=dense
            context=self.get_style_context()
            context.add_class('library-dense') if dense else context.remove_class('library-dense')
            self.set_spacing(7 if dense else 13);self.context.set_spacing(5 if dense else 9)
            self.context.get_parent().remove(self.context)
            if dense:self.filters.pack_end(self.context,False,False,4)
            else:self.pack_start(self.context,False,False,0);self.reorder_child(self.context,2)
            self.source_badge.set_visible(not dense)
            fit_art(self.hero_image,48 if dense else 68)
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
