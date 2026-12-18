"""Quartz development backend. No session bus or external player discovery."""
import sys
from pathlib import Path


def directories(home):
    library = Path(home) / 'Library'
    return tuple(library / name / 'Ember' for name in ('Application Support', 'Caches', 'Logs'))


class LocalSessions:
    def __init__(self, changed):
        self.changed = changed

    def poll(self):
        if self.changed:
            self.changed([])

    def close(self):
        self.changed = None


class PendingNowPlaying:
    """Stage 3 placeholder until MediaPlayer is connected."""
    def __init__(self):
        print('Ember macOS preview: Now Playing, external sessions '
              'and streaming spectrum unavailable.', file=sys.stderr)

    def publish(self, state):
        pass

    def close(self):
        pass


class PlayerVolume:
    """Control Ember's active player without changing the system mixer."""
    def __init__(self, changed, current):
        self.changed = changed
        self.current = current
        self.volume = self.gain = 1.0
        self.available = self.muted = False
        self.target = self.player = self.web = None
        self.initialized = False
        self.last_state = None

    def refresh(self, target):
        self.target = target
        transport = self.current()
        if getattr(transport, 'source', '') == 'apple-music' and getattr(transport, 'webkit', False):
            value = transport.state.get('playerVolume')
            if transport.enabled and isinstance(value, (float, int)) and 0 <= value <= 1:
                if self.web is not transport:
                    self.web, self.player, self.available = transport, None, True
                    if not self.initialized:
                        self.volume = value
                    self.initialized = True
                    self._apply()
                elif (not transport.state.get('staleVolume') and not transport.volume_busy and transport.pending_volume is None
                      and not self.muted and self.gain == 1 and self.last_state is not transport.state
                      and abs(self.volume-value) > .001):
                    self.volume = value
                    self.changed(self)
                self.last_state = transport.state
                return
        if self.web is not None:
            self.web = None
            self.available = False
            self.changed(self)
        player = getattr(transport, 'mpv', None)
        if player is not self.player:
            self.player = player
            self.available = player is not None
            self._apply()

    def _apply(self):
        if self.web is not None:
            self.web.set_player_volume(0. if self.muted else self.volume * self.gain)
        elif self.player is not None:
            try:
                self.player.command_async('set', 'volume', str(self.volume * self.gain * 100))
                self.player.command_async('set', 'mute', 'yes' if self.muted else 'no')
            except RuntimeError:
                self.player = None
                self.available = False
        self.changed(self)

    def set_volume(self, value):
        self.initialized = True
        self.volume = max(0., min(1., value))
        self._apply()

    def toggle_mute(self):
        self.muted = not self.muted
        self._apply()

    def set_ducking(self, gain):
        self.gain = max(0., min(1., gain))
        self._apply()

    def flush(self):
        pass

    def close(self):
        self.web = self.player = self.current = self.changed = None


def landscape(display):
    """Prefer the primary landscape screen, retaining portrait-only setups."""
    primary = display.get_primary_monitor()
    screens = [display.get_monitor(i) for i in range(display.get_n_monitors())]
    for screen in [primary, *screens]:
        if screen:
            rect = screen.get_geometry()
            if rect.width >= rect.height:
                return screen
    return primary or (screens[0] if screens else None)
