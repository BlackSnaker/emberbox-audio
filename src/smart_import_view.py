"""A reviewable import draft, with explicit local save and optional Apple export."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from gi.repository import GLib, Gtk, Pango

from discovery_panel import clear
from listening_library import button, label, scroll
from paths import CONFIG_DIR
from smart_import import DESCRIPTION_LIMIT, Match, PlaylistStore, Request, Resolver, SOURCE, TEXT_LIMIT, clean, from_description, parse_text
from source_picker import text

CSS=b'''
.ember-stage .smart-input { border: 1px solid rgba(237,191,145,.24); border-radius: 12px; }
.ember-stage .smart-input textview text { color: #f5e5ce; background-color: #222126; }
.ember-stage .smart-state { color: #dec2a6; font-size: 11px; }
.ember-stage .smart-state-confirmed { color: #c3e1b5; font-size: 11px; }
.ember-stage .smart-review { padding: 8px; border: 1px solid rgba(237,191,145,.17);
  border-radius: 12px; background-color: rgba(31,28,33,.8); }
'''

STATES={'exact':('Matched','Найдено'),'review':('Choose a recording','Выбери запись'),
        'missing':('No matching track','Совпадений нет'),'error':('Search unavailable','Поиск недоступен')}


class SmartImportView(Gtk.Box):
    def __init__(self,music,artwork,brain,back):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=8)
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

        header=Gtk.Box(spacing=12)
        header.pack_start(button(text('‹ Collection','‹ Коллекция'),back),False,False,0)
        header.pack_start(label('Ember Smart Import','stage-library-title',26),True,True,0)
        self.saved=Gtk.ComboBoxText()
        self.saved.get_accessible().set_name(text('Saved imports','Сохранённые импорты'))
        self.saved.connect('changed',self.open_saved)
        header.pack_end(self.saved,False,False,0)
        self.pack_start(header,False,False,0)

        self.body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        self.body.pack_start(label(text('Turn a track list or an idea into a playlist.',
                                        'Преврати список треков или идею в плейлист.'),'stage-library-note',56),False,False,0)
        self.mode=Gtk.ComboBoxText()
        self.mode.append('list',text('Track list','Список треков'))
        self.mode.append('description',text('Description · local AI','Описание · локальная модель'))
        self.mode.set_active_id('list')
        self.mode.set_halign(Gtk.Align.START)
        self.body.pack_start(self.mode,False,False,0)

        input_box=Gtk.ScrolledWindow()
        input_box.get_style_context().add_class('smart-input')
        input_box.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        input_box.set_min_content_height(106)
        self.input=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.input.set_left_margin(10);self.input.set_right_margin(10);self.input.set_top_margin(7)
        self.input.get_accessible().set_name(text('Paste your text','Вставь текст'))
        self.input.get_buffer().connect('changed',self.input_changed)
        input_box.add(self.input)
        self.body.pack_start(input_box,False,False,0)

        actions=Gtk.Box(spacing=8)
        self.search=button(text('Find tracks','Найти треки'),self.start,'stage-accent')
        self.cancel_button=button(text('Cancel search','Отменить поиск'),self.cancel)
        self.count=label('','stage-library-note')
        for widget in (self.search,self.cancel_button,self.count):
            actions.pack_start(widget,False,False,0)
        self.body.pack_start(actions,False,False,0)
        self.status=label('','stage-library-note',72)
        self.body.pack_start(self.status,False,False,0)
        self.rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        self.body.pack_start(self.rows,False,False,0)
        self.pack_start(scroll(self.body),True,True,0)

        footer=Gtk.Box(spacing=7)
        self.title=Gtk.Entry(max_length=180,width_chars=14)
        self.title.set_placeholder_text(text('Playlist title','Название плейлиста'))
        self.title.connect('changed',lambda *_:self.controls())
        self.description=Gtk.Entry(max_length=180,width_chars=14)
        self.description.set_placeholder_text(text('Description','Описание'))
        self.description.connect('changed',lambda *_:self.controls())
        footer.pack_start(self.title,True,True,0)
        footer.pack_start(self.description,True,True,0)
        self.play=button(text('▶ Listen','▶ Слушать'),self.listen)
        self.save=button(text('Save in Ember','Сохранить в Ember'),self.save_local,'stage-accent')
        self.export=button(text('In Apple Music','В Apple Music'),self.save_apple)
        for widget in (self.play,self.save,self.export):
            footer.pack_start(widget,False,False,0)
        self.pack_end(footer,False,False,0)
        self.mode.connect('changed',self.input_changed)
        self.reload_saved()
        self.controls()

    def input_changed(self,*_):
        value=self.input.get_buffer()
        if value.get_char_count()>TEXT_LIMIT:
            value.delete(value.get_iter_at_offset(TEXT_LIMIT),value.get_end_iter())
            return
        if self.mode.get_active_id()=='list':
            number=len(parse_text(self.input_text()))
            self.count.set_text(text(f'Entries: {number} / 32',f'Позиций: {number} / 32'))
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
            self.status.set_text(text('Paste a track list, or choose Description to use a local model.',
                                      'Вставь список треков или выбери «Описание» для локальной модели.'))

    def controls(self):
        if not hasattr(self,'export'):return
        active=self.supports_source() and not self.closed
        idle=not self.job
        selected=self.selected()
        picked=bool(selected)
        unchanged=bool(self.loaded and selected==self.loaded['items']
            and clean(self.title.get_text())==self.loaded['title']
            and clean(self.description.get_text())==self.loaded['description'])
        self.search.set_sensitive(active and idle and bool(self.input_text().strip()))
        self.cancel_button.set_sensitive(not idle)
        self.play.set_sensitive(active and idle and picked)
        self.save.set_sensitive(idle and picked and not unchanged and bool(self.title.get_text().strip()))
        self.export.set_sensitive(active and idle and not self.exporting and unchanged and not self.loaded['export'])

    def selected(self):
        return [row.candidates[row.chosen] for row in self.matches if row.chosen>=0]

    def start(self):
        if self.job or not self.supports_source():return
        value=self.input_text().strip()
        model=self.mode.get_active_id()=='description'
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
            message=(text('Review the results. Only selected tracks will be saved.',
                          'Проверь результаты. Сохранятся только выбранные треки.') if count else
                     text('No tracks recognised. You can try “Artist — Title” or Description.',
                          'Треки не распознаны. Попробуй «Исполнитель — Трек» или режим «Описание».'))
        self.status.set_text(message)
        self.render()

    def cancel(self,*_):
        if self.job:
            token,future=self.job
            token.set();future.cancel()
            self.job=None
            self.status.set_text(text('Search stopped. Results already found are still available.',
                                      'Поиск остановлен. Уже найденные треки на месте.'))
            self.controls()

    def row(self,match):
        panel=Gtk.Box(spacing=9)
        panel.get_style_context().add_class('smart-review')
        cover=Gtk.Image()
        cover.set_size_request(50,50)
        panel.pack_start(cover,False,False,0)
        words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
        caption=label(match.request.display,'stage-card-title',32)
        caption.set_lines(2);caption.set_ellipsize(Pango.EllipsizeMode.END)
        words.pack_start(caption,False,False,0)
        state=label('','smart-state')
        words.pack_start(state,False,False,0)
        def update_state():
            confirmed=match.chosen>=0
            kind=('exact' if confirmed else 'review' if match.candidates else match.state)
            state.set_text(text(*STATES[kind]))
            style=state.get_style_context()
            if confirmed:style.add_class('smart-state-confirmed')
            else:style.remove_class('smart-state-confirmed')
        update_state()
        choice=Gtk.ComboBoxText()
        choice.append_text(text(STATES[match.state][0],STATES[match.state][1]) if match.chosen<0 else text('Exclude track','Исключить трек'))
        for item in match.candidates:
            choice.append_text(' · '.join(filter(None,(item['title'],item['artist'],item['album'])))[:140])
        for cell in choice.get_cells():
            cell.set_property('ellipsize',Pango.EllipsizeMode.END)
            cell.set_property('max-width-chars',48)
        choice.set_active(match.chosen+1)
        choice.set_sensitive(bool(match.candidates))
        if match.chosen>=0:self.artwork.load(cover,match.candidates[match.chosen]['image'],50,6)
        def selected(control):
            match.chosen=control.get_active()-1
            if match.chosen>=0:self.artwork.load(cover,match.candidates[match.chosen]['image'],50,6)
            else:
                cover._art_token=None
                cover.clear()
            update_state()
            self.controls()
        choice.connect('changed',selected)
        words.pack_start(choice,False,False,0)
        panel.pack_start(words,True,True,0)
        query=Gtk.Entry(max_length=180,width_chars=13)
        query.set_placeholder_text(text('Correct search','Уточнить поиск'))
        panel.pack_start(query,False,False,0)
        retry=button('↻',lambda:self.retry(match,query.get_text()),accessible=text('Search this track again','Повторить поиск трека'))
        panel.pack_start(retry,False,False,0)
        panel.pack_start(button('↑',lambda:self.move(match,-1),accessible=text('Move track up','Переместить трек вверх')),False,False,0)
        panel.pack_start(button('↓',lambda:self.move(match,1),accessible=text('Move track down','Переместить трек вниз')),False,False,0)
        return panel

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
            self.render()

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

    def reload_saved(self,selected=None):
        self.saved.handler_block_by_func(self.open_saved)
        self.saved.remove_all()
        self.saved.append('placeholder',text('Saved imports','Сохранённые импорты'))
        for value in self.store.playlists:
            self.saved.append(value['id'],value['title'])
        self.saved.set_active_id(selected or 'placeholder')
        self.saved.handler_unblock_by_func(self.open_saved)

    def open_saved(self,combo):
        ident=combo.get_active_id()
        if not ident or ident=='placeholder':return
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

    def save_local(self):
        try:self.loaded=self.store.add(self.title.get_text(),self.description.get_text(),self.selected())
        except (OSError,ValueError):
            self.status.set_text(text('Could not save this playlist.','Не удалось сохранить плейлист.'))
        else:
            self.reload_saved(self.loaded['id'])
            self.status.set_text(text('Saved in Ember. You can now also add it to Apple Music.',
                                      'Сохранено в Ember. Теперь можно добавить плейлист и в Apple Music.'))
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
