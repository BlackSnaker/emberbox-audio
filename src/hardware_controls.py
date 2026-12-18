"""Grunesphism: smooth metal, warm ticks and soft, restrained relief.

Vector sprites keep the physical controls antialiased at both widget sizes.
"""

import math
import sys
from functools import lru_cache

from gi.repository import Atk, Gdk, GdkPixbuf, Gtk


def pixbuf(svg, width, height):
    loader = GdkPixbuf.PixbufLoader.new_with_type('svg')
    loader.set_size(width, height)
    loader.write(svg.encode())
    loader.close()
    return loader.get_pixbuf()

def fit_sprite(pixels, height):
    if height is None or pixels.get_height()<=height:
        return pixels
    width=max(1,round(pixels.get_width()*height/pixels.get_height()))
    return pixels.scale_simple(width,height,GdkPixbuf.InterpType.BILINEAR)


def knob_size(compact, large):
    return (88, 94) if large else (38, 42) if compact else (48, 52)


@lru_cache(maxsize=6)
def knob_body(compact, large=False, scale=1):
    """Machine the stationary metal once; moving frames only add the pointer."""
    facets = []
    for n in range(120):
        a, b = n*math.tau/120, (n+1)*math.tau/120
        # Broad opposing specular fans with a quiet, irregular lathe grain.
        light = .5+.25*math.cos(2*a+.9)+.12*math.cos(a-2.2)
        rgb = tuple(round(lo+(hi-lo)*light) for lo,hi in ((82,190),(49,149),(28,99)))
        color = '#%02x%02x%02x' % rgb
        facets.append(f'<path d="M32 29L{32+math.cos(a)*19.65:.3f} {29+math.sin(a)*19.65:.3f}A19.65 19.65 0 0 1 {32+math.cos(b)*19.65:.3f} {29+math.sin(b)*19.65:.3f}Z" fill="{color}"/>')
    grain = []
    for n in range(33):
        grain.append(f'<circle cx="32" cy="29" r="{3+n*.49:.2f}" fill="none" stroke="#ffe7b6" stroke-opacity="{.025+(n%3)*.009:.3f}" stroke-width=".12"/>')
    knurl = []
    for n in range(96):
        a = n*math.tau/96
        knurl.append(f'<path d="M{32+math.cos(a)*20.5:.3f} {30+math.sin(a)*20.5:.3f}L{32+math.cos(a)*22:.3f} {30+math.sin(a)*22:.3f}" stroke="#efc082" stroke-opacity=".34" stroke-width=".38"/>')
    texture = []
    for n in range(180):
        # Fixed golden-angle grain: no random flicker or work during rotation.
        a = n*2.399963229728653
        r = 8.8*math.sqrt((n+.5)/180)
        x,y = 32+math.cos(a)*r,29+math.sin(a)*r
        fade = (1-(r/9.4)**2)*.24
        color = '#ffe2ae' if n%3 else '#2e1c10'
        length = .18+(n%5)*.07
        texture.append(f'<path d="M{x:.3f} {y:.3f}l{length:.3f} {length*.24:.3f}" stroke="{color}" stroke-opacity="{fade:.3f}" stroke-width=".25" stroke-linecap="round"/>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="68" viewBox="0 0 64 68">
      <defs>
        <linearGradient id="socket" x2=".35" y2="1"><stop stop-color="#080b0d"/><stop offset=".65" stop-color="#1c1c1a"/><stop offset="1" stop-color="#605342"/></linearGradient>
        <linearGradient id="edge" x2=".8" y2="1"><stop stop-color="#d1ac77"/><stop offset=".25" stop-color="#89613a"/><stop offset=".58" stop-color="#50331e"/><stop offset=".85" stop-color="#8d633b"/><stop offset="1" stop-color="#c29b63"/></linearGradient>
        <radialGradient id="light" cx=".27" cy=".18" r=".9"><stop stop-color="#fff0d2" stop-opacity=".21"/><stop offset=".4" stop-color="#ffe4b0" stop-opacity=".03"/><stop offset="1" stop-color="#1c1008" stop-opacity=".20"/></radialGradient>
        <radialGradient id="satin"><stop stop-color="#6b4c30" stop-opacity=".27"/><stop offset=".65" stop-color="#78583a" stop-opacity=".18"/><stop offset="1" stop-color="#78583a" stop-opacity="0"/></radialGradient>
      </defs>
      <ellipse cx="33" cy="34.5" rx="24.4" ry="23.6" fill="#030506" opacity=".16"/>
      <ellipse cx="33" cy="33" rx="23.6" ry="23" fill="#030506" opacity=".22"/>
      <circle cx="32" cy="29" r="24.3" fill="url(#socket)" stroke="#b4a184" stroke-opacity=".12" stroke-width=".5"/>
      <circle cx="32" cy="30.6" r="22.6" fill="#382719"/>
      <circle cx="32" cy="30" r="22.1" fill="url(#edge)"/>
      {''.join(knurl)}
      <circle cx="32" cy="29" r="20.5" fill="url(#edge)" stroke="#d4ac72" stroke-opacity=".6" stroke-width=".35"/>
      {''.join(facets)}
      {''.join(grain)}
      <circle cx="32" cy="29" r="10.2" fill="url(#satin)"/>
      {''.join(texture)}
      <circle cx="32" cy="29" r="19.6" fill="url(#light)" stroke="#3b2718" stroke-opacity=".4" stroke-width=".3"/>
      <path d="M13 25A19.5 19.5 0 0 1 37 10" fill="none" stroke="#ffe8bf" stroke-opacity=".45" stroke-width=".35"/>
    </svg>'''
    return pixbuf(svg, *(v*scale for v in knob_size(compact, large)))


@lru_cache(maxsize=512)
def knob_frame(index, compact, large=False, scale=1):
    value = index / 200
    angle = math.radians(135 + 270 * value)
    ticks = []
    for n in range(19):
        a = math.radians(135 + n * 15)
        color = '#efb65d' if n / 18 <= value else '#71604a'
        ticks.append(f'<path d="M{32+math.cos(a)*27:.2f} {29+math.sin(a)*27:.2f}L{32+math.cos(a)*29:.2f} {29+math.sin(a)*29:.2f}" stroke="{color}" stroke-width=".8" stroke-linecap="round"/>')
    # Small dials need a longer, wider engraving in actual screen pixels.
    inner = 9.5 if compact and not large else 10.5 if not large else 11.3
    width = 3.2 if compact and not large else 2.8 if not large else 2.2
    x1,y1=32+math.cos(angle)*inner,29+math.sin(angle)*inner
    x2,y2=32+math.cos(angle)*18.3,29+math.sin(angle)*18.3
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="68" viewBox="0 0 64 68">
      {''.join(ticks)}
      <path d="M{x1:.2f} {y1+.5:.2f}L{x2:.2f} {y2+.5:.2f}" stroke="#ffe4b3" stroke-opacity=".6" stroke-width="{width+.6}" stroke-linecap="round"/>
      <path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="#392518" stroke-width="{width}" stroke-linecap="round"/>
      <path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="#100e0b" stroke-width="{width*.65}" stroke-linecap="round"/>
      <text x="32" y="64" text-anchor="middle" font-family="monospace" font-size="9" fill="#c4ad89">{round(value*100)}%</text>
    </svg>'''
    width,height=(v*scale for v in knob_size(compact,large))
    result=knob_body(compact,large,scale).copy()
    overlay=pixbuf(svg,width,height)
    overlay.composite(result,0,0,width,height,0,0,1,1,GdkPixbuf.InterpType.NEAREST,255)
    return result


@lru_cache(maxsize=256)
def switch_frame(index, compact, scale=1):
    position = index / 100
    tip = 18 + position * 24
    muted = position > .5
    light = '#{:02x}{:02x}{:02x}'.format(*(round(on+(off-on)*position)
                                        for on,off in zip((215,153,33),(102,93,69))))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="40" height="64" viewBox="0 0 40 64">
      <defs>
        <radialGradient id="washer" cx=".3" cy=".18" r=".9">
          <stop stop-color="#eee7d2"/><stop offset=".3" stop-color="#bdc1af"/>
          <stop offset=".62" stop-color="#697a6b"/><stop offset=".85" stop-color="#3d4b3e"/>
          <stop offset="1" stop-color="#b2b59f"/>
        </radialGradient>
        <linearGradient id="steel" gradientUnits="userSpaceOnUse" x1="15.7" x2="24.3">
          <stop stop-color="#5e695f"/><stop offset=".28" stop-color="#f4eddb"/>
          <stop offset=".46" stop-color="#c7ccbc"/><stop offset=".8" stop-color="#7d8b7b"/>
          <stop offset="1" stop-color="#323b31"/>
        </linearGradient>
      </defs>
      <circle cx="20" cy="6" r="2.2" fill="{light}"/>
      <circle cx="21" cy="33" r="13.8" fill="#141812" opacity=".28"/>
      <circle cx="20" cy="30" r="13" fill="url(#washer)" stroke="#252b22" stroke-width="1"/>
      <circle cx="20" cy="30" r="11.7" fill="none" stroke="#e7e3ce" stroke-opacity=".20" stroke-width=".65"/>
      <path d="M10.2 25.5a10.8 10.8 0 0 1 12-5.8" fill="none" stroke="#fff4da" stroke-opacity=".25" stroke-width=".7" stroke-linecap="round"/>
      <ellipse cx="20" cy="30" rx="7" ry="8.3" fill="#171e16" stroke="#5c6656" stroke-width="1"/>
      <path d="M20 30L20 {tip:.2f}" stroke="#11180e" stroke-width="8" stroke-linecap="round"/>
      <path d="M20 30L20 {tip:.2f}" stroke="url(#steel)" stroke-width="6.4" stroke-linecap="round"/>
      <rect x="15.7" y="{tip-4.7:.2f}" width="8.6" height="9.4" rx="4.3" fill="url(#steel)" stroke="#c2c4b1" stroke-opacity=".22" stroke-width=".5"/>
      <path d="M17.8 {tip-2.3:.2f}v4.6" stroke="#f6efda" stroke-opacity=".45" stroke-width=".6"/>
      <text x="20" y="60" text-anchor="middle" font-family="monospace" font-size="9" fill="{'#928374' if muted else '#bdae93'}">{'OFF' if muted else 'ON'}</text>
    </svg>'''
    return pixbuf(svg, (30 if compact else 36)*scale, (48 if compact else 58)*scale)


def display_sprite(image, pixels, height, scale):
    pixels=fit_sprite(pixels,height*scale if height else None)
    if scale>1:image.set_from_surface(Gdk.cairo_surface_create_from_pixbuf(pixels,scale,None))
    else:image.set_from_pixbuf(pixels)


class VolumeKnob(Gtk.EventBox):
    def __init__(self, changed, *, large=False, sprite_height=None):
        super().__init__()
        self.changed = changed
        self.sprite_height = sprite_height
        if sys.platform == 'darwin':self.connect('notify::scale-factor',lambda *_:self._render())
        self.get_style_context().add_class('glass-volume')
        self.set_visible_window(False)
        self.set_can_focus(True)
        self.image = Gtk.Image()
        self.add(self.image)
        self.set_valign(Gtk.Align.CENTER)
        self.value = self.shown = 1.0
        self.muted = self.compact = False
        self.large = large
        self.drag = None
        self.tick = 0
        self.last_frame = None
        self.frame = None
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK |
                        Gdk.EventMask.SMOOTH_SCROLL_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release)
        self.connect('motion-notify-event', self._motion)
        self.connect('scroll-event', self._scroll)
        self.connect('key-press-event', self._key)
        self.get_accessible().set_role(Atk.Role.DIAL)
        self.get_accessible().set_name('Громкость')
        self._render()

    def set_compact(self, compact):
        self.compact = compact
        self.frame = None
        self._render()

    def set_state(self, value, muted, available):
        self.value, self.muted = value, muted
        self.set_sensitive(available)
        self.image.set_opacity(.4 if not available else .72 if muted else 1.0)
        suffix = ' · звук выключен тумблером' if muted else ''
        self.get_accessible().set_description(f'{round(value*100)} процентов{suffix}')
        if abs(self.shown - value) > .001 and not self.tick:
            self.last_frame = None
            self.tick = self.add_tick_callback(self._animate)

    def _render(self):
        index = round(max(0,min(1,self.shown))*200)
        scale=self.get_scale_factor() if sys.platform == 'darwin' else 1
        key = (index,self.compact,self.large,scale)
        if key != self.frame:
            display_sprite(self.image,knob_frame(*key),self.sprite_height,scale);self.frame = key

    def _animate(self, _widget, clock):
        now = clock.get_frame_time()
        elapsed = min(.05,(now-self.last_frame)/1_000_000) if self.last_frame else 1/60
        self.last_frame = now
        self.shown += (self.value-self.shown)*(1-math.exp(-elapsed/.045))
        if abs(self.shown-self.value)<.001:
            self.shown=self.value;self._render();self.tick=0;return False
        self._render();return True

    def _change(self, value):
        self.changed(max(0,min(1,value)))

    def _press(self, _widget, event):
        if event.button != 1:return False
        self.grab_focus();self.drag=(event.x_root,event.y_root,self.value)
        self.grab_add();return True

    def _release(self, _widget, event):
        if event.button != 1 or self.drag is None:return False
        self.drag=None;self.grab_remove();return True

    def _motion(self, _widget, event):
        if self.drag is None:return False
        x,y,value=self.drag
        fine=.25 if event.state & Gdk.ModifierType.SHIFT_MASK else 1
        self._change(value+((y-event.y_root)/160+(event.x_root-x)/240)*fine)
        return True

    def _scroll(self, _widget, event):
        step=.005 if event.state & Gdk.ModifierType.SHIFT_MASK else .02
        if event.direction==Gdk.ScrollDirection.SMOOTH:
            success,_dx,dy=event.get_scroll_deltas()
            if success:self._change(self.value-dy*step)
        else:
            self._change(self.value+step*(1 if event.direction in (Gdk.ScrollDirection.UP,Gdk.ScrollDirection.RIGHT) else -1))
        return True

    def _key(self, _widget, event):
        name=Gdk.keyval_name(event.keyval)
        steps={'Up':.02,'Right':.02,'Down':-.02,'Left':-.02,'Page_Up':.1,'Page_Down':-.1}
        if name in steps:self._change(self.value+steps[name]);return True
        if name in ('Home','End'):self._change(0 if name=='Home' else 1);return True
        return False


class MuteToggle(Gtk.Button):
    def __init__(self, changed, *, sprite_height=None):
        super().__init__()
        self.get_style_context().add_class('hardware-toggle')
        self.image = Gtk.Image();self.add(self.image)
        self.sprite_height = sprite_height
        if sys.platform == 'darwin':self.connect('notify::scale-factor',lambda *_:self._render())
        self.set_valign(Gtk.Align.CENTER)
        self.compact=False;self.position=self.target=0.0;self.tick=0;self.last_frame=None
        self.start_position=0.0;self.elapsed=0.0
        self.connect('clicked',lambda _button:changed())
        self.get_accessible().set_name('Звук Spotify')
        self.get_accessible().set_role(Atk.Role.TOGGLE_BUTTON)
        self._render()

    def set_compact(self,compact):
        self.compact=compact;self._render()

    def set_state(self,_volume,muted,available):
        self.set_sensitive(available)
        self.image.set_opacity(1 if available else .4)
        target=1.0 if muted else 0.0
        if target != self.target:
            self.target=target;self.start_position=self.position;self.elapsed=0.0
        self.get_accessible().set_description('Включить звук Spotify' if muted else 'Полностью отключить звук Spotify')
        self.get_accessible().notify_state_change(Atk.StateType.CHECKED,not muted)
        if abs(self.position-self.target)>.001 and not self.tick:
            self.last_frame=None;self.tick=self.add_tick_callback(self._animate)

    def _render(self):
        scale=self.get_scale_factor() if sys.platform == 'darwin' else 1
        display_sprite(self.image,switch_frame(round(self.position*100),self.compact,scale),self.sprite_height,scale)

    def _animate(self,_widget,clock):
        now=clock.get_frame_time()
        elapsed=min(.05,(now-self.last_frame)/1_000_000) if self.last_frame else 1/60
        self.last_frame=now
        self.elapsed += elapsed
        progress=min(1.0,self.elapsed/.25)
        eased=progress**3*(progress*(progress*6-15)+10)
        self.position=self.start_position+(self.target-self.start_position)*eased
        if progress>=1:
            self.position=self.target;self._render();self.tick=0;return False
        self._render();return True
