"""Offscreen CGL, orientation, channel order and simulated 2x backing tests."""
import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GdkPixbuf, Gtk
from platforms.macos.gl_area import QuartzArea, NoAcceleratedFormat
from platforms.images import CoverImage
from room_snapshot import snapshot
from reveal_gl import RevealGL
from artist_reveal import ArtistDriver
from cover_ripple_gl import CoverRippleGL
from mirror_pan_gl import MirrorPanGL
from hardware_controls import knob_frame


class DoubleArea(QuartzArea):
    pixel_scale = 2


class DoubleCover(CoverImage):
    def density(self):
        return 2


def check():
    window = Gtk.Window()
    area = DoubleArea()
    window.add(area)
    window.realize()
    area.show()
    area.realize()
    area.make_current()
    if isinstance(area.get_error(), NoAcceleratedFormat):
        window.destroy()
        print('Accelerated CGL unavailable (10002), checking Cairo and 2x assets')
        return check_assets()
    if area.get_error():
        raise area.get_error()
    rect = Gdk.Rectangle()
    rect.width, rect.height = 96, 96
    area.size_allocate(rect)
    area.attach_buffers()
    assert area.size == (192, 192)
    for cls in (ArtistDriver, CoverRippleGL, MirrorPanGL):
        driver = cls()
        print(cls.__name__, driver.renderer)
        driver.close()

    driver = RevealGL()
    print('RevealGL', driver.renderer)
    try:
        pixels = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 192, 192)
        pixels.fill(0xff0000ff)
        pixels.new_subpixbuf(0, 96, 192, 96).fill(0x0000ffff)
        def render(*_):
            driver.draw_cover(96, 96, pixels, 10)
            return True
        area.connect('render', render)
        output = cairo.ImageSurface(cairo.FORMAT_ARGB32, 192, 192)
        cr = cairo.Context(output)
        cr.scale(2, 2)
        assert area.do_draw(cr)
        output.flush()
        data = output.get_data()
        for y, bgra in ((32, b'\x00\x00\xff\xff'), (160, b'\xff\x00\x00\xff')):
            i = (y*192+96)*4
            assert bytes(data[i:i+4]) == bgra
        assert data[3] == 0
        reference = bytes(data)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        for moving in (True, True, True, False):
            area.queue_edges(36, moving)
            assert area.do_draw(cr)
            output.flush()
            assert area.transfer.size == (192, 192)
            assert bytes(data) == reference
    finally:
        driver.close()
        window.destroy()

    check_assets()


def check_assets():
    rect = Gdk.Rectangle()
    rect.width, rect.height = 96, 96
    pixels = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 192, 192)
    pixels.fill(0xff0000ff)
    window = Gtk.Window()
    image = DoubleCover()
    window.add(image)
    image.set_from_pixbuf(pixels)
    image.show()
    window.realize()
    assert image.get_preferred_width().natural_width == 96
    width, height, raw = snapshot(image, rect, scale=2)
    assert (width, height, len(raw)) == (192, 192, 192*192*4)
    assert raw[4*96:4*96+4] == b'\x00\x00\xff\xff'
    assert knob_frame(100, False, False, 2).get_width() == 96
    window.destroy()
    print('2x Cairo snapshot, cover and dial OK')
