"""Small, translucent optical materials for the listening-room toolbar.

Layered CSS reflections reuse the room behind the controls. No backdrop
readback, live blur or audio processing is needed. Tab changes use one tiny
owned snapshot and a finite presentation-clock lens animation.
"""
import ctypes as C
import math
import sys
from gi.repository import Gtk, GLib
from room_snapshot import snapshot, bindings as surface_bindings
from cover_pause_paint import bindings,gradient,ease

def backing(width, height, scale):
    cairo = surface_bindings()[0]
    surface = cairo.cairo_image_surface_create(0, width*scale, height*scale)
    if scale > 1:
        cairo.cairo_surface_set_device_scale(surface, scale, scale)
    return surface


CSS=b'''
popover.ember-search-lens { background: transparent; border: 0; box-shadow: none; padding: 0; }
popover.ember-search-lens .search-shell {
  border-radius: 34px; padding: 5px 8px; border: 1px solid rgba(255,235,195,.48);
  background-color: rgba(18,21,22,.95);
  background-image: linear-gradient(115deg,rgba(251,187,94,.20),transparent 40%,rgba(158,207,220,.12)),
                    linear-gradient(to bottom,rgba(255,248,230,.18),transparent 32%,transparent 80%,rgba(255,245,225,.09));
  box-shadow: inset 0 1px 3px rgba(255,244,215,.3), 0 8px 18px rgba(0,0,0,.32);
}
popover.ember-search-lens entry {
  background: transparent; border: none; box-shadow: none; color: #fff3da;
  font-size: 16px; padding: 8px 9px; min-width: 0; caret-color: #ffcb71;
}
popover.ember-search-lens overlay label { color: #d7cebe; font-size: 15px; }
popover.ember-search-lens entry image { color: #f5cd89; }
popover.ember-search-lens button {
  background: linear-gradient(to bottom,#ffe3a2,#d69b44); color: #281906;
  border-radius: 24px; min-width: 38px; min-height: 38px; padding: 0;
  border: 1px solid #e8bf7b; font-size: 22px; box-shadow: inset 0 1px #fff3cc;
}
popover.ember-search-lens button:hover { background: #ffe4a8; }
popover.ember-search-lens label { color: #eadcc5; }
popover.ember-search-lens button.lens-track {
  padding: 6px 10px; border-radius: 22px; color: #ffda92; font-size: 15px;
  background: linear-gradient(125deg,rgba(255,235,194,.13),rgba(70,84,89,.09) 60%,rgba(189,224,237,.11));
  border: 1px solid rgba(255,244,221,.19);
  box-shadow: inset 0 1px 2px rgba(255,252,239,.23), inset 0 -1px 2px rgba(165,228,255,.09);
  transition: background-color 160ms ease, border-color 160ms ease;
}
popover.ember-search-lens button.lens-track:hover, popover.ember-search-lens button.lens-track:focus {
  background-color: rgba(235,174,79,.16); border-color: rgba(255,214,158,.62);
}
popover.ember-search-lens button.lens-track label.lens-title { color: #fff3da; font-weight: bold; font-size: 15px; }
popover.ember-search-lens button.lens-track label.lens-artist { color: #d3c4ac; font-size: 12px; }
popover.ember-search-lens button:not(.lens-track) label { color: #281906; }

.ember-stage .stage-header-glass .stage-top-nav {
 background-color: rgba(15,22,22,.13);
 background-image: linear-gradient(115deg,rgba(241,190,216,.035),rgba(255,244,219,0) 31%,rgba(175,229,236,.012) 76%,rgba(221,197,245,.035)),
                   linear-gradient(to bottom,rgba(255,255,246,.085),rgba(255,255,246,.012) 16%,rgba(255,255,246,0) 38%,rgba(255,255,246,0) 75%,rgba(210,221,255,.035));
 border: 1px solid rgba(225,234,230,.12);
 border-top-color: rgba(255,249,228,.25); border-left-color: rgba(192,231,241,.19);
 border-right-color: rgba(246,204,220,.15); border-bottom-color: rgba(207,202,243,.12);
 border-radius: 999px; padding: 3px;
 box-shadow: inset 1px 1px 2px rgba(255,252,232,.045),inset -1px -1px 2px rgba(220,213,250,.025),0 7px 20px rgba(0,0,0,.12);
}
.ember-stage .stage-header-glass button.stage-quiet {
 background-color: rgba(24,32,30,.10);
 background-image: linear-gradient(120deg,rgba(243,193,223,.04),rgba(255,250,235,0) 33%,rgba(174,229,241,.018) 78%,rgba(234,203,244,.045)),
                   linear-gradient(to bottom,rgba(255,255,244,.10),rgba(255,255,244,.012) 18%,rgba(255,255,244,0) 42%,rgba(255,255,244,0) 78%,rgba(217,224,255,.04));
 border: 1px solid rgba(225,234,228,.14);
 border-top-color: rgba(255,250,228,.29); border-left-color: rgba(188,233,243,.22);
 border-right-color: rgba(247,205,220,.18); border-bottom-color: rgba(211,205,246,.14);
 border-radius: 999px; padding: 7px 12px;
 color: #ded5bf;
 box-shadow: inset 1px 1px 2px rgba(255,255,239,.05),inset -1px -1px 2px rgba(216,220,252,.035),0 5px 13px rgba(0,0,0,.12);
}
.ember-stage .stage-header-glass button.stage-exit { border-radius: 999px; padding: 4px 9px; }
.ember-stage .stage-header-glass button.stage-tab {
 border: 1px solid transparent; border-radius: 21px; padding: 7px 13px;
 background-image: none; background-color: transparent; color: #c4bda9; box-shadow: none;
}
.ember-stage .stage-header-glass button.stage-tab:checked {
 background-color: rgba(202,224,217,.065);
 background-image: linear-gradient(125deg,rgba(255,239,208,.075),rgba(255,250,227,0) 39%,rgba(189,224,247,.018) 75%,rgba(229,196,244,.065));
 border-color: rgba(211,231,231,.20); border-top-color: rgba(255,252,234,.34);
 border-left-color: rgba(198,237,247,.27); border-right-color: rgba(246,207,233,.24);
 color: #fff0c9;
 box-shadow: inset 1px 1px 2px rgba(255,255,243,.07),inset -1px -1px 2px rgba(218,210,250,.045),0 3px 9px rgba(0,0,0,.12);
}
.ember-stage.nocturne-theme .stage-header-glass .stage-top-nav { background-color: rgba(10,15,16,.17); }
.ember-stage.nocturne-theme .stage-header-glass button.stage-quiet { background-color: rgba(19,27,28,.10); }
.ember-stage.mirrorball-theme .stage-header-glass .stage-top-nav { background-color: rgba(24,33,46,.13); }
.ember-stage.mirrorball-theme .stage-header-glass button.stage-quiet { background-color: rgba(34,45,59,.09); }
.ember-stage.christmas-theme .stage-header-glass .stage-top-nav { background-color: rgba(13,33,24,.17); }
.ember-stage.christmas-theme .stage-header-glass button.stage-quiet { background-color: rgba(25,48,34,.11); }
.ember-stage .stage-header-glass button.stage-quiet,
.ember-stage .stage-header-glass button.stage-tab {
 transition-property: background-color,border-color,box-shadow,color;
 transition-duration: 240ms; transition-timing-function: ease-out;
 outline-style: none; outline-width: 0;
}
.ember-stage .stage-header-glass button.stage-quiet:hover,
.ember-stage .stage-header-glass button.stage-tab:hover {
 background-color: rgba(210,232,226,.055); color: #fff4d9;
 border-color: rgba(218,237,241,.27); border-top-color: rgba(255,249,228,.38);
 border-right-color: rgba(248,212,235,.29);
 box-shadow: inset 1px 1px 3px rgba(255,255,241,.065),inset -1px -1px 3px rgba(218,209,250,.045),0 4px 15px rgba(0,0,0,.12);
}
.ember-stage .stage-header-glass button.stage-tab:checked:hover { background-color: rgba(210,232,226,.10); }
.ember-stage .stage-header-glass button.stage-quiet:active,
.ember-stage .stage-header-glass button.stage-tab:active {
 background-color: rgba(181,215,209,.04); border-color: rgba(225,236,232,.24);
 box-shadow: inset 0 2px 5px rgba(0,0,0,.17),inset 0 -1px 2px rgba(232,226,250,.08);
 transition-duration: 100ms;
}
.ember-stage .stage-header-glass button:disabled { color: #8e8d81; }
.ember-stage .small-screen .stage-header-glass .stage-top-nav button.stage-tab { padding: 6px 8px; font-size: 10px; }
.ember-stage .stage-header-glass .stage-top-nav.compact-search-nav button.stage-tab { padding: 6px 4px; font-size: 10px; min-width: 22px; }
.ember-stage .short-screen .stage-header-glass .stage-top-nav button.stage-tab { min-height: 0; padding: 5px 8px; }
.ember-stage .stage-header-glass .stage-top-nav.glass-flight button.stage-tab {
 background-color: transparent; background-image: none; border-color: transparent;
 box-shadow: none; transition-duration: 0ms;
}
'''


def liquid_geometry(start,end,progress,start_neck=0.):
    """Keep the original centre trajectory and ease the glass independently."""
    p=max(0.,min(1.,progress));t=ease(p)
    lead=ease(p/.82);tail=ease((p-.12)/.88)
    dx=end[0]-start[0]
    dw=end[2]-start[2]
    distance=dx+dw/2
    centre=start[0]+start[2]/2+distance*(lead+tail)/2+dw*(lead-tail)*(.25 if distance>=0 else -.25)
    y=start[1]+(end[1]-start[1])*t;h=start[3]+(end[3]-start[3])*t
    # A single broad pulse has zero velocity and acceleration at both ends.
    # Limit the amplitude, not each frame, so the waist never snaps to a plateau.
    pulse=(4*p*(1-p))**3
    stretch=min(abs(distance)*.20,2.1*h)
    width=start[2]+dw*t+stretch*pulse
    left=centre-width/2
    neck=start_neck*(1-t)+(1-start_neck)*.68*min(1.,stretch/max(1.,h))*pulse
    return (left,y,width,h),neck


def liquid_path(c,cr,rect,neck):
    """One closed liquid silhouette: round ends joined by a curved meniscus."""
    x,y,w,h=rect;r=min(h,w)/2;ry=h/2;cy=y+ry;k=.5522847498
    left,right=x+r,x+w-r;middle=(left+right)/2
    reach=(right-left)*.30;pinch=r*max(0.,min(.8,neck))
    c.cairo_new_path(cr);c.cairo_move_to(cr,left,y)
    c.cairo_curve_to(cr,left+reach,y,middle-reach*.6,y+pinch,middle,y+pinch)
    c.cairo_curve_to(cr,middle+reach*.6,y+pinch,right-reach,y,right,y)
    c.cairo_curve_to(cr,right+k*r,y,x+w,cy-k*ry,x+w,cy)
    c.cairo_curve_to(cr,x+w,cy+k*ry,right+k*r,y+h,right,y+h)
    c.cairo_curve_to(cr,right-reach,y+h,middle+reach*.6,y+h-pinch,middle,y+h-pinch)
    c.cairo_curve_to(cr,middle-reach*.6,y+h-pinch,left+reach,y+h,left,y+h)
    c.cairo_curve_to(cr,left-k*r,y+h,x,cy+k*ry,x,cy)
    c.cairo_curve_to(cr,x,cy-k*ry,left-k*r,y,left,y);c.cairo_close_path(cr)


class GlassNavigation(Gtk.Overlay):
    """A flowing lens; pixels beneath its liquid contour are really refracted."""
    DURATION=.36

    def __init__(self,nav):
        super().__init__();self.nav=nav;self.add(nav)
        self.layer=Gtk.DrawingArea();self.layer.set_has_window(False)
        self.layer.set_can_focus(False);self.layer.set_no_show_all(True)
        self.add_overlay(self.layer);self.set_overlay_pass_through(self.layer,True)
        self.c,self.g,self.pointer=bindings()
        for name,args in (('fill_preserve',[C.c_void_p]),
                          ('move_to',[C.c_void_p,C.c_double,C.c_double]),
                          ('curve_to',[C.c_void_p]+[C.c_double]*6)):
            fn=getattr(self.c,'cairo_'+name);fn.restype=None;fn.argtypes=args
        self.ptr=self.pointer(self.layer.__gpointer__,None)
        self.callback=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p,C.c_void_p)(self.draw_lens)
        self.handler=self.g.g_signal_connect_data(self.ptr,b'draw',self.callback,None,None,0)
        self.frame=self.canvas=self.cr=None;self.current=None;self.rect=self.start=self.end=None
        self.neck=self.start_neck=self.swell=self.start_swell=0.
        self.frame_size=None
        self.tick=0;self.progress=self.age=0.;self.last=None;self.active=self.closed=self.handed_off=False
        self.connect('unmap',lambda *_:self.finish())
        self.connect('size-allocate',self.resized)
        self.connect('destroy',lambda *_:self.close())
        settings=self.get_settings()
        self.motion_signal=settings.connect('notify::gtk-enable-animations',lambda *_:self.finish())

    def select(self,button):
        if self.closed or button is self.current:return
        previous=self.current;self.current=button
        point=button.translate_coordinates(self.nav,0,0)
        end=(*point,button.get_allocated_width(),button.get_allocated_height()) if point else None
        if not previous or not end or not self.get_mapped() or not self.get_settings().get_property('gtk-enable-animations'):
            self.finish();self.rect=end;return
        if self.active:
            # Reuse the same optical strip through a burst of clicks. Restoring
            # live CSS and taking a fresh snapshot here flashes the checked pill.
            self.start,self.end=self.rect,end
            self.start_neck=self.neck;self.start_swell=self.swell
            self.age=self.progress=0.;self.last=GLib.get_monotonic_time()
            return
        point=previous.translate_coordinates(self.nav,0,0)
        start=self.rect if self.active else ((*point,previous.get_allocated_width(),previous.get_allocated_height()) if point else end)
        neck=self.neck if self.active else 0.
        self.finish();self.start,self.end,self.rect=start,end,start
        self.neck=self.start_neck=neck;self.swell=self.start_swell=0.
        allocation=self.nav.get_allocation().copy();area=allocation.copy();area.x=area.y=0
        if area.width>2048 or area.height>128:return
        self.nav.get_style_context().add_class('glass-flight')
        try:
            w,h=area.width,area.height
            self.frame_size=(w,h)
            scale=self.get_scale_factor() if sys.platform == 'darwin' else 1
            self.frame=(snapshot(self.nav,area,retain=True,scale=scale) if scale>1
                        else snapshot(self.nav,area,retain=True))
            self.canvas=backing(w,h,scale);self.cr=self.c.cairo_create(self.canvas)
        except (OSError,RuntimeError,AttributeError):self.finish();return
        finally:self.nav.size_allocate(allocation)
        self.active=True;self.progress=self.age=0.;self.last=GLib.get_monotonic_time()
        self.nav.set_opacity(0.);self.layer.set_opacity(1.);self.layer.show();self.layer.queue_draw()
        self.tick=self.add_tick_callback(self.advance)

    def resized(self,_widget,allocation):
        if self.active and self.frame_size!=(allocation.width,allocation.height):self.finish()

    def advance(self,_widget,clock):
        if not self.active:return False
        now=clock.get_frame_time()
        if self.last is not None:self.age+=max(0.,(now-self.last)/1e6)
        self.last=max(now,self.last or now)
        self.progress=min(1.,self.age/self.DURATION)
        old=self.rect
        self.rect,self.neck=liquid_geometry(self.start,self.end,self.progress,self.start_neck)
        if self.progress>=1.:
            self.tick=0;self.finish();return False
        # Only the previous and current lens footprints need repainting.
        left=min(old[0],self.rect[0])
        right=max(old[0]+old[2],self.rect[0]+self.rect[2])
        self.layer.queue_draw_area(int(left)-2,0,int(right-left)+6,self.frame_size[1])
        return True

    def draw_lens(self,_area,cr,_data):
        if not self.active or not self.frame:return False
        c=self.c;out=self.cr;x,y,w,h=self.rect
        # Replace a small retained canvas, never clear the live window.
        c.cairo_set_operator(out,1);c.cairo_set_source_surface(out,self.frame,0,0);c.cairo_paint(out)
        c.cairo_save(out)
        liquid_path(c,out,self.rect,self.neck);c.cairo_clip(out)
        c.cairo_translate(out,x+w/2,y+h/2)
        swell=self.start_swell*(1-ease(self.progress))+(1-self.start_swell)*math.sin(math.pi*self.progress)
        self.swell=swell
        c.cairo_scale(out,1.+.035*swell,1.+.065*swell)
        c.cairo_translate(out,-x-w/2,-y-h/2)
        c.cairo_set_source_surface(out,self.frame,0,0)
        c.cairo_pattern_set_filter(c.cairo_get_source(out),1);c.cairo_paint(out)
        c.cairo_restore(out);c.cairo_set_operator(out,2)
        # Clear body, a refracting rim, and a highlight that bends with travel.
        direction=1. if self.end[0]>=self.start[0] else -1.
        film=gradient(c,x+direction*w*.16*swell,y,x+w-direction*w*.16*swell,y+h,((0,1.,.92,.76,.055),(.38,1.,1.,1.,0.),(.74,.65,.86,1.,.018),(1,.91,.72,.97,.055)))
        rim=gradient(c,x+direction*w*.12*swell,y,x+w-direction*w*.12*swell,y+h,
                     ((0,1.,.98,.90,.40),(.23,.68,.91,1.,.29),(.52,.9,.96,1.,.10),(.78,1.,.73,.89,.28),(1,.83,.79,1.,.24)))
        try:
            liquid_path(c,out,(x+.5,y+.5,max(1.,w-1),max(1.,h-1)),self.neck)
            c.cairo_set_source(out,film);c.cairo_fill_preserve(out)
            c.cairo_set_source(out,rim);c.cairo_set_line_width(out,1.);c.cairo_stroke(out)
        finally:c.cairo_pattern_destroy(film);c.cairo_pattern_destroy(rim)
        c.cairo_set_source_surface(cr,self.canvas,0,0);c.cairo_paint(cr)
        return True

    def finish(self):
        if self.tick:self.remove_tick_callback(self.tick);self.tick=0
        self.active=False;self.handed_off=False;self.last=None;self.neck=0.
        self.nav.get_style_context().remove_class('glass-flight');self.nav.set_opacity(1.)
        self.layer.hide();self.layer.set_opacity(1.)
        if self.cr:self.c.cairo_destroy(self.cr);self.cr=None
        for surface in (self.frame,self.canvas):
            if surface:self.c.cairo_surface_destroy(surface)
        self.frame=self.canvas=None
        self.frame_size=None

    def close(self):
        if self.closed:return
        self.closed=True;self.finish()
        self.get_settings().disconnect(self.motion_signal)
        self.g.g_signal_handler_disconnect(self.ptr,self.handler)

class SearchLensIntro(Gtk.Box):
    """Animate a single cached panel without reallocating the popover or entry."""
    def __init__(self, panel):
        super().__init__()
        self.add(panel)
        self.panel=panel
        self.tick=0
        self.surface=None
        self.c,self.g,pointer=bindings()
        from room_snapshot import bindings as snapshot_bindings
        self.propagate=snapshot_bindings()[1].gtk_container_propagate_draw
        self.propagate.argtypes=[C.c_void_p]*3
        self.propagate.restype=None
        self.ptr=pointer(self.__gpointer__,None)
        self.child_ptr=pointer(panel.__gpointer__,None)
        self.callback=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p,C.c_void_p)(self.draw_frame)
        self.handler=self.g.g_signal_connect_data(self.ptr,b'draw',self.callback,None,None,0)
        self.connect('unmap',self.finish)
        self.connect('destroy',self.close)

    def start(self):
        self.finish()
        if self.get_settings().get_property('gtk-enable-animations'):
            self.started=None
            self.phase=0.
            self.tick=self.add_tick_callback(self.advance)

    def advance(self, widget, clock):
        if not self.surface:return True
        now=clock.get_frame_time()
        if self.started is None:self.started=now
        self.phase=min(1.,(now-self.started)/350000)
        if self.phase>=1:
            self.tick=0
            self.finish()
            return False
        self.queue_draw()
        return True

    def draw_frame(self, widget, cr, data):
        if not self.tick:return False
        w,h=self.get_allocated_width(),self.get_allocated_height()
        c=self.c
        if not self.surface:
            scale=self.get_scale_factor() if sys.platform == 'darwin' else 1
            self.surface=backing(w,h,scale)
            ctx=c.cairo_create(self.surface)
            try:self.propagate(self.ptr,self.child_ptr,ctx)
            finally:c.cairo_destroy(ctx)
        t=self.phase
        stretch=ease(t/.79)
        pulse=math.sin(math.pi*t)**2
        sx=.55+.45*stretch
        sy=.68+.32*ease(t/.45)-.085*pulse
        c.cairo_save(cr)
        c.cairo_translate(cr,w*(1-sx)*.5,h*(1-sy)*.38)
        c.cairo_scale(cr,sx,sy)
        c.cairo_set_source_surface(cr,self.surface,0,0)
        c.cairo_pattern_set_filter(c.cairo_get_source(cr),4)
        c.cairo_paint_with_alpha(cr,.14+.86*ease(t/.55))
        c.cairo_restore(cr)
        return True

    def finish(self,*_):
        if self.tick:
            self.remove_tick_callback(self.tick)
            self.tick=0
        self.invalidate()

    def invalidate(self):
        if self.surface:
            self.c.cairo_surface_destroy(self.surface)
            self.surface=None
            self.queue_draw()

    def close(self,*_):
        self.finish()
        self.g.g_signal_handler_disconnect(self.ptr,self.handler)
