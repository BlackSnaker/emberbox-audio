"""Cached optical bevels with a clear centre for live GTK content."""

from functools import lru_cache

import gi
import numpy as np

gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, GLib


# Reflected amber pools along the polished perimeter. Each tuple contains
# centre x/y, spread x/y, and strength in the panel's normalized coordinates.
_MATERIALS = {
    'desktop': (
        (.05, .16, .075, .38, 1.0), (.95, .91, .095, .14, 1.0),
        (.29, 0., .18, .24, .38), (.38, 1., .35, .29, .45),
        (.04, .72, .025, .24, .49),
    ),
    'console': (
        (.02, .10, .05, .70, 1.0), (.99, .90, .10, .63, .90),
        (.46, .01, .10, .55, .66), (.34, .96, .14, .58, .56),
    ),
    'cover': (
        (.025, .01, .10, .085, 1.0), (.97, .98, .075, .072, 1.0),
        (.01, .49, .038, .18, .83), (.99, .59, .033, .20, .71),
        (.41, .02, .21, .075, .61), (.97, .16, .06, .12, .48),
    ),
    'pill': (
        (.09, .92, .16, .20, .79), (.97, .91, .10, .19, .71),
        (.17, .15, .12, .28, .60),
    ),
}


def _over(rgb, alpha, color, amount):
    amount = np.clip(amount, 0., 1.)
    remaining = 1. - amount
    rgb *= remaining[..., None]
    rgb += amount[..., None] * np.asarray(color, dtype=np.float32)
    alpha *= remaining
    alpha += amount


def _strip(x0, y0, span, rows, width, height, radius, depth, material):
    x = np.arange(x0, x0 + span, dtype=np.float32)[None, :] + .5
    y = np.arange(y0, y0 + rows, dtype=np.float32)[:, None] + .5
    ax, ay = x - width / 2., y - height / 2.
    dx = np.abs(ax) - (width / 2. - radius)
    dy = np.abs(ay) - (height / 2. - radius)
    ox, oy = np.maximum(dx, 0.), np.maximum(dy, 0.)
    corner = np.hypot(ox, oy)
    distance = radius - corner - np.minimum(np.maximum(dx, dy), 0.)
    # Unit normal of the nearest curve, including straight segments.
    reference = np.maximum(corner, 1e-4)
    nx = np.sign(ax) * np.where(corner > 0., ox / reference, dx > dy)
    ny = np.sign(ay) * np.where(corner > 0., oy / reference, dy >= dx)
    top_light = np.maximum(0., -.64 * nx - .76 * ny)
    lower_light = np.maximum(0., .58 * nx + .81 * ny)
    reflection = np.abs(.73 * nx - .68 * ny)
    u, v = x / width, y / height
    dim = 1. - .32 * np.exp(-((u - .73) / .20)**2 - ((v - .31) / .37)**2)
    warm = np.zeros_like(distance)
    for cx, cy, sx, sy, strength in _MATERIALS[material]:
        warm += strength * np.exp(-((u - cx) / sx)**2 - ((v - cy) / sy)**2)
    warm = np.minimum(warm, 1.)
    silver = (.47 + .44 * top_light + .18 * lower_light) * dim

    rgb = np.zeros((*distance.shape, 3), dtype=np.float32)
    alpha = np.zeros(distance.shape, dtype=np.float32)

    def stripe(position, softness):
        # Keep the contour anti-aliased at native and HiDPI scale.
        return np.exp(-((distance - position * depth) /
                        max(.38, softness * depth))**2)

    # Refracted shadows behind the light separate the polished boundaries.
    _over(rgb, alpha, (15., 19., 20.), stripe(.43, .32) * (.49 + .19 * reflection))
    _over(rgb, alpha, (79., 87., 85.), stripe(.67, .28) * (.61 + .15 * top_light))
    _over(rgb, alpha, (38., 33., 26.), stripe(.92, .20) * .44)
    _over(rgb, alpha, (223., 239., 231.), stripe(.115, .072) * silver)
    _over(rgb, alpha, (154., 172., 167.), stripe(.29, .093) * .54 * silver)
    _over(rgb, alpha, (196., 216., 207.), stripe(.79, .077) * .52 * silver)
    _over(rgb, alpha, (197., 121., 52.), stripe(.54, .23) * warm * .69)
    _over(rgb, alpha, (255., 210., 146.), stripe(.35, .082) * warm * .80)
    _over(rgb, alpha, (230., 161., 84.), stripe(.81, .087) * warm * .81)
    _over(rgb, alpha, (255., 239., 197.), stripe(.157, .046) * warm**2 * .64)
    _over(rgb, alpha, (236., 237., 210.), stripe(1.02, .047) * (.28 + .24 * warm))

    # Crop the outside and fade the very last edge smoothly into the clear face.
    mask = np.clip(distance + .45, 0., 1.) * np.clip((depth * 1.22 - distance) / max(1., depth * .13), 0., 1.)
    rgba = np.empty((*distance.shape, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(rgb / np.maximum(alpha[..., None], 1e-6) + .5, 0, 255)
    rgba[..., 3] = np.clip(alpha * mask * 255. + .5, 0, 255)
    return rgba


@lru_cache(maxsize=10)
def rim(width, height, radius, depth, material):
    """Return a straight RGBA rim pixbuf at the supplied physical pixel size."""
    if material not in _MATERIALS:
        raise ValueError(f'Unknown glass material: {material!r}')
    if min(width, height) < 1:
        raise ValueError('The glass rim requires a non-empty allocation')
    radius = max(0., min(float(radius), width * .5, height * .5))
    depth = min(max(.8, float(depth)), min(width, height) * .23)
    band = min((min(width, height) + 1) // 2, int(max(radius, depth * 1.22) + 2.))
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    for x, y, w, h in (
        (0, 0, width, band), (0, height - band, width, band),
        (0, band, band, height - 2 * band), (width - band, band, band, height - 2 * band),
    ):
        if w > 0 and h > 0:
            rgba[y:y + h, x:x + w] = _strip(x, y, w, h, width, height, radius, depth, material)
    data = GLib.Bytes.new(rgba.tobytes())
    return GdkPixbuf.Pixbuf.new_from_bytes(data, GdkPixbuf.Colorspace.RGB, True, 8, width, height, width * 4)
