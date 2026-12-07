"""Local music import and cover editing, shared by compact and full views."""
from concurrent.futures import ThreadPoolExecutor
from gi.repository import Gtk, GLib
from source_picker import text
from discovery_panel import label, clear
from local_library import EXTENSIONS, PRESETS


CSS=b'''
.local-library button.local-action, .local-cover-dialog button {
 background-image: linear-gradient(145deg,rgba(244,218,170,.10),rgba(67,66,57,.16));
 background-color: #262b27; color: #ead9b7; border: 1px solid rgba(220,190,135,.19);
 border-radius: 13px; box-shadow: inset 0 1px rgba(255,235,191,.08),0 3px 7px rgba(0,0,0,.17);
 padding: 8px 11px; min-height: 20px; font-size: 11px;
}
.local-library button.local-action:hover, .local-cover-dialog button:hover {
 background-image: linear-gradient(145deg,rgba(245,198,115,.17),rgba(122,97,51,.10));
 border-color: rgba(235,192,117,.38);
}
.local-library button.local-cover { padding: 3px; border-radius: 11px; }
.local-library button.local-play { padding: 8px 10px; }
.local-library entry { background-image: none; background-color: #1b201d; color: #f0dfbd;
 border: 1px solid rgba(230,198,142,.15); border-radius: 12px; padding: 8px 10px; }
.local-cover-dialog, .local-cover-dialog .dialog-vbox { background-color: #202521; color: #ecddc0; }
.local-cover-dialog label { color: #ecddc0; }
.local-cover-dialog .caption { color: #c0ae8b; }
'''


def chooser(parent,title,action,done):
    dialog=Gtk.FileChooserDialog(title=title,transient_for=parent,modal=True,action=action)
    dialog.add_buttons(text('Cancel','Отмена'),Gtk.ResponseType.CANCEL,text('Choose','Выбрать'),Gtk.ResponseType.OK)
    dialog.set_select_multiple(action==Gtk.FileChooserAction.OPEN)
    if action==Gtk.FileChooserAction.OPEN:
        f=Gtk.FileFilter();f.set_name(text('Audio files','Аудиофайлы'))
        for extension in sorted(EXTENSIONS):
            f.add_pattern('*'+extension);f.add_pattern('*'+extension.upper())
        dialog.add_filter(f)
    def response(widget,result):
        paths=widget.get_filenames() if result==Gtk.ResponseType.OK else []
        widget.destroy()
        if paths:done(paths)
    dialog.connect('response',response);dialog.show()
    return dialog


def choose_cover(host,item,parent):
    dialog=Gtk.Dialog(title=text('Make it yours','Твоя обложка'),transient_for=parent,modal=True)
    dialog.set_default_size(440,340);dialog.set_resizable(False)
    dialog.get_style_context().add_class('local-cover-dialog')
    dialog.add_button(text('Done','Готово'),Gtk.ResponseType.CLOSE)
    body=dialog.get_content_area();body.set_spacing(12);body.set_border_width(18)
    body.pack_start(label(item.get('title',''),'drawer-heading'),False,False,0)
    note=label(text('Original audio files stay untouched.','Исходные аудиофайлы останутся без изменений.'),'caption')
    note.set_line_wrap(True);body.pack_start(note,False,False,0)
    album=Gtk.CheckButton(label=text('Apply to the whole local album','Для всего локального альбома'))
    body.pack_start(album,False,False,0)
    row=Gtk.Box(spacing=10);body.pack_start(row,False,False,0)
    buttons=[]
    def apply(**options):
        scope=album.get_active()
        for b in buttons:b.set_sensitive(False)
        note.set_text(text('Saving cover…','Сохраняю обложку…'))
        def work():
            host.local_library.set_cover(item['id'],album=scope,**options)
        def done(error):
            if not error:host.local_library_changed()
            if not dialog.get_visible():return False
            for b in buttons:b.set_sensitive(True)
            note.set_text(str(error) if error else text('Saved. Your audio files are unchanged.','Сохранено. Аудиофайлы не изменены.'))
            return False
        host.local_panel.submit(work,done)
    for key,name in [('amber','Afterglow'),('velvet','Velvet Hours'),('aurora','Slow Current')]:
        b=Gtk.Button();b.get_style_context().add_class('source-card')
        content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        image=Gtk.Image();host.artwork.load(image,(PRESETS/(key+'.png')).as_uri(),104,12)
        content.pack_start(image,False,False,0);content.pack_start(Gtk.Label(label=name),False,False,0)
        b.add(content);b.connect('clicked',lambda _b,k=key:apply(preset=k));buttons.append(b);row.pack_start(b,True,True,0)
    own=Gtk.Button(label=text('Choose an image…','Выбрать свою картинку…'));own.get_style_context().add_class('warm-button')
    buttons.append(own);body.pack_start(own,False,False,0)
    def pick(_button):
        file=Gtk.FileChooserDialog(title=text('Album artwork','Обложка'),transient_for=dialog,modal=True,action=Gtk.FileChooserAction.OPEN)
        file.add_buttons(text('Cancel','Отмена'),Gtk.ResponseType.CANCEL,text('Choose','Выбрать'),Gtk.ResponseType.OK)
        filt=Gtk.FileFilter();filt.set_name(text('Images','Изображения'))
        for mime in ('image/jpeg','image/png','image/webp'):filt.add_mime_type(mime)
        file.add_filter(filt)
        def response(widget,result):
            path=widget.get_filename() if result==Gtk.ResponseType.OK else None
            widget.destroy()
            if path:apply(path=path)
        file.connect('response',response);file.show()
    own.connect('clicked',pick)
    reset=Gtk.Button(label=text('Restore original artwork','Вернуть исходную обложку'))
    reset.get_style_context().add_class('warm-button');reset.connect('clicked',lambda _b:apply())
    buttons.append(reset);body.pack_start(reset,False,False,0)
    dialog.connect('response',lambda widget,_response:widget.destroy());dialog.show_all()
    return dialog


class LocalPanel(Gtk.Box):
    def __init__(self,host):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=10,margin=16)
        self.get_style_context().add_class('local-library')
        self.host=host;self.closed=False;self.busy=False;self.layout_changed=lambda:False
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='ember-local-library')
        self.pack_start(label(text('Your music, close by','Твоя музыка рядом'),'drawer-heading'),False,False,0)
        caption=label(text('Files on this device. No account needed.','Файлы на компьютере. Без входа в аккаунт.'),'caption')
        caption.set_line_wrap(True);self.pack_start(caption,False,False,0)
        row=Gtk.Box(spacing=8);self.pack_start(row,False,False,0)
        self.import_buttons=[]
        for name,folder in [(text('＋ Files','＋ Файлы'),False),(text('＋ Folder','＋ Папка'),True)]:
            b=Gtk.Button(label=name);b.get_style_context().add_class('local-action')
            b.connect('clicked',lambda _b,f=folder:self.choose_import(f));row.pack_start(b,True,True,0);self.import_buttons.append(b)
        self.entry=Gtk.SearchEntry();self.entry.set_placeholder_text(text('Song, artist, album','Трек, исполнитель, альбом'))
        self.entry.connect('search-changed',lambda _e:self.open());self.pack_start(self.entry,False,False,0)
        self.notice=label('','caption');self.notice.set_line_wrap(True);self.notice.set_max_width_chars(44)
        self.pack_start(self.notice,False,False,0)
        scroller=Gtk.ScrolledWindow();scroller.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(220);scroller.set_max_content_height(320)
        self.content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8);scroller.add(self.content)
        self.pack_start(scroller,True,True,0)

    def submit(self,work,done):
        future=self.pool.submit(work)
        def finish(future):
            error=None
            try:future.result()
            except Exception as exc:error=exc
            def apply():
                if not self.closed:return done(error)
                return False
            GLib.idle_add(apply)
        future.add_done_callback(finish)

    def choose_import(self,folder=False,parent=None):
        if self.busy:return
        return chooser(parent or self.get_toplevel(),text('Add local music','Добавить локальную музыку'),
                       Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN,self.import_paths)

    def import_paths(self,paths):
        if self.busy:return
        self.busy=True;self.notice.set_text(text('Reading your music…','Читаю твою музыку…'))
        for b in self.import_buttons:b.set_sensitive(False)
        result=[]
        def work():result.append(self.host.local_library.import_paths(paths))
        def done(error):
            self.busy=False
            for b in self.import_buttons:b.set_sensitive(True)
            self.host.local_library_changed()
            if error:self.notice.set_text(str(error))
            else:
                added,failed=result[0]
                self.notice.set_text(text(f'Added: {added} · skipped unreadable: {failed}',f'Добавлено: {added} · не удалось прочитать: {failed}'))
            self.layout_changed()
        self.submit(work,done)

    def open(self):
        clear(self.content)
        items=self.host.local_library.browse(term=self.entry.get_text())['items']
        if not items:
            self.content.pack_start(label(text('Add your first album.','Добавь свой первый альбом.'),'drawer-heading'),False,False,15)
        context=tuple(items)
        for item in items:
            row=Gtk.Box(spacing=9)
            cover=Gtk.Button();cover.get_style_context().add_class('local-action');cover.get_style_context().add_class('local-cover')
            image=Gtk.Image();self.host.artwork.load(image,item.get('image',''),48,8);cover.add(image)
            cover.get_accessible().set_name(text('Change cover: ','Изменить обложку: ')+item['title'])
            cover.connect('clicked',lambda _b,v=item:self.host.edit_local_cover(v,self.get_toplevel()))
            row.pack_start(cover,False,False,0)
            play=Gtk.Button();play.get_style_context().add_class('local-action');play.get_style_context().add_class('local-play')
            names=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
            title=label(item['title'],'track-title');title.set_ellipsize(3);title.set_max_width_chars(28)
            artist=label(item.get('artist') or item.get('album',''),'caption');artist.set_ellipsize(3);artist.set_max_width_chars(28)
            names.pack_start(title,False,False,0);names.pack_start(artist,False,False,0);play.add(names)
            play.connect('clicked',lambda _b,v=item:self.host.music.play_now(v,context=context))
            row.pack_start(play,True,True,0)
            add=Gtk.Button(label='＋');add.get_style_context().add_class('local-action')
            add.get_accessible().set_name(text('Add to queue','Добавить в очередь'))
            add.connect('clicked',lambda _b,v=item:self.host.music.add([v]));row.pack_end(add,False,False,0)
            self.content.pack_start(row,False,False,0)
        self.content.show_all()

    def close(self):
        self.closed=True;self.pool.shutdown(wait=False,cancel_futures=True)
