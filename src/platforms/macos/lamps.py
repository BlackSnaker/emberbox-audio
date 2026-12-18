"""Decorative filament motion for WebKit, kept separate from measured PCM."""
from math import sin, sqrt


def glow(sound, now):
    if sound.muted or not sound.available or sound.volume <= 0:
        return (0.,) * 9
    gain = sqrt(sound.volume * sound.gain)
    pulse = .48 + .13*sin(5.3*now) + .08*sin(9.7*now)
    return tuple(gain * (pulse + .16*sin(3.7*now + i*1.25)
                         + .09*sin((8.1 + .43*i)*now + i)) for i in range(9))
