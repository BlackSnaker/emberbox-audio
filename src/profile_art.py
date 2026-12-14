"""Photographic profile materials with cached HiDPI rasters and personal sleeves.

Decode and resize off GTK. Drawing uses GTK's existing Cairo, so no additional
Python graphics dependency is needed.
"""
from concurrent.futures import ThreadPoolExecutor
import ctypes as C
from ctypes.util import find_library
from functools import lru_cache
from pathlib import Path
import math
from gi.repository import GdkPixbuf, GLib, Gtk
from PIL import Image, ImageOps
from cover_pause_paint import bindings, rounded, gradient
from mirror_palette import swatches

POOL=ThreadPoolExecutor(max_workers=2,thread_name_prefix='ember-profile-art')
ASSETS=next((path for path in (Path(__file__).parent.parent/'assets/profile',
                              Path(__file__).parent/'assets/profile') if path.is_dir()),
            Path(__file__).parent.parent/'assets/profile')


@lru_cache(maxsize=5)
def original(kind):
    with Image.open(ASSETS/('daily-for-you.jpg' if kind=='daily' else kind+'.png')) as image:return image.convert('RGB')


@lru_cache(maxsize=20)
def material(kind,width,height,scale):
    source=original('sunset' if kind=='avatar' else kind)
    size=(width*scale,height*scale)
    if kind=='picks-create':
        # Keep the glass notes intact and reserve the dark left side for the label.
        photo=ImageOps.pad(source,size,Image.Resampling.LANCZOS,
                           color=source.getpixel((0,0)),centering=(1.,.5))
    else:
        photo=ImageOps.fit(source,size,Image.Resampling.LANCZOS,
                           centering=(.89,.5) if kind=='avatar' else (.5,.5))
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(photo.tobytes()),
        GdkPixbuf.Colorspace.RGB,False,8,photo.width,photo.height,photo.width*3)


@lru_cache(maxsize=1)
def gdk_bindings():
    lib=C.CDLL(find_library('gdk-3'))
    lib.gdk_cairo_set_source_pixbuf.argtypes=[C.c_void_p,C.c_void_p,C.c_double,C.c_double]
    lib.gdk_cairo_set_source_pixbuf.restype=None
    return lib


class ProfileArt(Gtk.DrawingArea):
    def __init__(self,kind='mix',sleeves=False):
        super().__init__()
        self.kind=kind;self.sleeves=sleeves;self.covers=[None]*3
        self.photo=None;self.desired=None;self.ready_key=None;self.job=None;self.closed=False
        self.c,signals,self.pointer=bindings();self.gdk=gdk_bindings()
        self.draw_callback=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p,C.c_void_p)(
            lambda _widget,cr,_data:self.paint(cr) or False)
        pointer=self.pointer(self.__gpointer__,None)
        handler=signals.g_signal_connect_data(pointer,b'draw',self.draw_callback,None,None,0)
        self.connect('destroy',lambda *_:signals.g_signal_handler_disconnect(pointer,handler))
        self.connect('destroy',self.close)
        self.connect('size-allocate',self.allocated)
        self.set_hexpand(True);self.set_size_request(1,1)

    def allocated(self,_widget,allocation):
        if self.closed or min(allocation.width,allocation.height)<2:return
        self.desired=(self.kind,allocation.width,allocation.height,min(3,self.get_scale_factor()))
        self.prepare()

    def prepare(self):
        if self.closed or self.job or self.desired==self.ready_key:return
        key=self.desired
        if key is None:return
        future=POOL.submit(material,*key);self.job=future
        def complete(result):
            if self.closed:return False
            self.job=None
            try:pixels=result.result()
            except (OSError,ValueError):
                self.ready_key=key;return False
            if self.desired==key:
                self.photo=pixels;self.ready_key=key;self.queue_draw()
            else:self.prepare()
            return False
        future.add_done_callback(lambda result:GLib.idle_add(complete,result))

    def set_cover(self,index,pixels):
        if self.closed:return
        self.covers[index]=pixels;self.queue_draw()

    def paint_pixels(self,cr,pixels,x,y,width,height):
        c=self.c;c.cairo_save(cr);c.cairo_translate(cr,x,y)
        c.cairo_scale(cr,width/pixels.get_width(),height/pixels.get_height())
        self.gdk.gdk_cairo_set_source_pixbuf(cr,self.pointer(pixels.__gpointer__,None),0,0)
        c.cairo_pattern_set_filter(c.cairo_get_source(cr),4)
        c.cairo_paint(cr);c.cairo_restore(cr)

    def paint(self,cr):
        if self.closed:return False
        width,height=self.get_allocated_width(),self.get_allocated_height()
        if min(width,height)<2:return False
        c=self.c;c.cairo_save(cr)
        radius={'avatar':min(width,height)/2,'sunset':23,'daily':18,'mix':15}.get(self.kind,12)
        rounded(c,cr,0,0,width,height,radius);c.cairo_clip(cr)
        c.cairo_set_source_rgba(cr,.045,.065,.055,1);c.cairo_paint(cr)
        self.paint_background(cr,width,height)
        if self.sleeves:self.paint_sleeves(cr,width,height)
        c.cairo_restore(cr)
        return False

    def paint_background(self,cr,width,height):
        if self.photo:self.paint_pixels(cr,self.photo,0,0,width,height)

    def paint_sleeves(self,cr,width,height,*,vinyl=True):
        c=self.c;images=[pixels for pixels in self.covers if pixels is not None]
        if not images:return
        # All dimensions derive from height: sleeves stay square at every ratio.
        edge=height*.83
        if width<height*2.9:edge=min(edge,width*.27)
        left=width*.38 if len(images)>1 else width*.64
        spread=min(height*.52,(width-left-edge-12)/max(1,len(images)-1))
        sunset=self.kind=='sunset'
        if sunset:
            edge=min(height*.79,width*.214)
            left=width*.69-edge*.5
            spread=min(edge*.50,(width*.96-left-edge*.76)/2)
        if vinyl:
            # A restrained vinyl edge behind the last sleeve.
            center=left+spread*(len(images)-1)+edge*.76;cy=height*.64;radius=edge*.47
            c.cairo_set_source_rgba(cr,.025,.027,.025,1);c.cairo_arc(cr,center,cy,radius,0,math.tau);c.cairo_fill(cr)
            for fraction in (.58,.67,.76,.85,.94):
                c.cairo_arc(cr,center,cy,radius*fraction,0,math.tau)
                c.cairo_set_source_rgba(cr,.45,.43,.34,.12);c.cairo_set_line_width(cr,.5);c.cairo_stroke(cr)
        for index in reversed(range(len(images))):
            size=edge*(1-index*.12);x=left+spread*index;y=height*.98-size
            angle=-.065+index*.025
            if sunset:
                y=(height-size)*.5+size*.045*(1-index)
                angle=-.09+index*.11
            c.cairo_save(cr);c.cairo_translate(cr,x,y);c.cairo_rotate(cr,angle)
            for grow,alpha in ((7,.07),(4,.13),(1,.28)):
                rounded(c,cr,-grow,2-grow,size+grow*2,size+grow*2,2)
                c.cairo_set_source_rgba(cr,0,0,0,alpha);c.cairo_fill(cr)
            self.paint_pixels(cr,images[index],0,0,size,size)
            light=gradient(c,0,0,size,size,((0,1,.91,.72,.10),(.45,1,.91,.72,0),(1,0,0,0,.12)))
            c.cairo_set_source(cr,light);c.cairo_rectangle(cr,0,0,size,size);c.cairo_fill(cr);c.cairo_pattern_destroy(light)
            c.cairo_rectangle(cr,.4,.4,size-.8,size-.8)
            c.cairo_set_source_rgba(cr,.95,.87,.70,.34);c.cairo_set_line_width(cr,.7);c.cairo_stroke(cr)
            c.cairo_restore(cr)

    def close(self,*_args):
        self.closed=True
        if self.job:self.job.cancel()
        self.photo=None;self.covers=[None]*3

class ProfileLightArt(ProfileArt):
    """Cached art with a soft reflection painted by the GTK frame clock."""
    def __init__(self, kind, *, continuous=False, sleeves=False):
        super().__init__(kind, sleeves)
        self.continuous = continuous
        self.exposed = True
        self.hovered = False
        self.hover = 0.
        self.phase = 0.
        self.light_tick = 0
        self.last_frame = None
        self.palette_photo = None
        self.palette = None
        self.settings = self.get_settings()
        self.settings_handler = self.settings.connect('notify::gtk-enable-animations', self.sync_light)
        self.connect('map', self.sync_light)
        self.connect('unmap', self.stop_light)
        self.connect('destroy', self.close_light)

    def set_hover(self, hovered):
        if self.hovered != hovered:
            self.hovered = hovered
            self.sync_light()

    def set_exposed(self, exposed):
        if self.exposed != exposed:
            self.exposed = exposed
            self.sync_light()

    def sync_light(self, *_):
        if (not self.get_mapped() or not self.exposed or
                not self.settings.get_property('gtk-enable-animations')):
            self.stop_light()
        elif not self.light_tick and (self.continuous or self.hover != float(self.hovered)):
            self.light_tick = self.add_tick_callback(self.advance_light)

    def advance_light(self, _widget, clock):
        now = clock.get_frame_time()
        dt = min(.05, (now-self.last_frame)/1_000_000) if self.last_frame is not None else 0.
        self.last_frame = now
        target = float(self.hovered)
        self.hover += (target-self.hover) * -math.expm1(-dt/.09)
        if abs(target-self.hover) < .008:self.hover = target
        if self.continuous:self.phase = (self.phase + dt/16.) % 1.
        self.queue_draw()
        if self.continuous or self.hover != target:return True
        self.light_tick = 0
        self.last_frame = None
        return False

    def stop_light(self, *_):
        if self.light_tick:
            self.remove_tick_callback(self.light_tick)
            self.light_tick = 0
        self.last_frame = None
        self.hover = 0.
        self.phase = 0.
        self.queue_draw()

    def close_light(self, *_):
        self.stop_light()
        self.settings.disconnect(self.settings_handler)

    def paint_background(self, cr, width, height):
        if not self.photo:return
        animated = self.continuous and bool(self.light_tick)
        drift = math.sin(math.tau*self.phase)
        zoom = .028 if animated else .012*self.hover
        dx = width * zoom * (.5-.38*drift)
        dy = height * zoom * .5
        self.paint_pixels(cr, self.photo, -dx, -dy, width*(1+zoom), height*(1+zoom))
        strength = (.17 if animated else 0.) + .19*self.hover
        if not strength:return
        if self.palette_photo is not self.photo:
            self.palette_photo = self.photo
            self.palette = swatches(self.photo)
        a, b = self.palette[:3], self.palette[3:6]
        center = width*(.55 + drift*.18 + self.hover*.08)
        span = width*.55
        light = gradient(self.c, center-span, height*.90, center+span, height*.08, (
            (0., *a, 0.), (.34, *a, strength*.68),
            (.61, *b, strength), (1., *b, 0.),
        ))
        self.c.cairo_set_source(cr, light)
        self.c.cairo_paint(cr)
        self.c.cairo_pattern_destroy(light)
