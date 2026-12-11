"""A reviewable import draft, with explicit local save and optional Apple export."""
from concurrent.futures import ThreadPoolExecutor
from math import sin, tau
from threading import Event

from gi.repository import GLib, Gtk, Pango

from album_shelf import ShelfDrawing
from cover_pause_paint import gradient, rounded
from discovery_panel import clear
from listening_library import button, label, scroll
from paths import CONFIG_DIR
from smart_import import DESCRIPTION_LIMIT, Match, PlaylistStore, Request, Resolver, SOURCE, TEXT_LIMIT, clean, from_description, parse_text
from source_picker import text

CSS=b'''
.smart-glass .smart-panel, .smart-glass .smart-preview {
  padding: 22px; border-radius: 24px; border: 1px solid rgba(238,222,193,.20);
  border-top-color: rgba(253,232,197,.31);
  background-color: rgba(27,28,28,.92);
  background-image: linear-gradient(135deg,rgba(253,197,122,.105),rgba(252,235,213,.016) 27%,rgba(193,212,214,0) 63%,rgba(158,95,66,.08));
  box-shadow: inset 0 1px rgba(255,244,221,.095), inset 0 -1px rgba(223,151,72,.09), 0 9px 23px rgba(0,0,0,.28);
}
.smoked-glass-theme .smart-glass .smart-panel,
.smoked-glass-theme .smart-glass .smart-preview {
  border-color: rgba(232,222,194,.43); border-top-color: rgba(255,222,164,.66);
  border-left-color: rgba(255,227,171,.47);
  background-color: rgba(17,29,25,.37);
  background-image: linear-gradient(130deg,rgba(255,201,125,.17),rgba(234,239,222,.045) 16%,rgba(230,239,225,0) 41%,rgba(212,235,230,.07) 76%,rgba(252,199,123,.14)),
                    linear-gradient(to bottom,rgba(247,237,196,.11),rgba(246,233,200,0) 17%,rgba(19,29,27,.28) 90%,rgba(228,186,128,.095));
  box-shadow: inset 0 0 0 2px rgba(246,220,172,.15), inset 0 0 0 4px rgba(13,16,14,.32),
              inset 0 4px 10px rgba(255,212,141,.13), inset 0 -3px 8px rgba(239,197,140,.13), 0 9px 22px rgba(0,0,0,.22);
}
.smart-glass .smart-input { border: 1px solid rgba(238,212,175,.22); border-radius: 14px;
  background-color: rgba(10,12,13,.44); box-shadow: inset 0 3px 8px rgba(0,0,0,.30);
  transition: border-color 180ms ease-out, box-shadow 180ms ease-out; }
.smart-glass .smart-input textview { font-size: 17px; }
.smart-glass .smart-results-title { color: #f5e5ce; font-size: 25px; font-weight: bold; }
.smart-glass .smart-page-title { font-size: 34px; }
.smart-glass .smart-review .stage-card-title { font-size: 16px; }
.smart-glass .smart-meta { color: #cabbab; font-size: 13px; }
.smart-glass .smart-preview {
  padding: 30px 28px; border-top-color: rgba(253,217,164,.50);
  border-bottom-color: rgba(232,163,86,.27);
  background-color: rgba(26,24,24,.94);
  background-image: linear-gradient(153deg,rgba(249,183,106,.14),rgba(247,217,179,.025) 35%,rgba(69,25,26,0) 64%,rgba(182,90,58,.12));
  box-shadow: inset 0 0 0 2px rgba(239,195,131,.055), inset 0 2px 6px rgba(255,209,139,.10), 0 10px 24px rgba(0,0,0,.29);
}
.smoked-glass-theme .smart-glass .smart-preview {
  background-color: rgba(23,30,26,.42); border-top-color: rgba(255,220,163,.67);
  border-bottom-color: rgba(253,190,108,.42);
  background-image: linear-gradient(135deg,rgba(255,209,138,.20),rgba(234,212,176,.035) 28%,rgba(200,218,191,0) 67%,rgba(239,161,91,.16));
}
.smart-glass .smart-preview .smart-results-title { text-shadow: 0 1px 9px rgba(229,161,99,.17); }
.smart-glass .smart-empty { color: #cabbab; font-size: 14px; }
.smart-glass .smart-brand { color: #dec294; font-size: 11px; letter-spacing: .45px; font-weight: bold; }
.smart-glass entry.smart-title-field { font-size: 18px; font-weight: bold; padding: 8px 11px; }
.smart-glass button.smart-action { font-size: 14px; padding: 11px 17px; }
.smart-glass .smart-compact .smart-preview { padding: 15px; }
.smart-glass .smart-compact .smart-page-title { font-size: 24px; }
.smart-glass .smart-compact .smart-results-title { font-size: 20px; }
.smart-glass .smart-compact .smart-input textview { font-size: 15px; }
.smart-glass .smart-input textview, .smart-glass .smart-input textview text {
  color: #f5e5ce; background-color: transparent; background-image: none; caret-color: #f4cb92;
}
.smart-glass .smart-input.smart-focused, .smart-glass entry.smart-field:focus { border-color: rgba(245,194,129,.69); }
.smart-glass .smart-input.smart-focused { box-shadow: inset 0 3px 8px rgba(0,0,0,.30), 0 0 10px rgba(238,163,82,.12); }
.smart-glass .smart-placeholder { color: #bfb2a2; font-size: 15px; padding: 12px 14px; }
.smart-glass entry.smart-field placeholder, .smart-popup entry.smart-field placeholder { color: #bdb1a4; }
.smart-glass entry.smart-field selection, .smart-popup entry.smart-field selection,
.smart-glass .smart-input textview text selection { color: #fff6e6; background-color: #655036; }
.smart-glass .smart-switch { padding: 3px; border-radius: 20px; border: 1px solid rgba(231,216,195,.21);
  background-color: rgba(13,17,21,.58); }
.smart-glass button.smart-mode, .smart-glass button.smart-pick, .smart-popup button.smart-pick {
  color: #eaddc8; padding: 6px 12px; border-radius: 13px; border: 1px solid rgba(238,217,186,.14);
  background-color: rgba(38,42,44,.84); background-image: linear-gradient(150deg,rgba(255,235,204,.075),rgba(255,235,204,0));
  box-shadow: inset 0 1px rgba(255,246,225,.09); text-shadow: none;
}
.smart-glass button.smart-mode { border-color: transparent; background-color: transparent; box-shadow: none; }
.smart-glass button.smart-mode:checked { color: #ffe2af; background-color: #494037; border-color: rgba(238,197,135,.4); }
.smart-glass button.smart-mode:hover, .smart-glass button.smart-pick:hover,
.smart-popup button.smart-pick:hover, .smart-popup button.smart-pick:focus { background-color: #45413c; }
.smart-glass button.smart-pick:disabled { color: #a99f91; background-color: rgba(38,42,44,.40); }
.smart-glass button.smart-mode:focus, .smart-glass button.smart-pick:focus {
  border-color: rgba(245,194,129,.69);
}
popover.smart-popup { color: #eadcc7; background-color: #242626; border: 1px solid rgba(237,216,190,.29); }
.smart-popup entry.smart-field, .smart-glass entry.smart-field { color: #f2e3ca; caret-color: #f4cb92;
  border-radius: 12px; padding: 7px 10px; border: 1px solid rgba(237,219,191,.23);
  background-color: rgba(12,14,15,.35); background-image: none; box-shadow: inset 0 1px rgba(255,244,221,.06); }
.smart-popup entry.smart-field:focus { border-color: rgba(245,194,129,.69); }
.smart-glass .smart-state { color: #e0b58a; font-size: 12px; }
.smart-glass .smart-state.smart-meta { color: #cabbab; }
.smart-glass .smart-review { padding: 7px 10px; border: 1px solid rgba(237,213,181,.14);
  border-radius: 12px; background-color: rgba(12,14,14,.23);
  background-image: linear-gradient(125deg,rgba(244,218,183,.045),rgba(195,224,237,0)); }
.smart-glass .smart-review.smart-selected {
  border-color: rgba(241,201,146,.22); border-left-color: rgba(245,184,110,.48);
  background-image: linear-gradient(125deg,rgba(248,203,139,.105),rgba(234,177,106,0) 70%);
}
.smart-glass .smart-review .smart-cover { border-radius: 7px; background-color: rgba(10,13,13,.35); }
.smart-glass checkbutton check {
  color: #171815; background: rgba(12,14,14,.50); border: 1px solid rgba(238,217,186,.38);
  border-radius: 5px; box-shadow: none; }
.smart-glass checkbutton check:checked {
  -gtk-icon-source: -gtk-icontheme("object-select-symbolic"); background-color: #e9bd7c; border-color: #f4d197; }
.smart-glass checkbutton:focus check { border-color: #ffe2af; }
.smart-glass button.smart-row-button {
  padding: 4px 8px; border-radius: 9px; font-size: 13px;
}
.smoked-glass-theme .smart-glass button.smart-mode:checked, .smoked-glass-theme .smart-glass button.smart-pick {
  background-color: rgba(47,55,43,.56); border-top-color: rgba(253,223,174,.40);
  box-shadow: inset 0 1px rgba(255,240,204,.20), inset 0 -1px rgba(228,174,108,.18);
}
.smoked-glass-theme .smart-glass button.smart-mode:checked {
  border-color: rgba(247,205,142,.59); box-shadow: inset 0 0 8px rgba(255,206,132,.20);
}
.smoked-glass-theme .smart-glass button.smart-mode:focus, .smoked-glass-theme .smart-glass button.smart-pick:focus {
  border-color: #f5c281;
}
'''

STATES={'exact':('Matched','Найдено'),'suggested':('Closest match','Ближайшее совпадение'),
        'missing':('No matching track','Совпадений нет'),'error':('Search unavailable','Поиск недоступен')}


class SmartImportView(Gtk.Box):
    def __init__(self,music,artwork,brain,back):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        self.get_style_context().add_class('smart-glass')
        self.music,self.host,self.artwork,self.brain=music,music.host,artwork,brain
        self.store=PlaylistStore(CONFIG_DIR/'smart-playlists.json')
        self.resolver=Resolver(music.repository,self.apple_request)
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='ember-import')
        self.export_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='ember-import-save')
        self.job=None
        self.exporting=False
        self.closed=False
        self.matches=[]
        self.loaded=None

        self.body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
        self.scroller=scroll(self.body)
        self.scroller.set_policy(Gtk.PolicyType.EXTERNAL,Gtk.PolicyType.AUTOMATIC)
        self.pack_start(self.scroller,True,True,0)

        self.header=header=Gtk.Box(spacing=12)
        back_button=button(text('‹ Collection','‹ Коллекция'),back,'smart-pick')
        back_button.set_valign(Gtk.Align.CENTER)
        header.pack_start(back_button,False,False,0)
        heading=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        heading.pack_start(label('Smart Import','smart-brand'),False,False,0)
        page_title=label(text('Import a playlist','Импорт плейлиста'),'stage-library-title',26)
        page_title.get_style_context().add_class('smart-page-title')
        heading.pack_start(page_title,False,False,0)
        heading.pack_start(label(text('From a track list or description.',
                                      'Из списка треков или описания.'),'smart-meta',48),False,False,0)
        header.pack_start(heading,True,True,0)
        self.saved,self.saved_popup,self.saved_items=self.picker(text('Saved imports','Сохранённые импорты'))
        self.saved.set_valign(Gtk.Align.CENTER)
        header.pack_end(self.saved,False,False,0)
        self.body.pack_start(header,False,False,0)

        self.workspace=Gtk.Box(spacing=16)
        self.body.pack_start(self.workspace,False,False,0)
        self.composer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=15)
        self.composer.get_style_context().add_class('smart-panel')
        self.workspace.pack_start(self.composer,False,False,0)
        composer=self.composer
        composer.pack_start(label(text('Source text','Исходный текст'),'smart-results-title',22),False,False,0)
        modes=Gtk.Box(spacing=3,halign=Gtk.Align.START)
        modes.get_style_context().add_class('smart-switch')
        self.list_mode=Gtk.RadioButton.new_with_label_from_widget(None,text('Track list','Список треков'))
        self.description_mode=Gtk.RadioButton.new_with_label_from_widget(self.list_mode,text('Description','Описание'))
        self.description_mode.get_accessible().set_description(text('Build a track list with the local model.',
                                                                    'Подбирает список треков локальной моделью.'))
        for mode in (self.list_mode,self.description_mode):
            mode.set_mode(False)
            mode.get_style_context().add_class('smart-mode')
            modes.pack_start(mode,False,False,0)
        composer.pack_start(modes,False,False,0)

        input_box=self.input_box=Gtk.ScrolledWindow()
        input_box.get_style_context().add_class('smart-input')
        input_box.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        input_box.set_min_content_height(286)
        self.input=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR,accepts_tab=False)
        self.input.set_left_margin(13);self.input.set_right_margin(13);self.input.set_top_margin(10)
        self.input.get_accessible().set_name(text('Paste your text','Вставь текст'))
        self.input.get_buffer().connect('changed',self.input_changed)
        self.input.connect('focus-in-event',lambda *_:input_box.get_style_context().add_class('smart-focused'))
        self.input.connect('focus-out-event',lambda *_:input_box.get_style_context().remove_class('smart-focused'))
        input_box.add(self.input)
        editor=Gtk.Overlay()
        editor.add(input_box)
        self.placeholder=label('','smart-placeholder',60)
        self.placeholder.set_valign(Gtk.Align.START);self.placeholder.set_halign(Gtk.Align.START)
        self.placeholder.set_no_show_all(True)
        editor.add_overlay(self.placeholder);editor.set_overlay_pass_through(self.placeholder,True)
        composer.pack_start(editor,True,True,0)

        actions=Gtk.Box(spacing=8)
        self.search=button(text('Find tracks','Найти треки'),self.start,'stage-accent')
        self.search.get_style_context().add_class('smart-action')
        self.cancel_button=button(text('Cancel search','Отменить поиск'),self.cancel)
        self.count=label('','stage-library-note')
        self.cancel_button.set_no_show_all(True)
        for widget in (self.search,self.cancel_button):
            actions.pack_start(widget,False,False,0)
        actions.pack_end(self.count,False,False,0)
        composer.pack_start(actions,False,False,0)
        self.preview_stack=Gtk.Stack(hhomogeneous=False,vhomogeneous=False)
        self.preview_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.preview_stack.set_transition_duration(235)
        self.workspace.pack_start(self.preview_stack,True,True,0)
        self.empty=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,
                           halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
        self.empty.get_style_context().add_class('smart-preview')
        self.preview_content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,
                                     halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
        self.empty.pack_start(self.preview_content,True,True,0)
        self.preview_art=self.playlist_preview_art()
        self.preview_content.pack_start(self.preview_art,False,False,0)
        draft_title=text('Playlist preview','Будущий плейлист')
        preview_title=Gtk.Label(label=draft_title)
        preview_title.get_style_context().add_class('smart-results-title')
        self.preview_content.pack_start(preview_title,False,False,0)
        self.preview_hint=label('','smart-empty',38)
        self.preview_hint.set_halign(Gtk.Align.CENTER)
        self.preview_hint.set_justify(Gtk.Justification.CENTER)
        self.preview_content.pack_start(self.preview_hint,False,False,0)
        self.preview_spinner=Gtk.Spinner(halign=Gtk.Align.CENTER)
        self.preview_spinner.set_no_show_all(True)
        self.preview_content.pack_start(self.preview_spinner,False,False,0)
        self.preview_stack.add_named(self.empty,'preview')

        self.results=results=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        results.get_style_context().add_class('smart-panel')
        self.preview_stack.add_named(results,'results')
        results.pack_start(label(draft_title,'smart-results-title',24),False,False,0)
        self.title=Gtk.Entry(max_length=180,width_chars=14)
        title_hint=text('Playlist title','Название плейлиста')
        self.title.set_placeholder_text(title_hint)
        self.title.get_accessible().set_name(title_hint)
        self.title.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY,'document-edit-symbolic')
        self.title.set_icon_activatable(Gtk.EntryIconPosition.SECONDARY,False)
        self.title.connect('changed',lambda *_:self.controls())
        self.title.get_style_context().add_class('smart-field')
        self.title.get_style_context().add_class('smart-title-field')
        results.pack_start(self.title,False,False,0)

        self.rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
        self.results_scroll=scroll(self.rows)
        self.results_scroll.set_propagate_natural_height(True)
        self.results_scroll.set_max_content_height(420)
        self.results_scroll.set_no_show_all(True)
        self.results_scroll.get_child().show_all()
        results.pack_start(self.results_scroll,True,True,0)
        self.status=label('','smart-meta',60)
        self.status.set_no_show_all(True)
        self.status.connect('notify::label',self.status_changed)
        results.pack_start(self.status,False,False,0)

        self.footer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        self.footer.set_no_show_all(True)
        actions=Gtk.Box(spacing=7)
        self.result_count=label('','smart-meta',23)
        actions.pack_start(self.result_count,True,True,0)
        self.play=button(text('▶ Listen','▶ Слушать'),self.listen)
        self.save=button(text('Save in Ember','Сохранить в Ember'),self.save_local,'stage-accent')
        self.save.get_style_context().add_class('smart-action')
        for widget in (self.play,self.save):
            actions.pack_start(widget,False,False,0)
        self.footer.pack_start(actions,False,False,0)

        secondary=Gtk.Box(spacing=7)
        description_toggle=Gtk.ToggleButton(label=text('Playlist description','Описание плейлиста'))
        description_toggle.get_style_context().add_class('smart-pick')
        secondary.pack_start(description_toggle,False,False,0)
        self.export=button(text('In Apple Music ↗','В Apple Music ↗'),self.save_apple)
        secondary.pack_end(self.export,False,False,0)
        self.footer.pack_start(secondary,False,False,0)
        description_field=Gtk.Revealer()
        self.description=Gtk.Entry(max_length=180,width_chars=14)
        self.description.set_placeholder_text(text('Playlist description','Описание плейлиста'))
        self.description.connect('changed',lambda *_:self.controls())
        self.description.get_style_context().add_class('smart-field')
        description_field.add(self.description)
        description_toggle.connect('toggled',lambda toggle:description_field.set_reveal_child(toggle.get_active()))
        self.footer.pack_start(description_field,False,False,0)
        for child in self.footer.get_children():
            child.show_all()
        results.pack_start(self.footer,False,False,0)
        self.description_mode.connect('toggled',self.input_changed)
        self.connect('size-allocate',self.fit)
        self.input_changed()
        self.reload_saved()
        self.controls()
        self.status_changed(self.status,None)

    def status_changed(self,widget,_property):
        value=widget.get_text()
        widget.set_visible(bool(value))
        self.preview_hint.set_text(value or text('Found tracks will appear here.',
                                                  'Найденные треки появятся здесь.'))

    @staticmethod
    def playlist_preview_art():
        phase=0.
        last_frame=None
        tick_id=0
        points=[(step/40,sin(tau*step/80)**1.35) for step in range(41)]

        def paint(cr):
            width,height=canvas.get_allocated_width(),canvas.get_allocated_height()
            c=canvas.c
            c.cairo_save(cr)
            c.cairo_scale(cr,width,height)

            rounded(c,cr,.035,.075,.93,.825,.18)
            well=gradient(c,.10,0,.87,.94,((0,.091,.073,.065,.96),(.51,.095,.063,.050,.86),
                    (1,.160,.093,.062,.76)))
            c.cairo_set_source(cr,well);c.cairo_pattern_destroy(well);c.cairo_fill(cr)
            rounded(c,cr,.038,.079,.924,.817,.178)
            rim=gradient(c,.07,.08,.92,.89,((0,1,.75,.49,.47),(.31,.77,.51,.32,.11),
                    (.70,.88,.61,.35,.075),(1,1,.65,.34,.33)))
            c.cairo_set_source(cr,rim);c.cairo_pattern_destroy(rim)
            c.cairo_set_line_width(cr,.006);c.cairo_stroke(cr)

            glow=c.cairo_pattern_create_radial(.54,.44,.03,.54,.44,.44)
            for stop in ((0,1,.49,.13,.23),(.50,.96,.29,.05,.083),(1,.95,.25,.04,0)):
                c.cairo_pattern_add_color_stop_rgba(glow,*stop)
            c.cairo_set_source(cr,glow);c.cairo_pattern_destroy(glow);c.cairo_paint(cr)

            for baseline in (.30,.44,.58):
                c.cairo_move_to(cr,.104,baseline);c.cairo_line_to(cr,.896,baseline)
                c.cairo_set_source_rgba(cr,.97,.72,.44,.105)
                c.cairo_set_line_width(cr,.003);c.cairo_stroke(cr)

            sweep=phase/tau
            highlight=.13+.73*sweep
            sparkle=sin(tau*sweep/2)**2

            for index in range(3):
                upper=[]
                lower=[]
                for along,envelope in points:
                    x=.104+.792*along
                    roll=sin(tau*1.72*along-phase-index*.44)
                    ripple=sin(tau*2.85*along-2*phase+index*.6)
                    y=.445+envelope*(.102*roll+.027*ripple+(index-1)*.040)
                    depth=envelope*(.023+.019*(1+roll))
                    upper.append((x,y));lower.append((x,y+depth))
                c.cairo_move_to(cr,*upper[0])
                for point in upper[1:]+lower[::-1]:
                    c.cairo_line_to(cr,*point)
                c.cairo_close_path(cr)
                light=gradient(c,.10,0,.90,0,((0,.93,.40,.18,0),(.27,.96,.40,.16,.28),
                    (.53,1,.70,.38,.55-index*.10),(.82,1,.53,.23,.43-index*.085),(1,.91,.39,.18,0)))
                c.cairo_set_source(cr,light);c.cairo_pattern_destroy(light);c.cairo_fill(cr)

                if index==0:
                    c.cairo_move_to(cr,*upper[0])
                    for point in upper[1:]:
                        c.cairo_line_to(cr,*point)
                    glint=gradient(c,highlight-.13,0,highlight+.13,0,
                                   ((0,1,.63,.24,0),(.50,1,.88,.62,.94*sparkle),(1,1,.66,.23,0)))
                    c.cairo_set_source(cr,glint);c.cairo_pattern_destroy(glint)
                    c.cairo_set_line_width(cr,.009);c.cairo_stroke(cr)

            rounded(c,cr,.17,.73,.61,.021,.0105)
            c.cairo_set_source_rgba(cr,.98,.69,.38,.15);c.cairo_fill(cr)
            rounded(c,cr,.17,.73,.61,.021,.0105)
            reflection=.17+.61*sweep
            glint=gradient(c,reflection-.09,0,reflection+.09,0,
                           ((0,1,.64,.27,0),(.50,1,.79,.43,.48*sparkle),(1,1,.64,.27,0)))
            c.cairo_set_source(cr,glint);c.cairo_pattern_destroy(glint);c.cairo_fill(cr)
            c.cairo_restore(cr)

        canvas=ShelfDrawing(paint)
        canvas.set_size_request(328,156)
        canvas.set_halign(Gtk.Align.CENTER)
        settings=canvas.get_settings()

        def advance(widget,clock):
            nonlocal phase,last_frame
            now=clock.get_frame_time()
            if last_frame is not None:
                seconds=min(.05,max(0.,(now-last_frame)/1_000_000))
                phase=(phase+seconds*tau/8.5)%tau
            last_frame=now
            widget.queue_draw()
            return GLib.SOURCE_CONTINUE

        def stop(*_):
            nonlocal tick_id,last_frame
            if tick_id:
                canvas.remove_tick_callback(tick_id)
                tick_id=0
            last_frame=None

        def sync(*_):
            nonlocal tick_id
            if canvas.get_mapped() and settings.get_property('gtk-enable-animations'):
                if not tick_id:
                    tick_id=canvas.add_tick_callback(advance)
            else:
                stop()

        handler=settings.connect('notify::gtk-enable-animations',sync)
        canvas.connect('map',sync)
        canvas.connect('unmap',stop)
        canvas.connect('destroy',lambda *_:settings.disconnect(handler))
        return canvas

    def fit(self,_widget,allocation):
        inset=max(0,(allocation.width-1640)//2)
        if self.scroller.get_margin_start()!=inset:
            self.scroller.set_margin_start(inset)
            self.scroller.set_margin_end(inset)
        width=allocation.width-2*inset
        wide=width>=1000
        orientation=Gtk.Orientation.HORIZONTAL if wide else Gtk.Orientation.VERTICAL
        if self.workspace.get_orientation()!=orientation:
            self.workspace.set_orientation(orientation)
            self.input_box.set_min_content_height(286 if wide else 112)
            self.results_scroll.set_max_content_height(420 if wide else 240)
            self.preview_art.set_size_request(388 if wide else 250,183 if wide else 69)
            style=self.body.get_style_context()
            if wide:style.remove_class('smart-compact')
            else:style.add_class('smart-compact')
            self.fit_results()
        stretch=wide and allocation.height>=505
        # Leave breathing room before the fixed playback controls, not a second empty band.
        header_height=self.header.get_preferred_height()[1]
        workspace_height=allocation.height-header_height-self.body.get_spacing()-26 if stretch else -1
        if self.workspace.get_size_request()[1]!=workspace_height:
            self.workspace.set_size_request(-1,workspace_height)
        align=Gtk.Align.FILL if stretch else Gtk.Align.CENTER
        if self.empty.get_halign()!=align:
            self.empty.set_halign(align)
            self.empty.set_valign(align)
        preview_width=-1 if stretch else 320
        if self.empty.get_size_request()[0]!=preview_width:
            self.empty.set_size_request(preview_width,-1)
        composer_width=int((width-16)*.52) if wide else -1
        if self.composer.get_size_request()[0]!=composer_width:
            self.composer.set_size_request(composer_width,-1)

    def fit_results(self):
        height=0
        if self.workspace.get_orientation()==Gtk.Orientation.VERTICAL:
            height=min(240,self.rows.get_preferred_height()[1])
        if self.results_scroll.get_min_content_height()!=height:
            self.results_scroll.set_min_content_height(height)

    @staticmethod
    def picker(title,arrow=True):
        control=Gtk.MenuButton(label=title+'  ▾' if arrow else title)
        control.get_style_context().add_class('smart-pick')
        popup=Gtk.Popover.new(control)
        popup.get_style_context().add_class('smart-popup')
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4,margin=8)
        viewport=scroll(box)
        viewport.set_min_content_width(240)
        viewport.set_propagate_natural_height(True)
        viewport.set_max_content_height(260)
        popup.add(viewport)
        viewport.show_all()
        control.set_popover(popup)
        return control,popup,box

    def input_changed(self,*_):
        value=self.input.get_buffer()
        if value.get_char_count()>TEXT_LIMIT:
            value.delete(value.get_iter_at_offset(TEXT_LIMIT),value.get_end_iter())
            return
        empty=value.get_char_count()==0
        self.placeholder.set_visible(empty)
        self.placeholder.set_text(text('For example:\nAir — La femme d’argent\nDaft Punk — Touch',
                                       'Например:\nAir — La femme d’argent\nDaft Punk — Touch') if self.list_mode.get_active() else
                                  text('Example: two quiet tracks by Air or Daft Punk.',
                                       'Например: два спокойных трека Air или Daft Punk.'))
        if self.list_mode.get_active():
            number=len(parse_text(self.input_text()))
            self.count.set_text(text(f'Tracks: {number} / 32',f'Треков: {number} / 32'))
        else:
            self.count.set_text(text(f'Up to 12 tracks · first {DESCRIPTION_LIMIT} characters',
                                     f'До 12 треков · первые {DESCRIPTION_LIMIT} символов'))
        self.controls()

    def input_text(self):
        buffer=self.input.get_buffer()
        return buffer.get_text(buffer.get_start_iter(),buffer.get_end_iter(),False)

    def apple_request(self,*args,**kwargs):
        return self.host.apple_web.request(*args,**kwargs)

    def supports_source(self):
        return self.host.source==SOURCE and getattr(self.host,'apple_mode',None)=='native'

    def activate(self):
        self.input_changed()
        if not self.supports_source():
            self.status.set_text(text('Select the built-in Apple Music source.',
                                      'Выбери встроенный источник Apple Music.'))
        elif not self.matches and not self.job:
            self.status.set_text('')

    def controls(self):
        if not hasattr(self,'export'):return
        active=self.supports_source() and not self.closed
        idle=not self.job
        selected=self.selected()
        picked=bool(selected)
        unchanged=bool(self.loaded and selected==self.loaded['items']
            and clean(self.title.get_text())==self.loaded['title']
            and clean(self.description.get_text())==self.loaded['description'])
        can_search=active and idle and bool(self.input_text().strip())
        can_save=idle and picked and not unchanged and bool(self.title.get_text().strip())
        for control,enabled in ((self.search,can_search),(self.save,can_save)):
            control.set_sensitive(enabled)
            control.set_opacity(1 if enabled else .54)
        self.cancel_button.set_visible(not idle)
        count=len(self.matches)
        missing=sum(row.state=='missing' for row in self.matches)
        included=text(f'In playlist: {len(selected)}',f'В плейлисте: {len(selected)}')
        if missing:
            included+=text(f' · Not found: {missing}',f' · Не найдено: {missing}')
        self.result_count.set_text(included if count else '')
        self.preview_stack.set_visible_child_name('results' if count else 'preview')
        searching=not count and not idle
        self.preview_spinner.set_visible(searching)
        if searching:self.preview_spinner.start()
        else:self.preview_spinner.stop()
        self.title.set_sensitive(idle)
        self.results_scroll.set_visible(bool(count))
        self.rows.set_sensitive(active and idle)
        self.fit_results()
        self.footer.set_visible(bool(count) and idle)
        self.play.set_sensitive(active and idle and picked)
        self.export.set_sensitive(active and idle and not self.exporting and unchanged and not self.loaded['export'])

    def selected(self):
        return [row.candidates[row.chosen] for row in self.matches if row.chosen>=0]

    def start(self):
        if self.job or not self.supports_source():return
        value=self.input_text().strip()
        model=self.description_mode.get_active()
        self.matches=[]
        self.loaded=None
        self.render()
        if not self.title.get_text().strip():self.title.set_text(text('Imported mix','Импортированный микс'))
        self.status.set_text(text('Running the local model…','Подбираю треки локальной моделью…') if model else
                             text('Searching Apple Music…','Ищу в Apple Music…'))
        def work(alive, token):
            self.resolver.cache.clear()
            requests=from_description(self.brain,value,alive) if model else parse_text(value)
            for index,request in enumerate(requests,1):
                if not alive():break
                try:result=self.resolver.resolve(request)
                except (OSError,ValueError,RuntimeError) as error:
                    result=Match(request,[],'error')
                    if getattr(error,'code','')=='SIGN_IN_REQUIRED':
                        raise PermissionError from error
                GLib.idle_add(self.add_row,token,result,index,len(requests))
            return len(requests)
        self.submit(work,self.completed)

    def submit(self,work,done):
        token=Event()
        self.job=(token,self.pool.submit(work,lambda:not token.is_set() and self.supports_source(),token))
        self.job[1].add_done_callback(lambda future:GLib.idle_add(self.finish,token,future,done))
        self.controls()

    def finish(self,token,future,done):
        if self.closed or not self.job or self.job[0] is not token:return False
        self.job=None
        if self.supports_source():done(future)
        self.controls()
        return False

    def add_row(self,token,match,index,total):
        if self.job and self.job[0] is token and self.supports_source():
            self.matches.append(match)
            self.rows.pack_start(self.row(match),False,False,0)
            self.rows.get_children()[-1].show_all()
            self.status.set_text(text(f'Searched {index} of {total}',f'Проверено {index} из {total}'))
            self.controls()
        return False

    def completed(self,future):
        try: count=future.result()
        except FileNotFoundError:
            message=text('Set up local AI in DJ settings, or use Track list.',
                         'Подготовь локальную модель в настройках DJ или выбери «Список треков».')
        except PermissionError:
            message=text('Sign in to Apple Music in Accounts and retry.',
                         'Войди в Apple Music в разделе «Аккаунты» и повтори поиск.')
        except Exception:
            message=text('Could not complete the search. Try again.','Не удалось закончить поиск. Попробуй ещё раз.')
        else:
            message=('' if count else
                     text('No tracks recognised. You can try “Artist — Title” or Description.',
                          'Треки не распознаны. Попробуй «Исполнитель — Трек» или режим «Описание».'))
        self.status.set_text(message)
        self.render()
        if self.matches:
            GLib.idle_add(self.reveal_results,priority=GLib.PRIORITY_LOW)

    def reveal_results(self):
        if self.get_mapped() and self.workspace.get_orientation()==Gtk.Orientation.VERTICAL:
            position=self.results.translate_coordinates(self.body,0,0)
            if position:
                self.scroller.get_vadjustment().set_value(position[1])
        return GLib.SOURCE_REMOVE

    def cancel(self,*_):
        if self.job:
            token,future=self.job
            token.set();future.cancel()
            self.job=None
            self.status.set_text(text('Search stopped. Results already found are still available.',
                                      'Поиск остановлен. Уже найденные треки на месте.'))
            self.controls()

    def row(self,match):
        panel=Gtk.Box(spacing=10)
        panel.get_style_context().add_class('smart-review')
        include=Gtk.CheckButton(valign=Gtk.Align.CENTER)
        include.get_accessible().set_name(text(f'Include {match.request.display}',f'Добавить {match.request.display}'))
        include.set_sensitive(bool(match.candidates))
        panel.pack_start(include,False,False,0)
        cover=Gtk.Image()
        cover.set_size_request(52,52)
        cover.get_style_context().add_class('smart-cover')
        panel.pack_start(cover,False,False,0)

        words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2,valign=Gtk.Align.CENTER)
        caption=label('','stage-card-title',32)
        subtitle=label('','smart-state',44)
        for line in (caption,subtitle):
            line.set_lines(1)
            line.set_ellipsize(Pango.EllipsizeMode.END)
            words.pack_start(line,False,False,0)
        panel.pack_start(words,True,True,0)

        actions=Gtk.Box(spacing=3,valign=Gtk.Align.CENTER)
        panel.pack_start(actions,False,False,0)
        for arrow,delta,name in (('↑',-1,text('Move track up','Переместить трек вверх')),
                                 ('↓',1,text('Move track down','Переместить трек вниз'))):
            control=button(arrow,lambda delta=delta:self.move(match,delta),accessible=name)
            control.get_style_context().add_class('smart-row-button')
            actions.pack_start(control,False,False,0)
        menu,popup,options=self.picker('⋯',arrow=False)
        menu.get_accessible().set_name(text('Track options','Действия с треком'))
        menu.get_style_context().add_class('smart-row-button')
        actions.pack_start(menu,False,False,0)

        last=match.chosen
        def update_selection():
            style=panel.get_style_context()
            if match.chosen>=0:style.add_class('smart-selected')
            else:style.remove_class('smart-selected')

        def display():
            if last>=0:
                item=match.candidates[last]
                caption.set_text(item['title'])
                subtitle.set_text(item['artist'])
                subtitle.get_style_context().add_class('smart-meta')
                self.artwork.load(cover,item['image'],52,7)
            else:
                caption.set_text(match.request.display)
                subtitle.set_text(text(*STATES[match.state]))
            include.set_active(match.chosen>=0)
            update_selection()

        def select(index):
            nonlocal last
            last=match.chosen=index
            popup.popdown()
            display()
            self.controls()

        def toggle(check):
            if check.get_active()==(match.chosen>=0):
                return
            match.chosen=last if check.get_active() else -1
            update_selection()
            self.controls()

        for index,item in enumerate(match.candidates):
            name=' · '.join(filter(None,(item['title'],item['artist'],item['album'])))
            options.pack_start(self.option(name,lambda index=index:select(index)),False,False,0)

        query=Gtk.Entry(max_length=180,width_chars=20)
        query.get_style_context().add_class('smart-field')
        query.set_placeholder_text(text('Correct search','Уточнить поиск'))
        def retry():
            popup.popdown()
            self.retry(match,query.get_text())
        query.connect('activate',lambda *_:retry())
        options.pack_start(query,False,False,0)
        options.pack_start(self.option(text('Search again','Повторить поиск'),retry),False,False,0)
        options.show_all()
        display()
        include.connect('toggled',toggle)
        return panel

    @staticmethod
    def option(value,action):
        item=button(value,action,'smart-pick')
        caption=item.get_child()
        caption.set_xalign(0)
        caption.set_max_width_chars(40)
        caption.set_ellipsize(Pango.EllipsizeMode.END)
        return item

    def render(self):
        clear(self.rows)
        for match in self.matches:self.rows.pack_start(self.row(match),False,False,0)
        self.rows.show_all()
        self.controls()

    def move(self,match,delta):
        if self.job:return
        index=self.matches.index(match)
        other=index+delta
        if 0<=other<len(self.matches):
            self.matches[index],self.matches[other]=self.matches[other],match
            row=self.rows.get_children()[index]
            self.rows.reorder_child(row,other)
            self.controls()

    def retry(self,match,value):
        if self.job or not self.supports_source():return
        requests=parse_text(value.strip()) if value.strip() else [match.request]
        if not requests:return
        self.status.set_text(text('Searching again…','Повторяю поиск…'))
        def done(future):
            try:result=future.result()
            except Exception:result=Match(requests[0],[],'error')
            self.matches[self.matches.index(match)]=result
            self.status.set_text(text('Review the updated match.','Проверь обновлённое совпадение.'))
            self.render()
        self.submit(lambda _alive,_token:self.resolver.resolve(requests[0],refresh=True),done)

    def listen(self):
        if self.supports_source() and (items:=self.selected()):
            self.music.play_now(items[0],items)

    def reload_saved(self):
        clear(self.saved_items)
        self.saved.set_sensitive(bool(self.store.playlists))
        for value in reversed(self.store.playlists):
            self.saved_items.pack_start(self.option(value['title'],
                lambda ident=value['id']:self.open_saved(ident)),False,False,0)
        self.saved_items.show_all()

    def open_saved(self,ident):
        self.saved_popup.popdown()
        value=next((v for v in self.store.playlists if v['id']==ident),None)
        if not value:return
        self.cancel()
        self.loaded=value
        self.title.set_text(value['title'])
        self.description.set_text(value['description'])
        self.matches=[Match(Request(item['title'],item['artist']),[item],'exact',0)
                      for item in value['items']]
        message=text('Saved in Ember','Сохранено в Ember')
        if value['export']=='pending':
            message=text('Check Apple Music before creating another copy.',
                         'Проверь медиатеку Apple Music перед созданием ещё одной копии.')
        elif value['export']:message=text('Saved in Apple Music','Сохранено в Apple Music')
        self.status.set_text(message)
        self.render()
        GLib.idle_add(self.reveal_results,priority=GLib.PRIORITY_LOW)

    def save_local(self):
        try:self.loaded=self.store.add(self.title.get_text(),self.description.get_text(),self.selected())
        except (OSError,ValueError):
            self.status.set_text(text('Could not save this playlist.','Не удалось сохранить плейлист.'))
        else:
            self.reload_saved()
            self.status.set_text(text('Saved in Collection › Picks. You can also add it to Apple Music.',
                                      'Сохранено в «Коллекция › Подборки». Можно также добавить в Apple Music.'))
        self.controls()

    def save_apple(self):
        if not self.export.get_sensitive():return
        if getattr(self.host.apple_web,'state',{}).get('authorized') is False:
            self.status.set_text(text('Sign in to Apple Music before exporting.',
                                      'Войди в Apple Music перед экспортом.'))
            return
        playlist=self.loaded
        key=playlist['id']
        try:self.store.exported(key,'pending')
        except OSError:
            self.status.set_text(text('Could not save the export state.','Не удалось сохранить состояние экспорта.'))
            return
        self.loaded=dict(playlist,export='pending')
        self.exporting=True
        self.status.set_text(text('Creating a private playlist…','Создаю приватный плейлист…'))
        self.controls()
        def work():
            if not self.supports_source():raise PermissionError
            return self.host.apple_web.request('smartImport',action='create',name=playlist['title'],
                description=playlist['description'],ids=[item['id'] for item in playlist['items']])
        def done(future):
            self.exporting=False
            try:
                ident=future.result()['id']
                self.store.exported(key,ident)
            except Exception:
                message=text('The export could not be confirmed. Check your Apple Music library.',
                             'Не удалось подтвердить экспорт. Проверь медиатеку Apple Music.')
            else:
                if self.loaded and self.loaded['id']==key:self.loaded=dict(self.loaded,export=ident)
                message=text('Playlist created in Apple Music.','Плейлист создан в Apple Music.')
            if not self.closed:
                self.status.set_text(message)
                self.controls()
            return False
        self.export_pool.submit(work).add_done_callback(lambda future:GLib.idle_add(done,future))

    def close(self):
        self.closed=True
        self.cancel()
        self.pool.shutdown(wait=False,cancel_futures=True)
        self.export_pool.shutdown(wait=False,cancel_futures=True)
