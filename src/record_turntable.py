"""Cairo artwork for cueing an album on the Ember turntable."""
import ctypes as C
from functools import lru_cache
import json
import math
from pathlib import Path

from gi.repository import GdkPixbuf, GLib

from cover_pause_paint import ease, rounded
from record_decks import (
    DECKS, DECK_IDS, NATIVE_MOUNTS, PAINTERS, PHILIPS_CAPS, DeckGeometry, cabinet_meter,
    fill, lines, outline, oval, pilot_light, portable_clamp, portable_hardware, studio_hardware, wash,
)
from room_atmospheres import DEFAULT_ROOM, ROOMS, room_asset


SCENE_WIDTH, SCENE_HEIGHT = 720, 268
STAGE_DENSITY = 2
ROOM_LIFT = 21
DISC_SIZE = 352
LABEL_SIZE = 224
SLEEVE_SIZE = 352
PLATTER_X, PLATTER_Y, DISC_RADIUS = 460, 160, 80
LABEL_RADIUS = DISC_RADIUS*.337
RECORD_TILT, DRAWN_TILT = .454, .64
MODEL_PLATTER = (411.840,323.223)
MODEL_SCALE = 82/306.800
MODEL_PIVOT = (811.048,210.523)
MODEL_REST = (710.208,418.477)
MODEL_STYLUS = (582,432.2)
RUNOUT_RADIUS = LABEL_RADIUS+6
MODEL_FEET_X = (156,884)
MODEL_FEET_Y = (397.25,672.98)
CAIRO_BILINEAR = 4
AMBER = (.99, .73, .38)
PORTABLE_SPINDLE = (495, 117)
PORTABLE_ROLL = math.pi/2
PORTABLE_ARM_AREA = (428, 145, 567, 245)
DECK_CONTACTS = {'studio': (510, 250, 158, 16), 'portable': (496, 238, 37, 8),
                 'retro': (507, 231, 125, 13)}


def asset_path(filename):
    module = Path(__file__).resolve().parent
    for directory in (module/'assets',module.parent/'assets'):
        path = directory/filename
        if path.is_file():
            return path
    return None


@lru_cache(maxsize=len(ROOMS))
def available_room(room_id):
    for filename in (room_asset(room_id), room_asset(DEFAULT_ROOM)):
        if asset_path(filename):
            return filename
    return None


@lru_cache(maxsize=10)
def render_asset(filename='record-deck.png'):
    path = asset_path(filename)
    if path:
        try:
            return GdkPixbuf.Pixbuf.new_from_file(str(path))
        except GLib.Error:
            pass
    return None


@lru_cache(maxsize=3)
def imported_deck(deck_id):
    """Use a baked cabinet only with its matching projected coordinates."""
    picture = render_asset(f'record-deck-{deck_id}.png')
    layout_path = asset_path(f'record-deck-{deck_id}.json')
    expected_size = SCENE_WIDTH*STAGE_DENSITY, SCENE_HEIGHT*STAGE_DENSITY
    if not picture or not layout_path or (picture.get_width(),picture.get_height()) != expected_size:
        return None
    try:
        layout = json.loads(layout_path.read_text())
        tilt = layout['tilt']
        pivot,rest,lead = (tuple(layout[key]) for key in ('pivot','rest','lead'))
        if (any(len(point) != 2 for point in (pivot,rest,lead)) or not .1 < tilt < 1
                or not all(math.isfinite(value) for value in (*pivot,*rest,*lead))):
            return None
        if any(not (270 <= x <= SCENE_WIDTH and 0 <= y <= SCENE_HEIGHT) for x,y in (pivot,rest,lead)):
            return None
        if (math.hypot(pivot[0]-lead[0],pivot[1]-lead[1]) < 8 or
                math.hypot(pivot[0]-PLATTER_X,pivot[1]-PLATTER_Y) < 8):
            return None
        if deck_id == 'retro':
            handles = render_asset('record-deck-retro-handles.png')
            if not handles or (handles.get_width(),handles.get_height()) != expected_size:
                return None
        return picture,DeckGeometry(tilt,pivot,rest,lead)
    except (OSError,ValueError,TypeError,KeyError):
        return None


@lru_cache(maxsize=1)
def arm_asset():
    picture = render_asset('record-deck-arm.png')
    path = asset_path('record-deck-arm.json')
    if picture and path:
        try:
            layout = json.loads(path.read_text())
            width,height,columns,count = (layout[key] for key in ('width','height','columns','count'))
            if (all(type(value) is int and value>0 for value in (width,height,columns,count)) and
                    all(math.isfinite(layout[key]) for key in ('x','y','density')) and layout['density']>0 and
                    width*columns==picture.get_width() and height*math.ceil(count/columns)==picture.get_height()):
                return picture,layout
        except (OSError, ValueError, TypeError, KeyError):
            pass
    return None


def model_point(point):
    return (PLATTER_X+(point[0]-MODEL_PLATTER[0])*MODEL_SCALE,
            PLATTER_Y+(point[1]-MODEL_PLATTER[1])*MODEL_SCALE)


def groove_rotation(pivot, stylus, tilt, fraction):
    """Map elapsed album time to a spiral radius, then solve the bearing angle."""
    if fraction <= 0:
        return 0.
    arm_x,arm_y = stylus[0]-pivot[0],(stylus[1]-pivot[1])/tilt
    center_x,center_y = PLATTER_X-pivot[0],(PLATTER_Y-pivot[1])/tilt
    arm_length = math.hypot(arm_x,arm_y)
    bearing_distance = math.hypot(center_x,center_y)
    outer = math.hypot(arm_x-center_x,arm_y-center_y)
    radius = outer+(RUNOUT_RADIUS-outer)*min(1.,fraction)
    bearing_angle = math.atan2(center_y,center_x)
    lead_angle = math.remainder(math.atan2(arm_y,arm_x)-bearing_angle,math.tau)
    cosine = (arm_length**2+bearing_distance**2-radius**2)/(2*arm_length*bearing_distance)
    return math.copysign(math.acos(max(-1.,min(1.,cosine))),lead_angle)-lead_angle


class TurntablePaint:
    """Retain the sleeve, print and mechanical surfaces across frame ticks."""

    def __init__(self, canvas):
        self.c, self.gdk, self.pointer = canvas.c, canvas.gdk, canvas.pointer
        self.deck_id = 'classic'
        self.room_id = DEFAULT_ROOM
        self.art = None
        self.sleeve = self.label = self.stage = self.disc = None
        self.arm = None
        self.arm_layout = None
        self.room = self.room_frame = None
        self.room_image_size = self.room_size = None
        self.preview = None
        self.philips_caps = ()
        self.portable_shell = None
        for name in ('cairo_push_group','cairo_pop_group_to_source'):
            function = getattr(self.c,name)
            function.argtypes = [C.c_void_p]
            function.restype = None

    def clear(self):
        self.art = None
        for surface in (self.sleeve,self.label,self.stage,self.disc,self.arm,self.room,self.room_frame,
                        self.preview,self.portable_shell,*self.philips_caps):
            if surface:
                self.c.cairo_surface_destroy(surface)
        self.sleeve = self.label = self.stage = self.disc = None
        self.arm = self.arm_layout = None
        self.room = self.room_frame = None
        self.room_image_size = self.room_size = None
        self.preview = None
        self.philips_caps = ()
        self.portable_shell = None

    def set_deck(self, deck_id):
        if deck_id not in DECK_IDS or deck_id == self.deck_id:
            return False
        self.deck_id = deck_id
        for part in ('stage', 'preview'):
            if surface := getattr(self, part):
                self.c.cairo_surface_destroy(surface)
                setattr(self, part, None)
        return True

    def set_room(self, room_id):
        if room_id not in ROOMS or room_id == self.room_id:
            return False
        had_stage = bool(self.stage)
        self.room_id = room_id
        for part in ('room', 'room_frame', 'stage'):
            if surface := getattr(self, part):
                self.c.cairo_surface_destroy(surface)
                setattr(self, part, None)
        self.room_image_size = self.room_size = None
        if had_stage:
            self.prepare_stage()
        return True

    def bake(self, width, height, painter):
        c = self.c
        surface = c.cairo_image_surface_create(0, width, height)
        cr = c.cairo_create(surface)
        try:
            painter(cr)
        finally:
            c.cairo_destroy(cr)
        return surface

    def set_art(self, pixbuf):
        if not self.sleeve or self.art is not pixbuf:
            for surface in (self.sleeve, self.label):
                if surface:
                    self.c.cairo_surface_destroy(surface)
            self.art = pixbuf
            self.sleeve = self.bake(SLEEVE_SIZE, SLEEVE_SIZE, self.make_sleeve)
            self.label = self.bake(LABEL_SIZE, LABEL_SIZE, self.make_label)
        self.prepare_stage()

    def prepare_stage(self):
        if not self.stage:
            if not self.room:
                room = render_asset(room_asset(self.room_id)) or render_asset(room_asset(DEFAULT_ROOM))
                if room:
                    self.room_image_size = room.get_width(),room.get_height()
                    self.room = self.bake(*self.room_image_size,lambda cr:self.pixbuf(cr,room))
            def stage_at_density(cr):
                self.c.cairo_scale(cr,STAGE_DENSITY,STAGE_DENSITY)
                self.make_stage(cr)
            self.stage = self.bake(SCENE_WIDTH*STAGE_DENSITY, SCENE_HEIGHT*STAGE_DENSITY, stage_at_density)
        self.prepare_record_parts()

    def prepare_record_parts(self):
        if not self.label:
            self.label = self.bake(LABEL_SIZE, LABEL_SIZE, self.make_label)
        if not self.disc:
            self.disc = self.bake(DISC_SIZE, DISC_SIZE, self.make_disc)
        if self.deck_id == 'classic' and not self.arm:
            if frames := arm_asset():
                picture,self.arm_layout = frames
                self.arm = self.bake(picture.get_width(),picture.get_height(),
                                     lambda cr:self.pixbuf(cr,picture))

    def pixbuf(self, cr, picture):
        self.gdk.gdk_cairo_set_source_pixbuf(cr,self.pointer(picture.__gpointer__,None),0,0)
        self.c.cairo_pattern_set_filter(self.c.cairo_get_source(cr),CAIRO_BILINEAR)
        self.c.cairo_paint(cr)

    def artwork(self, cr, size, crop=False):
        if not self.art:
            return
        c = self.c
        width, height = self.art.get_width(), self.art.get_height()
        scale = size/(min(width, height) if crop else max(width, height))
        c.cairo_save(cr)
        c.cairo_translate(cr, (size-width*scale)/2, (size-height*scale)/2)
        c.cairo_scale(cr, scale, scale)
        self.pixbuf(cr,self.art)
        c.cairo_restore(cr)

    def make_sleeve(self, cr):
        c = self.c
        s = SLEEVE_SIZE
        rounded(c, cr, 1, 1, s-2, s-2, 5)
        wash(c, cr, 0, 0, s, s, ((0, .41, .26, .16, 1), (.55, .13, .08, .06, 1),
                                (1, .25, .16, .11, 1)))
        rounded(c, cr, 4, 4, s-8, s-8, 3)
        c.cairo_save(cr)
        c.cairo_clip(cr)
        self.artwork(cr, s)
        if not self.art:
            for radius in (62, 80, 124, 146):
                oval(c, cr, s*.5, s*.5, radius, radius)
                outline(c, cr, (*AMBER, .24), 2)
            oval(c, cr, s*.5, s*.5, 27, 27)
            fill(c, cr, (*AMBER, .36))
        c.cairo_restore(cr)
        rounded(c, cr, 1.7, 1.7, s-3.4, s-3.4, 4)
        outline(c, cr, (*AMBER, .65), 1.7)
        lines(c, cr, ((9, 3), (s-9, 3)))
        outline(c, cr, (.99, .96, .87, .44), 1.2)

    def make_label(self, cr):
        c = self.c
        s = LABEL_SIZE
        center = s/2
        oval(c, cr, center, center, center-2, center-2)
        c.cairo_save(cr)
        c.cairo_clip(cr)
        c.cairo_rectangle(cr, 0, 0, s, s)
        wash(c, cr, 0, 0, s, s, ((0, .59, .35, .17, 1), (1, .23, .12, .085, 1)))
        self.artwork(cr, s, crop=True)
        c.cairo_restore(cr)
        oval(c, cr, center, center, center-4, center-4)
        outline(c, cr, (*AMBER, .64), 2.2)
        oval(c, cr, center, center, 6, 6)
        c.cairo_set_operator(cr, 0)
        c.cairo_fill(cr)
        c.cairo_set_operator(cr, 2)

    def make_disc(self, cr):
        c = self.c
        center = DISC_SIZE/2
        for radius, color in ((center-1, (.025, .018, .014, 1)),
                              (center-2, (.27, .19, .13, 1)),
                              (center-4, (.05, .043, .038, 1))):
            oval(c, cr, center, center, radius, radius)
            fill(c, cr, color)
        oval(c, cr, center, center, center-5, center-5)
        wash(c, cr, center-148, center-127, center+157, center+124, (
            (0, .025, .022, .021, 1), (.35, .045, .04, .036, 1),
            (.48, .16, .131, .098, 1), (.55, .037, .033, .030, 1),
            (.72, .048, .044, .038, 1), (.84, .145, .113, .078, 1),
            (1, .036, .033, .030, 1)))
        for index, radius in enumerate(range(65, 173, 2)):
            oval(c, cr, center, center, radius, radius)
            outline(c, cr, (.90, .74, .56, .22 if index % 8 == 0 else .085),
                    1.35 if index % 8 == 0 else .7)
        oval(c, cr, center, center, 60, 60)
        fill(c, cr, (.025, .021, .020, 1))

    def make_stage(self, cr, backdrop=True):
        c = self.c
        if backdrop and not self.room:
            glow = c.cairo_pattern_create_radial(382, 128, 20, 382, 128, 326)
            for stop in ((0, .51, .29, .14, .66), (.43, .32, .17, .095, .35),
                         (.78, .18, .10, .06, .14), (1, .12, .07, .034, 0)):
                c.cairo_pattern_add_color_stop_rgba(glow,*stop)
            c.cairo_rectangle(cr, 0, 0, SCENE_WIDTH, SCENE_HEIGHT)
            c.cairo_set_source(cr, glow)
            c.cairo_fill(cr)
            c.cairo_pattern_destroy(glow)

        lift = self.lift if backdrop else 0
        if backdrop:
            c.cairo_save(cr)
            c.cairo_translate(cr,0,-lift)
            self.contact_shadow(cr,150,229,104,11,.60)
            self.contact_shadow(cr,148,229,76,4,.54)
            c.cairo_restore(cr)
        if painter := PAINTERS.get(self.deck_id):
            c.cairo_save(cr)
            c.cairo_translate(cr,0,-lift)
            if model := imported_deck(self.deck_id):
                picture,_geometry = model
                self.contact_shadow(cr,*DECK_CONTACTS[self.deck_id],.78)
                c.cairo_save(cr)
                self.orient_deck(cr)
                c.cairo_scale(cr,1/STAGE_DENSITY,1/STAGE_DENSITY)
                self.pixbuf(cr,picture)
                c.cairo_restore(cr)
            else:
                painter(self,cr)
            c.cairo_restore(cr)
            return
        asset = render_asset()
        if asset:
            c.cairo_save(cr)
            c.cairo_translate(cr,0,-lift)
            x,y = model_point((sum(MODEL_FEET_X)/2,sum(MODEL_FEET_Y)/2+25))
            self.contact_shadow(cr,x,y,146,47,.64)
            for foot_x in MODEL_FEET_X:
                for foot_y in MODEL_FEET_Y:
                    x,y = model_point((foot_x,foot_y))
                    self.contact_shadow(cr,x-1,y+1,16,6,.74)
            c.cairo_translate(cr,*model_point((0,0)))
            c.cairo_scale(cr,MODEL_SCALE,MODEL_SCALE)
            self.pixbuf(cr,asset)
            c.cairo_restore(cr)
            return
        # The drawn fallback shares the same warm cabinet lighting.
        for y, rx, ry, alpha in ((235, 211, 28, .16), (241, 190, 18, .25),
                                 (244, 174, 12, .36)):
            oval(c, cr, 472, y, rx, ry)
            fill(c, cr, (.025, .014, .010, alpha))
        for x, y, width in ((345, 238, 31), (602, 238, 30)):
            rounded(c, cr, x, y, width, 12, 4)
            wash(c, cr, x, y, x, y+12, ((0, .13, .09, .067, 1), (1, .021, .014, .012, 1)))

        rounded(c, cr, 312, 82, 345, 164, 22)
        wash(c, cr, 365, 155, 580, 249, ((0, .28, .14, .079, 1), (.55, .13, .071, .044, 1),
                                        (.84, .088, .047, .03, 1), (1, .19, .105, .058, 1)))
        c.cairo_save(cr)
        rounded(c, cr, 312, 82, 345, 164, 22)
        c.cairo_clip(cr)
        for index in range(12):
            y = 229+index*1.35
            lines(c, cr, ((314, y), (424, y-.6), (529, y+.4), (656, y-.4)))
            outline(c, cr, (.97, .62, .31, .10 if index % 3 == 0 else .042), .65)
        c.cairo_restore(cr)
        rounded(c, cr, 312, 78, 345, 151, 22)
        wash(c, cr, 345, 73, 542, 232, ((0, .52, .37, .24, 1), (.25, .20, .145, .11, 1),
                                       (.62, .105, .080, .066, 1), (1, .25, .18, .12, 1)))
        rounded(c, cr, 316, 82, 337, 142, 19)
        wash(c, cr, 345, 77, 619, 231, ((0, .232, .17, .13, 1), (.46, .12, .097, .083, 1),
                                       (.76, .100, .083, .069, 1), (1, .17, .129, .089, 1)))
        rounded(c, cr, 315, 81, 339, 146, 19)
        outline(c, cr, (*AMBER, .35), .8)
        lines(c, cr, ((329, 235), (643, 235)))
        outline(c, cr, (*AMBER, .32), .65)

        self.make_platter(cr)
        for x, y in ((329, 95), (640, 95), (329, 207), (640, 207)):
            oval(c, cr, x, y, 3.5, 3.5)
            fill(c, cr, (.06, .045, .036, 1))
            oval(c, cr, x-.2, y-.5, 2.8, 2.8)
            wash(c, cr, x-2, y-2, x+1, y+3, ((0, .63, .47, .30, 1), (1, .18, .13, .084, 1)))
            lines(c, cr, ((x-1.2, y+.6), (x+1.2, y-1.3)))
            outline(c, cr, (.045, .032, .027, .95), .6)
        self.knob(cr, 607, 197, 13)
        rounded(c, cr, 572, 198, 14, 6, 3)
        fill(c, cr, (.045, .031, .025, 1))
        rounded(c, cr, 573.5, 198.8, 11, 3, 1.5)
        fill(c, cr, (.49, .30, .165, 1))

    def contact_shadow(self, cr, x, y, radius, depth, alpha):
        c = self.c
        c.cairo_save(cr)
        c.cairo_translate(cr,x,y)
        c.cairo_scale(cr,radius,depth)
        shadow = c.cairo_pattern_create_radial(0,0,.1,0,0,1)
        for stop,opacity in ((0,alpha),(.62,alpha*.65),(1,0)):
            c.cairo_pattern_add_color_stop_rgba(shadow,stop,.015,.009,.006,opacity)
        c.cairo_arc(cr,0,0,1,0,math.tau)
        c.cairo_set_source(cr,shadow)
        c.cairo_fill(cr)
        c.cairo_pattern_destroy(shadow)
        c.cairo_restore(cr)

    def make_platter(self, cr, tilt=DRAWN_TILT):
        c = self.c
        x, y = PLATTER_X, PLATTER_Y
        oval(c, cr, x, y+6, 92, 61*tilt/DRAWN_TILT)
        fill(c, cr, (.038, .028, .023, .96))
        oval(c, cr, x, y+3.5, 88.7, 57*tilt/DRAWN_TILT)
        wash(c, cr, x-94, y, x+94, y+7, ((0, .72, .51, .30, 1), (.33, .35, .24, .17, 1),
                                         (.66, .13, .096, .075, 1), (1, .63, .47, .29, 1)))
        oval(c, cr, x, y, 88, 56*tilt/DRAWN_TILT)
        wash(c, cr, x-40, y-57, x+23, y+61, ((0, .34, .27, .20, 1), (.54, .13, .103, .084, 1),
                                             (1, .26, .21, .17, 1)))
        oval(c, cr, x, y, 83.5, 53.4*tilt/DRAWN_TILT)
        fill(c, cr, (.055, .050, .046, 1))
        for radius in (25, 37, 50, 63, 76, 81):
            oval(c, cr, x, y, radius, radius*tilt)
            outline(c, cr, (.74, .62, .48, .13), .77)
        oval(c, cr, x, y, 87, 55*tilt/DRAWN_TILT)
        outline(c, cr, (.99, .79, .53, .48), .76)
        self.spindle(cr, x, y)

    def knob(self, cr, x, y, radius):
        c = self.c
        oval(c, cr, x, y+1, radius+1.7, radius+1.7)
        fill(c, cr, (.035, .025, .02, .96))
        oval(c, cr, x, y, radius, radius)
        wash(c, cr, x-radius, y-radius, x+radius, y+radius, (
            (0, .76, .57, .35, 1), (.44, .37, .25, .16, 1),
            (.82, .15, .096, .058, 1), (1, .66, .48, .27, 1)))
        oval(c, cr, x, y, radius-2.3, radius-2.3)
        outline(c, cr, (*AMBER, .38), .8)
        lines(c, cr, ((x-.5, y-radius+3.4), (x-.5, y-1.3)))
        outline(c, cr, (.97, .81, .54, .91), 1.5)

    def spindle(self, cr, x, y):
        c = self.c
        oval(c, cr, x, y+.1, 3.4, 2.1)
        fill(c, cr, (.1, .060, .033, .85))
        oval(c, cr, x, y-1.4, 2.65, 2.05)
        wash(c, cr, x-2, y-3, x+2, y, ((0, .96, .78, .54, 1), (1, .38, .24, .14, 1)))

    def blit(self, cr, surface, x, y, width, height, src_width, src_height):
        c = self.c
        c.cairo_save(cr)
        c.cairo_translate(cr, x, y)
        c.cairo_scale(cr, width/src_width, height/src_height)
        c.cairo_set_source_surface(cr, surface, 0, 0)
        c.cairo_pattern_set_filter(c.cairo_get_source(cr), CAIRO_BILINEAR)
        c.cairo_rectangle(cr, 0, 0, src_width, src_height)
        c.cairo_fill(cr)
        c.cairo_restore(cr)

    def paint_record(self, cr, x, y, squash, roll, spin):
        c = self.c
        radius = DISC_RADIUS
        c.cairo_save(cr)
        c.cairo_translate(cr, x, y)
        c.cairo_rotate(cr, roll)
        c.cairo_scale(cr, 1, squash)
        self.blit(cr, self.disc, -radius, -radius, 2*radius, 2*radius, DISC_SIZE, DISC_SIZE)
        c.cairo_rotate(cr, spin)
        label = LABEL_RADIUS
        self.blit(cr, self.label, -label, -label, 2*label, 2*label, LABEL_SIZE, LABEL_SIZE)
        c.cairo_restore(cr)

    def paint_sleeve(self, cr):
        c = self.c
        c.cairo_save(cr)
        c.cairo_translate(cr, 149, 144)
        c.cairo_rotate(cr, -.072)
        rounded(c, cr, -81, -80, 166, 164, 4)
        fill(c, cr, (.055, .031, .021, .97))
        lines(c, cr, ((83, -78), (83, 82)))
        outline(c, cr, (*AMBER, .47), 1.35)
        self.blit(cr, self.sleeve, -81, -81, 162, 162, SLEEVE_SIZE, SLEEVE_SIZE)
        c.cairo_restore(cr)

    def paint_arm(self, cr, progress, needle):
        model = self.deck_id == 'classic' and render_asset()
        if self.arm and model:
            self.paint_arm_atlas(cr,progress,needle)
            return
        c = self.c
        c.cairo_save(cr)
        self.orient_deck(cr)
        lift = (1-ease((progress-.94)/.06))*3.8
        sweep = ease((progress-.73)/.21)
        if geometry := self.deck_geometry:
            pivot,rest,lead = geometry.pivot,geometry.rest,geometry.lead
            scale = geometry.tilt
        elif model:
            pivot,rest,lead = map(model_point,(MODEL_PIVOT,MODEL_REST,MODEL_STYLUS))
            scale = RECORD_TILT
        else:
            pivot,rest,lead = (574,119),(592,191),(524,184)
            scale = DRAWN_TILT
        x,y = pivot
        arm_x,arm_y = lead[0]-x,(lead[1]-y)/scale
        radius = math.hypot(arm_x,arm_y)
        rest_angle = math.atan2((rest[1]-y)/scale,rest[0]-x)
        lead_angle = math.atan2(arm_y,arm_x)
        angle = rest_angle+(lead_angle-rest_angle)*sweep+groove_rotation(pivot,lead,scale,needle)
        tip = (x+math.cos(angle)*radius,y+math.sin(angle)*radius*scale-lift)
        tilt = math.atan2(tip[1]-y,tip[0]-x)
        if self.deck_id == 'portable':
            arm = ((x, y), tip)
        else:
            elbow = (x+(tip[0]-x)*.73+5, y+(tip[1]-y)*.67+4)
            arm = ((x, y), elbow, tip)
        lines(c, cr, tuple((px+1, py+3+lift*.44) for px, py in arm))
        outline(c, cr, (.028, .020, .017, .7), 6)
        lines(c, cr, arm)
        outline(c, cr, (.085, .059, .040, 1), 5.1)
        lines(c, cr, arm)
        outline(c, cr, (.60, .45, .30, 1), 3.3)
        lines(c, cr, tuple((px-.35, py-.62) for px, py in arm))
        outline(c, cr, (.99, .85, .60, .86), 1)
        if not model:
            self.knob(cr, x, y, 9.4)
        c.cairo_save(cr)
        c.cairo_translate(cr, *tip)
        c.cairo_rotate(cr, tilt)
        rounded(c, cr, -3, -3.6, 13.6, 7.2, 2)
        wash(c, cr, 0, -3.5, 0, 3.5, ((0, .51, .36, .22, 1), (1, .12, .082, .059, 1)))
        lines(c, cr, ((8, -2.1), (8, 2.2)))
        outline(c, cr, (*AMBER, .93), 1.2)
        c.cairo_restore(cr)
        c.cairo_restore(cr)

    def paint_arm_atlas(self, cr, progress, needle):
        c,layout = self.c,self.arm_layout
        count,columns = layout['count'],layout['columns']
        width,height = layout['width'],layout['height']
        position = max(0.,min(1.,(progress-.73)/.27))*(count-1)
        index = int(position)
        blend = position-index
        c.cairo_save(cr)
        if needle > 0:
            # Rotate in the plane of the record around the fixed tonearm bearing.
            pivot = model_point(MODEL_PIVOT)
            rotation = groove_rotation(pivot,model_point(MODEL_STYLUS),RECORD_TILT,needle)
            c.cairo_translate(cr,*pivot)
            c.cairo_scale(cr,1,RECORD_TILT)
            c.cairo_rotate(cr,rotation)
            c.cairo_scale(cr,1,1/RECORD_TILT)
            c.cairo_translate(cr,-pivot[0],-pivot[1])
        c.cairo_translate(cr,*model_point((layout['x'],layout['y'])))
        scale = MODEL_SCALE/layout['density']
        c.cairo_scale(cr,scale,scale)
        c.cairo_rectangle(cr,0,0,width,height)
        c.cairo_clip(cr)

        def draw_frame(frame, opacity):
            column,row = frame%columns,frame//columns
            c.cairo_set_source_surface(cr,self.arm,-column*width,-row*height)
            c.cairo_pattern_set_filter(c.cairo_get_source(cr),CAIRO_BILINEAR)
            c.cairo_paint_with_alpha(cr,opacity)

        if blend > .01:
            # Interpolate premultiplied pixels, so overlapping parts keep
            # their opacity and the needle still moves between baked poses.
            c.cairo_push_group(cr)
            c.cairo_set_operator(cr,12)  # CAIRO_OPERATOR_ADD
            draw_frame(index,1-blend)
            draw_frame(index+1,blend)
            c.cairo_pop_group_to_source(cr)
            c.cairo_set_operator(cr,2)
            c.cairo_paint(cr)
        else:
            draw_frame(index,1.)
        c.cairo_restore(cr)

    def viewport(self, width, height):
        # Keep the deck's feet on the room console on tall displays as well.
        # GTK allocates the controls before Cairo has baked the room surface.
        y_anchor = .866 if available_room(self.room_id) else .5
        scale = min(width/SCENE_WIDTH,height/SCENE_HEIGHT,2.25)
        return (width-SCENE_WIDTH*scale)/2, (height-SCENE_HEIGHT*scale)*y_anchor, scale

    @property
    def lift(self):
        return ROOM_LIFT if available_room(self.room_id) and (self.deck_id != 'classic' or render_asset()) else 0

    @property
    def record_tilt(self):
        if geometry := self.deck_geometry:
            return geometry.tilt
        return RECORD_TILT if render_asset() else DRAWN_TILT

    @property
    def deck_geometry(self):
        if self.deck_id == 'classic':
            return None
        model = imported_deck(self.deck_id)
        return model[1] if model else DECKS[self.deck_id]

    def make_room_frame(self, cr, width, height):
        c = self.c
        raw_width,raw_height = self.room_image_size
        y_scale = height/raw_height
        # Preserve the proportions of the photographed lamp and shelving.
        # Only the quiet wall between them follows the width of the viewport.
        first,last = raw_width*.22,raw_width*.73
        edge_scale = min(y_scale,width*.82/(first+raw_width-last))
        left,right = round(first*edge_scale),width-round((raw_width-last)*edge_scale)
        for begin,end,source_start,source_end in (
                (0,left,0,first),(left,right,first,last),(right,width,last,raw_width)):
            scale = (end-begin)/(source_end-source_start)
            c.cairo_save(cr)
            c.cairo_rectangle(cr,begin,0,end-begin,height)
            c.cairo_clip(cr)
            self.blit(cr,self.room,begin-source_start*scale,0,raw_width*scale,height,raw_width,raw_height)
            c.cairo_restore(cr)

    def controls_bounds(self, width, height):
        if geometry := DECKS.get(self.deck_id):
            return self.project_mount(width,height,geometry.controls)
        if render_asset():
            left,top = model_point((97,562))
            right,bottom = model_point((945,663))
        else:
            left,top,right,bottom = 336,216,640,246
        return self.project_mount(width,height,(left,top,right,bottom))

    @property
    def native_mounts(self):
        return NATIVE_MOUNTS.get(self.deck_id,{}) if imported_deck(self.deck_id) else {}

    @property
    def upright_portable(self):
        return self.deck_id == 'portable' and imported_deck('portable') is not None

    def orient_deck(self, cr):
        if self.upright_portable:
            self.c.cairo_translate(cr,*PORTABLE_SPINDLE)
            self.c.cairo_rotate(cr,PORTABLE_ROLL)
            self.c.cairo_translate(cr,-PLATTER_X,-PLATTER_Y)

    def deck_bounds(self, bounds):
        if not self.upright_portable:
            return bounds
        left,top,right,bottom = bounds
        x,y = PORTABLE_SPINDLE
        return x+PLATTER_Y-bottom,y+left-PLATTER_X,x+PLATTER_Y-top,y+right-PLATTER_X

    def project_mount(self, width, height, bounds):
        x,y,scale = self.viewport(width,height)
        left,top,right,bottom = self.deck_bounds(bounds)
        return (round(x+left*scale),round(y+(top-self.lift)*scale),
                round((right-left)*scale),round((bottom-top)*scale))

    def paint_room(self, cr, width, height):
        if not self.room:
            return
        if self.room_size != (width,height):
            if self.room_frame:
                self.c.cairo_surface_destroy(self.room_frame)
            self.room_size = width,height
            self.room_frame = self.bake(width,height,lambda frame:self.make_room_frame(frame,width,height))
        self.blit(cr,self.room_frame,0,0,width,height,width,height)

    def label_damage(self, width, height):
        radius = LABEL_RADIUS+3
        tilt = self.record_tilt
        bounds = self.deck_bounds((PLATTER_X-radius,PLATTER_Y-radius*tilt,
                                   PLATTER_X+radius,PLATTER_Y+radius*tilt))
        return self.damage(width,height,*bounds)

    def arm_damage(self, width, height):
        # Include the bearing and the full projected sweep.
        if self.deck_id == 'classic':
            return self.damage(width,height,440,92,626,206)
        if self.upright_portable:
            return self.damage(width,height,*self.deck_bounds(PORTABLE_ARM_AREA))
        return self.damage(width,height,405,54,688,234)

    def damage(self, width, height, left, top, right, bottom):
        x, y, scale = self.viewport(width,height)
        y -= self.lift*scale
        left = max(0,math.floor(x+left*scale))
        top = max(0,math.floor(y+top*scale))
        right = min(width,math.ceil(x+right*scale))
        bottom = min(height,math.ceil(y+bottom*scale))
        return left,top,right-left,bottom-top

    def cue_damage(self, width, height, previous, progress):
        points = (self.pose(previous),self.pose(progress))
        left = min(x for x,*_ in points)-DISC_RADIUS-10
        right = max(x for x,*_ in points)+DISC_RADIUS+10
        extents = [(y,DISC_RADIUS*math.hypot(math.sin(roll),squash*math.cos(roll)))
                   for _,y,squash,roll,*_ in points]
        top = min(y-extent-17 for y,extent in extents)
        bottom = max(y+extent+31 for y,extent in extents)
        if progress>.73:
            if self.deck_id == 'classic' and self.arm_layout:
                layout = self.arm_layout
                x,y = model_point((layout['x'],layout['y']))
                scale = MODEL_SCALE/layout['density']
                arm = x-2,y-2,x+layout['width']*scale+2,y+layout['height']*scale+2
            elif self.upright_portable:
                arm = self.deck_bounds(PORTABLE_ARM_AREA)
            else:
                arm = 405,54,688,234
            left,top,right,bottom = min(left,arm[0]),min(top,arm[1]),max(right,arm[2]),max(bottom,arm[3])
        return self.damage(width,height,left,top,right,bottom)

    def pose(self, progress):
        pull = ease(progress/.38)
        flight = ease((progress-.30)/.53)
        arc = math.sin(math.pi*flight)
        upright = self.upright_portable
        x,y = PORTABLE_SPINDLE if upright else (PLATTER_X,PLATTER_Y)
        roll = PORTABLE_ROLL*flight if upright else 0
        return (150+120*pull+(x-270)*flight,
                145+(y-145)*flight-57*arc,
                1-(1-self.record_tilt)*flight-.27*arc,
                roll-.072*(1-flight)-.12*arc, arc, flight)

    def paint_spindle(self, cr):
        self.c.cairo_save(cr)
        self.orient_deck(cr)
        self.spindle(cr,PLATTER_X,PLATTER_Y)
        self.c.cairo_restore(cr)

    def paint(self, cr, width, height, progress, spin=0., needle=0.):
        if width <= 1 or height <= 1:
            return
        if not self.stage:
            self.set_art(self.art)
        c = self.c
        self.paint_room(cr,width,height)
        x_offset,y_offset,scale = self.viewport(width,height)
        progress = max(0., min(1., progress))
        c.cairo_save(cr)
        c.cairo_translate(cr, x_offset,y_offset)
        c.cairo_scale(cr, scale, scale)
        self.blit(cr, self.stage, 0, 0, SCENE_WIDTH, SCENE_HEIGHT,
                  SCENE_WIDTH*STAGE_DENSITY,SCENE_HEIGHT*STAGE_DENSITY)
        c.cairo_translate(cr,0,-self.lift)
        x,y,squash,roll,arc,flight = self.pose(progress)
        shadow = (1-flight) if self.upright_portable else 1.
        if flight > .03 and shadow > .015:
            oval(c, cr, x+3, y+(25*arc)+6, DISC_RADIUS*(1+.08*arc),
                 DISC_RADIUS*squash+6*arc)
            fill(c, cr, (.016, .012, .010, (.36-.19*arc)*min(1, 8*flight)*shadow))
        self.paint_record(cr, x, y, squash, roll, spin+.78*flight)
        if flight >= 1:
            self.paint_spindle(cr)
        self.paint_clamp(cr)
        self.paint_sleeve(cr)
        self.paint_arm(cr,progress,needle)
        if self.deck_id == 'classic' and not render_asset():
            glow = .35+.65*ease((progress-.82)/.18)
            for radius, opacity in ((8, .09), (5, .21), (2.6, .96)):
                oval(c, cr, 574, 181, radius, radius)
                fill(c, cr, (*AMBER, opacity*glow))
        c.cairo_restore(cr)

    def paint_clamp(self, cr):
        if self.deck_id != 'portable':
            return
        if not imported_deck(self.deck_id):
            portable_clamp(self,cr)
            return
        if picture := render_asset('record-deck-portable-clamp.png'):
            c = self.c
            width,height = picture.get_width(),picture.get_height()
            if not self.portable_shell:
                self.portable_shell = self.bake(width,height,lambda frame:self.pixbuf(frame,picture))
            c.cairo_save(cr)
            self.orient_deck(cr)
            self.blit(cr,self.portable_shell,0,0,width/STAGE_DENSITY,height/STAGE_DENSITY,width,height)
            c.cairo_restore(cr)

    def paint_philips_caps(self, cr, volume, muted):
        c = self.c
        if not self.philips_caps:
            picture = render_asset('record-deck-retro-handles.png')
            caps = []
            for left,top,right,bottom in PHILIPS_CAPS:
                w,h = (right-left)*STAGE_DENSITY,(bottom-top)*STAGE_DENSITY
                crop = picture.new_subpixbuf(left*STAGE_DENSITY,top*STAGE_DENSITY,w,h)
                caps.append(self.bake(w,h,lambda frame:self.pixbuf(frame,crop)))
            self.philips_caps = tuple(caps)
        volume_offset = -3.5-13*volume
        for index,(surface,(left,top,right,bottom)) in enumerate(zip(self.philips_caps,PHILIPS_CAPS)):
            moved = volume_offset if index < 2 else (-2 if muted else -13)
            rail_top,rail_bottom = (174,201) if index < 2 else (146,174)
            c.cairo_save(cr)
            c.cairo_rectangle(cr,left,rail_top,right-left,rail_bottom-rail_top)
            c.cairo_clip(cr)
            self.blit(cr,surface,left,top+moved,right-left,bottom-top,
                      (right-left)*STAGE_DENSITY,(bottom-top)*STAGE_DENSITY)
            c.cairo_restore(cr)

    def paint_native_controls(self, cr, width, height, volume, playing, muted, levels):
        mounts = self.native_mounts
        if not mounts:
            return
        c = self.c
        x,y,scale = self.viewport(width,height)
        c.cairo_save(cr)
        c.cairo_translate(cr,x,y-self.lift*scale)
        c.cairo_scale(cr,scale,scale)
        self.orient_deck(cr)
        cabinet_meter(c,cr,mounts['meter'],levels,self.deck_id == 'portable')
        if self.deck_id == 'retro':
            self.paint_philips_caps(cr,volume,muted)
            pilot_light(c,cr,548,198,playing)
        elif self.deck_id == 'studio':
            studio_hardware(c,cr,volume,playing,muted)
        else:
            portable_hardware(c,cr,volume,playing,muted)
        c.cairo_restore(cr)

    def paint_deck_preview(self, cr, width, height, deck_id=None):
        """Draw one cached cutout. The showroom owns a renderer per card."""
        if width <= 1 or height <= 1:
            return
        if deck_id is not None:
            self.set_deck(deck_id)
        left,top,right,bottom = 273,8,700,264
        if self.deck_id == 'studio':
            left,top,right = 344,103,676
        elif self.upright_portable:
            left,top,right,bottom = 416,28,574,250
        scene_width,scene_height = right-left,bottom-top
        density = STAGE_DENSITY
        pixels = scene_width*density,scene_height*density
        if not self.preview:
            self.prepare_record_parts()
            def preview_at_density(frame):
                c = self.c
                c.cairo_scale(frame,density,density)
                c.cairo_translate(frame,-left,-top)
                self.make_stage(frame,backdrop=False)
                x,y,squash,roll,*_ = self.pose(1.)
                self.paint_record(frame,x,y,squash,roll,.78)
                self.paint_spindle(frame)
                self.paint_clamp(frame)
                self.paint_arm(frame,1.,.18)
                if self.deck_id == 'retro' and self.native_mounts:
                    self.paint_philips_caps(frame,.58,False)
            self.preview = self.bake(*pixels,preview_at_density)
        scale = min(width/scene_width,height/scene_height)
        w,h = scene_width*scale,scene_height*scale
        self.blit(cr,self.preview,(width-w)/2,(height-h)/2,w,h,*pixels)
