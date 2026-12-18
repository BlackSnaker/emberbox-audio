"""Use the native GTK compositor on Linux and isolated OpenGL on Quartz."""
import sys
from gi.repository import Gtk

if sys.platform == 'darwin':
    from platforms.macos.gl_area import QuartzArea as GLArea
else:
    GLArea = Gtk.GLArea
