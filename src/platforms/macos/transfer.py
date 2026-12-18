"""One-frame pipelined OpenGL readback for a continuously moving background."""
import ctypes as C
import cairo
from .gl_area import gl, I, U, P

PACK, STREAM_READ, READ_ONLY = 0x88EB, 0x88E1, 0x88B8
for name, result, *args in (
    ('glGenBuffers', None, I, P), ('glDeleteBuffers', None, I, P),
    ('glBindBuffer', None, U, U), ('glBufferData', None, U, C.c_ssize_t, P, U),
    ('glMapBuffer', P, U, U), ('glUnmapBuffer', C.c_ubyte, U),
    ('glFlush', None),
):
    fn = getattr(gl, name)
    fn.restype, fn.argtypes = result, args


class Transfer:
    def __init__(self, width, height):
        self.size = width, height
        self.length = width * height * 4
        self.names = (U * 2)()
        gl.glGenBuffers(2, self.names)
        for name in self.names:
            gl.glBindBuffer(PACK, name)
            gl.glBufferData(PACK, self.length, None, STREAM_READ)
        gl.glBindBuffer(PACK, 0)
        self.pending = self.mapped = None
        self.surface = None

    def unmap(self):
        # Cairo borrows the mapped memory only until the next frame.
        if self.mapped is not None:
            self.surface.finish()
            self.surface = None
            gl.glBindBuffer(PACK, self.mapped)
            gl.glUnmapBuffer(PACK)
            self.mapped = None

    def frame(self, moving):
        w, h = self.size
        self.unmap()
        try:
            target = self.names[1] if self.pending == self.names[0] else self.names[0]
            gl.glBindBuffer(PACK, target)
            gl.glReadPixels(0, 0, w, h, 0x80E1, 0x8367, None)
            gl.glFlush()
            # Static draws must show the requested phase immediately.
            source = self.pending if moving and self.pending else target
            self.pending = target if moving else None
            gl.glBindBuffer(PACK, source)
            address = gl.glMapBuffer(PACK, READ_ONLY)
            if not address:
                raise RuntimeError('Cannot map OpenGL pixel buffer')
            self.mapped = source
            data = (C.c_ubyte * self.length).from_address(address)
            self.surface = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, w, h)
            return self.surface
        finally:
            gl.glBindBuffer(PACK, 0)

    def close(self):
        self.unmap()
        gl.glBindBuffer(PACK, 0)
        gl.glDeleteBuffers(2, self.names)
