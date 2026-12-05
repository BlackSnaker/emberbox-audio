"""A source-aware listening profile with a fixed identity and a scrollable library."""
from gi.repository import GLib, Gtk

from discovery_panel import clear
from listening_library import button, label, scroll
from listening_queue import track
from source_picker import text


CSS = b'''
.ember-stage .profile-identity { padding: 9px 4px 3px; }
.ember-stage .profile-avatar {
  min-width: 76px; min-height: 76px; border-radius: 999px;
  color: #e7d2ab; border: 1px solid rgba(249,202,128,.72);
  background-color: #222727;
  background-image: linear-gradient(142deg,rgba(233,214,177,.20),transparent 58%,rgba(193,129,56,.15));
  box-shadow: inset 0 1px rgba(255,235,194,.21),0 4px 10px rgba(0,0,0,.24);
}
.ember-stage .profile-tabs { border-bottom: 1px solid rgba(230,210,177,.26); }
.ember-stage button.profile-tab {
  color: #d3c4a8; background: transparent; background-image: none; box-shadow: none;
  min-width: 99px; padding: 9px 12px; border: 0 solid transparent; border-bottom-width: 2px; border-radius: 0;
  font-size: 13px;
}
.ember-stage button.profile-tab:checked { color: #f9dfa6; border-bottom-color: #eab872; background-color: transparent; }
.ember-stage button.profile-tab:hover,.ember-stage button.profile-tab:focus { background-color: rgba(233,211,167,.09); }
.ember-stage .profile-hero {
  padding: 22px 26px; border-radius: 24px; border: 1px solid rgba(232,203,156,.34);
  background-color: rgba(22,27,26,.76);
  background-image: radial-gradient(ellipse at 68% 77%,rgba(191,133,61,.24),transparent 54%),
    linear-gradient(153deg,rgba(192,211,195,.13),transparent 49%,rgba(190,148,91,.08));
  box-shadow: inset 0 1px rgba(255,235,195,.20), inset 0 -1px rgba(255,197,122,.12);
}
.ember-stage .profile-cover {
  padding: 4px; border-radius: 17px; border: 1px solid rgba(231,206,162,.42);
  background-color: #293731;
  background-image: linear-gradient(142deg,rgba(221,196,151,.17),transparent 53%,rgba(131,115,74,.24));
  box-shadow: inset 0 1px rgba(250,233,200,.29),0 4px 9px rgba(7,8,7,.35);
}
.ember-stage .profile-cover-amber { background-color: #3a3021;
  background-image: linear-gradient(154deg,transparent 58%,rgba(27,24,17,.75) 59%),
    radial-gradient(circle at 67% 36%,rgba(224,150,76,.8) 12%,transparent 13%),
    linear-gradient(158deg,#59412c,#29231b 65%,#211e18); }
.ember-stage .profile-cover-jade { background-color: #24342b;
  background-image: linear-gradient(144deg,transparent 58%,rgba(12,32,28,.76) 59%),
    radial-gradient(circle at 66% 33%,#35483f 9%,transparent 10%),
    radial-gradient(circle at 64% 38%,#e0c895 11%,transparent 12%),
    linear-gradient(158deg,#3b4d40,#223129 65%,#222722); }
.ember-stage .profile-panel {
  border-radius: 15px; border: 1px solid rgba(227,204,167,.20); background-color: rgba(15,20,20,.62);
}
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
.ember-stage .profile-title { font-size: 34px; font-weight: bold; color: #f8e9ca; }
.ember-stage .profile-mix-title { font-size: 38px; font-weight: bold; color: #f8e9ca; }
.ember-stage .profile-heading { font-size: 21px; font-weight: bold; color: #f2dfbc; }
.ember-stage .profile-subtitle { font-size: 13px; color: #dacaae; }
.ember-stage .profile-caption { font-size: 11px; color: #c9b99a; }
.ember-stage .profile-toggle:checked { border-color: rgba(244,213,151,.55); }
.ember-stage .small-screen .profile-title,.ember-stage .small-screen .profile-mix-title { font-size: 25px; }
.ember-stage .small-screen .profile-avatar { min-width: 44px; min-height: 44px; }
.ember-stage .small-screen .profile-hero { padding: 11px 15px; border-radius: 17px; }
.ember-stage .small-screen .profile-heading { font-size: 17px; }
.ember-stage .small-screen button.profile-tab { min-width: 0; padding: 5px 8px; font-size: 11px; }
.ember-stage .short-screen .profile-identity { padding-top: 2px; }
.ember-stage .short-screen .profile-avatar { min-width: 37px; min-height: 37px; }
.ember-stage .short-screen .profile-title,.ember-stage .short-screen .profile-mix-title { font-size: 22px; }
.ember-stage .short-screen .profile-subtitle { font-size: 11px; }
.ember-stage .short-screen .profile-hero { padding: 7px 13px; }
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


class ProfileView(Gtk.Box):
    PAGE_SIZE=24

    def __init__(self,dj,artwork,open_mix,open_favorites,open_artist):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        self.dj,self.music,self.artwork=dj,dj.music,artwork
        self.open_artist=open_artist
        self.signature=None;self.timer=0;self.art_key=None
        self.covers=();self.art_size=178
        self.open_page='for-you';self.rows={};self.data={};self.limits={}

        self.header=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7,halign=Gtk.Align.CENTER)
        identity=Gtk.Box(spacing=15)
        identity.get_style_context().add_class('profile-identity')
        avatar=Gtk.Image.new_from_icon_name('avatar-default-symbolic',Gtk.IconSize.DIALOG)
        avatar.set_pixel_size(29);avatar.get_style_context().add_class('profile-avatar')
        identity.pack_start(avatar,False,False,0)
        name=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3,valign=Gtk.Align.CENTER)
        name.pack_start(label(text('Your profile','Твой профиль'),'profile-title',35),False,False,0)
        self.stats=label('','profile-subtitle',48)
        name.pack_start(self.stats,False,False,0)
        identity.pack_start(name,True,True,0)
        self.header.pack_start(identity,False,False,0)

        self.pages=Gtk.Stack()
        self.pages.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.pages.set_transition_duration(155)
        self.pages.set_vhomogeneous(False)
        tab_bar=Gtk.Box(spacing=10)
        tab_bar.get_style_context().add_class('profile-tabs')
        self.tabs={};self.columns={};self.scrollers={}
        parent=None
        for key,title in (('for-you',text('For you','Для тебя')),('favorites',text('Favourites','Избранное')),
                          ('history',text('History','История')),('artists',text('Artists','Артисты'))):
            tab=Gtk.RadioButton.new_with_label_from_widget(parent,title)
            if parent is None:parent=tab
            tab.set_mode(False)
            tab.get_style_context().add_class('profile-tab')
            tab.connect('toggled',lambda item,k=key:self.select(k) if item.get_active() else None)
            tab_bar.pack_start(tab,False,False,0);self.tabs[key]=tab
            column=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,halign=Gtk.Align.CENTER)
            column.set_margin_bottom(8)
            self.columns[key]=column
            page=scroll(column);self.scrollers[key]=page
            self.pages.add_named(page,key)
        self.header.pack_start(tab_bar,False,False,0)
        self.pack_start(self.header,False,False,0)
        self.pack_start(self.pages,True,True,0)

        self.hero=Gtk.Box(spacing=18);self.hero.get_style_context().add_class('profile-hero')
        words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7,valign=Gtk.Align.CENTER)
        words.pack_start(label(text('My mix','Мой микс'),'profile-mix-title',35),False,False,0)
        self.mix_note=label(text('Based on your listening and favourites.',
            'По твоим прослушиваниям и избранному.'),'profile-subtitle',55)
        words.pack_start(self.mix_note,False,False,0)
        self.mix=button(text('▶  Play','▶  Включить'),open_mix,'stage-accent',text('Play my mix','Включить мой микс'))
        self.mix.set_halign(Gtk.Align.START);self.mix.set_margin_top(5)
        words.pack_start(self.mix,False,False,0)
        self.hero.pack_start(words,True,True,0)
        self.hero_art=Gtk.Fixed();self.hero_art.set_valign(Gtk.Align.CENTER)
        self.sleeves=[]
        for style in ('profile-cover-amber','profile-cover-jade','profile-cover-front'):
            frame=Gtk.Box()
            frame.get_style_context().add_class('profile-cover')
            frame.get_style_context().add_class(style)
            image=Gtk.Image();frame.pack_start(image,True,True,0)
            self.hero_art.put(frame,0,0);self.sleeves.append((frame,image))
        self.hero.pack_end(self.hero_art,False,False,0)
        self.columns['for-you'].pack_start(self.hero,False,False,0)
        self.layout_covers()

        self.panel('for-you',text('Recently played','Недавно слушал'))
        self.panel('favorites',text('Favourites','Избранное'),open_favorites)
        self.panel('history',text('Listening history','История прослушиваний'))
        self.panel('artists',text('Top artists','Любимые исполнители'))
        self.pages.set_visible_child_name('for-you')

    def panel(self,key,title,open_all=None):
        top=Gtk.Box(spacing=8)
        top.pack_start(label(title,'profile-heading',48),True,True,0)
        if open_all:
            top.pack_end(button(text('All sources ›','Все источники ›'),open_all),False,False,0)
        rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        rows.get_style_context().add_class('profile-panel')
        self.columns[key].pack_start(top,False,False,0)
        self.columns[key].pack_start(rows,False,False,0)
        self.rows[key]=rows

    def activate(self):
        self.dj.enable_memory()
        self.refresh()
        if not self.timer:self.timer=GLib.timeout_add_seconds(2,self.refresh)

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
        content=max(1,min(1080,width-2*margin-16))
        for column in (self.header,*self.columns.values()):
            if column.get_size_request()[0]!=content:column.set_size_request(content,-1)
        size=178 if width>=1200 and height>=850 else 104 if height>=680 and width>=800 else 76
        if size!=self.art_size:
            self.art_size=size;self.layout_covers()

    def refresh(self):
        source=self.music.host.source
        memory=self.dj.memory
        history=memory.profile(source)
        favorites=self.music.favorites
        key=(source,favorites.revision,tuple((k,v.get('last'),v.get('listen'),v.get('vote'),v.get('skip'))
                                           for k,v in history.items()))
        if key==self.signature:return True
        if self.signature and self.signature[0]!=source:self.limits.clear()
        self.signature=key
        self.mix.set_sensitive(source!='vk-music')
        self.mix_note.set_text(text('Personal mixes are available with other music sources.',
            'Для личного микса выбери другой источник.') if source=='vk-music' else
            text('Based on your listening and favourites.','По твоим прослушиваниям и избранному.'))
        saved,recent,artists=listening_sections(source,history,favorites.items.values(),memory.artist_affinity(source))
        self.stats.set_text(text(f'{len(saved)} saved  ·  {len(recent)} heard',f'{len(saved)} в избранном  ·  {len(recent)} прослушано'))
        self.data={'for-you':recent[:3],'favorites':saved,'history':recent,'artists':artists}
        self.covers=tuple(dict.fromkeys(item['image'] for item in (*saved,*recent) if item.get('image')))[:3]
        self.layout_covers()
        self.fill()
        return True

    def layout_covers(self):
        key=self.art_size,self.covers
        if key==self.art_key:return
        old=self.art_key
        self.art_key=key
        size=self.art_size
        geometry=((.81,.16,.71),(.43,.08,.86),(0,0,1.))
        for index,((frame,image),(dx,dy,factor)) in enumerate(zip(self.sleeves,geometry)):
            edge=round(size*factor)
            self.hero_art.move(frame,round(size*dx),round(size*dy))
            art_index=2-index
            url=self.covers[art_index] if art_index<len(self.covers) else ''
            if url or art_index==0:
                self.artwork.load(image,url,edge,10,preserve=bool(old and old[1]==self.covers),high_quality=art_index==0)
            else:
                image.clear();image._art_token=None;image.set_size_request(edge,edge)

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
