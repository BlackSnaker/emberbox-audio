"""The day mix opens in one shared fullscreen page."""
import math

from gi.repository import Gtk

from daily_mix import DailyMix
from listening_library import button, label, scroll
from profile_art import ProfileArt, gradient
from source_picker import text
from track_list import RecordList, RecordRow

CSS = b'''
.ember-stage .daily-mix { padding: 2px; }
.ember-stage .daily-words { padding: 24px; }
.ember-stage .daily-title { color: #fff0d9; font-size: 34px; font-weight: bold; }
.ember-stage .daily-note { color: #f0dfc8; font-size: 13px; }
'''

MESSAGES = {
    'building': ('Finding your next tracks…', 'Подбираю новые треки…'),
    'history': ('Listen to a few tracks to give your mix a starting point.',
                'Послушай несколько треков, чтобы у микса появилась основа.'),
    'empty': ('No new tracks with enough genre evidence yet.',
              'Пока не нашлось новых треков с подходящими жанрами.'),
    'exhausted': ('No more matching tracks right now. Your current mix is here.',
                  'Других подходящих треков пока нет. Твой микс на месте.'),
    'error': ('The music source did not respond. Try again.',
              'Музыкальный источник не ответил. Попробуй ещё раз.'),
    'unsupported': ('Choose a source that plays tracks in Ember.',
                    'Выбери источник, который играет внутри Ember.'),
}


class MixArt(ProfileArt):
    def __init__(self):
        super().__init__('mix', sleeves=True)
        self.progress = 1.
        self.clock = 0
        self.connect('unmap', lambda *_: self.finish())

    def animate(self):
        self.finish()
        if not self.get_mapped() or not self.get_settings().get_property('gtk-enable-animations'):
            return
        self.progress = 0.
        start = None

        def step(_widget, clock):
            nonlocal start
            now = clock.get_frame_time()
            if start is None:start = now
            self.progress = min(1., (now - start) / 1_650_000)
            self.queue_draw()
            if self.progress < 1.:return True
            self.clock = 0
            return False

        self.clock = self.add_tick_callback(step)

    def finish(self):
        if self.clock:
            self.remove_tick_callback(self.clock)
            self.clock = 0
        self.progress = 1.
        self.queue_draw()

    def paint_sleeves(self, cr, width, height):
        c = self.c
        turn = self.progress
        eased = 1 - (1 - turn) ** 3
        x, y = width * .76, height * .48
        edge = min(height * .43, width * .20)
        c.cairo_save(cr)
        c.cairo_translate(cr, x - (1 - eased) * width * .09, y + (1 - eased) * height * .12)
        c.cairo_scale(cr, 1., .64 + .36 * eased)
        c.cairo_arc(cr, 0, 0, edge, 0, math.tau)
        c.cairo_set_source_rgba(cr, .037, .025, .04, .94)
        c.cairo_fill(cr)
        for fraction in (.36, .44, .53, .61, .70, .79, .88, .97):
            c.cairo_arc(cr, 0, 0, edge * fraction, 0, math.tau)
            c.cairo_set_line_width(cr, .8)
            c.cairo_set_source_rgba(cr, .91, .65, .42, .25)
            c.cairo_stroke(cr)
        c.cairo_save(cr)
        c.cairo_arc(cr, 0, 0, edge * .29, 0, math.tau)
        c.cairo_clip(cr)
        if self.covers[0] is not None:
            c.cairo_rotate(cr, (eased - 1) * 2.2)
            band = edge * .31
            self.paint_pixels(cr, self.covers[0], -band, -band, 2 * band, 2 * band)
        else:
            c.cairo_set_source_rgba(cr, .58, .34, .18, 1.)
            c.cairo_paint(cr)
        c.cairo_restore(cr)
        c.cairo_arc(cr, 0, 0, edge * .032, 0, math.tau)
        c.cairo_set_source_rgba(cr, .06, .035, .031, 1.)
        c.cairo_fill(cr)
        c.cairo_set_line_width(cr, 2.)
        c.cairo_set_source_rgba(cr, 1., .71, .35, .45)
        c.cairo_arc(cr, 0, 0, edge * .97, turn * math.tau, turn * math.tau + 1.4)
        c.cairo_stroke(cr)
        c.cairo_restore(cr)
        if any(self.covers):
            c.cairo_save(cr)
            c.cairo_translate(cr, (1 - eased) * width * .08, (1 - eased) * height * .12)
            c.cairo_translate(cr, width * .32, height * .08)
            c.cairo_scale(cr, .67, .82)
            super().paint_sleeves(cr, width, height, vinyl=False)
            c.cairo_restore(cr)
        if turn < 1.:
            position = (turn * 1.24 - .12) * width
            sheen = gradient(c, position - 130, 0, position + 130, height * .25, (
                (0., 1., .74, .44, 0.), (.52, 1., .8, .57, .15 * math.sin(math.pi * turn)),
                (1., 1., .74, .44, 0.),
            ))
            c.cairo_set_source(cr, sheen)
            c.cairo_rectangle(cr, 0, 0, width, height)
            c.cairo_fill(cr)
            c.cairo_pattern_destroy(sheen)


class DailyMixView(Gtk.Box):
    def __init__(self, dj, artwork, back, open_artist):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.get_style_context().add_class('daily-mix')
        self.mix = DailyMix(dj)
        self.dj, self.artwork, self.open_artist = dj, artwork, open_artist
        self.stamp = None
        self.width = 1000
        self.inputs = [Gtk.Image() for _ in range(3)]

        toolbar = Gtk.Box(spacing=10)
        toolbar.pack_start(button(text('‹ Back','‹ Назад'), back), False, False, 0)
        self.refresh = button(text('Refresh mix ↻','Обновить микс ↻'), lambda: self.prepare(refresh=True))
        toolbar.pack_end(self.refresh, False, False, 0)
        self.pack_start(toolbar, False, False, 0)

        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        hero = self.hero = Gtk.Overlay()
        hero.set_size_request(1, 228)
        self.art = MixArt()
        hero.add(self.art)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9,
                        valign=Gtk.Align.CENTER, halign=Gtk.Align.START)
        words.get_style_context().add_class('daily-words')
        words.pack_start(label(text('Daily mix','Микс дня'), 'daily-title'), False, False, 0)
        self.note = label('', 'daily-note', 34)
        words.pack_start(self.note, False, False, 0)
        self.play = button(text('▶ Listen','▶ Слушать'), self.play_at, 'stage-accent')
        self.play.set_halign(Gtk.Align.START)
        words.pack_start(self.play, False, False, 0)
        hero.add_overlay(words)
        self.body.pack_start(hero, False, False, 0)
        self.table = None
        self.scroll = scroll(self.body)
        self.pack_start(self.scroll, True, True, 0)
        self.art.connect('map', lambda *_: self.art.animate())

    def prepare(self, *, refresh=False):
        self.dj.enable_memory()
        self.mix.prepare(self.dj.host.source, self.render, refresh=refresh)

    def play_at(self, uri=None):
        items = self.mix.visible_items()
        if self.mix.source != self.dj.host.source or not items:return
        item = next((value for value in items if value['uri'] == uri), None) if uri else items[0]
        if item:self.dj.music.play_now(item, items)

    def render(self):
        status = self.mix.status
        items = self.mix.visible_items()
        self.play.set_sensitive(bool(items))
        self.refresh.set_sensitive(status not in ('building','unsupported'))
        self.note.set_text(text(*MESSAGES[status]) if status in MESSAGES else
                           text(f'{len(items)} tracks · from your listening',f'Треков: {len(items)} · по твоим прослушиваниям'))
        stamp = self.mix.source, tuple(item['uri'] for item in items)
        if status == 'building' or stamp != self.stamp:self.art.animate()
        if stamp == self.stamp:return
        self.stamp = stamp
        if self.table:
            self.table.destroy()
            self.table = None
        for index, image in enumerate(self.inputs):
            image._art_token = None
            self.art.set_cover(index, None)
            if index < len(items) and items[index].get('image'):
                self.artwork.load(image, items[index]['image'], 240, 0, high_quality=True,
                                  on_loaded=lambda pixbuf, n=index: self.art.set_cover(n, pixbuf))
        if items:
            self.table = RecordList(action_count=0)
            for index, item in enumerate(items):
                self.table.append(RecordRow(item, index, self.mix.source, self.artwork,
                                             lambda uri=item['uri']: self.play_at(uri),
                                             lambda v=item: self.open_artist(v), []))
            self.body.pack_start(self.table, False, False, 0)
            self.table.resize(self.width)
            self.table.show_all()
        self.scroll.get_vadjustment().set_value(0)

    def resize(self, width, height):
        self.width = width
        self.hero.set_size_request(1, 180 if height < 740 else 228)
        if self.table:self.table.resize(width)

    def close(self):
        self.mix.close()
        for image in self.inputs:image.destroy()
