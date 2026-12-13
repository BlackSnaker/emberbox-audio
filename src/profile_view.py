"""A source-aware listening profile with a fixed identity and a scrollable library."""
from gi.repository import Gdk, GLib, Gtk, Pango
from datetime import date
from calendar import month_name
import math
import time

from artist_catalog import album_ref
from discovery_panel import clear
from listening_library import button, label, scroll
from listening_queue import track
from source_picker import text
from profile_art import ProfileArt, ProfileLightArt, gradient


CSS = b'''
popover.profile-settings {
  background-color: #191b1b;
  background-image: linear-gradient(140deg,rgba(244,197,143,.10),rgba(22,24,25,.24));
  border: 1px solid rgba(255,215,159,.38); border-radius: 18px;
  box-shadow: inset 0 1px 5px rgba(255,238,206,.13),0 6px 16px rgba(0,0,0,.32); }
popover.profile-settings entry {
  color: #fff0d4; caret-color: #ffce82; background: rgba(8,10,10,.65);
  border: 1px solid rgba(255,219,168,.22); border-radius: 12px; box-shadow: none; }
popover.profile-settings entry:focus { border-color: #d3a769; }
popover.profile-settings entry selection { background: #815d33; color: white; }
.ember-stage .profile-identity { padding: 3px 4px; }
.ember-stage .profile-tabs { padding: 4px; background-color: rgba(15,18,24,.57);
  border: 1px solid rgba(236,205,186,.14); border-radius: 99px;
  box-shadow: inset 0 1px 5px rgba(255,230,195,.09),0 4px 12px rgba(0,0,0,.24); }
.ember-stage button.profile-tab {
  color: #d3c4bc; background: transparent; background-image: none; box-shadow: none;
  padding: 6px 15px; border: 1px solid transparent; border-radius: 99px;
  font-size: 13px; transition: background-color 160ms ease-out, border-color 160ms ease-out;
}
.ember-stage button.profile-tab:checked { color: #fff0d4; border-color: rgba(252,208,139,.45);
  background-image: linear-gradient(160deg,rgba(234,177,106,.32),rgba(92,64,34,.34));
  box-shadow: inset 0 1px 5px rgba(255,229,182,.24),0 0 12px rgba(230,150,62,.13); }
.ember-stage button.profile-tab:hover,.ember-stage button.profile-tab:focus { background-color: rgba(233,211,167,.13); }
.ember-stage .profile-panel {
  border-radius: 15px; border: 1px solid rgba(227,204,167,.20); background-color: rgba(15,20,20,.62);
}
.ember-stage .month-hero { border: 1px solid rgba(241,201,146,.37); border-radius: 18px; }
.ember-stage .month-hero-copy { border-radius: 17px; padding: 18px 22px;
  background-image: linear-gradient(90deg,rgba(17,19,32,.98),rgba(22,21,34,.91) 46%,rgba(53,26,32,.08) 100%); }
.ember-stage .month-date { color: #fff0d6; font-size: 33px; font-weight: bold; }
.ember-stage .month-value { color: #f9d79c; font-size: 26px; font-weight: bold; }
.ember-stage .month-metric { padding: 5px 13px; border-radius: 10px;
  border: 1px solid rgba(247,205,172,.17); background-color: rgba(31,27,42,.61); }
.ember-stage .month-panel { padding: 13px; border: 1px solid rgba(228,196,171,.21); border-radius: 17px;
  background-image: linear-gradient(145deg,rgba(68,47,63,.42),rgba(24,27,33,.75)); }
.ember-stage .month-rank { color: #e7af79; font-size: 12px; font-weight: bold; }
.ember-stage .month-meter progress { min-height: 3px; border: none;
  background-image: linear-gradient(90deg,#ad597f,#efa55f); }
.ember-stage .month-meter trough { min-height: 3px; border: none; background-color: rgba(233,203,188,.12); }
.ember-stage .short-screen .month-hero-copy { padding: 10px 14px; }
.ember-stage .short-screen .month-date { font-size: 25px; }
.ember-stage .short-screen .month-value { font-size: 20px; }
.ember-stage button.profile-item {
  padding: 6px 12px; background-color: transparent; background-image: none; box-shadow: none;
  border: 1px solid transparent; border-radius: 9px; text-shadow: none;
}
.ember-stage button.profile-item:hover,.ember-stage button.profile-item:focus {
  background-color: rgba(225,193,144,.08); border-color: rgba(225,193,144,.24);
}
.ember-stage .profile-divider { background-color: rgba(231,208,167,.16); min-height: 1px; }
.ember-stage .profile-action {
  min-width: 30px; min-height: 30px; border-radius: 999px; color: #f3e5c9;
  border: 1px solid rgba(232,207,156,.30);
  background-image: linear-gradient(148deg,rgba(215,195,152,.15),rgba(17,21,19,.35));
}
.ember-stage .profile-item-title { color: #f3e5c9; font-size: 13px; font-weight: bold; }
.ember-stage .profile-heading { font-size: 19px; font-weight: bold; color: #f2dfbc; }
.ember-stage .profile-subtitle { font-size: 13px; color: #dacaae; }
.ember-stage .profile-caption { font-size: 11px; color: #c9b99a; }
.ember-stage .profile-toggle:checked { border-color: rgba(244,213,151,.55); }
.ember-stage .small-screen .profile-heading { font-size: 17px; }
.ember-stage .small-screen button.profile-tab { min-width: 0; padding: 5px 8px; font-size: 11px; }
.ember-stage .short-screen .profile-identity { padding-top: 2px; }
.ember-stage .short-screen .profile-subtitle { font-size: 11px; }
.ember-stage .profile-home-title { color: #f8e9ca; font-size: 34px; font-weight: bold; }
.ember-stage .profile-home-subtitle { color: #c9bc9e; font-size: 12px; }
.ember-stage button.profile-account { padding: 1px; border-radius: 99px;
  background: transparent; border: 1px solid rgba(255,198,116,.42); box-shadow: 0 0 16px rgba(250,123,45,.18); }
.ember-stage button.profile-account:hover,.ember-stage button.profile-account:focus {
  border-color: #ffe3b2; box-shadow: 0 0 18px rgba(255,154,51,.34); }
.ember-stage .profile-kicker { color: #ffcd83; font-size: 11px; font-weight: bold; letter-spacing: 3px; }
.ember-stage .profile-hero button.stage-accent { border-radius: 99px; padding: 10px 24px; }
.ember-stage .profile-airy .profile-mix-title { font-size: 48px; }
.ember-stage .profile-airy .profile-heading,.ember-stage .profile-airy .profile-resume-heading,
.ember-stage .profile-airy .profile-resume-title,.ember-stage .profile-airy .profile-mood-title { font-size: 22px; }
.ember-stage .profile-airy .profile-subtitle,.ember-stage .profile-airy .profile-discovery-title { font-size: 16px; }
.ember-stage .profile-airy .profile-caption,.ember-stage .profile-airy .profile-home-subtitle { font-size: 14px; }
.ember-stage .profile-mood-play { min-width: 40px; min-height: 40px; border-radius: 99px;
  color: #fff1d2; background-image: linear-gradient(145deg,rgba(255,230,181,.24),rgba(25,19,17,.67));
  border: 1px solid rgba(255,219,178,.3); box-shadow: inset 0 1px 5px rgba(255,234,203,.15),0 2px 8px rgba(0,0,0,.35); }
.ember-stage button.profile-mood-card:hover .profile-mood-play { background-color: rgba(241,171,97,.26); }
.ember-stage .profile-editorial-card {
  border-radius: 24px; border: 1px solid rgba(255,173,133,.48);
  background-color: rgba(15,24,21,.58);
  box-shadow: inset 0 1px rgba(255,230,179,.08),0 4px 12px rgba(0,0,0,.12);
}
.ember-stage .profile-hero { padding: 0; background: transparent; border: 0; box-shadow: none; }
.ember-stage .profile-mix-title { font-size: 34px; font-weight: bold; color: #f8e9ca; }
.ember-stage .profile-resume { padding: 15px 22px; border-radius: 24px;
  background-image: radial-gradient(ellipse at 65% 0%,rgba(53,91,135,.38),transparent 66%),
    linear-gradient(138deg,#503638,#20202c 33%,#161926 74%,#332725);
  background-color: rgba(15,24,21,.45); border: 1px solid rgba(225,193,142,.21);
  box-shadow: inset 0 1px rgba(255,230,179,.08),0 4px 12px rgba(0,0,0,.12); }
.ember-stage .profile-resume-heading { color: #f4e3bf; font-size: 18px; font-weight: bold; }
.ember-stage .profile-resume-title { color: #f4e3bf; font-size: 19px; font-weight: bold; }
.ember-stage button.profile-resume-action { border-color: rgba(234,187,115,.24); color: #f3dfb9; padding: 0 9px; min-width: 24px; min-height: 42px; border-radius: 99px;
  background-image: linear-gradient(140deg,rgba(208,190,142,.18),rgba(15,24,19,.25)); }
.ember-stage button.profile-mood-card { padding: 0; border-radius: 13px; background: transparent;
  border: 1px solid rgba(225,193,142,.24); box-shadow: inset 0 1px rgba(245,224,184,.08); }
.ember-stage button.profile-mood-card:hover,.ember-stage button.profile-mood-card:focus {
  border-color: rgba(244,215,164,.75); box-shadow: inset 0 1px rgba(255,235,195,.38); }
.ember-stage .profile-mood-title { color: #fff0d4; font-size: 17px; font-weight: bold;
  text-shadow: 0 1px 5px rgba(0,0,0,.8); }
.ember-stage .profile-discoveries { background: transparent; border: none; }
.ember-stage button.profile-section-link { color: #e3d6b8; padding: 3px 8px;
  border-color: transparent; background: transparent; box-shadow: none; }
.ember-stage button.profile-discovery { padding: 3px; background: transparent; border: 1px solid transparent;
  border-radius: 14px; box-shadow: none; }
.ember-stage button.profile-discovery:hover,.ember-stage button.profile-discovery:focus {
  background-color: rgba(231,208,167,.055); border-color: rgba(231,208,167,.27); }
.ember-stage .profile-discovery-title { font-size: 13px; font-weight: bold; color: #f3e5c9; }
.ember-stage .profile-progress trough { min-height: 3px; border: none; background: rgba(221,218,191,.18); }
.ember-stage .profile-progress progress { min-height: 3px; border: none; background-image: linear-gradient(to right,#b88c4b,#eaca8c); }
.ember-stage .profile-backdrop { background-color: rgba(4,9,7,0);
  transition-property: background-color; transition-duration: 220ms; transition-timing-function: ease-out; }
.ember-stage.profile-visible .profile-backdrop { background-color: rgba(4,9,7,.72); }
.ember-stage .profile-empty { padding: 18px 21px; border: 1px solid rgba(225,193,142,.15);
  border-radius: 17px; background-color: rgba(14,22,20,.25); }
.ember-stage .profile-shelf { padding: 10px 0; background: transparent; border: none; }
.ember-stage .small-screen .profile-home-title { font-size: 29px; }
.ember-stage .small-screen .profile-resume { padding: 13px 15px; }
.ember-stage .small-screen .profile-resume-title { font-size: 16px; }
.ember-stage .small-screen .profile-mix-title { font-size: 27px; }
.ember-stage .small-screen .profile-mood-title { font-size: 15px; }
.ember-stage .short-screen .profile-home-title { font-size: 24px; }
.ember-stage .short-screen .profile-home-subtitle { font-size: 11px; }
.ember-stage .short-screen .profile-mix-title { font-size: 25px; }
.ember-stage .short-screen .profile-heading { font-size: 18px; }
'''


def listening_sections(source, history, favorites, affinity):
    """Prepare playable history, saved tracks and artist representatives."""
    saved=[item for item in favorites if item['source']==source and item.get('kind')!='episode']
    covers={item['uri']:item.get('image','') for item in saved}
    recent=[]
    for item in sorted(history.values(),key=lambda entry:entry.get('last',0),reverse=True):
        if item.get('listen',0)>0 and (clean:=track(item,source)) and clean['kind']!='episode':
            clean['image']=clean['image'] or covers.get(clean['uri'],'')
            recent.append(clean)
    artists={}
    weights=affinity.copy()
    for item in saved:
        name=item.get('artist','').casefold().strip()
        if name:weights[name]=weights.get(name,0)+2
    for item in (*saved,*recent):
        name=item.get('artist','').casefold().strip()
        if name and weights.get(name,0)>0:
            artists.setdefault(name,item)
    ranked=sorted(artists,key=lambda name:-weights[name])
    return saved,recent,[artists[name] for name in ranked]


class ProfileHeroArt(ProfileLightArt):
    """A short entrance for the record sleeves, using GTK's frame clock."""
    def __init__(self):
        super().__init__('sunset', continuous=True, sleeves=True)
        self.motion = 0
        self.progress = 1.
        self.foreground = None
        self.foreground_key = None
        self.connect('unmap', self.clear_foreground)
        self.connect('destroy', self.clear_foreground)
        self.connect('map', self.animate)
        self.connect('unmap', self.finish)

    def animate(self, *_):
        self.finish()
        if not self.get_settings().get_property('gtk-enable-animations'):
            return
        start = None

        def frame(_widget, clock):
            nonlocal start
            now = clock.get_frame_time()
            if start is None:start = now
            self.progress = min(1., (now-start)/820_000)
            self.queue_draw()
            if self.progress < 1.:return True
            self.motion = 0
            return False

        self.motion = self.add_tick_callback(frame)

    def finish(self, *_):
        if self.motion:
            self.remove_tick_callback(self.motion)
            self.motion = 0
        self.progress = 1.
        self.queue_draw()

    def stop_light(self, *_):
        super().stop_light()
        self.finish()

    def paint_background(self, cr, width, height):
        super().paint_background(cr, width, height)
        if not self.photo or not self.light_tick:return
        # A narrow moving reflection along the foreground ridges.
        c=self.c
        phase=math.tau*self.phase
        crest=.36+.14*math.sin(phase)
        sheen=gradient(c,0,0,width,0,(
            (0.,1.,.35,.13,0.),(crest-.14,1.,.45,.14,0.),
            (crest,1.,.72,.38,.32+.14*self.hover),(crest+.23,1.,.33,.12,0.),
        ))
        c.cairo_set_source(cr,sheen)
        c.cairo_set_line_width(cr,.8)
        for i in range(5):
            offset=i*height*.008
            c.cairo_move_to(cr,0,height*.85+offset)
            c.cairo_curve_to(cr,width*.32,height*(.57+.09*math.sin(phase))+offset,
                             width*.35,height*(1.17+.07*math.cos(phase))+offset*2,
                             width*.8,height*.54+offset)
            c.cairo_stroke(cr)
        c.cairo_pattern_destroy(sheen)

    def clear_foreground(self,*_):
        if self.foreground:
            self.c.cairo_surface_destroy(self.foreground)
            self.foreground=None
            self.foreground_key=None

    def paint_sleeves(self, cr, width, height, *, vinyl=False):
        # Keep the rotated HiDPI artwork and fixed shadow off the hot path.
        c=self.c
        scale=self.get_scale_factor()
        key=(width,height,scale,tuple(self.covers))
        if self.motion:
            self.paint_foreground(cr,width,height)
            return
        if key!=self.foreground_key:
            self.clear_foreground()
            self.foreground=c.cairo_image_surface_create(0,width*scale,height*scale)
            layer=c.cairo_create(self.foreground)
            try:
                c.cairo_scale(layer,scale,scale)
                self.paint_foreground(layer,width,height)
                self.foreground_key=key
            finally:
                c.cairo_destroy(layer)
        c.cairo_save(cr)
        c.cairo_scale(cr,1/scale,1/scale)
        c.cairo_set_source_surface(cr,self.foreground,0,0)
        c.cairo_paint(cr)
        c.cairo_restore(cr)

    def paint_foreground(self, cr, width, height):
        c = self.c
        shade = gradient(c, 0, 0, width, 0, (
            (0., .065, .035, .04, .85), (.26, .07, .025, .04, .56), (.46, .1, .02, .04, 0.),
            (.72, .14, .025, .09, .12), (1., .10, .025, .05, .24),
        ))
        c.cairo_set_source(cr, shade)
        c.cairo_rectangle(cr, 0, 0, width, height)
        c.cairo_fill(cr)
        c.cairo_pattern_destroy(shade)
        c.cairo_save(cr)
        remaining = (1 - self.progress)**3
        c.cairo_translate(cr, remaining*29, remaining*17)
        super().paint_sleeves(cr, width, height, vinyl=False)
        c.cairo_restore(cr)


class ProfileView(Gtk.Box):
    PAGE_SIZE=24

    def __init__(self,dj,artwork,open_mix,open_favorites,open_artist,open_album=None,room=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        self.dj,self.music,self.artwork=dj,dj.music,artwork
        self.open_artist=open_artist
        self.open_album=open_album;self.room=room
        self.discovery_stamp=None
        self.signature=None;self.timer=0
        self.open_page='for-you';self.rows={};self.data={};self.limits={}

        self.content_width=1280;self.compact=False;self.discovery_size=78
        self.hero_key=None;self.hero_inputs=[Gtk.Image() for _ in range(3)]
        self.resume_key=None;self.resume_item=None;self.has_bookmark=False
        self.header=Gtk.Box(spacing=8,halign=Gtk.Align.CENTER)
        identity=Gtk.Box(spacing=15)
        identity.get_style_context().add_class('profile-identity')
        name=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=1,valign=Gtk.Align.CENTER)
        self.home_title=label(text('Your profile','Твой профиль'),'profile-home-title',35)
        heading=Gtk.Box(spacing=8)
        heading.pack_start(self.home_title,False,False,0)
        name.pack_start(heading,False,False,0)
        self.home_title.set_line_wrap(False)
        self.home_title.set_ellipsize(Pango.EllipsizeMode.END)
        self.stats=label('','profile-home-subtitle',40)
        name.pack_start(self.stats,False,False,0)
        identity.pack_start(name,True,True,0)
        account=Gtk.MenuButton(valign=Gtk.Align.CENTER)
        account.get_style_context().add_class('stage-quiet')
        account.get_style_context().add_class('profile-account')
        self.avatar=ProfileArt('avatar')
        self.avatar.set_hexpand(False)
        account.add(self.avatar)
        edit_title=text('Edit profile name','Изменить имя в профиле')
        edit=button('✎',lambda:account.set_active(True),'stage-quiet',edit_title)
        edit.set_valign(Gtk.Align.CENTER)
        edit.set_tooltip_text(edit_title)
        heading.pack_start(edit,False,False,0)
        account.set_tooltip_text(text('Profile settings','Настройки профиля'))
        account.get_accessible().set_name(account.get_tooltip_text())
        identity.pack_start(account,False,False,0)
        identity.reorder_child(account,0)
        menu=Gtk.Popover.new(account)
        menu.get_style_context().add_class('profile-settings')
        choices=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        for setter in ('set_margin_start','set_margin_end','set_margin_top','set_margin_bottom'):getattr(choices,setter)(12)
        choices.pack_start(label(text('Your name','Твоё имя'),'profile-heading'),False,False,0)
        choices.pack_start(label(text('Shared with Ember DJ','Так к тебе обратится и DJ'),'profile-subtitle'),False,False,0)
        fields=Gtk.Box(spacing=6)
        self.nickname_entry=Gtk.Entry()
        entry=self.nickname_entry
        entry.set_max_length(32)
        entry.set_placeholder_text(text('Name or nickname','Имя или псевдоним'))
        entry.get_accessible().set_name(edit_title)
        fields.pack_start(entry,True,True,0)
        def load_name(*_):
            entry.set_text(self.dj.memory.settings.get('nickname',''))
            entry.grab_focus()
            entry.select_region(0,-1)
        def save_name(*_):
            value=entry.get_text().strip()
            if value!=self.dj.memory.settings.get('nickname',''):
                self.dj.option('nickname',value)
                self.refresh()
            menu.popdown()
        menu.connect('map',load_name)
        entry.connect('activate',save_name)
        fields.pack_start(button(text('Save','Сохранить'),save_name,'stage-accent'),False,False,0)
        choices.pack_start(fields,False,False,4)
        def open_preferences():
            self.tabs['preferences'].set_active(True)
            menu.popdown()
        choices.pack_start(button(text('Tune recommendations','Настроить рекомендации'),open_preferences),False,False,0)
        choices.show_all();menu.add(choices);account.set_popover(menu)
        self.header.pack_start(identity,True,True,0)

        self.pages=Gtk.Stack()
        self.pages.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.pages.set_transition_duration(180)
        self.pages.set_vhomogeneous(False)
        tab_bar=Gtk.Box(spacing=4,valign=Gtk.Align.CENTER,halign=Gtk.Align.END)
        tab_bar.get_style_context().add_class('profile-tabs')
        self.tabs={};self.columns={};self.scrollers={}
        parent=None
        for key,title in (('for-you',text('Overview','Обзор')),('favorites',text('Favourites','Избранное')),
                          ('history',text('History','История')),('artists',text('Artists','Артисты')),
                          ('month',text('Your month','Твой месяц')),('preferences',text('Tune','Настроить')),
                          ('discoveries',text('Discoveries','Открытия'))):
            tab=Gtk.RadioButton.new_with_label_from_widget(parent,title)
            if parent is None:parent=tab
            tab.set_mode(False)
            tab.get_style_context().add_class('profile-tab')
            tab.connect('toggled',lambda item,k=key:self.select(k) if item.get_active() else None)
            tab_bar.pack_start(tab,False,False,0);self.tabs[key]=tab
            if key in ('preferences','discoveries'):
                tab.set_no_show_all(True);tab.hide()
            column=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8,halign=Gtk.Align.CENTER)
            column.set_margin_bottom(20)
            self.columns[key]=column
            page=scroll(column);self.scrollers[key]=page
            self.pages.add_named(page,key)
        self.header.pack_start(tab_bar,False,False,0)
        self.pack_start(self.header,False,False,0)
        self.pack_start(self.pages,True,True,0)

        self.featured=Gtk.Box(spacing=18)
        self.columns['for-you'].pack_start(self.featured,False,False,0)
        self.hero=Gtk.Box();self.hero.get_style_context().add_class('profile-editorial-card')
        self.hero.set_hexpand(True);self.hero.set_size_request(1,212)
        hover_area=Gtk.EventBox(visible_window=False)
        hero_layer=Gtk.Overlay();hover_area.add(hero_layer)
        self.hero.pack_start(hover_area,True,True,0)
        self.hero_art=ProfileHeroArt();hero_layer.add(self.hero_art)
        hover_area.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        hover_area.connect('enter-notify-event',self.hero_crossing,True)
        hover_area.connect('leave-notify-event',self.hero_crossing,False)
        self.scrollers['for-you'].get_vadjustment().connect('value-changed',self.profile_scrolled)
        words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7,valign=Gtk.Align.CENTER,halign=Gtk.Align.START)
        words.set_margin_start(28);words.set_margin_end(22)
        words.get_style_context().add_class('profile-hero')
        self.kicker=label(text('✦  FOR YOU','✦  ДЛЯ ТЕБЯ'),'profile-kicker')
        words.pack_start(self.kicker,False,False,0)
        words.pack_start(label(text('Daily mix','Микс дня'),'profile-mix-title',26),False,False,0)
        self.mix_note=label(text('A mix from your listening','Микс по твоим прослушиваниям'),'profile-subtitle',42)
        self.mix_note.set_lines(2);self.mix_note.set_ellipsize(Pango.EllipsizeMode.END)
        words.pack_start(self.mix_note,False,False,0)
        self.mix=button(text('Open mix  ›','Открыть микс  ›'),open_mix,'stage-accent',text('Open daily mix','Открыть микс дня'))
        self.mix.set_halign(Gtk.Align.START);self.mix.set_margin_top(7)
        words.pack_start(self.mix,False,False,0)
        hero_layer.add_overlay(words)
        self.featured.pack_start(self.hero,True,True,0)

        self.resume=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
        self.resume.set_hexpand(False);self.resume.set_size_request(360,-1)
        self.resume.get_style_context().add_class('profile-resume')
        self.resume_heading=label(text('Continue listening','Продолжить слушать'),'profile-resume-heading',28)
        self.resume.pack_start(self.resume_heading,False,False,0)
        self.resume_body=Gtk.Box(spacing=14,valign=Gtk.Align.CENTER)
        self.resume_image=Gtk.Image();self.resume_image.set_size_request(104,104)
        self.resume_art=Gtk.Overlay();self.resume_art.set_size_request(104,104)
        self.resume_art.set_hexpand(False)
        self.resume_fallback=ProfileArt('mix')
        self.resume_art.add(self.resume_fallback);self.resume_art.add_overlay(self.resume_image)
        self.resume_art.set_overlay_pass_through(self.resume_image,True)
        self.resume_body.pack_start(self.resume_art,False,False,0)
        resume_words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6,valign=Gtk.Align.CENTER)
        self.resume_title=label('','profile-resume-title',23)
        self.resume_artist=label('','profile-subtitle',24)
        self.resume_position=label('','profile-caption',35)
        self.resume_progress=Gtk.ProgressBar();self.resume_progress.set_show_text(False)
        self.resume_progress.set_no_show_all(True)
        self.resume_progress.get_style_context().add_class('profile-progress')
        for item in (self.resume_title,self.resume_artist,self.resume_position):
            resume_words.pack_start(item,False,False,0)
        resume_words.pack_start(self.resume_progress,False,False,2)
        actions=Gtk.Box(spacing=7)
        self.resume_button=button(text('▶  Continue','▶  Продолжить'),self.resume_play,'stage-quiet')
        self.resume_button.get_style_context().add_class('profile-resume-action')
        actions.pack_start(self.resume_button,False,False,0)
        self.room_button=button(text('Turntable','Проигрыватель'),
                                lambda:self.room.reopen_album_room() if self.room else None)
        self.room_button.set_no_show_all(True)
        actions.pack_start(self.room_button,False,False,0)
        resume_words.pack_start(actions,False,False,5)
        self.resume_body.pack_start(resume_words,True,True,0)
        self.resume.pack_start(self.resume_body,True,True,0)
        self.featured.pack_start(self.resume,False,False,0)

        mood_section=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        mood_section.pack_start(label(text('By mood','Под настроение'),'profile-heading'),False,False,0)
        self.moods=Gtk.Box(spacing=14,homogeneous=True)
        self.mood_buttons=[]
        for key,title in (('relax',text('Unwind','Расслабиться')),('focus',text('Focus','Сосредоточиться')),
                          ('energy',text('More energy','Больше энергии'))):
            control=button('',lambda mood=key:self.play_mood(mood),'profile-mood-card',title)
            control.remove(control.get_child())
            picture=ProfileLightArt(key)
            art=Gtk.Overlay();art.add(picture);art.set_size_request(1,112)
            control.connect('state-flags-changed',self.mood_highlight,picture)
            caption=label(title,'profile-mood-title',24)
            caption.set_halign(Gtk.Align.START);caption.set_valign(Gtk.Align.CENTER)
            caption.set_margin_start(21);caption.set_margin_end(66)
            art.add_overlay(caption);art.set_overlay_pass_through(caption,True)
            play=label('▶','profile-mood-play')
            play.set_xalign(.5);play.set_halign(Gtk.Align.END);play.set_valign(Gtk.Align.CENTER)
            play.set_margin_end(16)
            art.add_overlay(play);art.set_overlay_pass_through(play,True)
            control.add(art)
            self.mood_buttons.append(control);self.moods.pack_start(control,True,True,0)
        mood_section.pack_start(self.moods,False,False,0)
        self.columns['for-you'].pack_start(mood_section,False,False,0)
        discovery_header=Gtk.Box(spacing=8)
        discovery_words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        self.discovery_heading=label(text('Could become a favourite','Может стать любимым'),'profile-heading')
        self.discovery_caption=label(text('Inspired by the music you love','По мотивам любимой музыки'),'profile-caption')
        self.discovery_caption.set_no_show_all(True)
        discovery_words.pack_start(self.discovery_heading,False,False,0)
        discovery_words.pack_start(self.discovery_caption,False,False,0)
        discovery_header.pack_start(discovery_words,True,True,0)
        self.discovery_refresh=button(text('All ›','Все ›'),
            lambda:self.tabs['discoveries'].set_active(True),'stage-quiet')
        self.discovery_refresh.get_style_context().add_class('profile-section-link')
        self.discovery_refresh.set_valign(Gtk.Align.END)
        discovery_header.pack_end(self.discovery_refresh,False,False,0)
        self.columns['for-you'].pack_start(discovery_header,False,False,0)
        self.discovery_grid=Gtk.Grid(column_spacing=14,row_spacing=12,column_homogeneous=True)
        self.discovery_grid.get_style_context().add_class('profile-discoveries')
        self.rows['discoveries']=self.discovery_grid
        self.columns['for-you'].pack_start(self.discovery_grid,False,False,0)
        self.pin_box=Gtk.FlowBox();self.pin_box.set_selection_mode(Gtk.SelectionMode.NONE)
        self.pin_box.set_column_spacing(10);self.pin_box.set_row_spacing(10)
        self.pin_box.set_min_children_per_line(1);self.pin_box.set_max_children_per_line(6)
        self.pins=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        self.pins.set_margin_top(24)
        self.pins.get_style_context().add_class('profile-shelf')
        pin_header=Gtk.Box(spacing=8)
        pin_header.pack_start(label(text('Albums that feel like you','Альбомы, в которых ты'),'profile-heading',48),True,True,0)
        self.pin_current=button(text('Pin current album','Закрепить альбом'),self.pin_album)
        pin_header.pack_end(self.pin_current,False,False,0)
        self.pins.pack_start(pin_header,False,False,0);self.pins.pack_start(self.pin_box,False,False,0)
        self.columns['for-you'].pack_start(self.pins,False,False,0)
        self.pin_hint=label('','profile-caption',75)
        self.pins.pack_start(self.pin_hint,False,False,0)
        self.pin_empty=Gtk.Box(spacing=16);self.pin_empty.get_style_context().add_class('profile-empty')
        self.pin_empty.set_no_show_all(True)
        pin_art=ProfileArt('focus');pin_art.set_size_request(124,76)
        self.pin_empty.pack_start(pin_art,False,False,0)
        pin_words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4,valign=Gtk.Align.CENTER)
        pin_words.pack_start(label(text('Keep what resonates','Оставь рядом самое любимое'),'profile-item-title',45),False,False,0)
        pin_words.pack_start(label(text('Play an album and pin it to your shelf.',
            'Включи альбом и закрепи его на своей полке.'),'profile-caption',60),False,False,0)
        self.pin_empty.pack_start(pin_words,True,True,0);self.pins.pack_start(self.pin_empty,False,False,0)
        self.pin_empty.get_children()[0].show_all();pin_words.show_all()
        self.panel('for-you',text('Recently played','Недавно слушал'))
        self.panel('favorites',text('Favourites','Избранное'),open_favorites)
        self.panel('history',text('Listening history','История прослушиваний'))
        self.panel('artists',text('Top artists','Любимые исполнители'))
        discovery_toolbar=Gtk.Box(spacing=10)
        discovery_toolbar.pack_start(button(text('‹ Overview','‹ К обзору'),
            lambda:self.tabs['for-you'].set_active(True)),False,False,0)
        self.discovery_retry=button(text('Refresh discoveries ↻','Обновить открытия ↻'),
            lambda:self.dj.prepare_discoveries(refresh=True))
        discovery_toolbar.pack_end(self.discovery_retry,False,False,0)
        self.columns['discoveries'].pack_start(discovery_toolbar,False,False,0)
        self.discovery_all=Gtk.Grid(column_spacing=16,row_spacing=20,column_homogeneous=True)
        self.columns['discoveries'].pack_start(self.discovery_all,False,False,0)
        self.month_panels=None
        self.month_content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=14)
        self.month_content.get_style_context().add_class('profile-shelf')
        self.columns['month'].pack_start(self.month_content,False,False,0)
        self.preference_content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        self.columns['preferences'].pack_start(self.preference_content,False,False,0)
        self.unsubscribe=dj.subscribe(self.service_changed)
        self.connect('destroy',self.close)
        self.pages.set_visible_child_name('for-you')

    def panel(self,key,title,open_all=None,parent=None,action_title=None):
        top=Gtk.Box(spacing=8)
        top.pack_start(label(title,'profile-heading',48),True,True,0)
        if open_all:
            top.pack_end(button(action_title or text('All sources ›','Все источники ›'),open_all),False,False,0)
        rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        rows.get_style_context().add_class('profile-panel')
        self.columns[parent or key].pack_start(top,False,False,0)
        self.columns[parent or key].pack_start(rows,False,False,0)
        self.rows[key]=rows

    def hero_crossing(self, _widget, event, hovered):
        if event.detail != Gdk.NotifyType.INFERIOR:
            self.hero_art.set_hover(hovered)
        return False

    @staticmethod
    def mood_highlight(control, _previous, picture):
        flags = control.get_state_flags()
        picture.set_hover(control.is_sensitive() and bool(flags & (Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.FOCUSED)))

    def profile_scrolled(self, adjustment):
        self.hero_art.set_exposed(adjustment.get_value() < self.hero.get_allocated_height())

    def activate(self):
        self.dj.enable_memory()
        if not self.timer:self.timer=GLib.timeout_add_seconds(2,self.refresh)
        self.refresh()
        self.dj.prepare_discoveries()

    def deactivate(self):
        if self.timer:
            GLib.source_remove(self.timer);self.timer=0

    def select(self,key):
        if self.open_page==key:return
        self.open_page=key
        self.fill()
        self.scrollers[key].get_vadjustment().set_value(0)
        self.pages.set_visible_child_name(key)

    def resize(self,width,height=900):
        margin=max(24,min(88,int(width*.047)))
        content=max(1,min(1840,width-2*margin-16))
        self.content_width=content
        for column in (self.header,*self.columns.values()):
            if column.get_size_request()[0]!=content:column.set_size_request(content,-1)
        if self.month_panels is not None:
            self.month_panels.set_orientation(Gtk.Orientation.VERTICAL if content<820 else Gtk.Orientation.HORIZONTAL)
        compact=width<1100
        stacked=content<820
        airy=width>=1450 and height>=900
        style=self.get_style_context()
        if airy:style.add_class('profile-airy')
        else:style.remove_class('profile-airy')
        self.header.set_orientation(Gtk.Orientation.VERTICAL if stacked else Gtk.Orientation.HORIZONTAL)
        avatar=66 if airy else 48
        self.avatar.set_size_request(avatar,avatar)
        self.kicker.set_no_show_all(height<800)
        self.kicker.set_visible(height>=800)
        self.resume_body.set_spacing(20 if airy else 12)
        self.mix_note.set_max_width_chars(38 if airy else 22 if compact else 28)
        self.columns['for-you'].set_spacing(13 if airy else 8)
        self.featured.set_orientation(Gtk.Orientation.VERTICAL if stacked else Gtk.Orientation.HORIZONTAL)
        self.resume.set_size_request(-1 if stacked else max(320,round(content*.35)),-1)
        self.hero.set_size_request(1,max(166,min(290,round(height*.26))))
        self.resume.set_spacing(6 if height<740 else 12)
        size=min(180,round(height*.17),round(content*.114))
        if self.resume_image.get_size_request()[0]!=size:
            self.resume_key=None;self.resume_image.set_size_request(size,size)
            self.resume_art.set_size_request(size,size)
            if self.signature:self.update_resume(self.dj.profile_preferences.state(self.music.host.source))
        for control in self.mood_buttons:
            control.get_child().set_size_request(1,max(66,min(120,round(height*.106))))
        discovery_size=64 if height<850 else 86 if airy else 78
        if (compact,discovery_size)!=(self.compact,self.discovery_size):
            self.compact=compact;self.discovery_size=discovery_size
            self.discovery_stamp=None;self.service_changed()

    def refresh(self):
        source=self.music.host.source
        memory=self.dj.memory
        nickname=memory.settings.get('nickname','').strip()
        greeting=text(f'Hello, {nickname}',f'Привет, {nickname}') if nickname else text('Your profile','Твой профиль')
        if self.home_title.get_text()!=greeting:self.home_title.set_text(greeting)
        history=memory.profile(source)
        favorites=self.music.favorites
        prefs=self.dj.profile_preferences.state(source)
        reference=album_ref(self.music.host)
        self.pin_current.set_sensitive(bool(reference) and len(prefs['pins'])<6)
        key=(source,favorites.revision,str(prefs['pins']),tuple(prefs['hidden']),
             time.strftime('%Y-%m'),tuple((k,v.get('last'),v.get('listen'),v.get('vote'),v.get('skip'),v.get('excluded'))
                                           for k,v in history.items()))
        if key==self.signature:
            self.update_resume(prefs);return True
        switched=bool(self.signature and self.signature[0]!=source)
        if switched:self.limits.clear()
        self.signature=key
        self.mix.set_sensitive(source!='vk-music')
        self.mix_note.set_text(text('Choose another source for a personal mix.',
            'Для личного микса выбери другой источник.') if source=='vk-music' else
            text('A mix from your listening','Микс по твоим прослушиваниям'))
        saved,recent,artists=listening_sections(source,history,favorites.items.values(),memory.artist_affinity(source))
        self.stats.set_text(text(f'{len(saved)} saved  ·  {len(recent)} heard',f'{len(saved)} в избранном  ·  {len(recent)} прослушано'))
        self.data={'for-you':recent[:3],'favorites':saved,'history':recent,'artists':artists}
        self.update_hero(prefs,artists,saved,recent)
        self.update_resume(prefs)
        self.fill()
        self.render_pins(prefs)
        self.render_month(history)
        self.render_preferences(history,prefs)
        self.discovery_stamp=None
        self.service_changed()
        if switched:self.dj.prepare_discoveries()
        return True

    def close(self,*_args):
        self.deactivate();self.unsubscribe()
        for image in self.hero_inputs:
            image._art_token=None;image.destroy()

    def update_hero(self,prefs,artists,saved,recent):
        hidden={name.casefold().strip() for name in prefs['hidden']}
        eligible=[item for item in (*artists,*prefs['pins'],*saved,*recent)
                  if item.get('artist','').casefold().strip() not in hidden]
        urls=tuple(dict.fromkeys(item['image'] for item in eligible if item.get('image')))[:3]
        key=self.music.host.source,urls
        if key!=self.hero_key:
            self.hero_key=key
            for index,image in enumerate(self.hero_inputs):
                image._art_token=None;self.hero_art.set_cover(index,None)
                if index<len(urls):
                    def loaded(pixels,index=index,stamp=key):
                        if self.hero_key==stamp:self.hero_art.set_cover(index,pixels)
                    self.artwork.load(image,urls[index],512,0,high_quality=True,on_loaded=loaded)
        names=list(dict.fromkeys(item['artist'] for item in eligible if item.get('artist')))[:3]
        if names and self.music.host.source!='vk-music':self.mix_note.set_text(' · '.join(names))

    def fill(self):
        key=self.open_page
        if key not in self.data:return
        section=self.rows[key];items=self.data[key]
        clear(section)
        if not items:
            hints={'for-you':text('Tracks you listen to appear here.','Здесь появятся треки, которые ты послушаешь.'),
                   'history':text('Tracks you listen to appear here.','Здесь появятся треки, которые ты послушаешь.'),
                   'favorites':text('Tap the heart on a cover to save a track.','Нажми сердечко на обложке, чтобы сохранить трек.'),
                   'artists':text('Listen and save tracks to see your favourite artists.',
                                  'Слушай и сохраняй треки, чтобы здесь появились любимые исполнители.')}
            hint=label(hints[key],'profile-caption',60);hint.set_margin_start(12)
            section.pack_start(hint,False,False,12)
        limit=self.limits.get(key,self.PAGE_SIZE)
        for index,item in enumerate(items[:limit]):
            if index:
                divider=Gtk.Box();divider.get_style_context().add_class('profile-divider')
                divider.set_margin_start(61);divider.set_margin_end(12)
                section.pack_start(divider,False,False,0)
            section.pack_start(self.item_row(item,key=='artists'),False,False,0)
        if len(items)>limit:
            def more():
                self.limits[key]=limit+self.PAGE_SIZE
                self.fill()
            section.pack_start(button(text('Show more','Показать ещё'),more),False,False,4)
        section.show_all()

    def item_row(self,item,artist):
        title=item['artist'] if artist else item['title']
        row=Gtk.Box(spacing=12)
        if item.get('image') and not artist:
            art=Gtk.Image()
            self.artwork.load(art,item['image'],39,6)
        else:
            art=Gtk.Image.new_from_icon_name('avatar-default-symbolic' if artist else
                                             'audio-x-generic-symbolic',Gtk.IconSize.MENU)
            art.set_size_request(39,39);art.set_pixel_size(20)
        row.pack_start(art,False,False,0)
        words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=1,valign=Gtk.Align.CENTER)
        words.pack_start(label(title,'profile-item-title',55),False,False,0)
        if not artist and item.get('artist'):
            words.pack_start(label(item['artist'],'profile-caption',55),False,False,0)
        row.pack_start(words,True,True,0)
        if artist and item['source']=='youtube':
            return row
        action=self.open_artist if artist else self.music.favorites.play
        control=button('',lambda:action(item),'profile-item',title)
        control.remove(control.get_child())
        glyph=Gtk.Image.new_from_icon_name('go-next-symbolic' if artist else 'media-playback-start-symbolic',Gtk.IconSize.MENU)
        glyph.get_style_context().add_class('profile-action');glyph.set_valign(Gtk.Align.CENTER)
        row.pack_end(glyph,False,False,0)
        control.add(row)
        return control

    def play_mood(self,mood):
        if self.room:self.room.show_page('dj')
        self.dj.play_taste(mood)

    def resume_play(self):
        if self.has_bookmark:self.dj.resume_listening()
        elif self.resume_item:self.music.favorites.play(self.resume_item)
        elif self.room:self.room.show_page('library')

    def update_resume(self,prefs):
        bookmark=prefs['resume'];self.has_bookmark=bool(bookmark)
        fallback=self.data.get('for-you') or self.data.get('favorites') or []
        item=bookmark['track'] if bookmark else fallback[0] if fallback else {}
        self.resume_item=item
        self.resume_heading.set_text(text('Continue listening','Продолжить слушать') if bookmark else
            text('Start with a favourite','Начни с любимого') if item else text('Your music, close by','Твоя музыка рядом'))
        self.resume_title.set_text(item.get('title') or text('Make yourself at home','Устраивайся поудобнее'))
        self.resume_artist.set_text(item.get('artist') or text('Open your library and choose a track.',
                                                            'Открой коллекцию и выбери музыку.'))
        seconds=int(bookmark['position']) if bookmark else 0
        total=int(item.get('duration_ms',0))//1000
        self.resume_position.set_text(f'{seconds//60}:{seconds%60:02d} / {total//60}:{total%60:02d}' if bookmark else '')
        self.resume_button.set_label('▶' if item else text('Open library','В коллекцию'))
        self.resume_button.get_accessible().set_name(text('Continue listening','Продолжить слушать') if bookmark else
            text('Listen','Слушать') if item else text('Open library','Открыть коллекцию'))
        self.resume_progress.set_fraction(min(1,seconds/max(1,total)) if bookmark else 0)
        self.resume_progress.set_visible(bool(bookmark))
        self.room_button.set_visible(bool(bookmark and self.room and self.room.album_shelf.can_return()))
        self.resume_button.set_sensitive(not bookmark or (not self.music.loading and not self.dj.resume_timer))
        size=self.resume_image.get_size_request()[0]
        key=(self.music.host.source,item.get('uri'),item.get('image'),size)
        if key!=self.resume_key:
            self.resume_key=key
            if item.get('image'):
                self.resume_fallback.hide()
                self.artwork.load(self.resume_image,item['image'],size,11,high_quality=True)
            else:
                self.resume_image._art_token=None
                self.resume_image.clear();self.resume_fallback.show()

    def discovery_card(self,item):
        row=Gtk.Box(spacing=10)
        art=Gtk.Image()
        if item.get('image'):
            self.artwork.load(art,item['image'],self.discovery_size,11,high_quality=True)
        else:
            art=ProfileArt(('relax','focus','energy')[sum(map(ord,item['title']))%3])
            art.set_size_request(self.discovery_size,self.discovery_size)
        art.set_halign(Gtk.Align.CENTER)
        row.pack_start(art,False,False,0)
        words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3,valign=Gtk.Align.CENTER)
        for value,style in ((item['title'],'profile-discovery-title'),(item['artist'],'profile-caption')):
            caption=label(value,style,24);caption.set_lines(1);caption.set_ellipsize(Pango.EllipsizeMode.END)
            caption.set_tooltip_text(value)
            words.pack_start(caption,False,False,0)
        row.pack_start(words,True,True,0)
        play=Gtk.Image.new_from_icon_name('media-playback-start-symbolic',Gtk.IconSize.MENU)
        play.set_pixel_size(12)
        row.pack_end(play,False,False,0)
        reason=(text('Because you listen to ','В духе ')+str(item['_dj_related']) if item.get('_dj_related') else
                text('From your listening','Из твоих прослушиваний'))
        control=button('',lambda:self.music.favorites.play(item),'profile-discovery',
                       text('Listen to ','Слушать ')+item['title']+' · '+reason)
        control.set_tooltip_text(reason)
        control.remove(control.get_child());control.add(row)
        return control

    def service_changed(self):
        if not self.timer:return
        enabled=self.music.host.source!='vk-music' and not self.dj.busy
        self.mix.set_sensitive(self.music.host.source!='vk-music')
        for control in self.mood_buttons:control.set_sensitive(enabled)
        self.discovery_retry.set_sensitive(not self.dj.discovery_busy and self.music.host.source!='vk-music')
        key=(self.music.host.source,self.dj.discovery_key,self.dj.discovery_busy,self.dj.discovery_error,
             self.compact,self.discovery_size,
             tuple((item['uri'],item.get('image','')) for item in self.dj.discoveries))
        if key==self.discovery_stamp:return
        self.discovery_stamp=key
        rows=self.rows['discoveries'];clear(rows)
        if self.dj.discovery_busy:
            words=text('Finding music on your frequency…','Подбираю музыку на твоей частоте…')
        elif self.dj.discovery_error:words=self.dj.discovery_error
        else:words=text('Listen and save music to find new artists here.',
                        'Слушай и сохраняй музыку — здесь появятся открытия по твоему вкусу.')
        discoveries=[item for item in self.dj.discoveries if item.get('source')==self.music.host.source]
        items=discoveries
        if not items:
            known=(*self.data.get('favorites',[]),*self.data.get('history',[]))
            items=list({item['uri']:item for item in reversed(known)}.values())[::-1][:24]
        self.discovery_caption.set_visible(bool(items and not discoveries and (self.dj.discovery_busy or self.dj.discovery_error)))
        self.discovery_refresh.set_sensitive(bool(items))
        self.discovery_heading.set_text(text('Could become a favourite','Может стать любимым') if discoveries else
            text('Back in rotation','Снова в ротации') if items else
            text('Find your next favourite','Найди новую любимую музыку'))
        self.discovery_caption.set_text(text('Inspired by the music you love','По мотивам любимой музыки') if discoveries else
            words if self.dj.discovery_busy or self.dj.discovery_error else
            text('From your collection and listening','Из твоей коллекции и прослушиваний') if items else
            text('Start with your collection. Your taste will guide the rest.',
                 'Начни со своей коллекции. Дальше подстроимся под твой вкус.'))
        if not items:
            empty=Gtk.Box(spacing=12);empty.get_style_context().add_class('profile-empty')
            illustration=ProfileArt('relax');illustration.set_size_request(164,90)
            empty.pack_start(illustration,False,False,0)
            invitation=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5,valign=Gtk.Align.CENTER)
            invitation.pack_start(label(text('A little curiosity. A new favourite.',
                'Немного любопытства. Новая любимая музыка.'),'profile-item-title',55),False,False,0)
            invitation.pack_start(label(words,'profile-caption',65),False,False,0)
            open_library=button(text('Explore collection','Открыть коллекцию'),
                                lambda:self.room.show_page('library') if self.room else None)
            open_library.set_halign(Gtk.Align.START);invitation.pack_start(open_library,False,False,3)
            empty.pack_start(invitation,True,True,0)
            rows.attach(empty,0,0,1,1)
        columns=3 if self.compact else 4
        for index,item in enumerate(items[:columns]):
            rows.attach(self.discovery_card(item),index%columns,index//columns,1,1)
        rows.show_all()
        clear(self.discovery_all)
        for index,item in enumerate(items[:24]):
            self.discovery_all.attach(self.discovery_card(item),index%columns,index//columns,1,1)
        self.discovery_all.show_all()

    def pin_album(self):
        ref=album_ref(self.music.host)
        if ref:
            ref['image']=self.music.host.art_url or ''
            if not self.dj.profile_preferences.toggle_pin(self.music.host.source,ref):
                self.pin_hint.set_text(text('Could not save your shelf. Try again.','Не удалось сохранить полку. Попробуй ещё раз.'))
                return
        self.refresh()

    def render_pins(self,prefs):
        clear(self.pin_box)
        self.pin_hint.set_text('')
        self.pin_empty.set_visible(not bool(prefs['pins']))
        for item in prefs['pins']:
            tile=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
            art=Gtk.Image()
            if item.get('image'):self.artwork.load(art,item['image'],90,10,high_quality=True)
            else:
                art=ProfileArt('mix');art.set_size_request(90,90)
            cover=button('',lambda item=item:self.open_album(item) if self.open_album else None,
                         'profile-item',item['title'])
            cover.remove(cover.get_child());cover.add(art)
            tile.pack_start(cover,False,False,0)
            tile.pack_start(label(item['title'],'profile-caption',14),False,False,0)
            def unpin(item=item):
                if self.dj.profile_preferences.toggle_pin(self.music.host.source,item):self.refresh()
            tile.pack_start(button(text('Unpin','Открепить'),unpin,'profile-item'),False,False,0)
            self.pin_box.add(tile)
        self.pin_box.show_all()

    def render_month(self,history):
        clear(self.month_content)
        self.month_panels=None
        today=date.today()
        month=today.strftime('%Y-%m')
        cutoff=time.mktime(today.replace(day=1).timetuple())
        records=sorted((item for item in history.values()
                        if item.get('month')==month and int(item.get('month_listen',0))>0),
                       key=lambda item:(-item['month_listen'],item.get('title','').casefold()))
        new=sorted((item for item in records if item.get('first',0)>=cutoff),
                   key=lambda item:item['first'],reverse=True)
        artists={}
        for item in records:
            name=item.get('artist','').strip()
            if name:
                entry=artists.setdefault(name.casefold(),[name,0])
                entry[1]+=int(item['month_listen'])
        ranked=sorted(artists.values(),key=lambda entry:(-entry[1],entry[0].casefold()))
        russian=('Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь')
        heading=text(month_name[today.month],russian[today.month-1])
        hero=Gtk.Overlay()
        hero.get_style_context().add_class('month-hero')
        hero.add(ProfileArt('focus'))
        copy=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        copy.get_style_context().add_class('month-hero-copy')
        copy.pack_start(label(f'{heading} {today.year}','month-date'),False,False,0)
        if records:
            metrics=Gtk.Box(spacing=8,homogeneous=True,halign=Gtk.Align.START)
            for value,name in ((sum(int(item['month_listen']) for item in records),text('Listens','Прослушивания')),
                               (len(records),text('Unique tracks','Разные треки')),
                               (len(new),text('Heard for the first time','Впервые услышал'))):
                tile=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
                tile.get_style_context().add_class('month-metric')
                tile.pack_start(label(str(value),'month-value'),False,False,0)
                tile.pack_start(label(name,'profile-caption'),False,False,0)
                metrics.pack_start(tile,True,True,0)
            copy.pack_start(metrics,False,False,0)
        else:
            copy.pack_start(label(text('What will this month sound like?',
                                       'Что будет звучать в этом месяце?'),'profile-heading'),False,False,0)
            copy.pack_start(label(text('Listen in Ember and your month will take shape here.',
                                       'Послушай музыку в Ember, и здесь появятся итоги.'),'profile-subtitle',48),False,False,0)
        hero.add_overlay(copy)
        hero.set_size_request(1,166)
        self.month_content.pack_start(hero,False,False,0)

        if records:
            panels=self.month_panels=Gtk.Box(spacing=12,homogeneous=True)
            panels.set_orientation(Gtk.Orientation.VERTICAL if self.content_width<820 else Gtk.Orientation.HORIZONTAL)
            top=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
            top.get_style_context().add_class('month-panel')
            top.pack_start(label(text('Most played artists','Чаще всего звучали'),'profile-heading'),False,False,0)
            for rank,(name,count) in enumerate(ranked[:3],1):
                line=Gtk.Box(spacing=9)
                line.pack_start(label(f'{rank:02d}','month-rank'),False,False,0)
                detail=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
                title=Gtk.Box(spacing=8)
                title.pack_start(label(name,'profile-item-title',38),True,True,0)
                title.pack_end(label(str(count),'profile-caption'),False,False,0)
                detail.pack_start(title,False,False,0)
                meter=Gtk.ProgressBar()
                meter.get_style_context().add_class('month-meter')
                meter.set_fraction(count/ranked[0][1])
                meter.get_accessible().set_name(name)
                detail.pack_start(meter,False,False,0)
                line.pack_start(detail,True,True,0)
                top.pack_start(line,False,False,0)
            if ranked:panels.pack_start(top,True,True,0)

            first=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
            first.get_style_context().add_class('month-panel')
            first.pack_start(label(text('First listens','Первые знакомства'),'profile-heading'),False,False,0)
            for record in new[:3]:
                if item:=track(record,self.music.host.source):
                    first.pack_start(self.item_row(item,False),False,False,0)
                else:
                    first.pack_start(label(record.get('title',''),'profile-item-title',45),False,False,0)
            if not new:
                first.pack_start(label(text('New tracks you hear this month will appear here.',
                                            'Здесь появятся треки, которые ты впервые услышишь в этом месяце.'),
                                       'profile-caption',46),False,False,0)
            panels.pack_start(first,True,True,0)
            self.month_content.pack_start(panels,False,False,0)
        self.month_content.show_all()

    def preference_changed(self,action):
        result=action()
        if result is False:
            self.preference_notice.set_text(text('Could not save the change. Try again.',
                                                 'Не удалось сохранить изменение. Попробуй ещё раз.'))
            return
        self.dj.catalog.cache.clear();self.dj.discovery_key=None
        self.refresh()
        self.dj.prepare_discoveries(refresh=True)

    def render_preferences(self,history,prefs):
        box=self.preference_content;clear(box)
        box.pack_start(label(text('Tune your recommendations','Настрой свою частоту'),'profile-heading'),False,False,0)
        box.pack_start(label(text('Excluded listening stays in history but does not shape your taste.',
            'Исключённые прослушивания остаются в истории и перестают влиять на музыкальный вкус.'),
            'profile-caption',75),False,False,0)
        self.preference_notice=label('','profile-caption',75);box.pack_start(self.preference_notice,False,False,0)
        source=self.music.host.source
        for name in prefs['hidden']:
            row=Gtk.Box(spacing=8)
            row.pack_start(label(name,'profile-item-title',50),True,True,0)
            row.pack_end(button(text('Restore artist','Вернуть исполнителя'),
                lambda name=name:self.preference_changed(lambda:self.dj.profile_preferences.hide_artist(source,name,False))),False,False,0)
            box.pack_start(row,False,False,0)
        for key,item in sorted(history.items(),key=lambda entry:-entry[1].get('last',0))[:24]:
            row=Gtk.Box(spacing=8)
            row.pack_start(label(item['title']+' · '+item['artist'],'profile-subtitle',55),True,True,0)
            def exclude(key=key,item=item):
                self.preference_changed(lambda:self.dj.memory.exclude(source,key,not item.get('excluded')))
            row.pack_end(button(text('Include','Учитывать') if item.get('excluded') else text('Exclude','Не учитывать'),exclude),False,False,0)
            if item.get('vote',0)<0:
                row.pack_end(button(text('Restore track','Вернуть трек'),lambda key=key:
                    self.preference_changed(lambda:self.dj.memory.restore(source,key))),False,False,0)
            elif item.get('artist') and item['artist'].casefold().strip() not in {name.casefold().strip() for name in prefs['hidden']}:
                row.pack_end(button(text('Hide artist','Скрыть артиста'),lambda item=item:
                    self.preference_changed(lambda:self.dj.profile_preferences.hide_artist(source,item['artist']))),False,False,0)
            box.pack_start(row,False,False,0)
        box.pack_start(label(text('These preferences apply to the selected music source.',
            'Эти предпочтения действуют для выбранного музыкального источника.'),'profile-caption',75),False,False,4)
        box.show_all()
