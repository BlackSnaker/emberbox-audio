"""Cached snow materials must match GTK pixels and leave children live."""
import os,sys,time,tempfile
from pathlib import Path
import gi
gi.require_version('Gtk','3.0');gi.require_version('Gdk','3.0')
from gi.repository import Gtk,GLib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from winter_surface_cache import MaterialCache
import ctypes as C
from room_snapshot import bindings


def settle(seconds=.1):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        for _ in range(5):
            if not GLib.MainContext.default().pending():break
            GLib.MainContext.default().iteration(False)
        time.sleep(.002)

window=Gtk.Window();overlay=Gtk.Overlay();window.add(overlay)
box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
box.get_style_context().add_class('fixture-material');box.get_style_context().add_class('card');overlay.add(box)
box.set_size_request(460,300);label=Gtk.Label(label='Live track and controls');box.pack_start(label,True,True,0)
button=Gtk.Button(label='Play');box.pack_end(button,False,False,0)
provider=Gtk.CssProvider();provider.load_from_data(b'''
.fixture-material { padding: 15px; border-radius: 25px; background-image: linear-gradient(135deg,#304237,#1b2b24);
 box-shadow: inset 0 2px rgba(255,220,160,.2), 0 8px 18px rgba(0,0,0,.25); border: 1px solid #735b3e; }
''');box.get_style_context().add_provider(provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION+20)
window.show_all();settle(.2)
class Owner:enabled=False;failed=False;suspended=False
owner=Owner()
cache=MaterialCache(box,owner)
button_cache=MaterialCache(button,owner)
def pixels():
    cairo,gtk,pointer=bindings();a=box.get_allocation();scale=box.get_scale_factor()
    width,height=a.width*scale,a.height*scale
    cairo.cairo_surface_set_device_scale.restype=None
    cairo.cairo_surface_set_device_scale.argtypes=[C.c_void_p,C.c_double,C.c_double]
    surface=cairo.cairo_image_surface_create(0,width,height)
    cairo.cairo_surface_set_device_scale(surface,scale,scale);cr=cairo.cairo_create(surface)
    try:
        gtk.gtk_widget_draw(pointer(box.__gpointer__,None),cr);cairo.cairo_surface_flush(surface)
        return np.frombuffer(C.string_at(cairo.cairo_image_surface_get_data(surface),width*height*4),np.uint8).reshape(height,width,4).copy()
    finally:cairo.cairo_destroy(cr);cairo.cairo_surface_destroy(surface)

try:
    original=pixels();owner.enabled=True;cached=pixels()
    diff=np.abs(original.astype(int)-cached.astype(int))
    assert np.percentile(diff,99.9)<=2,('Cached GTK material differs from normal rendering',diff.max(),np.percentile(diff,99.9))
    builds=cache.builds
    for _ in range(10):pixels()
    assert cache.builds==builds,'Movement must reuse the same material surface'
    button.set_label('Pause');settle(.1)
    assert np.any(pixels()!=cached),'Button text must remain live over cached shadows'
    button.set_state_flags(Gtk.StateFlags.PRELIGHT,False);settle(.3)
    hovered=pixels();owner.enabled=False
    assert np.percentile(np.abs(hovered.astype(int)-pixels().astype(int)),99.9)<=2
    owner.enabled=True;button.unset_state_flags(Gtk.StateFlags.PRELIGHT)
    label.set_text('The next track is still live');settle(.05);changed=pixels()
    assert np.any(changed!=cached),'Children must not be frozen into the material'
    provider.load_from_data(b'.fixture-material { padding: 15px; border-radius: 25px; background: #512d36; border: 1px solid #a97856; }')
    settle(.1);restyled=pixels()
    assert cache.builds>builds and np.any(restyled!=changed),'Style changes must invalidate cached material'
    owner.suspended=True;pixels();assert cache.surface is None
    owner.suspended=False;cache.MAX_PIXELS=1;pixels();assert cache.surface is None,'Oversized cache must fall back to GTK'
    cache.close()
    # A paused, static widget has no unrelated audio/cover invalidations. Its
    # first shower is deliberately far away: enabling must prime materials
    # through GTK before snow begins, rather than rely on incidental damage.
    from types import SimpleNamespace
    from winter_snow import WinterSnow
    snow=WinterSnow(window,overlay)
    try:
        snow.set_targets(lambda:[label])
        snow.random=SimpleNamespace(uniform=lambda *_:30.)
        settle(.1)
        assert snow.materials and all(v.surface is None for v in snow.materials)
        snow.set_enabled(True);settle(.2)
        assert not snow.active,'Preparation must not start an early shower'
        assert all(v.surface is not None for v in snow.materials),'Enabling snow must repaint static materials before the first shower'
        snow.set_suspended(True);assert all(v.surface is None for v in snow.materials)
        settle(.1);snow.set_suspended(False);settle(.2)
        assert all(v.surface is not None for v in snow.materials),'Resume must prime static materials too'
    finally:snow.close()
    print('PASS GTK-equivalent material pixels, retained cache, live children and suspended cleanup')
finally:button_cache.close();cache.close();window.destroy()
