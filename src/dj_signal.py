"""A live silk waveform and a glass microphone, driven by one GTK clock."""
import ctypes as C
import time
import weakref
from concurrent.futures import ThreadPoolExecutor
from math import exp, pi, sin, tau
import numpy as np
from album_shelf import ShelfDrawing
from cover_pause_paint import bindings

from gi.repository import GLib, Gtk

ADD=12  # CAIRO_OPERATOR_ADD
cairo=bindings()[0]
cairo.cairo_mask_surface.argtypes=[C.c_void_p,C.c_void_p,C.c_double,C.c_double]
cairo.cairo_mask_surface.restype=None
cairo.cairo_set_line_cap.argtypes=[C.c_void_p,C.c_int]
cairo.cairo_set_line_cap.restype=None


def gradient(c,cr,pattern,*stops):
    for offset, rgb, alpha in stops:
        c.cairo_pattern_add_color_stop_rgba(pattern,offset, (rgb >> 16)/255, ((rgb >> 8) & 255)/255, (rgb & 255)/255, alpha)
    c.cairo_set_source(cr,pattern)
    c.cairo_pattern_destroy(pattern)


def glow(cr, x, y, width, height, color, strength):
    c=bindings()[0]
    c.cairo_save(cr)
    c.cairo_translate(cr,x, y)
    c.cairo_scale(cr,width, height)
    gradient(c,cr,c.cairo_pattern_create_radial(0, 0, 0, 0, 0, 1),
                           (0, color, strength), (.42, color, strength*.48), (1, color, 0))
    c.cairo_rectangle(cr,-1, -1, 2, 2)
    c.cairo_fill(cr)
    c.cairo_restore(cr)


def strands(width,height,phase,level):
    """Project two moving ribbons into a subpixel coverage mask.

    Accumulate light per column instead of stroking dozens of overlapping
    full-width gradients on the GTK thread. Each row is a separate filament.
    """
    t=phase
    x=np.linspace(0,1,width,dtype=np.float32)
    density=min(44,max(16,height//10))
    count=min(34,density)
    u=np.linspace(0,1,count,dtype=np.float32)[:,None]
    # Two families of waves meet at different points. Shift the folds
    # independently, so the apparent movement does not simply pan sideways.
    a=.26*sin(.68*t)
    b=.32*sin(.93*t+.45)
    p=.39+.018*sin(t*.71)+.045*level
    top=-np.cos(x*12.35-3.59+a)*p
    middle=np.sin(10.3*x-1.6+b)*p*.42
    bottom=np.cos(x*10.4-3.02-b)*p*.63
    first=top+(middle-top)*u + p*.36*np.sin(pi*u)*np.cos(8*x+t*.63)
    second=bottom+(.65*top-bottom)*u + p*.46*np.sin(pi*u)*np.sin(5*x-t*.43)
    yy=np.concatenate((first,second))
    yy=height*(.5+yy+.017*np.cos(17*x-.72*t))
    np.clip(yy,0,height-2,out=yy)
    row=yy.astype(np.int32)
    energy=(.52+.15*level)*np.sqrt(1+np.diff(yy,axis=1,prepend=yy[:,:1])**2)
    energy[:count]*=.57+.65*np.cos(pi*u)**2
    energy[count:]*=.41+.28*u
    energy*=min(1.7,max(.6,height/410)*(density/count))*255
    fraction=(yy-row.astype(np.float32))*energy
    pos=row*width+np.arange(width,dtype=np.int32)
    light=np.zeros(width*height,np.float32)
    np.add.at(light,pos,energy-fraction)
    np.add.at(light,pos+width,fraction)
    # Spread the highlights vertically, at a quarter of the mask resolution.
    if height>=16:
        rows=height//4
        blocks=light[:rows*4*width].reshape(rows,4,width)
        spread=blocks.mean(axis=1)
        diffused=spread*.5
        diffused[1:]+=spread[:-1]*.25
        diffused[:-1]+=spread[1:]*.25
        blocks+=diffused[:,None,:]*.49
    np.minimum(light,255,out=light)
    return light.astype(np.uint8)


def paint_wave(cr,w,h,phase,level,busy):
    if min(w,h)<2:return
    c=bindings()[0]
    c.cairo_save(cr)
    c.cairo_set_operator(cr,ADD)
    # Smooth indirect light has no fine detail. Bake it on a smaller
    # surface, reserving device resolution for the bright filaments.
    ambient=c.cairo_image_surface_create(0,(w+3)//4,(h+3)//4)
    soft=c.cairo_create(ambient)
    try:
        c.cairo_scale(soft,.25,.25)
        c.cairo_set_operator(soft,ADD)
        glow(soft,w*(.45+.06*sin(phase)),h*.53,w*.44,h*.48,0xff722b,.16+.08*level)
        glow(soft,w*(.72-.04*sin(phase)),h*.41,w*.25,h*.36,0xff420c,.12+.05*busy)
        glow(soft,w*(.23-.04*sin(phase*.68)),h*.23,w*.17,h*.235,0xff9842,.12)
        glow(soft,w*(.77+.03*sin(phase*.93)),h*.27,w*.17,h*.22,0xff6f30,.17)
        c.cairo_save(cr)
        c.cairo_scale(cr,4,4)
        c.cairo_set_source_surface(cr,ambient,0,0)
        c.cairo_paint(cr)
        c.cairo_restore(cr)
    finally:
        c.cairo_destroy(soft)
        c.cairo_surface_destroy(ambient)
    width=(w+3)//4*4
    height=h
    mask=strands(width,height,phase,level)
    layer=c.cairo_image_surface_create(2,width,height)  # A8, rows aligned to 4 bytes
    try:
        C.memmove(c.cairo_image_surface_get_data(layer),mask.ctypes.data,mask.nbytes)
        c.cairo_surface_mark_dirty(layer)
        c.cairo_scale(cr,w/width,h/height)
        flash=.078*sin(phase*1.27)
        gradient(c,cr,c.cairo_pattern_create_linear(0,0,width,0),
            (0,0xff6a26,0), (.12,0xff873f,.57), (.21+flash,0xffd996,.98), (.34+flash,0xff6536,.85),
            (.52,0xffb35d,.80), (.68-flash,0xffad48,.97), (.8-flash,0xff603b,.93),
            (.93,0xff8e64,.5), (1,0xff673a,0))
        c.cairo_mask_surface(cr,layer,0,0)
    finally:
        c.cairo_surface_destroy(layer)
        c.cairo_restore(cr)


def paint_glass(cr, size, phase, level, recording, busy, hover=False, pressed=False):
    """Lens, internal amber reflection and moving glints, at device resolution."""
    c=bindings()[0]
    c.cairo_save(cr)
    c.cairo_translate(cr,size/2,size/2)
    scale=size/200
    c.cairo_scale(cr,scale,scale)
    pulse=.5+.5*sin(phase*1.7)
    glow(cr,0,3,100,98,0xff8c28,.42+.25*level)
    r=76+level*3+1.4*pulse+(3 if hover else 0)-(4 if pressed else 0)
    c.cairo_scale(cr,r/76,r/76)
    c.cairo_arc(cr,0,0,76,0,tau)
    c.cairo_clip(cr)
    gradient(c,cr,c.cairo_pattern_create_radial(-12,-13,4,0,0,77),
        (0,0x52220f,.97),(.53,0x542711,.97),(.79,0x763814,.97),(.94,0x9f5420,1),(1,0xffbf69,1))
    c.cairo_paint(cr)
    c.cairo_set_operator(cr,ADD)
    drift=sin(phase*.82)*6
    glow(cr,-45+drift,-58,61,24,0xffab5b,.67)
    glow(cr,25,61,57,22,0xff9f33,.8)
    glow(cr,56,-23+drift,13,48,0xffad6a,.29)
    glow(cr,-60,26,10,40,0xff9430,.22)
    glow(cr,-4,4,61,61,0xff842e,.11+.20*level+.08*hover)
    if recording:glow(cr,0,0,90,90,0xff380e,.47)
    c.cairo_rotate(cr,.08*sin(phase))
    c.cairo_set_line_cap(cr,1)
    for angle,span in ((-2.37,.46),(1.01,.35),(-.42,.16)):
        for width,alpha,length in ((10,.17,1.22),(4,.28,.81),(1.8,.87,.56)):
            c.cairo_set_source_rgba(cr,1,.82,.59,alpha)
            c.cairo_set_line_width(cr,width)
            c.cairo_arc(cr,0,0,74.5,angle-span*length,angle+span*length)
            c.cairo_stroke(cr)
    c.cairo_arc(cr,0,0,75,0,tau)
    c.cairo_set_line_width(cr,1.5)
    c.cairo_set_source_rgba(cr,1,.91,.70,.56)
    c.cairo_stroke(cr)
    if busy:
        angle=phase*2.5
        c.cairo_set_line_width(cr,3.2)
        c.cairo_arc(cr,0,0,69,angle,angle+1.3)
        c.cairo_set_source_rgba(cr,1,.84,.55,.92)
        c.cairo_stroke(cr)
    c.cairo_restore(cr)

    c=bindings()[0]
    c.cairo_save(cr)
    c.cairo_translate(cr,size/2,size/2)
    c.cairo_scale(cr,scale,scale)
    c.cairo_set_line_cap(cr,1)
    c.cairo_set_line_width(cr,4)
    c.cairo_set_source_rgba(cr,1,.91,.74,1)
    if recording:
        c.cairo_rectangle(cr,-13,-13,26,26)
        c.cairo_fill(cr)
    else:
        c.cairo_arc(cr,0,-19,10,pi,tau)
        c.cairo_arc(cr,0,0,10,0,pi)
        c.cairo_close_path(cr)
        c.cairo_move_to(cr,19,-3)
        c.cairo_arc(cr,0,0,19,0,pi)
        c.cairo_line_to(cr,-19,-3)
        c.cairo_move_to(cr,0,19)
        c.cairo_line_to(cr,0,29)
        c.cairo_move_to(cr,-9,29)
        c.cairo_line_to(cr,9,29)
        c.cairo_stroke(cr)
    c.cairo_restore(cr)


class WaveFrame:
    """Independent offscreen surface. Only read by GTK once the worker finishes."""
    def __init__(self,width,height,phase,level,busy):
        self.width,self.height=width,height
        self.surface=cairo.cairo_image_surface_create(0,width,height)
        weakref.finalize(self,cairo.cairo_surface_destroy,self.surface)
        cr=cairo.cairo_create(self.surface)
        try:
            paint_wave(cr,width,height,phase,level,busy)
        finally:
            cairo.cairo_destroy(cr)

class DJSignal(ShelfDrawing):
    def __init__(self, service, mic):
        super().__init__(self.draw_wave)
        self.worker=ThreadPoolExecutor(max_workers=1,thread_name_prefix='ember-wave')
        self.frame=None
        self.rendering=False
        self.service=service
        self.mic=mic
        self.dial=ShelfDrawing(self.draw_mic)
        mic.add(self.dial)
        self.level=self.phase=self.speed=0.
        self.tick=0
        self.last=None
        self.deadline=0.
        self.closed=self.active=False
        self.settings=self.get_settings()
        self.handler=self.settings.connect('notify::gtk-enable-animations',self.sync)
        self.connect('map',self.mapped)
        self.connect('unmap',self.unmapped)
        self.connect('destroy',self.close)
        self.connect('size-allocate',self.fit)
        self.dial.set_size_request(78,78)

    def fit(self,widget,allocation):
        size=max(60,min(254,round(allocation.height*.64),round(allocation.width*.235)))
        if self.dial.get_size_request().width!=size:
            self.dial.set_size_request(size,size)
        if self.frame_size()!=self.frame_dimensions():
            self.request_frame()

    def draw_mic(self,cr):
        flags=self.mic.get_state_flags()
        paint_glass(cr,self.dial.get_allocated_width(),self.phase,self.level,
                    self.service.voice.phase=='listening',self.busy(),
                    bool(flags & Gtk.StateFlags.PRELIGHT),bool(flags & Gtk.StateFlags.ACTIVE))

    def frame_size(self):
        w,h=self.get_allocated_width(),self.get_allocated_height()
        scale=min(self.get_scale_factor(),2,1600/max(1,w),840/max(1,h))
        return round(w*scale),round(h*scale)

    def frame_dimensions(self):
        return (self.frame.width,self.frame.height) if self.frame else None

    def request_frame(self):
        # Drop frames under load. Never queue work behind an in-flight frame.
        if self.closed or self.rendering or not self.active or not self.get_mapped():return
        width,height=self.frame_size()
        if min(width,height)<2:return
        self.rendering=True
        self.pending=future=self.worker.submit(WaveFrame,width,height,self.phase,self.level,self.busy())
        future.add_done_callback(lambda f:GLib.idle_add(self.present,f,priority=GLib.PRIORITY_DEFAULT))

    def present(self,future):
        if future is not self.pending:return False
        self.pending=None
        self.rendering=False
        if self.closed or not self.active or not self.get_mapped():return False
        self.frame=future.result()
        self.queue_draw()
        self.dial.queue_draw()
        if self.frame_size()!=self.frame_dimensions():self.request_frame()
        return False

    def draw_wave(self,cr):
        if not self.frame:return
        cairo.cairo_save(cr)
        cairo.cairo_scale(cr,self.get_allocated_width()/self.frame.width,
                         self.get_allocated_height()/self.frame.height)
        cairo.cairo_set_operator(cr,ADD)
        cairo.cairo_set_source_surface(cr,self.frame.surface,0,0)
        cairo.cairo_paint(cr)
        cairo.cairo_restore(cr)

    def busy(self):
        return self.service.busy or self.service.voice.phase in ('preparing-voice','preparing-reply')

    def sync(self,*_args):
        if self.active and self.get_mapped():self.mapped()
        else:self.unmapped()

    def mapped(self,*_args):
        if self.closed or not self.active:return
        if self.settings.get_property('gtk-enable-animations'):
            if not self.tick:self.tick=self.add_tick_callback(self.animate)
        else:self.stop_clock()
        self.request_frame()

    def stop_clock(self):
        if self.tick:self.remove_tick_callback(self.tick);self.tick=0
        self.last=None
        self.deadline=0.

    def set_active(self,active):
        self.active=active
        self.sync()

    def unmapped(self,*_args):
        self.stop_clock()
        self.frame=None

    def animate(self,_widget,clock):
        now=clock.get_frame_time()/1e6
        if self.rendering and self.pending.done():
            self.present(self.pending)
        if now+.001<self.deadline or self.rendering:return True
        self.deadline=max(now,self.deadline)+1/60
        dt=min(.08,now-self.last) if self.last is not None else 1/60
        self.last=now
        voice=self.service.voice
        host=self.service.host
        target=0.
        if voice.phase=='listening':target=voice.level
        elif host.playing and not host.sound.muted:
            # Use the same live meter as the fullscreen tubes. The compact
            # widget's smoothed levels can be suspended while it is hidden.
            meter=host.meter
            if time.monotonic()-meter.last_sample<.35:
                target=sum(meter.levels)/max(1,len(meter.levels))
        self.level+=(min(1,max(0,target))-self.level)*(1-exp(-dt/(.11 if target>self.level else .42)))
        speed=1.1 if self.busy() else .34+.48*self.level
        self.speed+=(speed-self.speed)*(1-exp(-dt/.42))
        self.phase+=dt*self.speed
        self.request_frame()
        return True

    def close(self,*_args):
        if self.closed:return
        self.closed=True
        self.unmapped()
        self.settings.disconnect(self.handler)
        self.worker.shutdown(wait=False,cancel_futures=True)
