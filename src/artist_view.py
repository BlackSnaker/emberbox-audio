"""An in-room artist journal: portrait, discography, release notes and tracks."""
import time
from concurrent.futures import ThreadPoolExecutor
from gi.repository import Gtk,Pango,GdkPixbuf,GLib
from source_picker import text
from listening_library import label,button,scroll,duration,prime_on_hover
from listening_queue import track
from discovery_panel import clear
from music_library import NAMES,snapshot
from artist_catalog import artist_ref,plain,SECTIONS,ReleaseCatalog,release_details
from credits_view import group as credit_group,label as credit_label
from recording_credits import album_people
from artist_header import ArtistBanner,BannerCache
from artist_reveal import ArtistReveal
from album_header import AlbumHeader,CSS as ALBUM_CSS
from album_opening import AlbumOpening
from track_list import RecordList,RecordRow
from editorial_reader import animations,EditorialReader,CSS as EDITORIAL_CSS
from editorial_reader import biography_preview,prose as editorial_prose
from editorial_translation import EditorialTranslator
from editorial_motion import ReaderFocus

CSS=b'''
.ember-stage .artist-stage .story-shell,
.ember-stage .artist-stage button.story-bubble {
 border-radius: 30px; padding: 9px 16px; min-height: 23px;
 color: #ffebc4; font-weight: 600; font-size: 14px;
 background-color: rgba(15,21,24,.65);
 background-image: radial-gradient(ellipse at 22% 0%,rgba(255,230,190,.25),transparent 58%),
 linear-gradient(145deg,rgba(255,249,230,.12),transparent 47%,rgba(169,220,239,.12));
 border: 1px solid rgba(255,232,189,.35); border-top-color: rgba(255,244,213,.62);
 box-shadow: inset 0 2px 4px rgba(255,250,227,.17), inset 0 -2px 5px rgba(168,222,249,.12);
 transition: 200ms ease-out;
}
.ember-stage .artist-stage button.story-bubble:hover,
.ember-stage .artist-stage button.story-bubble:focus {
 border-color: rgba(214,236,245,.62); color: #f5f9fa;
}
.ember-stage .artist-stage button.story-close {
 padding: 0; min-height: 28px; min-width: 28px; border-radius: 18px;
 color: #ffe9be; background: rgba(255,240,210,.08); border: 1px solid rgba(255,235,195,.24);
}
.ember-stage .artist-stage button.story-close:hover { background: rgba(255,215,146,.24); }
.ember-stage .artist-stage .story-scroll, .ember-stage .artist-stage .story-scroll viewport {
 background: transparent; border: none; box-shadow: none;
}
.ember-stage button.artist-pick {
 padding: 5px; border-radius: 30px; border: 1px solid rgba(255,230,188,.32);
 background-image: linear-gradient(145deg,rgba(255,238,206,.24),rgba(22,20,22,.58) 43%,rgba(255,213,146,.12));
 box-shadow: inset 0 1px 2px rgba(255,248,213,.38), 0 8px 18px rgba(0,0,0,.24);
 transition: 240ms ease-out;
}
.ember-stage button.artist-pick:hover, .ember-stage button.artist-pick:focus {
 border-color: #ffda98; box-shadow: inset 0 1px 5px #ffe2af, 0 4px 20px rgba(246,175,82,.27);
}
.ember-stage .pick-initials { font-size: 64px; color: #efc786; border-radius: 24px;
 background-image: linear-gradient(145deg,#624335,#211b25 72%); }
.ember-stage .pick-caption { border-radius: 24px; padding: 16px;
 background-image: linear-gradient(to bottom,transparent 36%,rgba(11,10,14,.32) 58%,rgba(10,9,13,.96) 100%); }
.ember-stage .pick-name { color: #fff6e3; font-size: 28px; font-weight: 800; text-shadow: 0 1px 5px #171311; }
.ember-stage .pick-small { font-size: 19px; }
.ember-stage .pick-action { color: #ffda9f; font-size: 13px; font-weight: 600; }
.ember-stage .pick-arrow { color: #ffe4ab; font-size: 21px; border-radius: 25px;
 border: 1px solid rgba(255,235,194,.5); background-color: rgba(36,28,21,.58);
 box-shadow: inset 0 2px 4px rgba(255,240,201,.24); transition: 220ms ease-out; }
.ember-stage button.artist-pick:hover .pick-arrow, .ember-stage button.artist-pick:focus .pick-arrow {
 background-color: #efbf72; color: #251b13; }
.ember-stage button.yt-tile { background: transparent; padding: 3px; border: 0; border-radius: 17px; box-shadow: none; }
.ember-stage button.yt-tile:hover, .ember-stage button.yt-tile:focus { background: rgba(253,204,130,.12); }
.ember-stage .yt-time, .ember-stage button.yt-queue {
 background: rgba(12,13,16,.82); border: 1px solid rgba(255,235,203,.36);
 box-shadow: inset 0 1px 3px rgba(255,249,230,.22); color: #fff0d6;
 margin: 10px; padding: 4px 10px; border-radius: 18px; font-size: 13px;
}
.ember-stage button.yt-queue { margin: 13px; padding: 0; min-width: 32px; min-height: 32px; font-size: 19px; }
.ember-stage button.yt-queue:hover { background: #e9bd73; color: #201707; }
.ember-stage .album-story-glass button.album-notes-button { padding: 2px; min-height: 24px; color: #efbd78; }
.ember-stage .album-medium .album-story-glass .editorial-title {font-size: 23px;}
.ember-stage .album-medium .album-story-glass .editorial-body {font-size: 13px;}
.stage-artist-hero { background-image: linear-gradient(to bottom right,rgba(76,73,49,.6),rgba(28,35,26,.55));
  border: 1px solid rgba(235,219,178,.045); border-radius: 28px; padding: 24px;
  box-shadow: inset 0 1px rgba(251,241,199,.045); }
.stage-artist-banner { background-image: linear-gradient(to bottom right,#414431,#232d23); border-radius: 28px; }
.stage-artist-banner.stage-artist-capture { background-image: none; background-color: transparent; }
.stage-artist-hero.stage-artist-banner-content { background-image: none; background-color: transparent; border: none; box-shadow: none; }
.stage-artist-name { color: #fbf1c7; font-size: 60px; font-weight: bold; letter-spacing: -1.8px; }
.stage-artist-name.stage-artist-long { font-size: 40px; letter-spacing: -1px; }
.stage-artist-name.stage-artist-display { font-size: 104px; letter-spacing: -3.5px; }
.stage-artist-name.stage-artist-display-medium { font-size: 88px; letter-spacing: -2.7px; }
.stage-artist-name.stage-artist-display-long { font-size: 64px; letter-spacing: -1.8px; }
.stage-artist-hero.stage-artist-banner-content { padding: 36px 40px; }
.stage-artist-banner-content .stage-artist-chip { font-size: 11px; padding: 5px 11px; }
.ember-stage .stage-artist-banner-content button.stage-quiet,
.ember-stage .stage-artist-banner-content button.stage-accent { font-size: 13px; padding: 11px 20px; border-radius: 23px; }
.stage-artist-kicker { color: #d4b568; font-size: 9px; letter-spacing: 2px; }
.stage-artist-summary { color: #bdae93; font-size: 12px; }
.stage-artist-prose { color: #d5c7a7; font-size: 15px; }
.stage-artist-reading { background-color: rgba(15,23,16,.38); border-radius: 22px; padding: 22px 26px; }
.stage-artist-empty { color: #bdae93; font-size: 16px; }
.ember-stage button.stage-artist-link { background: transparent; border: none; box-shadow: none;
  padding: 2px 0; color: #bdae93; border-radius: 6px; }
.ember-stage button.stage-artist-link:hover { color: #f5d68c; }
.ember-stage button.stage-artist-link:hover label { color: #f5d68c; }
.ember-stage button.stage-artist-filter { padding: 7px 12px; font-size: 11px; }
.stage-artist-section { color: #ebdbb2; font-size: 19px; font-weight: bold; }
.stage-artist-credit { color: #928374; font-size: 10px; }
.stage-artist-chip { color: #d8c491; font-size: 10px; border: 1px solid rgba(235,219,178,.09); border-radius: 12px; padding: 4px 9px; background-color: rgba(16,23,16,.28); }
.stage-overview-panel { background-image: linear-gradient(to bottom right,rgba(48,54,39,.86),rgba(25,34,25,.8));
  border: 1px solid rgba(235,219,178,.055); border-radius: 23px; padding: 16px 18px;
  box-shadow: inset 0 1px rgba(251,241,199,.04); }
.stage-feature-title { color: #fbf1c7; font-size: 25px; font-weight: bold; letter-spacing: -.5px; }
.stage-feature-caption { color: #bdae93; font-size: 11px; }
.stage-feature-action { color: #e7bf6b; font-size: 11px; font-weight: bold; }
.stage-overview-story { color: #cabc9e; font-size: 14px; }
.stage-overview-panel .stage-track-row { background-color: rgba(14,23,15,.3); border-radius: 12px; padding: 1px 5px; }
.ember-stage button.stage-feature-button { background: transparent; border: none; box-shadow: none; padding: 0; border-radius: 14px; }
.ember-stage button.stage-feature-button:hover { background-color: rgba(235,219,178,.025); }
.ember-stage button.stage-song-compact { font-size: 13px; padding: 3px 5px; min-height: 14px; }
.ember-stage button.stage-add-compact { min-height: 16px; min-width: 18px; padding: 3px 6px; font-size: 13px; }
.stage-release-type { color: #bba77b; font-size: 9px; letter-spacing: .6px; }
.ember-stage .small-screen .stage-artist-name { font-size: 30px; }
.ember-stage .small-screen .stage-artist-hero { padding: 16px; border-radius: 22px; }
.ember-stage .small-screen .stage-artist-prose { font-size: 13px; }
.stage-artist-hero.stage-artist-mini { padding: 12px 16px; }
.ember-stage .stage-artist-mini .stage-artist-name { font-size: 26px; }
.ember-stage .stage-artist-mini button.stage-accent, .ember-stage .stage-artist-mini button.stage-quiet { padding: 6px 12px; min-height: 16px; }
.ember-stage .small-screen .stage-artist-display,
.ember-stage .small-screen .stage-artist-display-medium,
.ember-stage .small-screen .stage-artist-display-long { font-size: 40px; letter-spacing: -1px; }
.ember-stage .small-screen .stage-artist-banner-content { padding: 20px 24px; }
.ember-stage .small-screen .stage-artist-banner-content button.stage-quiet,
.ember-stage .small-screen .stage-artist-banner-content button.stage-accent { font-size: 11px; padding: 8px 13px; }
.ember-stage .stage-artist-mini .stage-artist-display,
.ember-stage .stage-artist-mini .stage-artist-display-medium,
.ember-stage .stage-artist-mini .stage-artist-display-long { font-size: 34px; }
.ember-stage .stage-artist-mini.stage-artist-banner-content { padding: 16px 20px; }
.ember-stage .stage-artist-mini .stage-artist-chip { font-size: 10px; padding: 4px 8px; }
'''
CSS+=ALBUM_CSS+b'''
.album-records { padding: 5px 8px 9px; border-radius: 23px; }
.album-records .record-header { padding: 12px 16px 14px; }
.album-records row.record-row { padding: 9px 14px; border-radius: 13px; }
.album-records .record-title label { font-size: 15px; }
.album-records .record-rank { color: #b5a67f; }
.album-room-dense .album-records .record-header { padding-top: 1px; padding-bottom: 2px; }
.album-room-dense .album-records row.record-row { padding-top: 2px; padding-bottom: 2px; }
.album-room-dense .album-records .record-title label { font-size: 14px; }
.album-notes { background-color: rgba(14,22,18,.3); border: 1px solid rgba(235,219,178,.06);
  border-radius: 19px; padding: 20px 24px; }
.album-notes .stage-artist-prose { color: #d4c9ad; font-size: 14px; }
.album-imprint { padding: 10px 12px 0; }
'''

CSS+=EDITORIAL_CSS+b'''
.ember-stage .artist-stage.artist-glass-room .stage-artist-banner {background: radial-gradient(ellipse at 54% 46%,#683526,#121c20 62%); border-radius: 22px;}
.ember-stage .artist-stage.artist-glass-room .stage-artist-banner.stage-artist-capture {background: transparent;}
.ember-stage .artist-stage.artist-glass-room .stage-artist-banner-content {padding: 10px 0 10px 4px;}
.ember-stage .artist-stage.artist-glass-room .stage-artist-name {font-size: 80px; letter-spacing: -2px; color: #fff3de;}
.ember-stage .artist-stage.artist-glass-room .stage-artist-display {font-size: 80px;}
.ember-stage .artist-stage.artist-glass-room .stage-artist-display-long {font-size: 44px;}
.ember-stage .artist-stage.artist-glass-room .artist-editorial {background: transparent; box-shadow: none; border: none; padding: 14px 22px;}
.ember-stage .artist-stage.artist-glass-room .artist-editorial .editorial-body {font-family: sans-serif; font-size: 16px;}
.ember-stage .artist-stage.artist-glass-room .artist-editorial button.editorial-translate {background: transparent; padding: 2px; color: #efbd78; box-shadow: none; border: none;}
.ember-stage .artist-stage.artist-glass-room .artist-editorial button.editorial-translate:hover {color: #fff3de;}
.ember-stage .artist-stage.artist-glass-room .stage-track-row {background: transparent; border-radius: 0; border-bottom: 1px solid rgba(245,219,179,.1); padding: 3px 4px;}
.ember-stage .artist-stage.artist-glass-room button.stage-album {padding: 3px; border-radius: 13px; background: transparent;}
.ember-stage .artist-stage.artist-glass-room button.stage-album:hover {background: rgba(235,195,132,.09);}
.ember-stage .artist-stage.artist-glass-room .stage-artist-section {font-size: 22px;}
'''

NAMES_SECTION={
    'overview':('Overview','Обзор'),'discography':('All releases','Все релизы'),'albums':('Albums','Альбомы'),
    'singles':('Singles & EPs','Синглы и EP'),'compilations':('Compilations','Сборники'),
    'appears':('Appears on','Участия'),'about':('About','Об артисте'),
    'latest-release':('Releases in the spotlight','В центре внимания'),
    'top-songs':('Popular songs','Популярные песни'),
    'tracks':('Tracks','Треки'),'playlists':('Playlists','Плейлисты'),
    'featured-albums':('Essential releases','Главные релизы')}


def paragraph(value,style='stage-artist-prose'):
    result=label(plain(value),style);result.set_line_wrap(True)
    result.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR);result.set_max_width_chars(82)
    result.set_selectable(True);result.set_hexpand(True)
    return result


def masthead_height(height):
    return 360 if height>=900 else 320 if height>=800 else 248 if height>=680 else 212


class ArtistView(Gtk.Box):
    def __init__(self,service,artwork,back,accounts,search):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        self.service,self.artwork,self.go_back,self.accounts,self.search=service,artwork,back,accounts,search
        self.active=False;self.closed=False;self.request=0;self.source=service.host.source
        self.reference={};self.profile=None;self.release=None;self.release_ref=None
        self.direct_release=False
        self.section='overview';self.items=[];self.sections=[];self.choices=[];self.next_offset=None
        self.choice_timer=0;self.choice_future=None;self.choice_photo=None;self.choice_preview=None
        self.choice_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="artist-preview")
        self.cache={};self.card_size=164;self.portrait_size=184;self.busy=False;self.syncing=False
        self.backdrop=None
        self.banner_cache=BannerCache(artwork.pool)
        self.translator=EditorialTranslator();self.reader=None;self.story_open=False
        self.intro_pending=False;self.render_queued=False
        self.saved_section='overview';self.note='';self.size=None
        self.catalog=ReleaseCatalog();self.card_page=0;self.card_page_size=48
        self.wide=True;self.height=1080;self.overview_panels={};self.shelf_widgets=[]
        self.song_buttons=[];self.album_buttons=[];self.choice_buttons=[];self.filters={}
        self.release_hero=self.release_tracks=None;self.playback_key=None;self.list_width=1744
        self.notes_revealer=None;self.notes_open=False;self.album_intro_pending=False
        self.album_opening=AlbumOpening(self)
        toolbar=self.toolbar=Gtk.Box(spacing=12);toolbar.get_style_context().add_class('artist-glass-toolbar')
        self.back_button=button('‹ '+text('Back','Назад'),self.back)
        toolbar.pack_start(self.back_button,False,False,0)
        self.crumb=label(text('THE ARTIST ROOM','КОМНАТА АРТИСТА'),'stage-artist-kicker')
        toolbar.pack_start(self.crumb,True,True,0)
        self.spinner=Gtk.Spinner();toolbar.pack_end(self.spinner,False,False,0)
        self.refresh_button=button('↻',self.refresh,accessible=text('Refresh artist','Обновить артиста'))
        toolbar.pack_end(self.refresh_button,False,False,0)
        self.pack_start(toolbar,False,False,0)
        self.filter_bar=Gtk.Box(spacing=3);self.filter_bar.get_style_context().add_class('stage-nav');self.filter_bar.get_style_context().add_class('artist-glass-selector')
        self.filter_bar.set_halign(Gtk.Align.START);self.filter_bar.set_no_show_all(True)
        toolbar.pack_start(self.filter_bar,False,False,0)
        self.content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18)
        self.scroll=scroll(self.content);self.entrance=ArtistReveal(self.scroll,self.finish_intro)
        self.reader_focus=ReaderFocus(self.scroll,self.content)
        self.pack_start(self.entrance,True,True,0)
        foot=self.foot=Gtk.Box(spacing=12);foot.set_no_show_all(True)
        self.notice=label('','stage-library-note');self.notice.set_line_wrap(True);self.notice.set_lines(2)
        self.notice.show()
        foot.pack_start(self.notice,True,True,0)
        self.accounts_button=button(text('Accounts','Аккаунты'),accounts)
        self.accounts_button.set_no_show_all(True);foot.pack_end(self.accounts_button,False,False,0)
        self.pack_end(foot,False,False,0)
        self.notice.connect('notify::label',lambda *_:foot.set_visible(bool(self.notice.get_text())))
        self.unsubscribe=service.subscribe(self.changed)
        self.show_all();self.accounts_button.hide();self.filter_bar.hide()

    def cancel_choice(self):
        if self.choice_timer:
            GLib.source_remove(self.choice_timer)
            self.choice_timer=0

    def clear_choice(self):
        self.cancel_choice()
        if self.choice_future:
            self.choice_future[2].cancel()
            self.choice_future=None
        self.choice_photo=self.choice_preview=None

    def set_reference(self,ref):
        self.clear_choice()
        self.cancel_intro()
        self.intro_pending=True
        self.story_open=False
        self.request+=1;self.reference=dict(ref);self.source=self.service.host.source
        self.profile=self.release=self.release_ref=None;self.items=[];self.sections=[];self.choices=[]
        self.direct_release=False
        self.album_intro_pending=False;self.notes_open=False
        self.section='overview';self.next_offset=None;self.note=''
        self.catalog=ReleaseCatalog();self.card_page=0;self.search_only=False

    def set_release_reference(self,ref):
        self.set_reference({'name':ref.get('artist','')})
        self.direct_release=True;self.release_ref=dict(ref);self.release=dict(ref)
        self.album_intro_pending=True

    def activate(self):
        self.active=True
        self.intro_pending=True
        if self.source!=self.service.host.source:self.set_reference(artist_ref(self.service.host))
        if not self.reference:self.reference=artist_ref(self.service.host)
        if self.direct_release and self.release_ref:
            self.album_intro_pending=True;self.load('release',self.release_ref)
        elif self.profile:
            self.render()
            if self.catalog_mode():self.load_catalog()
        else:self.load('artist',self.reference)

    def deactivate(self):
        self.clear_choice()
        self.cancel_intro()
        self.reader_focus.stop()
        self.active=False;self.request+=1;self.busy=False;self.spinner.stop();self.service.cancel_browse()

    def cancel_intro(self):
        self.intro_pending=False;self.album_intro_pending=False;self.render_queued=False;self.entrance.finish();self.album_opening.finish()

    def finish_intro(self):
        if self.render_queued and self.active and not self.closed:
            self.render_queued=False;self.render()

    def back(self):
        self.cancel_intro()
        if self.direct_release:self.go_back();return
        if self.release_ref:
            self.request+=1;self.service.cancel_browse();self.busy=False;self.spinner.stop()
            self.release=self.release_ref=None;self.section=self.saved_section;self.select(self.section,force=True)
        else:self.go_back()

    def refresh(self):
        self.cancel_intro()
        if self.release_ref:self.load('release',self.release_ref,refresh=True)
        elif self.source=='apple-music' and self.section!='appears':
            self.catalog=ReleaseCatalog();self.card_page=0;self.load('artist',self.reference,refresh=True)
        elif self.section=='overview':self.load('artist',self.reference,refresh=True)
        else:self.load('artist-section',dict(self.reference,section=self.section),refresh=True)

    def select(self,section,force=False):
        if self.syncing:return
        if not force and section==self.section:
            self.syncing=True
            for key,b in self.filters.items():b.set_active(key==section)
            self.syncing=False;return
        self.cancel_intro()
        self.section=section;self.release=self.release_ref=None;self.items=[];self.next_offset=None;self.card_page=0
        if self.catalog_mode():
            self.request+=1;self.service.cancel_browse();self.busy=False;self.spinner.stop()
            self.items=self.catalog_selection();self.render();self.catalog_notice();self.load_catalog();return
        if section=='overview':
            self.request+=1;self.service.cancel_browse();self.busy=False;self.spinner.stop();self.render()
        else:self.load('artist-section',dict(self.reference,section=section))

    @staticmethod
    def choice_ref(value):
        return {'id':str(value['id']),'name':str(value.get('name') or '')}

    def prepare_choice(self,value):
        self.cancel_choice()
        generation=self.request
        ref=self.choice_ref(value)
        def prepare():
            self.choice_timer=0
            if (self.closed or not self.active or self.busy or generation!=self.request
                    or self.source!=self.service.host.source or not self.choices):
                return False
            if self.choice_future and self.choice_future[:2]==(self.source,ref):
                return False
            if self.choice_future:self.choice_future[2].cancel()
            cached=self.cache.get(self.cache_key(self.source,"artist",ref,0))
            if cached and time.monotonic()-cached[0]<900:return False
            future=self.choice_pool.submit(self.service.repository.load,
                                                   self.source,'artist','',ref,0)
            self.choice_future=(self.source,ref,future)
            return False
        self.choice_timer=GLib.timeout_add(160,prepare)

    def choose(self,ref,portrait=None):
        target=self.choice_ref(ref)
        pending=None
        if self.choice_future and self.choice_future[:2]==(self.service.host.source,target):
            pending=self.choice_future[2]
            if pending.cancel():pending=None
            self.choice_future=None
        self.set_reference(target)
        self.choice_preview=dict(ref)
        if portrait is not None and portrait.get_visible():
            self.choice_photo=(ref.get('image'),portrait.get_pixbuf())
        self.load('artist',self.reference,pending=pending)

    def open_release(self,value):
        self.cancel_intro()
        self.album_intro_pending=True;self.notes_open=False
        self.saved_section=self.section;self.release_ref=dict(value);self.release=dict(value)
        self.items=[];self.next_offset=None;self.card_page=0;self.load('release',self.release_ref)

    def catalog_mode(self):
        return self.source=='apple-music' and not self.release_ref and self.section in ('overview','discography','albums','singles','compilations')

    def catalog_selection(self):
        singles={v.get('id') for v in self.section_items('singles')}
        return self.catalog.selection(self.section,singles)

    def catalog_notice(self):
        count=len(self.catalog.items)
        if self.catalog.error:
            value=text(f'{count} releases loaded · Loading interrupted. Retry to continue.',
                f'Загружено релизов: {count} · Загрузка прервалась. Можно продолжить.')
        elif self.catalog.complete:
            value=text(f'All {count} releases supplied by Apple Music · {self.catalog.storefront.upper()}',
                f'Все релизы каталога Apple Music: {count} · {self.catalog.storefront.upper()}')
        else:
            value=text(f'Loading the complete discography… {count} releases',f'Загружаю полную дискографию… Релизов: {count}')
        self.notice.set_text(value)

    def load_catalog(self):
        """One page per worker job: transport and GTK can run between pages."""
        if self.closed or not self.active or self.busy or not self.catalog_mode() or self.catalog.complete or not (self.profile or {}).get('id'):return False
        self.request+=1;generation=self.request;source=self.source;offset=self.catalog.offset
        catalog=self.catalog;catalog.error='';self.busy=True;self.spinner.start();self.catalog_notice()
        ref=dict(self.reference,section='discography')
        if catalog.storefront:ref['storefront']=catalog.storefront
        def done(result,error):
            if self.closed or not self.active or generation!=self.request or source!=self.service.host.source:return
            self.busy=False;self.spinner.stop()
            if not error:
                try:catalog.accept(result or {},offset)
                except (ValueError,TypeError) as exc:error=exc
            if error:catalog.error=str(error)[:350]
            # Refresh only the small overview shelves, preserving top songs and
            # appearances. The complete list is retained independently of GTK.
            if not error:
                single_ids={v.get('id') for v in self.section_items('singles')}
                for name in ('albums','singles','compilations'):
                    values=catalog.selection(name,single_ids)
                    existing=next((s for s in self.sections if s.get('id')==name),None)
                    if existing is None:self.sections.append({'id':name,'items':values[:6]})
                    elif values or catalog.complete:existing.update(items=values[:6],unavailable=False)
                if self.section!='overview':self.items=self.catalog_selection()
            position=self.scroll.get_vadjustment().get_value();self.render();self.catalog_notice()
            def continue_scan():
                if generation!=self.request or not self.active or self.closed:return False
                self.scroll.get_vadjustment().set_value(position)
                if not error and not catalog.complete:self.load_catalog()
                return False
            GLib.timeout_add(100,continue_scan)
        self.service.load('artist-section',done,collection=ref,offset=offset)
        return False

    @staticmethod
    def cache_key(source,category,reference,offset):
        ident=str(reference.get('id') or '')
        lookup=() if category=='release' and ident else tuple(str(reference.get(field) or '')
            for field in ('songId','songUri','songKind','name','url'))
        return source,category,ident,lookup,reference.get('section',''),reference.get('storefront',''),offset

    def load(self,category,ref,append=False,refresh=False,pending=None):
        if self.closed or not self.active:return
        self.request+=1;generation=self.request;source=self.source
        offset=self.next_offset or 0 if append else 0
        def cache_key(reference):return self.cache_key(source,category,reference,offset)
        key=cache_key(ref)
        self.accounts_button.hide()
        def done(result,error,save=True):
            if self.closed or not self.active or generation!=self.request or source!=self.service.host.source:return
            self.busy=False;self.spinner.stop()
            if error:
                self.notice.set_text(str(error)[:350])
                self.accounts_button.set_visible(source!='soundcloud');self.render();return
            result=result or {}
            if save:entry=self.cache[key]=(time.monotonic(),result)
            self.note=str(result.get('note') or '')[:450];self.choices=result.get('choices') or []
            if not self.note and any(section.get('unavailable') for section in result.get('sections') or []):
                self.note=text('Some catalogue sections did not respond. Available music is ready; refresh to retry.',
                    'Часть каталога не ответила. Доступную музыку уже можно слушать; обнови для повтора.')
            if category=='artist':
                self.profile=result.get('artist');self.sections=result.get('sections') or []
                self.catalog.single_ids.update(v.get('id') for v in self.section_items('singles') if v.get('id'))
                if self.profile and self.profile.get('id') and source!='youtube':
                    self.reference={'id':str(self.profile['id']),'name':self.profile.get('name','')}
                    if source=='soundcloud':
                        self.reference.update(url=self.profile.get('url',''),image=self.profile.get('image',''))
                self.search_only=bool(result.get('searchOnly'))
            elif category=='release':
                self.release=result.get('release') or self.release
                if self.release and self.release.get('id'):
                    self.release_ref.update(self.release)
                    if save:self.cache[cache_key(self.release_ref)]=entry
            while len(self.cache)>24:self.cache.pop(next(iter(self.cache)))
            values=result.get('items') or []
            if append:
                seen={v.get('uri') or v.get('id') for v in self.items}
                for value in values:
                    ident=value.get('uri') or value.get('id')
                    if ident and ident not in seen:seen.add(ident);self.items.append(value)
            else:self.items=list(values)
            self.next_offset=result.get('next')
            position=self.scroll.get_vadjustment().get_value()
            self.render();self.notice.set_text(self.note)
            if not append:self.scroll.get_vadjustment().set_value(0)
            else:
                def restore():
                    if self.active and not self.closed and generation==self.request:self.scroll.get_vadjustment().set_value(position)
                    return False
                GLib.idle_add(restore)
            if category=='artist' and self.catalog_mode():self.load_catalog()
        cached=self.cache.get(key)
        if not refresh and cached and time.monotonic()-cached[0]<900:
            self.service.cancel_browse()
            done(cached[1],None,save=False);return
        if pending is not None and pending.done():
            try:result=pending.result()
            except Exception:pending=None
            else:
                done(result,None)
                return
        self.busy=True;self.spinner.start()
        self.notice.set_text(text('Opening this release…','Открываю альбом…') if category=='release' else
                            text('Opening a little more of their world…','Открываю музыкальный мир артиста…'))
        if pending is not None:
            def deliver():
                if self.closed or not self.active or generation!=self.request or source!=self.service.host.source:
                    return False
                try:result=pending.result()
                except Exception:
                    self.service.load(category,done,collection=ref,offset=offset)
                else:done(result,None)
                return False
            if pending.done():deliver()
            else:pending.add_done_callback(lambda _:GLib.idle_add(deliver))
        else:self.service.load(category,done,collection=ref,offset=offset)
        if self.busy and generation==self.request:self.render()

    def songs(self):
        use_loaded_tracks = self.release_ref or (self.source=='soundcloud' and self.section=='tracks')
        values=self.items if use_loaded_tracks else self.section_items('top-songs')
        return [v for v in values if track(v,self.source)]

    def add(self,values):
        count=self.service.add(values)
        self.notice.set_text(text(f'Added {count} to your queue',f'В очередь добавлено: {count}'))

    def changed(self):
        if self.active and self.service.error:self.notice.set_text(self.service.error)
        if self.active:self.update_playback()

    def update_playback(self):
        if not self.release_tracks:return
        state=snapshot(self.service.host)
        pending=self.service.book.current(self.source) if self.service.loading and self.service.book.active==self.source else None
        key=(self.service.host.source,state.get('id'),state.get('uri'),state.get('catalogId'),state.get('title'),state.get('artist'),state.get('playing'),state.get('valid'),pending and pending.get('entry'))
        if key==self.playback_key:return
        self.playback_key=key
        self.release_tracks.set_state(state if self.service.host.source==self.source else {},pending)

    def album_artist(self):
        value=release_details(self.release,self.release_ref,self.items);name=value.get('artist')
        if not name:return
        ref={'name':name}
        ident=value.get('artistId') or str(value.get('artistUri') or '').rsplit(':',1)[-1]
        if ident:ref['id']=str(ident)
        self.set_reference(ref);self.load('artist',ref)

    def album_participants(self):
        artists, guests = album_people(self.release or {}, self.items)
        if len(artists) < 2 and not guests:
            return
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        panel.get_style_context().add_class('ember-credit-panel')
        title = text('On this record', 'Участники альбома')
        if self.height >= 680:
            panel.pack_start(credit_label(title, 'ember-credit-title'), False, False, 0)
        spotify = self.source == 'spotify'
        if artists:
            panel.pack_start(credit_group(text('Album artists', 'Исполнители альбома'), artists,
                                           self.artwork, self.choose, grid=True, spotify=spotify), False, False, 0)
        if guests:
            caption = text('Also on these tracks', 'Также на треках') if artists else text('Track artists', 'Исполнители на треках')
            panel.pack_start(credit_group(caption, guests, self.artwork, self.choose, grid=True, spotify=spotify), False, False, 0)
        if self.height < 680:
            disclosure = Gtk.Expander(label=title)
            disclosure.add(panel)
            self.content.pack_start(disclosure, False, False, 0)
        else:
            self.content.pack_start(panel, False, False, 0)

    def album_story(self,hero,description):
        # Keep the existing reader, translation and focus behaviour for full notes.
        card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        card.get_style_context().add_class('album-story-glass')
        card.set_valign(Gtk.Align.CENTER)
        card.set_hexpand(False)
        card.pack_start(label(text('About the album','Об альбоме'),'editorial-title'),False,False,0)
        rule=Gtk.Separator();rule.get_style_context().add_class('editorial-rule')
        card.pack_start(rule,False,False,0)
        body=editorial_prose(biography_preview(" ".join(description.split())),True)
        body.set_lines(3);body.set_ellipsize(Pango.EllipsizeMode.END)
        body.set_max_width_chars(1)
        lines=Gtk.Stack()
        lines.add_named(body,'summary')
        reserve=editorial_prose('\u200b\n\u200b\n\u200b',True)
        reserve.set_selectable(False)
        lines.add_named(reserve,'height')
        card.pack_start(lines,False,False,0)
        hero.controls.remove(hero.notes_button)
        hero.notes_button.set_halign(Gtk.Align.START)
        card.pack_start(hero.notes_button,False,False,0)
        hero.content.pack_end(card,False,False,0)
        return card

    def update_notes_caption(self):
        if not self.read_button:return
        if self.album_preview:
            caption=text('Show less','Свернуть') if self.notes_open else text('Read more  ›','Читать дальше  ›')
        else:
            caption=text('About this album','Об альбоме')+('  ⌃' if self.notes_open else '  ⌄')
        self.read_button.set_label(caption)

    def toggle_album_notes(self):
        if self.notes_revealer is None:return
        self.notes_open=not self.notes_open
        if self.notes_open:self.notes_revealer.show()
        self.notes_revealer.set_reveal_child(self.notes_open)
        if self.notes_open:
            self.reader_focus.begin(self.reader,450 if Gtk.Settings.get_default().get_property('gtk-enable-animations') else 32)
        else:self.reader_focus.stop()
        self.update_notes_caption()

    def album_room(self):
        value=release_details(self.release,self.release_ref,self.items)
        value['tracks']=self.items
        value['tracks_complete']=self.next_offset is None and not self.busy
        if self.next_offset is not None:value['partial']=True
        prose=plain(value.get('description') or '')
        hero=self.release_hero=AlbumHeader(value,NAMES[self.source],self.artwork,self.artwork.pool,
            lambda:self.service.play_all(self.songs(),album=True),lambda:self.add(self.songs()),
            artist=self.album_artist if value.get('artist') else None,notes=self.toggle_album_notes if prose else None,
            width=self.list_width,height=self.height)
        self.play_all_button=hero.play_button;self.add_all_button=hero.queue_button
        self.play_all_button.set_sensitive(bool(self.songs()));self.add_all_button.set_sensitive(bool(self.songs()))
        self.read_button=hero.notes_button
        self.album_preview=None
        if prose and self.list_width>=1000 and self.height>=680:
            self.album_preview=self.album_story(hero,prose)
            self.album_preview.set_size_request(round(self.list_width*.305),-1)
        self.update_notes_caption()
        self.content.pack_start(hero,False,False,0)
        self.album_participants()
        self.notes_revealer=None
        if prose:
            self.notes_revealer=Gtk.Revealer();self.notes_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
            self.notes_revealer.set_no_show_all(True)
            self.notes_revealer.set_transition_duration(420 if Gtk.Settings.get_default().get_property('gtk-enable-animations') else 0)
            reading=self.reader=EditorialReader(prose,value.get('title') or text('Inside the record','Внутри альбома'),
                NAMES[self.source],self.translator,album=True)
            self.notes_revealer.add(reading)
            self.notes_revealer.set_reveal_child(self.notes_open);self.content.pack_start(self.notes_revealer,False,False,0)
            reading.show_all();self.notes_revealer.set_visible(self.notes_open)
            self.notes_revealer.connect('notify::child-revealed',lambda r,_p:r.hide() if not r.get_reveal_child() and not r.get_child_revealed() else None)
        if self.items:
            self.release_tracks=RecordList(album=True);context=tuple(self.songs())
            self.release_tracks.header.set_no_show_all(self.height<680)
            self.release_tracks.header.set_visible(self.height>=680)
            for i,item in enumerate(self.items):
                play=lambda v=item:self.service.play_now(v,context=context,album=True)
                row=RecordRow(item,i,self.source,self.artwork,play,None,
                    [('list-add-symbolic',text('Add to queue: ','В очередь: ')+item.get('title',''),lambda v=item:self.add([v]),bool(track(item,self.source)))],show_art=False)
                prime_on_hover(row,self.service,item);prime_on_hover(row.play_button,self.service,item)
                if not item.get('artist') or item.get('artist')==value.get('artist'):
                    row.artist_label.set_no_show_all(True);row.artist_label.hide()
                self.release_tracks.append(row);self.song_buttons.append((row.play_button,row.action_buttons[0],item))
            self.content.pack_start(self.release_tracks,False,False,0);self.release_tracks.resize(self.list_width)
        imprint=plain(value.get('copyright') or value.get('recordLabel') or '')
        if imprint:
            credit=label(imprint,'stage-artist-credit',120);credit.set_line_wrap(True);credit.get_style_context().add_class('album-imprint')
            self.content.pack_start(credit,False,False,0)

    def hero(self,value,release=False):
        shell=Gtk.Box(spacing=24);shell.get_style_context().add_class('stage-artist-hero')
        if self.portrait_size<128:shell.get_style_context().add_class('stage-artist-mini')
        image=Gtk.Image();image.set_valign(Gtk.Align.START)
        image.set_size_request(self.portrait_size,self.portrait_size)
        if release:shell.pack_start(image,False,False,0)
        names=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9);names.set_valign(Gtk.Align.CENTER);names.set_hexpand(True)
        if self.portrait_size<128:names.set_spacing(5)
        kind = text('PLAYLIST','ПЛЕЙЛИСТ') if value.get('kind')=='playlist' else (
            text('RELEASE','РЕЛИЗ') if release else text('ARTIST','АРТИСТ'))
        if release:
            names.pack_start(label(NAMES[self.source].upper()+'  /  '+kind,'stage-artist-kicker'),False,False,0)
        name=value.get('title') if release else value.get('name') or self.reference.get('name','')
        title=label(name,'stage-artist-name',28)
        if len(str(name))>28 or release:title.get_style_context().add_class('stage-artist-long')
        if not release:
            if self.list_width<1480:
                title.get_style_context().add_class('stage-artist-display-long')
            title.get_style_context().add_class('stage-artist-display-long' if len(str(name))>16 else
                'stage-artist-display-medium' if len(str(name))>8 else 'stage-artist-display')
        title.set_ellipsize(Pango.EllipsizeMode.END)
        title.set_line_wrap(True);title.set_lines(2);names.pack_start(title,False,False,0)
        meta=[]
        if release:
            meta=[value.get('artist') or (self.profile or {}).get('name',''),str(value.get('releaseDate') or '')[:10]]
            if value.get('trackCount'):meta.append(text(f"{value['trackCount']} "+('track' if value['trackCount']==1 else 'tracks'),f"Треков: {value['trackCount']}"))
        if release:
            summary=label('  ·  '.join(v for v in meta if v),'stage-artist-summary',80)
            summary.set_line_wrap(True);names.pack_start(summary,False,False,0)
        else:
            chips=Gtk.Box(spacing=7)
            for genre in (value.get('genres') or [])[:3]:chips.pack_start(label(genre,'stage-artist-chip',24),False,False,0)
            count=len(self.catalog.items) if self.catalog.pages else len(self.release_catalog())
            if count:
                caption=text(f'{count} releases',f'Релизов: {count}') if self.catalog.pages else text(f'{count} in this overview',f'Релизов в обзоре: {count}')
                chips.pack_start(label(caption,'stage-artist-chip'),False,False,0)
            names.pack_start(chips,False,False,0)
        controls=Gtk.Box(spacing=9);songs=self.songs()
        self.play_all_button=button('▶ '+text('Listen','Слушать'),lambda:self.service.play_all(self.songs()),'stage-accent')
        if not release:self.play_all_button.get_style_context().add_class('artist-play-key')
        self.add_all_button=button('+ '+text('Queue','В очередь'),lambda:self.add(self.songs()))
        self.play_all_button.set_sensitive(bool(songs));self.add_all_button.set_sensitive(bool(songs))
        controls.pack_start(self.play_all_button,False,False,0);controls.pack_start(self.add_all_button,False,False,0)
        if self.source!='youtube' or songs:
            names.pack_start(controls,False,False,3)
        shell.pack_start(names,True,True,0)
        if release:
            self.artwork.load(image,value.get('image',''),self.portrait_size,24,high_quality=True)
            self.content.pack_start(shell,False,False,0)
        else:
            height=max(192,min(305,self.height-766))
            if len(str(name))>28:height+=24
            uri=value.get('image') or next((r['image'] for r in self.release_catalog() if r.get('image')), '')
            motion=value.get('motion','') if self.source=='apple-music' else ''
            banner=ArtistBanner(shell,uri,self.banner_cache,height,True,motion_url=motion)
            if self.backdrop:banner.mount_scene(self.backdrop,self.scroll.get_vadjustment())
            self.hero_banner=banner
            def photo(pixels):
                if not banner.closed and pixels:banner.set_photo(pixels)
            if uri:
                if self.choice_photo and self.choice_photo[0]==uri:
                    photo(self.choice_photo[1])
                    if self.profile:self.choice_photo=None
                if self.profile or not self.choice_photo:
                    self.artwork.load(banner.source_image,uri,1000,0,high_quality=True,keep_aspect=True,on_loaded=photo)
            self.content.pack_start(banner,False,False,0)

    def section_items(self,key):
        return next((section.get('items') or [] for section in self.sections if section.get('id')==key),[])

    def release_catalog(self):
        values=[];seen=set()
        for section in self.sections:
            if section.get('id')=='top-songs':continue
            for item in section.get('items') or []:
                key=item.get('uri') or item.get('id')
                if key and key not in seen:seen.add(key);values.append(item)
        return values

    def panel(self):
        item=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=11)
        item.get_style_context().add_class('stage-overview-panel');item.set_hexpand(True)
        return item

    def feature(self,value):
        panel=self.panel();panel.set_size_request(390 if self.wide else -1,-1)
        panel.pack_start(label(text('A RELEASE TO STEP INTO','ПОГРУЗИСЬ В РЕЛИЗ'),'stage-artist-kicker'),False,False,0)
        b=button('',lambda:self.open_release(value),'stage-feature-button',value.get('title',''))
        box=Gtk.Box(spacing=19);cover=Gtk.Image();cover.set_valign(Gtk.Align.CENTER)
        size=148 if self.wide else 108
        self.artwork.load(cover,value.get('image',''),size,15,high_quality=True);box.pack_start(cover,False,False,0)
        words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9);words.set_hexpand(True);words.set_valign(Gtk.Align.CENTER)
        title=label(value.get('title',''),'stage-feature-title',24);title.set_line_wrap(True);title.set_lines(2)
        words.pack_start(title,False,False,0)
        meta=[]
        if value.get('releaseDate'):meta.append(str(value['releaseDate'])[:4])
        if value.get('isCompilation'):meta.append(text('Compilation','Сборник'))
        elif value.get('isSingle'):meta.append(text('Single','Сингл'))
        elif value.get('trackCount'):meta.append(text(f"{value['trackCount']} "+('track' if value['trackCount']==1 else 'tracks'),f"Треков: {value['trackCount']}"))
        if not meta and value.get('subtitle'):meta.append(value['subtitle'])
        words.pack_start(label('  ·  '.join(meta),'stage-feature-caption',36),False,False,0)
        description=plain(value.get('description'),170)
        if description:
            teaser=label(description,'stage-feature-caption',40);teaser.set_line_wrap(True);teaser.set_lines(2)
            words.pack_start(teaser,False,False,0)
        words.pack_start(label(text('Open the release','Открыть релиз')+'  ›','stage-feature-action'),False,False,6)
        box.pack_start(words,True,True,0);b.remove(b.get_child());b.add(box);panel.pack_start(b,True,True,0)
        self.album_buttons.append((b,value));return panel

    def artist_story(self):
        banner=self.hero_banner
        self.reader=EditorialReader(plain(self.profile.get('bio')),self.profile.get('name',''),
                                    NAMES[self.source],self.translator,embedded=True)
        reader=self.reader
        # Keep the text at its final width. Only the empty glass shell stretches.
        story=banner.story=Gtk.Overlay()
        banner.add_overlay(story)
        self.overview_panels['story']=story
        stack=Gtk.Stack(homogeneous=True)
        story.add(stack)
        shell=Gtk.Box()
        shell.get_style_context().add_class('story-shell')
        story.add_overlay(shell)
        story.set_overlay_pass_through(shell,True)
        shell.set_opacity(0)
        progress=float(self.story_open)
        tick=0

        def smooth(t):
            t=min(1.,max(0.,t))
            return t*t*(3.-2.*t)

        def position(_story,_shell,area):
            w,h=story.get_allocated_width(),story.get_allocated_height()
            size=bubble.get_preferred_size()[1]
            bw,bh=size.width,size.height
            area.width=round(bw+(w-bw)*smooth((progress-.10)/.62))
            area.height=round(bh+(h-bh)*smooth((progress-.15)/.61))
            area.x=w-area.width
            area.y=(h-area.height)//2
            return True

        story.connect('get-child-position',position)

        def reveal(opened):
            nonlocal tick
            self.story_open=opened
            if tick:story.remove_tick_callback(tick)
            start=progress
            target=float(opened)
            clock=story.get_frame_clock()
            began=clock.get_frame_time() if clock else 0
            duration=(440000 if opened else 380000)*abs(target-start)

            def frame(widget,clock):
                nonlocal progress,tick
                t=min(1.,max(0.,(clock.get_frame_time()-began)/duration)) if clock and duration else 1.
                progress=start+(target-start)*t
                show=progress>=.5
                name='reader' if show else 'bubble'
                if stack.get_visible_child_name()!=name:
                    stack.set_visible_child_name(name)
                    (close if show else bubble).grab_focus()
                alpha=smooth((progress-.69)/.31) if show else smooth(1.-progress/.20)
                stack.set_opacity(alpha)
                shell.set_opacity(1.-alpha)
                widget.queue_allocate()
                if t>=1:
                    tick=0
                    return False
                return True

            if clock and animations() and duration:
                tick=story.add_tick_callback(frame)
            else:frame(story,None)

        caption=text('About the artist','Об артисте')
        bubble=self.story_button=button(caption+'   ＋',lambda:reveal(True),'story-bubble',caption)
        bubble.set_halign(Gtk.Align.END)
        bubble.set_valign(Gtk.Align.CENTER)
        stack.add_named(bubble,'bubble')
        close=self.story_close=button('×',lambda:reveal(False),'story-close',
                                      text('Hide biography','Свернуть биографию'))
        close.set_valign(Gtk.Align.CENTER)
        reader.heading.pack_end(close,False,False,0)
        panel=Gtk.ScrolledWindow()
        panel.get_style_context().add_class('story-scroll')
        panel.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        panel.set_propagate_natural_height(True)
        panel.set_max_content_height(banner.minimum_height)
        panel.add(reader)
        stack.add_named(panel,'reader')
        # The shell already fades in the text, avoid a second nested fade.
        reader.connect('map',lambda *_:reader.entrance.set_transition_duration(0))
        story.show_all()
        stack.set_visible_child_name('reader' if self.story_open else 'bubble')

    def youtube_shelf(self):
        tracks=self.songs()
        head=Gtk.Box(spacing=10)
        head.pack_start(label(text('From the channel','На канале'),'stage-artist-section'),True,True,0)
        head.pack_end(button(text('Search YouTube','Поиск на YouTube')+'  ›',
            lambda:self.search(self.profile['name']),'stage-artist-link'),False,False,0)
        self.content.pack_start(head,False,False,0)
        grid=Gtk.Grid(column_homogeneous=True,column_spacing=18,row_spacing=18)
        self.content.pack_start(grid,False,False,0)
        columns=max(2,min(5,self.list_width//(220 if self.height<800 else 305)))
        width=max(144,min(440,(self.list_width-18*(columns-1))//columns-8))
        for index,value in enumerate(tracks):
            title=value['title']
            prefix=self.profile['name']+' - '
            if title.casefold().startswith(prefix.casefold()):
                title=title[len(prefix):]
            play=button('',lambda v=value:self.service.play_now(v,context=tracks),'yt-tile',title)
            prime_on_hover(play,self.service,value)
            play.remove(play.get_child())
            card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
            play.add(card)
            art=Gtk.Overlay()
            image=Gtk.Image()
            self.artwork.load(image,value['image'],width,14,wide=True)
            art.add(image)
            badge=label('▶  '+duration(value) if value.get('duration_ms') else '▶','yt-time')
            badge.set_halign(Gtk.Align.END);badge.set_valign(Gtk.Align.END)
            art.add_overlay(badge);art.set_overlay_pass_through(badge,True)
            card.pack_start(art,False,False,0)
            caption=label(title,'stage-card-title',50)
            caption.set_lines(2);caption.set_ellipsize(Pango.EllipsizeMode.END)
            card.pack_start(caption,False,False,0)
            tile=Gtk.Overlay();tile.add(play)
            add=button('+',lambda v=value:self.add([v]),'yt-queue',text('Add to queue: ','В очередь: ')+title)
            add.set_halign(Gtk.Align.END);add.set_valign(Gtk.Align.START)
            tile.add_overlay(add)
            grid.attach(tile,index%columns,index//columns,1,1)
            self.song_buttons.append((play,add,value))

    def overview(self):
        tracks=self.section_items('top-songs')
        releases=self.release_catalog()
        if not tracks and not releases and not self.busy:
            self.empty()
            return
        if not tracks and len(releases)==1:
            panel=self.feature(releases[0])
            self.content.pack_start(panel,False,False,0)
            self.overview_panels['feature']=panel
            return
        row=Gtk.Grid(column_homogeneous=True,column_spacing=20)
        self.content.pack_start(row,False,False,0)
        if tracks:
            songs=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
            row.attach(songs,0,0,4 if releases else 10,1)
            self.overview_panels['songs']=songs
            heading=Gtk.Box(spacing=8)
            title=text('Recent tracks','Свежие треки') if self.source=='soundcloud' else text('Popular tracks','Популярные треки')
            heading.pack_start(label(title,'stage-artist-section'),True,True,0)
            if self.wide:
                heading.pack_end(button(text('Play all','Слушать всё'),lambda:self.service.play_all(self.songs()),'stage-artist-link'),False,False,0)
            songs.pack_start(heading,False,False,0)
            self.track_rows(tracks[:5] if releases else tracks,songs,compact=True)
        # Pack whole categories into the first row with room for them.
        capacity=max(2,min(7,(self.list_width-16)//218))
        bands=[]
        tile=min(204,(self.list_width-16)//capacity-40)
        used=set()
        for key in ('albums','featured-albums','singles','compilations','appears','latest-release','playlists'):
            first=not self.shelf_widgets
            limit=(4 if self.wide else 3) if first and tracks else 6
            items=[]
            for item in self.section_items(key):
                uid=item.get('uri') or item.get('id')
                if uid and uid not in used:
                    items.append(item);used.add(uid)
                if len(items)==limit:break
            if not items:continue
            shelf=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
            heading=Gtk.Box(spacing=10)
            primary=first and bool(tracks)
            columns=min(capacity,len(items))
            if len(items)>capacity:
                # Balance wrapped rows, e.g. six covers become two rows of three.
                lines=(len(items)+capacity-1)//capacity
                columns=(len(items)+lines-1)//lines
            compact=not primary and columns==1
            name=text(*NAMES_SECTION[key])
            if compact and key=='latest-release':name=text('Latest release','Новый релиз')
            caption=label(name,'stage-artist-section')
            if compact:
                caption.set_ellipsize(Pango.EllipsizeMode.END)
                caption.set_max_width_chars(1)
                caption.set_tooltip_text(name)
            heading.pack_start(caption,True,True,0)
            if key in self.filters:
                all_text=text('See all','Все релизы')
                link=button('›' if compact else all_text+'  ›',lambda k=key:self.select(k),'stage-artist-link')
                link.set_tooltip_text(all_text+' · '+name)
                link.get_accessible().set_name(all_text+' · '+name)
                heading.pack_end(link,False,False,0)
            heading.set_size_request(-1,32)
            shelf.pack_start(heading,False,False,0)
            self.shelf_widgets.append(shelf)
            if primary:
                row.attach(shelf,4,0,6,1)
                edge=max(116,min(204,int(self.list_width*.6/limit)-27,self.height-self.hero_banner.minimum_height-566))
                self.cards(items,container=shelf,edge=edge)
                continue
            band=next((b for b in bands if b[1]>=columns),None)
            if band is None:
                band=[Gtk.Box(spacing=32,halign=Gtk.Align.START),capacity]
                bands.append(band)
                self.content.pack_start(band[0],False,False,6)
            band[0].pack_start(shelf,False,False,0)
            band[1]-=columns
            self.cards(items,container=shelf,edge=tile,columns=columns)

    def render(self):
        if self.entrance.busy:
            self.render_queued=True;return
        style=self.get_style_context()
        style.remove_class('artist-glass-room') if self.release_ref else style.add_class('artist-glass-room')
        preview=self.choice_preview if self.busy and not self.profile and not self.release_ref else None
        animate=False
        if self.intro_pending and (self.profile or preview) and not self.release_ref:
            self.intro_pending=False;animate=self.entrance.hold_loading()
        self.stage_layout=bool((self.profile or preview) and not self.release_ref)
        if self.stage_layout:style.add_class('artist-stage')
        else:style.remove_class('artist-stage')
        if self.filter_bar.get_parent() is self.content:
            self.content.remove(self.filter_bar)
            self.toolbar.pack_start(self.filter_bar,False,False,0)
        self.album_opening.finish();clear(self.content);clear(self.filter_bar);self.filter_bar.hide()
        self.reader_focus.stop()
        if self.reader is not None and not self.reader.closed:self.reader.destroy()
        self.story_button=self.story_close=None
        self.reader=None
        self.release_hero=self.release_tracks=None;self.notes_revealer=None;self.playback_key=None
        self.content.set_spacing((6 if self.height<680 else 12) if self.release_ref else 18)
        self.song_buttons=[];self.album_buttons=[];self.choice_buttons=[];self.filters={}
        self.overview_panels={};self.shelf_widgets=[]
        playlist = bool(self.release_ref and self.source=='soundcloud')
        self.crumb.set_text(text('PLAYLIST','ПЛЕЙЛИСТ') if playlist else (
            text('THE ALBUM ROOM','КОМНАТА АЛЬБОМА') if self.release_ref else text('THE ARTIST ROOM','КОМНАТА АРТИСТА')))
        self.refresh_button.get_accessible().set_name(text('Refresh album','Обновить альбом') if self.release_ref else text('Refresh artist','Обновить артиста'))
        if self.stage_layout:self.crumb.set_text('/     '+NAMES[self.source].upper())
        if self.release_ref:
            self.back_button.set_label('‹ '+(text('Back','Назад') if self.direct_release else text('Artist','Артист')))
            if playlist:
                value=self.release or self.release_ref
                self.hero(value,release=True)
                if value.get('description'):
                    self.content.pack_start(paragraph(value['description']),False,False,0)
                self.track_rows(self.items)
            else:
                self.album_room()
        elif self.profile:
            self.back_button.set_label('‹ '+text('Back','Назад'))
            self.hero(self.profile)
            if self.source!='youtube' or self.profile.get('bio'):
                self.artist_story()
            if self.source=='youtube' and self.songs():
                self.youtube_shelf()
            elif getattr(self,'search_only',False):
                self.content.pack_start(paragraph(self.note),False,False,0)
                self.content.pack_start(button(text('Search this name','Найти это имя'),lambda:self.search(self.profile.get('name','')),'stage-accent'),False,False,0)
            else:
                tabs=self.filter_bar
                if self.stage_layout:
                    self.content.set_spacing(10)
                    self.toolbar.remove(tabs)
                    self.content.pack_start(tabs,False,False,0)
                sections=('overview','tracks','playlists') if self.source=='soundcloud' else tuple(key for key in SECTIONS if key!='about')
                for section in sections:
                    if section=='discography' and self.source!='apple-music':continue
                    b=Gtk.ToggleButton(label=text(*NAMES_SECTION[section]));b.get_style_context().add_class('stage-tab');b.get_style_context().add_class('stage-artist-filter')
                    b.set_has_tooltip(False);b.set_active(section==self.section);b.connect('clicked',lambda _b,s=section:self.select(s))
                    tabs.pack_start(b,False,False,0);self.filters[section]=b
                for child in tabs.get_children():child.show_all()
                tabs.show()
                if self.section=='overview':
                    self.overview()
                elif self.items and self.section=='tracks':self.track_rows(self.items)
                elif self.items:self.paged_cards(self.items)
                elif not self.busy:self.empty()
        elif preview:
            self.hero(preview)
        elif self.choices:
            self.artist_choices()
        else:
            self.content.pack_start(label(self.reference.get('name') or text('Artist','Артист'),'stage-artist-name',40),False,False,0)
            self.content.pack_start(paragraph(text('Gathering the portrait, releases and stories…','Собираю портрет, релизы и истории…') if self.busy else
                text('No artist was returned. Try another recording or refresh.', 'Артист не найден. Попробуй другой трек или обнови страницу.')),False,False,0)
        if self.next_offset is not None:
            category='release' if self.release_ref else 'artist-section'
            ref=self.release_ref or dict(self.reference,section=self.section)
            more=button(text('Load more','Загрузить ещё'),lambda:self.load(category,ref,append=True))
            more.set_sensitive(not self.busy);self.content.pack_start(more,False,False,0)
        if self.catalog_mode() and self.catalog.error:
            retry=button(text('Continue loading the discography','Продолжить загрузку дискографии'),self.load_catalog)
            retry.set_sensitive(not self.busy);self.content.pack_start(retry,False,False,0)
        self.content.show_all()
        if self.release_tracks:
            self.release_tracks.resize(self.list_width)
            self.release_tracks.header.set_no_show_all(self.height<680)
            self.release_tracks.header.set_visible(self.height>=680)
        self.update_playback()
        if animate:self.entrance.begin(self.hero_banner,quick=bool(self.choice_preview))
        if self.album_intro_pending and self.release_ref and not self.busy and not playlist:
            self.album_intro_pending=False;self.album_opening.begin(self.release_hero,self.release_tracks)

    def paged_cards(self,values):
        # A large discography must not create hundreds of images/widgets on
        # every page arrival. All metadata is available; show 48 covers at once.
        pages=max(1,(len(values)+self.card_page_size-1)//self.card_page_size)
        self.card_page=min(self.card_page,pages-1)
        start=self.card_page*self.card_page_size;end=min(len(values),start+self.card_page_size)
        bar=Gtk.Box(spacing=12)
        bar.pack_start(label(text(f'Releases {start+1}–{end} of {len(values)}',f'Релизы {start+1}–{end} из {len(values)}'),'stage-artist-summary'),True,True,0)
        if pages>1:
            def turn(delta):
                self.card_page+=delta;self.render();self.scroll.get_vadjustment().set_value(0)
            prev=button('‹',lambda:turn(-1),accessible=text('Previous releases','Предыдущие релизы'))
            after=button('›',lambda:turn(1),accessible=text('Next releases','Следующие релизы'))
            prev.set_sensitive(self.card_page>0);after.set_sensitive(self.card_page<pages-1)
            bar.pack_start(prev,False,False,0);bar.pack_start(label(f'{self.card_page+1} / {pages}','stage-artist-summary'),False,False,0);bar.pack_start(after,False,False,0)
            self.catalog_next_button=after;self.catalog_prev_button=prev
        self.content.pack_start(bar,False,False,0);self.cards(values[start:end])

    def empty(self):
        message = text('Nothing public in this section yet.','В этом разделе пока нет публичных записей.') if self.source=='soundcloud' else text(
            'No releases supplied in this section. Explore another chapter.',
            'В этом разделе источник не передал релизы. Загляни в другую главу.')
        self.content.pack_start(paragraph(message,'stage-artist-empty'),False,False,18)

    def artist_choices(self):
        count=len(self.choices)
        columns=min(count,6,max(2,self.list_width//278))
        if count>columns and count%columns==1 and columns>3:
            columns-=1
        edge=min((self.list_width-48)//columns-36, max(184,round(self.height*.46)),
                 490 if count<=2 else 360 if count<=4 else 260)
        heading=label(text('Whose world shall we open?','Чей мир откроем?'),'stage-library-title')
        heading.set_halign(Gtk.Align.CENTER)
        self.content.pack_start(heading,False,False,0)
        grid=Gtk.Grid(column_spacing=22,row_spacing=20,column_homogeneous=True,
                      halign=Gtk.Align.CENTER,margin_top=4,margin_bottom=20)
        self.content.pack_start(grid,False,False,0)
        for i,value in enumerate(self.choices):
            name=str(value.get('name') or text('Artist','Артист'))
            b=Gtk.Button()
            b.get_style_context().add_class('artist-pick')
            b.get_accessible().set_name(name)
            b.portrait=None
            b.connect('clicked',lambda btn,v=value:self.choose(v,btn.portrait))
            b.connect('enter-notify-event',lambda _,event,v=value:self.prepare_choice(v))
            b.connect('leave-notify-event',lambda *_:self.cancel_choice())
            face=Gtk.Overlay()
            b.add(face)
            initials=''.join(word[0] for word in name.split()[:2]).upper()
            fallback=label(initials,'pick-initials')
            fallback.set_xalign(.5)
            fallback.set_size_request(edge,edge)
            face.add(fallback)
            if value.get('image'):
                portrait=b.portrait=Gtk.Image()
                portrait.set_no_show_all(True)
                face.add_overlay(portrait)
                face.set_overlay_pass_through(portrait,True)
                self.artwork.load(portrait,value['image'],edge,24,high_quality=True,
                                  on_loaded=lambda pixels,img=portrait:img.show())
            shade=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            shade.get_style_context().add_class('pick-caption')
            face.add_overlay(shade)
            face.set_overlay_pass_through(shade,True)
            row=Gtk.Box(spacing=8)
            shade.pack_end(row,False,False,0)
            info=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
            row.pack_start(info,True,True,0)
            title=label(name,'pick-name')
            title.set_line_wrap(True);title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR);title.set_lines(2)
            if edge<330:title.get_style_context().add_class('pick-small')
            title.set_ellipsize(Pango.EllipsizeMode.END)
            info.pack_start(title,False,False,0)
            hint=label(value.get('subtitle') or text('Open artist','Открыть артиста'),'pick-action')
            hint.set_ellipsize(Pango.EllipsizeMode.END)
            info.pack_start(hint,False,False,0)
            arrow=label('→','pick-arrow')
            arrow.set_xalign(.5)
            arrow.set_valign(Gtk.Align.CENTER)
            side=38 if edge>=260 else 30
            arrow.set_size_request(side,side)
            row.pack_end(arrow,False,False,0)
            grid.attach(b,i%columns,i//columns,1,1)
            self.choice_buttons.append((b,value))
        from dj_view import BubbleEntrance
        entrance=BubbleEntrance(grid,portraits=True)
        cards=[button for button,_ in self.choice_buttons[:12]]
        grid.connect('map',lambda *_:entrance.start(cards))

    def cards(self,values,container=None,edge=None,columns=None):
        if columns:
            flow=Gtk.Grid(column_spacing=16,row_spacing=14,column_homogeneous=True)
        else:
            flow=Gtk.FlowBox();flow.set_selection_mode(Gtk.SelectionMode.NONE);flow.set_homogeneous(True)
            flow.set_min_children_per_line(1);flow.set_max_children_per_line(min(8,max(1,len(values))));flow.set_column_spacing(14);flow.set_row_spacing(14)
        for index,value in enumerate(values):
            title=str(value.get('title') or '')
            b=button('',lambda v=value:self.open_release(v),'stage-album',title)
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
            image=Gtk.Image();image.set_halign(Gtk.Align.CENTER)
            self.artwork.load(image,value.get('image',''),edge or self.card_size,12,high_quality=True)
            if edge:
                box.set_halign(Gtk.Align.CENTER)
                box.set_size_request(edge,-1)
            box.pack_start(image,False,False,0)
            title_label=label(title,'stage-card-title',22);title_label.set_line_wrap(True);title_label.set_lines(2)
            if edge:title_label.set_ellipsize(Pango.EllipsizeMode.END)
            box.pack_start(title_label,False,False,0)
            meta=str(value.get('releaseDate') or '')[:4] or value.get('subtitle') or text('Explore the release','Открыть релиз')
            if value.get('isSingle'):meta+='  ·  '+text('SINGLE','СИНГЛ')
            elif value.get('isCompilation'):meta+='  ·  '+text('COMPILATION','СБОРНИК')
            box.pack_start(label(meta,'stage-release-type',24),False,False,0)
            b.remove(b.get_child());b.add(box)
            if columns:
                title_label.set_max_width_chars(1)
                box.get_children()[-1].set_max_width_chars(1)
                flow.attach(b,index%columns,index//columns,1,1)
            else:flow.add(b)
            self.album_buttons.append((b,value))
        (container if container is not None else self.content).pack_start(flow,False,False,0)

    def track_rows(self,values,container=None,compact=False):
        context=tuple(v for v in values if track(v,self.source))
        for i,value in enumerate(values):
            row=Gtk.Box(spacing=10);row.get_style_context().add_class('stage-track-row')
            row.pack_start(label(f'{i+1:02}','stage-row-number'),False,False,4 if compact else 9)
            image=Gtk.Image()
            cover=value.get('image','')
            size,radius=(30,6) if compact else (42,7)
            if self.source=='soundcloud' and not cover and value.get('url'):
                from soundcloud_artist import track_artwork
                self.artwork.load(image,value['url'],size,radius,resolve_url=track_artwork)
            else:
                self.artwork.load(image,cover,size,radius)
            row.pack_start(image,False,False,0)
            names=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=1)
            play=button(value.get('title',''),lambda v=value:self.service.play_now(v,context=context),'stage-song')
            prime_on_hover(play,self.service,value)
            play.get_child().set_xalign(0);play.get_child().set_line_wrap(True);play.get_child().set_line_wrap_mode(Pango.WrapMode.WORD_CHAR);play.get_child().set_max_width_chars(65)
            play.get_style_context().add_class('stage-card-title');names.pack_start(play,False,False,0)
            if compact:play.get_style_context().add_class('stage-song-compact')
            else:names.pack_start(label(value.get('artist',''),'stage-card-subtitle',65),False,False,5)
            row.pack_start(names,True,True,0);row.pack_start(label(duration(value),'stage-card-subtitle'),False,False,0)
            add=button('+',lambda v=value:self.add([v]),'stage-add',text('Add to queue: ','В очередь: ')+value.get('title',''))
            if compact:add.get_style_context().add_class('stage-add-compact')
            valid=bool(track(value,self.source));play.set_sensitive(valid);add.set_sensitive(valid)
            row.pack_end(add,False,False,0)
            (container if container is not None else self.content).pack_start(row,False,False,0);self.song_buttons.append((play,add,value))

    def resize(self,width,height):
        self.wide=width>=1200;self.height=height;self.crumb.set_visible(self.wide)
        self.toolbar.set_halign(Gtk.Align.FILL if self.wide else Gtk.Align.START)
        if width<1450:self.get_style_context().add_class('artist-narrow')
        else:self.get_style_context().remove_class('artist-narrow')
        self.list_width=max(640,width-2*max(24,min(88,int(width*.047))))
        dense=height<680
        self.set_spacing(6 if dense else 10)
        self.get_style_context().add_class('album-room-dense') if dense else self.get_style_context().remove_class('album-room-dense')
        if self.release_tracks:self.release_tracks.resize(self.list_width)
        if self.release_hero:self.release_hero.resize(self.list_width,height)
        size=(max(116,min(164,(width-160)//7-26)),88 if height<680 else 128 if height<800 else 164,self.wide,masthead_height(height),self.list_width>=900,self.list_width>=1000,height>=680, width//32,height//32)
        if self.size==size:return
        self.cancel_intro()
        self.size=size;self.card_size,self.portrait_size=size[:2]
        if self.active:self.render()

    def close(self):
        self.choice_pool.shutdown(wait=False,cancel_futures=True)
        self.deactivate();self.closed=True;self.entrance.close();self.unsubscribe();self.cache.clear();self.banner_cache.clear();self.translator.close()
