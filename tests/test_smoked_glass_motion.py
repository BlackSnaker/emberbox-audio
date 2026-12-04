import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from smoked_glass import GlassMotion


STEP = 1 / 60


def audio():
    return SimpleNamespace(playing=True, source='apple-music', title='First',
                           meter=SimpleNamespace(last_sample=0., beat_grid_at=0., beat_grid=None))


def advance(motion, host, now, bpm, level):
    meter = host.meter
    meter.last_sample = meter.beat_grid_at = now
    meter.rms_level = level
    meter.levels = (level,) * 9
    meter.beat_grid = dict(bpm=bpm, period=60 / bpm, phase=0., confidence=.95)
    motion.advance(host, now, STEP)


class SmokedGlassMotionTests(unittest.TestCase):
    def test_tempo_and_energy_shape_continuous_bounded_movement(self):
        slow, fast, quiet = (GlassMotion() for _ in range(3))
        hosts = [audio() for _ in range(3)]
        for frame in range(360):
            now = frame * STEP
            for motion, host, bpm, level in zip((slow, fast, quiet), hosts, (90, 150, 150), (.8, .8, .15)):
                previous = motion.offset
                advance(motion, host, now, bpm, level)
                self.assertLess(max(map(abs, motion.offset)), .032, 'Glass moved outside its overscan')
                self.assertLess(math.dist(previous, motion.offset), .006, 'An accent jumped between frames')
        before = [motion.drift for motion in (slow, fast, quiet)]
        for motion, host, bpm, level in zip((slow, fast, quiet), hosts, (90, 150, 150), (.8, .8, .15)):
            advance(motion, host, 6., bpm, level)
        speeds = [(motion.drift - start) % math.tau for motion, start in zip((slow, fast, quiet), before)]
        self.assertGreater(speeds[1], speeds[0] * 1.3)
        self.assertGreater(speeds[1], speeds[2])

    def test_song_change_and_pause_preserve_the_drift_without_a_stale_beat(self):
        motion, host = GlassMotion(), audio()
        for frame in range(180):
            advance(motion, host, frame * STEP, 120, .7)
        self.assertEqual(motion.rhythm.timing.bpm, 120)
        previous = motion.offset
        host.title = 'Next'
        motion.advance(host, 3., STEP)
        self.assertIsNone(motion.rhythm.timing.bpm)
        self.assertLess(math.dist(previous, motion.offset), .006)

        host.playing = False
        for frame in range(1, 481):
            motion.advance(host, 3. + frame * STEP, STEP)
        self.assertIsNone(motion.rhythm.meter)
        self.assertLess(motion.optics.values[0], .001)
        start = motion.drift
        motion.advance(host, 11. + STEP, STEP)
        self.assertAlmostEqual((motion.drift - start) % math.tau, math.tau * STEP / 37, places=4)
