"""A bounded desktop podcast library with independent provider selection."""
from concurrent.futures import ThreadPoolExecutor
from time import monotonic

from gi.repository import GLib, Gtk, Pango, GdkPixbuf, Gdk

from podcast_screen import PodcastScreen, CSS as VIDEO_CSS
from podcast_catalog import APPLE, PROVIDERS, PodcastCatalog, spotify_episode_url
from podcast_discovery import CATEGORIES, LANGUAGES, PodcastDiscovery, preferences, save_preferences, showcase
from service_icons import service_icon
from source_picker import text


CSS = VIDEO_CSS + b'''
.podcast-heading { color: #fff0d9; font-size: 32px; font-weight: bold; }
.podcast-muted { color: #d0bfa5; font-size: 12px; }
.podcast-section { color: #fff0d9; font-size: 21px; font-weight: bold; }
.ember-stage button.podcast-category {
  padding: 5px 12px; background: transparent; border: 0; border-radius: 0;
  border-bottom: 2px solid transparent; box-shadow: none; font-size: 14px;
}
.ember-stage button.podcast-category:checked, .ember-stage button.podcast-category:hover {
  border-bottom-color: #efb956; color: #ffe4ae;
}
.ember-stage button.podcast-poster, .ember-stage button.podcast-news {
  background: transparent; padding: 0; border: 0; box-shadow: none; border-radius: 17px;
  transition: background-color 200ms ease, box-shadow 220ms ease;
}
.ember-stage button.podcast-poster:hover, .ember-stage button.podcast-poster:focus {
  box-shadow: 0 0 12px rgba(255,195,115,.35);
}
.ember-stage button.podcast-news { border-radius: 0; border-bottom: 1px solid rgba(255,229,190,.16); padding: 3px 6px; }
.ember-stage button.podcast-news:hover, .ember-stage button.podcast-news:focus { background-color: rgba(255,228,190,.08); }
.ember-stage button.podcast-bubble { padding: 0; background-image: linear-gradient(140deg, rgba(255,248,229,.48), rgba(26,22,25,.75));
  border-radius: 32px; color: #fff4d8; border: 1px solid rgba(255,245,219,.6);
  box-shadow: inset 0 1px 3px rgba(255,255,255,.32), 0 4px 10px rgba(0,0,0,.4);
  min-width: 50px; min-height: 50px; font-size: 19px; }
.ember-stage button.podcast-resume { border-radius: 18px; padding: 9px 13px;
  background-image: linear-gradient(125deg, rgba(255,223,174,.14), rgba(35,38,43,.4), rgba(220,243,243,.09));
  border: 1px solid rgba(246,219,185,.24); box-shadow: inset 0 1px rgba(255,255,255,.22); }
.podcast-resume trough, .podcast-resume progress { min-height: 4px; border: none; border-radius: 4px; }
.podcast-resume progress { background: #eab761; }
.podcast-resume trough { background: rgba(255,255,255,.18); }
.podcast-row-title { color: #fff0d9; font-size: 15px; font-weight: bold; }
.ember-stage button.podcast-bubble:hover { background-color: rgba(235,174,79,.78); }
.podcast-wide .podcast-heading { font-size: 41px; }
.podcast-wide .podcast-section { font-size: 26px; }
.podcast-wide .podcast-row-title { font-size: 18px; }
.podcast-wide .podcast-muted { font-size: 14px; }
.ember-stage .podcast-wide button.podcast-category { font-size: 16px; padding: 6px 17px; }
.ember-stage .podcast-wide button.podcast-news { padding: 5px 9px; }
.ember-stage button.podcast-resume:hover { background-color: rgba(255,215,154,.14); }
.ember-stage button.podcast-add { border-radius: 32px; border: 1px solid rgba(255,230,190,.72);
  min-height: 29px; min-width: 29px; padding: 0; font-size: 19px; color: #ffebc8; background: transparent; }
.ember-stage button.podcast-add:hover { background-color: rgba(235,178,94,.22); }
.podcast-rule { border-bottom: 1px solid rgba(250,220,180,.23); }
.ember-stage .podcast-language button {
  color: #f0ddc6; background-image: linear-gradient(to bottom right, rgba(234,213,191,.16), rgba(141,170,192,.07));
  border: 1px solid rgba(234,208,182,.24); border-radius: 17px; box-shadow: inset 0 1px rgba(255,245,225,.13);
}
.podcast-wall flowboxchild { padding: 0; background: transparent; }
.ember-stage button.podcast-tile {
  color: #f4e5ce; padding: 10px; border-radius: 18px;
  background-image: linear-gradient(138deg, rgba(241,211,179,.145), rgba(91,108,124,.09) 45%, rgba(19,23,28,.31) 73%, rgba(143,107,81,.10));
  border: 1px solid rgba(236,212,188,.18);
  box-shadow: inset 0 1px rgba(255,244,228,.16), inset 0 -1px rgba(157,194,215,.12), 0 4px 15px rgba(0,0,0,.17);
}
.ember-stage button.podcast-tile:hover, .ember-stage button.podcast-tile:focus {
  background-image: linear-gradient(138deg, rgba(254,212,165,.22), rgba(145,171,196,.16) 53%, rgba(33,38,45,.26));
  border-color: rgba(253,218,180,.43);
}
.podcast-tile .podcast-title { color: #f4e5ce; font-weight: bold; }
.podcast-tile .podcast-card-meta { color: #d6c4ad; font-size: 10px; }
.episode-cover { border-radius: 22px; box-shadow: 0 8px 18px rgba(0,0,0,.32); }
.episode-name { color: #fff0d9; font-size: 24px; font-weight: bold; }
.episode-author { color: #f3c47d; font-size: 14px; }
.episode-row { border-bottom: 1px solid rgba(255,235,203,.14); padding: 5px 10px; }
.episode-row:first-child {
  border-radius: 19px; border: 1px solid rgba(255,224,175,.32);
  background-image: linear-gradient(125deg, rgba(255,211,149,.17), rgba(32,34,41,.25) 60%, rgba(216,238,245,.07));
  box-shadow: inset 0 1px 2px rgba(255,242,212,.22);
}
.ember-stage button.podcast-result {
  padding: 9px 5px; border-radius: 14px; border: none;
  background: transparent; box-shadow: none; transition: background-color 180ms ease;
}
.ember-stage button.podcast-result:hover, .ember-stage button.podcast-result:focus {
  background-color: rgba(255,222,171,.08);
}
.podcast-result .podcast-title { color: #fff0da; font-size: 16px; font-weight: bold; }
.podcast-wide .podcast-result .podcast-title { font-size: 19px; }
.podcast-result .podcast-duration { color: #decdb6; font-size: 13px; font-feature-settings: "tnum"; }
.podcast-result .podcast-play {
  color: #ffe4bb; border-radius: 23px;
  background-image: linear-gradient(140deg, rgba(255,221,169,.25), rgba(111,133,151,.07));
  border: 1px solid rgba(255,222,173,.28);
  box-shadow: inset 0 1px rgba(255,239,217,.23);
}
.episode-row:first-child .podcast-play {
  background-image: linear-gradient(to bottom, #ffe1a0, #cd9147); color: #23170d;
  box-shadow: inset 0 1px #fff3cc, 0 2px 10px rgba(255,181,64,.21);
}
.ember-stage button.podcast-info-button, .podcast-reader button.podcast-reader-close {
  color: #f1d6ac; padding: 6px 12px; border-radius: 16px;
  background-image: linear-gradient(142deg, rgba(242,211,170,.14), rgba(144,168,187,.08) 50%, rgba(29,33,39,.38));
  border: 1px solid rgba(236,212,188,.23);
  box-shadow: inset 0 1px rgba(255,242,222,.13);
}
.ember-stage button.podcast-info-button:hover, .podcast-reader button.podcast-reader-close:hover {
  background-color: rgba(206,157,100,.18); border-color: rgba(253,218,180,.47);
}
popover.podcast-reader {
  padding: 0; border-radius: 22px; border: 1px solid rgba(244,214,178,.36);
  background-color: #1c2024;
  background-image: linear-gradient(143deg, #37302b, #24292f 40%, #1c2024 77%, #29221f);
  box-shadow: inset 0 1px rgba(255,244,222,.22), inset 0 -1px rgba(135,169,196,.15), 0 8px 23px rgba(0,0,0,.38);
}
.podcast-reader .podcast-reader-body { padding: 18px 22px 20px; }
.podcast-reader .podcast-reader-heading { color: #f8e8d0; font-size: 22px; font-weight: 700; }
.podcast-reader .podcast-reader-meta { color: #dcc397; font-size: 12px; }
.podcast-reader .podcast-reader-prose { color: #eee3d2; font-size: 15px; }
.podcast-reader separator { background: rgba(244,216,181,.19); min-height: 1px; }
'''


def caption(value, style):
    label = Gtk.Label(label=value, xalign=0)
    label.get_style_context().add_class(style)
    label.set_ellipsize(Pango.EllipsizeMode.END)
    return label


class PodcastView(Gtk.Box):
    def __init__(self, host, artwork, accounts):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.host, self.artwork, self.accounts = host, artwork, accounts
        self.catalogue = PodcastCatalog(host)
        self.discovery = PodcastDiscovery(self.catalogue)
        self.pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix='ember-podcasts')
        self.future = None
        self.generation = 0
        self.closed = False
        self.provider = APPLE
        self.language, self.category = preferences()
        self.started = False
        self.selecting = False
        self.open_show = None
        self.reader = None
        self.results = []
        self.terms = {}

        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.news_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='podcast-front')
        self.jobs = []
        self.recent = {}
        self.video_queues = {}
        self.saved = {}
        self.browsing = False
        self.edge = 0
        self.resize_job = 0
        self.light = Gtk.CssProvider()
        self.get_style_context().add_provider(self.light, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION+10)
        self.get_style_context().add_class('podcast-page')
        self.resume_ids = None
        heading = Gtk.Box(spacing=10)
        self.show_art = Gtk.Image()
        self.show_art.set_no_show_all(True)
        self.show_art.get_style_context().add_class('episode-cover')
        self.heading = caption(text('Podcasts', 'Подкасты'), 'podcast-heading')
        heading.pack_start(self.heading, False, False, 0)
        self.heading.set_max_width_chars(10)
        self.show_info = self.info_button(text('About the show', 'О подкасте'), self.open_show_info)
        self.show_info.set_no_show_all(True)
        self.show_info.set_halign(Gtk.Align.START)
        self.sign_in = self.button(text('Accounts', 'Аккаунты'), lambda: self.accounts())
        self.sign_in.set_no_show_all(True)
        heading.pack_end(self.sign_in, False, False, 0)
        self.language_menu = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        self.language_menu.get_style_context().add_class('podcast-language')
        self.language_menu.get_accessible().set_name(text('Podcast language', 'Язык подкастов'))
        for key, (name, _market) in LANGUAGES.items():
            self.language_menu.append(key, name)
        self.language_menu.set_active_id(self.language)
        self.language_menu.connect('changed', self.change_language)
        heading.pack_end(self.language_menu, False, False, 0)
        hero.pack_start(heading, False, False, 0)
        self.source = Gtk.MenuButton(valign=Gtk.Align.CENTER)
        self.source.get_style_context().add_class('stage-quiet')
        self.menu = Gtk.Popover.new(self.source)
        self.source.set_popover(self.menu)
        providers = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, margin=8)
        self.menu.add(providers)
        heading.pack_end(self.source, False, False, 0)
        self.providers = {}
        for key, name in PROVIDERS.items():
            row = Gtk.Box(spacing=6)
            row.pack_start(service_icon('apple-music' if key == APPLE else key, 23), False, False, 0)
            row.pack_start(Gtk.Label(label=name), False, False, 0)
            button = self.providers[key] = Gtk.ToggleButton()
            button.get_style_context().add_class('stage-quiet')
            button.get_style_context().add_class('podcast-provider')
            button.get_accessible().set_name(name)
            button.add(row)
            button.connect('clicked', lambda _button, provider=key: self.select(provider))
            providers.pack_start(button, False, False, 0)
        providers.show_all()
        search = Gtk.Box(spacing=8)
        self.back = self.button(text('‹ Shows', '‹ Подкасты'), self.back_to_shows)
        self.back.set_no_show_all(True)
        search.pack_start(self.back, False, False, 0)
        self.entry = Gtk.SearchEntry(max_length=200)
        self.entry.get_style_context().add_class('stage-search')
        self.entry.set_width_chars(6)
        self.entry.set_max_width_chars(32)
        self.entry.connect('activate', lambda _entry: self.search())
        self.entry.connect('stop-search', lambda _entry: self.search())
        search.pack_start(self.entry, True, True, 0)
        self.entry.connect('icon-press', lambda _, icon, event: self.search()
                           if icon == Gtk.EntryIconPosition.PRIMARY else None)
        self.entry.set_icon_activatable(Gtk.EntryIconPosition.PRIMARY, True)
        heading.pack_start(search, True, True, 0)
        categories = self.filters = Gtk.Box(spacing=5)
        categories.get_style_context().add_class('podcast-rule')
        self.categories = {}
        for key, (name, _genre) in CATEGORIES.items():
            if key == 'all':
                name = text('All','Все')
            button = self.categories[key] = Gtk.ToggleButton(label=name)
            button.get_style_context().add_class('stage-quiet')
            button.get_style_context().add_class('podcast-category')
            button.connect('clicked', lambda _button, value=key: self.change_category(value))
            categories.pack_start(button, False, False, 0)
        self.categories[self.category].set_active(True)
        hero.pack_start(categories, False, False, 0)
        self.later = self.button('', self.show_later)
        self.later.set_no_show_all(True)
        categories.pack_end(self.later, False, False, 0)
        self.pack_start(hero, False, False, 0)

        status = Gtk.Box(spacing=7)
        self.spinner = Gtk.Spinner()
        self.spinner.set_no_show_all(True)
        status.pack_start(self.spinner, False, False, 0)
        self.note = caption('', 'podcast-muted')
        status.pack_start(self.note, True, True, 0)
        self.status = status
        status.set_no_show_all(True)
        self.note.show()
        self.pack_start(status, False, False, 0)
        scroll = self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.get_style_context().add_class('stage-library-scroll')
        self.content = Gtk.Stack(hhomogeneous=False, vhomogeneous=False)
        self.wall = Gtk.FlowBox(homogeneous=True, min_children_per_line=2, max_children_per_line=8,
                               row_spacing=10, column_spacing=10, selection_mode=Gtk.SelectionMode.NONE,
                               valign=Gtk.Align.START)
        self.wall.get_style_context().add_class('podcast-wall')
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_end=8, margin_bottom=10)
        self.home = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_end=8)
        self.front = Gtk.Box(spacing=36)
        self.front.set_no_show_all(True)
        self.home.pack_start(self.front, False, False, 0)
        self.continue_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        self.continue_box.set_no_show_all(True)
        self.home.pack_start(self.continue_box, False, False, 0)
        self.catalog_title = caption(text('All podcasts','Все подкасты'), 'podcast-section')
        self.catalog_title.set_no_show_all(True)
        self.home.pack_start(self.catalog_title, False, False, 0)
        self.home.pack_start(self.wall, False, False, 0)
        self.content.add_named(self.home, 'wall')
        self.scroll.connect('size-allocate', self.resize_front)
        self.connect('map', self.watch_progress)
        episodes = Gtk.Box(spacing=32, margin_top=5, margin_start=6)
        self.album = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9, valign=Gtk.Align.START)
        self.album.pack_start(self.show_art, False, False, 5)
        self.album_name = caption('', 'episode-name')
        self.album_name.set_line_wrap(True)
        self.album_name.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.album_name.set_lines(2)
        self.author = caption('', 'episode-author')
        self.album.pack_start(self.album_name, False, False, 0)
        self.album.pack_start(self.author, False, False, 0)
        self.album.pack_start(self.show_info, False, False, 0)
        episodes.pack_start(self.album, False, False, 0)
        episodes.pack_start(self.list, True, True, 0)
        self.content.add_named(episodes, 'episodes')
        self.saved_rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.START)
        self.content.add_named(self.saved_rows, 'later')
        scroll.add(self.content)
        self.pack_start(scroll, True, True, 0)
        self.connect('unmap', lambda _view: self.dismiss_reader())
        self.hero = hero
        self.video = PodcastScreen(self)
        self.pack_start(self.video,True,True,0)
        self.select(APPLE, refresh=False)

    def video_layout(self, watching):
        self.hero.set_visible(not watching)
        self.scroll.set_visible(not watching)
        self.status.set_visible(not watching and self.previous_status)
        self.video.set_visible(watching)

    def watch(self, item, episodes):
        if not item.get('video') or item.get('audio_only'):
            self.leave_video()
            return
        if not self.video.get_visible() and self.video.mode == 'inline':
            self.previous_status = self.status.get_visible()
        if self.video.mode == 'mini':
            self.video.switch('inline')
        self.video.populate(episodes or [item])
        self.video.update_item(item)
        self.video_layout(True)

    def leave_video(self):
        if self.video.mode != 'inline':
            self.video.switch('inline')
        if self.video.get_visible():
            self.video_layout(False)
        self.video.active_id = None
        self.video.picture.clear()

    def activate(self):
        if not self.started:
            self.search()

    def change_language(self, menu):
        language = menu.get_active_id()
        if language in LANGUAGES and language != self.language:
            self.language = language
            self.filter_changed()

    def change_category(self, category):
        if self.selecting or not hasattr(self, 'content'):
            return
        self.selecting = True
        try:
            for key, button in self.categories.items():
                if button.get_active() != (key == category):
                    button.set_active(key == category)
        finally:
            self.selecting = False
        if category != self.category:
            self.category = category
            self.filter_changed()

    def filter_changed(self):
        save_preferences(self.language, self.category)
        self.search()

    def button(self, label, callback):
        button = Gtk.Button(label=label)
        button.get_style_context().add_class('stage-quiet')
        button.connect('clicked', lambda _button: callback())
        return button

    def info_button(self, label, callback):
        button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
        button.get_style_context().add_class('podcast-info-button')
        button.connect('clicked', callback)
        return button

    def open_show_info(self, anchor):
        if self.open_show:
            self.open_reader(anchor, self.open_show, text('About the show', 'О подкасте'))

    def episode_info(self, item):
        label = text('Episode notes', 'О выпуске')
        button = self.info_button(label, lambda anchor: self.open_reader(anchor, item, label))
        button.get_accessible().set_name(f'{label} · {item["title"]}')
        return button

    def open_reader(self, anchor, item, label):
        self.dismiss_reader()
        reader = self.reader = Gtk.Popover(relative_to=anchor, position=Gtk.PositionType.BOTTOM,
                                           constrain_to=Gtk.PopoverConstraint.WINDOW)
        reader.get_style_context().add_class('podcast-reader')
        reader.get_accessible().set_name(label)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11)
        body.get_style_context().add_class('podcast-reader-body')
        width = min(500, max(275, self.get_allocated_width() - 88))
        body.set_size_request(width, -1)
        header = Gtk.Box(spacing=10)
        service = PROVIDERS[item.get('provider', self.provider)]
        header.pack_start(caption(f'{label}  ·  {service}', 'podcast-reader-meta'), True, True, 0)
        close = Gtk.Button.new_from_icon_name('window-close-symbolic', Gtk.IconSize.BUTTON)
        close.get_style_context().add_class('podcast-reader-close')
        close.get_accessible().set_name(text('Close', 'Закрыть'))
        close.connect('clicked', lambda _button: reader.popdown())
        header.pack_end(close, False, False, 0)
        body.pack_start(header, False, False, 0)
        title = caption(item['title'], 'podcast-reader-heading')
        title.set_line_wrap(True)
        title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        title.set_lines(3)
        body.pack_start(title, False, False, 0)
        body.pack_start(Gtk.Separator(), False, False, 0)
        max_height = min(345, max(120, self.get_allocated_height() - 260))
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, overlay_scrolling=False,
                                    max_content_height=max_height)
        prose = Gtk.Label(label=item['description'], xalign=0, yalign=0, selectable=True)
        prose.get_style_context().add_class('podcast-reader-prose')
        prose.set_line_wrap(True)
        prose.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        if hasattr(Pango, 'attr_line_height_new'):
            attributes = Pango.AttrList()
            attributes.insert(Pango.attr_line_height_new(1.45))
            prose.set_attributes(attributes)
        scroll.add(prose)
        body.pack_start(scroll, True, True, 0)
        reader.add(body)
        body.show_all()
        _, prose_height = prose.get_preferred_height_for_width(width - 46)
        scroll.set_min_content_height(min(max_height, prose_height))
        reader.popup()

    def dismiss_reader(self):
        if self.reader is not None:
            reader, self.reader = self.reader, None
            reader.destroy()

    def select(self, provider, refresh=True):
        if self.selecting:
            return
        self.selecting = True
        try:
            for key, button in self.providers.items():
                if button.get_active() != (key == provider):
                    button.set_active(key == provider)
        finally:
            self.selecting = False
        self.menu.popdown()
        self.source.set_label(PROVIDERS[provider] + '  ▾')
        if self.provider != provider:
            self.terms[self.provider] = self.entry.get_text()
            self.provider = provider
            self.entry.set_text(self.terms.get(provider, ''))
        self.sign_in.set_visible(provider != APPLE)
        self.entry.set_placeholder_text(text('Show name', 'Название подкаста') if provider == APPLE else
                                        text('Podcast or episode name', 'Название подкаста или выпуска'))
        if refresh:
            self.search()

    def back_to_shows(self):
        self.search()

    def set_busy(self, running):
        self.spinner.set_visible(running)
        if running:
            self.spinner.start()
        else:
            self.spinner.stop()

    def search(self):
        self.request(self.entry.get_text().strip())

    def request(self, term, show=None):
        self.status.show()
        self.started = True
        self.cancel()
        self.open_show = show
        self.later.set_visible(bool(self.saved) and not show and not term)
        self.later.set_label(text('Later','На потом') + f' · {len(self.saved)}')
        self.show_info.set_visible(bool(show and show.get('description')))
        self.filters.set_visible(not show)
        self.show_art.set_visible(bool(show))
        if show:
            self.album_name.set_text(show['title'])
            self.album_name.set_tooltip_text(show['title'])
            artist = show.get('artist')
            self.author.set_text(artist if artist and artist != show['title'] else PROVIDERS[self.provider])
            self.load_show_cover()
        self.back.set_visible(bool(show))
        self.heading.set_text(text('Episodes','Выпуски') if show else text('Podcasts', 'Подкасты'))
        browsing = self.browsing = not term and not show
        self.content.set_visible_child_name('episodes' if show else 'wall')
        self.scroll.get_vadjustment().set_value(0)
        initial = showcase(self.provider, self.language, self.category) if browsing else []
        if browsing and self.provider != APPLE and len(initial) < 8:
            # Keep the selected language even when the native shelf is small.
            existing = {item['title'].casefold() for item in initial}
            public = [dict(item, provider=APPLE) for item in showcase(APPLE, self.language, self.category)
                      if item['title'].casefold() not in existing]
            initial += public[:max(0, 12-len(initial))]
        self.render(initial)
        if browsing and (self.provider != APPLE or self.language == 'all'):
            self.set_caption(initial, browsing=True)
            return
        provider, current = self.provider, self.generation
        self.set_busy(not browsing or not initial)
        if show:
            self.note.set_text(text('Loading episodes…', 'Загружаю выпуски…'))
            request = (self.catalogue.open_show, provider, show)
        elif browsing:
            self.set_caption(initial, browsing=True)
            request = (self.discovery.browse, provider, self.language, self.category)
        else:
            self.note.set_text(text('Searching…', 'Ищу…'))
            request = (self.discovery.search, provider, term, self.language, self.category)
        self.future = self.pool.submit(*request)
        self.future.add_done_callback(lambda result: GLib.idle_add(
            self.loaded, current, result, browsing, priority=GLib.PRIORITY_DEFAULT))

    def loaded(self, generation, future, browsing):
        if self.closed or generation != self.generation:
            return False
        self.set_busy(False)
        try:
            values = future.result()
            if self.open_show:
                self.open_show, values = values
                self.show_info.set_visible(bool(self.open_show.get('description')))
        except Exception as error:
            if browsing and self.results:
                return False
            if self.provider == APPLE:
                message = text('Could not load this Apple Podcasts catalogue or feed.',
                               'Не удалось загрузить каталог Apple Podcasts или ленту издателя.')
            else:
                message = str(error)
            self.note.set_text(message)
            return False
        old_ids = [item['id'] for item in self.results]
        new_ids = [item['id'] for item in values]
        if browsing and old_ids and new_ids[:len(old_ids)] == old_ids:
            for item in values[len(old_ids):]:
                self.add_tile(item)
            self.results = values
            self.wall.show_all()
        elif old_ids != new_ids:
            self.render(values)
        self.set_caption(values, browsing)
        return False

    def set_caption(self, values, browsing):
        self.status.set_visible(not browsing or len(values)<2)
        if not values:
            self.note.set_text(text('No podcasts match these filters. Try another category or language.',
                                    'Нет подкастов с такими фильтрами. Попробуй другую категорию или язык.'))
            return
        providers = list(dict.fromkeys(PROVIDERS[item.get('provider', self.provider)] for item in values))
        provider = ' · '.join(providers)
        if browsing and not self.open_show:
            name = CATEGORIES[self.category][0] if self.category != 'all' else text('Featured', 'Подборка')
            self.note.set_text(f'{name}  ·  {LANGUAGES[self.language][0]}  ·  {provider}')
        elif self.open_show:
            self.note.set_text(f'{provider}   ·   {len(values)} ' + text('episodes', 'в списке'))
        else:
            self.note.set_text(provider)

    def render(self, values):
        for container in (self.wall, self.list):
            for child in container.get_children():
                child.destroy()
        self.results = values
        self.build_front()
        self.rendered = 0
        if self.open_show:
            self.render_more()
        else:
            for item in values:
                self.add_tile(item)
            self.wall.show_all()

    def resize_front(self, widget, area):
        if not self.resize_job and not self.closed:
            self.resize_job = GLib.timeout_add(85, self.apply_size)

    def apply_size(self):
        self.resize_job = 0
        area = self.scroll.get_allocation()
        wide = area.width >= 1350
        self.heading.set_max_width_chars(17 if wide else 10)
        self.front.set_spacing(38 if wide else 16)
        self.heading.get_parent().set_spacing(24 if wide else 8)
        self.entry.get_parent().set_margin_start(110 if wide and not self.open_show else 0)
        self.entry.get_parent().set_margin_end(60 if wide else 0)
        context = self.get_style_context()
        (context.add_class if wide else context.remove_class)('podcast-wide')
        edge = max(144, min(496, int(area.width*.286), area.height-(198 if wide else 65)))
        edge = edge // 8 * 8
        if edge != self.edge:
            self.edge = edge
            if self.browsing and self.results:
                self.build_front()
            elif self.open_show:
                self.load_show_cover()

    def stop_news(self):
        for job in self.jobs:
            job.cancel()
        self.jobs.clear()

    def build_front(self):
        self.stop_news()
        self.colors = [(28,107,137),(166,80,40)]
        if not self.open_show:
            self.light.load_from_data(b'')
        for child in self.front.get_children():
            child.destroy()
        visible = self.browsing and len(self.results) >= 2
        self.front.set_visible(visible)
        self.catalog_title.set_visible(visible)
        self.resume_ids = None
        self.update_progress()
        if not visible:
            return
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        left.pack_start(caption(text('Featured shows','Выбор редакции'), 'podcast-section'), False, False, 0)
        posters = Gtk.Box(spacing=16)
        left.pack_start(posters, False, False, 0)
        self.front.pack_start(left, False, False, 0)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.front.pack_start(right, True, True, 0)
        self.news_title = caption(text('More shows','Ещё подкасты'), 'podcast-section')
        right.pack_start(self.news_title, False, False, 0)
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, homogeneous=True)
        right.pack_start(self.rows, True, True, 0)
        self.quick = []
        for index, show in enumerate(self.results[:2]):
            button = Gtk.Button()
            button.get_style_context().add_class('podcast-poster')
            button.get_accessible().set_name(show['title'])
            button.set_tooltip_text(show['title'])
            overlay = Gtk.Overlay()
            image = Gtk.Image()
            self.artwork.load(image, show.get('image',''), self.edge or 192, 17, high_quality=True,
                              on_loaded=lambda pix, i=index: self.tint(i, pix) if self.browsing else None)
            button.add(image)
            overlay.add(button)
            arrow = Gtk.Button(label='›', halign=Gtk.Align.END, valign=Gtk.Align.END, margin=15)
            arrow.get_style_context().add_class('podcast-bubble')
            arrow.set_tooltip_text(show['title'])
            arrow.connect('clicked', lambda _, i=index: self.activate_item(self.news.get(i, self.results[i])))
            overlay.add_overlay(arrow)
            self.quick.append(arrow)
            button.connect('clicked', lambda _, item=show: self.activate_item(item))
            posters.pack_start(overlay, False, False, 0)
        self.news = {}
        left.show_all()
        right.show_all()
        self.news_count = 5 if self.edge >= 300 else 3
        self.draw_news()
        for index, show in enumerate(self.results[:self.news_count]):
            provider = show.get('provider', self.provider)
            key = provider, show['id']
            cached = self.recent.get(key)
            if cached and monotonic()-cached[0] < 900:
                self.news[index] = cached[1]
                continue
            job = self.news_pool.submit(self.catalogue.open_show, provider, show)
            self.jobs.append(job)
            job.add_done_callback(lambda future, i=index, k=key: GLib.idle_add(self.news_ready, future, i, k))
        if self.news:
            self.draw_news()

    def tint(self, index, pixels):
        if not pixels or self.closed:
            return
        sample = pixels.scale_simple(8, 8, GdkPixbuf.InterpType.BILINEAR)
        data = sample.get_pixels()
        colors = [tuple(data[i:i+3]) for i in range(0,len(data),sample.get_n_channels())]
        self.colors[index] = max(colors, key=lambda rgb: max(rgb)-min(rgb))
        a, b = self.colors
        self.light.load_from_data((
            '.podcast-page { background-image: radial-gradient(ellipse at 29% 42%, '
            f'rgba({a[0]},{a[1]},{a[2]},.24), transparent 58%), '
            f'radial-gradient(ellipse at 85% 47%, rgba({b[0]},{b[1]},{b[2]},.18), transparent 62%);'
            'transition: background-image 650ms ease; }').encode())

    def news_ready(self, job, index, key):
        if self.closed or job not in self.jobs:
            return
        self.jobs.remove(job)
        if job.exception():
            return
        show, episodes = job.result()
        if episodes:
            episode = dict(episodes[0], provider=key[0], artist=show['title'])
            if key[0] == APPLE and episode.get('video'):
                self.video_queues[episode['id']] = episodes
                if len(self.video_queues) > 6:
                    del self.video_queues[next(iter(self.video_queues))]
            self.recent[key] = monotonic(), episode
            if len(self.recent) > 60:
                del self.recent[next(iter(self.recent))]
            self.news[index] = episode
            self.draw_news()

    def draw_news(self):
        for child in self.rows.get_children():
            child.destroy()
        for i, button in enumerate(self.quick):
            if i in self.news:
                button.set_label('▶')
                button.set_tooltip_text(text('Play','Слушать') + ' · ' + self.news[i]['title'])
        items = [self.news[i] for i in sorted(self.news)] or (self.results[2:] or self.results)
        self.news_title.set_text(text('Latest episodes','Свежие выпуски') if self.news else text('More shows','Ещё подкасты'))
        self.populate_rows(self.rows, items[:self.news_count], max(32, self.edge//self.news_count-14))

    def populate_rows(self, container, items, size):
        for item in items:
            button = self.media_row(item, size)
            button.connect('clicked', lambda _, value=item: self.activate_item(value))
            row = Gtk.Box(spacing=8)
            row.pack_start(button, True, True, 0)
            if item['kind'] == 'episode':
                key = item['provider'], item['id']
                add = Gtk.Button(label='✓' if key in self.saved else '+', valign=Gtk.Align.CENTER)
                add.get_style_context().add_class('podcast-add')
                add.set_tooltip_text(text('Listen later · this session','На потом · на время сеанса'))
                add.connect('clicked', self.toggle_saved, item)
                row.pack_end(add, False, False, 0)
            container.pack_start(row, True, True, 0)
        container.show_all()

    def toggle_saved(self, button, item):
        key = item['provider'], item['id']
        if key in self.saved:
            del self.saved[key]
        else:
            self.saved[key] = item
        button.set_label('✓' if key in self.saved else '+')
        self.later.set_label(text('Later','На потом') + f' · {len(self.saved)}')
        self.later.set_visible(bool(self.saved))
        if not self.browsing:
            if not self.saved:
                self.search()
            else:
                button.get_parent().destroy()
                self.later.set_label(text('‹ Back','‹ Назад'))

    def show_later(self):
        if not self.browsing:
            self.search()
            return
        self.cancel()
        self.browsing = False
        self.content.set_visible_child_name('later')
        self.later.set_label(text('‹ Back','‹ Назад'))
        for child in self.saved_rows.get_children():
            child.destroy()
        self.populate_rows(self.saved_rows, self.saved.values(), 56)
        self.heading.set_text(text('Listen later','На потом'))
        self.scroll.get_vadjustment().set_value(0)

    def media_row(self, item, size, position=None):
        button = Gtk.Button()
        button.get_style_context().add_class('podcast-news' if position is None else 'podcast-resume')
        button.set_tooltip_text(item['title'])
        row = Gtk.Box(spacing=12)
        art = Gtk.Image()
        self.artwork.load(art, item.get('image',''), size, 9)
        row.pack_start(art, False, False, 0)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, valign=Gtk.Align.CENTER)
        labels.pack_start(caption(item['title'],'podcast-row-title'), False, False, 0)
        subtitle = item.get('artist','')
        if item.get('video'):
            subtitle = text('Video', 'Видео') + ' · ' + subtitle
        labels.pack_start(caption(subtitle,'podcast-muted'), False, False, 0)
        row.pack_start(labels, True, True, 0)
        duration = int(item.get('duration_ms') or 0)//1000
        if position is not None:
            bar = Gtk.ProgressBar(fraction=min(1.,position/max(duration,1)))
            self.bars.append(bar)
            labels.pack_start(bar, False, False, 0)
        if position is not None or item['kind'] != 'episode':
            row.pack_end(Gtk.Label(label='▶' if position is not None else '›'), False, False, 0)
        if duration:
            row.pack_end(Gtk.Label(label=f'{duration//60}:{duration%60:02}'), False, False, 0)

        button.add(row)
        return button

    def watch_progress(self, *_):
        self.update_progress()
        self.timer = GLib.timeout_add_seconds(2, self.update_progress)

        def stop(widget):
            GLib.source_remove(self.timer)
            widget.disconnect(handler)
        handler = self.connect('unmap', stop)

    def update_progress(self):
        audio = getattr(self.host, 'podcast_audio', None)
        recent = list(getattr(audio, 'recent', {}).values())[::-1][:3] if self.browsing and self.provider == APPLE else []
        ids = [item['id'] for item, pos in recent]
        if ids == self.resume_ids:
            for bar, (item, pos) in zip(self.bars, recent):
                bar.set_fraction(min(1., pos*1000/max(1,item.get('duration_ms') or 0)))
            return True
        self.bars = []
        self.resume_ids = ids
        for child in self.continue_box.get_children():
            child.destroy()
        self.continue_box.set_visible(bool(recent))
        if recent:
            title = caption(text('Continue listening','Продолжить слушать'), 'podcast-section')
            self.continue_box.pack_start(title, False, False, 0)
            title.show()
            strip = Gtk.Box(spacing=14, homogeneous=True)
            self.continue_box.pack_start(strip, False, False, 0)
            for item, position in recent:
                button = self.media_row(item, 54, position)
                button.connect('clicked', lambda _, value=item: self.resume(value))
                strip.pack_start(button, True, True, 0)
            strip.show_all()
        return True

    def resume(self, item):
        audio = self.host.podcast_audio
        if item.get('video') and not item.get('audio_only'):
            self.watch(item, audio.queue if item in audio.queue else [item])
        if audio.enabled and (audio.current or {}).get('id') == item['id']:
            if item.get('video') and not item.get('audio_only') and audio.loaded:
                audio.set_video(True)
            elif audio.paused:
                audio.action('transport', action='toggle')
            return
        position = audio.recent.get(item['id'], (item, 0))[1]
        self.host.play_podcast(APPLE, item, [item], start=position)

    def add_tile(self, item):
        tile = Gtk.Button()
        tile.get_style_context().add_class('podcast-tile')
        tile.get_accessible().set_name(item['title'])
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        art = Gtk.Image(halign=Gtk.Align.CENTER)
        self.artwork.load(art, item.get('image', ''), 142, 11)
        body.pack_start(art, False, False, 0)
        title = Gtk.Label(label=item['title'], xalign=0, lines=2, max_width_chars=16)
        title.set_line_wrap(True)
        title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        title.set_ellipsize(Pango.EllipsizeMode.END)
        title.get_style_context().add_class('podcast-title')
        title.set_size_request(-1, title.create_pango_layout('Ag\nAg').get_pixel_size()[1])
        body.pack_start(title, False, False, 0)
        info = [CATEGORIES[key][0] for key in item.get('categories', [])[:1] if key in CATEGORIES]
        if item.get('language') in LANGUAGES:
            info.append(LANGUAGES[item['language']][0])
        if item.get('provider'):
            info.append(PROVIDERS[item['provider']])
        if not info:
            info.append(item.get('artist') or (text('Episode', 'Выпуск') if item['kind']=='episode' else PROVIDERS[self.provider]))
        body.pack_start(caption(' · '.join(info), 'podcast-card-meta'), False, False, 0)
        tile.add(body)
        tile.connect('clicked', lambda _button: self.activate_item(item))
        external = self.spotify_link(item)
        if item['kind'] == 'episode' and (item.get('description') or external):
            actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            actions.pack_start(tile, True, True, 0)
            if item.get('description'):
                actions.pack_end(self.episode_info(item), False, False, 0)
            if external:
                actions.pack_end(external, False, False, 0)
            self.wall.add(actions)
        else:
            self.wall.add(tile)

    def load_show_cover(self):
        size = min(424, max(168, int(self.scroll.get_allocated_width()*.255)),
                   max(168, self.scroll.get_allocated_height()-168))
        self.album.set_size_request(size, -1)
        self.album_name.set_max_width_chars(max(8, size//16))
        self.author.set_max_width_chars(max(12, size//10))
        self.artwork.load(self.show_art, self.open_show.get('image', ''), size, 22,
                          high_quality=True, on_loaded=lambda pix: self.tint(0, pix) if self.open_show else None)

    def spotify_link(self, item):
        if item.get('provider', self.provider) != 'spotify':
            return None
        url = spotify_episode_url(item)
        if not url:
            return None
        def launch(_button):
            try:
                Gtk.show_uri_on_window(self.get_toplevel(), url, Gdk.CURRENT_TIME)
            except GLib.Error:
                self.status.show()
                self.note.set_text(text('Could not open Spotify.', 'Не удалось открыть Spotify.'))
        button = self.info_button(text('Open Spotify ↗', 'В Spotify ↗'), launch)
        button.set_tooltip_text(text('Watch on Spotify if video is available',
                                     'Смотреть в Spotify, если доступно видео'))
        return button

    def render_more(self):
        end = min(self.rendered + 30, len(self.results))
        for index in range(self.rendered, end):
            item = self.results[index]
            actions = Gtk.Box(spacing=10)
            actions.get_style_context().add_class('episode-row')
            button = Gtk.Button()
            button.get_style_context().add_class('podcast-result')
            button.get_accessible().set_name(item['title'])
            button.set_tooltip_text(item['title'])
            row = Gtk.Box(spacing=16)
            play = caption('▶', 'podcast-play')
            play.set_size_request(42, 42)
            play.set_xalign(.5)
            play.set_valign(Gtk.Align.CENTER)
            row.pack_start(play, False, False, 0)
            description = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, valign=Gtk.Align.CENTER)
            if item.get('video'):
                description.pack_start(caption(text('▶ WATCH VIDEO', '▶ СМОТРЕТЬ ВИДЕО'),
                                               'podcast-duration'), False, False, 0)
            title = caption(item['title'], 'podcast-title')
            title.set_line_wrap(True)
            title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            title.set_lines(2)
            description.pack_start(title, False, False, 0)
            notes = ' '.join((item.get('description') or '').split())
            if notes:
                description.pack_start(caption(notes[:300], 'podcast-muted'), False, False, 0)
            row.pack_start(description, True, True, 0)
            seconds = int(item.get('duration_ms') or 0) // 1000
            if seconds:
                duration = caption(f'{seconds // 60}:{seconds % 60:02d}', 'podcast-duration')
                row.pack_end(duration, False, False, 0)
            button.add(row)
            button.connect('clicked', lambda _button, selected=item: self.activate_item(selected))
            actions.pack_start(button, True, True, 0)
            external = self.spotify_link(item)
            if external:
                actions.pack_end(external, False, False, 0)
            if item.get('video'):
                audio = self.info_button(text('Audio only', 'Только звук'),
                                         lambda _button, value=item: self.activate_item(value, audio_only=True))
                actions.pack_end(audio, False, False, 0)
            if notes:
                actions.pack_end(self.episode_info(item), False, False, 0)
            elif not external and not item.get("video"):
                button.set_margin_end(108)
            self.list.pack_start(actions, False, False, 0)
        self.rendered = end
        if end < len(self.results):
            def more():
                control.destroy()
                self.render_more()
            label = text('Show more episodes', 'Показать ещё выпуски') if self.open_show else text('Show more', 'Показать ещё')
            control = self.button(label, more)
            control.set_halign(Gtk.Align.CENTER)
            self.list.pack_start(control, False, False, 0)
        self.list.show_all()

    def activate_item(self, item, *, audio_only=False, queue=None):
        source = item.get('provider', self.provider)
        if source != self.provider:
            self.select(source, refresh=False)
        if item['kind'] == 'show':
            self.request(self.entry.get_text().strip(), item)
            return
        episodes = queue or self.video_queues.get(item['id']) or [
            value for value in self.results if value['kind'] == 'episode'
            and value.get('provider', self.provider) == source]
        if source == APPLE and item.get('video') and not audio_only:
            self.watch(item, episodes)
        else:
            self.leave_video()
        if source == APPLE and item.get('video'):
            player = getattr(self.host, 'podcast_audio', None)
            if audio_only:
                item = dict(item, audio_only=True, url=item.get('audio_url') or item['url'])
                episodes = [dict(v, audio_only=True, url=v.get('audio_url') or v['url'])
                            if v.get('video') else v for v in episodes]
            if (player and player.enabled and player.loaded and not player.eof and
                    (player.current or {}).get('id') == item['id']):
                if player.current['url'] == item['url']:
                    player.set_video(not audio_only)
                else:
                    self.host.play_podcast(source, item, episodes, start=player.position)
                return
        self.host.play_podcast(self.provider, item, episodes)

    def cancel(self):
        self.dismiss_reader()
        self.generation += 1
        self.stop_news()
        if self.future:
            self.future.cancel()
            self.future = None
        self.set_busy(False)

    def close(self):
        self.leave_video()
        self.closed = True
        if self.resize_job:
            GLib.source_remove(self.resize_job)
            self.resize_job = 0
        self.cancel()
        self.news_pool.shutdown(wait=False, cancel_futures=True)
        self.pool.shutdown(wait=False, cancel_futures=True)
