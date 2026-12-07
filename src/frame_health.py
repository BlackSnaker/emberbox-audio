"""Keep the desktop widget painting after cover/layout changes on XWayland."""
import json
import os
from pathlib import Path
import time
import gi
gi.require_version('Gtk','3.0');gi.require_version('Gdk','3.0')
from gi.repository import Gdk,GLib,Gtk
from paths import APP_ID,CACHE_DIR


class FrameHealth:
    def __init__(self,window,animate):
        self.window,self.animate = window,animate
        self.last_frame = time.monotonic()
        self.frames = self.paints = self.recoveries = 0
        self.obscured = False
        self.closed = False
        self.suspended = False
        self.tick = window.add_tick_callback(self._tick)
        window.add_events(Gdk.EventMask.VISIBILITY_NOTIFY_MASK)
        window.connect('visibility-notify-event',self._visibility)
        self.clock = window.get_frame_clock()
        self.paint_handler = self.clock.connect('after-paint',self._paint)
        self.path = Path(os.environ.get('XDG_RUNTIME_DIR',CACHE_DIR))/APP_ID/'ui-health.json'
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.timer = GLib.timeout_add(1000,self.check)

    def _tick(self,window,clock):
        if not (self.closed or self.suspended):
            self.last_frame = time.monotonic()
            self.frames += 1
            if self.animate(window,clock):
                return True
        self.tick = 0
        return False

    def _paint(self,*_args):
        self.paints += 1
        return False

    def _visibility(self,_window,event):
        self.obscured = event.state == Gdk.VisibilityState.FULLY_OBSCURED
        return False

    def set_suspended(self,suspended):
        if self.closed:return
        suspended=bool(suspended)
        if suspended==self.suspended:return
        self.suspended=suspended
        if self.tick:self.window.remove_tick_callback(self.tick);self.tick=0
        if not suspended:
            self.request_frame()

    def wake(self):
        if not (self.closed or self.suspended or self.tick):
            self.last_frame = time.monotonic()
            self.tick = self.window.add_tick_callback(self._tick)

    def request_frame(self):
        self.wake()
        if self.closed or self.suspended or not self.window.get_mapped():
            return
        self.window.queue_resize_no_redraw()
        self.window.queue_draw()
        native = self.window.get_window()
        if native:
            native.invalidate_rect(None,True)
        clock = self.window.get_frame_clock()
        if clock:
            clock.request_phase(Gdk.FrameClockPhase.UPDATE|Gdk.FrameClockPhase.LAYOUT|Gdk.FrameClockPhase.PAINT)

    def check(self):
        if self.closed:
            return False
        age = time.monotonic()-self.last_frame
        mapped = self.window.get_mapped()
        if self.tick and mapped and not self.obscured and not self.suspended and age>1.5:
            self.window.remove_tick_callback(self.tick)
            self.tick = 0
            self.request_frame()
            self.recoveries += 1
        # Only counters and window health; no titles, account or music data.
        value = {'frames':self.frames,'paints':self.paints,'frameAgeMs':round(age*1000),
                 'mapped':mapped,'obscured':self.obscured,'suspended':self.suspended,'recoveries':self.recoveries,
                 'inputGrab':Gtk.grab_get_current() is not None}
        owner=getattr(self.animate,'__self__',None)
        stage=getattr(owner,'fullscreen',None)
        surface=getattr(stage if stage and stage.visible else owner,'winter_surface',None)
        if surface:value['snow']=surface.snow.metrics()
        try:
            temporary = self.path.with_suffix('.next.json')
            temporary.write_text(json.dumps(value))
            temporary.chmod(0o600)
            temporary.replace(self.path)
        except OSError:pass
        return True

    def close(self):
        if self.closed:
            return
        self.closed = True
        GLib.source_remove(self.timer)
        if self.tick:
            if self.tick:self.window.remove_tick_callback(self.tick);self.tick=0
        if self.clock.handler_is_connected(self.paint_handler):
            self.clock.disconnect(self.paint_handler)
