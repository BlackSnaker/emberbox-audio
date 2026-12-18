"""Preserve GTK logical allocations when supplying device-resolution artwork."""
import sys
from gi.repository import Gtk

if sys.platform == 'darwin':
    from gi.repository import Gdk, GdkPixbuf

    class CoverImage(Gtk.Image):
        _pixels = None

        def density(self):
            return self.get_scale_factor()

        def set_from_file(self, filename):
            # Gtk.Image loads the file internally without calling our Python
            # set_from_pixbuf. Keep pause, tint and the visible image in sync.
            if filename is None:
                self.clear()
                return
            self.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file(filename))

        def set_from_pixbuf(self, pixels):
            self._pixels = pixels
            if pixels is not None and self.density() > 1:
                self.set_from_surface(Gdk.cairo_surface_create_from_pixbuf(pixels, self.density(), None))
            else:
                super().set_from_pixbuf(pixels)

        def get_pixbuf(self):
            return self._pixels

        def clear(self):
            self._pixels = None
            super().clear()
else:
    CoverImage = Gtk.Image
