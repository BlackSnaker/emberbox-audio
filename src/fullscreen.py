"""An immersive Grunesphism listening room, separate from the desktop widget."""
import sys
import math
import time
from bisect import bisect_left
from functools import lru_cache
import numpy as np
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango
from artwork import Artwork
from platforms.images import CoverImage
from smoked_glass import INK as GLASS_INK, backdrop as glass_backdrop
from cover_tint import cover_color, BASE_COLOR
from hardware_controls import MuteToggle, VolumeKnob
from podcast_view import PodcastView, CSS as PODCAST_CSS
from nixie_spectrum import NixieSpectrum
from tube_meter import TubeMeter
from stage_reveal import StageReveal
from source_picker import SourcePicker, text
from lyrics import LyricsClient, YANDEX_SOURCE, active_line, yandex_recording
from cover_sources import AppleMotion, apple_page
from motion_artwork import MotionCover
from motion_surface import MotionSurface
from music_library import MusicService, snapshot, youtube_item
from listening_queue import track
from yandex_panel import wave_description,playlist_wave_context
from listening_library import LibraryView,QueueView,CSS as LIBRARY_CSS
from quality_badge import QualityBadge,CSS as QUALITY_CSS
from credits_view import TrackCredits,CSS as CREDITS_CSS
from karaoke import KaraokeView,CSS as KARAOKE_CSS
from artist_catalog import artist_ref,album_ref
from album_shelf import AlbumRoom
from artist_view import ArtistView,CSS as ARTIST_CSS
from artist_glass import CSS as ARTIST_GLASS_CSS
from dj_service import DJService
from dj_view import DJView,CSS as DJ_CSS
from profile_view import ProfileView,CSS as PROFILE_CSS
from daily_mix_view import DailyMixView,CSS as DAILY_MIX_CSS
from smart_import_view import SmartImportView,CSS as SMART_IMPORT_CSS
from playlist_transfer_view import PlaylistTransferView, CSS as PLAYLIST_TRANSFER_CSS
from flow_control import FlowControl,CSS as FLOW_CSS
from cover_change import CoverChange
from cover_pause import CoverPause
from favorite_button import FavoriteButton,CSS as FAVORITE_CSS
from mashup_view import MashupView,CSS as MASHUP_CSS
from header_glass import GlassNavigation,SearchLensIntro,CSS as GLASS_CSS


CSS = b'''
window.ember-stage { background-color: #171b18; color: #ebdbb2;
  border: none; border-radius: 0; box-shadow: none; padding: 0; margin: 0; background-image: none; }
window.ember-stage overlay, .stage-gl { border: none; border-radius: 0; box-shadow: none; padding: 0; }
window.ember-stage.stage-opening { background-color: transparent; }
.stage-opening-card { background-color: #2c2c29; border-radius: 26px; }
.ember-stage { font-family: 'Noto Sans'; }
.ember-stage button, .ember-stage button:focus { outline-style: none; outline-width: 0; transition-duration: 0ms; transition-delay: 0ms; }
.stage-brand { color: #fbf1c7; font-size: 17px; font-weight: bold; letter-spacing: 4px; }
.stage-overline { color: #a89984; font-size: 9px; letter-spacing: 2px; }
.stage-dot { color: #d79921; font-size: 10px; }
.ember-stage button.stage-quiet {
  background-color: rgba(255,241,206,0.025); background-image: none; min-height: 18px; min-width: 0;
  border: 1px solid rgba(255,241,206,0.045); border-radius: 18px;
  box-shadow: none; color: #bdae93; font-size: 11px; padding: 8px 13px;
}
.ember-stage button.stage-quiet:hover { background-color: rgba(255,241,206,0.055); color: #fbf1c7; }
.ember-stage button.stage-exit { border-radius: 16px; min-width: 21px; font-size: 17px; padding: 5px 10px; }
.listen-rim {background-image: radial-gradient(ellipse 32% 98% at 15% 0%,rgba(255,230,179,.8),transparent 100%),radial-gradient(ellipse 65% 24% at 17% 0%,white,transparent 100%);}
.ember-stage .listen-spread .stage-art-shell {
 padding: 2px; border-radius: 25px; border: 1px solid rgba(255,215,174,.42);
 box-shadow: inset 0 1px 3px rgba(255,245,206,.48),0 0 20px rgba(255,151,82,.12),0 15px 32px rgba(0,0,0,.4);
}
.ember-stage .listen-spread .stage-track-title {font-size: 51px; letter-spacing: -1.6px; color: #fff3dc;}
.ember-stage .listen-spread .stage-artist {font-size: 24px; color: #ffefd7; font-weight: bold;}
.ember-stage .listen-spread .stage-album {font-size: 17px; color: #d3bca4;}
.ember-stage .listen-kicker {font-size: 12px; letter-spacing: 3px; color: #f0bf78;}
.ember-stage .listen-next {padding: 20px 28px; margin: 14px 5px 8px; border-radius: 32px;
 background-color: rgba(15,17,19,.54);
 background-image: radial-gradient(ellipse at 4% 0%,rgba(253,171,111,.23),transparent 56%),radial-gradient(ellipse at 90% 100%,rgba(119,193,215,.12),transparent 42%),linear-gradient(to bottom,rgba(255,241,208,.105),transparent 14%,transparent 84%,rgba(225,229,255,.045));
 border: 1px solid rgba(246,219,196,.28);border-top-color: rgba(255,221,182,.76);
 box-shadow: inset 0 2px 4px rgba(255,217,180,.2),inset -1px -2px 4px rgba(155,215,238,.18),0 4px 8px rgba(0,0,0,.22);}
.ember-stage .listen-spread .listen-actions button:not(.ember-heart) {
 padding: 5px 16px; min-height: 31px; border-radius: 25px; color: #ffefd7; font-size: 14px;
 background-color: rgba(32,27,24,.44);
 background-image: linear-gradient(to bottom,rgba(255,235,201,.13),transparent 55%,rgba(255,224,193,.045));
 border: 1px solid rgba(255,224,190,.22); border-top-color: rgba(255,234,201,.42);
 box-shadow: inset 0 1px 3px rgba(255,238,211,.11);}
.ember-stage .listen-spread .listen-actions button:hover {background-color: rgba(227,170,102,.2);}
.ember-stage .listen-dense .listen-actions button:not(.ember-heart) {padding: 3px 7px; min-height: 26px; font-size: 12px;}
.listen-next-title {font-size: 22px; color: #ffedd3; font-weight: bold;}
.ember-stage button.listen-row {padding: 9px 2px; background: transparent; border: none; border-top: 1px solid rgba(255,231,201,.13); border-radius: 0; box-shadow: none;}
.ember-stage button.listen-row:hover {background: rgba(255,227,192,.07);}
.listen-song {font-size: 17px; color: #fff3df; font-weight: bold;}
.listen-by {font-size: 14px; color: #d1bba4;}
.ember-stage .listen-dense .stage-track-title {font-size: 30px;}
.ember-stage .listen-dense .stage-artist {font-size: 18px;}
.ember-stage .listen-dense .listen-next {padding: 8px 16px; margin-top: 5px; border-radius: 22px;}
.ember-stage .listen-dense button.listen-row {padding: 4px 2px;}
.ember-stage .listen-dense .listen-next-title {font-size: 16px;}
.ember-stage .listen-dense .listen-song {font-size: 14px;}
.ember-stage .listen-dense .listen-by {font-size: 12px;}
.stage-art-shell {
  padding: 9px; border-radius: 30px;
  background-color: rgba(17,21,17,0.6);
  box-shadow: 0 18px 48px rgba(0,0,0,0.35), inset 0 1px 0 rgba(255,241,206,0.08);
}
.stage-track-title { color: #fbf1c7; font-size: 34px; font-weight: bold; letter-spacing: -1px; }
.stage-artist { color: #bdae93; font-size: 17px; }
.stage-album { color: #928374; font-size: 11px; }
.ember-stage button.stage-album-link { background: transparent; border: none; box-shadow: none;
  padding: 0; min-height: 0; min-width: 0; border-radius: 5px; }
.ember-stage button.stage-album-link:hover label { color: #f5d68c; }
.stage-lyrics-heading { color: #bdae93; font-size: 10px; letter-spacing: 2px; }
.stage-lyric-scroll, .stage-lyric-scroll viewport { background-color: transparent; border: none; }
.stage-lyric-scroll scrollbar { background-color: transparent; }
.stage-lyric-scroll scrollbar slider { background-color: rgba(189,174,147,0.22); min-width: 3px; border-radius: 4px; }
.ember-stage button.stage-line {
  background-color: transparent; background-image: none; border: none; box-shadow: none;
  border-radius: 8px; padding: 14px 0; color: #6f7568;
  font-size: 30px; font-weight: bold; letter-spacing: -0.5px;
  text-shadow: 0 0 20px rgba(250,189,47,0);
  transition-property: color, text-shadow; transition-duration: 360ms;
  transition-timing-function: ease-in-out;
}
.ember-stage button.stage-line:hover { color: #bdae93; }
.ember-stage button.stage-line.stage-line-past { color: #929a83; }
.ember-stage button.stage-line.stage-line-active {
  color: #fff0c3; text-shadow: 0 0 20px rgba(250,189,47,0.16);
}
.stage-empty-title { color: #d5d4b8; font-size: 42px; font-weight: bold; letter-spacing: -1px; }
.stage-empty-note { color: #928374; font-size: 13px; }
.stage-provider { color: #928374; font-size: 10px; }
.ember-stage link { color: #a89984; }
.ember-stage button.stage-provider label { color: #a89984; }
.stage-console {
  border: 1px solid rgba(255,241,206,0.025); border-radius: 26px;
  background-image: linear-gradient(to bottom right, rgba(55,58,46,0.66), rgba(28,32,25,0.85));
  box-shadow: 0 10px 28px rgba(0,0,0,0.15), inset 0 1px 0 rgba(255,241,206,0.045);
  padding: 12px 22px;
}
.ember-stage button.stage-transport {
  color: #ebdbb2; font-size: 22px; padding: 12px; border: none; border-radius: 28px;
  min-width: 25px; min-height: 25px;
  background-image: linear-gradient(to bottom right, #363a2e, #24291f);
  box-shadow: -2px -2px 6px rgba(255,241,206,0.04), 4px 5px 9px rgba(0,0,0,0.24);
}
.ember-stage button.stage-transport:hover { color: #fabd2f; }
.ember-stage button.stage-play {
  background-image: linear-gradient(to bottom right, #ffda73, #e5aa2b); color: #282828;
  border-radius: 33px; min-width: 37px; min-height: 37px; font-size: 24px;
  box-shadow: -2px -2px 9px rgba(255,214,120,0.1), 4px 5px 12px rgba(0,0,0,0.25), inset 0 1px 0 #ffe9a3;
}
.ember-stage button.stage-play:hover { color: #282828; background-image: linear-gradient(to bottom right, #ffe299, #edb23b); }
.ember-stage button.stage-transport:active { box-shadow: inset 2px 3px 6px rgba(0,0,0,0.23); }
.ember-stage button.stage-transport:disabled { color: #646b59; }
.ember-stage scale { padding: 7px 0; }
.ember-stage scale trough { min-height: 4px; background-color: #151c16; border: none; border-radius: 4px; box-shadow: inset 0 1px 3px rgba(0,0,0,0.45); }
.ember-stage scale highlight { min-height: 4px; background-image: linear-gradient(to right, #b98231, #f2be57); border-radius: 4px; }
.ember-stage scale slider { background-image: none; background-color: #e8be69; border: none; box-shadow: none; min-width: 9px; min-height: 9px; }
.stage-time { color: #a89984; font-family: 'Noto Sans Mono'; font-size: 10px; }
.ember-stage button.hardware-toggle { background-image: none; background-color: transparent; border: none; box-shadow: none; padding: 0; }
.ember-stage .small-screen .stage-track-title { font-size: 25px; }
.ember-stage .small-screen button.stage-line { font-size: 24px; padding: 10px 0; }
.ember-stage .small-screen .stage-empty-title { font-size: 32px; }
.ember-stage .small-screen .stage-artist { font-size: 14px; }
.ember-stage .short-screen .stage-console { padding: 8px 18px; }
'''


def clock_text(seconds):
    value=max(0,int(seconds))
    return f'{value//60}:{value%60:02d}'


def label(value, style, wrap=False):
    item=Gtk.Label(label=value)
    item.set_xalign(0)
    if style:item.get_style_context().add_class(style)
    item.set_line_wrap(wrap)
    item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    return item


@lru_cache(maxsize=4)
def background(width,height,color,christmas=False,nocturne=False,mirrorball=False,velvet=False,psychedelic=False,smoked_glass=False,cosmos=False,listen=False):
    if cosmos:
        from cosmos_theme import backdrop
        return backdrop(width,height)
    if smoked_glass:
        return glass_backdrop(width,height)
    if psychedelic:
        pixels=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,False,8,1,1)
        pixels.fill(0x12141bff)
        return pixels.scale_simple(width,height,GdkPixbuf.InterpType.BILINEAR)
    if velvet:
        from velvet_art import cloth
        w,h,raw=cloth(width,height)
        image=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(raw),GdkPixbuf.Colorspace.RGB,False,8,w,h,w*3)
        return image.scale_simple(width,height,GdkPixbuf.InterpType.BILINEAR)
    if mirrorball:
        from mirror_art import room
        return room(width,height)
    # A small cached gradient avoids rasterising tens of thousands of SVG
    # pattern elements. NumPy does the work outside GTK; upscale only once.
    ratio=min(1.,640/max(width,height))
    w,h=max(1,round(width*ratio)),max(1,round(height*ratio))
    x=np.linspace(0,1600,w,dtype=np.float32)[None,:]
    y=np.linspace(0,1000,h,dtype=np.float32)[:,None]
    accent=np.array([max(26,min(140,67+(value-base)*8)) for value,base in zip(color,BASE_COLOR)],dtype=np.float32)
    first=np.maximum(0.,1.-np.sqrt(((x-340)/940)**2+((y-350)/780)**2))[...,None]*.58
    second=np.maximum(0.,1.-np.sqrt(((x-1480)/680)**2+((y-90)/720)**2))[...,None]*.16
    pixels=np.array((27,33,27),dtype=np.float32)*(1-first)+accent*first
    pixels=pixels*(1-second)+np.array((158,114,56),dtype=np.float32)*second
    vignette=(y/1000*.65)[...,None]
    pixels=pixels*(1-vignette)+np.array((12,18,14),dtype=np.float32)*vignette
    if listen and not christmas and not nocturne:
        base=np.array([15,14,15],dtype=np.float32)
        tint=np.clip(46+(np.array(color,dtype=np.float32)-BASE_COLOR)*12,2,170)
        halo=np.exp(-((x-460)/525)**2-((y-345)/495)**2)[...,None]
        pixels=base+halo*tint+second*np.array([80,42,12],dtype=np.float32)
    if christmas:
        # A fixed-size, subtle pine/candlelight field. The cover retains a
        # little influence without washing the seasonal palette away.
        green=np.array((18,39,29),dtype=np.float32)
        warmth=np.maximum(0.,1.-np.sqrt(((x-1180)/760)**2+((y-160)/610)**2))[...,None]*.27
        pixels=pixels*.22+green*.78
        pixels=pixels*(1-warmth)+np.array((150,104,56),dtype=np.float32)*warmth
        pixels=pixels*(1-vignette*.5)+np.array((8,20,15),dtype=np.float32)*vignette*.5
    elif nocturne:
        # A fixed, quiet material with just a trace of cover pigment. Keep
        # bright/blue artwork from turning the dark room into a blue flood.
        base=np.array((15,17,17),dtype=np.float32)
        tint=np.clip(np.asarray(color,dtype=np.float32)-BASE_COLOR,-9,9)*.20
        ember=np.maximum(0.,1.-np.sqrt(((x-1180)/1050)**2+((y-130)/870)**2))[...,None]
        reflected=np.maximum(0.,1.-np.sqrt(((x-370)/850)**2+((y-390)/740)**2))[...,None]
        pixels=base+ember*np.array((7,5,3),dtype=np.float32)+reflected*(np.array((3,3,2),dtype=np.float32)+tint)
        pixels=pixels*(1-vignette*.25)+np.array((9,10,10),dtype=np.float32)*vignette*.25
    raw=np.clip(pixels,0,255).astype(np.uint8).tobytes()
    image=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(raw),GdkPixbuf.Colorspace.RGB,False,8,w,h,w*3)
    return image.scale_simple(width,height,GdkPixbuf.InterpType.BILINEAR)


class FullscreenPlayer:
    def __init__(self,host):
        self.host=host
        self.owns_music=not hasattr(host,'music')
        self.music=getattr(host,'music',None) or MusicService(host)
        self.page='playing';self.nav_sync=False
        self.artist_return='playing'
        self.visible=False;self.closed=False;self.timer=0;self.tick=0
        self.lyrics_visible=False
        self.dismiss_pending=False
        self.track=None;self.art_key=None;self.art_size=380;self.palette=BASE_COLOR;self.bg_key=None;self.layout_size=None
        self.last_position=None;self.anchor=time.monotonic();self.position=0.
        self.levels=[0.]*9;self.velocities=[0.]*9;self.frame_time=None
        self.current_line=-2;self.line_buttons=[];self.line_labels=[];self.lyric_state=None
        self.lyric_scroll_motion=None;self.manual_until=0.;self.pending_center=False;self.snap_lyrics=False;self.last_fade=0.
        self.artwork=Artwork()
        self.lyrics=LyricsClient(self.on_lyrics)
        self.window=Gtk.Window(title='Emberbox Audio · '+text('Listening room','Комната прослушивания'))
        self.window.set_name('emberbox-listening-room')
        self.window.get_style_context().add_class('ember-stage')
        self.window.set_decorated(False)
        visual=self.window.get_screen().get_rgba_visual()
        if visual:self.window.set_visual(visual)
        self.window.set_default_size(1280,800)
        self.window.set_type_hint(Gdk.WindowTypeHint.NORMAL)
        self.window.connect('delete-event',lambda *_args:(self.dismiss(),True)[1])
        self.window.connect('key-press-event',self.on_key)
        provider=Gtk.CssProvider();provider.load_from_data(CSS+LIBRARY_CSS+QUALITY_CSS+KARAOKE_CSS+ARTIST_CSS+DJ_CSS+FLOW_CSS+FAVORITE_CSS+MASHUP_CSS+PODCAST_CSS+CREDITS_CSS+PROFILE_CSS+DAILY_MIX_CSS+SMART_IMPORT_CSS+PLAYLIST_TRANSFER_CSS)
        Gtk.StyleContext.add_provider_for_screen(self.window.get_screen(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION+5)
        self.provider=provider
        self.glass_provider=Gtk.CssProvider();self.glass_provider.load_from_data(GLASS_CSS+ARTIST_GLASS_CSS)
        Gtk.StyleContext.add_provider_for_screen(self.window.get_screen(),self.glass_provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION+20)
        overlay=Gtk.Overlay();overlay.add(Gtk.Box());self.window.add(overlay)
        self.background=Gtk.Image();self.background.set_halign(Gtk.Align.FILL);self.background.set_valign(Gtk.Align.FILL)
        overlay.add_overlay(self.background);overlay.set_overlay_pass_through(self.background,True)
        self.layout=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18)
        self.layout.set_halign(Gtk.Align.FILL);self.layout.set_valign(Gtk.Align.FILL)
        overlay.add_overlay(self.layout)
        header=Gtk.Overlay();self.header=header
        header.get_style_context().add_class('stage-header-glass')
        self.header_layout=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8);header.add(self.header_layout)
        toolbar=Gtk.Box(spacing=8);self.toolbar=toolbar;self.header_layout.pack_start(toolbar,False,False,0)
        wordmark=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3);self.wordmark=wordmark
        wordmark.pack_start(label('EMBER','stage-brand'),False,False,0)
        self.edition_label=label(text('CLASSIC','КЛАССИКА'),'stage-overline')
        self.edition_label.set_line_wrap(True);self.edition_label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.edition_label.set_width_chars(1);self.edition_label.set_max_width_chars(72)
        wordmark.pack_start(self.edition_label,False,False,0)
        toolbar.pack_start(wordmark,False,False,0)
        toolbar.pack_start(Gtk.Box(),True,True,0)
        navigation=Gtk.Box(spacing=2);navigation.get_style_context().add_class('stage-nav')
        navigation.get_style_context().add_class('stage-top-nav')
        navigation.set_halign(Gtk.Align.CENTER);self.page_tabs={}
        for key,name in [('playing',text('Listening','Слушать')),('library',text('Collection','Коллекция')),('room',text('Room','Комната')),('queue',text('Queue','Очередь')),('podcasts',text('Podcasts','Подкасты')),('dj','DJ'),('mashup',text('Mashups','Мешапы')),('karaoke',text('Karaoke','Караоке'))]:
            b=Gtk.ToggleButton(label=name);b.get_style_context().add_class('stage-tab');b.set_has_tooltip(False)
            b.connect('clicked',lambda _b,k=key:self.show_page(k) if not self.nav_sync else None)
            navigation.pack_start(b,False,False,0);self.page_tabs[key]=b
        self.track_search=Gtk.Button.new_from_icon_name('system-search-symbolic',Gtk.IconSize.MENU)
        self.track_search.set_always_show_image(True)
        self.track_search.get_style_context().add_class('stage-tab')
        search_name=text('Search tracks','Поиск треков')
        self.track_search.set_tooltip_text(search_name)
        self.track_search.get_accessible().set_name(search_name)
        self.track_search.connect('clicked',self.show_search_lens)
        self.search_lens=Gtk.Popover.new(self.track_search)
        self.search_lens.set_position(Gtk.PositionType.BOTTOM)
        self.search_lens.get_style_context().add_class('ember-search-lens')
        self.search_bar=Gtk.Box(spacing=6)
        self.search_input=Gtk.SearchEntry(max_length=200, width_chars=1)
        self.search_hint=Gtk.Label(label=text("Track, artist or album","Трек, исполнитель или альбом"),xalign=0,margin_start=36,ellipsize=Pango.EllipsizeMode.END)
        self.search_hint.set_no_show_all(True)
        self.search_input.connect('changed',self.search_edited)
        self.search_input.get_accessible().set_name(search_name)
        self.search_input.connect('activate',self.submit_search)
        self.search_input.connect('stop-search',lambda *_:self.search_lens.popdown())
        field=Gtk.Overlay()
        field.add(self.search_input)
        field.add_overlay(self.search_hint)
        field.set_overlay_pass_through(self.search_hint,True)
        self.search_bar.pack_start(field,True,True,0)
        go=Gtk.Button(label='→',valign=Gtk.Align.CENTER)
        go.get_accessible().set_name(text('Search','Найти'))
        go.connect('clicked',self.submit_search)
        self.search_bar.pack_end(go,False,False,0)
        panel=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.pack_start(self.search_bar,False,False,0)
        self.search_results=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.pack_start(self.search_results,False,False,0)
        panel.get_style_context().add_class('search-shell')
        self.search_intro=SearchLensIntro(panel)
        self.search_lens.add(self.search_intro)
        self.search_intro.show()
        panel.show_all()
        self.search_serial=self.search_delay=0
        self.search_job=self.search_process=None
        self.search_matches=[]
        self.search_lens.connect('unmap',self.stop_search_lens)
        navigation.pack_start(self.track_search,False,False,0)
        self.glass_navigation=GlassNavigation(navigation)
        self.navigation_row=Gtk.Box()
        self.glass_navigation.set_halign(Gtk.Align.CENTER)
        header.add_overlay(self.glass_navigation)
        if sys.platform == 'darwin':
            self.glass_navigation.connect('size-allocate', self.fit_navigation)
        self.navigation_row.set_no_show_all(True)
        self.header_layout.pack_end(self.navigation_row,False,False,0)
        self.lyrics_button=self.button(text('Lyrics','Текст песни'),self.toggle_lyrics,'stage-quiet')
        self.lyrics_button.set_valign(Gtk.Align.CENTER)
        toolbar.pack_start(self.lyrics_button,False,False,0)
        self.source_button=self.button('',self.show_sources,'stage-quiet')
        toolbar.pack_start(self.source_button,False,False,0)
        self.profile_button=Gtk.ToggleButton()
        profile_icon=Gtk.Image.new_from_icon_name('avatar-default-symbolic',Gtk.IconSize.MENU)
        self.profile_button.set_image(profile_icon);self.profile_button.set_always_show_image(True)
        self.profile_button.set_valign(Gtk.Align.CENTER)
        self.profile_button.get_style_context().add_class('stage-quiet')
        self.profile_button.get_style_context().add_class('profile-toggle')
        self.profile_button.get_accessible().set_name(text('Your profile','Твой профиль'))
        self.profile_button.set_tooltip_text(text('Your profile','Твой профиль'))
        self.profile_button.connect('clicked',lambda *_:self.show_page('profile') if not self.nav_sync else None)
        toolbar.pack_start(self.profile_button,False,False,0)
        self.settings_button=self.button('',self.show_settings,'stage-quiet','stage-exit')
        settings_icon=Gtk.Image.new_from_icon_name('emblem-system-symbolic',Gtk.IconSize.MENU)
        settings_icon.set_pixel_size(16);self.settings_button.set_image(settings_icon)
        self.settings_button.set_always_show_image(True)
        self.settings_button.set_valign(Gtk.Align.CENTER)
        self.settings_button.get_accessible().set_name(text('Player settings','Настройки плеера'))
        toolbar.pack_start(self.settings_button,False,False,0)
        self.exit_button=self.button('↙',self.dismiss,'stage-quiet','stage-exit')
        self.source_button.set_valign(Gtk.Align.CENTER)
        self.exit_button.set_valign(Gtk.Align.CENTER)
        self.exit_button.get_accessible().set_name(text('Return to desktop · Esc','Вернуться на рабочий стол · Esc'))
        toolbar.pack_end(self.exit_button,False,False,0)
        self.layout.pack_start(header,False,False,0)
        self.body=Gtk.Box(spacing=66)
        self.body.set_valign(Gtk.Align.CENTER)
        self.left=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        self.left.set_halign(Gtk.Align.START);self.left.set_valign(Gtk.Align.CENTER)
        art_shell=Gtk.Box();self.art_shell=art_shell;art_shell.get_style_context().add_class('stage-art-shell')
        art_shell.set_halign(Gtk.Align.CENTER)
        art_layers=Gtk.Overlay();art_shell.pack_start(art_layers,False,False,0)
        self.cover=CoverImage();art_layers.add(self.cover)
        self.motion_image=MotionSurface();self.motion_image.set_no_show_all(True)
        art_layers.add_overlay(self.motion_image);art_layers.set_overlay_pass_through(self.motion_image,True)
        self.motion=MotionCover(self.motion_image)
        self.motion_url=''
        self.motion_lookup=AppleMotion(self.on_motion)
        self.cover_pause=CoverPause(self.artwork.pool)
        art_layers.add_overlay(self.cover_pause);art_layers.set_overlay_pass_through(self.cover_pause,True)
        self.cover_change=CoverChange(self,art_layers)
        self.left.pack_start(art_shell,False,False,0)
        self.metadata=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        self.metadata_scroll=Gtk.ScrolledWindow()
        self.metadata_scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        self.metadata_scroll.set_propagate_natural_height(True)
        self.metadata_scroll.set_shadow_type(Gtk.ShadowType.NONE)
        self.metadata_scroll.get_style_context().add_class('stage-lyric-scroll')
        self.metadata_scroll.add(self.metadata)
        self.left.pack_start(self.metadata_scroll,False,False,0)
        self.favorite=FavoriteButton(self.music.favorites,40)
        self.favorite.set_halign(Gtk.Align.START);self.favorite.set_valign(Gtk.Align.CENTER)
        self.favorite.set_margin_start(9)
        self.metadata.pack_start(self.favorite,False,False,0)
        self.title=label('','stage-track-title',True)
        self.title.set_width_chars(1)
        self.metadata.pack_start(self.title,False,False,0)
        self.artist=label('','stage-artist',True);self.artist.set_width_chars(1)
        self.artist_button=self.button('',self.open_artist,'stage-artist-link')
        artist_line=Gtk.Box(spacing=7);artist_line.pack_start(self.artist,True,True,0)
        artist_line.pack_end(label('›','stage-album'),False,False,0)
        self.artist_button.remove(self.artist_button.get_child());self.artist_button.add(artist_line)
        self.metadata.pack_start(self.artist_button,False,False,0)
        self.album=label('','stage-album',True);self.album.set_width_chars(1)
        self.album_button=self.button('',self.open_album,'stage-album-link')
        album_line=Gtk.Box(spacing=6);album_line.pack_start(self.album,True,True,0)
        album_line.pack_end(label('›','stage-album'),False,False,0)
        self.album_button.remove(self.album_button.get_child());self.album_button.add(album_line)
        self.metadata.pack_start(self.album_button,False,False,0)
        self.credit_row=Gtk.Box(spacing=6,halign=Gtk.Align.CENTER)
        self.credits=TrackCredits(host,self.artwork)
        self.credits.button.set_no_show_all(True)
        self.quality=QualityBadge()
        self.credit_row.pack_start(self.quality,False,False,0)
        self.credit_row.pack_start(self.credits.button,False,False,0)
        self.metadata.pack_start(self.credit_row,False,False,0)
        self.credit_row.get_style_context().add_class('listen-actions')
        self.quick_lyrics=self.button(text('Lyrics','Текст песни'),self.toggle_lyrics,'stage-quiet')
        self.quick_lyrics.set_valign(Gtk.Align.CENTER)
        self.credit_row.pack_start(self.quick_lyrics,False,False,0)
        self.rim_light=0.
        self.rim=Gtk.Box(halign=Gtk.Align.FILL,valign=Gtk.Align.START)
        self.rim.get_style_context().add_class('listen-rim')
        self.rim.set_size_request(-1,10)
        self.rim.set_margin_start(22);self.rim.set_margin_end(22)
        art_layers.add_overlay(self.rim);art_layers.set_overlay_pass_through(self.rim,True)
        self.spread=None
        self.now_label=label(text('NOW PLAYING','СЕЙЧАС ИГРАЕТ'),'listen-kicker')
        self.metadata.pack_start(self.now_label,False,False,0)
        self.metadata.reorder_child(self.now_label,0)
        self.up_next=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        self.up_next.get_style_context().add_class('listen-next')
        head=Gtk.Box(spacing=10)
        head.pack_start(label(text('Up next','Дальше в очереди'),'listen-next-title'),True,True,0)
        self.queue_link=self.button(text('Full queue  ›','Вся очередь  ›'),lambda:self.show_page('queue'),'stage-artist-link')
        head.pack_end(self.queue_link,False,False,0)
        self.up_next.pack_start(head,False,False,0)
        self.next_rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.up_next.pack_start(self.next_rows,False,False,0)
        self.metadata.pack_start(self.up_next,False,False,0)
        self.next_key=None
        self.body.pack_start(self.left,False,False,0)
        right=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=14)
        self.right=right
        heading=Gtk.Box(spacing=10)
        self.lyric_heading=label(text('WORDS, IN YOUR RHYTHM','СТРОКИ В ТВОЁМ РИТМЕ'),'stage-lyrics-heading')
        heading.pack_start(self.lyric_heading,True,True,0)
        self.follow=self.button(text('Follow','Следовать'),self.follow_lyrics,'stage-quiet')
        heading.pack_end(self.follow,False,False,0)
        right.pack_start(heading,False,False,0)
        self.lyric_stack=Gtk.Stack();self.lyric_stack.set_hhomogeneous(False);self.lyric_stack.set_vhomogeneous(False);self.lyric_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.lyric_stack.set_transition_duration(450)
        self.lyrics_scroll=Gtk.ScrolledWindow();self.lyrics_scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        self.lyrics_scroll.get_style_context().add_class('stage-lyric-scroll')
        self.lyrics_scroll.set_overlay_scrolling(True)
        self.lyrics_scroll.connect('scroll-event',self.on_manual_scroll)
        self.lyrics_scroll.get_vscrollbar().connect('button-press-event',self.on_manual_scroll)
        self.lines_box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
        self.lines_box.set_margin_top(50);self.lines_box.set_margin_bottom(80)
        self.lyrics_scroll.add(self.lines_box)
        self.lyric_stack.add_named(self.lyrics_scroll,'lines')
        empty=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=20)
        empty.set_valign(Gtk.Align.CENTER)
        empty.pack_start(label('∿','stage-empty-title'),False,False,0)
        self.empty_title=label('','stage-empty-title',True);empty.pack_start(self.empty_title,False,False,0)
        self.empty_note=label('','stage-empty-note',True);empty.pack_start(self.empty_note,False,False,0)
        self.retry_button=self.button(text('Try again','Попробовать ещё'),self.retry_lyrics,'stage-quiet')
        self.retry_button.set_halign(Gtk.Align.START);empty.pack_start(self.retry_button,False,False,0)
        self.lyric_stack.add_named(empty,'empty')
        right.pack_start(self.lyric_stack,True,True,0)
        foot=Gtk.Box(spacing=10)
        self.lyric_note=label('','stage-provider');foot.pack_start(self.lyric_note,True,True,0)
        self.credit=Gtk.LinkButton.new_with_label('https://lrclib.net/','LRCLIB ↗')
        self.credit.set_has_tooltip(False);self.credit.get_style_context().add_class('stage-provider')
        foot.pack_end(self.credit,False,False,0);right.pack_start(foot,False,False,0)
        self.body.pack_start(right,True,True,0)
        self.pages=Gtk.Stack();self.pages.set_hhomogeneous(False);self.pages.set_vhomogeneous(False)
        self.pages.set_transition_type(Gtk.StackTransitionType.NONE)
        self.pages.add_named(self.body,'playing')
        self.library_view=LibraryView(self.music,self.artwork,self.open_accounts,self.open_artist,self.show_album,
                                     open_daily_mix=self.open_daily_mix,open_smart_import=lambda:self.show_page('smart-import'),
                                     saved_imports=lambda:self.smart_import.store.playlists,
                                     transfer_playlist=lambda ident:self.smart_import.open_transfer(ident))
        self.album_shelf=AlbumRoom(self.music,self.artwork,self.show_album)
        self.queue_view=QueueView(self.music,self.artwork,self.open_artist)
        self.pages.add_named(self.library_view,'library');self.pages.add_named(self.queue_view,'queue')
        self.pages.add_named(self.album_shelf,'room')
        self.podcasts=PodcastView(self.host,self.artwork,self.open_accounts)
        self.pages.add_named(self.podcasts,'podcasts')
        self.artist_view=ArtistView(self.music,self.artwork,lambda:self.show_page(self.artist_return),self.open_accounts,self.search_artist)
        self.pages.add_named(self.artist_view,'artist')
        self.dj=DJService(self.music);self.dj_view=DJView(self.dj,self.artwork,self.open_accounts,self.open_artist)
        self.pages.add_named(self.dj_view,'dj')
        self.profile=ProfileView(self.dj,self.artwork,self.open_daily_mix,self.open_favourites,self.open_artist,
                                 self.show_album,self)
        self.pages.add_named(self.profile,'profile')
        self.daily_return='profile'
        self.daily_mix=DailyMixView(self.dj,self.artwork,lambda:self.show_page(self.daily_return),self.open_artist)
        self.pages.add_named(self.daily_mix,'daily-mix')
        self.smart_import=SmartImportView(self.music,self.artwork,self.dj.brain,lambda:self.show_page('library'),self.open_playlist_transfer)
        self.transfer_view=None
        self.pages.add_named(self.smart_import,'smart-import')
        self.karaoke=KaraokeView(self);self.pages.add_named(self.karaoke,'karaoke')
        self.mashups=MashupView(self);self.pages.add_named(self.mashups,'mashup')
        self.pages.set_visible_child_name('playing')
        self.layout.pack_start(self.pages,True,True,0)
        footer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10);self.footer=footer
        self.playing_caption=label('','stage-library-note',True);self.playing_caption.set_width_chars(1)
        self.playing_caption.set_no_show_all(True);footer.pack_start(self.playing_caption,False,False,0)
        self.album_mode=Gtk.Box(spacing=9)
        self.album_mode_text=label('','record-format-label')
        self.album_mode_text.set_ellipsize(Pango.EllipsizeMode.END)
        self.album_mode.pack_start(self.album_mode_text,True,True,0)
        self.album_mode.pack_end(self.button(text('Exit album mode','Выйти из режима'),self.music.exit_album,'stage-tab'),False,False,0)
        self.return_to_room=self.button(text('Back to the turntable','Вернуться к проигрывателю'),self.reopen_album_room,'stage-accent')
        self.return_to_room.set_no_show_all(True)
        self.album_mode.pack_end(self.return_to_room,False,False,0)
        self.album_mode.show_all();self.album_mode.set_no_show_all(True)
        footer.pack_start(self.album_mode,False,False,0)
        self.yandex_controls=Gtk.Box(spacing=12);self.yandex_controls.set_no_show_all(True)
        self.yandex_wave_status=label('','stage-library-note',True)
        self.yandex_wave_status.set_ellipsize(Pango.EllipsizeMode.END)
        self.yandex_controls.pack_start(self.yandex_wave_status,True,True,0)
        self.track_wave_button=self.button('≈ '+text('Wave from current track','Волна по текущему треку'),self.track_wave,'stage-tab')
        self.yandex_controls.pack_end(self.track_wave_button,False,False,0)
        self.playlist_wave_button=self.button('≈ '+text('Playlist wave','Волна по плейлисту'),self.playlist_wave,'stage-tab')
        self.yandex_controls.pack_end(self.playlist_wave_button,False,False,0)
        self.personal_wave_button=self.button('≈ '+text('My Wave','Моя волна'),lambda:self.music.start_yandex_wave(),'stage-tab')
        self.yandex_controls.pack_end(self.personal_wave_button,False,False,0)
        for child in self.yandex_controls.get_children():child.show()
        footer.pack_start(self.yandex_controls,False,False,0)
        progress=Gtk.Box(spacing=14)
        self.elapsed=label('0:00','stage-time');progress.pack_start(self.elapsed,False,False,0)
        self.progress=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,1,.1)
        self.progress.set_draw_value(False);self.progress.set_hexpand(True)
        self.progress.connect('change-value',self.on_seek);progress.pack_start(self.progress,True,True,0)
        self.total=label('0:00','stage-time');progress.pack_end(self.total,False,False,0)
        footer.pack_start(progress,False,False,0)
        console=Gtk.Box(spacing=28);self.console=console;console.get_style_context().add_class('stage-console')
        spectrum_box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        spectrum_box.set_hexpand(True);spectrum_box.set_halign(Gtk.Align.START)
        self.equalizer=NixieSpectrum(fixed_canvas=True);self.equalizer.set_compact(True)
        spectrum_box.pack_start(self.equalizer,False,False,0)
        caption=label(text('●  LIVE SOUND','●  ЖИВОЙ ЗВУК'),'stage-overline');caption.set_halign(Gtk.Align.CENTER)
        spectrum_box.pack_start(caption,False,False,0)
        self.flow_control=FlowControl(self.music.flow);self.flow_control.set_halign(Gtk.Align.CENTER)
        spectrum_box.pack_start(self.flow_control,False,False,0)
        console.pack_start(spectrum_box,True,True,0)
        transport=Gtk.Box(spacing=17);transport.set_valign(Gtk.Align.CENTER)
        self.previous_button=self.button('⏮',lambda:self.action('previous'),'stage-transport')
        self.play_button=self.button('Ⅱ',lambda:self.action('toggle'),'stage-transport','stage-play')
        self.next_button=self.button('⏭',lambda:self.action('next'),'stage-transport')
        for b in (self.previous_button,self.play_button,self.next_button):transport.pack_start(b,False,False,0)
        # Align playback controls with the artwork, independently of the
        # different natural widths of the spectrum and volume controls.
        console.set_center_widget(transport)
        volume_box=Gtk.Box(spacing=8);volume_box.set_hexpand(True);volume_box.set_halign(Gtk.Align.END)
        volume_box.set_valign(Gtk.Align.CENTER)
        self.mute=MuteToggle(self.toggle_mute);self.mute.set_compact(True)
        volume_box.pack_start(self.mute,False,False,0)
        self.volume_meter=TubeMeter()
        volume_box.pack_start(self.volume_meter,False,False,0)
        self.knob=VolumeKnob(self.set_volume,large=True)
        volume_box.pack_start(self.knob,False,False,0)
        console.pack_end(volume_box,True,True,0)
        footer.pack_start(console,False,False,0)
        self.layout.pack_end(footer,False,False,0)
        self.reveal=StageReveal(self.window,self.background,self.layout,self.cover,art_shell,
                               self.cover_change.current_art)
        overlay.add_overlay(self.reveal);overlay.set_overlay_pass_through(self.reveal,True)
        self.appearance=getattr(host,'appearance',None)
        self.theme_unsubscribe=None;self.winter_surface=None
        if self.appearance:
            self.appearance.bind_audio(host)
            self.winter_surface=self.appearance.attach(self.window,overlay,stage=True)
            self.winter_surface.snow.set_targets(lambda:[self.art_shell,self.console,self.source_button,self.settings_button,self.exit_button])
            self.winter_surface.glass.set_rim_targets(((art_shell,'cover'),(console,'console'),(navigation,'pill')))
            self.winter_surface.glass.attach_stage_background(self.background)
            self.reveal.current_background=self.winter_surface.glass.reveal_background
            self.theme_unsubscribe=self.appearance.subscribe(self.theme_changed)
            self.theme_changed()
        self.profile_backdrop=Gtk.Box()
        self.profile_backdrop.get_style_context().add_class('profile-backdrop')
        profile_backdrop_index=overlay.child_get_property(self.layout,'index')
        overlay.add_overlay(self.profile_backdrop)
        overlay.set_overlay_pass_through(self.profile_backdrop,True)
        overlay.reorder_overlay(self.profile_backdrop,profile_backdrop_index)
        portrait=Gtk.Image(valign=Gtk.Align.START)
        from artist_header import ArtistField
        field=ArtistField()
        field.controls=(self.source_button,self.settings_button,self.profile_button,self.exit_button,navigation)
        field.set_no_show_all(True)
        overlay.add_overlay(field)
        overlay.set_overlay_pass_through(field,True)
        overlay.reorder_overlay(field,overlay.child_get_property(self.layout,'index'))
        portrait.artist_field=field
        portrait.set_no_show_all(True)
        overlay.add_overlay(portrait)
        overlay.set_overlay_pass_through(portrait,True)
        overlay.reorder_overlay(portrait,overlay.child_get_property(self.layout,'index'))
        self.artist_view.backdrop=portrait
        self.window.connect("configure-event",self.artist_allocation)
        self.album_shelf.cue.mount_controls(
            self.equalizer,lambda:self.action('toggle'),self.set_volume,self.toggle_mute)
        self.album_shelf.mount_room(overlay,self.set_album_room)
        self.source_picker=SourcePicker(self.select_source,lambda:None,self.open_accounts)
        self.layout.show_all()
        self.set_lyrics_visible(False)
        self.music_unsubscribe=self.music.subscribe(self.music_changed)
        self.music_changed()
        self.follow.hide();self.retry_button.hide()

    def set_album_room(self, visible):
        if self.winter_surface:
            for surface in (self.winter_surface.snow,self.winter_surface.mirror,self.winter_surface.psychedelic,self.winter_surface.glass,self.winter_surface.starlight):
                surface.set_suspended(visible)
        self.background.set_visible(not visible)
        self.layout.set_visible(not visible)
        if visible:
            self.update()
        else:
            self.music_changed()

    def reopen_album_room(self):
        if not self.album_shelf.can_return():return
        if self.page!='room':self.show_page('room',force=True)
        self.album_shelf.return_to_record()

    def theme_changed(self):
        if self.closed:return
        if getattr(self,'applied_theme',None)==self.appearance.theme:return
        self.applied_theme=self.appearance.theme
        self.glass_navigation.finish()
        edition=text('WINTER GLOW','ТЁПЛОЕ РОЖДЕСТВО') if self.appearance.christmas else (
            text('COSMOS','КОСМОС') if self.appearance.cosmos else
            text('SMOKED GLASS','ДЫМЧАТОЕ СТЕКЛО') if self.appearance.smoked_glass else
            text('SLOW CURRENT','ТИХОЕ ТЕЧЕНИЕ') if self.appearance.psychedelic else
            text('VELVET JAZZ','БАРХАТНЫЙ ДЖАЗ') if self.appearance.velvet else
            text('MIRRORBALL','ЗЕРКАЛЬНЫЙ ЗАЛ') if self.appearance.mirrorball else
            text('NOCTURNE','ТЁПЛАЯ НОЧЬ') if self.appearance.nocturne else
            text('CLASSIC','КЛАССИКА'))
        self.edition_label.set_text(edition)
        self.layout_size=None
        # Discard the preceding theme's gradient immediately. Its replacement
        # is baked asynchronously; transitions meanwhile use the selected ink.
        tone=(6,8,24) if self.appearance.cosmos else GLASS_INK if self.appearance.smoked_glass else (18,20,27) if self.appearance.psychedelic else (27,13,20) if self.appearance.velvet else (12,16,21) if self.appearance.mirrorball else (18,20,20) if self.appearance.nocturne else (18,34,28) if self.appearance.christmas else (23,27,24)
        ink=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,True,8,1,1)
        ink.fill((tone[0]<<24)|(tone[1]<<16)|(tone[2]<<8)|255);self.background.set_from_pixbuf(ink)
        self.bg_key=None;self.paint_background()

    def button(self,value,callback,*styles):
        b=Gtk.Button(label=value)
        for style in styles:b.get_style_context().add_class(style)
        b.set_has_tooltip(False)
        b.connect('clicked',lambda _b:callback())
        return b

    def refresh_next(self):
        if not self.spread:return
        source=self.host.source
        book=self.music.book
        audio=getattr(self.host,'podcast_audio',None)
        podcast=bool(audio and audio.enabled)
        self.queue_link.set_visible(not podcast)
        if podcast:
            key=('podcast',id(audio.queue),audio.index,self.next_limit,self.next_edge)
        else:
            key=(id(book),book.revision,source,book.indices[source],self.music.album_listening,self.next_limit,self.next_edge)
        if key==self.next_key:return
        self.next_key=key
        self.layout_size=None
        for row in self.next_rows.get_children():row.destroy()
        if podcast:
            start=audio.index+1
            pending=enumerate(audio.queue[start:start+self.next_limit], start)
        else:
            pending=book.upcoming(source)[:self.next_limit]
        for index,item in pending:
            def play(i=index,expected=key):
                if podcast:
                    if audio.enabled and self.next_key==expected and id(audio.queue)==expected[1]:
                        audio.play(audio.queue[i])
                    return
                if self.next_key==expected and self.host.source==source and not self.music.album_listening:
                    self.music.start(i)
            row=self.button('',play,'listen-row')
            row.set_sensitive((podcast or not self.music.album_listening) and item.get('playable',True))
            row.get_accessible().set_name(item.get('title','')+' · '+item.get('artist',''))
            row.remove(row.get_child())
            line=Gtk.Box(spacing=15);row.add(line)
            art=Gtk.Image();line.pack_start(art,False,False,0)
            self.artwork.load(art,item.get('image',''),self.next_edge,9)
            names=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3,valign=Gtk.Align.CENTER)
            for field,style in (('title','listen-song'),('artist','listen-by')):
                part=label(item.get(field,'') or '—',style)
                part.set_ellipsize(Pango.EllipsizeMode.END);part.set_max_width_chars(1)
                names.pack_start(part,False,False,0)
            line.pack_start(names,True,True,0)
            secs=int(item.get('duration_ms') or 0)//1000
            line.pack_end(label(f'{secs//60}:{secs%60:02}' if secs else '','listen-by'),False,False,0)
            self.next_rows.pack_start(row,False,False,0)
        if podcast and not self.next_rows.get_children():
            self.next_rows.pack_start(self.button(text('Browse podcasts','Выбрать подкаст'),lambda:self.show_page('podcasts'),'stage-quiet'),False,False,6)
        elif not pending:
            self.next_rows.pack_start(self.button(text('+  Choose music','＋  Выбрать музыку'),lambda:self.show_page('library'),'stage-quiet'),False,False,6)
        self.next_rows.show_all()

    def listen_layout(self,spread):
        if self.spread==spread:return
        self.spread=spread
        style=self.body.get_style_context()
        (style.add_class if spread else style.remove_class)('listen-spread')
        self.left.set_orientation(Gtk.Orientation.HORIZONTAL if spread else Gtk.Orientation.VERTICAL)
        self.art_shell.set_valign(Gtk.Align.CENTER)
        self.metadata_scroll.set_valign(Gtk.Align.CENTER)
        self.favorite.get_parent().remove(self.favorite)
        target=self.credit_row if spread else self.metadata
        target.pack_start(self.favorite,False,False,0)
        target.reorder_child(self.favorite,0)
        self.favorite.set_margin_start(0 if spread else 9)
        for part in (self.now_label,self.up_next,self.quick_lyrics,self.rim):
            part.set_no_show_all(not spread);part.set_visible(spread)
        if spread:self.up_next.show_all();self.rim.set_opacity(.32)
        self.metadata_scroll.get_vadjustment().set_value(0)

    def music_changed(self):
        self.cover_change.queue_changed()
        source=self.host.source
        self.refresh_next()
        count=len(self.music.book.upcoming(source))
        self.page_tabs['queue'].set_label(text('Queue','Очередь')+(f' · {count}' if count else ''))
        self.album_mode.set_visible(self.music.album_listening)
        self.return_to_room.set_visible(self.album_shelf.can_return())
        if self.music.album_listening:
            index=self.music.book.indices[source]+1
            total=len(self.music.book.queues[source])
            self.album_mode_text.set_text(text('Full album','Альбом целиком')+f'  ·  {index}/{total}  ·  '+self.music.album_title)
        self.nav_sync=True
        selected_page=self.page
        if selected_page in ('smart-import','playlist-transfer'):selected_page='library'
        for key,b in self.page_tabs.items():b.set_active(key==selected_page)
        self.profile_button.set_active(self.page=='profile')
        self.nav_sync=False

    def show_page(self,page,force=False):
        if not force and (self.reveal.active or page==self.page):
            self.music_changed();return
        self.library_view.deactivate();self.queue_view.deactivate();self.artist_view.deactivate()
        self.album_shelf.deactivate()
        if self.page=='smart-import':self.smart_import.cancel()
        if self.page=='dj':self.dj_view.deactivate()
        if self.page=='profile':self.profile.deactivate()
        if self.page=='karaoke':self.karaoke.deactivate()
        if self.page=='mashup':self.mashups.deactivate()
        self.page=page;self.pages.set_visible_child_name(page)
        self.paint_background()
        context=self.window.get_style_context()
        context.add_class('profile-visible') if page=='profile' else context.remove_class('profile-visible')
        if page!='playing':self.cover_change.cancel();self.cover_pause.reset()
        self.lyrics_button.set_no_show_all(page!='playing');self.lyrics_button.set_visible(page=='playing')
        self.playing_caption.set_visible(page!='playing')
        if page=='library':self.library_view.activate()
        elif page=='room':self.album_shelf.activate()
        elif page=='queue':self.queue_view.activate()
        elif page=='artist':self.artist_view.activate()
        elif page=='dj':self.dj_view.activate()
        elif page=='profile':self.profile.activate()
        elif page=='daily-mix':self.daily_mix.prepare()
        elif page=='smart-import':self.smart_import.activate()
        elif page=='podcasts':self.podcasts.activate()
        elif page=='karaoke':self.track=None;self.karaoke.activate()
        elif page=='mashup':self.mashups.activate()
        else:self.track=None
        if page not in ('playing','karaoke'):
            self.lyrics.set_track('','');self.motion.set_playing(False)
        if page=='karaoke':self.motion.set_playing(False)
        self.music_changed()
        if page in self.page_tabs:self.glass_navigation.select(self.page_tabs[page])
        elif page in ('smart-import','playlist-transfer'):self.glass_navigation.select(self.page_tabs['library'])
        else:
            self.glass_navigation.finish();self.glass_navigation.current=None
        if self.visible:self.update()

    def open_playlist_transfer(self,playlist,return_page):
        if self.closed or self.reveal.active:return
        if self.transfer_view:
            self.transfer_view.destroy()
        view=PlaylistTransferView(playlist,self.smart_import.store,self.host,self.smart_import.export_pool,self.artwork,
                                  lambda:self.show_page(return_page),self.smart_import.transfer_saved,self.open_accounts)
        self.transfer_view=view
        self.pages.add_named(view,'playlist-transfer')
        allocation=self.window.get_allocation()
        view.resize(self.layout.get_allocated_width(),allocation.height)
        self.show_page('playlist-transfer',force=True)

    def open_artist(self,item=None):
        if self.reveal.active:return
        if self.page!='artist':self.artist_return=self.page if self.page in ('playing','library','room','queue','dj','profile','daily-mix') else 'playing'
        self.artist_view.set_reference(artist_ref(self.host,item))
        self.show_page('artist',force=True)

    def youtube_login_needed(self):
        h=self.host
        audio=getattr(h,'youtube',None)
        return (h.source=='youtube' and getattr(h,'youtube_mode',None)=='native' and
                getattr(audio,'failed',False) and getattr(audio,'login_required',False) and
                not getattr(getattr(h,'podcast_audio',None),'enabled',False))

    def open_album(self):
        if self.youtube_login_needed():
            self.host.accounts.connect('youtube')
            return
        ref=album_ref(self.host)
        if not ref:return
        source=self.host.source
        if not self.visible:
            self.open()
            def after_open():
                if self.closed or not self.visible or self.host.source!=source:return False
                if self.reveal.active:return True
                self.show_album(ref);return False
            GLib.timeout_add(40,after_open)
        elif not self.reveal.active:self.show_album(ref)

    def show_album(self,ref):
        if self.page!='artist':self.artist_return=self.page if self.page in ('playing','library','room','queue','dj') else 'playing'
        self.artist_view.set_release_reference(ref)
        self.show_page('artist',force=True)

    def search_artist(self,name):
        self.show_page('library');self.library_view.entry.set_text(name[:200]);self.library_view.search()

    def open(self):
        if self.closed:return
        if self.visible:
            if self.dismiss_pending:
                self.reveal.finish();self.dismiss_pending=False;self.update()
            self.window.present()
            return
        self.set_lyrics_visible(False)
        self.show_page('playing',force=True)
        self.cover_change.reset()
        self.visible=True
        self.suspend_desktop_visuals(True)
        self.current_line=-2;self.last_position=None;self.frame_time=None;self.manual_until=0.
        display=self.host.window.get_display()
        native=self.host.window.get_window()
        monitor=display.get_monitor_at_window(native) if native else display.get_primary_monitor()
        quartz = sys.platform == 'darwin'
        if quartz:
            from platforms.macos import landscape
            monitor = landscape(display)
        if monitor:
            geometry=monitor.get_geometry()
            if quartz:self.window.move(geometry.x,geometry.y)
            self.window.resize(geometry.width,geometry.height)
        if quartz:self.warm_quartz(monitor)
        self.reveal.prepare(self.host,monitor,self.palette)
        self.knob.shown=self.host.sound.volume;self.knob._render()
        # Measure the room once before mapping it. Its GTK trees remain hidden
        # during the flight, so only the GL layer paints the first frames.
        self.update()
        if monitor:
            self.on_size(self.window,geometry)
            allocation=geometry.copy();allocation.x=allocation.y=0
            self.layout.show();self.layout.size_allocate(allocation)
            if self.reveal.active:self.reveal.capture(allocation)
        if not quartz and monitor:
            index=next((i for i in range(display.get_n_monitors()) if display.get_monitor(i)==monitor),0)
            self.window.fullscreen_on_monitor(self.window.get_screen(),index)
        elif not quartz:self.window.fullscreen()
        self.window.show_all()
        self.retry_button.hide();self.follow.hide()
        self.window.present()
        if quartz and monitor:
            # Quartz may reset a realized window's origin on first map.
            self.window.move(geometry.x,geometry.y)
            self.window.fullscreen()
        if not self.timer:self.timer=GLib.timeout_add(100,self.update)
        if not self.tick:self.tick=self.window.add_tick_callback(self.animate)

    def open_dj(self):
        self.open_tab('dj', self.dj_view.entry)

    def open_profile(self):
        self.open_tab('profile', self.profile_button)

    def open_daily_mix(self):
        if self.page=='daily-mix':return
        self.daily_return=self.page
        self.show_page('daily-mix')

    def open_favourites(self):
        self.library_view.category='favorites'
        self.library_view.selected=None
        self.library_view.sync_tabs()
        self.show_page('library')

    def clear_search_results(self):
        self.search_serial+=1
        if self.search_delay:
            GLib.source_remove(self.search_delay)
            self.search_delay=0
        if self.search_job:
            self.search_job.cancel()
            self.search_job=None
        if self.search_process:
            self.search_process.close()
            self.search_process=None
        self.search_matches=[]
        for child in self.search_results.get_children():
            child.destroy()

    def stop_search_lens(self, *_):
        self.clear_search_results()
        self.search_intro.finish()

    def show_search_lens(self, *_):
        self.stop_search_lens()
        width=min(510, max(320, self.window.get_allocated_width()//3))
        self.search_hint.set_visible(not self.search_input.get_text())
        self.search_bar.set_size_request(width,-1)
        self.search_intro.start()
        self.search_lens.show()
        self.search_input.grab_focus()
        self.search_input.select_region(0,-1)
        self.search_edited(self.search_input, opening=True)

    def search_edited(self, entry, opening=False):
        if not opening:self.search_intro.invalidate()
        self.search_hint.set_visible(not entry.get_text())
        self.clear_search_results()
        if entry.get_text().strip() and self.search_lens.get_visible():
            delay=390 if self.search_intro.tick else 260
            self.search_delay=GLib.timeout_add(delay,self.run_search)

    def submit_search(self, *_):
        if self.search_matches:
            self.play_search_result(self.search_matches[0])
        elif self.search_input.get_text().strip():
            self.clear_search_results()
            self.run_search()
        else:
            self.search_input.grab_focus()

    def run_search(self):
        self.search_intro.finish()
        self.search_delay=0
        term=self.search_input.get_text().strip()
        source=self.host.source
        serial=self.search_serial
        self.search_source=source
        notice=Gtk.Label(label=text('Searching…','Ищу треки…'),margin=10)
        self.search_results.pack_start(notice,False,False,0)
        notice.show()
        def deliver(items,error=None):
            if self.closed or serial!=self.search_serial:return False
            if source!=self.host.source:
                self.search_lens.popdown()
                return False
            seen=set()
            limit=min(5,max(2,(self.window.get_allocated_height()-240)//74))
            for item in items or []:
                if source=='vk-music':
                    if item.get('kind')!='song' or term.casefold() not in (item['title']+' '+item.get('artist','')).casefold():continue
                    key=item['id']
                else:
                    if not track(item,source) or item.get('kind')=='episode':continue
                    key=item['uri']
                if key in seen:continue
                seen.add(key)
                self.search_matches.append(item)
                if len(seen)>=limit:break
            if not self.search_matches:
                notice.set_text(text('Search unavailable. Try again','Поиск недоступен. Попробуй ещё раз') if error else
                                text('No tracks found','Треки не найдены'))
                return False
            notice.destroy()
            if source=='youtube':self.music.prime(self.search_matches[0])
            for index,item in enumerate(self.search_matches):
                self.add_search_result(item,index)
            return False
        if source=='vk-music':
            self.host.vk_catalog.scan_collection(deliver)
        elif source in ('youtube','soundcloud'):
            from youtube_search import Search
            if source=='youtube':
                self.search_process=Search(lambda items,error:deliver([youtube_item(i) for i in items or []],error))
            else:
                from soundcloud import search_command, search_items
                self.search_process=Search(deliver,command=search_command,items=search_items)
            self.search_process.start(term)
        else:
            # Do not cancel the collection's own pending requests.
            self.search_job=self.music.browse_pool.submit(self.music.repository.load,source,'search',term)
            def complete(job):
                if job.cancelled():return
                try:
                    data=job.result()
                    items=data.get('tracks',data.get('items',[]))
                except Exception:
                    GLib.idle_add(deliver,[],True)
                else:
                    GLib.idle_add(deliver,items)
            self.search_job.add_done_callback(complete)
        return False

    def add_search_result(self,item,index):
        button=Gtk.Button()
        button.get_style_context().add_class('lens-track')
        button.get_accessible().set_name(item['title']+' · '+(item.get('artist') or ''))
        row=Gtk.Box(spacing=12)
        art=Gtk.Image()
        self.artwork.load(art,item.get('image') or '',46,12)
        row.pack_start(art,False,False,0)
        names=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2,valign=Gtk.Align.CENTER)
        for field in ('title','artist'):
            line=Gtk.Label(label=item.get(field) or '',xalign=0,max_width_chars=1,ellipsize=Pango.EllipsizeMode.END)
            line.get_style_context().add_class('lens-'+field)
            names.pack_start(line,False,False,0)
        row.pack_start(names,True,True,0)
        row.pack_end(Gtk.Label(label='▶'),False,False,5)
        button.add(row)
        button.connect('clicked',lambda *_:self.play_search_result(item))
        if self.host.source=='youtube':
            from listening_library import prime_on_hover
            prime_on_hover(button,self.music,item)
        reveal=Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN,transition_duration=260)
        reveal.add(button)
        self.search_results.pack_start(reveal,False,False,3)
        reveal.show_all()
        if not self.window.get_settings().get_property('gtk-enable-animations'):
            reveal.set_reveal_child(True)
            return
        button.set_opacity(0)
        start=None
        def float_in(widget,clock):
            nonlocal start
            now=clock.get_frame_time()
            if start is None:start=now+index*40000
            if now<start:return True
            widget.set_reveal_child(True)
            t=min(1.,(now-start)/320000)
            inset=round(14*(1-t)**3+2*math.sin(math.pi*t)**2)
            button.set_margin_start(inset)
            button.set_margin_end(inset)
            button.set_opacity(t*t*(3-2*t))
            return t<1
        reveal.add_tick_callback(float_in)

    def play_search_result(self,item):
        if self.host.source!=self.search_source:
            self.search_lens.popdown()
            return
        self.search_lens.popdown()
        if self.search_source=='vk-music':
            self.library_view.play_vk_row(item)
        else:
            self.music.play_now(item)

    def open_track_search(self):
        self.show_page('library')
        if self.page=='library':
            self.library_view.select('search')
            self.library_view.entry.grab_focus()
            self.library_view.entry.select_region(0,-1)

    def open_podcasts(self):
        self.open_tab('podcasts', self.podcasts.entry)

    def open_tab(self, page, entry):
        self.open()
        def select():
            if self.closed or not self.visible:return False
            if self.reveal.active:return True
            self.show_page(page);entry.grab_focus();return False
        GLib.timeout_add(40,select)

    def suspend_desktop_visuals(self,suspended):
        surface=getattr(self.host,'winter_surface',None)
        for component in (getattr(self.host,'frame_health',None),getattr(surface,'snow',None),getattr(surface,'mirror',None),getattr(surface,'psychedelic',None),getattr(surface,'starlight',None)):
            if component:component.set_suspended(suspended)

    def hide(self):
        if getattr(self.host,'settings',None):self.host.settings.dismiss_for(self.window)
        self.cover_change.reset()
        self.cover_pause.reset()
        self.glass_navigation.finish()
        self.reveal.finish()
        self.dismiss_pending=False
        self.visible=False
        self.credits.dismiss()
        self.suspend_desktop_visuals(False)
        self.library_view.deactivate();self.queue_view.deactivate();self.artist_view.deactivate()
        self.album_shelf.deactivate()
        self.smart_import.cancel()
        self.karaoke.deactivate();self.dj_view.deactivate();self.mashups.deactivate();self.profile.deactivate()
        self.track=None
        self.lyrics.set_track('','')
        self.motion_lookup.set_track('')
        self.motion.stop()
        if self.source_picker.popover:self.source_picker.popover.dismiss()
        self.window.unfullscreen();self.window.hide()
        if self.timer:GLib.source_remove(self.timer);self.timer=0
        if self.tick:self.window.remove_tick_callback(self.tick);self.tick=0
        self.frame_time=None

    def dismiss(self):
        if not self.visible:return
        self.search_lens.popdown()
        self.album_shelf.close_cue(restore_focus=False)
        self.glass_navigation.finish()
        if getattr(self.host,'settings',None):self.host.settings.dismiss_for(self.window)
        self.artist_view.cancel_intro()
        if self.reveal.active:self.hide();return
        if not self.window.get_settings().get_property('gtk-enable-animations'):
            self.hide();return
        self.dismiss_pending=True
        pixels=self.cover_change.current_art()
        monitor=self.host.window.get_display().get_monitor_at_window(self.host.window.get_window())
        self.reveal.prepare(self.host,monitor,self.palette,reverse=True)
        allocation=self.window.get_allocation();allocation.x=allocation.y=0
        self.reveal.capture(allocation)
        if pixels:self.reveal.cover_pixels=pixels
        self.reveal.completed=self.hide

    def warm_quartz(self, monitor):
        self.reveal.warmup(self.host.cover.get_pixbuf(),monitor=monitor)
        self.motion_image.warmup()
        self.cover_change.surface.warmup()
        self.artist_view.entrance.warmup()

    def prewarm(self):
        if sys.platform == 'darwin':
            if not self.closed and not self.visible:
                from platforms.macos import landscape
                monitor = landscape(self.host.window.get_display())
                if monitor:
                    bounds = monitor.get_geometry()
                    self.window.move(bounds.x,bounds.y)
                self.warm_quartz(monitor)
            return False
        if not self.visible and not self.closed:
            image=getattr(self.host,'cover',None)
            pixels=image.get_pixbuf() if image else None
            if pixels:self.palette=cover_color(pixels)
            display=self.host.window.get_display()
            native=self.host.window.get_window()
            monitor=display.get_monitor_at_window(native) if native else display.get_primary_monitor()
            room=None
            if monitor:
                allocation=monitor.get_geometry().copy();allocation.x=allocation.y=0
                for target,source in ((self.title,self.host.title),(self.artist,self.host.artist),(self.album,self.host.album)):
                    target.set_text(source.get_text())
                self.quality.update(self.host)
                self.window.realize();self.window.resize(allocation.width,allocation.height)
                self.on_size(self.window,allocation)
                from room_snapshot import snapshot
                try:room=snapshot(self.layout,allocation)
                except (OSError,AttributeError,RuntimeError):pass
            self.motion_image.warmup()
            self.cover_change.surface.warmup()
            self.reveal.warmup(pixels,room=room,monitor=monitor)
            if self.reveal.driver:self.artist_view.entrance.warmup()
        return False

    def set_lyrics_visible(self,visible):
        self.lyrics_visible=visible
        self.right.set_no_show_all(not visible)
        self.right.show() if visible else self.right.hide()
        self.body.set_halign(Gtk.Align.FILL if visible else Gtk.Align.CENTER)
        self.left.set_halign(Gtk.Align.START if visible else Gtk.Align.CENTER)
        for item in (self.title,self.artist,self.album):item.set_xalign(0. if visible else .5)
        self.artist_button.set_halign(Gtk.Align.START if visible else Gtk.Align.CENTER)
        self.album_button.set_halign(Gtk.Align.START if visible else Gtk.Align.CENTER)
        self.credit_row.set_halign(Gtk.Align.START if visible else Gtk.Align.CENTER)
        self.lyrics_button.set_label(text('Artwork','Обложка') if visible else text('Lyrics','Текст песни'))
        self.lyrics_button.get_accessible().set_name(text('Show artwork','Показать обложку') if visible else text('Show lyrics','Показать текст песни'))
        self.layout_size=None;self.track=None
        if not visible:
            self.lyric_scroll_motion=None;self.pending_center=False
            self.lyrics.set_track('','')
        else:
            self.lyric_stack.set_visible_child_name('empty')
            self.empty_title.set_text(text('A moment\nfor the words.','Сейчас найдём\nнужные слова.'))
            self.empty_note.set_text(text('Your music keeps playing.','Музыка продолжает звучать.'))
            self.credit.hide();self.follow.hide();self.retry_button.hide()

    def toggle_lyrics(self):
        if self.reveal.active:return
        self.glass_navigation.finish()
        self.cover_pause.reset()
        target=not self.lyrics_visible
        if target:
            h=self.host
            self.lyrics.set_track(h.title.get_text(),h.artist.get_text(),h.album.get_text(),h.length/1e6,yandex=yandex_recording(h))
        def change():
            self.set_lyrics_visible(target);self.update()
            if target:self.on_lyrics(force=True)
        self.reveal.morph(change,self.finish_scene_transition)

    def finish_scene_transition(self):
        self.update()
        # A cached result can arrive before the new panel becomes visible.
        # Read its current state once after the transition in either case.
        if self.lyrics_visible:self.on_lyrics()

    def close(self):
        if self.closed:return
        self.stop_search_lens()
        self.hide();self.closed=True
        self.credits.close()
        if self.theme_unsubscribe:self.theme_unsubscribe()
        if self.winter_surface:self.winter_surface.close()
        self.cover_change.close()
        self.cover_pause.close()
        self.library_view.close();self.queue_view.close();self.artist_view.close();self.music_unsubscribe()
        self.smart_import.close();self.daily_mix.close();self.karaoke.close();self.dj_view.close();self.dj.close();self.mashups.close();self.podcasts.close()
        if self.owns_music:self.music.close()
        self.lyrics.close()
        self.motion_lookup.close()
        self.glass_navigation.close()
        self.artwork.pool.shutdown(wait=False,cancel_futures=True)
        Gtk.StyleContext.remove_provider_for_screen(self.window.get_screen(),self.provider)
        Gtk.StyleContext.remove_provider_for_screen(self.window.get_screen(),self.glass_provider)
        self.window.destroy()

    def artist_allocation(self,window,event):
        # Reflow before GTK allocates the toolbar and the current album page.
        if not self.closed and self.page=='artist' and window.get_mapped():
            self.on_size(window,event)
        return False

    def fit_navigation(self, navigation, allocation):
        # GtkOverlay does not include overlays in its preferred height. Quartz
        # clips the rounded navigation and its moving lens to the header.
        height = max(allocation.height, navigation.get_preferred_height()[1]) + 8
        inline = not self.navigation_row.get_visible()
        for row, width, minimum in ((self.toolbar, -1, height if inline else -1),
                                    (self.navigation_row, 1, height)):
            if row.get_size_request() != (width, minimum):
                row.set_size_request(width, minimum)

    def on_size(self,_window,allocation):
        width,height=allocation.width,allocation.height
        if width<100 or height<100 or self.layout_size==(width,height):return
        self.layout_size=(width,height)
        self.library_view.card_size=max(128,min(240,(width-230)//6-26))
        self.artist_view.resize(width,height)
        self.dj_view.resize(width,height)
        self.profile.resize(width,height)
        self.daily_mix.resize(width,height)
        self.mashups.resize(width,height)
        small=height<850 or width<1200
        short=height<680
        self.karaoke.resize(height<800)
        self.equalizer.set_compact(small)
        context=self.layout.get_style_context()
        context.add_class('small-screen') if small else context.remove_class('small-screen')
        context.add_class('short-screen') if short else context.remove_class('short-screen')
        glass_reference = (self.appearance is not None and self.appearance.smoked_glass
                           and not self.lyrics_visible and width >= 1560 and height >= 900)
        if glass_reference:
            context.add_class('glass-reference-layout')
        else:
            context.remove_class('glass-reference-layout')
        self.layout.set_spacing(8 if short else 10 if small else 8 if glass_reference else 18)
        self.footer.set_spacing(6 if short else 10)
        self.header_layout.set_spacing(4 if small else 8)
        regular_margin=max(24,min(88,int(width*.047)))
        margin=round(width*.029) if glass_reference else regular_margin
        header_inset=max(0,regular_margin-margin)
        self.header.set_margin_start(header_inset)
        self.header.set_margin_end(header_inset)
        nav_height=max(1,self.glass_navigation.get_preferred_height()[1]-self.glass_navigation.get_margin_top()-self.glass_navigation.get_margin_bottom())
        inline=width>=1280
        nav_style=self.track_search.get_parent().get_style_context()
        (nav_style.add_class if 1280<=width<1500 else nav_style.remove_class)("compact-search-nav")
        self.wordmark.set_size_request(min(360 if inline else 400,max(180,width-2*margin-380)),-1)
        self.edition_label.set_max_width_chars(72)
        self.edition_label.set_size_request(-1,self.edition_label.create_pango_layout('AgЙ\nAgЙ' if inline else 'AgЙ').get_pixel_size()[1])
        if sys.platform == 'darwin':
            self.toolbar.set_size_request(-1, nav_height + 8 if inline else -1)
            nav_height += 8
        self.navigation_row.set_size_request(1,nav_height)
        self.navigation_row.set_visible(not inline)
        self.glass_navigation.set_valign(Gtk.Align.CENTER if inline else Gtk.Align.END)
        self.glass_navigation.set_margin_top(0)
        self.library_view.resize(width-2*margin,height);self.queue_view.resize(width-2*margin,height)
        if self.transfer_view:self.transfer_view.resize(width-2*margin,height)
        self.layout.set_margin_start(margin);self.layout.set_margin_end(margin)
        self.layout.set_margin_top(8 if short else 12 if small else 32 if glass_reference else 36);self.layout.set_margin_bottom(10 if short else 14 if small else 32)
        self.body.set_spacing(max(32,min(100,int(width*.052))) if self.lyrics_visible else 0)
        size=(max(180,min(560,int(width*.34),height-(410 if small else 460))) if self.lyrics_visible else
              max(160,min(720,width-2*margin-40,height-(420 if small else 460))))
        # Reserve two title lines even for a short song. Measure the actual
        # styled controls instead of assuming a fixed metadata/footer height;
        # Gtk.Box otherwise honours the cover's minimum and pushes the console
        # past the window when a title wraps or font metrics grow.
        title_layout=self.title.create_pango_layout('AgЙ\nAgЙ')
        title_height=title_layout.get_pixel_size()[1]
        self.title.set_size_request(-1,title_height)
        content_width=max(1,width-2*margin)
        body_height=(height-self.layout.get_margin_top()-self.layout.get_margin_bottom()
                     -2*self.layout.get_spacing()
                     -self.header.get_preferred_height_for_width(content_width)[1]
                     -self.footer.get_preferred_height_for_width(content_width)[1])
        spread=not self.lyrics_visible and width>=980 and body_height>=300
        self.listen_layout(spread)
        dense=body_height<620 or width<1450
        style=self.body.get_style_context()
        (style.add_class if dense and spread else style.remove_class)('listen-dense')
        self.left.set_spacing(round(width*.046) if spread else 8)
        align=Gtk.Align.START if spread or self.lyrics_visible else Gtk.Align.CENTER
        for part in (self.artist_button,self.album_button,self.credit_row):part.set_halign(align)
        for part in (self.title,self.album,self.artist):part.set_xalign(0 if align==Gtk.Align.START else .5)
        if spread:
            size=min(int(width*.335),body_height-38,780)
            self.next_edge=42 if dense else 70
            self.next_limit=1 if body_height<410 else 2 if body_height<510 else 3
            self.refresh_next()
            self.title.set_size_request(-1,-1)
        column_width=max(size+18,self.glass_navigation.get_preferred_width()[1])
        if spread:column_width=min(round(width*.41),content_width-size-self.left.get_spacing()-32)
        self.metadata_scroll.set_size_request(column_width if spread else -1,-1)
        self.left.set_size_request(-1 if spread else column_width,-1)
        self.title.set_max_width_chars(max(10,column_width//17))
        self.metadata.set_spacing(4 if small else 8)
        context=self.art_shell.get_style_context();state=context.get_state()
        padding=context.get_padding(state);border=context.get_border(state)
        shell_height=padding.top+padding.bottom+border.top+border.bottom
        if spread:
            self.metadata_scroll.set_min_content_height(1)
            self.metadata_scroll.set_max_content_height(body_height-10)
            self.metadata_scroll.set_min_content_height(min(body_height-10,self.metadata.get_preferred_height_for_width(column_width)[1]))
        else:
            max_metadata=max(48,body_height-64-shell_height-self.left.get_spacing())
            self.metadata_scroll.set_min_content_height(1)
            self.metadata_scroll.set_max_content_height(max_metadata)
            baseline=title_height+sum(child.get_preferred_height_for_width(column_width)[1]
                for child in self.metadata.get_children() if child is not self.title and child.get_visible())
            baseline+=self.metadata.get_spacing()*(sum(child.get_visible() for child in self.metadata.get_children())-1)
            self.metadata_scroll.set_min_content_height(min(max_metadata,baseline))
            metadata_height=min(max_metadata,max(baseline,self.metadata.get_preferred_height_for_width(column_width)[1]))
            cover_budget=body_height-metadata_height-self.left.get_spacing()-shell_height
            size=max(64,min(size,cover_budget))
        if size!=self.art_size:
            self.art_size=size
            self.motion_image.resize(size)
            self.cover_change.surface.resize(size)
            self.cover_pause.resize(size)
            self.load_art()
        self.paint_background(width,height)
        if self.current_line>=0:self.pending_center=True
        self.layout.queue_resize()
        self.window.queue_resize()

    def paint_background(self,width=None,height=None):
        if width is None:width,height=self.window.get_size()
        christmas=bool(self.appearance and self.appearance.christmas)
        nocturne=bool(self.appearance and self.appearance.nocturne)
        mirrorball=bool(self.appearance and self.appearance.mirrorball)
        velvet=bool(self.appearance and self.appearance.velvet)
        psychedelic=bool(self.appearance and self.appearance.psychedelic)
        smoked_glass=bool(self.appearance and self.appearance.smoked_glass)
        cosmos=bool(self.appearance and self.appearance.cosmos)
        palette=BASE_COLOR if smoked_glass or cosmos else self.palette
        listen=self.page=="playing" and bool(self.spread)
        key=(width,height,palette,christmas,nocturne,mirrorball,velvet,psychedelic,smoked_glass,cosmos,listen)
        if key==self.bg_key:return
        self.bg_key=key
        # SVG parsing/rasterisation must not block the first animation frames.
        future=self.artwork.pool.submit(background,max(1,width),max(1,height),palette,christmas,nocturne,mirrorball,velvet,psychedelic,smoked_glass,cosmos,listen)
        def completed(result):
            try:pixels=result.result()
            except Exception:return
            def apply():
                if not self.closed and self.bg_key==key:self.background.set_from_pixbuf(pixels)
                return False
            GLib.idle_add(apply,priority=GLib.PRIORITY_DEFAULT)
        future.add_done_callback(completed)

    def load_art(self):
        if self.page!='playing':return
        density = self.cover.density() if hasattr(self.cover,'density') else 1
        edge = self.art_size*density
        if self.reveal.active or not self.visible:
            existing=self.cover.get_pixbuf()
            if existing and existing.get_width()!=edge:
                self.cover.set_from_pixbuf(existing.scale_simple(edge,edge,GdkPixbuf.InterpType.BILINEAR))
            elif existing is None:
                image=getattr(self.host,'cover',None)
                pixels=image.get_pixbuf() if image else None
                if pixels:self.cover.set_from_pixbuf(pixels.scale_simple(edge,edge,GdkPixbuf.InterpType.BILINEAR))
            self.cover.set_size_request(self.art_size,self.art_size)
            return
        audio=getattr(self.host,'podcast_audio',None)
        podcast=bool(audio and audio.enabled)
        url=((audio.current or {}).get('image') if podcast else self.host.art_url) or ''
        key=(url,self.art_size,podcast,density)
        if key==self.art_key:return
        switched=self.art_key is not None and self.art_key[2]!=podcast
        if switched or (self.art_key and self.art_key[0]!=url):
            self.motion.stop();self.motion_url=''
        if switched or podcast:
            self.cover_pause.reset()
            self.cover_change.reset()
        self.art_key=key
        self.artwork.load(self.cover,url,self.art_size,22,preserve=not (switched or podcast),
                          on_loaded=lambda pixels,k=key:self.on_art(pixels,k),high_quality=True)
        if self.motion_url:self.motion.set_source(self.motion_url,self.art_size,playing=self.host.playing and not self.cover_pause.get_visible())

    def motion_page(self):
        h=self.host
        if h.source!='apple-music' or getattr(getattr(h,'podcast_audio',None),'enabled',False):return ''
        if getattr(h,'apple_native',lambda:False)():
            state=h.apple_web.state
            page=apple_page(state.get('url'))
            if page:return page
            identifier=str(state.get('catalogId') or state.get('id') or '')
            if identifier.isdecimal() and len(identifier)<=20:
                return 'https://music.apple.com/us/song/'+identifier
        session=getattr(h,'session',None)
        metadata=session.properties.get('Metadata',{}) if session else {}
        return apple_page(metadata.get('xesam:url'))

    def on_motion(self,url):
        if url and getattr(getattr(self.host,'podcast_audio',None),'enabled',False):return
        self.motion_url=url
        if self.visible and not self.closed and self.page=='playing':
            self.motion.set_source(url,self.art_size,playing=self.host.playing and not self.cover_change.pending and not self.cover_pause.get_visible())

    def on_art(self,pixbuf,key=None):
        if self.closed or key is not None and key!=self.art_key:return
        self.cover_change.art_ready(pixbuf,key[0] if key else self.host.art_url or '')
        self.palette=cover_color(pixbuf)
        if self.winter_surface:
            self.winter_surface.velvet.set_cover(pixbuf)
            self.winter_surface.psychedelic.set_cover(pixbuf)
            self.winter_surface.glass.set_cover(pixbuf)
        self.paint_background()

    def show_sources(self):
        h=self.host
        self.source_picker.show(self.source_button,h.source,h.sessions,h.browser_binding,h.youtube_binding,
                                h.youtube_mode,vk_binding=getattr(h,'vk_binding',''))

    def select_source(self,source,session=None):
        self.mashups.stop();self.host.select_source(source,session)

    def show_settings(self):
        if self.reveal.active:return
        h=self.host
        h.settings.show(self.settings_button,h.compact,stage=self)

    def open_accounts(self):
        self.hide();self.host.show_accounts()

    def mashup_active(self):
        return self.page=='mashup' and self.mashups.client.state=='ready'

    def set_volume(self,value):
        if self.mashup_active():self.mashups.client.set_volume(value)
        else:self.host.sound.set_volume(value)

    def toggle_mute(self):
        if self.mashup_active():self.mashups.client.toggle_mute()
        else:self.host.sound.toggle_mute()

    def playlist_context(self):
        selected=self.library_view.selected if self.page=='library' and self.library_view.source=='yandex-music' else None
        return playlist_wave_context(self.host.yandex_web.state,selected)

    def playlist_wave(self):
        if self.host.source=='yandex-music' and not self.mashup_active():
            context=self.playlist_context()
            if context:self.music.start_yandex_wave(playlist=context)

    def track_wave(self):
        if self.host.source=='yandex-music' and not self.mashup_active():
            self.music.start_yandex_wave(recording=dict(self.host.yandex_web.state))

    def update_yandex_controls(self,mashup=False):
        visible=self.host.source=='yandex-music' and not mashup
        self.yandex_controls.set_visible(visible)
        if not visible:return
        state=self.host.yandex_web.state
        value=wave_description(state) or (text('Playlist playback','Воспроизведение плейлиста') if state.get('playlistId') else text('Yandex Music','Яндекс Музыка'))
        self.yandex_wave_status.set_text(value)
        self.yandex_wave_status.set_tooltip_text(value)
        self.track_wave_button.set_sensitive(bool(state.get('authorized') and state.get('ready') and state.get('id')))
        self.track_wave_button.set_tooltip_text(str(state.get('title') or ''))
        ready=bool(state.get('authorized') and state.get('ready'))
        context=self.playlist_context()
        self.personal_wave_button.set_sensitive(ready)
        self.playlist_wave_button.set_sensitive(bool(ready and context))
        self.playlist_wave_button.set_tooltip_text(str((context or {}).get('title') or (context or {}).get('id') or text('Open a playlist first','Сначала открой плейлист')))

    def action(self,action):
        if self.mashup_active():
            client=self.mashups.client
            if action=='toggle':client.toggle()
            elif action in ('previous','next'):client.seek(max(0,client.position+(-10 if action=='previous' else 10)))
            self.update();return
        if self.music.album_listening and action in ('next','previous'):return
        if action in ('next','previous') and self.music.book.active!=self.host.source:
            self.cover_change.request()
        self.host.on_action(None,action)
        self.update()

    def on_seek(self,_scale,_scroll,value):
        if self.progress.get_sensitive():self.request_seek(value)
        return True

    def request_seek(self,value):
        if self.mashup_active():
            self.mashups.client.seek(value);return
        if self.music.album_listening:return
        self.position=max(0,min(self.host.length/1e6,float(value)))
        self.host.seek_to(self.position)
        self.progress.set_value(self.position)
        self.elapsed.set_text(clock_text(self.position))

    def on_key(self,_window,event):
        if getattr(self.host,'settings',None) and self.host.settings.is_open_for(self.window):return False
        showroom = self.album_shelf.showroom
        if showroom and showroom.get_visible():
            return showroom.handle_key(event)
        key=Gdk.keyval_name(event.keyval)
        if self.search_lens.get_mapped():
            if key=='Escape':self.search_lens.popdown();return True
            return False
        reader=self.podcasts.reader if self.page=='podcasts' else None
        if reader and reader.get_mapped():
            if key=='Escape':reader.popdown();return True
            return False
        if key=='Escape' and self.podcasts.video.mode!='inline':
            self.podcasts.video.switch('inline')
            return True
        if self.page=='podcasts' and self.podcasts.video.get_visible():
            if self.podcasts.video.search.has_focus():return False
            if key=='Escape':self.podcasts.leave_video();return True
            if key in ('f','F','F11'):self.podcasts.video.switch('full');return True
        if self.page=='playlist-transfer':
            if key=='Escape':
                self.transfer_view.back()
                return True
            if key in ('space','Return','KP_Enter','Left','Right','Up','Down'):
                focus=self.window.get_focus()
                if focus and focus.get_ancestor(type(self.transfer_view)):return False
        if key=='Escape' and self.page=='room':
            shelf=self.album_shelf
            if shelf.cue_open:shelf.close_cue();return True
            if shelf.inspector_open:shelf.close_inspector();return True
        if key in ('Escape','F11'):self.dismiss();return True
        search_mask = Gdk.ModifierType.CONTROL_MASK
        if sys.platform == 'darwin':
            search_mask |= Gdk.ModifierType.META_MASK | Gdk.ModifierType.MOD2_MASK
        if self.album_shelf.cue_open and event.state&search_mask and key.lower()=='f':return True
        if key=='Left' and event.state&Gdk.ModifierType.MOD1_MASK and self.page=='artist':self.artist_view.back();return True
        if event.state&search_mask and key.lower()=='f':
            if self.page=='podcasts':self.podcasts.entry.grab_focus();return True
            self.open_track_search();return True
        if isinstance(self.window.get_focus(),(Gtk.Entry,Gtk.TextView)):return False
        focus=self.window.get_focus()
        local_keys=getattr(focus,'ember_key_handler',None)
        if local_keys and local_keys(focus,event):return True
        if self.album_shelf.cue_open and key in ('space','XF86AudioPlay'):
            if self.album_shelf.cue.transport.is_sensitive():self.action('toggle')
            return True
        if focus and (isinstance(focus,Gtk.ListBoxRow) or focus.get_ancestor(Gtk.ListBox)):
            if isinstance(focus,Gtk.ListBoxRow) and key in ('space','Return','KP_Enter'):
                focus.activate();return True
            if key in ('space','Return','KP_Enter','Up','Down','Left','Right'):return False
        if key in ('space','XF86AudioPlay'):self.action('toggle');return True
        if key in ('Left','Right'):
            if self.progress.get_sensitive() and (self.mashup_active() or self.host.length>0):
                self.request_seek(self.position+(-10 if key=='Left' else 10))
            return True
        if key in ('Up','Down'):
            if self.mashup_active() or self.host.sound.available:
                volume=self.mashups.client.volume if self.mashup_active() else self.host.sound.volume
                self.set_volume(max(0,min(1,volume+(.03 if key=='Up' else -.03))))
            return True
        return False

    def update(self):
        if not self.visible or self.closed:return False
        h=self.host
        state = snapshot(h)
        episode = state.get('kind') == 'episode'
        if self.page=='room':
            if self.album_shelf.source!=h.source:self.album_shelf.activate()
            self.album_shelf.update_album_cue(state)
        if self.album_shelf.cue_open:
            active=self.music.album_listening and self.album_shelf.cue_committed
            index=self.music.book.indices[h.source]+1 if active else 0
            total=len(self.music.book.queues[h.source]) if active else 0
            self.album_shelf.cue.update_hardware(self.album_shelf.cue.playing,active and not self.music.loading,
                                               h.sound.volume,h.sound.muted,h.sound.available,index,total)
        apple_podcast = getattr(getattr(h, 'podcast_audio', None), 'enabled', False)
        self.cover_change.observe()
        self.refresh_next()
        width,height=self.window.get_size()
        metadata_changed=False
        title,artist,album=h.title.get_text(),h.artist.get_text(),h.album.get_text()
        for item,value in ((self.title,title),(self.artist,artist),(self.album,album)):
            if item.get_text()!=value:item.set_text(value);metadata_changed=True
        can_open_artist=bool(artist and h.length>0 and not episode and h.source!='vk-music')
        if can_open_artist and h.source=='soundcloud' and getattr(h,'soundcloud_mode','native')=='web':
            can_open_artist=bool(artist_ref(h).get('url'))
        self.artist_button.set_sensitive(can_open_artist)
        accessible_name=text('Open artist: ','Открыть артиста: ')+artist
        if self.artist_button.get_accessible().get_name()!=accessible_name:
            self.artist_button.get_accessible().set_name(accessible_name)
        login=self.youtube_login_needed()
        self.album_button.set_sensitive(login or album_ref(h) is not None)
        self.album_button.get_accessible().set_name(album if login else text('Open album: ','Открыть альбом: ')+album)
        credits_visible=self.credits.button.get_visible()
        self.credits.button.set_visible(bool(h.length>0 and title and not episode))
        self.lyrics_button.set_sensitive(not episode)
        self.quick_lyrics.set_sensitive(not episode)
        quality_visible=self.quality.get_visible();self.quality.update(h)
        if metadata_changed or quality_visible!=self.quality.get_visible() or credits_visible!=self.credits.button.get_visible():
            self.layout_size=None
        if self.layout_size!=(width,height):
            from types import SimpleNamespace
            self.on_size(self.window,SimpleNamespace(width=width,height=height))
        names={'soundcloud':'SoundCloud','local':text('Local music','Локальная музыка'),'spotify':'Spotify','apple-music':'Apple Music','youtube':'YouTube','yandex-music':text('Yandex Music','Яндекс Музыка'),'vk-music':text('VK Music','VK Музыка')}
        if getattr(h,'soundcloud_mode','native')=='web':names['soundcloud']=text('SoundCloud · account','SoundCloud · аккаунт')
        mashup=self.mashup_active();preview=self.mashups.client
        source_name='ccMixter' if mashup else 'Apple Podcasts' if apple_podcast else names.get(h.source,h.source)
        playing=preview.playing if mashup else h.playing
        for button,value in ((self.source_button,'●  '+source_name+'  ⌄'),(self.play_button,'Ⅱ' if playing else '▶')):
            if button.get_label()!=value:
                button.set_label(value)
                button.get_child().show()
        self.update_yandex_controls(mashup or episode)
        self.play_button.set_sensitive(mashup or h.play.get_sensitive())
        self.previous_button.set_sensitive(mashup or h.previous.get_sensitive());self.next_button.set_sensitive(mashup or h.next.get_sensitive())
        if not mashup and self.music.book.active==h.source:
            index=self.music.book.indices[h.source]
            current=self.music.book.current(h.source) or {}
            self.next_button.set_sensitive(index+1<len(self.music.book.queues[h.source]) or
                                           h.source=='yandex-music' and bool(current.get('playlistId')))
            self.previous_button.set_sensitive(bool(self.music.book.current(h.source)))
        if self.music.album_listening and not mashup:
            self.previous_button.set_sensitive(False);self.next_button.set_sensitive(False)
        delayed=mashup or self.page=='karaoke' and self.karaoke.audio.active and self.karaoke.audio.engine=='ai'
        if not delayed:
            value=text('Now playing: ','Сейчас: ')+title+'  ·  '+artist
            if self.playing_caption.get_text()!=value:self.playing_caption.set_text(value)
        if self.page=='library' and self.library_view.source!=h.source:self.library_view.activate()
        if self.page=='library':self.library_view.update_playback()
        if self.page=='artist' and self.artist_view.source!=h.source:self.artist_view.activate()
        if self.page=='artist':self.artist_view.update_playback()
        if self.page=='smart-import':
            eligible=self.smart_import.supports_source()
            if eligible!=getattr(self.smart_import,'source_eligible',None):
                self.smart_import.source_eligible=eligible
                if not eligible:self.smart_import.cancel()
                self.smart_import.activate()
        if self.page=='playlist-transfer':self.transfer_view.refresh()
        if self.page=='daily-mix' and self.daily_mix.mix.source!=h.source:self.daily_mix.prepare()
        if self.page=='profile' and self.profile.signature[0]!=h.source:self.profile.refresh()
        if self.page=='queue':self.queue_view.render()
        seconds=max(0,h.position/1e6)
        if self.last_position!=h.position or not h.playing:
            self.last_position=h.position;self.anchor=time.monotonic()
        if not delayed:
            self.position=min(h.length/1e6 if h.length else seconds,seconds+min(1.8,time.monotonic()-self.anchor) if h.playing else seconds)
            upper=max(1,h.length/1e6)
            if self.progress.get_adjustment().get_upper()!=upper:self.progress.set_range(0,upper)
            self.progress.set_value(self.position)
            self.progress.set_sensitive(not self.music.album_listening and h.progress_event.get_sensitive() and h.length>0)
            for item,value in ((self.elapsed,clock_text(self.position)),(self.total,clock_text(h.length/1e6))):
                if item.get_text()!=value:item.set_text(value)
        if not mashup:
            self.mute.set_state(h.sound.volume,h.sound.muted,h.sound.available)
            self.knob.set_state(h.sound.volume,h.sound.muted,h.sound.available)
        else:
            client=preview;self.position=client.position
            upper=max(1,client.ready.get('duration',1))
            if self.progress.get_adjustment().get_upper()!=upper:self.progress.set_range(0,upper)
            self.progress.set_value(client.position);self.progress.set_sensitive(True)
            caption='Ember Mashups · '+(self.mashups.name.get_text() or text('Your mix','Твой мешап'))+' · PCM 48 kHz'
            for item,value in ((self.elapsed,clock_text(client.position)),(self.total,clock_text(client.ready.get('duration',0))),
                               (self.playing_caption,caption)):
                if item.get_text()!=value:item.set_text(value)
            self.mute.set_state(client.volume,client.muted,True);self.knob.set_state(client.volume,client.muted,True)
        self.flow_control.set_sensitive(not mashup and not episode and not self.music.album_listening)
        self.load_art()
        if not self.reveal.active and self.page=='playing':
            self.motion_lookup.set_track(self.motion_page() if self.motion.executable else '',h.art_url or '')
        self.cover_pause.sync(h.playing,self.motion_image.get_pixbuf() or self.cover.get_pixbuf(),
            (h.source,h.art_url,title,artist),blocked=self.page!='playing' or self.reveal.active
            or self.cover_change.pending or self.music.loading or h.length<=0)
        if not self.reveal.active and self.page=='playing':
            self.motion.set_playing(h.playing and not self.cover_change.pending and not self.cover_pause.get_visible())
        recording=yandex_recording(h)
        identity=(h.source,title,artist,album,round(h.length/1e6),recording)
        if identity!=self.track and (self.page=='karaoke' or self.lyrics_visible and self.page=='playing') and not self.reveal.active:
            self.track=identity;self.current_line=-2;self.manual_until=0.;self.last_position=None
            # No network activity for the desktop widget or empty player states.
            valid=bool(h.length>0 and title and artist and not episode)
            self.lyrics.set_track(title if valid else '',artist if valid else '',album if valid else '',h.length/1e6,yandex=recording)
        if self.lyrics_visible and self.page=='playing':self.update_line()
        if self.page=='karaoke':self.karaoke.update()
        if self.page=='mashup':self.mashups.poll_setup()
        return True

    def on_lyrics(self,force=False):
        if self.page=='karaoke' and self.visible and not self.closed:
            self.karaoke.update();return
        if self.closed or not self.visible or not self.lyrics_visible or self.page!='playing':return
        if self.reveal.active and not force:return
        state=self.lyrics.state
        self.lyric_state=state;self.current_line=-2;self.lyric_scroll_motion=None;self.pending_center=False
        for child in self.lines_box.get_children():child.destroy()
        self.line_buttons=[];self.line_labels=[]
        if state.status=='ready' and (state.lines or state.plain):
            entries=[line.text for line in state.lines] if state.synced else state.plain.splitlines()
            for index,value in enumerate(entries[:600]):
                line=label(value or '♪','',True);line.set_hexpand(True)
                b=self.button('',lambda i=index:self.seek_line(i),'stage-line')
                b.remove(b.get_child());b.add(line)
                b.set_halign(Gtk.Align.FILL);line.set_halign(Gtk.Align.FILL)
                self.lines_box.pack_start(b,False,False,0)
                self.line_buttons.append(b);self.line_labels.append(line)
            self.lines_box.show_all()
            self.lyric_stack.set_visible_child_name('lines')
            self.lyric_note.set_text(text('Tap a line to go there','Нажми на строку, чтобы перемотать') if state.synced else text('Text without timecodes','Текст без таймкодов'))
            if state.source_url:
                self.credit.set_uri(state.source_url)
                self.credit.set_label(text("Yandex Music", "Яндекс Музыка") + " ↗"
                                      if state.source_url == YANDEX_SOURCE else "LRCLIB ↗")
            self.credit.set_visible(bool(state.source_url))
            self.follow.set_visible(state.synced)
        else:
            values={
                'loading':(text('A moment\nfor the words.','Сейчас найдём\nнужные слова.'),text('Your music keeps playing.','Музыка продолжает звучать.')),
                'instrumental':(text('Let the sound\nspeak.','Пусть говорит\nмузыка.'),text('An instrumental. Just you and the sound.','Инструментальная композиция. Только ты и звук.')),
                'missing':(text('Only the music.\nAnd you.','Только музыка.\nИ ты.'),text('No lyrics found for this recording yet.','Для этой записи текст пока не найден.')),
                'error':(text('Stay in\nthe moment.','Останься\nв моменте.'),text('Lyrics are unavailable right now.','Слова сейчас недоступны.')),
                'idle':(text('Make room\nfor the music.','Время\nдля музыки.'),text('Play a song to begin.','Включи песню, чтобы начать.'))}
            title,note=values.get(state.status,values['idle'])
            self.empty_title.set_text(title);self.empty_note.set_text(note)
            self.lyric_stack.set_visible_child_name('empty');self.follow.hide();self.credit.hide()
            self.retry_button.set_visible(state.status=='error')
            self.lyric_note.set_text('')
        self.update_line(True)

    def update_line(self,force=False):
        state=self.lyrics.state
        if not state.synced or not state.lines:return False
        index=active_line(state.lines,self.position)
        previous=self.current_line
        if not force and index==previous:return False
        self.current_line=index
        first=0 if force else max(0,min(previous,index))
        last=len(self.line_buttons) if force else min(len(self.line_buttons),max(previous,index)+1)
        for i in range(first,last):
            style=self.line_buttons[i].get_style_context()
            for cls,enabled in (('stage-line-active',i==index and bool(state.lines[i].text.strip())),
                                ('stage-line-past',i<index)):
                if enabled!=style.has_class(cls):
                    if enabled:style.add_class(cls)
                    else:style.remove_class(cls)
        self.pending_center=True
        self.snap_lyrics=previous==-2
        return False

    def center_line(self):
        if not self.visible or time.monotonic()<self.manual_until:return
        if not 0<=self.current_line<len(self.line_buttons):
            self.pending_center=False
            self.lyric_scroll_motion=None
            if self.current_line<0:
                self.lyrics_scroll.get_vadjustment().set_value(0)
            return
        line=self.line_buttons[self.current_line]
        if line.get_allocated_height()<=1:return
        point=line.translate_coordinates(self.lines_box,0,0)
        if point is None:return
        adjustment=self.lyrics_scroll.get_vadjustment()
        size=adjustment.get_page_size()
        if size<=1:return
        target=max(0,min(adjustment.get_upper()-size,point[1]+line.get_allocated_height()/2-size/2))
        current=adjustment.get_value()
        self.pending_center=False
        if self.snap_lyrics or not self.window.get_settings().get_property('gtk-enable-animations'):
            self.lyric_scroll_motion=None
            adjustment.set_value(target)
        elif abs(target-current)>.5:
            duration=min(.54,.31+abs(target-current)/max(1.,size)*.18)
            self.lyric_scroll_motion=(current,target,time.monotonic(),duration)
        else:
            self.lyric_scroll_motion=None
        self.snap_lyrics=False

    def advance_lyrics_scroll(self,now):
        motion=self.lyric_scroll_motion
        if not motion:return
        start,target,started,duration=motion
        reduced=not self.window.get_settings().get_property('gtk-enable-animations')
        fraction=1. if reduced else min(1.,max(0.,(now-started)/duration))
        # Start and settle gently while the highlight tracks the timestamp.
        eased=fraction*fraction*(3-2*fraction)
        self.lyrics_scroll.get_vadjustment().set_value(start+(target-start)*eased)
        if fraction>=1.:
            self.lyric_scroll_motion=None

    def on_manual_scroll(self,*_args):
        self.manual_until=time.monotonic()+7
        self.lyric_scroll_motion=None
        self.pending_center=True
        self.snap_lyrics=False
        return False

    def follow_lyrics(self):
        self.manual_until=0.
        self.pending_center=True
        self.center_line()

    def seek_line(self,index):
        state=self.lyrics.state
        if state.synced and index<len(state.lines) and self.host.progress_event.get_sensitive():
            self.host.seek_to(state.lines[index].seconds)
            self.manual_until=0.

    def retry_lyrics(self):
        h=self.host
        self.lyrics.set_track(h.title.get_text(),h.artist.get_text(),h.album.get_text(),h.length/1e6,force=True,yandex=yandex_recording(h))

    def fade_lines(self):
        height=self.lyrics_scroll.get_allocated_height()
        if height<80 or not self.line_buttons:return
        origin=self.lines_box.translate_coordinates(self.lyrics_scroll,0,0)
        if origin is None:return
        top=-origin[1]
        box_top=self.lines_box.get_allocation().y
        def row_top(button):
            return button.get_allocation().y-box_top
        first=max(0,bisect_left(self.line_buttons,top,key=row_top)-1)
        last=bisect_left(self.line_buttons,top+height,key=row_top)+1
        for line in self.line_buttons[first:last]:
            center=row_top(line)-top+line.get_allocated_height()/2
            opacity=max(0.,min(1.,center/44,(height-center)/44))
            if abs(line.get_opacity()-opacity)>.015:line.set_opacity(opacity)

    def animate(self,_window,clock):
        now=clock.get_frame_time()
        # The compositor fallback owns a monotonic GLib timer. A GDK frame
        # timestamp can lag behind a slow first paint; mixing the two clocks
        # could start the fade in the past and skip straight to its end.
        if not self.reveal.fallback:self.reveal.advance(now)
        if not self.visible:return False
        if self.reveal.active:return True
        self.motion.tick(now/1e6)
        dt=min(.05,(now-self.frame_time)/1e6) if self.frame_time else 1/60
        self.frame_time=now
        if self.page=='karaoke':self.karaoke.frame(time.monotonic())
        if self.page=='playing' and self.lyrics_visible:
            moment=time.monotonic()
            if self.pending_center:self.center_line()
            moving=self.lyric_scroll_motion is not None
            if moving:self.advance_lyrics_scroll(moment)
            if moving or moment-self.last_fade>.08:
                self.last_fade=moment;self.fade_lines()
        meter=self.host.meter
        playing=self.karaoke.heard_playing if self.page=='karaoke' and self.karaoke.audio.active else self.host.playing
        if self.mashup_active():playing=self.mashups.client.playing
        muted=self.mashups.client.muted if self.mashup_active() else self.host.sound.muted
        active=playing and not muted and time.monotonic()-meter.last_sample<.35
        targets=meter.levels if active else (0.,)*9
        filament=0.
        if (sys.platform=='darwin' and not active and playing and not muted
                and not self.mashup_active() and self.host.sound.web is not None):
            from platforms.macos.lamps import glow
            targets=glow(self.host.sound,time.monotonic())
            filament=sum(targets)/len(targets)
        if self.spread and self.page=='playing' and self.rim.get_settings().get_property('gtk-enable-animations'):
            level=self.rim_light+(max(targets)-self.rim_light)*(1-math.exp(-7*dt))
            if abs(level-self.rim_light)>.001:
                self.rim_light=level
                self.rim.set_opacity(min(1.,.32+.68*level))
        if not self.album_shelf.cue_open:
            self.volume_meter.advance(getattr(meter,'rms_level',0.) if active else filament,dt)
        for i,(old,target) in enumerate(zip(self.levels,targets)):
            rate=24. if target>old else 11.
            offset=old-target;momentum=self.velocities[i]+rate*offset;decay=math.exp(-rate*dt)
            self.levels[i]=max(0,min(1,target+(offset+momentum*dt)*decay))
            self.velocities[i]=(self.velocities[i]-rate*momentum*dt)*decay
        if self.album_shelf.cue_open:
            cue=self.album_shelf.cue
            cue.update_lamps(self.levels if cue.playing else (0.,)*9)
        else:self.equalizer.set_levels(self.levels)
        return True
