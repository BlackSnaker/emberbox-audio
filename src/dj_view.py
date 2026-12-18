"""Ember DJ: voice and keyboard requests beside the live set."""
from functools import lru_cache
from gi.repository import Gtk,Pango,GdkPixbuf,GLib
from source_picker import text
from listening_library import label,button,scroll,duration
from glass_menu import GlassPopover
from discovery_panel import clear
from music_library import NAMES
from dj_service import MOOD_LABEL
from dj_setup import ready
from dj_signal import DJSignal,gradient
from cover_pause_paint import bindings,rounded
from math import sin,pi
import ctypes as C
from ctypes.util import find_library

CSS=b'''
.ember-stage .small-screen .stage-top-nav button.stage-tab { padding:7px 9px;font-size:10px; }
.ember-stage .dj-studio { padding: 3px 1px 5px; }
.dj-studio .dj-brand, .dj-studio .dj-kicker { color:#e7c698; font-size:12px; font-weight:600; letter-spacing:4px; }
.dj-studio .dj-kicker { letter-spacing:2px; font-size:11px; }
.dj-studio .dj-led { background:#ffc066; border-radius:99px; min-width:8px; min-height:8px;
  box-shadow:0 0 5px #ff8f2f,0 0 15px #fd7109; }
.dj-studio .dj-divider { background:rgba(245,200,146,.24); min-width:1px; min-height:20px; }
.ember-stage .dj-studio button { min-width:0;min-height:0;padding:0;
  background:transparent; color:#f2dec1; border:none;box-shadow:none;text-shadow:none;
  transition:background-color 180ms ease, border-color 180ms ease; }
.ember-stage .dj-studio button:focus { outline:1px solid rgba(255,214,148,.75);outline-offset:-1px; }
.ember-stage .dj-studio button.dj-icon { min-width:32px;min-height:32px;border-radius:20px; }
.ember-stage .dj-studio button.dj-icon:hover { background-color:rgba(255,229,182,.09); }
.ember-stage .dj-studio button.dj-microphone { border-radius:999px; }
.ember-stage .dj-studio button:disabled { opacity:.46; }
.dj-studio .dj-greeting { color:#fff1dc; font-size:46px; font-weight:bold; letter-spacing:-1px;
  text-shadow:0 3px 12px rgba(0,0,0,.24); }
.dj-studio .dj-composer { border:1px solid rgba(234,195,146,.45); border-radius:99px; padding:7px;
  background-color:rgba(15,14,13,.83);
  background-image:linear-gradient(165deg,rgba(251,218,172,.105),transparent 55%,rgba(255,193,111,.05));
  box-shadow:inset 0 1px 0 rgba(255,237,204,.16),0 5px 16px rgba(0,0,0,.21); }
.dj-studio .dj-composer.editing { border-color:rgba(255,205,136,.84);box-shadow:0 0 13px rgba(246,140,51,.13); }
.ember-stage .dj-studio entry.dj-prompt { color:#f9ecd4;background:transparent; padding:0 16px;
  font-size:17px; min-height:0;border:none;box-shadow:none; }
.ember-stage .dj-studio button.dj-send { min-width:46px;min-height:46px;border-radius:99px;
  background-image:linear-gradient(to bottom,#ffdda0,#e7a74f);box-shadow:inset 0 1px #ffedc5,0 2px 6px rgba(0,0,0,.45); }
.ember-stage .dj-studio button.dj-send:hover { background-image:linear-gradient(to bottom,#ffedc7,#ffc35e); }
.ember-stage .dj-studio button.dj-send:active { background-image:linear-gradient(to bottom,#dd9c47,#ffd691); }
.ember-stage .dj-studio button.dj-chip { border-radius:99px; padding:10px 20px; font-size:13px;
  border:1px solid rgba(235,202,155,.16); color:#f4e3ca;
  background-color:rgba(22,21,19,.74);
  background-image:linear-gradient(160deg,rgba(255,237,213,.073),transparent 74%);
  box-shadow:inset 0 1px 1px rgba(255,247,221,.06),0 4px 8px rgba(0,0,0,.11); }
.ember-stage .dj-studio button.dj-chip:hover { background-color:rgba(116,76,38,.44);border-color:rgba(252,193,115,.48); }
.ember-stage .dj-studio button.dj-vote { padding:10px 14px; }
.ember-stage .dj-studio button.dj-cancel { padding:5px 12px; }
.dj-studio .dj-status { font-size:12px;color:#edc796; }
.dj-studio .dj-panel { border:1px solid rgba(248,191,119,.44);border-top-color:rgba(255,219,168,.67);
  border-left-color:rgba(255,210,149,.58); border-radius:29px; padding:23px 24px;
  background-color:rgba(17,16,15,.9);
  background-image:linear-gradient(150deg,rgba(255,206,132,.16),transparent 66%);
  background-repeat:no-repeat;background-size:100% 94px;
  box-shadow:inset 0 1px rgba(255,247,220,.15); }
.dj-studio .dj-set { color:#fff0d9;font-size:32px;font-weight:bold;letter-spacing:-.7px; }
.dj-studio .dj-sub { color:#d5bda2;font-size:15px; }
.dj-studio .dj-detail { color:#d6b892;font-size:12px; }
.dj-studio .dj-echo { color:#b5a48c;font-size:11px; }
.ember-glass-menu.dj-options entry, .ember-glass-menu.dj-options combobox button {
  background:rgba(8,8,7,.6);color:#fff2df; border:1px solid rgba(255,215,173,.23);border-radius:13px;
  padding:6px 12px; box-shadow:none;text-shadow:none; }
.ember-glass-menu.dj-options entry:focus {border-color:#e8bc78;}
.ember-glass-menu.dj-options checkbutton { color:#eee0cb; padding:4px 2px; }
.dj-studio .dj-item {border:1px solid transparent; border-bottom-color:rgba(227,197,162,.10);padding:6px 13px;}
.dj-studio .dj-item:last-child { border-bottom-color:transparent; }
.dj-studio .dj-item.dj-current { border:1px solid rgba(255,208,139,.23); border-radius:17px;
  background-image:linear-gradient(117deg,rgba(244,173,88,.22),rgba(215,151,84,.056) 70%,rgba(223,176,112,.11));
  box-shadow:inset 0 1px rgba(255,229,195,.055); }
.ember-stage .dj-studio button.dj-record {border-radius:8px;}
.ember-stage .dj-studio button.dj-record:hover .dj-song { color:#ffcb7c; }
.dj-studio .dj-song { color:#fff2df;font-size:17px;font-weight:bold; }
.dj-studio .dj-byline { color:#cbb59a; font-size:14px; }
.dj-studio .dj-clock { color:#dec9ad; font-size:13px; }
.dj-studio .dj-footer { padding-top:14px;border-top:1px solid rgba(234,199,155,.18); }
.ember-stage .dj-studio.dj-compact .dj-panel {padding:12px 15px;border-radius:22px;}
.dj-studio.dj-compact .dj-greeting { font-size:32px;letter-spacing:-.7px; }
.dj-studio.dj-compact .dj-set { font-size:23px; }
.dj-studio.dj-compact .dj-song { font-size:14px; }
.dj-studio.dj-compact .dj-sub,.dj-studio.dj-compact .dj-byline,.dj-studio.dj-compact .dj-clock { font-size:12px; }
.dj-studio.dj-compact .dj-item {padding:6px 8px;}
.dj-studio.dj-compact .dj-composer {padding:5px;}
.dj-studio.dj-compact .dj-kicker,.dj-studio.dj-compact .dj-brand {font-size:10px;}
.ember-stage .dj-studio.dj-compact button.dj-send {min-height:34px;min-width:34px;}
.ember-stage .dj-studio.dj-compact entry.dj-prompt {font-size:14px;padding:0 10px;}
.ember-stage .dj-studio.dj-compact button.dj-chip {font-size:11px;padding:6px 11px;}
.dj-studio.dj-compact .dj-footer {padding-top:8px;}
.dj-studio.dj-compact .dj-detail,.dj-studio.dj-compact .dj-status {font-size:11px;}
.dj-studio.dj-short .dj-greeting {font-size:25px;}
.dj-studio.dj-short .dj-set {font-size:19px;}
.ember-stage .dj-studio.dj-short button.dj-icon {min-width:24px;min-height:24px;}
.ember-stage .dj-studio.dj-short .dj-panel {padding:8px 11px;}
.dj-studio.dj-short .dj-item {padding:4px 6px;}
.dj-studio.dj-short .dj-footer {padding-top:5px;}
'''
PHASES={'welcome':('Mood, a style, a few words. Then music.','Настроение, стиль, пара слов. Дальше — музыка.'),
 'understand':('Listening to your wish…','Понимаю твоё пожелание…'),
 'personal':('Tuning in to your taste…','Настраиваюсь на твои вкусы…'),
 'catalogue':('Finding the right records…','Подбираю подходящие записи…'),
 'clarify':('A little detail will help me tune in','Уточнение поможет настроиться на твою волну'),
 'playing':('Your wavelength is on air','Твоя волна в эфире'),
 'empty':('Let us try a different direction','Попробуем другое направление'),
 'error':('A small pause. We can try again.','Небольшая пауза. Можно попробовать ещё раз.')}
REASONS={'requested-artist':('From the requested artist’s catalogue','Из каталога выбранного исполнителя'),
 'similar':('Related by the music service','Похожий исполнитель по данным сервиса'),
 'requested-playlist':('From your requested playlist','Из выбранного плейлиста'),
 'requested-track':('Matches your track request','По твоему запросу'),
 'personal':('From your personal picks','Из твоих личных подборок'),
 'artist':('An artist you return to','Исполнитель, к которому ты возвращаешься'),
 'favorite':('From your favourites','Из твоего избранного'),
 'catalogue':('A catalogue discovery','Открытие из каталога'),
 'instrumental':('Labelled as instrumental','Инструментальная версия'),
 'mood':('A match in the collection or genre','Подходит по подборке или жанру')}


GLYPHS={
    'tune':'M3 7h3m5 0h10M3 17h10m5 0h3 M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0 M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
    'up':'M12 20V4m-7 7 7-7 7 7',
    'bars':'M3 19v-5m6 5V4m6 15V8m6 11v-7',
    'more':'M5 12h.1m6.9 0h.1m6.9 0h.1',
    'vote':'M7 10v11H3V10zM7 10c3-2 4-5 4-8 3-1 5 1 3 7h5c2 0 3 1 2 4l-2 6q-.6 2-3 2H7',
    'refresh':'M20 6v5h-5M4 18v-5h5M4 9a8.3 8.3 0 0 1 15.8 1.5M20 15a8.3 8.3 0 0 1-15.8-1.5',
    'end':'M9 9h6v6H9z M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0',
    'play':'M7 4l12 8-12 8z',
    'back':'M19 12H5m7-7-7 7 7 7',
}

@lru_cache(maxsize=32)
def glyph(name,size,color):
    transform='rotate(180 12 12)' if name=='down' else ''
    path=GLYPHS['vote' if name=='down' else name]
    weight=3.4 if name in ('bars','more') else 2.4 if name=='up' else 1.7
    svg=f"""<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24">
    <path d="{path}" transform="{transform}" stroke="{color}" stroke-linecap="round"
      stroke-linejoin="round" fill="none" stroke-width="{weight}"/></svg>"""
    loader=GdkPixbuf.PixbufLoader.new_with_type('svg')
    loader.write(svg.encode());loader.close()
    return loader.get_pixbuf()


def icon(name,size=18,color='#f5dfc2'):
    return Gtk.Image.new_from_pixbuf(glyph(name,size,color))


def control(child,action,description,style='dj-icon'):
    item=button('',action,style,description)
    item.remove(item.get_child());item.add(child)
    item.set_tooltip_text(description)
    item.set_valign(Gtk.Align.CENTER)
    return item


def line(value,style):
    result=label(value,style)
    result.set_ellipsize(Pango.EllipsizeMode.END)
    result.set_width_chars(1)
    return result


def styled(box,style):
    box.get_style_context().add_class(style)
    return box


def column(spacing=0):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=spacing)


def optional(parent,widget):
    widget.set_no_show_all(True)
    parent.pack_start(widget,False,False,0)
    return widget


def state(widget,name,on):
    context=widget.get_style_context()
    if on:context.add_class(name)
    else:context.remove_class(name)


def genre_label(genre):
    names={'jazz':'Джаз','rock':'Рок','pop':'Поп','classical':'Классика','ambient':'Эмбиент',
           'blues':'Блюз','electronic':'Электроника','hip hop':'Хип-хоп','house':'Хаус',
           'funk':'Фанк','techno':'Техно','soul':'Соул','metal':'Метал','indie':'Инди',
           'disco':'Диско','folk':'Фолк','reggae':'Регги','acoustic':'Акустика','lofi':'Лоу-фай',
           'synthwave':'Синтвейв','punk':'Панк','country':'Кантри','swing':'Свинг','deep house':'Дип-хаус',
           'post punk':'Постпанк','post rock':'Построк','psychedelic':'Психоделика','bossa nova':'Босанова',
           'trip hop':'Трип-хоп','dream pop':'Дрим-поп','shoegaze':'Шугейз','drum and bass':'Драм-н-бейс'}
    return text(genre.title(),names.get(genre,genre.title()))


def mix_details(intent,source):
    parts=[]
    if intent.mood in ('focus','relax'):parts.append(text('Mellow sound','Спокойное звучание'))
    elif intent.mood in ('energy','party'):parts.append(text('Upbeat sound','Энергичное звучание'))
    elif intent.mood!='any':parts.append(text(*MOOD_LABEL[intent.mood]))
    if len(intent.genres)>1:parts.append(', '.join(map(genre_label,intent.genres)))
    if intent.instrumental is True:parts.append(text('No vocals','Без вокала'))
    elif intent.instrumental is False:parts.append(text('With vocals','С вокалом'))
    if intent.avoid:parts.append(text('Excluding ','Исключая ')+', '.join(map(genre_label,intent.avoid)))
    return ' · '.join(parts) or source


def set_title(intent):
    if not intent:return text('Pick a starting point','С чего начнём?')
    if intent.mode=='artist' and intent.artists:return ', '.join(intent.artists)
    if intent.mode in ('playlist','lookup','theme'):return intent.query
    if intent.mode=='similar':return text('Sounds like ','В духе ')+(intent.query or ', '.join(intent.artists))
    if intent.genres:
        name=genre_label(intent.genres[0])
        suffix={'focus':(' for focus',' для работы'),'relax':(' to unwind',' для отдыха'),
                'party':(' for a party',' для вечеринки'),'energy':(' for energy',' для бодрости')}
        return name+text(*suffix.get(intent.mood,('','')))
    return intent.caption or text(*MOOD_LABEL[intent.mood])


class BubbleEntrance:
    """Animate only newly arrived recordings, without resizing the list."""
    duration=.78
    stagger=.106

    def __init__(self,box,*,portraits=False):
        self.portraits=portraits
        if portraits:
            self.duration=.52
            self.stagger=.048
        self.box=box
        self.tick=self.handler=0
        self.draw_callback=None
        box.connect('unmap',lambda *_:self.stop())

    def start(self,rows):
        if not rows or not self.box.get_mapped() or not self.motion():return
        c,signals,pointer=bindings()
        p=C.c_void_p
        self.paint_child=C.CDLL(find_library('gtk-3') or 'libgtk-3.so.0').gtk_container_propagate_draw
        self.paint_child.argtypes=[p,p,p]
        self.paint_child.restype=None
        c.cairo_clip_extents.argtypes=[p]+[C.POINTER(C.c_double)]*4
        c.cairo_clip_extents.restype=None
        self.layers={}
        self.glass={}
        c.cairo_surface_set_device_scale.argtypes=[p,C.c_double,C.c_double]
        c.cairo_surface_set_device_scale.restype=None
        self.delays={row:min(i,5)*self.stagger for i,row in enumerate(rows)}
        self.start_time=None
        self.elapsed=-1. if self.portraits else 0.
        self.draw_callback=C.CFUNCTYPE(C.c_int,p,p,p)(self.draw)
        self.handler=signals.g_signal_connect_data(pointer(self.box.__gpointer__,None),
                                                  b'draw',self.draw_callback,None,None,0)
        self.tick=self.box.add_tick_callback(self.advance)

    def motion(self):
        return self.box.get_settings().get_property('gtk-enable-animations')

    def stop(self):
        if self.tick:
            self.box.remove_tick_callback(self.tick)
            self.tick=0
        if self.handler:
            _,signals,pointer=bindings()
            signals.g_signal_handler_disconnect(pointer(self.box.__gpointer__,None),self.handler)
            self.handler=0
            self.draw_callback=None
            for _,surface in self.layers.values():
                bindings()[0].cairo_surface_destroy(surface)
            for surface in self.glass.values():
                bindings()[0].cairo_surface_destroy(surface)
            self.glass.clear()
            self.layers.clear()
            self.delays.clear()
            self.box.queue_draw()

    def advance(self,widget,clock):
        now=clock.get_frame_time()/1e6
        # Allocate the grid and rasterize visible portraits before starting
        # the timed part. A slow first layout must not skip the first frames.
        if self.portraits and self.elapsed<0:
            self.elapsed=0.
            widget.queue_draw()
            return True
        if self.start_time is None:self.start_time=now
        self.elapsed=now-self.start_time
        if not self.motion() or self.elapsed>=self.duration+max(self.delays.values()):
            self.tick=0
            self.stop()
            return False
        # Only invalidate the band of rows currently in motion.
        for row,delay in self.delays.items():
            if delay<=self.elapsed<=delay+self.duration+.05:
                row.queue_draw()
        return True

    def layer(self,c,row,parent,widget,x,y,w,h):
        # Render the GTK text and artwork at native density once per entrance.
        # A late thumbnail or a new current track invalidates just its row.
        scale=row.get_scale_factor()
        if self.portraits:
            key=(w,h,scale,row.portrait.get_pixbuf() if row.portrait else None,row.get_state_flags())
        else:
            key=(w,h,scale,row.thumbnail.get_pixbuf(),row.equalizer.get_visible(),
                 row.get_style_context().has_class('dj-current'))
        previous,surface=self.layers.get(row,(None,None))
        if key==previous:return surface
        if surface:c.cairo_surface_destroy(surface)
        surface=c.cairo_image_surface_create(0,w*scale,h*scale)
        self.layers[row]=(key,surface)
        c.cairo_surface_set_device_scale(surface,scale,scale)
        ctx=c.cairo_create(surface)
        try:
            rounded(c,ctx,0,0,w,h,min(25,h*.4))
            c.cairo_clip(ctx)
            c.cairo_translate(ctx,-x,-y)
            self.paint_child(parent,widget,ctx)
        finally:c.cairo_destroy(ctx)
        return surface

    def draw(self,parent,cr,_data):
        c,_,pointer=bindings()
        x1,y1,x2,y2=(C.c_double() for _ in range(4))
        c.cairo_clip_extents(cr,x1,y1,x2,y2)
        for row in self.box.get_children():
            bounds=row.get_allocation()
            if not self.portraits and (bounds.y+bounds.height<=y1.value or bounds.y>=y2.value):continue
            if self.portraits:
                x,y=row.translate_coordinates(self.box,0,0)
                if (y+bounds.height<=y1.value or y>=y2.value or
                        x+bounds.width<=x1.value or x>=x2.value):continue
            widget=pointer(row.__gpointer__,None)
            t=(self.elapsed-self.delays[row])/self.duration if row in self.delays else 1.
            if t>=1:
                self.paint_child(parent,widget,cr)
                continue
            if t<=0:
                if self.portraits:
                    self.layer(c,row,parent,widget,x,y,bounds.width,bounds.height)
                continue
            w,h=row.get_allocated_width(),row.get_allocated_height()
            x,y=row.translate_coordinates(self.box,0,0)
            rise=(1-t)**3
            swell=1-.16*rise+.011*sin(2*pi*t)*sin(pi*t)
            alpha=min(1.,t*2.35)
            c.cairo_save(cr)
            try:
                lift=min(16,h*.07) if self.portraits else h*.32
                ripple=.035*sin(2*pi*t)*(1-t)**2 if self.portraits else 0.
                c.cairo_translate(cr,x+w/2,y+h/2+lift*rise)
                c.cairo_scale(cr,swell+ripple,swell-ripple)
                c.cairo_translate(cr,-w/2,-h/2)
                if not self.portraits:self.film(c,cr,w,h,t,alpha)
                surface=self.layer(c,row,parent,widget,x,y,w,h)
                c.cairo_set_source_surface(cr,surface,0,0)
                c.cairo_pattern_set_filter(c.cairo_get_source(cr),4)
                c.cairo_paint_with_alpha(cr,alpha*alpha*(3-2*alpha))
                if self.portraits:self.film(c,cr,w,h,t,alpha)
            finally:
                c.cairo_restore(cr)
        return True

    def film(self,c,cr,w,h,t,alpha):
        light=alpha*sin(pi*t)**1.4
        scale=self.box.get_scale_factor()
        key=(w,h,scale)
        radius=min(28,h*.43)
        if not self.portraits:
            if key not in self.glass:
                surface=c.cairo_image_surface_create(0,w*scale,h*scale)
                self.glass[key]=surface
                c.cairo_surface_set_device_scale(surface,scale,scale)
                ctx=c.cairo_create(surface)
                try:
                    rounded(c,ctx,1,1,w-2,h-2,radius)
                    gradient(c,ctx,c.cairo_pattern_create_linear(0,0,0,h),
                             (0,0xffdb9c,.26),(.33,0xe8c2ac,.08),
                             (.72,0x927ac1,.05),(1,0xffab5d,.17))
                    c.cairo_fill(ctx)
                finally:c.cairo_destroy(ctx)
            c.cairo_set_source_surface(cr,self.glass[key],0,0)
            c.cairo_paint_with_alpha(cr,light)
        rounded(c,cr,1,1,w-2,h-2,radius)
        highlight=.09+.82*t
        gradient(c,cr,c.cairo_pattern_create_linear(0,0,w,h*1.6),
                 (0,0xffcd86,.66*light),(highlight-.09,0xffbd9d,.35*light),
                 (highlight,0xfff8df,light),(highlight+.09,0xa0e6ff,.63*light),
                 (1,0xffbc62,.49*light))
        c.cairo_set_line_width(cr,1.35)
        c.cairo_stroke(cr)


class DJView(Gtk.Box):
    def __init__(self,service,artwork,accounts,open_artist):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.service,self.artwork,self.accounts,self.open_artist=service,artwork,accounts,open_artist
        self.active=False;self.rows_key=None;self.rows=[];self.last_prompt=''
        self.popup=None;self.size=None;self.cover_size=60;self.current_key=None
        styled(self,'dj-studio')
        self.left=column()
        self.pack_start(self.left,True,True,0)
        station=Gtk.Box(spacing=16)
        station.set_margin_start(10)
        station.pack_start(styled(Gtk.Box(valign=Gtk.Align.CENTER),'dj-led'),False,False,0)
        station.pack_start(label('EMBER DJ','dj-brand'),False,False,0)
        station.pack_start(styled(Gtk.Box(valign=Gtk.Align.CENTER),'dj-divider'),False,False,0)
        self.settings_button=control(icon('tune',21,'#dfba8a'),self.toggle_settings,text('DJ settings','Настройки DJ'))
        station.pack_start(self.settings_button,False,False,0)
        self.spinner=Gtk.Spinner()
        station.pack_start(self.spinner,False,False,0)
        self.status=line('','dj-status')
        station.pack_start(self.status,True,True,0)
        self.cancel_button=optional(station,button(text('Cancel','Отменить'),self.cancel,'dj-chip'))
        styled(self.cancel_button,'dj-cancel')
        self.cancel_button.get_child().show()
        self.left.pack_start(station,False,False,0)
        wave=Gtk.Overlay()
        self.mic=button('',service.microphone,'dj-microphone')
        self.mic.remove(self.mic.get_child())
        self.mic.set_halign(Gtk.Align.CENTER);self.mic.set_valign(Gtk.Align.CENTER)
        self.signal=DJSignal(service,self.mic)
        wave.add(self.signal);wave.add_overlay(self.mic)
        self.left.pack_start(wave,True,True,0)
        self.mic_caption=optional(self.left,line('','dj-status'))
        self.mic_caption.set_xalign(.5)
        self.greeting=line('','dj-greeting');self.greeting.set_xalign(.5)
        self.left.pack_start(self.greeting,False,False,0)
        self.composer=styled(Gtk.Box(),'dj-composer')
        self.entry=Gtk.Entry();self.entry.set_max_length(500);self.entry.set_width_chars(1)
        self.entry.set_placeholder_text(text('A genre, a playlist or a song…','Жанр, плейлист или песня…'))
        styled(self.entry,'dj-prompt')
        self.entry.connect('activate',lambda _:self.submit())
        self.entry.connect('notify::has-focus',lambda w,_:state(self.composer,'editing',w.has_focus()))
        self.entry.get_accessible().set_name(text('Your musical wish · Enter to start','Пожелание к музыке · Enter — включить'))
        self.composer.pack_start(self.entry,True,True,0)
        self.send=control(icon('up',22,'#25160c'),self.submit,text('Send request','Отправить пожелание'),'dj-send')
        self.composer.pack_end(self.send,False,False,0)
        self.left.pack_start(self.composer,False,False,0)
        self.chips=Gtk.Box(spacing=12,halign=Gtk.Align.CENTER);self.presets=[]
        for title,wish in (
            (text('Calmer','Поспокойнее'),text('Make it calmer','Давай поспокойнее')),
            (text('More rhythm','Больше ритма'),text('More energetic','Давай поэнергичнее')),
            (text('Surprise me','Удиви меня'),text('New music based on my taste','Удиви меня'))):
            chip=button(title,lambda q=wish:self.preset(q),'dj-chip')
            self.chips.pack_start(chip,False,False,0);self.presets.append(chip)
        self.left.pack_start(self.chips,False,False,0)
        self.build_panel()
        self.unsubscribe=service.subscribe(self.changed)
        self.show_all()
        self.changed()

    def build_panel(self):
        s=self.service
        panel=self.panel=styled(column(6),'dj-panel')
        self.pack_end(panel,False,False,0)
        head=Gtk.Box(spacing=12)
        head.pack_start(icon('bars',20,'#ffb04e'),False,False,0)
        self.air=label('','dj-kicker')
        head.pack_start(self.air,False,False,0)
        self.wish=line('','dj-echo');self.wish.set_no_show_all(True);self.wish.set_xalign(1)
        head.pack_start(self.wish,True,True,0)
        self.stop_button=control(icon('end',20),s.stop,text('End DJ','Закончить эфир'))
        self.stop_button.set_no_show_all(True)
        self.stop_button.get_child().show()
        head.pack_end(self.stop_button,False,False,0)
        panel.pack_start(head,False,False,0)
        self.title=line('','dj-set')
        panel.pack_start(self.title,False,False,0)
        self.understanding=line('','dj-sub')
        panel.pack_start(self.understanding,False,False,0)
        self.reply=optional(panel,line('','dj-detail'))
        self.reply.set_line_wrap(True);self.reply.set_lines(2)
        self.reply.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.list=column()
        self.entrance=BubbleEntrance(self.list)
        self.scroll=scroll(self.list)
        panel.pack_start(self.scroll,True,True,0)
        self.footer=styled(Gtk.Box(spacing=10),'dj-footer')
        self.like=control(icon('vote',20),lambda:s.feedback(1),text('Like','Нравится'),'dj-chip')
        self.dislike=control(icon('down',20),lambda:s.feedback(-1),text('Skip and dislike','Не моё · дальше'),'dj-chip')
        for widget in (self.like,self.dislike):
            styled(widget,'dj-vote')
            self.footer.pack_start(widget,False,False,0)
        action=Gtk.Box(spacing=9)
        action.pack_start(icon('refresh'),False,False,0)
        self.refresh_label=Gtk.Label()
        action.pack_start(self.refresh_label,False,False,0)
        self.refresh=control(action,s.refresh,text('Refresh mix','Обновить микс'),'dj-chip')
        self.footer.pack_end(self.refresh,False,False,0)
        self.footer.set_no_show_all(True)
        for child in self.footer.get_children():child.show_all()
        panel.pack_end(self.footer,False,False,0)

    def activate(self):
        self.active=True;self.signal.set_active(True);self.service.activate();self.changed()

    def deactivate(self):
        self.entrance.stop()
        self.active=False;self.signal.set_active(False);self.service.voice.cancel()
        if self.popup:self.popup.destroy()

    def close(self):
        self.deactivate();self.signal.close();self.unsubscribe()

    def submit(self):
        value=self.entry.get_text().strip()
        if value:self.service.ask(value)
        else:self.entry.grab_focus()

    def preset(self,value):
        self.entry.set_text(value)
        self.submit()

    def cancel(self):
        if self.service.setup_kind:self.service.setup_stop.set()
        else:self.service.cancel();self.service.phase='playing' if self.service.session else 'welcome'
        self.service.changed()

    def menu(self,anchor,width):
        if self.popup:self.popup.destroy()
        popup=GlassPopover(anchor,'dj-options',width=width,scroll_body=True)
        appearance=getattr(anchor.get_toplevel(),'ember_appearance',None)
        if appearance:appearance.decorate_popup(popup)
        popup.connect('closed',lambda p:p.destroy())
        popup.connect('destroy',lambda _:setattr(self,'popup',None))
        self.popup=popup
        return popup

    def toggle_settings(self):
        if self.popup and self.popup.get_relative_to()==self.settings_button:
            self.popup.popdown();return
        s=self.service
        popup=self.menu(self.settings_button,392)
        popup.heading(text('DJ settings','Настройки DJ'))
        name=Gtk.Entry()
        name.set_max_length(32)
        name.set_placeholder_text(text('What should I call you?','Как тебя называть?'))
        name.get_accessible().set_name(name.get_placeholder_text())
        name.set_text(s.memory.settings.get('nickname',''))
        name.connect('changed',lambda entry:s.option('nickname',entry.get_text().strip()))
        name.connect('activate',lambda _:popup.popdown())
        popup.body.pack_start(name,False,False,0)
        for key,title in (('voice',text('Voice replies','Ответы голосом')),
                          ('ai',text('Free-form wishes · local AI','Свободные пожелания · локальный ИИ'))):
            toggle=Gtk.CheckButton(label=title)
            toggle.set_active(s.memory.settings.get(key,True))
            toggle.connect('toggled',lambda b,k=key:s.option(k,b.get_active()))
            popup.body.pack_start(toggle,False,False,0)
        language=Gtk.ComboBoxText()
        language.append('ru','Русский');language.append('en','English')
        language.set_active_id(s.language)
        popup.body.pack_start(language,False,False,0)
        downloads=Gtk.Box(spacing=8,homogeneous=True)
        popup.body.pack_start(downloads,False,False,0)
        voice=button(text('Prepare voice','Подготовить голос'),lambda:(popup.popdown(),s.setup('voice')),'menu-action')
        brain=button(text('Prepare local AI','Подготовить ИИ'),lambda:(popup.popdown(),s.setup('brain')),'menu-action')
        def change_language(widget):
            s.option('language',widget.get_active_id())
            voice.set_sensitive(not s.setup_kind and not ready('voice',s.language))
        language.connect('changed',change_language)
        voice.set_sensitive(not s.setup_kind and not ready('voice',s.language))
        brain.set_sensitive(not s.setup_kind and not ready('brain'))
        downloads.pack_start(voice,True,True,0);downloads.pack_start(brain,True,True,0)
        privacy=label(text('Taste and voice recognition stay on this computer. Microphone audio is not saved.',
            'Твои вкусы остаются на компьютере. Голос распознаётся локально, звук не сохраняется.'),'menu-note',40)
        popup.body.pack_start(privacy,False,False,0)
        for title,action in ((text('Music accounts','Музыкальные аккаунты'),self.accounts),
                             (text('Reset taste memory','Сбросить память вкусов'),s.forget)):
            popup.body.pack_start(button(title,lambda run=action:(popup.popdown(),run()),'menu-action'),False,False,0)
        popup.popup()

    def track_menu(self,anchor,item):
        popup=self.menu(anchor,306)
        popup.heading(item['title'],item.get('artist',''))
        options=[(text('Add to queue','Добавить в очередь'),lambda:self.service.music.add([item]))]
        if item.get('artist'):
            options.append((text('Go to artist','Перейти к артисту'),lambda:self.open_artist(item)))
        for title,action in options:
            popup.body.pack_start(button(title,lambda run=action:(popup.popdown(),run()),'menu-action'),False,False,0)
        popup.popup()

    def changed(self):
        s=self.service
        recording=s.voice.phase=='listening'
        speaking=s.voice.mode=='speak'
        preparing=s.voice.phase=='preparing-voice'
        voice_ready=ready('voice',s.language)
        caption=(text('CANCEL','ОТМЕНИТЬ') if preparing else text('FINISH RECORDING','ЗАКОНЧИТЬ ЗАПИСЬ')
                 if recording else text('SPEAK YOUR WISH','СКАЗАТЬ ПОЖЕЛАНИЕ') if voice_ready
                 else text('SET UP VOICE','ПОДКЛЮЧИТЬ ГОЛОС'))
        if caption!=self.mic_caption.get_text():
            self.mic_caption.set_text(caption)
            self.mic.get_accessible().set_name(caption)
            self.mic.set_tooltip_text(caption)
        self.mic_caption.set_visible(recording or preparing)
        self.mic.set_sensitive(not s.setup_kind)
        self.signal.dial.queue_draw()
        message=''
        if s.phase=='clarify' and s.engine in ('disabled','needs-model'):
            message=text('Open DJ settings for local AI','Локальный ИИ доступен в настройках DJ')
        if s.busy:message=text(*PHASES.get(s.phase,PHASES['understand']))
        if s.refilling:message=text('Preparing the next tracks…','Подбираю следующие треки…')
        if preparing:message=text('Preparing microphone…','Готовлю микрофон…')
        elif speaking:message=text('Ember is speaking','Эмбер в эфире')
        elif recording:message=text('Microphone on','Микрофон включён')
        if s.setup_kind:
            component=text('Voice','Голос') if s.setup_kind=='voice' else text('Local AI','Локальный ИИ')
            message=f'{component} · {s.setup_fraction:.0%}'
        self.status.set_text(message)
        busy=s.busy or bool(s.setup_kind) or s.voice.phase in ('preparing-voice','preparing-reply')
        if busy:self.spinner.start()
        else:self.spinner.stop()
        self.cancel_button.set_visible(busy)
        name=s.memory.settings.get('nickname','').strip()
        greeting=text('What shall we play','Что включим')+(', '+name if name else '')+'?'
        if recording:greeting=s.partial or text('I’m listening…','Слушаю тебя…')
        elif s.busy and not s.refilling:greeting=text('Tuning in…','Настраиваюсь…')
        self.greeting.set_text(greeting)
        self.wish.set_text(s.prompt);self.wish.set_tooltip_text(s.prompt)
        if s.prompt!=self.last_prompt:
            self.last_prompt=s.prompt;self.entry.set_text(s.prompt)
        intent=s.intents.get(s.host.source)
        has_items=bool(s.items)
        self.stop_button.set_visible(s.session)
        self.air.set_text(text('ON AIR','СЕЙЧАС В ЭФИРЕ') if s.session else
                          text('YOUR MIX','ТВОЙ МИКС') if has_items else text('QUICK START','БЫСТРЫЙ СТАРТ'))
        title=set_title(intent if has_items else None)
        details=s.understood or NAMES.get(s.host.source,'Ember')
        if intent and intent.mode=='mix' and intent.genres and not intent.caption and s.phase=='playing':
            details=mix_details(intent,NAMES.get(s.host.source,'Ember'))
        if s.choices:
            title=s.last_wishes[s.source].query
            details=text('Choose a playlist or say its number','Выбери плейлист или назови номер')
        self.title.set_text(title);self.title.set_tooltip_text(title)
        self.understanding.set_text(details)
        self.understanding.set_tooltip_text(details)
        self.wish.set_visible(bool(s.prompt) and (s.busy or bool(intent and intent.mode=='artist')))
        reply=s.error or s.intro
        self.reply.set_text(reply);self.reply.set_tooltip_text(reply)
        # A routine spoken introduction repeats the set heading. Keep feedback,
        # questions, errors and playlist limits visible in the panel.
        repeated=s.phase=='playing' and not s.error and reply==s.mix_intro
        self.reply.set_visible(bool(reply) and not s.choices and not repeated)
        self.footer.set_visible(has_items and not s.choices)
        finite=intent and (intent.mode=='playlist' or intent.target_kind=='track')
        action=text('Play again','Повторить') if finite else text('Refresh mix','Обновить микс')
        self.refresh_label.set_text(action)
        self.refresh.get_accessible().set_name(action)
        self.refresh.set_tooltip_text(action)
        self.refresh.set_sensitive(not busy and bool(intent) and not s.choices)
        for item in (self.like,self.dislike):item.set_sensitive(s.host.length>0)
        key=(s.host.source,self.cover_size,tuple((v.get('uri'),v.get('_reason'),v.get('image')) for v in s.items),
             s.choices,reply if s.phase=='clarify' else '')
        if key!=self.rows_key:
            self.rows_key=key;self.render_tracks()
        current=s.music.book.current(s.host.source) if s.music.book.active==s.host.source else None
        current_uri=current.get('uri') if current else ''
        for row,play,add,value in self.rows:
            selected=bool(current_uri and value.get('uri')==current_uri)
            state(row,'dj-current',selected)
            row.equalizer.set_visible(selected and s.host.playing)
            if selected and self.current_key!=current_uri:
                GLib.idle_add(self.reveal,row)
        self.current_key=current_uri

    def reveal(self,row):
        if not self.active or not row.get_parent():return False
        adjustment=self.scroll.get_vadjustment()
        pos=row.get_allocation()
        adjustment.clamp_page(pos.y,pos.y+pos.height)
        return False

    def render_tracks(self):
        self.entrance.stop()
        previous={item.get('uri') for *_,item in self.rows}
        clear(self.list);self.rows=[];s=self.service;self.current_key=None
        self.scroll.get_vadjustment().set_value(0)
        if s.choices:
            for n,(_,name,count) in enumerate(s.choices,1):
                detail=(text(f'{count} tracks',f'Треков {count}') if count else NAMES[s.source])
                self.add_row(f'{n}. {name}',detail,lambda number=n:self.preset(str(number)),art='mix')
        elif not s.items:
            choices=(
                ('mix',text('For you','Для тебя'),text('Your music and new discoveries','Твоя музыка и новые открытия'),s.play_taste),
                ('focus',text('Focus','Сосредоточиться'),text('Music for work, without vocals','Для работы, без вокала'),
                 lambda:self.preset(text('Music for work without vocals','Музыка для работы без вокала'))),
                ('relax',text('Unwind','Расслабиться'),text('A softer sound','Мягкое, спокойное звучание'),
                 lambda:self.preset(text('Calm music','Спокойная музыка'))),
                ('energy',text('More energy','Зарядиться'),text('An energetic set','Бодрый ритм для движения'),
                 lambda:self.preset(text('Energetic music','Бодрая музыка'))))
            for art,title,detail,action in choices:
                row=self.add_row(title,detail,action,art=art)
                if art=='mix':self.personal_button=row
        else:
            for item in s.items:
                self.add_row(item['title'],item.get('artist',''),lambda v=item:s.play_item(v),item=item)
        self.list.show_all()
        if self.active:
            self.entrance.start([row for row,_,_,item in self.rows if item.get('uri') not in previous])

    def add_row(self,title,artist,action,item=None,art=None):
        row=styled(Gtk.Box(spacing=11),'dj-item')
        inner=Gtk.Box(spacing=14)
        if art:
            from profile_art import ProfileArt
            image=ProfileArt(art);image.set_hexpand(False)
        else:
            image=Gtk.Image()
            self.artwork.load(image,item.get('image',''),self.cover_size,10)
        image.set_size_request(self.cover_size,self.cover_size)
        image.set_valign(Gtk.Align.CENTER)
        inner.pack_start(image,False,False,0)
        words=column(2);words.set_valign(Gtk.Align.CENTER)
        words.pack_start(line(title,'dj-song'),False,False,0)
        words.pack_start(line(artist,'dj-byline'),False,False,0)
        inner.pack_start(words,True,True,0)
        play=control(inner,action,title+' · '+artist,'dj-record')
        row.pack_start(play,True,True,0)
        if item:
            row.thumbnail=image
            row.equalizer=icon('bars',18,'#ffb352')
            row.equalizer.set_no_show_all(True)
            row.pack_start(row.equalizer,False,False,0)
            row.pack_start(label(duration(item),'dj-clock'),False,False,0)
            more=control(icon('more'),lambda:self.track_menu(more,item),text('Track actions','Действия с треком'))
            row.pack_end(more,False,False,0)
            self.rows.append((row,play,more,item))
            play.set_tooltip_text(title+' · '+artist+'\n'+text(*REASONS.get(item.get('_reason'),REASONS['catalogue'])))
        else:inner.pack_end(icon('play',17,'#e5b266'),False,False,0)
        self.list.pack_start(row,False,False,0)
        return play

    def resize(self,width,height):
        compact=height<850 or width<1200
        short=height<680 or width<960
        key=(width,height)
        if key==self.size:return
        self.size=key
        state(self,'dj-compact',compact);state(self,'dj-short',short)
        self.set_spacing(max(15,round(width*.028)))
        self.panel.set_size_request(round(width*.349),-1)
        self.panel.set_spacing(2 if short else 4 if compact else 5)
        self.cover_size=34 if short else 42 if compact else max(46,min(76,round((height-665)/5)))
        self.composer.set_margin_top(9 if short else 14 if compact else 24)
        inset=max(12,round(width*.089))
        self.composer.set_margin_start(inset);self.composer.set_margin_end(inset)
        self.chips.set_margin_top(9 if short else 12 if compact else 21)
        self.chips.set_margin_bottom(3 if short else 9 if compact else 14)
        self.chips.set_spacing(7 if compact else 13)
        self.scroll.set_margin_top(3 if short else 8 if compact else 10)
        self.left.set_margin_top(1 if short else 5 if compact else 3)
        if self.active:self.changed()
