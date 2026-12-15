"""Podcast viewing room and its in-app floating/expanded video modes."""
from gi.repository import Gtk, Gdk, GLib, Pango
from source_picker import text

CSS = b"""
.ember-stage .pod-room { color: #fff1dc; }
.ember-stage .pod-room frame, .ember-stage .pod-room frame > border,
.ember-stage .pod-room scrolledwindow, .ember-stage .pod-room viewport,
.ember-stage .pod-room scrollbar, .ember-stage .pod-room scrollbar trough {
 background: transparent; border: 0; box-shadow: none;
}
.ember-stage .pod-room scrollbar slider {
 background: rgba(235,197,143,.32); border: none; min-width: 4px; border-radius: 6px;
}
.ember-stage .pod-room entry, .ember-stage .pod-room entry:focus,
.ember-stage .pod-room entry:hover {
 background: #101113; color: #ffefd5; caret-color: #efbd70; border-radius: 16px;
 padding: 6px 12px; border: 1px solid rgba(246,205,158,.19);
 box-shadow: inset 0 2px 6px rgba(0,0,0,.42);
}
.ember-stage .pod-room entry:focus { border-color: #c19558; }
.ember-stage .pod-room entry image { color: #d7bc93; }
.ember-stage .pod-room entry selection { background: #785638; color: #fff2d6; }
.ember-stage .pod-room button.stage-quiet, .ember-stage .pod-room button.podcast-info-button {
 background: linear-gradient(155deg,#302b26,#1b1b1d); color:#f6e1c4;
 border: 1px solid rgba(241,210,165,.23); border-radius: 18px;
 padding: 7px 14px; box-shadow: inset 0 1px rgba(255,244,220,.10); text-shadow: none;
}
.ember-stage .pod-room button.stage-quiet:hover, .ember-stage .pod-room button.stage-quiet:focus,
.ember-stage .pod-room button.podcast-info-button:hover {
 background: #3a3023; border-color: rgba(252,193,111,.58); color:#ffd089;
}
.ember-stage .pod-room .pod-rail button.active .podcast-muted { color:#efbd76; }

.ember-stage .pod-film {
 background-color: #090909; border-radius: 23px;
}
.ember-stage .pod-tools {
 background-color: rgba(15,13,12,.78); border-radius: 20px; padding: 3px 7px;
 border: 1px solid rgba(255,234,201,.5); box-shadow: inset 1px 2px 4px rgba(255,255,255,.32);
}
.ember-stage .pod-tools button {
 background: transparent; border: 0; color: #fff3da; box-shadow:none;
 min-width: 24px; min-height: 24px; padding: 3px 6px;
}
.ember-stage .pod-tools button:hover { color: #ffc471; }
.ember-stage .pod-rail {
 background: rgba(22,20,19,.78); border-radius: 19px;
 border: 1px solid rgba(242,218,180,.20); padding: 13px;
}
.ember-stage .pod-rail button.pod-item {
 background: transparent; border: 1px solid transparent; border-bottom-color: rgba(255,255,255,.09);
 padding: 8px; border-radius: 10px; box-shadow: none; color: #fff0da;
}
.ember-stage .pod-rail button.pod-item:hover { background: rgba(239,185,111,.09); }
.ember-stage .pod-rail button.pod-item.active {
 background: rgba(191,126,56,.19); border-color: rgba(248,191,110,.48);
}
.ember-stage .pod-head { font-size: 24px; font-weight: bold; color: #fff0da; }
.ember-stage .pod-cinema { background: #070707; }
"""


def label(value, style):
    widget = Gtk.Label(label=value, xalign=0, ellipsize=Pango.EllipsizeMode.END)
    widget.get_style_context().add_class(style)
    return widget


class PodcastScreen(Gtk.Box):
    def __init__(self, view):
        super().__init__(spacing=18)
        self.get_style_context().add_class('pod-room')
        self.view = view
        self.mode = 'inline'
        self.behind = []
        self.active_id = None
        self.rows = []
        self.queue = None
        self.left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        self.pack_start(self.left, True, True, 0)
        self.back = view.button('', view.leave_video)
        self.back.set_halign(Gtk.Align.START)
        self.left.pack_start(self.back, False, False, 0)
        self.slot = Gtk.AspectFrame(ratio=16/9, obey_child=False, shadow_type=Gtk.ShadowType.NONE)
        self.left.pack_start(self.slot, True, True, 0)
        self.film = Gtk.Overlay()
        self.film.get_style_context().add_class('pod-film')
        self.slot.add(self.film)
        target = Gtk.EventBox()
        target.set_visible_window(False)
        target.connect('button-press-event', self.click)
        self.film.add(target)
        from podcast_video import VideoPicture
        self.picture = VideoPicture()
        self.film.add_overlay(self.picture)
        self.film.set_overlay_pass_through(self.picture, True)
        self.message = label('', 'podcast-section')
        self.message.set_halign(Gtk.Align.CENTER)
        self.film.add_overlay(self.message)
        self.film.set_overlay_pass_through(self.message, True)
        tools = Gtk.Box(halign=Gtk.Align.END, valign=Gtk.Align.END, margin=14)
        tools.get_style_context().add_class('pod-tools')
        self.film.add_overlay(tools)
        for icon, hint, action in (
                ('media-playback-pause-symbolic', text('Play / pause','Пауза / продолжить'),self.toggle),
                ('media-view-subtitles-symbolic', text('Cycle subtitles if available','Субтитры, если есть'),self.subtitles),
                ('view-restore-symbolic', text('Mini player','Мини-плеер'),lambda: self.switch('mini')),
                ('view-fullscreen-symbolic', text('Full screen','На весь экран'),lambda: self.switch('full'))):
            button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
            button.set_tooltip_text(hint)
            button.get_accessible().set_name(hint)
            button.connect('clicked', lambda _, cb=action: cb())
            tools.pack_start(button, False, False, 0)
            if action == self.toggle:
                self.play_button = button
        footer = Gtk.Box(spacing=10)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
        self.title = label('', 'pod-head')
        self.author = label('', 'podcast-muted')
        words.pack_start(self.title,False,False,0)
        words.pack_start(self.author,False,False,0)
        footer.pack_start(words,True,True,0)
        footer.pack_start(view.button(text('Audio only','Только звук'),self.listen),False,False,0)
        self.notes = view.info_button('ⓘ', self.info)
        footer.pack_start(self.notes,False,False,0)
        self.left.pack_start(footer,False,False,0)
        self.rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.rail.get_style_context().add_class('pod-rail')
        self.pack_start(self.rail, False, False, 0)
        self.rail.pack_start(label(text('Episodes','Выпуски'),'podcast-section'),False,False,0)
        self.search = Gtk.SearchEntry(placeholder_text=text('Find an episode','Найти выпуск'))
        self.search.connect('search-changed', self.filter_rows)
        self.rail.pack_start(self.search,False,False,0)
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.rail.pack_start(self.scroll,True,True,0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.scroll.add(self.list)
        self.rail.pack_end(view.button(text('All episodes  ›','Все выпуски  ›'),view.leave_video),False,False,0)
        self.connect('size-allocate',self.layout)
        self.film.connect('map',self.mapped)
        self.switching = False
        self.film.connect('unmap',self.unmapped)
        self.tick = 0
        self.paused = None
        self.show_all()
        self.hide()
        self.set_no_show_all(True)

    @property
    def audio(self):
        return self.view.host.podcast_audio

    def layout(self, widget, area):
        width = min(540, max(260, round(area.width*.325)))
        if self.rail.get_size_request().width != width:
            self.rail.set_size_request(width,-1)

    def toggle(self):
        self.audio.action('transport',action='toggle')

    def subtitles(self):
        if self.audio.mpv:
            self.audio.mpv.command_async('cycle','sid')

    def info(self, anchor):
        self.view.open_reader(anchor,self.audio.current,text('Episode notes','О выпуске'))

    def click(self, widget, event):
        if event.button == 1 and event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self.switch('full')
        return True

    def listen(self):
        self.audio.set_video(False)
        self.view.leave_video()

    def switch(self, mode):
        if mode == self.mode:
            mode = 'inline'
        root = self.view.get_toplevel().get_child()
        if not isinstance(root,Gtk.Overlay):
            return
        self.switching = True
        self.film.get_parent().remove(self.film)
        self.mode = mode
        self.picture.cinema = mode == "full"
        if self.picture.cinema:
            # Skip compositing the entire music UI underneath opaque fullscreen video.
            self.behind = [child for child in root.get_children() if child.get_mapped()]
            for child in self.behind:
                child.set_child_visible(False)
        else:
            for child in self.behind:
                child.set_child_visible(True)
            self.behind = []
        mini = mode == 'mini'
        self.film.set_halign(Gtk.Align.END if mini else Gtk.Align.FILL)
        self.film.set_valign(Gtk.Align.END if mini else Gtk.Align.FILL)
        self.film.set_size_request(384 if mini else -1,216 if mini else -1)
        self.film.set_margin_bottom(210 if mini else 0)
        self.film.set_margin_end(48 if mini else 0)
        if mode == 'inline':
            self.slot.add(self.film)
        else:
            root.add_overlay(self.film)
        if mode == 'full':
            self.film.get_style_context().add_class('pod-cinema')
        else:
            self.film.get_style_context().remove_class('pod-cinema')
        self.view.video_layout(not mini)
        self.film.show()
        self.switching = False

    def mapped(self,*_):
        if not self.tick:
            self.tick = self.film.add_tick_callback(self.paint)

    def unmapped(self,*_):
        if self.tick:
            self.film.remove_tick_callback(self.tick)
            self.tick = 0
        if self.audio and not self.switching:
            self.audio.resize_video(None)

    def update_item(self, item):
        self.active_id = item['id']
        self.picture.clear()
        self.title.set_text(item['title'])
        self.title.set_tooltip_text(item['title'])
        self.author.set_text(item.get('artist',''))
        self.notes.set_visible(bool(item.get('description')))
        self.back.set_label('‹  '+text('Podcasts','Подкасты'))
        for button, value, meta in self.rows:
            active = value['id'] == self.active_id
            context = button.get_style_context()
            (context.add_class if active else context.remove_class)('active')
            seconds = int(value.get('duration_ms') or 0)//1000
            meta.set_text(text('Now playing','Сейчас играет') if active else
                          (f'{seconds//60}:{seconds%60:02}' if seconds else value.get('artist','')))

    def filter_rows(self,*_):
        query = self.search.get_text().strip().casefold()
        for button, item, _meta in self.rows:
            button.set_visible(query in item['title'].casefold())

    def populate(self, episodes):
        if self.queue is episodes:
            return
        self.queue = episodes
        self.search.set_text('')
        for child in self.list.get_children():
            child.destroy()
        self.rows.clear()
        for value in episodes:
            button = Gtk.Button()
            button.get_style_context().add_class('pod-item')
            button.set_tooltip_text(value['title'])
            row = Gtk.Box(spacing=10)
            cover = Gtk.Image()
            self.view.artwork.load(cover,value.get('image',''),58,9)
            row.pack_start(cover,False,False,0)
            words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5,valign=Gtk.Align.CENTER)
            title = label(value['title'],'podcast-row-title')
            title.set_line_wrap(True)
            title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            title.set_lines(2)
            words.pack_start(title,False,False,0)
            meta = label('','podcast-muted')
            words.pack_start(meta,False,False,0)
            row.pack_start(words,True,True,0)
            button.add(row)
            button.connect('clicked',lambda _,item=value:self.view.activate_item(item, queue=self.queue))
            self.list.pack_start(button,False,False,0)
            self.rows.append((button,value,meta))
        self.list.show_all()
        self.scroll.get_vadjustment().set_value(0)

    def paint(self,*_):
        player = self.audio
        item = player.current or {}
        if not player.enabled or not item.get('video') or item.get('audio_only'):
            self.view.leave_video()
            return False
        if item['id'] != self.active_id:
            self.update_item(item)
        if self.paused != player.paused:
            self.paused = player.paused
            icon = 'media-playback-start-symbolic' if self.paused else 'media-playback-pause-symbolic'
            self.play_button.get_image().set_from_icon_name(icon,Gtk.IconSize.BUTTON)
        w,h = self.film.get_allocated_width(),self.film.get_allocated_height()
        if w<32 or h<32:
            return True
        player.resize_video((w,h))
        surface = player.surface
        frame = surface.latest if surface else None
        if frame is not None and self.picture.frame is not frame:
            self.picture.set_frame(frame)
        if player.failed or player.error or (surface and surface.failed):
            message = player.error or text('Video unavailable','Видео недоступно')
        else:
            message = '' if frame is not None else text('Loading video…','Загружаю видео…')
        if self.message.get_text()!=message:
            self.message.set_text(message)
        return True
