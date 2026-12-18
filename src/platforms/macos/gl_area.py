"""Present the shared GLSL effects without switching the GTK window to GL.

Quartz can leave the entire toplevel black after Gtk.GLArea is hidden.
Render into an isolated accelerated CGL framebuffer instead. Read directly
into reusable Cairo storage, with no Python pixel conversion or screen grab.
"""
import ctypes as C
from ctypes.util import find_library
import logging
import cairo
from gi.repository import Gtk, GObject

gl = C.CDLL(find_library('OpenGL'))
P, U, I = C.c_void_p, C.c_uint, C.c_int
FB, RB = 0x8D40, 0x8D41
for name, result, *args in (
    ('CGLChoosePixelFormat', I, P, P, P), ('CGLCreateContext', I, P, P, P),
    ('CGLReleasePixelFormat', None, P), ('CGLReleaseContext', None, P),
    ('CGLSetCurrentContext', I, P), ('CGLGetCurrentContext', P),
    ('glGenFramebuffers', None, I, P), ('glBindFramebuffer', None, U, U),
    ('glGenRenderbuffers', None, I, P), ('glBindRenderbuffer', None, U, U),
    ('glRenderbufferStorage', None, U, U, I, I),
    ('glFramebufferRenderbuffer', None, U, U, U, U),
    ('glCheckFramebufferStatus', U, U), ('glViewport', None, I, I, I, I),
    ('glReadPixels', None, I, I, I, I, U, U, P),
):
    fn = getattr(gl, name)
    fn.restype, fn.argtypes = result, args


class NoAcceleratedFormat(RuntimeError):
    """CGL returned kCGLBadPixelFormat for the required hardware profile."""


class QuartzArea(Gtk.DrawingArea):
    __gsignals__ = {'render': (GObject.SignalFlags.RUN_LAST, bool, (object,))}

    def __init__(self):
        super().__init__()
        self.set_has_window(False)
        self.dirty = True
        self.transfer = None
        self.streaming = self.transfer_failed = False
        self.context = P()
        self.fb, self.rb = U(), U()
        self.size = self.surface = self.error = None
        self.connect_after('unrealize', self._release)
        self.connect('hide', self._discard)

    @property
    def pixel_scale(self):
        return self.get_scale_factor()

    def set_required_version(self, major, minor):
        if (major, minor) != (3, 2):
            raise ValueError('Quartz backend requires OpenGL 3.2 core')

    def set_use_es(self, enabled):
        if enabled:
            raise ValueError('OpenGL ES unavailable')

    def set_has_alpha(self, enabled):
        if not enabled:
            raise ValueError('Expected RGBA output')

    def set_auto_render(self, enabled):
        if enabled:
            raise ValueError('Use queue_render')

    def get_error(self):
        return self.error

    def make_current(self):
        if self.error:
            return
        if not self.context:
            fmt, count = P(), I()
            # kCGLPFAOpenGLProfile, 3.2 core, kCGLPFAAccelerated, terminator
            attrs = (I * 4)(99, 0x3200, 73, 0)
            code = gl.CGLChoosePixelFormat(attrs, C.byref(fmt), C.byref(count))
            if not code and fmt:
                code = gl.CGLCreateContext(fmt, None, C.byref(self.context))
                gl.CGLReleasePixelFormat(fmt)
            if code or not self.context:
                error = NoAcceleratedFormat if code == 10002 else RuntimeError
                self.error = error(f'CGL context unavailable ({code})')
        if not self.error and gl.CGLSetCurrentContext(self.context):
            self.error = RuntimeError('Cannot activate CGL context')
        if self.error:
            logging.warning('%s. Falling back to Cairo.', self.error)

    def attach_buffers(self):
        scale = self.pixel_scale
        w, h = self.get_allocated_width()*scale, self.get_allocated_height()*scale
        if not self.fb:
            gl.glGenFramebuffers(1, C.byref(self.fb))
            gl.glGenRenderbuffers(1, C.byref(self.rb))
        gl.glBindFramebuffer(FB, self.fb)
        if self.size != (w, h):
            gl.glBindRenderbuffer(RB, self.rb)
            gl.glRenderbufferStorage(RB, 0x8058, w, h)
            gl.glFramebufferRenderbuffer(FB, 0x8CE0, RB, self.rb)
            if gl.glCheckFramebufferStatus(FB) != 0x8CD5:
                raise RuntimeError('Incomplete Quartz framebuffer')
            self.size = w, h
        gl.glViewport(0, 0, w, h)

    def queue_render(self):
        self.dirty = True
        self.queue_draw()

    def queue_edges(self, band, moving=True):
        self.streaming = moving
        # The mirror shader's central 26% is fully transparent.
        self.dirty = True
        w, h = self.get_allocated_width(), self.get_allocated_height()
        self.queue_draw_area(0, 0, band, h)
        self.queue_draw_area(max(0, w-band), 0, band, h)

    def do_draw(self, cr):
        previous = gl.CGLGetCurrentContext()
        try:
            self.make_current()
            if self.error:
                return False
            self.attach_buffers()
            w, h = self.size
            resized = self.surface is None or (self.surface.get_width(), self.surface.get_height()) != self.size
            if self.dirty or resized:
                self.dirty = False
                if not self.emit('render', None) or not self.get_visible():
                    return False
                if self.transfer and self.transfer.size != self.size:
                    self.transfer.close()
                    self.transfer = self.surface = None
                if self.streaming and not self.transfer and not self.transfer_failed:
                    from .transfer import Transfer
                    self.transfer = Transfer(w, h)
                if self.transfer:
                    try:
                        self.surface = self.transfer.frame(self.streaming)
                    except RuntimeError as error:
                        logging.warning('%s. Using synchronous readback.', error)
                        self.transfer.close()
                        self.transfer = self.surface = None
                        self.transfer_failed = True
                if not self.transfer:
                    if resized or self.surface is None:
                        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
                    self.surface.flush()
                    pixels = C.c_ubyte.from_buffer(self.surface.get_data())
                    gl.glReadPixels(0, 0, w, h, 0x80E1, 0x8367, C.byref(pixels))
                    self.surface.mark_dirty()
            cr.save()
            cr.translate(0, self.get_allocated_height())
            cr.scale(self.get_allocated_width()/w, -self.get_allocated_height()/h)
            cr.set_source_surface(self.surface)
            cr.paint()
            cr.restore()
            return True
        finally:
            gl.CGLSetCurrentContext(previous)

    def _discard(self, *_):
        self.surface = None
        if self.transfer:
            self.transfer.pending = None

    def _release(self, *_):
        self._discard()
        if self.context:
            if self.transfer:
                self.make_current()
                self.transfer.close()
                self.transfer = None
            if gl.CGLGetCurrentContext() == self.context.value:
                gl.CGLSetCurrentContext(None)
            gl.CGLReleaseContext(self.context)
        self.context, self.fb, self.rb = P(), U(), U()
        self.transfer_failed = False
        self.size = self.error = None
