"""Deep-space artwork with a lightweight foreground of drifting starlight."""
import math
import random
from functools import lru_cache
from pathlib import Path

import numpy as np
from gi.repository import GdkPixbuf, GLib
from PIL import Image, ImageOps

from cover_pause_paint import rounded
from profile_art import ProfileLightArt

ROOT = Path(__file__).resolve().parent
SKY = next((base / 'assets/cosmos.png' for base in (ROOT, ROOT.parent)
            if (base / 'assets/cosmos.png').is_file()), ROOT / 'assets/cosmos.png')

CSS = b'''
.cosmos-theme .card {
 background-color: #080b1c;
 background-image: linear-gradient(115deg,rgba(5,8,26,.54),rgba(9,9,29,.77)),url("SKY_URI");
 background-size: cover;
 background-position: center;
 box-shadow: inset 0 1px rgba(200,201,255,.32), inset 0 0 18px rgba(116,109,245,.13);
}
.cosmos-theme .stage-console, .cosmos-theme .stage-nav, .cosmos-theme .lamp-well,
.cosmos-theme .stage-overview-panel, .cosmos-theme .stage-artist-reading {
 background-color: rgba(8,10,30,.88);
 background-image: linear-gradient(130deg,rgba(126,149,239,.16),rgba(79,45,138,.09));
 box-shadow: inset 0 1px rgba(201,211,255,.24),inset 0 -1px rgba(163,141,255,.15);
}
.cosmos-theme .stage-art-shell, .cosmos-theme .cover-surface {
 background-color: #111329;
 box-shadow: inset 0 1px rgba(199,216,255,.52),0 0 36px rgba(115,98,231,.24);
}
.cosmos-theme .stage-track-title, .cosmos-theme .title, .cosmos-theme .stage-library-title,
.cosmos-theme .stage-artist-name, .cosmos-theme .stage-card-title {
 color: #f6f5ff; text-shadow: 0 2px 6px #050619;
}
.cosmos-theme .stage-brand, .cosmos-theme .stage-overline, .cosmos-theme .artist,
.cosmos-theme .stage-artist, .cosmos-theme .stage-album, .cosmos-theme .stage-time,
.cosmos-theme .time, .cosmos-theme .album, .cosmos-theme button.stage-tab {
 color: #cecffa; text-shadow: 0 1px 3px #030414;
}
.cosmos-theme button.stage-transport, .cosmos-theme button.control, .cosmos-theme button.mini-button,
.cosmos-theme button.stage-quiet, .cosmos-theme button.stage-tab:checked {
 background-image: linear-gradient(140deg,#343859,#15172e); color: #edeaff;
 box-shadow: inset 0 1px rgba(202,211,255,.28),0 3px 8px rgba(0,0,15,.36);
}
.cosmos-theme button.stage-transport.stage-play, .cosmos-theme button.play,
.cosmos-theme button.stage-accent, .cosmos-theme button.warm-button,
.cosmos-theme scale highlight, .cosmos-theme .progress progress {
 background-image: linear-gradient(125deg,#b1edff,#afabff 58%,#e0adfa);
 color: #11112a; box-shadow: inset 0 1px #effaff,0 0 16px rgba(131,126,255,.36);
}
.cosmos-theme scale slider { background-color: #d3d5ff; }
'''.replace(b'SKY_URI', SKY.as_uri().encode())


@lru_cache(maxsize=1)
def sky():
    with Image.open(SKY) as image:
        return image.convert('RGB')


def backdrop(width, height):
    image = ImageOps.fit(sky(), (width, height), Image.Resampling.LANCZOS)
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(image.tobytes()),
        GdkPixbuf.Colorspace.RGB, False, 8, width, height, width * 3)


class Nebula:
    """Animate luminous filaments from overlapping turbulent density fields."""
    def __init__(self, stage):
        self.width, self.height = (512, 288) if stage else (240, 180)
        shape = (self.height, self.width)
        y, x = np.mgrid[0:1:complex(self.height), 0:1:complex(self.width)].astype(np.float32)
        rng = np.random.default_rng(815)

        def turbulence():
            field = np.zeros(shape, dtype=np.float32)
            for frequency in (4, 8, 16, 32, 64, 128):
                noise = rng.standard_normal((frequency, frequency), dtype=np.float32)
                layer = Image.fromarray(noise).resize((self.width, self.height), Image.Resampling.BICUBIC)
                field += np.asarray(layer) * (4 / frequency) ** .82
            return field

        # A long, folded ribbon follows the arc of the sky on both sides.
        self.axis = y - .12 - 2.45 * np.maximum(.44 - x, 0) ** 2 - .19 * x ** 3
        self.axis += .044 * np.sin(12 * x) + .043 * turbulence()
        self.curl = .045 * turbulence()
        self.eddy = .045 * turbulence()
        self.wave = 11 * x + 3 * y + .4 * turbulence()
        self.density = np.clip(.76 + .21 * turbulence(), .1, 1)
        self.density *= np.minimum(1, abs(x - .5) * 4) * (1 if stage else .32)
        self.color = (.28 + .66*x, .45 - .14*x, 1 - .22*x)
        self.rgb = np.empty((*shape, 3), dtype=np.uint8)
        self.frame = None
        self.angle = None

    def render(self, angle):
        if angle == self.angle:
            return self.frame
        fold = self.axis + self.curl * math.cos(angle) + self.eddy * math.sin(angle)
        fold += .065 * np.sin(self.wave - angle)
        # Diffuse gas and a brighter, narrower ionised edge.
        intensity = 60 / (1 + (fold * 11) ** 2) + 84 / (1 + (fold * 58) ** 2)
        intensity *= self.density
        for index, tint in enumerate(self.color):
            np.multiply(tint, intensity, out=self.rgb[:, :, index], casting='unsafe')
        self.frame = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(self.rgb.tobytes()),
            GdkPixbuf.Colorspace.RGB, False, 8, self.width, self.height, self.width * 3)
        self.angle = angle
        return self.frame


class Starlight(ProfileLightArt):
    def __init__(self, overlay, stage):
        super().__init__('cosmos', continuous=True)
        self.stage = stage
        self.nebula = None
        self.connect('unmap', self.release_nebula)
        rng = random.Random(342)
        self.stars = [(rng.random(), rng.random(), rng.uniform(.45, 1.45),
                       rng.uniform(0, math.tau), rng.choice((2, 3, 4)))
                      for _ in range(90 if stage else 14)]
        self.set_no_show_all(True)
        self.set_has_window(False)
        overlay.add_overlay(self)
        overlay.set_overlay_pass_through(self, True)
        if stage:
            overlay.reorder_overlay(self, 1)

    def allocated(self, *_):
        # The stage and widget already supply the still photograph.
        pass

    def release_nebula(self, *_):
        self.nebula = None

    def set_suspended(self, suspended):
        self.set_exposed(not suspended)

    def advance_light(self, widget, clock):
        if self.last_frame is not None and clock.get_frame_time() - self.last_frame < 30000:
            return True
        now = clock.get_frame_time()
        if self.last_frame is not None:
            elapsed = min(.15, (now - self.last_frame) / 1_000_000)
            self.phase = (self.phase + elapsed / 16) % 1
        self.last_frame = now
        self.queue_draw()
        return True

    def paint(self, cr):
        c = self.c
        width, height = self.get_allocated_width(), self.get_allocated_height()
        angle = self.phase * math.tau
        c.cairo_save(cr)
        if self.stage:
            c.cairo_set_source_rgba(cr, .012, .018, .075, .32)
            c.cairo_paint(cr)
            for x, y, offset, rgb in ((.19,.28,0,(.23,.54,1)), (.82,.26,2,(.94,.37,.78))):
                cx = width * (x + .095 * math.sin(angle + offset))
                cy = height * (y + .08 * math.cos(angle + offset))
                radius = min(width, height) * .32
                glow = c.cairo_pattern_create_radial(cx, cy, 0, cx, cy, radius)
                c.cairo_pattern_add_color_stop_rgba(glow, 0, *rgb, .17 + .065 * math.sin(angle + offset))
                c.cairo_pattern_add_color_stop_rgba(glow, 1, *rgb, 0)
                c.cairo_set_source(cr, glow)
                c.cairo_rectangle(cr, cx-radius, cy-radius, radius*2, radius*2)
                c.cairo_fill(cr)
                c.cairo_pattern_destroy(glow)
        else:
            rounded(c, cr, 0, 0, width, height, 20)
            c.cairo_clip(cr)
        if self.light_tick:
            if self.nebula is None:
                self.nebula = Nebula(self.stage)
            c.cairo_save(cr)
            c.cairo_set_operator(cr, 12)  # CAIRO_OPERATOR_ADD, light emission
            self.paint_pixels(cr, self.nebula.render(angle), 0, 0, width, height)
            c.cairo_restore(cr)
        for u, v, size, phase, speed in self.stars:
            x = width * u + size * 9 * math.sin(angle + phase)
            y = height * v + size * 5 * math.cos(angle + phase)
            light = (.5 + .5 * math.sin(speed * angle + phase)) ** 2
            alpha = (.12 + .8 * light) if self.stage else .28 * light
            for radius, strength in ((size*3, .11), (size, 1)):
                c.cairo_set_source_rgba(cr, .77, .87, 1, alpha * strength)
                c.cairo_arc(cr, x, y, radius, 0, math.tau)
                c.cairo_fill(cr)
        c.cairo_restore(cr)
