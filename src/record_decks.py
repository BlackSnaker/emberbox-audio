"""Projected cabinet geometry for the three hand-drawn Ember turntables."""
from dataclasses import dataclass
import math

from cover_pause_paint import gradient, rounded


@dataclass(frozen=True)
class DeckGeometry:
    tilt: float
    pivot: tuple[float, float]
    rest: tuple[float, float]
    lead: tuple[float, float]
    controls: tuple[float, float, float, float] | None = None


# A common spindle lets the same cue trajectory work in every cabinet. Each
# tonearm still has its own pivot and the needle follows that deck's grooves.
DECKS = {
    'studio': DeckGeometry(.55, (576, 128), (609, 188), (526, 184), (333, 215, 635, 244)),
    'portable': DeckGeometry(.48, (552, 124), (593, 168), (523, 184), (339, 220, 633, 249)),
    'retro': DeckGeometry(.52, (573, 125), (614, 188), (528, 182), (326, 215, 645, 244)),
}
DECK_IDS = ('classic', *DECKS)

# These mounts follow the projected GLB hardware. Each actionable area includes
# a small picking margin around the visible part.
NATIVE_MOUNTS = {
    'studio': {
        'transport': (613, 155, 635, 169),
        'mute': (613, 169, 635, 181),
        'volume': (612, 181, 636, 199),
        'meter': (380, 224, 440, 236),
    },
    'portable': {
        'transport': (518, 128, 534, 141),
        'mute': (518, 143, 534, 155),
        'volume': (541, 141, 573, 155),
        'meter': (544, 129, 571, 138),
    },
    'retro': {
        'transport': (546, 188, 564, 204),
        'mute': (568, 146, 587, 174),
        'volume': (568, 174, 604, 204),
        'meter': (418, 213, 510, 221),
    },
}

# Factory fader caps are baked as their own transparent layer.
PHILIPS_CAPS = ((571, 189, 585, 205), (590, 189, 604, 205), (571, 161, 585, 178))


def fill(c, cr, color):
    c.cairo_set_source_rgba(cr, *color)
    c.cairo_fill(cr)


def outline(c, cr, color, width=1):
    c.cairo_set_source_rgba(cr, *color)
    c.cairo_set_line_width(cr, width)
    c.cairo_stroke(cr)


def wash(c, cr, x0, y0, x1, y1, stops):
    pattern = gradient(c, x0, y0, x1, y1, stops)
    c.cairo_set_source(cr, pattern)
    c.cairo_fill(cr)
    c.cairo_pattern_destroy(pattern)


def oval(c, cr, x, y, rx, ry):
    c.cairo_new_path(cr)
    c.cairo_save(cr)
    c.cairo_translate(cr, x, y)
    c.cairo_scale(cr, rx, ry)
    c.cairo_arc(cr, 0, 0, 1, 0, math.tau)
    c.cairo_restore(cr)


def lines(c, cr, points):
    c.cairo_new_path(cr)
    c.cairo_move_to(cr, *points[0])
    for point in points[1:]:
        c.cairo_line_to(cr, *point)


def slab(c, cr, x, y, w, h, r, upper, lower, edge=None):
    rounded(c, cr, x, y, w, h, r)
    wash(c, cr, x, y, x+w*.21, y+h, ((0, *upper, 1), (1, *lower, 1)))
    if edge:
        rounded(c, cr, x+.5, y+.5, w-1, h-1, r)
        outline(c, cr, edge, .8)


def lamp(c, cr, x, y, radius=2.3):
    oval(c, cr, x, y, radius+3, radius+3)
    fill(c, cr, (.98, .57, .17, .14))
    oval(c, cr, x, y, radius, radius)
    fill(c, cr, (1, .77, .39, .96))


def screw(c, cr, x, y):
    oval(c, cr, x, y, 3.2, 3.2)
    wash(c, cr, x-2, y-2, x+2, y+2, ((0, .74, .65, .49, 1), (1, .17, .16, .15, 1)))
    lines(c, cr, ((x-1.6, y+1.2), (x+1.5, y-1.2)))
    outline(c, cr, (.06, .05, .04, .85), .6)


def control_well(c, cr, bounds, trim):
    x, y, right, bottom = bounds
    slab(c, cr, x-4, y-3, right-x+8, bottom-y+6, 8,
         (.145, .132, .109), (.029, .028, .025), trim)
    rounded(c, cr, x-1, y, right-x+2, bottom-y, 6)
    outline(c, cr, (.03, .025, .02, .86), 1.15)


def cabinet_meter(c, cr, bounds, levels, portable=False):
    x, y, right, bottom = bounds
    span = (right-x)/len(levels)
    height = bottom-y-2
    width = min(span*.44, 3.1)
    for index, level in enumerate(levels):
        cx = x+(index+.5)*span
        rounded(c, cr, cx-width*.7, y+.5, width*1.4, height+1, width*.6)
        fill(c, cr, (.64, .48, .29, .41 if portable else .36))
        rounded(c, cr, cx-width/2, y+1, width, height, width*.46)
        wash(c, cr, cx, y, cx, bottom,
             ((0, .072, .037, .017, .96), (.55, .135, .068, .025, .96),
              (1, .23, .115, .041, .96)))
        if level > .015:
            length = min(height-.5, .4+(height-1)*level)
            oval(c, cr, cx, bottom-1-length*.5, width*1.7, length*.65)
            fill(c, cr, (.99, .42, .075, .19*level))
            rounded(c, cr, cx-width*.20, bottom-1-length, width*.4, length, width*.2)
            fill(c, cr, (1, .63+.25*level, .21+.2*level, .47+.52*level))


def pilot_light(c, cr, x, y, active, radius=1.1):
    oval(c, cr, x, y, radius+1.6, radius*.86+1)
    fill(c, cr, (.064, .045, .026, .65))
    if active:
        oval(c, cr, x, y, radius+2.7, radius+1.1)
        fill(c, cr, (.99, .47, .09, .18))
    oval(c, cr, x, y, radius, radius*.78)
    fill(c, cr, (1, .67, .24, .96) if active else (.42, .29, .16, .64))


def studio_hardware(c, cr, volume, playing, muted):
    # A thin pointer on the original black rotary cap and two pilot lamps on
    # the existing dark top plate.
    theta = math.radians(135+270*volume)
    x, y = 623.8, 182.3
    vector = math.cos(theta), math.sin(theta)*.49
    points = tuple((x+vector[0]*r, y+vector[1]*r) for r in (3.4, 6.5))
    lines(c, cr, points)
    outline(c, cr, (.14, .105, .078, .93), 1.5)
    lines(c, cr, points)
    outline(c, cr, (.86, .78, .65, .88), .72)
    pilot_light(c, cr, 636, 162.8, playing, .86)
    pilot_light(c, cr, 635.5, 173.3, muted, .78)


def portable_hardware(c, cr, volume, playing, muted):
    # Controls share the top plate's horizontal axis and dark moulded trim.
    slab(c, cr, 542, 145, 30, 6.1, 1.7,
         (.23, .137, .082), (.42, .263, .141), (.53, .32, .16, .72))
    slab(c, cr, 544, 146.6, 26, 2.8, 1.1,
         (.055, .037, .027), (.18, .124, .083))
    x = 567-20*volume
    slab(c, cr, x-2.1, 145.7, 4.2, 4.6, .75,
         (.81, .64, .43), (.29, .213, .15), (.38, .25, .15, .95))
    pilot_light(c, cr, 534.5, 134, playing, .8)
    slab(c, cr, 521.3, 144.3, 10.1, 5.2, 1,
         (.12, .086, .06), (.28, .18, .104), (.62, .43, .23, .49))
    x = 522.2 if muted else 526.7
    slab(c, cr, x, 144.9, 3.65, 3.8, .65,
         (.71, .35, .20) if muted else (.65, .57, .41), (.27, .16, .09))


def feet(c, cr, positions, color):
    for x, y, width in positions:
        slab(c, cr, x, y, width, 10, 3, color, (.023, .02, .018))


def suitcase(deck, cr):
    c = deck.c
    teal_top, teal_low = (.43, .64, .58), (.12, .26, .24)
    brass = (.84, .70, .44, .54)
    deck.contact_shadow(cr, 484, 248, 187, 19, .82)
    feet(c, cr, ((323, 244, 30), (606, 244, 30)), teal_low)
    slab(c, cr, 306, 113, 352, 137, 24, teal_top, teal_low, brass)
    slab(c, cr, 306, 108, 352, 112, 23, (.48, .67, .59), (.13, .31, .28), brass)
    slab(c, cr, 311, 112, 342, 103, 19, (.19, .24, .21), (.06, .083, .071), (.73, .86, .71, .35))
    for x in (350, 601):
        slab(c, cr, x, 114, 18, 5, 2, (.67, .56, .39), (.11, .13, .11))
    lines(c, cr, ((325, 215), (632, 215)))
    outline(c, cr, (.69, .86, .74, .58), .85)
    deck.make_platter(cr, deck.record_tilt)
    control_well(c, cr, DECKS['studio'].controls, brass)
    for x, y in ((329, 125), (635, 125), (635, 199)):
        screw(c, cr, x, y)
    lamp(c, cr, 640, 205)


def portable(deck, cr):
    c = deck.c
    gold_top, gold_low = (.95, .63, .18), (.32, .16, .065)
    trim = (.96, .72, .35, .63)
    deck.contact_shadow(cr, 482, 249, 167, 17, .75)
    feet(c, cr, ((335, 245, 24), (611, 245, 24)), gold_low)
    # The record overhangs its compact body. The separate low cradle carries
    # Ember's valves, mute toggle and dial without crowding the record.
    slab(c, cr, 321, 211, 329, 42, 15, (.37, .25, .13), (.10, .061, .031), trim)
    control_well(c, cr, DECKS['portable'].controls, trim)
    slab(c, cr, 540, 96, 93, 110, 17, gold_top, gold_low, trim)
    slab(c, cr, 547, 103, 78, 93, 13, (.28, .23, .15), (.092, .074, .054))
    for y in range(109, 145, 5):
        lines(c, cr, ((569, y), (614, y)))
        outline(c, cr, (.04, .033, .023, .85), 1.3)
    for x in (551, 620):
        screw(c, cr, x, 106)
    lamp(c, cr, 617, 182)
    # A small central hub is the only support visible under the vinyl.
    oval(c, cr, 460, 162, 34, 17)
    wash(c, cr, 428, 157, 491, 166, ((0, *gold_top, 1), (1, *gold_low, 1)))


def portable_clamp(deck, cr):
    c = deck.c
    c.cairo_save(cr)
    c.cairo_translate(cr, 459, 157)
    c.cairo_rotate(cr, -.38)
    slab(c, cr, -17, -11, 146, 27, 13, (.68, .36, .12), (.25, .10, .038), (.95, .67, .26, .55))
    slab(c, cr, -16, -14, 146, 25, 12, (.99, .75, .29), (.57, .27, .074), (.99, .82, .48, .71))
    slab(c, cr, 8, -11, 116, 18, 8, (.28, .27, .22), (.077, .081, .077), (.88, .73, .42, .53))
    lines(c, cr, ((18, -8), (103, -8)))
    outline(c, cr, (.94, .88, .69, .39), .85)
    lamp(c, cr, 113, -1.6, 1.7)
    c.cairo_restore(cr)


def retro(deck, cr):
    c = deck.c
    copper, rust = (.79, .37, .20), (.29, .094, .066)
    trim = (.93, .66, .39, .58)
    deck.contact_shadow(cr, 479, 249, 190, 19, .80)
    feet(c, cr, ((321, 244, 35), (610, 244, 34)), rust)
    # The two lacquered speakers sit behind the record console.
    for x in (302, 563):
        slab(c, cr, x, 42, 101, 99, 11, copper, rust, trim)
        slab(c, cr, x+8, 49, 85, 79, 6, (.32, .12, .089), (.12, .067, .055), (.79, .42, .23, .69))
        for row in range(10):
            for col in range(12):
                px, py = x+14+col*6.5, 56+row*6.7
                oval(c, cr, px, py+.42, 1.8, 1.9)
                fill(c, cr, (.81, .39, .22, .47))
                oval(c, cr, px, py, 1.54, 1.58)
                fill(c, cr, (.084, .054, .043, 1))
    slab(c, cr, 297, 113, 367, 137, 22, copper, rust, trim)
    slab(c, cr, 297, 108, 367, 113, 19, (.35, .31, .27), (.082, .075, .071), trim)
    slab(c, cr, 303, 114, 355, 101, 15, (.19, .172, .156), (.09, .084, .077))
    lines(c, cr, ((310, 216), (654, 216)))
    outline(c, cr, (.83, .77, .59, .77), 1.2)
    deck.make_platter(cr, deck.record_tilt)
    control_well(c, cr, DECKS['retro'].controls, trim)
    for x in (318, 645):
        screw(c, cr, x, 124)
    lamp(c, cr, 646, 203)


PAINTERS = {'studio': suitcase, 'portable': portable, 'retro': retro}
