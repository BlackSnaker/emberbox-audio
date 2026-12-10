"""The vinyl room's equipment and interior picker."""
from dataclasses import dataclass
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

from cover_pause_paint import rounded
from record_turntable import TurntablePaint, asset_path
from room_atmospheres import DEFAULT_ROOM, ROOMS
from source_picker import text


@dataclass(frozen=True)
class Deck:
    title: str
    description: tuple[str, str]
    author: str = ''
    source: str = ''


DECKS = {
    'classic': Deck('Ember Classic',
        ('A walnut chassis with amber tubes set into the front panel.',
         'Ореховый корпус с янтарными лампами, утопленными в переднюю панель.')),
    'studio': Deck('Vinyl Record Player',
        ('A mint suitcase deck with rounded corners and original metal fittings.',
         'Мятный проигрыватель с округлым корпусом и оригинальной металлической фурнитурой.'),
        'drewetkorobkin', 'https://sketchfab.com/3d-models/vinyl-record-player-bd082df3848d4cf39bfc9f60820e6d30'),
    'portable': Deck('Sound Burger',
        ('The yellow body stands on end, with the spinning record facing the room.',
         'Жёлтый корпус стоит на торце, а пластинка обращена к слушателю.'),
        'vfrckkkf', 'https://sketchfab.com/3d-models/sound-burger-ed40ed377d654d8e833ade0950f17162'),
    'retro': Deck('Philips GF-623',
        ('Orange speakers and a pair of linked faders on the original control panel.',
         'Оранжевые колонки и пара синхронных ползунков на штатной панели.'),
        'AleixoAlonso', 'https://sketchfab.com/3d-models/record-player-philips-gf-623-d8c332152d8841e8b0122bc483682434'),
}


class RoomChoices:
    def __init__(self, path):
        self.path = Path(path)
        self.deck, self.room = 'classic', DEFAULT_ROOM
        try:
            if self.path.stat().st_size > 8192:
                return
            data = json.loads(self.path.read_text())
            deck, room = data.get('deck'), data.get('room')
            if isinstance(deck, str) and deck in DECKS:
                self.deck = deck
            if isinstance(room, str) and room in ROOMS:
                self.room = room
        except (OSError, ValueError, AttributeError):
            pass

    def save(self, deck, room):
        if (deck, room) == (self.deck, self.room):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(mode='w', dir=self.path.parent, delete=False) as handle:
                temporary = Path(handle.name)
                json.dump({'deck': deck, 'room': room}, handle)
            temporary.replace(self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        self.deck, self.room = deck, room


CSS = b'''
.room-showroom { background-color: rgba(14,12,12,.90);
  background-image: linear-gradient(134deg,rgba(49,33,24,.82),rgba(17,21,24,.88) 65%,rgba(25,27,30,.95)); }
.room-showroom .showroom-panel { padding: 22px 26px; border-radius: 25px;
  color: #f0dfc7; border: 1px solid rgba(228,196,157,.27);
  background-image: linear-gradient(139deg,rgba(64,51,43,.98),rgba(30,28,30,.99) 44%,rgba(25,31,34,.99));
  box-shadow: inset 0 1px rgba(255,235,199,.12),0 12px 38px rgba(0,0,0,.4); }
.room-showroom .showroom-title { font-size: 30px; font-weight: bold; color: #f6e5cb; }
.room-showroom .showroom-muted { color: #cbbba5; font-size: 12px; }
.room-showroom .showroom-card-title { color: #f1dbc0; font-size: 16px; font-weight: bold; }
.room-showroom .showroom-state { color: #e8bc83; font-size: 11px; font-weight: bold; }
.ember-stage .room-showroom .showroom-tabs button, .room-showroom .showroom-tabs button {
  color: #d3c3ae; background-color: #272626;
  background-image: linear-gradient(150deg,rgba(244,221,197,.10),rgba(255,255,255,0));
  border: 1px solid rgba(238,211,179,.20); border-radius: 9px;
  padding: 7px 14px; box-shadow: inset 0 1px rgba(255,239,213,.08);
  text-shadow: none; }
.ember-stage .room-showroom .showroom-tabs button:checked, .room-showroom .showroom-tabs button:checked {
  color: #ffe4ba; border-color: rgba(232,181,114,.45); background-color: #4a3a2a; }
.room-showroom scrolledwindow, .room-showroom viewport { background: transparent; padding: 0; border: none; }
.ember-stage .room-showroom button.showroom-card, .room-showroom button.showroom-card {
  min-width: 0; min-height: 0; padding: 11px; border-radius: 17px;
  color: #ebd7b8; border: 1px solid rgba(234,209,176,.14);
  background-image: linear-gradient(141deg,rgba(246,227,207,.08),rgba(82,73,71,.13));
  box-shadow: inset 0 1px rgba(245,226,194,.06),0 4px 10px rgba(0,0,0,.16);
  transition: background-color 160ms ease-out, border-color 160ms ease-out; }
.ember-stage .room-showroom button.showroom-card:hover, .room-showroom button.showroom-card:hover {
  border-color: rgba(233,203,162,.46); background-color: rgba(226,185,126,.055); }
.ember-stage .room-showroom button.showroom-card:checked, .room-showroom button.showroom-card:checked {
  border-color: rgba(255,202,130,.65); background-color: rgba(191,133,61,.19);
  box-shadow: inset 0 1px rgba(255,232,189,.18),0 4px 16px rgba(0,0,0,.26); }
.room-showroom button:focus { outline: 1px solid #f1cb98; outline-offset: -3px; }
.room-showroom button.showroom-credit { font-size: 11px; padding: 2px 6px; min-height: 19px; }
.room-showroom button.showroom-credit label { color: #d3b489; }
'''


def label(value, style, wrap=False):
    item = Gtk.Label(label=value, xalign=0)
    item.get_style_context().add_class(style)
    if wrap:
        item.set_line_wrap(True)
        item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        item.set_width_chars(1)
    return item


class RoomShowroom(Gtk.EventBox):
    def __init__(self, choices, changed, drawing):
        super().__init__()
        self.choices, self.changed, self.drawing = choices, changed, drawing
        self.origin = None
        self.syncing = False
        self.get_style_context().add_class('room-showroom')
        self.set_no_show_all(True)
        self.set_halign(Gtk.Align.FILL)
        self.set_valign(Gtk.Align.FILL)
        inset = Gtk.Overlay()
        inset.add(Gtk.Box())
        self.add(inset)
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        panel.get_style_context().add_class('showroom-panel')
        inset.add_overlay(panel)
        inset.connect('get-child-position', self.fit, panel)

        title_row = Gtk.Box(spacing=16)
        title_row.pack_start(label(text('Vinyl showroom', 'Виниловый шоурум'), 'showroom-title'), True, True, 0)
        self.done = Gtk.Button(label=text('Done', 'Готово'), valign=Gtk.Align.CENTER)
        self.done.get_style_context().add_class('stage-quiet')
        self.done.connect('clicked', lambda *_: self.close())
        title_row.pack_end(self.done, False, False, 0)
        panel.pack_start(title_row, False, False, 0)

        self.sections = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                                  transition_duration=180, hhomogeneous=True, vhomogeneous=False)
        tabs = Gtk.StackSwitcher(stack=self.sections, halign=Gtk.Align.START)
        tabs.get_style_context().add_class('showroom-tabs')
        panel.pack_start(tabs, False, False, 0)
        panel.pack_start(self.sections, True, True, 0)

        self.cards = {'deck': {}, 'room': {}}
        self.galleries = {}
        self.gallery_width = 0
        self.arrange_idle = 0
        self.add_section('deck', text('Turntables', 'Проигрыватели'), DECKS)
        self.add_section('room', text('Interiors', 'Интерьеры'), ROOMS)
        self.notice = label('', 'showroom-muted', wrap=True)
        panel.pack_end(self.notice, False, False, 0)
        self.connect('size-allocate', self.resize_galleries)
        self.connect('destroy', self.clear_arrange)
        inset.show_all()

    def clear_arrange(self, *_):
        if self.arrange_idle:
            GLib.source_remove(self.arrange_idle)
            self.arrange_idle = 0

    def resize_galleries(self, _widget, allocation):
        if self.gallery_width == allocation.width:
            return
        self.gallery_width = allocation.width
        if not self.arrange_idle:
            self.arrange_idle = GLib.idle_add(self.arrange)

    def arrange(self):
        self.arrange_idle = 0
        for grid, cards in self.galleries.values():
            columns = len(cards) if self.gallery_width >= 900 else (
                2 if self.gallery_width >= 490 else 1)
            for index, card in enumerate(cards):
                row, column = divmod(index, columns)
                for prop, value in (('left-attach', column), ('top-attach', row)):
                    if grid.child_get_property(card, prop) != value:
                        grid.child_set_property(card, prop, value)
        return GLib.SOURCE_REMOVE

    def fit(self, overlay, widget, allocation, panel):
        if widget is not panel:
            return False
        width, height = overlay.get_allocated_width(), overlay.get_allocated_height()
        allocation.width = min(1380, max(1, width - 48))
        allocation.height = min(490, max(1, height - 38))
        allocation.x = (width - allocation.width) // 2
        allocation.y = (height - allocation.height) // 2
        return True

    def preview(self, group, identifier, option):
        if group == 'room':
            picture = None
            path = asset_path(option.image)
            if path:
                try:
                    picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 720, -1, True)
                except GLib.Error:
                    pass
            def paint_room(cr):
                if picture is None:
                    return
                width, height = image.get_allocated_width(), image.get_allocated_height()
                scale = max(width / picture.get_width(), height / picture.get_height())
                w, h = picture.get_width() * scale, picture.get_height() * scale
                image.c.cairo_save(cr)
                rounded(image.c, cr, 0, 0, width, height, 10)
                image.c.cairo_clip(cr)
                image.paint_pixbuf(cr, picture, (width - w) / 2, (height - h) / 2, w, h)
                image.c.cairo_restore(cr)
            image = self.drawing(paint_room)
            image.set_size_request(155, 155)
            return image
        surface = self.drawing(lambda cr: renderer.paint_deck_preview(
            cr, surface.get_allocated_width(), surface.get_allocated_height(), identifier))
        renderer = TurntablePaint(surface)
        surface.set_size_request(155, 155)
        surface.connect('destroy', lambda *_: renderer.clear())
        return surface

    def add_section(self, group, title, options):
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                    vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=12, row_spacing=12,
                        valign=Gtk.Align.START)
        children = []
        self.galleries[group] = grid, children
        scroll.add(grid)
        self.sections.add_titled(scroll, group, title)
        for identifier, option in options.items():
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            button = Gtk.ToggleButton()
            button.get_style_context().add_class('showroom-card')
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            content.set_size_request(151, -1)
            name = option.title if group == 'deck' else text(*option.title)
            description = text(*option.description)
            content.pack_start(self.preview(group, identifier, option), False, False, 0)
            content.pack_start(label(name, 'showroom-card-title', wrap=True), False, False, 0)
            content.pack_start(label(description, 'showroom-muted', wrap=True), True, True, 0)
            status = label('', 'showroom-state')
            content.pack_end(status, False, False, 0)
            button.add(content)
            accessible = button.get_accessible()
            accessible.set_name(name)
            accessible.set_description(description)
            button.connect('clicked', self.choose, group, identifier)
            body.pack_start(button, True, True, 0)
            self.cards[group][identifier] = button, status
            if group == 'deck' and option.source:
                link = Gtk.LinkButton(uri=option.source, label=option.author + ' ↗', halign=Gtk.Align.START)
                link.get_style_context().add_class('showroom-credit')
                link.get_accessible().set_description(text('Sketchfab model · CC BY 4.0', 'Модель Sketchfab · CC BY 4.0'))
                body.pack_end(link, False, False, 0)
            elif group == 'deck':
                credit = label('Ember', 'showroom-muted')
                credit.set_margin_start(6)
                credit.set_size_request(-1, 25)
                body.pack_end(credit, False, False, 0)
            grid.attach(body, len(children), 0, 1, 1)
            children.append(body)

    def sync(self):
        self.syncing = True
        try:
            for group, cards in self.cards.items():
                active = getattr(self.choices, group)
                for identifier, (button, status) in cards.items():
                    selected = identifier == active
                    button.set_active(selected)
                    status.set_text(text('✓ Selected', '✓ Выбрано') if selected else text('Select', 'Выбрать'))
        finally:
            self.syncing = False

    def choose(self, _button, group, identifier):
        if self.syncing:
            return
        deck = identifier if group == 'deck' else self.choices.deck
        room = identifier if group == 'room' else self.choices.room
        self.notice.set_text('')
        try:
            self.choices.save(deck, room)
        except OSError:
            self.notice.set_text(text('Could not save your selection.', 'Не удалось сохранить выбор.'))
        else:
            self.changed(self.choices.deck, self.choices.room)
        self.sync()

    def open(self, origin):
        self.origin = origin
        self.notice.set_text('')
        self.sync()
        self.show()
        self.done.grab_focus()

    def close(self, restore_focus=True):
        self.hide()
        if restore_focus and self.origin and self.origin.get_mapped():
            self.origin.grab_focus()
        self.origin = None

    def handle_key(self, event):
        name = Gdk.keyval_name(event.keyval)
        if name == 'Escape':
            self.close()
            return True
        if name in ('Tab', 'ISO_Left_Tab'):
            backwards = name == 'ISO_Left_Tab' or event.state & Gdk.ModifierType.SHIFT_MASK
            direction = Gtk.DirectionType.TAB_BACKWARD if backwards else Gtk.DirectionType.TAB_FORWARD
            if not self.child_focus(direction):
                self.get_toplevel().set_focus(None)
                self.child_focus(direction)
            return True
        return False
