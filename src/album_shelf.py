"""The collection's record cabinet, sleeve and physical-edition card."""
import ctypes as C
from ctypes.util import find_library
from functools import lru_cache
import hashlib
import math
from pathlib import Path

from gi.repository import Atk, Gdk, GdkPixbuf, GLib, Gtk, Pango

from album_shelf_data import AlbumWishlist, edition_links, release_reference
from cover_pause_paint import bindings, gradient, rounded
from hardware_controls import MuteToggle, VolumeKnob, pixbuf
from listening_queue import matches
from paths import CONFIG_DIR
from record_inspector import CSS as INSPECTOR_CSS, INSPECT_ART_SIZE, RecordInspector, keyboard_click
from record_turntable import TurntablePaint
from room_showroom import CSS as SHOWROOM_CSS, RoomChoices, RoomShowroom
from source_picker import text


CSS = b'''
.record-cabinet { border-radius: 21px; border: 1px solid #58422f; background-color: #25180e; }
.record-plaque {padding: 0; background: transparent;}
.record-plaque-title {color: #fff0cf; font: 28px serif; text-shadow: 0 2px 6px black;}
.record-muted {color: #ddbb95; font-size: 13px;}
.record-plaque .record-muted, .shelf-index {color: #ffd08a; font-size: 13px; letter-spacing: 1px;}
.record-detail {padding: 17px; border-radius: 25px; border: 1px solid rgba(255,215,167,.52);
 border-top-color: #ffe3af; border-bottom-color: rgba(215,228,251,.48);
 background-color: #21160f;
 background-image: radial-gradient(ellipse at 2% 0%,rgba(255,174,79,.49),transparent 30%),
 radial-gradient(ellipse at 99% 100%,rgba(186,210,239,.19),transparent 24%),
 linear-gradient(132deg,rgba(168,88,35,.29),transparent 55%,rgba(0,0,0,.32));
 box-shadow: inset 0 2px 4px rgba(255,221,149,.4),inset -2px -2px 4px rgba(212,228,255,.18),inset 0 0 17px rgba(255,175,89,.09);}
.record-detail-title {color: #fff0d6; font: bold 26px serif;}
.shelf-wide .record-detail {padding: 32px; border-radius: 36px;}
.shelf-wide .record-detail-title {font-size: 38px;}
.shelf-wide .record-plaque-title {font-size: 34px;}
.ember-stage button.shelf-arrow {padding: 0; min-width: 30px; min-height: 30px; border-radius: 20px; font-size: 20px;}
.ember-stage .record-plaque button {padding: 2px 6px; min-height: 18px; font-size: 11px;}
.shelf-compact .record-plaque button {font-size: 10px;}
.shelf-wide .record-muted {font-size: 17px;}
.shelf-wide .record-detail button {font-size: 15px; min-height: 32px;}
.shelf-wide .record-detail .record-format-label, .shelf-wide .record-inspector-hint {font-size: 16px; color: #ffe4c1;}
.shelf-wide .record-detail button.record-inspect-cover {padding: 6px;}
.shelf-compact .record-plaque-title {font-size: 17px;}
.shelf-compact .record-detail-title {font-size: 20px;}
.shelf-compact .record-muted {font-size: 11px;}
.record-shelf-status { padding: 22px 28px; }
.record-format-label { color: #e3b57c; font-size: 11px; font-weight: bold; }
.record-detail-scroll, .record-detail-scroll viewport { background-color: transparent; border: none; }
.ember-stage button.record-spine, .ember-stage button.record-spine:hover,
.ember-stage button.record-spine:active, .ember-stage button.record-inspect-sleeve:hover,
.ember-stage button.record-inspect-sleeve:active {
  min-width: 0; min-height: 0; padding: 0; border: none; border-radius: 4px;
  background: transparent; box-shadow: none; }
.ember-stage button.record-spine:focus {
  outline: 1px solid #ffe1ad; outline-offset: -1px; }
.record-spine label { color: #f2dfc1; font-size: 10px; font-weight: bold;
  text-shadow: 0 1px rgba(0,0,0,.75); }
.record-spine:hover label, .record-spine.selected-spine label { color: #fff2d8; }
.ember-stage button.record-plaque-key, .ember-stage combobox.record-format button {
  color: #f4d7af; font-size: 12px; background-image: linear-gradient(to bottom,#34271d,#201913);
  border: 1px solid rgba(235,174,103,.32); border-radius: 11px;
  box-shadow: inset 0 1px rgba(247,205,142,.13); }
.ember-stage button.record-plaque-key:hover, .ember-stage combobox.record-format button:hover {
  background-image: linear-gradient(to bottom,#4c3626,#271d16); }
.record-shelf-dense .record-detail { padding: 7px 11px; }
.record-shelf-dense .record-detail-title { font-size: 17px; }
.record-detail-scroll scrollbar, .record-detail-scroll scrollbar trough {
  background: #231a14; border: none; box-shadow: none; }
.record-detail-scroll scrollbar slider { min-width: 4px; border-radius: 4px;
  background-color: rgba(206,164,116,.43); }
.record-turntable { background-color: #1e1714; }
.record-room-heading { padding: 7px 12px; border-radius: 12px; border: 1px solid rgba(237,197,146,.24);
  background-image: linear-gradient(150deg,rgba(57,42,31,.95),rgba(28,22,19,.94));
  box-shadow: inset 0 1px rgba(251,218,173,.13); }
.record-turntable-title { color: #f7e7cb; font-size: 17px; font-weight: bold; }
.record-turntable-status { color: #ddbd92; font-size: 12px; }
.record-deck-controls { background: none; border: none; box-shadow: none; }
.record-deck-readout { padding: 1px 5px 2px; border-radius: 3px;
  color: #e9bd83; font-family: monospace; font-size: 10px; font-weight: bold;
  background-image: linear-gradient(#160e09,#382419 86%,#654025);
  box-shadow: inset 0 2px 3px rgba(8,5,3,.89), 0 1px rgba(198,132,77,.52);
  text-shadow: 0 0 3px rgba(234,141,60,.44); }
.ember-stage button.record-deck-play { min-width: 25px; min-height: 25px; padding: 0;
  color: #302016; font-size: 11px; border-radius: 50%; border: 1px solid transparent;
  background-image: radial-gradient(circle at 46% 53%,#b5916a 13%,#a17c53 36%,
                      #7a5637 44%,#100905 49%,#241208 56%,transparent 70%),
                    linear-gradient(rgba(28,13,8,.89),rgba(45,21,10,.69) 53%,rgba(184,111,60,.58));
  box-shadow: inset 0 2px 3px rgba(24,10,5,.82), inset 0 -1px rgba(211,148,94,.52);
  text-shadow: 0 1px rgba(221,177,128,.45); }
.ember-stage button.record-deck-play:hover {
  background-image: radial-gradient(circle at 46% 53%,#c6a37e 13%,#af8860 36%,
                      #825b3a 44%,#100905 49%,#241208 56%,transparent 70%),
                    linear-gradient(rgba(28,13,8,.89),rgba(45,21,10,.69) 53%,rgba(184,111,60,.58)); }
.ember-stage button.record-deck-play:active {
  background-image: radial-gradient(circle at 46% 56%,#9a7857 13%,#866243 36%,
                      #5d3d28 43%,#100905 49%,#241208 56%,transparent 70%),
                    linear-gradient(rgba(28,13,8,.89),rgba(45,21,10,.69) 53%,rgba(184,111,60,.58)); }
.ember-stage button.record-deck-play:disabled { opacity: .77; }
.record-deck-volume-well, .ember-stage .record-deck-controls button.record-deck-mute {
  padding: 1px 2px; border-radius: 50%;
  background-image: radial-gradient(ellipse at 49% 43%,rgba(14,7,4,.98) 40%,
                     rgba(33,15,8,.86) 58%,rgba(99,51,25,.44) 68%,transparent 75%); }
.record-deck-volume-well { padding-left: 3px; padding-right: 3px;
  background-image: radial-gradient(ellipse at 49% 44%,#140a05 50%,
                     rgba(42,19,9,.95) 62%,rgba(158,94,51,.58) 71%,transparent 79%); }
.ember-stage button.record-deck-play:focus, .record-deck-volume:focus,
.ember-stage .record-deck-controls button.hardware-toggle:focus {
  outline: 1px solid rgba(233,184,126,.78); outline-offset: -1px; border-radius: 50%; }
.ember-stage .record-deck-contact, .ember-stage .record-deck-contact:hover,
.ember-stage .record-deck-contact:active, .ember-stage scale.record-deck-contact trough,
.ember-stage scale.record-deck-contact slider, .ember-stage scale.record-deck-contact highlight {
  min-width: 0; min-height: 0; margin: 0; padding: 0; border: 0;
  background-color: transparent; background-image: none; box-shadow: none; }
.ember-stage scale.record-deck-contact slider { min-width: 8px; min-height: 8px; }
.ember-stage .record-deck-contact:focus { outline: 1px solid rgba(245,211,156,.72); outline-offset: -2px; }
'''+INSPECTOR_CSS+SHOWROOM_CSS


@lru_cache(maxsize=1)
def lamp_socket():
    # The tinted bevel lets the wood underneath show through along the cut.
    return pixbuf('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 58">
      <defs>
        <linearGradient id="cut" x2=".19" y2="1">
          <stop stop-color="#140a05" stop-opacity=".84"/>
          <stop offset=".35" stop-color="#2b150a" stop-opacity=".55"/>
          <stop offset=".77" stop-color="#a5673a" stop-opacity=".52"/>
          <stop offset="1" stop-color="#d9a372" stop-opacity=".69"/>
        </linearGradient>
        <linearGradient id="wall" x1=".25" x2=".76" y2="1">
          <stop stop-color="#0e0704"/><stop offset=".41" stop-color="#281409"/>
          <stop offset=".78" stop-color="#60361e"/><stop offset="1" stop-color="#8a5834"/>
        </linearGradient>
      </defs>
      <rect x="2.3" y=".25" width="31.4" height="57.5" rx="15.7" fill="url(#cut)"/>
      <rect x="4.15" y="1.4" width="27.7" height="54.1" rx="13.85" fill="url(#wall)"/>
      <rect x="6.5" y="5.1" width="23.8" height="48.2" rx="11.9" fill="#140e09"/>
      <path d="M8 49q6 7 16.5 4" fill="none" stroke="#d39053" stroke-opacity=".37" stroke-width=".65"/>
    </svg>''',72,116)


def caption(value, style, wrap=False):
    label = Gtk.Label(label=value, xalign=0)
    label.get_style_context().add_class(style)
    if wrap:
        label.set_width_chars(1)
        label.set_line_wrap(True)
        label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    return label


def key(value, callback, style='stage-quiet'):
    button = Gtk.Button(label=value)
    button.get_style_context().add_class(style)
    button.connect('clicked', lambda *_: callback())
    return button


def cabinet_geometry(width, height):
    """Keep the photographed objects proportional at all window ratios."""
    scene_height = min(height, width * (2/3))
    return (height-scene_height)/2, scene_height


@lru_cache(maxsize=1)
def pixbuf_cairo():
    gdk = C.CDLL(find_library('gdk-3'))
    gdk.gdk_cairo_set_source_pixbuf.argtypes = [C.c_void_p,C.c_void_p,C.c_double,C.c_double]
    gdk.gdk_cairo_set_source_pixbuf.restype = None
    return gdk


class ShelfDrawing(Gtk.DrawingArea):
    def __init__(self, paint):
        super().__init__()
        self.c, signals, self.pointer = bindings()
        self.gdk = pixbuf_cairo()
        self.draw_callback = C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p,C.c_void_p)(
            lambda _widget,cr,_data: paint(cr) or False)
        pointer = self.pointer(self.__gpointer__,None)
        handler = signals.g_signal_connect_data(pointer,b'draw',self.draw_callback,None,None,0)
        self.connect('destroy',lambda *_:signals.g_signal_handler_disconnect(pointer,handler))

    def paint_pixbuf(self, cr, pixels, x, y, width, height):
        c = self.c
        c.cairo_save(cr)
        c.cairo_translate(cr,x,y)
        c.cairo_scale(cr,width/pixels.get_width(),height/pixels.get_height())
        self.gdk.gdk_cairo_set_source_pixbuf(cr,self.pointer(pixels.__gpointer__,None),0,0)
        c.cairo_pattern_set_filter(c.cairo_get_source(cr),4)
        c.cairo_paint(cr)
        c.cairo_restore(cr)


SPINE_COLORS = (
    (.52,.25,.18), (.28,.40,.32), (.56,.36,.19),
    (.39,.28,.40), (.24,.37,.49), (.45,.43,.25),
)


class SpinePrint(ShelfDrawing):
    def __init__(self, color, side, face):
        super().__init__(self.paint)
        self.color, self.side, self.face = color, side, face
        self.art = None
        self.selected = self.highlighted = False

    def set_art(self, pixels):
        if pixels is None:
            return
        self.art = pixels
        raw = pixels.get_pixels()
        channels, stride = pixels.get_n_channels(), pixels.get_rowstride()
        xs = (pixels.get_width()//5, pixels.get_width()//2, 4*pixels.get_width()//5)
        ys = (pixels.get_height()//5, pixels.get_height()//2, 4*pixels.get_height()//5)
        samples = [raw[y*stride+x*channels:y*stride+x*channels+3] for y in ys for x in xs]
        self.color = tuple(.13 + .45*sum(sample[i] for sample in samples)/2300 for i in range(3))
        self.queue_draw()

    def paint(self, cr):
        c = self.c
        w, h = self.get_allocated_width(), self.get_allocated_height()
        if w < 10 or h < 45:
            return False
        y = 3 if self.selected else 2 if self.highlighted else 9
        x, width, height = 1., w-2., h-6-y
        if self.selected:
            slot=gradient(c,0,0,w,0,((0,1,.59,.19,1),(.12,.27,.11,.025,1),(.48,.045,.02,.01,1),(.88,.16,.05,.01,1),(1,1,.68,.26,1)))
            c.cairo_rectangle(cr,0,y,w,height);c.cairo_set_source(cr,slot);c.cairo_fill(cr);c.cairo_pattern_destroy(slot)
            c.cairo_set_source_rgba(cr,1,.67,.23,1)
            c.cairo_rectangle(cr,0,y,w,2);c.cairo_rectangle(cr,0,y+height-2,w,2);c.cairo_fill(cr)
            return False
        warm = 1. if self.highlighted else .62 if self.selected else .35
        spine = 19 if self.face else width
        face = width-spine
        edge = x+face if self.side < 0 else x
        print_x = x if self.side < 0 else x+spine
        red, green, blue = self.color
        shadow = gradient(c,0,h-9,0,h,((0,.06,.025,.009,0),(.56,.06,.025,.009,.75),(1,.06,.025,.009,0)))
        c.cairo_rectangle(cr,0,h-9,w,9)
        c.cairo_set_source(cr,shadow);c.cairo_fill(cr);c.cairo_pattern_destroy(shadow)
        c.cairo_save(cr)
        rounded(c,cr,x,y,width,height,2.8);c.cairo_clip(cr)
        c.cairo_set_source_rgba(cr,red*.42,green*.42,blue*.42,1.);c.cairo_paint(cr)
        if self.face and self.art:
            c.cairo_save(cr)
            c.cairo_rectangle(cr,print_x,y,face,height);c.cairo_clip(cr)
            image_width = height*self.art.get_width()/self.art.get_height()
            visible_edge = .70 if self.side < 0 else .30
            self.paint_pixbuf(cr,self.art,print_x-(image_width-face)*visible_edge,y,image_width,height)
            c.cairo_restore(cr)
        jacket = gradient(c,edge,0,edge+spine,0,(
            (0,.07,.045,.033,1),(.13,red*.92,green*.92,blue*.92,1),
            (.35,red*.72,green*.72,blue*.72,1),(.73,red*.82,green*.82,blue*.82,1),
            (.94,red*.52,green*.52,blue*.52,1),(1,.06,.042,.031,1)))
        c.cairo_rectangle(cr,edge,y,spine,height)
        c.cairo_set_source(cr,jacket);c.cairo_fill(cr);c.cairo_pattern_destroy(jacket)
        sheen = gradient(c,0,y,0,y+height,(
            (0,1,.79,.52,.35*warm),(.16,1,.77,.51,.09*warm),(.55,.05,.027,.014,.04),
            (.90,.05,.027,.014,.19),(1,.04,.02,.01,.49)))
        c.cairo_set_source(cr,sheen);c.cairo_paint(cr);c.cairo_pattern_destroy(sheen)
        # Ink bands and folded paper catch the shelf lamp along the edges.
        c.cairo_set_source_rgba(cr,.99,.76,.48,.26+.25*warm)
        for line in (y+8,y+height-16,y+height-13):
            c.cairo_rectangle(cr,edge+3,line,max(10.,spine-6),.75)
        c.cairo_rectangle(cr,x,y,width,1)
        c.cairo_rectangle(cr,x,y+1,1,height-2)
        c.cairo_fill(cr)
        c.cairo_set_source_rgba(cr,.02,.014,.01,.66)
        c.cairo_rectangle(cr,x+width-1,y,1,height)
        c.cairo_rectangle(cr,x,y+height-1,width,1)
        c.cairo_fill(cr)
        c.cairo_restore(cr)
        return False


class RecordSpine(Gtk.Button):
    def __init__(self, release, width, height, side, front, artwork, choose):
        super().__init__()
        self.get_style_context().add_class('record-spine')
        self.set_valign(Gtk.Align.END)
        self.get_accessible().set_name(release['title'])
        self.get_accessible().set_description(release.get('artist',''))
        seed = hashlib.blake2s(release['uri'].encode(),digest_size=2).digest()
        self.print = SpinePrint(SPINE_COLORS[seed[0]%len(SPINE_COLORS)],side,front)
        self.print.set_size_request(width,height-seed[1]%11)
        surface = Gtk.Overlay()
        surface.add(self.print)
        title = Gtk.Label(label=release['title'],angle=90,halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
        title.set_ellipsize(Pango.EllipsizeMode.END)
        title.set_max_width_chars(max(6,min(24,(height-32)//7)))
        if front:
            shift = (width-20)//2
            (title.set_margin_start if side < 0 else title.set_margin_end)(shift*2)
        self.spine_title=title
        surface.add_overlay(title)
        surface.set_overlay_pass_through(title,True)
        self.add(surface)
        self.connect('clicked',lambda *_:choose(release,animate=True))
        self.connect('state-flags-changed',self.update_highlight)
        if front and release.get('image'):
            photo = Gtk.Image()
            self.connect('destroy',lambda *_:photo.destroy())
            artwork.load(photo,release['image'],320,0,high_quality=True,keep_aspect=True,
                         on_loaded=self.print.set_art)

    def update_highlight(self, *_):
        flags = Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.FOCUSED
        highlighted = bool(self.get_state_flags() & flags)
        if self.print.highlighted != highlighted:
            self.print.highlighted = highlighted
            self.print.queue_draw()

    def set_selected(self, selected):
        if self.print.selected == selected:
            return
        self.print.selected = selected
        self.spine_title.set_opacity(0 if selected else 1)
        style = self.get_style_context()
        (style.add_class if selected else style.remove_class)('selected-spine')
        self.print.queue_draw()


class Sleeve(ShelfDrawing):
    def __init__(self):
        super().__init__(self.paint)
        self.art = None
        self.jacket=None
        self.disc=None
        self.baked=None
        self.connect('destroy',self.clear_layers)
        self.highlighted = False
        self.started = 0
        self.tick = 0
        self.amount = 1.
        self.connect('unmap', lambda *_: self.finish())

    def finish(self):
        if self.tick:self.remove_tick_callback(self.tick);self.tick=0
        self.amount = 1.

    def pull(self,origin):
        self.origin=origin
        self.finish()
        if self.get_mapped() and Gtk.Settings.get_default().get_property('gtk-enable-animations'):
            self.started = None
            self.amount = 0.
            self.tick = self.add_tick_callback(self.animate)
        self.queue_draw()

    def animate(self, _widget, clock):
        # Commit the new artwork and panel layout before timing the lift.
        if self.started is None:
            self.started = 0
            return True
        if not self.started:
            self.started = clock.get_frame_time()
        progress = max(0., min(1., (clock.get_frame_time()-self.started)/940000))
        previous=self.bounds()
        self.amount = progress
        for rect in (previous,self.bounds()):self.queue_draw_area(*rect)
        if progress >= 1:
            self.tick = 0
            return False
        return True

    def geometry(self):
        width, height = self.get_allocated_width(), self.get_allocated_height()
        top,scene=cabinet_geometry(width,height)
        def ease(t):
            t=max(0.,min(1.,t))
            return t*t*t*(10+t*(-15+6*t))
        lift=ease((self.amount-.08)/.63)
        reveal=ease((self.amount-.57)/.43)
        turn=ease(self.amount/.46)
        edge=min(scene*.49,width*.302)
        size=scene*.22+(edge-scene*.22)*lift
        half=size/2
        origin=getattr(self,'origin',.54)
        x=width*(origin+(.54-origin)*lift)
        y=top+scene*(.79-.207*lift-.055*math.sin(math.pi*lift))-half*lift
        base=top+scene*.588
        return x,y,size,turn,reveal,edge,scene,base,lift

    def bounds(self):
        x,y,size,turn,reveal,_,_,_,lift=self.geometry()
        if self.amount>=.71:
            return int(x+.46*size)-4,int(y-.5*size)-4,int(.53*size)+10,int(size)+10
        extent = .53 + .06 * math.sin(math.pi * lift)
        return (int(x-size*extent)-6, int(y-size*extent)-6,
                int(size*(2*extent+.48*reveal))+14, int(size*(2*extent))+14)

    def highlight(self, button, *_):
        flags = Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.FOCUSED
        highlighted = bool(button.get_state_flags() & flags)
        if self.highlighted != highlighted:
            self.highlighted = highlighted
            self.queue_draw()

    def clear_layers(self,*_):
        for surface in (self.jacket,self.disc):
            if surface:self.c.cairo_surface_destroy(surface)
        self.jacket=self.disc=self.baked=None

    def bake(self,side,draw):
        c=self.c
        surface=c.cairo_image_surface_create(0,side,side)
        cr=c.cairo_create(surface)
        try:
            c.cairo_translate(cr,side/2,side/2)
            draw(cr)
        finally:c.cairo_destroy(cr)
        return surface

    def draw_disc(self,cr):
        c=self.c
        radius=246.
        vinyl=gradient(c,-radius*.6,-radius,radius*.6,radius,((0,.03,.025,.024,1),(.28,.11,.085,.07,1),(.42,.76,.45,.18,1),(.48,.17,.12,.08,1),(.57,.03,.024,.022,1),(.86,.08,.07,.07,1),(1,.018,.014,.014,1)))
        c.cairo_arc(cr,0,0,radius,0,math.tau);c.cairo_set_source(cr,vinyl);c.cairo_fill(cr);c.cairo_pattern_destroy(vinyl)
        c.cairo_set_line_width(cr,1.);c.cairo_set_source_rgba(cr,.86,.65,.43,.12)
        for groove in range(37,100):
            c.cairo_new_sub_path(cr);c.cairo_arc(cr,0,0,radius*groove/100,0,math.tau)
        c.cairo_stroke(cr)
        for ratio,color in ((.35,(.58,.11,.035)),(.325,(.36,.038,.018)),(.033,(.02,.01,.01))):
            c.cairo_arc(cr,0,0,radius*ratio,0,math.tau);c.cairo_set_source_rgba(cr,*color,1);c.cairo_fill(cr)

    def draw_jacket(self,cr):
        c=self.c
        size,half=512.,256.
        cover_edge = gradient(c,-half,-half,half,half,(
            (0,.65,.39,.18,1),(.20,.28,.16,.091,1),(.44,.10,.070,.052,1),
            (.68,.12,.082,.054,1),(.88,.43,.24,.12,1),(1,.12,.063,.029,1)))
        rounded(c,cr,-half-5,-half-2,size+11,size+9,5)
        c.cairo_set_source_rgba(cr,.04,.021,.010,.90);c.cairo_fill(cr)
        rounded(c,cr,-half-3,-half-2,size+7,size+5,3.5)
        c.cairo_set_source(cr,cover_edge);c.cairo_fill(cr);c.cairo_pattern_destroy(cover_edge)
        c.cairo_save(cr)
        rounded(c,cr,-half,-half,size,size,2.5);c.cairo_clip(cr)
        c.cairo_set_source_rgba(cr,.07,.044,.029,1.);c.cairo_paint(cr)
        scale = min(size/self.art.get_width(),size/self.art.get_height())
        print_width, print_height = self.art.get_width()*scale,self.art.get_height()*scale
        self.paint_pixbuf(cr,self.art,-print_width*.5,-print_height*.5,print_width,print_height)
        reflected = gradient(c,-half,-half,half,half,(
            (0,1,.84,.63,.35 if self.highlighted else .24),
            (.14,1,.83,.60,.12 if self.highlighted else .08),(.46,1,.80,.52,0),
            (.80,.06,.035,.020,0),(1,.06,.035,.020,.18)))
        c.cairo_set_source(cr,reflected);c.cairo_paint(cr);c.cairo_pattern_destroy(reflected)
        c.cairo_restore(cr)
        rounded(c,cr,-half,-half,size,size,2.5)
        c.cairo_set_source_rgba(cr,1,.78,.49,.88 if self.highlighted else .56)
        c.cairo_set_line_width(cr,.85);c.cairo_stroke(cr)
        c.cairo_set_source_rgba(cr,1,.86,.65,.40)
        c.cairo_rectangle(cr,-half-1.8,-half+4,.8,size-7)
        c.cairo_rectangle(cr,-half+3,-half-1.6,size-7,.8)
        c.cairo_fill(cr)

    def paint(self, cr):
        if self.art is None:
            return False
        width=self.get_allocated_width()
        c=self.c
        x,y,size,turn,reveal,edge,scene,base,lift=self.geometry()
        if size<10:return False
        half=size/2
        if self.disc is None:self.disc=self.bake(512,self.draw_disc)
        if self.baked!=(self.art,self.highlighted):
            if self.jacket:self.c.cairo_surface_destroy(self.jacket)
            self.jacket=self.bake(536,self.draw_jacket)
            self.baked=(self.art,self.highlighted)
        # The stand stays on the shelf as the jacket turns out of its slot.
        stand=gradient(c,0,base,0,base+scene*.031,((0,.93,.59,.27,1),(.14,.43,.20,.07,1),(.75,.21,.08,.03,1),(1,.06,.02,.01,1)))
        rounded(c,cr,width*.54-edge*.57,base,edge*1.14,scene*.031,3)
        c.cairo_set_source(cr,stand);c.cairo_fill(cr);c.cairo_pattern_destroy(stand)
        if reveal>0:
            c.cairo_save(cr)
            c.cairo_translate(cr,x+size*.475*reveal,y)
            c.cairo_scale(cr,size/512,size/512)
            c.cairo_set_source_surface(cr,self.disc,-256,-256)
            # Only the exposed crescent can be visible past the jacket.
            left = 210 - 244*reveal
            c.cairo_pattern_set_filter(c.cairo_get_source(cr),4)
            c.cairo_rectangle(cr,left,-252,252-left,504);c.cairo_fill(cr)
            c.cairo_restore(cr)
        shadow = c.cairo_pattern_create_radial(0,0,.08,0,0,1)
        for stop in ((0,.095,.040,.013,.86),(.55,.072,.032,.011,.65),(1,.072,.032,.011,0)):
            c.cairo_pattern_add_color_stop_rgba(shadow,*stop)
        c.cairo_save(cr)
        c.cairo_translate(cr,x+4,y+half+4)
        c.cairo_scale(cr,size*.54,max(3.,size*.037))
        c.cairo_rectangle(cr,-1,-1,2,2)
        c.cairo_set_source(cr,shadow);c.cairo_fill(cr)
        c.cairo_restore(cr);c.cairo_pattern_destroy(shadow)
        c.cairo_save(cr)
        c.cairo_translate(cr,x,y)
        c.cairo_rotate(cr,-.028*turn-.12*math.sin(math.pi*lift))
        c.cairo_scale(cr,.12+.88*turn,1.)
        c.cairo_scale(cr,size/512,size/512)
        c.cairo_set_source_surface(cr,self.jacket,-268,-268)
        c.cairo_pattern_set_filter(c.cairo_get_source(cr),4)
        c.cairo_rectangle(cr,-267,-267,534,534);c.cairo_fill(cr)
        c.cairo_restore(cr)
        return False


class RecordCue(Gtk.Overlay):
    """Keep the cue on the GTK clock and signal after its seated frame paints."""

    def __init__(self, close, landed):
        super().__init__()
        self.get_style_context().add_class('record-turntable')
        self.set_halign(Gtk.Align.FILL)
        self.set_valign(Gtk.Align.FILL)
        self.landed_callback = landed
        self.progress = 0.
        self.landed = self.armed = self.playing = False
        self.started = self.last_frame = None
        self.tick = 0
        self.spin = 0.
        self.needle = self.needle_drawn = 0.
        self.needle_sample = None
        self.needle_at = 0
        self.art = None
        self.hardware = None
        self.canvas = ShelfDrawing(self.paint)
        self.canvas.set_size_request(-1,120)
        self.add(self.canvas)
        header = Gtk.Box(spacing=9,halign=Gtk.Align.START,valign=Gtk.Align.START,margin=18)
        self.back = keyboard_click(key('',close,'record-inspector-key'))
        self.back.set_valign(Gtk.Align.CENTER)
        header.pack_start(self.back,False,False,0)
        plaque = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
        plaque.get_style_context().add_class('record-room-heading')
        self.title = caption('','record-turntable-title')
        self.title.set_ellipsize(Pango.EllipsizeMode.END)
        self.title.set_max_width_chars(25)
        title_line = Gtk.Box(spacing=8)
        title_line.pack_start(self.title,False,False,0)
        self.native_count = caption('','record-turntable-status')
        self.native_count.set_no_show_all(True)
        title_line.pack_start(self.native_count,False,False,0)
        plaque.pack_start(title_line,False,False,0)
        self.status = caption('','record-turntable-status')
        self.status.set_max_width_chars(32)
        self.status.set_line_wrap(True)
        self.status.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.status.set_lines(2)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        plaque.pack_start(self.status,False,False,0)
        header.pack_start(plaque,False,False,0)
        self.add_overlay(header)
        self.renderer = TurntablePaint(self.canvas)
        self.connect('map',lambda *_:self.start_motion())
        self.connect('unmap',lambda *_:self.stop_clock())
        self.connect('destroy',lambda *_:self.clear())

    def apply_appearance(self, deck, room):
        self.renderer.set_room(room)
        self.renderer.set_deck(deck)
        if self.hardware is not None:
            self.select_controls()
            self.queue_resize()
        self.canvas.queue_draw()

    def mount_controls(self, spectrum, play, volume, mute):
        self.spectrum = spectrum
        self.levels = (0.,)*9
        self.hardware = Gtk.Box(spacing=8)
        self.hardware.get_style_context().add_class('record-deck-controls')
        self.lamp_socket = lamp_socket()
        self.lamps = ShelfDrawing(self.paint_lamps)
        self.lamps.set_size_request(84,22)
        spectrum.connect('ready',lambda *_:self.lamps.queue_draw())
        self.hardware.pack_start(self.lamps,True,True,1)
        self.counter = caption('','record-deck-readout')
        self.counter.set_valign(Gtk.Align.CENTER)
        self.hardware.pack_start(self.counter,False,False,2)
        self.transport = keyboard_click(key('▶',play,'record-deck-play'))
        self.transport.set_valign(Gtk.Align.CENTER)
        self.hardware.pack_start(self.transport,False,False,0)
        self.mute = keyboard_click(MuteToggle(mute,sprite_height=33))
        self.mute.set_compact(True)
        self.mute.get_style_context().add_class('record-deck-mute')
        self.mute.get_accessible().set_name(text('Mute','Отключить звук'))
        self.hardware.pack_start(self.mute,False,False,0)
        self.volume = VolumeKnob(volume,sprite_height=34)
        self.volume.set_compact(True)
        self.volume.get_style_context().add_class('record-deck-volume')
        self.volume.ember_key_handler = self.volume._key
        volume_well = Gtk.Box(valign=Gtk.Align.CENTER)
        volume_well.get_style_context().add_class('record-deck-volume-well')
        volume_well.pack_start(self.volume,False,False,0)
        self.hardware.pack_start(volume_well,False,False,0)
        self.add_overlay(self.hardware)
        self.hardware.show_all()
        self.hardware.set_no_show_all(True)
        self.mount_native_controls(play,volume,mute)
        self.connect('get-child-position',self.position_hardware)
        self.select_controls()

    def mount_native_controls(self, play, volume, mute):
        def change_volume(value):
            self.update_native_face(value,*self.native_state[1:])
            volume(value)

        self.native_state = (1.,False,False)
        self.native_paint = ShelfDrawing(self.paint_native)
        self.native_paint.set_no_show_all(True)
        self.add_overlay(self.native_paint)
        self.set_overlay_pass_through(self.native_paint,True)
        self.native_play = keyboard_click(key('',play,'record-deck-contact'))
        self.native_mute = keyboard_click(key('',mute,'record-deck-contact'))
        self.native_mute.get_accessible().set_role(Atk.Role.TOGGLE_BUTTON)
        for button in (self.native_play,self.native_mute):
            button.set_focus_on_click(False)
        self.native_dial = VolumeKnob(change_volume)
        self.native_dial.image.set_no_show_all(True)
        self.native_dial.set_above_child(True)
        self.native_dial.set_visible_window(True)
        self.native_dial.set_valign(Gtk.Align.FILL)
        self.native_dial.ember_key_handler = self.native_dial._key
        self.fader = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL,0,1,.02)
        self.fader.set_inverted(True)
        self.fader.set_draw_value(False)
        self.fader.get_accessible().set_name(text('Volume','Громкость'))
        self.fader_changed = self.fader.connect('value-changed',lambda slider:change_volume(slider.get_value()))
        self.native_parts = {self.native_play:'transport', self.native_mute:'mute',
                             self.native_dial:'volume', self.fader:'volume'}
        for widget in self.native_parts:
            widget.set_no_show_all(True)
            widget.get_style_context().add_class('record-deck-contact')
            self.add_overlay(widget)
        for widget in (self.native_dial,self.fader):
            widget.set_tooltip_text(text('Volume','Громкость'))

    def select_controls(self):
        native = bool(self.renderer.native_mounts)
        deck = self.renderer.deck_id
        self.hardware.set_visible(not native)
        self.native_paint.set_visible(native)
        self.native_play.set_visible(native)
        self.native_mute.set_visible(native)
        self.native_dial.set_visible(native and deck == 'studio')
        self.fader.set_visible(native and deck != 'studio')
        self.native_count.set_visible(native and bool(self.native_count.get_text()))
        self.native_paint.queue_draw()

    def position_hardware(self, _overlay, widget, area):
        width, height = self.get_allocated_width(), self.get_allocated_height()
        if widget is self.hardware:
            bounds = self.renderer.controls_bounds(width,height)
        elif part := self.native_parts.get(widget):
            if not (mount := self.renderer.native_mounts.get(part)):
                return False
            bounds = self.renderer.project_mount(width,height,mount)
        else:
            return False
        area.x,area.y,area.width,area.height = bounds
        return True

    def paint_native(self, cr):
        width,height = self.native_paint.get_allocated_width(),self.native_paint.get_allocated_height()
        self.renderer.paint_native_controls(cr,width,height,*self.native_state,self.levels)

    def redraw_native(self, bounds):
        self.native_paint.queue_draw_area(*self.renderer.damage(
            self.native_paint.get_allocated_width(),self.native_paint.get_allocated_height(),
            *self.renderer.deck_bounds(bounds)))

    def update_native_face(self, volume, playing, muted):
        state = (volume,playing,muted)
        if state != self.native_state:
            self.native_state = state
            if self.renderer.native_mounts:
                self.redraw_native((515,125,642,208))

    def paint_lamps(self, cr):
        width,height = self.lamps.get_allocated_width(),self.lamps.get_allocated_height()
        slot = width/len(self.levels)
        tube_height = min(height-4,slot*1.6,40)
        tube_width = tube_height*.625
        if tube_height <= 0:
            return
        frames = self.spectrum.full_frames
        y = (height-tube_height)/2
        for index,level in enumerate(self.levels):
            x = (index+.5)*slot-tube_width/2
            picture = frames[round(level*(len(frames)-1))]
            self.lamps.paint_pixbuf(cr,self.lamp_socket,x,y,tube_width,tube_height)
            self.lamps.paint_pixbuf(cr,picture,x+tube_width*.075,y+tube_height*.077,
                                    tube_width*.88,tube_height*.86)

    def update_lamps(self, levels):
        steps = len(self.spectrum.full_frames)-1
        levels = tuple(round(level*steps)/steps for level in levels)
        if self.hardware and levels != self.levels:
            self.levels = levels
            if meter := self.renderer.native_mounts.get('meter'):
                self.redraw_native(meter)
            else:
                self.lamps.queue_draw()

    def update_hardware(self, playing, enabled, volume, muted, sound_available, index, total):
        if self.hardware is None:
            return
        icon = 'Ⅱ' if playing else '▶'
        if self.transport.get_label() != icon:
            self.transport.set_label(icon)
        name = text('Pause','Пауза') if playing else text('Play','Воспроизвести')
        if self.transport.get_accessible().get_name() != name:
            self.transport.get_accessible().set_name(name)
        self.transport.set_sensitive(enabled)
        self.mute.set_state(volume,muted,sound_available)
        self.mute.get_accessible().set_description(text('Unmute','Включить звук') if muted else text('Mute','Отключить звук'))
        self.volume.set_state(volume,muted,sound_available)
        self.fader.set_sensitive(sound_available)
        if self.fader.get_value() != volume:
            with self.fader.handler_block(self.fader_changed):
                self.fader.set_value(volume)
        self.native_dial.set_state(volume,muted,sound_available)
        self.native_play.set_sensitive(enabled)
        self.native_mute.set_sensitive(sound_available)
        if self.native_play.get_tooltip_text() != name:
            self.native_play.set_tooltip_text(name)
            self.native_play.get_accessible().set_name(name)
        mute_name = text('Unmute','Включить звук') if muted else text('Mute','Отключить звук')
        if self.native_mute.get_tooltip_text() != mute_name:
            self.native_mute.set_tooltip_text(mute_name)
            self.native_mute.get_accessible().set_name(mute_name)
            self.native_mute.get_accessible().notify_state_change(Atk.StateType.CHECKED,not muted)
        self.update_native_face(volume,playing,muted)
        count = f'{index:02d}/{total:02d}' if total else '–'
        if self.counter.get_text() != count:
            self.counter.set_text(count)
            self.native_count.set_text(count if total else '')
            self.native_count.set_visible(bool(total and self.renderer.native_mounts))

    def paint(self, cr):
        self.renderer.paint(cr,self.canvas.get_allocated_width(),self.canvas.get_allocated_height(),
                            self.progress,self.spin,self.needle)

    def prepare(self, album, pixels):
        self.clear()
        self.armed = True
        self.title.set_text(album['title'])
        self.back.set_label(text('Esc · Cancel','Esc · Отмена'))
        self.status.set_text(text('Cueing the record…','Ставлю пластинку…'))
        self.set_art(pixels)

    def set_art(self, pixels):
        if pixels is not self.art or self.renderer.stage is None:
            self.art = pixels
            self.renderer.set_art(pixels)
            self.canvas.queue_draw()

    def start_motion(self):
        if not self.armed or not self.get_mapped():
            return
        if not self.get_settings().get_property('gtk-enable-animations'):
            if not self.landed:
                self.progress = 1.
                self.canvas.queue_draw()
                self.mark_landed()
            return
        if not self.tick and (not self.landed or self.playing):
            self.tick = self.add_tick_callback(self.frame)

    def mark_landed(self):
        self.landed = True
        self.landed_callback()

    def frame(self, _widget, clock):
        now = clock.get_frame_time()
        if self.landed and self.playing:
            if self.last_frame is not None:
                dt = max(0.,(now-self.last_frame)/1_000_000)
                self.spin = (self.spin+dt*3.49)%math.tau
                if self.needle_sample:
                    elapsed,total,remaining = self.needle_sample
                    projected = min(remaining,.85,max(0.,(now-self.needle_at)/1_000_000))
                    goal = min(1.,(elapsed+projected)/total)
                    if goal > self.needle:
                        self.needle += (goal-self.needle)*-math.expm1(-dt/.24)
                        self.redraw_needle()
            self.last_frame = now
            self.canvas.queue_draw_area(*self.renderer.label_damage(
                self.canvas.get_allocated_width(),self.canvas.get_allocated_height()))
            return True
        elif not self.landed and self.progress < 1.:
            if self.started is None:
                self.started = now
            previous = self.progress
            self.progress = min(1.,(now-self.started)/1_350_000)
            self.canvas.queue_draw_area(*self.renderer.cue_damage(
                self.canvas.get_allocated_width(),self.canvas.get_allocated_height(),
                previous,self.progress))
        elif not self.landed:
            self.mark_landed()
        if self.landed and not self.playing:
            self.tick = 0
            return False
        return True

    def sync_needle(self, elapsed, total, remaining, playing):
        sample = elapsed,total,remaining
        first = self.needle_sample is None
        if first or sample != self.needle_sample or playing != self.playing:
            self.needle_sample = sample
            self.needle_at = GLib.get_monotonic_time()
        animations = self.get_settings().get_property('gtk-enable-animations')
        if first or not animations or not playing:
            self.needle = max(self.needle,min(1.,elapsed/total))
            self.redraw_needle(force=True)

    def redraw_needle(self, force=False):
        difference = abs(self.needle-self.needle_drawn)
        if difference >= .001 or force and difference > 0:
            self.needle_drawn = self.needle
            self.canvas.queue_draw_area(*self.renderer.arm_damage(
                self.canvas.get_allocated_width(),self.canvas.get_allocated_height()))

    def set_playing(self, playing):
        if self.playing != playing:
            self.playing = playing
            self.last_frame = None
            if playing:
                self.start_motion()
            elif self.landed:
                self.stop_clock()

    def stop_clock(self):
        if self.tick:
            self.remove_tick_callback(self.tick)
            self.tick = 0
        self.last_frame = None

    def clear(self):
        self.stop_clock()
        self.renderer.clear()
        self.art = None
        self.progress = self.spin = self.needle = self.needle_drawn = 0.
        self.needle_sample = None
        self.landed = self.armed = self.playing = False
        self.started = None


class AlbumShelf(Gtk.Box):
    def __init__(self, artwork, wishlist_path, details, play, cancel_play, load_more, retry):
        super().__init__(spacing=13)
        self.artwork = artwork
        self.wishlist = AlbumWishlist(wishlist_path)
        self.details, self.play, self.cancel_play, self.load_more = details, play, cancel_play, load_more
        self.source = ''
        self.albums, self.items, self.spines = [], [], []
        self.capacity, self.page = 18, 0
        self.spine_room = 0
        self.spine_height = 130
        self.current = None
        self.pending_play = None
        self.cue_committed = False
        self.cue_seen_playing = False
        self.cue_origin = None
        self.more = self.saved = self.loading = self.preparing = False
        self.error = ''
        self.fit_idle = 0
        self.inspector_fit_idle = 0
        self.dimensions = None
        self.photo = Gtk.Image()
        self.inspection_photo = Gtk.Image()
        self.connect('destroy',self.dispose)
        self.connect('unmap',self.hide_scene)
        self.stack = Gtk.Stack(hhomogeneous=False,vhomogeneous=False)
        self.pack_start(self.stack,True,True,0)
        self.scene = Gtk.Box(spacing=13)
        self.stack.add_named(self.scene,'shelf')
        self.inspector = RecordInspector(self.close_inspector,self.open_inspected_details,self.play_selected)
        self.stack.add_named(self.inspector,'inspect')
        self.cue = RecordCue(self.close_cue,self.start_when_ready)
        self.room_visibility = None
        self.room_overlay = None
        self.room_choices = RoomChoices(CONFIG_DIR / 'vinyl-room.json')
        self.showroom = None
        self.stack.add_named(self.cue,'turntable')
        self.stack.connect('size-allocate',self.fit_inspector)
        cabinet = Gtk.Overlay()
        cabinet.get_style_context().add_class('record-cabinet')
        self.canvas = ShelfDrawing(self.paint_cabinet)
        self.canvas.set_size_request(260, 172)
        self.cabinet_cache=None
        self.texture = None
        cabinet.add(self.canvas)
        self.scene.pack_start(cabinet,True,True,0)
        self.plaque = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3,
                             halign=Gtk.Align.CENTER, valign=Gtk.Align.START)
        self.plaque.set_halign(Gtk.Align.START)
        self.plaque.get_style_context().add_class('record-plaque')
        self.plaque.pack_start(caption(text('My collection','Моя коллекция'),'record-plaque-title'),False,False,0)
        self.count = caption('','record-muted')
        self.plaque.pack_start(self.count,False,False,0)
        cabinet.add_overlay(self.plaque)
        self.showroom_key = self.showroom_entry()
        self.showroom_key.set_halign(Gtk.Align.END)
        self.showroom_key.set_valign(Gtk.Align.START)
        self.showroom_key.set_margin_top(12)
        self.showroom_key.set_margin_end(12)
        cabinet.add_overlay(self.showroom_key)
        self.rail = Gtk.Box(spacing=2, halign=Gtk.Align.FILL, valign=Gtk.Align.END)
        self.left, self.right = Gtk.Box(spacing=2), Gtk.Box(spacing=2)
        self.left.set_halign(Gtk.Align.END);self.right.set_halign(Gtk.Align.START)
        self.sleeve = Sleeve()
        # Share the pass-through overlay window so the artwork cannot intercept shelf clicks.
        self.sleeve.set_has_window(False)
        self.sleeve_key = keyboard_click(key('',lambda:self.inspect_selected(),'record-inspect-sleeve'))
        self.sleeve_key.remove(self.sleeve_key.get_child())
        self.sleeve_key.set_halign(Gtk.Align.START);self.sleeve_key.set_valign(Gtk.Align.START)
        self.sleeve_key.get_accessible().set_name(text('Inspect album cover','Рассмотреть обложку'))
        self.sleeve_key.connect('state-flags-changed',self.sleeve.highlight)
        self.rail.pack_start(self.left,True,True,0)
        self.rail.pack_start(self.right,True,True,0)
        cabinet.add_overlay(self.rail)
        cabinet.add_overlay(self.sleeve)
        cabinet.set_overlay_pass_through(self.sleeve,True)
        cabinet.add_overlay(self.sleeve_key)

        self.detail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        self.detail.get_style_context().add_class('record-detail')
        self.detail.set_size_request(234,-1)
        panel = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                   vscrollbar_policy=Gtk.PolicyType.AUTOMATIC,overlay_scrolling=False)
        panel.get_style_context().add_class('record-detail-scroll')
        panel.add(self.detail)
        self.scene.pack_end(panel,False,False,0)
        self.scene.connect('size-allocate',self.size_panel)
        # Gtk's NEVER policy measures the child's full width. Wrapped labels
        # and a compact action bar keep the side panel inside small windows.
        self.preview_key = keyboard_click(key('',self.inspect_selected,'record-inspect-cover'))
        preview_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5,halign=Gtk.Align.CENTER)
        preview_content.pack_start(caption(text('Inspect jacket','Рассмотреть конверт')+'  ↻',
                                           'record-inspector-hint'),False,False,0)
        self.preview_key.remove(self.preview_key.get_child())
        self.preview_key.add(preview_content)
        self.preview_key.get_accessible().set_name(text('Inspect jacket','Рассмотреть конверт'))
        self.position_label=caption('','shelf-index')
        self.detail.pack_start(self.position_label,False,False,0)
        self.title = caption('','record-detail-title',True)
        self.title.set_lines(2);self.title.set_ellipsize(Pango.EllipsizeMode.END)
        self.metadata = caption('','record-muted',True)
        self.detail.pack_start(self.title,False,False,0)
        self.detail.pack_start(self.metadata,False,False,0)
        self.play_key = keyboard_click(key('▶ '+text('Play full album','Слушать целиком'),self.play_selected,'stage-accent'))
        self.play_key.get_accessible().set_name(text('Play full album','Слушать альбом целиком'))
        self.details_key = key(text('Album details','Об альбоме')+'  ›',self.open_selected)
        self.actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.actions.pack_start(self.play_key,True,True,0)
        self.detail.pack_start(self.preview_key,False,False,0)
        self.actions.pack_start(self.details_key,True,True,0)
        self.detail.pack_start(self.actions,False,False,0)
        self.detail.reorder_child(self.preview_key,4)
        self.detail.pack_start(Gtk.Separator(),False,False,3)
        self.detail.pack_start(caption(text('Physical editions','Физические издания'),'record-format-label'),False,False,0)
        self.format = Gtk.ComboBoxText()
        self.format.get_style_context().add_class('record-format')
        self.format.append('Vinyl',text('Vinyl','Винил'));self.format.append('CD','CD');self.format.set_active(0)
        self.detail.pack_start(self.format,False,False,0)
        markets = Gtk.Box(spacing=3)
        self.shops = {}
        for vendor in ('Discogs','eBay','Ozon'):
            shop = key(vendor+' ↗',lambda value=vendor:self.open_shop(value),'stage-tab')
            self.shops[vendor] = shop
            markets.pack_start(shop,True,True,0)
        self.detail.pack_start(markets,False,False,0)
        self.want = key('',self.toggle_wanted)
        self.detail.pack_start(self.want,False,False,0)
        self.message = caption('','record-muted',True)
        self.detail.pack_start(self.message,False,False,0)

        self.pager = Gtk.Box(spacing=4, halign=Gtk.Align.CENTER, valign=Gtk.Align.END)
        self.previous = keyboard_click(key('‹',lambda:self.turn(-1),'record-plaque-key'))
        self.following = keyboard_click(key('›',lambda:self.turn(1),'record-plaque-key'))
        self.previous.get_accessible().set_name(text('Previous shelf','Предыдущая полка'))
        self.following.get_accessible().set_name(text('Next shelf','Следующая полка'))
        self.filter_key = keyboard_click(key(text('Want to buy','Хочу купить'),self.toggle_filter,'record-plaque-key'))
        for arrow,align in ((self.previous,Gtk.Align.START),(self.following,Gtk.Align.END)):
            arrow.set_halign(align);arrow.set_valign(Gtk.Align.END)
            arrow.get_style_context().add_class('shelf-arrow')
            cabinet.add_overlay(arrow)
        self.pager.pack_start(self.filter_key,False,False,0)
        self.pager.set_halign(Gtk.Align.START)
        self.pager.set_valign(Gtk.Align.START)
        self.plaque.pack_start(self.pager,False,False,0)
        cabinet.connect('size-allocate',self.fit)
        cabinet.add_events(Gdk.EventMask.SCROLL_MASK)
        cabinet.connect('scroll-event',self.on_scroll)

        self.status = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9,
                              halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
        self.status.get_style_context().add_class('record-shelf-status')
        self.status.get_style_context().add_class('record-detail')
        self.status_title = caption('','record-detail-title')
        self.status_detail = caption('','record-muted',True)
        self.status_detail.set_max_width_chars(42)
        self.status_spinner = Gtk.Spinner(halign=Gtk.Align.START)
        self.status_retry = key(text('Try again','Повторить'),retry)
        self.status_filter = key('',self.toggle_filter)
        controls = Gtk.Box(spacing=8)
        for control in (self.status_retry,self.status_filter):
            controls.pack_start(control,False,False,0)
        self.status_showroom = self.showroom_entry()
        controls.pack_start(self.status_showroom,False,False,0)
        for child in (self.status_spinner,self.status_title,self.status_detail,controls):
            self.status.pack_start(child,False,False,0)
        self.pack_start(self.status,True,True,0)
        self.show_all()
        self.stack.hide()

    def size_panel(self,scene,area):
        if area.width<500:return
        wide=area.width>=1400 and area.height>=620
        style=self.get_style_context()
        for name,enabled in (('shelf-wide',wide),('shelf-compact',area.width<1100 or area.height<450)):
            (style.add_class if enabled else style.remove_class)(name)
        self.detail.set_size_request(max(234,min(485,round(area.width*.265))),-1)

    def paint_cabinet(self, cr):
        # Bake the photographic layer once per allocation, not once per frame.
        c=self.canvas.c
        size=self.canvas.get_allocated_width(),self.canvas.get_allocated_height()
        if not self.cabinet_cache or self.cabinet_cache[0]!=size:
            if self.cabinet_cache:c.cairo_surface_destroy(self.cabinet_cache[1])
            surface=c.cairo_image_surface_create(0,*size)
            target=c.cairo_create(surface)
            try:self.render_wood(target)
            finally:c.cairo_destroy(target)
            self.cabinet_cache=size,surface
        c.cairo_set_source_surface(cr,self.cabinet_cache[1],0,0)
        c.cairo_paint(cr)
        return False

    def render_wood(self, cr):
        widget = self.canvas
        width,height = widget.get_allocated_width(),widget.get_allocated_height()
        y,scene_height = cabinet_geometry(width,height)
        c = widget.c
        c.cairo_save(cr)
        rounded(c,cr,0,y,width,scene_height,20);c.cairo_clip(cr)
        if self.texture is None:
            path = Path(__file__).resolve().parent/'assets'/'record-cabinet.png'
            if not path.is_file():path = Path(__file__).resolve().parent.parent/'assets'/'record-cabinet.png'
            try:self.texture = GdkPixbuf.Pixbuf.new_from_file(str(path))
            except GLib.Error:self.texture = False
        if self.texture:
            native_width = self.texture.get_width()
            scale = min(width/native_width,scene_height/self.texture.get_height())
            # Preserve the source's lamp, camera, plant and headphones. Only
            # the unoccupied walnut between them follows the cabinet's width.
            left_end, right_start = native_width*.382,native_width*.836
            left = round(left_end*scale)
            right = width-round((native_width-right_start)*scale)
            for start,end,source_start,source_end in (
                    (0,left,0,left_end),(left,right,left_end,right_start),(right,width,right_start,native_width)):
                if end <= start:continue
                stretch=(end-start)/(source_end-source_start)
                c.cairo_save(cr)
                c.cairo_rectangle(cr,start,y,end-start,scene_height);c.cairo_clip(cr)
                widget.paint_pixbuf(cr,self.texture,start-source_start*stretch,y,native_width*stretch,scene_height)
                c.cairo_restore(cr)
        else:
            c.cairo_set_source_rgba(cr,.19,.105,.059,1.);c.cairo_paint(cr)
            c.cairo_set_source_rgba(cr,.42,.24,.11,1.)
            for line in (.38,.94):c.cairo_rectangle(cr,0,y+scene_height*line,width,6)
            c.cairo_fill(cr)
        c.cairo_restore(cr)
        return False

    def fit(self, _cabinet, area):
        dimensions = area.width,area.height
        if dimensions != self.dimensions:
            self.dimensions = dimensions
            if not self.fit_idle:self.fit_idle = GLib.idle_add(self.apply_fit)

    def apply_fit(self):
        self.fit_idle = 0
        width,height = self.dimensions
        y,scene_height = cabinet_geometry(width,height)
        self.plaque.set_margin_top(int(y+scene_height*.04))
        self.plaque.set_margin_start(int(width*.155))

        for arrow in (self.previous,self.following):
            arrow.set_margin_bottom(max(0,int(y+scene_height*.20)-16))
        self.rail.set_margin_bottom(int(y+scene_height*.067))
        inset=max(36,int(width*.065))
        far_inset=max(34,int(width*.031))
        self.rail.set_margin_start(inset);self.rail.set_margin_end(far_inset)
        size=int(min(scene_height*.49,width*.302))
        self.sleeve_key.set_margin_top(int(y+scene_height*.583-size))
        self.sleeve_key.set_margin_start(int(width*.54-size/2))
        self.sleeve_key.set_size_request(size,size)
        dense = height < 340
        style = self.get_style_context()
        (style.add_class if dense else style.remove_class)('record-shelf-dense')
        self.detail.set_spacing(4 if dense else 16 if height>=620 else 8)
        self.actions.set_orientation(Gtk.Orientation.HORIZONTAL if dense else Gtk.Orientation.VERTICAL)
        self.play_key.set_label('▶ '+(text('Full album','Целиком') if dense else text('Play full album','Слушать целиком')))
        room = width-inset-far_inset-4
        capacity = max(4,min(40,(room-85)//27))
        spine_height = max(62,int(scene_height*.282))
        if (capacity,room,spine_height) != (self.capacity,self.spine_room,self.spine_height):
            index = self.page*self.capacity
            self.capacity = capacity
            self.spine_room = room
            self.spine_height = spine_height
            self.page = index//capacity
            self.render_rail()
        return False

    def fit_inspector(self, _stack, area):
        compact = area.height < 330
        if not self.inspector_fit_idle and self.inspector.compact != compact:
            self.inspector_fit_idle = GLib.idle_add(self.apply_inspector_fit)

    def apply_inspector_fit(self):
        self.inspector_fit_idle = 0
        self.inspector.set_compact(self.stack.get_allocated_height() < 330)
        return False

    def dispose(self, _shelf):
        if self.fit_idle:GLib.source_remove(self.fit_idle);self.fit_idle=0
        if self.inspector_fit_idle:GLib.source_remove(self.inspector_fit_idle);self.inspector_fit_idle=0
        if self.cabinet_cache:self.canvas.c.cairo_surface_destroy(self.cabinet_cache[1]);self.cabinet_cache=None
        self.photo.destroy()
        self.inspection_photo.destroy()

    def feed(self, source, values, more, loading=False, error=''):
        if self.source != source:
            self.close_cue(restore_focus=False)
            self.close_inspector(restore_focus=False)
            self.source, self.saved, self.current, self.page = source, False, None, 0
        albums = {}
        for value in values:
            if ref := release_reference(source,value):albums.setdefault(ref['uri'],ref)
        self.albums, self.more, self.loading, self.error = list(albums.values()), more, loading, error
        self.refresh()

    def refresh(self):
        self.items = ([v for v in self.wishlist.items.values() if v['source']==self.source]
                      if self.saved else self.albums)
        self.stack.set_visible(bool(self.items))
        self.status.set_visible(not self.items)
        self.update_status()
        current = next((v for v in self.items if self.current and v['uri']==self.current['uri']),None)
        self.page = min(self.page,max(0,(len(self.items)-1)//self.capacity))
        self.render_rail()
        self.select(current or next(iter(self.items[self.page*self.capacity:]),None))

    def update_status(self):
        wait = self.loading and not self.saved and not self.items
        failed = bool(self.error and not self.saved and not self.items)
        if wait:
            title = text('Loading albums…','Загружаю альбомы…')
            detail = ''
        elif failed:
            title = text('Could not load albums','Не удалось загрузить альбомы')
            detail = self.error
        elif self.saved:
            title = text('Your wishlist is empty','В списке «Хочу купить» пока пусто')
            detail = text('Save a release to find it here later.','Сохрани релиз, чтобы позже вернуться к поиску издания.')
        else:
            title = text('No saved albums yet','Пока нет сохранённых альбомов')
            detail = text('Albums saved in this music service will appear here.',
                          'Здесь появятся альбомы, сохранённые в выбранном сервисе.')
        self.status_title.set_text(title)
        self.status_detail.set_text(detail)
        self.status_detail.set_visible(bool(detail))
        self.status_spinner.set_visible(wait)
        (self.status_spinner.start if wait else self.status_spinner.stop)()
        self.status_retry.set_visible(failed)
        self.status_filter.set_label(text('All albums','Все альбомы') if self.saved else text('Want to buy','Хочу купить'))
        self.status_filter.set_visible(self.saved or any(v['source']==self.source for v in self.wishlist.items.values()))

    def render_rail(self):
        for box in (self.left,self.right):
            for child in box.get_children():child.destroy()
        self.spines = []
        start = self.page*self.capacity
        values = self.items[start:start+self.capacity]
        halves = (len(values)+1)//2
        widths = self.jacket_widths(len(values),halves)
        for index, value in enumerate(values):
            side = -1 if index < halves else 1
            width = widths[index]
            spine = keyboard_click(RecordSpine(value,width,self.spine_height,side,width>=41,self.artwork,self.select))
            spine.set_selected(bool(self.current and self.current['uri']==value['uri']))
            box = self.left if side < 0 else self.right
            box.pack_start(spine,False,False,0)
            self.spines.append((spine,value))
        self.left.show_all();self.right.show_all()
        self.count.set_text(text(f'{len(self.items)} releases',f'Релизов на полке: {len(self.items)}'))
        self.filter_key.set_label((text('All albums','Все альбомы') if self.saved else
                                   text('Wishlist','Желания')))
        self.previous.set_sensitive(self.page>0)
        self.following.set_sensitive(start+self.capacity<len(self.items) or (self.more and not self.saved and not self.loading))

    def jacket_widths(self, count, split):
        """Use spare shelf space to turn the nearest jackets toward the viewer."""
        room = max(0,self.spine_room-2*count)
        widths = [max(18,min(28,(room-95)//max(1,count)+(i%3)-1)) for i in range(count)]
        spare = max(0,room-sum(widths))
        front_positions = [i for distance in range(3)
                           for i in (split-1-distance,split+distance) if 0 <= i < count]
        opened = front_positions[:spare//17]
        for position,i in enumerate(opened):
            gain = min(spare//(len(opened)-position),68-widths[i])
            widths[i] += gain
            spare -= gain
        return widths

    def turn(self, direction):
        page = self.page+direction
        if 0 <= page and page*self.capacity < len(self.items):
            self.page = page;self.render_rail();self.select(self.items[page*self.capacity],animate=True)
        elif direction>0 and self.more and not self.saved and not self.loading:
            self.load_more()

    def on_scroll(self, _widget, event):
        if event.direction in (Gdk.ScrollDirection.RIGHT,Gdk.ScrollDirection.DOWN) and self.following.get_sensitive():
            self.turn(1);return True
        if event.direction in (Gdk.ScrollDirection.LEFT,Gdk.ScrollDirection.UP) and self.previous.get_sensitive():
            self.turn(-1);return True
        return False

    def select(self, value, animate=False):
        old_key = (self.current or {}).get('uri')
        self.current = value
        release = value or {}
        if old_key != release.get('uri'):
            self.close_inspector(restore_focus=False)
        if old_key != release.get('uri') or animate:
            self.close_cue(restore_focus=False)
            self.message.set_text('')
        for spine,item in self.spines:
            spine.set_selected(bool(value and item['uri']==value['uri']))
        self.title.set_text(release.get('title') or (text('Loading albums…','Загружаю альбомы…') if self.loading
            else text('The shelf is empty','Полка пока пуста')))
        number=next((i for i,item in enumerate(self.items,1) if item['uri']==release.get('uri')),0)
        self.position_label.set_text(text('ON THE SHELF','НА ПОЛКЕ')+f'    {number:02} / {len(self.items):02}')
        year = str(release.get('releaseDate') or release.get('year') or '')[:4]
        self.metadata.set_text(' · '.join(str(v) for v in (release.get('artist'),year) if v))
        if old_key != release.get('uri') or animate:
            if value:
                self.artwork.load(self.photo,release.get('image',''),560,0,high_quality=True,
                                  keep_aspect=True,on_loaded=self.set_cover)
                self.set_cover(self.photo.get_pixbuf())
                if animate:
                    origin=.54
                    for spine,item in self.spines:
                        if item['uri']==release['uri']:
                            coords=spine.translate_coordinates(self.canvas,0,0)
                            if coords and spine.get_allocated_width()>1:
                                origin=(coords[0]+spine.get_allocated_width()/2)/max(1,self.canvas.get_allocated_width())
                            break
                    self.sleeve.pull(origin)
                else:self.sleeve.finish()
            else:
                self.photo._art_token = None
                self.photo.clear()
                self.set_cover(None)
        self.update_controls()

    def set_cover(self, pixels):
        if pixels == self.sleeve.art:return
        self.sleeve.art = pixels
        self.sleeve.queue_draw()
        if self.cue_open:
            self.cue.set_art(pixels)

    @property
    def inspector_open(self):
        return self.stack.get_visible_child() is self.inspector

    def inspect_selected(self):
        if not self.current or self.inspector_open:
            return
        self.inspect_origin = self.get_toplevel().get_focus()
        self.inspector.set_compact(self.stack.get_allocated_height() < 330)
        self.inspector.open(self.current,self.photo.get_pixbuf())
        self.stack.set_visible_child(self.inspector)
        self.inspector.canvas.grab_focus()
        if url := self.current.get('image'):
            def loaded(pixels):
                if self.inspector_open:
                    self.inspector.canvas.offer_art(pixels)
            self.artwork.load(self.inspection_photo,url,INSPECT_ART_SIZE,0,high_quality=True,
                              keep_aspect=True,on_loaded=loaded)

    def close_inspector(self, restore_focus=True):
        if not self.inspector_open:
            return
        self.inspection_photo._art_token = None
        self.inspection_photo.clear()
        self.stack.set_visible_child(self.scene)
        self.inspector.canvas.clear_faces()
        if restore_focus:
            origin = self.inspect_origin
            (origin if origin and origin.get_mapped() and origin.get_can_focus()
             else self.preview_key).grab_focus()
        self.inspect_origin = None

    def open_inspected_details(self):
        self.close_inspector(restore_focus=False)
        self.open_selected()

    @property
    def cue_open(self):
        if self.room_visibility:
            return self.cue.get_visible()
        return self.stack.get_visible_child() is self.cue

    def mount_room(self, overlay, visibility):
        self.room_visibility = visibility
        self.room_overlay = overlay
        self.cue.hide()
        self.cue.set_no_show_all(True)
        self.stack.remove(self.cue)
        overlay.add_overlay(self.cue)
        self.cue_showroom = self.showroom_entry()
        self.cue_showroom.set_halign(Gtk.Align.END)
        self.cue_showroom.set_valign(Gtk.Align.START)
        self.cue_showroom.set_margin_top(18)
        self.cue_showroom.set_margin_end(18)
        self.cue.add_overlay(self.cue_showroom)
        for control in (self.showroom_key, self.status_showroom, self.cue_showroom):
            control.show()
        self.cue.apply_appearance(self.room_choices.deck, self.room_choices.room)

    def showroom_entry(self):
        control = keyboard_click(Gtk.Button(label=text('Showroom', 'Шоурум')))
        control.get_style_context().add_class('record-inspector-key')
        control.set_no_show_all(True)
        control.connect('clicked', self.open_showroom)
        return control

    def open_showroom(self, origin):
        if self.room_overlay is None:
            return
        if self.showroom is None:
            self.showroom = RoomShowroom(self.room_choices, self.cue.apply_appearance, ShelfDrawing)
            self.room_overlay.add_overlay(self.showroom)
        self.showroom.open(origin)

    def close_showroom(self):
        if self.showroom and self.showroom.get_visible():
            self.showroom.close(restore_focus=False)

    def hide_scene(self, _widget):
        if not self.room_visibility:
            self.close_cue(restore_focus=False)
        self.close_inspector(restore_focus=False)

    def close_cue(self, restore_focus=True):
        if not self.cue_open:
            return
        if self.preparing:
            self.preparing = False
            self.cancel_play()
        self.pending_play = None
        self.cue_committed = self.cue_seen_playing = False
        if self.room_visibility:
            self.cue.hide()
            self.room_visibility(False)
        else:
            self.stack.set_visible_child(self.scene)
        self.cue.clear()
        self.update_controls()
        if restore_focus:
            origin = self.cue_origin
            (origin if origin and origin.get_mapped() and origin.get_can_focus()
             else self.play_key).grab_focus()
        self.cue_origin = None

    def start_when_ready(self, action=None):
        if action is not None:
            self.pending_play = action
        elif self.preparing and self.pending_play is None:
            self.cue.status.set_text(text('Loading album tracks…','Загружаю треки альбома…'))
        if not (self.preparing and self.cue.landed and self.pending_play and self.cue.get_mapped()):
            return
        play = self.pending_play
        self.pending_play = None
        self.preparing = False
        self.cue_committed = True
        self.cue.back.set_label(text('Esc · Back to shelf','Esc · На полку'))
        self.cue.status.set_text(text('Starting playback…','Запускаю воспроизведение…'))
        self.update_controls()
        play()

    def album_error(self, message):
        self.pending_play = None
        self.preparing = self.cue_committed = False
        self.cue.back.set_label(text('Esc · Back to shelf','Esc · На полку'))
        self.cue.status.set_text(message)
        self.update_controls()

    def update_cue(self, album_active, loading, playing, confirmed, error=''):
        if not (self.cue_open and self.cue_committed):
            return
        self.cue_seen_playing |= confirmed and playing
        self.cue.set_playing(album_active and not loading and confirmed and playing)
        if error and not loading and not self.cue.playing:
            status = error
        elif not album_active:
            status = error or text('Album playback ended.','Прослушивание альбома завершено.')
        elif loading or not self.cue_seen_playing:
            status = text('Starting playback…','Запускаю воспроизведение…')
        elif self.cue.playing:
            status = self.message.get_text() or text('Playing the album in order','Альбом играет по порядку')
        else:
            status = text('Paused','Пауза')
        if self.cue.status.get_text() != status:
            self.cue.status.set_text(status)

    def update_controls(self):
        self.play_key.set_sensitive(bool(self.current) and not (self.preparing or self.loading))
        for control in (self.preview_key,self.details_key,self.format,self.want,*self.shops.values()):
            control.set_sensitive(bool(self.current))
        marked = self.current and self.current['uri'] in self.wishlist.items
        self.want.set_label(('✓ ' if marked else '＋ ')+text('Want to buy','Хочу купить'))

    def toggle_filter(self):
        self.saved = not self.saved
        self.page = 0;self.refresh()

    def toggle_wanted(self):
        if not self.current:return
        try:self.wishlist.toggle(self.source,self.current)
        except OSError:
            self.message.set_text(text('Could not save the wishlist.','Не удалось сохранить список покупок.'))
            return
        self.refresh()

    def open_selected(self):
        if self.current:self.details(self.current)

    def play_selected(self):
        if not self.current or self.preparing or self.cue_open or self.loading or not self.get_mapped():
            return
        self.cue_origin = self.get_toplevel().get_focus()
        pixels = self.inspection_photo.get_pixbuf() if self.inspector_open else None
        self.close_inspector(restore_focus=False)
        self.preparing = True
        self.update_controls()
        self.message.set_text('')
        self.cue.prepare(self.current,pixels or self.photo.get_pixbuf())
        self.show_cue()
        self.play(self.current)

    def show_cue(self):
        if self.room_visibility:
            self.cue.show()
            self.room_visibility(True)
        else:
            self.stack.set_visible_child(self.cue)
        self.cue.set_can_focus(True)
        self.cue.grab_focus()

    def open_shop(self, vendor):
        if not self.current:return
        uri = edition_links(self.current,self.format.get_active_id()).get(vendor)
        if uri:
            try:Gtk.show_uri_on_window(self.get_toplevel(),uri,Gdk.CURRENT_TIME)
            except GLib.Error:self.message.set_text(text('Could not open the store.','Не удалось открыть магазин.'))


class AlbumRoom(AlbumShelf):
    """The record shelf and its dedicated, ordered listening session."""

    def __init__(self, service, artwork, details):
        book = service.saved_book or service.book
        super().__init__(artwork,book.path.with_name('album-wishlist.json'),details,
                         self.play_release,service.cancel_browse,
                         lambda:self.load(append=True),self.load)
        self.service = service
        self.active = self.loaded = False
        self.next_offset = None
        self.playing_record = None
        refresh = keyboard_click(key('↻',self.load,'record-plaque-key'))
        refresh.get_accessible().set_name(text('Refresh albums','Обновить альбомы'))
        self.pager.pack_start(refresh,False,False,0)

    def activate(self):
        self.active = True
        if not self.loaded or self.source != self.service.host.source:
            self.load()

    def can_return(self):
        if not self.playing_record:
            return False
        book,source,_,_ = self.playing_record
        if self.service.book is not book or self.service.host.source != source:
            self.playing_record = None
            return False
        return self.service.album_listening and not self.cue_open

    def return_to_record(self):
        if not self.active or not self.can_return():
            return
        _,_,album,art = self.playing_record
        self.cue_origin = self.get_toplevel().get_focus()
        self.close_inspector(restore_focus=False)
        self.cue.prepare(album,art)
        self.cue.progress = 1.
        self.cue.landed = self.cue_committed = True
        self.cue_seen_playing = not self.service.loading
        self.cue.back.set_label(text('Esc · Back to shelf','Esc · На полку'))
        self.show_cue()

    def deactivate(self):
        self.close_showroom()
        if not self.active:
            return
        self.active = False
        self.close_cue(restore_focus=False)
        self.service.cancel_browse()
        if self.loading:
            self.loaded = self.loading = False

    def load(self, append=False):
        if not self.active or append and (self.loading or self.next_offset is None):
            return
        self.close_cue(restore_focus=False)
        source = self.service.host.source
        if source != self.source:
            self.next_offset, self.loaded = None, False
        existing = self.albums if source == self.source else []
        self.feed(source,existing,False,loading=True)

        def done(result,error):
            if not self.active or self.service.host.source != source:
                return
            if error:
                self.feed(source,existing,self.next_offset is not None,error=str(error))
                return
            self.loaded = True
            self.next_offset = result.get('next')
            items = (existing if append else [])+result.get('items',[])
            self.feed(source,items,self.next_offset is not None)

        self.service.load('albums',done,offset=self.next_offset if append else 0)

    def play_release(self, album):
        source = self.source

        def current():
            return (self.active and self.service.host.source == source and self.cue_open
                    and (self.current or {}).get('uri') == album['uri'])

        def done(result,error):
            if not current() or not self.preparing:
                return
            if error:
                self.album_error(str(error))
                return
            values = result.get('items',[])

            def start():
                if not current():
                    self.close_cue(restore_focus=False)
                    return
                count = self.service.play_album(result.get('title') or album['title'],values)
                if not count:
                    self.album_error(text('No tracks are playable with this connection.',
                                          'В этом подключении нет доступных треков альбома.'))
                    return
                self.playing_record = self.service.book,source,dict(album),self.cue.art
                if count < len(values):
                    self.message.set_text(text(f'Playing {count} of {len(values)} available tracks.',
                                              f'Доступно для прослушивания: {count} из {len(values)}.'))

            self.start_when_ready(start)

        self.service.load('whole-album',done,collection=album)

    def update_album_cue(self, state):
        if not self.cue_open or not self.cue_committed:
            return
        service = self.service
        active = service.album_listening and self.source == service.host.source
        current = service.book.current(self.source) if active else None
        confirmed = bool(current and matches(current,state))
        if confirmed and not service.loading:
            tracks = service.book.queues[self.source]
            index = service.book.indices[self.source]
            durations = [track['duration_ms']/1000 for track in tracks]
            known = [duration for duration in durations if duration > 0]
            typical = sum(known)/len(known) if known else 180.
            durations[index] = durations[index] or state['duration'] or typical
            durations = [duration or typical for duration in durations]
            elapsed = max(0.,min(durations[index],state['position']))
            self.cue.sync_needle(sum(durations[:index])+elapsed,sum(durations),
                                 durations[index]-elapsed,state['playing'])
        elif not active and self.playing_record and self.cue_seen_playing:
            book,source,_,_ = self.playing_record
            last = book.current(source)
            if (last and book.indices[source]+1==len(book.queues[source]) and matches(last,state)
                    and (state.get('ended') or not state['playing'] and state['duration']>0
                         and state['position']>=state['duration']-.1)):
                self.cue.sync_needle(1.,1.,0.,False)
        self.update_cue(active,service.loading,state['playing'],confirmed,service.error)
