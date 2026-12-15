"""Embedded libmpv software surface for GTK on Wayland and X11."""
import ctypes as C
import threading
import logging

import numpy as np
from gi.repository import Gtk

from cover_pause_paint import bindings, rounded, gradient


class VideoPicture(Gtk.DrawingArea):
    """Paint native RGB24 directly without converting or resizing a Gtk.Image."""
    def __init__(self):
        super().__init__()
        self.frame = None
        self.rim = None
        self.cinema = False
        c, self.signals, pointer = bindings()
        self.c = c
        c.cairo_image_surface_create_for_data.argtypes = [
            C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_int]
        c.cairo_image_surface_create_for_data.restype = C.c_void_p
        self.ptr = pointer(self.__gpointer__, None)
        self.callback = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.c_void_p)(self.paint)
        self.handler = self.signals.g_signal_connect_data(self.ptr, b'draw', self.callback, None, None, 0)
        self.connect('destroy', self.detach)

    def detach(self, *_):
        self.signals.g_signal_handler_disconnect(self.ptr, self.handler)
        self.clear()
        self.callback = None

    def clear(self):
        if self.rim:
            self.c.cairo_surface_destroy(self.rim)
            self.rim = None
        self.set_frame(None)

    def set_frame(self, frame):
        self.frame = frame
        self.queue_draw()

    def glass(self, w, h):
        c = self.c
        if self.rim and self.size == (w, h):
            return self.rim
        if self.rim:
            c.cairo_surface_destroy(self.rim)
        self.size = (w, h)
        self.rim = c.cairo_image_surface_create(0, w, h)
        ctx = c.cairo_create(self.rim)
        for width, alpha in ((20,.06), (12,.12), (6,.24), (2,.85)):
            pattern = gradient(c, 0, 0, w, h, [
                (0, 1, .98, .88, alpha), (.12, .48, .7, 1, alpha*.46),
                (.55, 1, .88, .75, alpha*.24), (.88, .76, .64, 1, alpha*.52),
                (1, 1, .91, .76, alpha)])
            c.cairo_set_source(ctx, pattern)
            c.cairo_pattern_destroy(pattern)
            rounded(c, ctx, 0, 0, w, h, 23)
            c.cairo_set_line_width(ctx, width)
            c.cairo_stroke(ctx)
        c.cairo_destroy(ctx)
        return self.rim

    def paint(self, widget, cr, data):
        pixels = self.frame
        if pixels is None:
            return False
        h, w, _ = pixels.shape
        c = self.c
        surface = c.cairo_image_surface_create_for_data(pixels.ctypes.data, 1, w, h, w*4)
        c.cairo_save(cr)
        if not self.cinema:
            rounded(c, cr, 0, 0, w, h, 23)
            c.cairo_clip(cr)
        c.cairo_set_source_surface(cr, surface, 0, 0)
        c.cairo_paint(cr)
        if not self.cinema:
            c.cairo_set_source_surface(cr, self.glass(w,h), 0, 0)
            c.cairo_rectangle(cr, 0, 0, w, 24)
            c.cairo_rectangle(cr, 0, h-24, w, 24)
            c.cairo_rectangle(cr, 0, 24, 24, h-48)
            c.cairo_rectangle(cr, w-24, 24, 24, h-48)
            c.cairo_fill(cr)
        c.cairo_restore(cr)
        c.cairo_surface_destroy(surface)
        return True


def frame_buffer(w, h):
    """Align the libmpv software target without copying the rendered pixels."""
    storage = np.empty(w*h*4+63, dtype=np.uint8)
    start = -storage.ctypes.data % 64
    return storage[start:start+w*h*4].reshape(h,w,4)


class VideoSurface:
    """One renderer per player. Never enqueue frames behind a slow UI."""
    def __init__(self, player):
        import mpv
        self.context = mpv.MpvRenderContext(player, 'sw')
        self.wake = threading.Event()
        self.target = None
        self.latest = None
        self.failed = self.closed = False
        self.context.update_cb = self.wake.set
        self.thread = threading.Thread(target=self.render, daemon=True, name='podcast-frames')
        self.thread.start()

    def resize(self, size):
        if self.target != size:
            self.latest = None
            self.target = size
            self.wake.set()

    def render(self):
        import mpv
        previous = None
        try:
            while True:
                self.wake.wait()
                self.wake.clear()
                if self.closed:
                    return
                target = self.target
                changed = self.context.update()
                if not target:
                    previous = None
                    continue
                if target != previous:
                    w, h = target
                    # libmpv render.h SW_SIZE, SW_FORMAT, SW_STRIDE, SW_POINTER.
                    # python-mpv's named parameters stop at 16.
                    size = (C.c_int * 2)(w, h)
                    stride = C.c_size_t(w * 4)
                    fmt = C.create_string_buffer(b'bgr0')
                    pixels = frame_buffer(w, h)
                    params = (mpv.MpvRenderParam * 5)()
                    for param, key, addr in zip(params, (17,18,19,20),
                            (C.addressof(size), C.addressof(fmt), C.addressof(stride), pixels.ctypes.data)):
                        param.type_id, param.data = key, addr
                    previous = target
                elif not changed:
                    continue
                mpv._mpv_render_context_render(self.context.handle, params)
                # Once published, a buffer remains immutable until GTK releases it.
                if self.target == target:
                    self.latest = pixels
                    pixels = frame_buffer(w, h)
                    params[3].data = pixels.ctypes.data
        except Exception:
            self.failed = True
            logging.exception('Podcast video rendering failed')

    def close(self):
        self.closed = True
        self.wake.set()
        self.thread.join()
        self.context.free()
        self.latest = None
