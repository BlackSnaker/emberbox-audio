"""Smoked glass for the desktop card and listening room."""
import ctypes as C
from ctypes.util import find_library
from functools import lru_cache
import math
from pathlib import Path
import time
import weakref
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
import numpy as np

from cover_pause_paint import bindings, ease, gradient
from mirror_optics import Optics
from mirror_rhythm import SongRhythm
from psychedelic_art import FramePacer
from smoked_glass_optics import rim
from mirror_palette import swatches
from velvet_theme import VelvetPaint, VelvetSurface
from winter_surface_cache import MaterialCache


CSS = b'''
.smoked-glass-theme .card, .smoked-glass-theme .stage-console,
.smoked-glass-theme .stage-opening-card {
  background-color: rgba(20,19,19,.43);
  background-image: linear-gradient(132deg,rgba(184,197,190,.18),rgba(36,39,39,.63) 22%,
      rgba(20,23,26,.66) 53%,rgba(15,21,24,.75) 80%,rgba(62,46,32,.58));
  border-color: rgba(222,196,157,.32);
  box-shadow: inset 0 0 0 1px rgba(238,213,175,.34),
      inset 0 0 0 3px rgba(3,8,11,.42),inset 0 0 0 4px rgba(220,192,159,.16),
      inset 1px 3px 8px rgba(211,221,209,.17),inset -2px -3px 12px rgba(232,162,81,.16),
      0 6px 21px rgba(0,0,0,.24);
}
.smoked-glass-theme .stage-console {
  background-color: rgba(12,17,20,.23);
  border-top-color: rgba(234,221,193,.47);
  border-bottom-color: rgba(233,188,128,.40);
  background-image: linear-gradient(168deg,transparent 23%,rgba(244,170,86,.07) 36%,
      rgba(203,131,55,.16) 39%,transparent 42%),
    linear-gradient(132deg,rgba(252,233,193,.22),rgba(145,110,62,.13) 25%,
      rgba(24,28,30,.12) 48%,rgba(13,20,23,.46) 76%,rgba(103,125,124,.12));
  box-shadow: inset 0 0 10px rgba(181,196,192,.13),0 6px 21px rgba(0,0,0,.24);
}
.smoked-glass-theme .card {
  background-image:
    radial-gradient(ellipse at 2% 2%,rgba(255,230,182,.24),transparent 28%),
    radial-gradient(ellipse at 100% 100%,rgba(237,162,77,.21),transparent 30%),
    linear-gradient(132deg,rgba(184,197,190,.18),rgba(36,39,39,.63) 22%,
      rgba(20,23,26,.66) 53%,rgba(15,21,24,.75) 80%,rgba(62,46,32,.58));
  border-radius: 27px;
  box-shadow: inset 0 0 10px rgba(213,199,176,.12),0 6px 21px rgba(0,0,0,.24);
}
.smoked-glass-theme .card.compact {
  border-radius: 21px;
}
.smoked-glass-theme.glass-opaque .card {
  background-color: #1c2021;
}
window.ember-stage.smoked-glass-theme { background-color: #222825; }
window.ember-stage.smoked-glass-theme.stage-opening { background-color: transparent; }
.smoked-glass-theme .cover-surface, .smoked-glass-theme .stage-art-shell {
  background-color: rgba(20,24,24,.75);
  background-image:
    linear-gradient(137deg,rgba(99,95,78,.72),rgba(62,72,68,.49) 23%,rgba(21,27,29,.91) 60%,rgba(112,81,48,.67));
  box-shadow: inset 0 0 6px rgba(202,189,159,.21),0 10px 24px rgba(5,11,13,.42);
}
.smoked-glass-theme .stage-art-shell { padding: 16px; border-radius: 34px; }
.smoked-glass-theme .glass-reference-layout .stage-art-shell { padding: 21px; border-radius: 36px; }
.smoked-glass-theme .glass-reference-layout .stage-console { border-radius: 31px; }
.ember-stage.smoked-glass-theme .glass-reference-layout .stage-header-glass .stage-top-nav button.stage-tab { padding-left: 15px; padding-right: 15px; }
.smoked-glass-theme .small-screen .stage-art-shell { padding: 9px; border-radius: 28px; }
.smoked-glass-theme .title, .smoked-glass-theme .stage-track-title,
.smoked-glass-theme .stage-library-title { color: #fff3da; }
.smoked-glass-theme .artist, .smoked-glass-theme .stage-artist,
.smoked-glass-theme .album, .smoked-glass-theme .stage-album, .smoked-glass-theme .time {
  color: #e6d9c0;
}
.smoked-glass-theme .stage-brand, .smoked-glass-theme .stage-overline { color: #ecce99; }
.smoked-glass-theme .lamp-well {
  background-color: rgba(10,12,14,.60);
  background-image: linear-gradient(156deg,rgba(217,180,118,.09),rgba(17,21,24,.10) 56%,rgba(225,170,96,.045));
  box-shadow: inset 0 0 0 1px rgba(220,196,150,.27),
      inset 0 2px 6px rgba(0,0,0,.65),0 1px rgba(236,199,147,.14);
}
.smoked-glass-theme .card:not(.compact) .lamp-well { padding-top: 3px; padding-bottom: 3px; }
.smoked-glass-theme .card button.discovery-toggle { padding-top: 6px; padding-bottom: 6px; }
.smoked-glass-theme .glass-volume {
  border-radius: 999px;
  background-image: radial-gradient(ellipse at 42% 42%,transparent 42%,rgba(215,217,201,.09) 66%,transparent 72%);
}
.smoked-glass-theme button.control, .smoked-glass-theme button.mini-button,
.smoked-glass-theme button.stage-transport, .smoked-glass-theme button.discovery-toggle,
.smoked-glass-theme button.source-button,
.ember-stage.smoked-glass-theme .stage-header-glass .stage-top-nav,
.ember-stage.smoked-glass-theme .stage-header-glass button.stage-quiet {
  color: #eee2cb;
  background-color: rgba(17,22,25,.53);
  background-image: linear-gradient(148deg,rgba(206,211,197,.20),rgba(60,70,69,.19) 38%,
    rgba(13,18,21,.40) 66%,rgba(170,134,85,.17));
  border-color: rgba(225,200,163,.38);
  box-shadow: inset 0 0 0 1px rgba(232,210,177,.20),inset 0 2px 4px rgba(216,225,213,.14),
    inset 0 -2px 5px rgba(229,161,75,.14),0 3px 9px rgba(0,0,0,.28);
}
.ember-stage.smoked-glass-theme .stage-header-glass .stage-top-nav {
  border-top-color: rgba(245,233,208,.42); border-bottom-color: rgba(233,180,103,.42);
}
.ember-stage.smoked-glass-theme .stage-header-glass button.stage-tab:checked {
  color: #fff0cc;
  background-image: linear-gradient(145deg,rgba(233,215,179,.20),rgba(115,89,51,.18) 60%,rgba(222,166,91,.18));
  border-color: rgba(233,205,158,.38);
}
.smoked-glass-theme button.control:hover, .smoked-glass-theme button.mini-button:hover,
.smoked-glass-theme button.stage-transport:hover { color: #ffedc8; background-color: rgba(115,91,55,.52); }
.smoked-glass-theme button.stage-transport:disabled, .smoked-glass-theme button.control:disabled {
  color: #9c9585; background-color: rgba(25,27,27,.56);
}
.smoked-glass-theme button.control.play, .smoked-glass-theme button.stage-transport.stage-play,
.smoked-glass-theme button.stage-accent, .smoked-glass-theme button.album-play-button {
  background-color: #c99b59; color: #241a10;
  background-image: radial-gradient(ellipse at 32% 14%,rgba(255,240,201,.72),rgba(255,215,151,.21) 46%,transparent 76%),
    linear-gradient(135deg,#edbe79,#d9a354 66%,#bb8036);
  box-shadow: inset 0 0 0 1px rgba(255,232,177,.56),inset 0 -2px 5px rgba(134,74,20,.32),
    0 3px 12px rgba(8,6,3,.42);
}
.smoked-glass-theme .progress progress, .smoked-glass-theme scale highlight {
  background-image: linear-gradient(to right,#a96d37,#edbd76);
}
.smoked-glass-theme scale slider { background-color: #ecc489; }
.smoked-glass-theme .stage-overview-panel, .smoked-glass-theme .stage-queue-current,
.smoked-glass-theme .editorial-card, .smoked-glass-theme .dj-desk, .smoked-glass-theme .mashup-hero,
.smoked-glass-theme .mashup-deck, .smoked-glass-theme .mashup-deck-b, .smoked-glass-theme .flow-desk,
.smoked-glass-theme .album-header, .smoked-glass-theme .stage-artist-banner,
.smoked-glass-theme .record-panel, .smoked-glass-theme .podcast-hero {
  background-color: rgba(16,21,23,.58);
  background-image: linear-gradient(143deg,rgba(165,174,157,.12),rgba(112,98,70,.06) 42%,rgba(24,36,39,.28));
  border-color: rgba(230,204,163,.22);
  box-shadow: inset 0 1px rgba(238,217,180,.21),inset 0 -1px rgba(185,142,84,.16),0 5px 16px rgba(0,0,0,.19);
}
.smoked-glass-theme .record-list row.record-row, .smoked-glass-theme .stage-track-row {
  background-color: rgba(13,18,20,.52); border-color: rgba(230,204,163,.12);
}
.smoked-glass-theme .record-list row.record-row:hover,
.smoked-glass-theme .record-list row.record-row.record-current { background-color: rgba(136,102,60,.25); }
.smoked-glass-theme .stage-artist-banner.stage-artist-capture,
.smoked-glass-theme .stage-artist-hero.stage-artist-banner-content { background-color: transparent; background-image: none; }
.smoked-glass-theme.settings-popover, .smoked-glass-theme.source-popover,
.smoked-glass-theme.scene-popover, .smoked-glass-theme.ember-quality-popover {
  background-color: #1a2021; color: #eee2cb;
  background-image: linear-gradient(142deg,rgba(171,182,174,.14),rgba(59,48,35,.29) 61%,rgba(20,28,31,.56));
  border-color: rgba(223,193,148,.33);
  box-shadow: inset 0 1px rgba(243,218,168,.23),inset 0 -2px rgba(228,174,99,.13);
}
.smoked-glass-theme .karaoke-current, .smoked-glass-theme button.stage-line.stage-line-active {
  color: #ffebc5; text-shadow: 0 0 8px rgba(255,193,92,.29),0 0 22px rgba(221,140,60,.22);
}
'''


INK = (34, 40, 37)
AMBER = (1., .57, .25)
JADE = (.25, .48, .46)
HSL_COLOR = 27  # Cairo's colour blend retains the luminance of the glass.
GOOD_FILTER = 1  # Subpixel texture movement.
BEST_FILTER = 2  # Resampling when the viewport texture changes size.
MAX_VIEWPORT_PIXELS = 9_000_000
OVERSCAN = 1.064


@lru_cache(maxsize=1)
def backdrop_source():
    here = Path(__file__).resolve().parent
    for folder in (here / 'assets', here.parent / 'assets'):
        try:
            return GdkPixbuf.Pixbuf.new_from_file(str(folder / 'smoked-glass-backdrop.png'))
        except GLib.Error:
            continue
    return None


def backdrop(width, height):
    source = backdrop_source()
    if source is not None:
        return source.scale_simple(width, height, GdkPixbuf.InterpType.BILINEAR)
    fallback = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1, 1)
    fallback.fill(0x222825ff)
    return fallback.scale_simple(width, height, GdkPixbuf.InterpType.NEAREST)


class GlassTexture:
    """Own a Cairo texture while it moves from the art worker to GTK."""

    def __init__(self, width, height):
        c, _, _ = bindings()
        self.width, self.height = width, height
        self.surface = c.cairo_image_surface_create(1, width, height)
        self.preview = None
        weakref.finalize(self, c.cairo_surface_destroy, self.surface)

    def pixbuf(self):
        if self.preview is not None:
            return self.preview
        c, _, _ = bindings()
        scale = min(1., 1920 / self.width, 1080 / self.height)
        view = self
        if scale < 1.:
            # The reveal shader stretches this once. Limit the transition
            # snapshot, without reducing the in-room texture on HiDPI screens.
            view = GlassTexture(max(1, round(self.width * scale)), max(1, round(self.height * scale)))
            context = c.cairo_create(view.surface)
            c.cairo_scale(context, view.width / self.width, view.height / self.height)
            c.cairo_set_source_surface(context, self.surface, 0., 0.)
            c.cairo_paint(context)
            c.cairo_destroy(context)
        c.cairo_surface_flush(view.surface)
        raw = C.string_at(c.cairo_image_surface_get_data(view.surface), view.width * view.height * 4)
        pixels = np.frombuffer(raw, dtype=np.uint8).reshape(view.height, view.width, 4)
        rgb = pixels[..., 2::-1] if np.little_endian else pixels[..., 1:]
        self.preview = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(rgb.tobytes()), GdkPixbuf.Colorspace.RGB,
                                                       False, 8, view.width, view.height, view.width * 3)
        return self.preview


@lru_cache(maxsize=1)
def scaled_glass_texture(image, width, height):
    c, _, pointer = bindings()
    plate = cairo_surface_from_pixbuf()(pointer(image.__gpointer__, None), 1, None)
    texture = GlassTexture(width, height)
    context = c.cairo_create(texture.surface)
    try:
        c.cairo_scale(context, width / image.get_width(), height / image.get_height())
        c.cairo_set_source_surface(context, plate, 0., 0.)
        source = c.cairo_get_source(context)
        c.cairo_pattern_set_filter(source, BEST_FILTER)
        c.cairo_pattern_set_extend(source, 3)  # CAIRO_EXTEND_PAD keeps the edges opaque.
        c.cairo_paint(context)
        c.cairo_surface_flush(texture.surface)
        return texture
    finally:
        c.cairo_destroy(context)
        c.cairo_surface_destroy(plate)


def build_glass_texture(image, width, height, colours):
    base = scaled_glass_texture(image, width, height)
    strength = min(.81, math.dist(colours, AMBER + JADE) * 1.48)
    if strength <= .015:
        return base
    c, _, _ = bindings()
    texture = GlassTexture(width, height)
    context = c.cairo_create(texture.surface)
    light = gradient(c, width * .10, height * .75, width * .94, height * .18,
                     ((0., *colours[:3], strength * .76),
                      (.46, *colours[:3], strength),
                      (1., *colours[3:], strength)))
    try:
        c.cairo_set_source_surface(context, base.surface, 0., 0.)
        c.cairo_paint(context)
        c.cairo_set_operator(context, HSL_COLOR)
        c.cairo_set_source(context, light)
        c.cairo_paint(context)
        c.cairo_surface_flush(texture.surface)
        return texture
    finally:
        c.cairo_pattern_destroy(light)
        c.cairo_destroy(context)


def reflections(picture):
    sampled = swatches(picture)
    if not sampled[6]:
        return AMBER + JADE

    def colour(values):
        peak = max(values)
        # Reveal the hue of dark art, with a restrained lift for grey prints.
        contrast = max(.22, peak)
        return tuple(.25 + .53 * value / contrast for value in values)

    first, second = sampled[:3], sampled[3:6]
    if max(first) - min(first) < .07 < max(second) - min(second):
        first, second = second, first
    return colour(first) + colour(second)


class GlassMotion:
    """Two slow currents and a beat-timed nudge, all in position."""

    def __init__(self):
        self.rhythm = SongRhythm(f'smoked-glass-{id(self)}')
        self.optics = Optics()
        self.drift = self.swell = 0.
        self.offset = (0., 0.)

    def advance(self, host, now, dt):
        # A confident grid gives 16- and 32-beat currents. Integrate their
        # phases so a new tempo or cover can never snap the glass into place.
        beats_per_second = self.rhythm.advance(host, now, dt) * (80 / 60)
        pulse, energy, bass, air, _, bend, _ = self.optics.advance(dt, self.rhythm)
        self.drift = (self.drift + math.tau * dt * (1 / 37 + beats_per_second / 16 + .022 * energy)) % math.tau
        self.swell = (self.swell + math.tau * dt * (1 / 53 + beats_per_second / 32 + .018 * air)) % math.tau
        length = .018 + .005 * energy
        depth = .014 + .006 * bass
        eddy = (.002 + .002 * air) * math.sin(self.swell - self.drift)
        impulse = (.003 + .003 * bass) * pulse
        # The accent nudges the glass along its existing path. Nothing in
        # this motion changes tint, opacity or illumination on the beat.
        self.offset = (length * math.sin(self.drift) + eddy + .48 * impulse * math.cos(self.drift),
                       depth * math.sin(self.swell + bend * math.sin(self.drift)) +
                       impulse * math.cos(self.swell))


class GlassPaint(VelvetPaint):
    """Keep the tinted photograph and the live GTK controls on separate layers."""

    def __init__(self, surface, widget, card=False):
        super().__init__(surface, widget, card)
        self.image = None if card else backdrop_source()
        self.plate = None
        self.viewport = self.viewport_key = self.requested = self.job = None
        if self.image is not None:
            self.plate = cairo_surface_from_pixbuf()(self.pointer(self.image.__gpointer__, None), 1, None)

    def close(self):
        if self.plate:
            self.c.cairo_surface_destroy(self.plate)
            self.plate = None
        if self.job is not None:
            self.job.cancel()
            self.job = None
        self.viewport = None
        super().close()

    def compose(self, values):
        owner = self.owner()
        glint = owner.glint if self.card else None
        if not self.card:
            # Retint the retained canvas only for perceptible colour changes.
            values = tuple(round(value * 128) / 128 for value in values)
        key = (values, glint)
        if self.values == key:
            return
        self.values = key
        c, cr = self.c, self.cr
        c.cairo_set_operator(cr, 0)
        c.cairo_paint(cr)
        c.cairo_set_operator(cr, 2)
        if self.card:
            self.pool(values[:3], .10, .93, .70, .75, .23)
            self.pool(values[3:], .94, .08, .72, .76, .19)
            if glint:
                position, strength = glint
                self.pool((1., .78, .48), position, .014, .31, .035, .66 * strength)
                self.pool((1., .66, .32), 1. - position, .986, .30, .040, .41 * strength)
        else:
            self.pool(values[:3], .43, .43, .70, .80, .41)
            self.pool(values[3:], .87, .27, .61, .69, .34)

    def stage_viewport(self, width, height, values):
        scale = min(self.widget.get_scale_factor(), math.sqrt(MAX_VIEWPORT_PIXELS / (width * height)))
        # Move the existing texture while the art worker coalesces new
        # palettes and resizes. GTK never filters or recolours it on a tick.
        self.requested = (math.ceil(width * scale), math.ceil(height * scale),
                          tuple(round(value * 128) / 128 for value in values))
        if self.job is not None or self.requested == self.viewport_key:
            return
        key = self.requested
        self.job = self.owner().appearance.pool.submit(build_glass_texture, self.image, *key)

        def complete(future):
            try:
                texture = future.result()
            except Exception:
                texture = None

            def apply():
                if self.closed:
                    return False
                self.job = None
                if key[:2] == self.requested[:2]:
                    if texture is not None:
                        self.viewport = texture
                    self.viewport_key = key
                self.widget.queue_draw()
                return False

            GLib.idle_add(apply, priority=GLib.PRIORITY_DEFAULT)

        self.job.add_done_callback(complete)

    def backdrop_snapshot(self):
        """Provide the entrance with the current tint, even if its GTK layers are hidden."""
        return self.viewport.pixbuf() if self.viewport is not None else self.image

    def draw(self, widget, context, data):
        if self.card:
            return super().draw(widget, context, data)
        owner = self.owner()
        if self.closed or owner is None or not owner.enabled or owner.suspended or owner.failed:
            return False
        width, height = self.widget.get_allocated_width(), self.widget.get_allocated_height()
        if min(width, height) < 2:
            return False
        c = self.c
        c.cairo_save(context)
        if self.plate:
            buffer_width, buffer_height = math.ceil(width * OVERSCAN), math.ceil(height * OVERSCAN)
            self.stage_viewport(buffer_width, buffer_height, owner.light.values)
            x, y = owner.motion.offset
            c.cairo_translate(context, (width - buffer_width) / 2 + width * x,
                              (height - buffer_height) / 2 + height * y)
            texture = self.viewport
            if texture is not None:
                c.cairo_scale(context, buffer_width / texture.width, buffer_height / texture.height)
                c.cairo_set_source_surface(context, texture.surface, 0., 0.)
            else:
                c.cairo_scale(context, buffer_width / self.image.get_width(), buffer_height / self.image.get_height())
                c.cairo_set_source_surface(context, self.plate, 0., 0.)
        else:
            self.compose(owner.light.values)
            c.cairo_scale(context, width / self.WIDTH, height / self.HEIGHT)
            c.cairo_set_source_surface(context, self.canvas, 0., 0.)
        c.cairo_pattern_set_filter(c.cairo_get_source(context), GOOD_FILTER)
        c.cairo_paint(context)
        c.cairo_restore(context)
        owner.draws += 1
        return False

    def pool(self, colour, x, y, radius_x, radius_y, strength):
        c, cr = self.c, self.cr
        c.cairo_save(cr)
        c.cairo_translate(cr, x * self.WIDTH, y * self.HEIGHT)
        c.cairo_scale(cr, radius_x * self.WIDTH, radius_y * self.HEIGHT)
        gradient = c.cairo_pattern_create_radial(0., 0., 0., 0., 0., 1.)
        for offset, emission in ((0., 1.), (.22, .90), (.49, .48), (.76, .13), (1., 0.)):
            c.cairo_pattern_add_color_stop_rgba(gradient, offset, *colour, strength * emission)
        c.cairo_set_source(cr, gradient)
        c.cairo_paint(cr)
        c.cairo_pattern_destroy(gradient)
        c.cairo_restore(cr)


@lru_cache(maxsize=1)
def cairo_surface_from_pixbuf():
    gdk = C.CDLL(find_library('gdk-3'))
    load = gdk.gdk_cairo_surface_create_from_pixbuf
    load.argtypes = [C.c_void_p, C.c_int, C.c_void_p]
    load.restype = C.c_void_p
    return load


class FrameRim:
    """A transparent, cached bevel over an already interactive GTK widget."""

    STYLES = {
        'desktop': (29, 10),
        'cover': (36, 16),
        'console': (31, 10),
        'pill': (30, 4),
    }

    def __init__(self, widget, material, owner):
        pool = owner.appearance.pool
        self.widget, self.material, self.pool = widget, material, pool
        self.cairo, self.gobject, self.pointer = bindings()
        self.widget_ptr = self.pointer(widget.__gpointer__, None)
        self.requested = self.ready = self.pending = self.surface = None
        self.cached_material = MaterialCache(widget, owner) if material != 'desktop' else None
        if self.cached_material:
            self.gobject.g_signal_handler_disconnect(self.widget_ptr, self.cached_material.handler)
            self.cached_material.handler = 0
        self.callback = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.c_void_p)(self.draw)
        self.handler = self.gobject.g_signal_connect_data(
            self.widget_ptr, b'draw', self.callback, None, None, int(self.cached_material is None))
        self.widget.queue_draw()

    def draw(self, _widget, context, _data):
        target = self.widget.get_child() if self.material == 'desktop' else self.widget
        origin = target.translate_coordinates(self.widget, 0, 0)
        if origin is None or not target.get_visible():
            return False
        width, height = target.get_allocated_width(), target.get_allocated_height()
        if min(width, height) < 10:
            return False
        cached = self.cached_material is not None
        if cached and not self.cached_material.draw(_widget, context, _data):
            return False
        scale = min(max(1, self.widget.get_scale_factor()), math.sqrt(2_000_000 / (width * height)))
        radius, depth = self.STYLES[self.material]
        if self.material == 'desktop' and width < 410:
            radius, depth = 22, 7
        elif self.material == 'cover' and width < 310:
            radius, depth = 27, 9
        elif self.material == 'pill':
            radius = height / 2
        # Coalesce interactive resize events while the worker is busy.
        self.requested = (max(1, round(width * scale)), max(1, round(height * scale)),
                          radius * scale, depth * scale, self.material)
        if self.requested != self.ready and self.pending is None:
            self.request()
        if self.surface is not None:
            self.cairo.cairo_save(context)
            self.cairo.cairo_translate(context, *origin)
            self.cairo.cairo_scale(context, width / self.ready[0], height / self.ready[1])
            self.cairo.cairo_set_source_surface(context, self.surface, 0., 0.)
            self.cairo.cairo_paint(context)
            self.cairo.cairo_restore(context)
        return cached

    def request(self):
        key = self.requested
        self.pending = self.pool.submit(rim, *key)

        def completed(future):
            try:
                image = future.result()
            except Exception:
                image = None

            def apply():
                if not self.handler:
                    return False
                self.pending = None
                if key == self.requested:
                    if self.surface is not None:
                        self.cairo.cairo_surface_destroy(self.surface)
                    self.surface = (cairo_surface_from_pixbuf()(self.pointer(image.__gpointer__, None), 1, None)
                                    if image is not None else None)
                    self.ready = key
                    self.widget.queue_draw()
                else:
                    self.request()
                return False

            GLib.idle_add(apply, priority=GLib.PRIORITY_DEFAULT)

        self.pending.add_done_callback(completed)

    def close(self):
        if self.pending is not None:
            self.pending.cancel()
            self.pending = None
        self.gobject.g_signal_handler_disconnect(self.widget_ptr, self.handler)
        self.handler = 0
        if self.cached_material:
            self.cached_material.close()
        if self.surface is not None:
            self.cairo.cairo_surface_destroy(self.surface)
            self.surface = None


class SmokedGlassSurface(VelvetSurface):
    painter_type = GlassPaint

    def __init__(self, appearance, window, overlay, stage=False):
        self.glint = None
        self.glint_tick = 0
        self.motion = GlassMotion() if stage else None
        self.pacer = FramePacer()
        self.paint_clock = self.paint_handler = self.paint_requested = None
        self.paint_cost = 0.
        self.minimized = False
        self.rim_targets = () if stage else ((overlay, 'desktop'),)
        self.rims = []
        self.buttons = []
        super().__init__(appearance, window, overlay, stage)
        if stage:
            self.signals.append((window, window.connect('window-state-event', self.window_state)))
        else:
            screen = window.get_screen()
            self.signals.append((screen, screen.connect('composited-changed', self.update_compositing)))
            self.signals.append((window, window.connect('unmap', lambda *_: self.stop_glint())))
            settings = window.get_settings()
            self.signals.append((settings, settings.connect('notify::gtk-enable-animations', self.motion_changed)))

    def update_compositing(self, *_):
        context = self.window.get_style_context()
        if self.enabled and not self.window.get_screen().is_composited():
            context.add_class('glass-opaque')
        else:
            context.remove_class('glass-opaque')

    def set_rim_targets(self, targets):
        for frame in self.rims:
            frame.close()
        self.rims = []
        self.rim_targets = targets
        if self.enabled:
            self.open_rims()

    def open_rims(self):
        self.rims = [FrameRim(widget, material, self) for widget, material in self.rim_targets]

    def attach_stage_background(self, background):
        # GTK keeps its base image for fallback and entrance, but skips its
        # paint when the opaque glass plate already covers the same area.
        _, gobject, pointer = bindings()
        self.background_draw = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.c_void_p)(
            self.skip_stage_background)
        handler = gobject.g_signal_connect_data(pointer(background.__gpointer__, None), b'draw',
                                                self.background_draw, None, None, 0)
        self.signals.append((background, handler))
        self.signals.append((background, background.connect('map', lambda *_: self.resume())))
        self.signals.append((background, background.connect('unmap', lambda *_: self.stop(settle=False))))
        self.background = background

    def skip_stage_background(self, *_):
        return bool(self.enabled and not self.failed and self.painter and self.painter.plate and self.area.get_mapped())

    def reveal_background(self):
        if self.enabled and not self.failed and self.painter and self.painter.plate:
            return self.painter.backdrop_snapshot()
        return self.background.get_pixbuf()

    def cache_controls(self, widget):
        if isinstance(widget, Gtk.Button) and any(widget.get_style_context().has_class(name)
                for name in ('stage-tab', 'stage-transport', 'stage-quiet')):
            self.buttons.append(MaterialCache(widget, self))
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                self.cache_controls(child)

    def set_enabled(self, enabled):
        if enabled and not self.rims:
            self.open_rims()
        if not enabled:
            for frame in self.rims:
                frame.close()
            self.rims = []
            for material in self.buttons:
                material.close()
            self.buttons = []
            self.stop_glint()
        super().set_enabled(enabled)
        if self.stage:
            if self.enabled and not self.buttons:
                self.cache_controls(self.overlay)
            self.area.set_visible(self.enabled and not self.suspended)
            self.resume()
        else:
            self.update_compositing()

    def resume(self):
        if not self.stage:
            super().resume()
            return
        if self.closed or not self.enabled or self.failed or self.suspended or self.minimized or not self.window.get_mapped():
            return
        if hasattr(self, 'background') and not self.background.get_mapped():
            return
        if not self.window.get_settings().get_property('gtk-enable-animations'):
            self.stop()
            self.widget.queue_draw()
        elif not self.tick:
            self.pacer.reset()
            self.paint_cost = 0.
            self.paint_clock = self.widget.get_frame_clock()
            self.paint_handler = self.paint_clock.connect('after-paint', self.measure_paint)
            self.tick = self.widget.add_tick_callback(self.advance)

    def measure_paint(self, _clock):
        if self.paint_requested is not None:
            cost = (GLib.get_monotonic_time() - self.paint_requested) / 1e6
            self.paint_cost += .12 * (cost - self.paint_cost)
            self.paint_requested = None

    def advance(self, widget, clock):
        if not self.stage:
            return super().advance(widget, clock)
        now = clock.get_frame_time() / 1e6
        dt = min(.12, max(0., now - self.last)) if self.last is not None else 0.
        self.last = now
        self.motion.advance(self.appearance.audio_host, time.monotonic(), dt)
        self.light.advance(dt)
        if self.pacer.due(now):
            # Leave headroom for input and asset jobs on slow software
            # compositors, without changing travel speed with repaint rate.
            if self.paint_cost > .014:
                self.pacer.deadline = now + min(.10, 1.65 * self.paint_cost)
            self.paint_requested = GLib.get_monotonic_time()
            widget.queue_draw()
        return True

    def stop(self, settle=True):
        super().stop(settle)
        if self.motion:
            self.motion.rhythm.release()
        if self.paint_handler:
            self.paint_clock.disconnect(self.paint_handler)
            self.paint_clock = self.paint_handler = None
        self.paint_requested = None

    def window_state(self, _window, event):
        self.minimized = bool(event.new_window_state & (Gdk.WindowState.ICONIFIED | Gdk.WindowState.WITHDRAWN))
        if self.minimized:
            self.stop(settle=False)
        else:
            self.resume()
        return False

    def set_suspended(self, suspended):
        self.suspended = bool(suspended)
        if self.area:
            self.area.set_visible(self.enabled and not self.suspended)
        if self.suspended:
            self.stop(settle=False)
        else:
            self.resume()

    def set_cover(self, picture, animate=True):
        if not self.enabled or self.closed:
            return
        motion = self.window.get_settings().get_property('gtk-enable-animations')
        if self.light.set(reflections(picture), animate and self.window.get_mapped() and not self.suspended and motion):
            self.widget.queue_draw()
            self.resume()

    def motion_changed(self, settings, _property):
        if not settings.get_property('gtk-enable-animations'):
            self.stop_glint()

    def drag_glint(self, forward):
        if not self.enabled or not self.window.get_mapped() or self.failed:
            return
        if not self.window.get_settings().get_property('gtk-enable-animations'):
            return
        self.stop_glint()
        start = None

        def frame(_widget, clock):
            nonlocal start
            now = clock.get_frame_time()
            start = now if start is None else start
            progress = min(1., (now - start) / 870_000.)
            position = ease(progress)
            if not forward:
                position = 1. - position
            self.glint = (position, math.sin(math.pi * progress)) if progress < 1. else None
            self.widget.queue_draw()
            if progress >= 1.:
                self.glint_tick = 0
                return False
            return True

        self.glint_tick = self.widget.add_tick_callback(frame)

    def stop_glint(self):
        if self.glint_tick:
            self.widget.remove_tick_callback(self.glint_tick)
            self.glint_tick = 0
        if self.glint:
            self.glint = None
            self.widget.queue_draw()
