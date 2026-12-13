"""Full-page transfer and sharing controls for Ember playlists."""
from concurrent.futures import CancelledError
from pathlib import Path
from threading import Event

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from playlist_transfer import PLATFORMS, publish_playlist, revoke_share, share_url
from source_picker import text
from service_icons import service_icon
from listening_library import song_count

APPLE = 'apple-music'
YANDEX = 'yandex-music'
FIELDS = {APPLE: 'export', YANDEX: 'yandex_export'}

CSS = b'''
.ember-stage .ember-transfer { color: #f7e9d2; }
.ember-stage .ember-transfer .transfer-heading { font-size: 32px; font-weight: bold; color: #f9e9d2; }
.ember-stage .ember-transfer .transfer-title { font-size: 24px; font-weight: bold; color: #f6e8d4; }
.ember-stage .ember-transfer .transfer-note { color: #d3bfa4; font-size: 13px; }
.ember-stage .ember-transfer .transfer-cover {
  padding: 10px; border-radius: 25px; border: 1px solid rgba(255,215,155,.78);
  background-image: linear-gradient(140deg, #947650, #342e25 35%, #191f1b 65%, #9b723d);
  box-shadow: inset 0 0 0 3px rgba(255,224,174,.22), inset 0 0 0 7px rgba(42,31,20,.43),
              inset 0 -3px 8px rgba(255,179,73,.47), 0 12px 25px rgba(0,0,0,.37);
}
.ember-stage .ember-transfer button.transfer-service,
.ember-stage .ember-transfer .transfer-share,
.ember-stage .ember-transfer button.transfer-button {
  color: #f6e8d4; border: 1px solid rgba(230,197,143,.36); border-radius: 17px;
  background-color: rgba(26,35,29,.76);
  background-image: linear-gradient(135deg,rgba(252,214,155,.16),rgba(172,179,153,.05) 44%,rgba(13,28,24,.35));
  box-shadow: inset 0 1px rgba(255,233,200,.22), inset 0 -3px 8px rgba(161,134,85,.12), 0 5px 12px rgba(0,0,0,.22);
  transition: background-color 200ms ease-out, border-color 200ms ease-out, box-shadow 220ms ease-out;
}
.ember-stage .ember-transfer button.transfer-service { padding: 11px 9px; font-size: 15px; }
.ember-stage .ember-transfer button.transfer-service:hover,
.ember-stage .ember-transfer button.transfer-service:focus,
.ember-stage .ember-transfer button.transfer-button:hover,
.ember-stage .ember-transfer button.transfer-button:focus {
  background-color: rgba(92,75,47,.70); border-color: rgba(255,213,151,.76);
}
.ember-stage .ember-transfer button.transfer-service:checked {
  border-color: #efbd78;
  background-image: linear-gradient(155deg,rgba(242,179,98,.38),rgba(81,66,42,.61) 52%,rgba(211,148,72,.25));
  box-shadow: inset 0 1px rgba(255,236,198,.65), inset 0 0 15px rgba(255,183,85,.23),
              inset 0 -3px 10px rgba(245,179,85,.48), 0 0 14px rgba(234,167,73,.23);
}
.ember-stage .ember-transfer button.transfer-service:disabled { opacity: .73; }
.ember-stage .ember-transfer .transfer-check {
  background-color: #ffd297; border-radius: 13px; color: #40270e; font-weight: bold;
  min-width: 22px; min-height: 22px;
}
.ember-stage .ember-transfer button.transfer-button { padding: 8px 17px; }
.ember-stage .ember-transfer button.transfer-accent {
  border-color: #f1c48b; border-radius: 16px; padding: 9px 36px;
  color: #292016; background-color: #e5b778; font-size: 16px; font-weight: bold;
  background-image: linear-gradient(175deg,#ffd89e,#ba843e);
  box-shadow: inset 0 1px #fff0c4, 0 6px 12px rgba(0,0,0,.24);
}
.ember-stage .ember-transfer button.transfer-accent:disabled { opacity: .48; }
.ember-stage .ember-transfer .transfer-share {
  padding: 12px; background-image: linear-gradient(132deg,rgba(210,144,72,.32),rgba(74,54,30,.27) 49%,rgba(24,40,34,.5));
}
.ember-stage .ember-transfer .transfer-mini-back {
  border-radius: 9px; border: 1px solid rgba(255,209,149,.52);
  background-image: linear-gradient(150deg,#72563d,rgba(56,48,35,.76));
}
.ember-stage .ember-transfer .transfer-mini {
  padding: 4px; border: 1px solid rgba(255,210,149,.82); border-radius: 9px;
  background-color: #4a3c2b; box-shadow: 0 0 13px rgba(251,170,75,.32);
}
.ember-stage .ember-transfer.transfer-compact .transfer-heading { font-size: 24px; }
.ember-stage .ember-transfer.transfer-compact .transfer-title { font-size: 18px; }
.ember-stage .ember-transfer.transfer-compact button.transfer-service { padding: 5px 7px; font-size: 13px; }
.ember-stage .ember-transfer.transfer-compact button.transfer-button { padding: 4px 11px; }
.ember-stage .ember-transfer.transfer-still button { transition: none; }
'''


class PlaylistTransferView(Gtk.Box):
    def __init__(self, playlist, store, host, executor, artwork, back, saved, accounts):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.get_style_context().add_class('ember-transfer')
        if not self.get_settings().get_property('gtk-enable-animations'):
            self.get_style_context().add_class('transfer-still')
        self.playlist, self.store, self.host, self.executor = playlist, store, host, executor
        self.saved, self.artwork, self.back = saved, artwork, back
        self.stop = Event()
        self.pending = False
        self.preview = None
        self.connect('destroy', lambda *_: self.stop.set())

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        scroller.add(body)
        self.pack_start(scroller, True, True, 0)
        self.body = body
        self.icons = {}
        self.notice_header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        body.pack_start(self.notice_header,False,False,0)
        self.action(self.notice_header, text('‹ Collection','‹ Коллекция'), lambda *_: back())
        self.heading(self.notice_header, text('Your playlist','Твоя подборка')).get_style_context().add_class('transfer-heading')
        self.columns = Gtk.Box(spacing=34)
        body.pack_start(self.columns, False, False, 6)

        cover_column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        self.cover_column = cover_column
        self.columns.pack_start(cover_column, False, False, 0)
        cover_frame = Gtk.Box(halign=Gtk.Align.START)
        cover_frame.get_style_context().add_class('transfer-cover')
        self.cover = Gtk.Image()
        cover_frame.add(self.cover)
        cover_column.pack_start(cover_frame, False, False, 0)
        self.heading(cover_column, playlist['title']).get_style_context().add_class('transfer-title')
        self.heading(cover_column, song_count(len(playlist['items']))).get_style_context().add_class('transfer-note')
        self.save = self.action(cover_column, text('Save in Ember','Сохранить в Ember'), self.save_local)
        self.local_status = self.heading(cover_column, '')
        self.local_status.set_no_show_all(True)
        self.local_status.get_style_context().add_class('transfer-note')

        export = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=13)
        self.columns.pack_start(export, True, True, 0)
        self.heading(export, text('Add to services','Добавить на площадки')).get_style_context().add_class('transfer-title')

        tiles = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                           max_children_per_line=3, column_spacing=10, row_spacing=10)
        export.pack_start(tiles, False, False, 0)
        self.checks = {}
        for source, caption in PLATFORMS:
            native = source in FIELDS
            card = Gtk.ToggleButton() if native else Gtk.Button()
            card.get_style_context().add_class('transfer-service')
            card.get_accessible().set_name(caption)
            overlay = Gtk.Overlay()
            card.add(overlay)
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
            emblem = service_icon(source, 41)
            self.icons[source] = emblem, emblem.get_pixbuf()
            tile.pack_start(emblem, False, False, 0)
            tile.pack_start(Gtk.Label(label=caption), False, False, 0)
            state = Gtk.Label(label='' if native else text('Track links','Ссылки на треки'), wrap=True, max_width_chars=24)
            state.get_style_context().add_class('transfer-note')
            tile.pack_start(state, False, False, 0)
            overlay.add(tile)
            if native:
                check = Gtk.Label(label='✓', halign=Gtk.Align.END, valign=Gtk.Align.START, no_show_all=True)
                check.get_style_context().add_class('transfer-check')
                overlay.add_overlay(check)
                card.connect('toggled', self.selection_changed)
                self.checks[source] = card, state, check
            else:
                card.connect('clicked', lambda _button, target=source: self.show_share(target))
            tiles.add(card)

        actions = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        export.pack_start(actions, False, False, 1)
        self.submit = self.action(actions, text('Transfer','Перенести'), self.advance)
        self.submit.get_style_context().add_class('transfer-accent')
        self.accounts = self.action(actions, text('Accounts','Аккаунты'), lambda *_:accounts())
        self.accounts.set_no_show_all(True)
        self.status = self.heading(export, '')
        self.status.get_style_context().add_class('transfer-note')
        self.status.set_no_show_all(True)
        self.status.connect('notify::label', lambda label, _prop:label.set_visible(bool(label.get_text())))

        share = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        share.get_style_context().add_class('transfer-share')
        export.pack_start(share, False, False, 5)
        share_header = Gtk.Box(spacing=11)
        share.pack_start(share_header, False, False, 0)
        sleeve = Gtk.Box(valign=Gtk.Align.CENTER)
        sleeve.get_style_context().add_class('transfer-mini')
        self.mini = Gtk.Image()
        sleeve.add(self.mini)
        stack = Gtk.Overlay(valign=Gtk.Align.CENTER)
        back_sleeve = Gtk.Box(margin_top=3, margin_end=12, margin_bottom=9)
        back_sleeve.get_style_context().add_class('transfer-mini-back')
        stack.add(back_sleeve)
        sleeve.set_margin_start(10)
        sleeve.set_margin_top(5)
        stack.add_overlay(sleeve)
        stack.set_size_request(73,68)
        share_header.pack_start(stack, False, False, 0)
        self.heading(share_header, text('Share with a friend','Поделиться с другом')).get_style_context().add_class('transfer-title')
        share_btn = Gtk.Button(label=text('Share','Поделиться'), valign=Gtk.Align.CENTER)
        share_btn.get_style_context().add_class('transfer-button')
        share_header.pack_end(share_btn, False, False, 0)
        share_btn.connect('clicked', lambda *_:self.show_share())

        transition = Gtk.RevealerTransitionType.SLIDE_DOWN
        if not self.get_settings().get_property('gtk-enable-animations'):
            transition = Gtk.RevealerTransitionType.NONE
        self.share_options = Gtk.Revealer(transition_type=transition)
        share.pack_start(self.share_options, False, False, 0)
        details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        self.share_options.add(details)
        self.share_caption = self.heading(details, '')
        self.share_caption.get_style_context().add_class('transfer-note')
        share_actions = Gtk.Box(spacing=7)
        details.pack_start(share_actions, False, False, 0)
        self.publish = self.action(share_actions, text('Create link','Создать ссылку'), self.publish_link)
        self.open_link = self.action(share_actions, text('Open','Открыть'), self.open_shared_link)
        self.revoke_link = self.action(share_actions, text('Disable link','Отключить ссылку'), self.disable_link)
        for control in (self.open_link, self.revoke_link):
            control.set_no_show_all(True)
        self.share_status = self.heading(details, '')
        self.share_status.get_style_context().add_class('transfer-note')

        root = Path(__file__).resolve().parent
        fallback = root/'assets'/'demo-cover.png'
        if not fallback.is_file():
            fallback = root.parent/'assets'/'demo-cover.png'
        self.cover_url = next((item['image'] for item in playlist['items'] if item.get('image')), fallback.as_uri())
        self.artwork.load(self.mini, self.cover_url, 53, 6)
        self.cover_size = 0
        self.show_all()
        self.refresh()

    def resize(self, width, height):
        narrow = width < 720
        orientation = Gtk.Orientation.VERTICAL if narrow else Gtk.Orientation.HORIZONTAL
        self.columns.set_orientation(orientation)
        self.columns.set_spacing(19 if narrow else 34)
        margin = max(0, min((width-960)//5, 85))
        self.body.set_margin_start(margin)
        self.body.set_margin_end(margin)
        compact = height < 750
        self.notice_header.set_orientation(Gtk.Orientation.HORIZONTAL if compact else Gtk.Orientation.VERTICAL)
        style = self.get_style_context()
        had_compact = style.has_class('transfer-compact')
        if compact != had_compact:
            if compact:style.add_class('transfer-compact')
            else:style.remove_class('transfer-compact')
            edge = 28 if compact else 41
            for icon, pixels in self.icons.values():
                icon.set_from_pixbuf(pixels.scale_simple(edge,edge,GdkPixbuf.InterpType.BILINEAR) if compact else pixels)
        size = max(125 if compact else 155, min(445, width//3, height-(414 if compact else 592)))
        self.cover_column.set_size_request(-1 if narrow else max(size+20, min(520, width//3)), -1)
        if self.cover_size != size:
            self.cover_size = size
            self.artwork.load(self.cover, self.cover_url, size, 17, high_quality=True)

    @staticmethod
    def heading(box, title):
        label = Gtk.Label(label=title, xalign=0, wrap=True, max_width_chars=49)
        box.pack_start(label, False, False, 0)
        return label

    @staticmethod
    def action(parent, title, action):
        button = Gtk.Button(label=title, halign=Gtk.Align.START)
        button.get_style_context().add_class('transfer-button')
        button.connect('clicked', action)
        parent.pack_start(button, False, False, 0)
        return button

    def show_share(self, source=''):
        service=dict(PLATFORMS).get(source,'')
        self.share_caption.set_text(
            text(f'A friend can choose {service} on the shared page.',
                 f'Друг сможет выбрать {service} на странице подборки.') if service else
            text('Anyone with the link can view this playlist and choose a service.',
                 'Любой, у кого есть ссылка, сможет открыть подборку и выбрать сервис.'))
        self.share_options.set_reveal_child(bool(service) or not self.share_options.get_reveal_child())
        if not self.playlist.get('id'):
            self.share_status.set_text(text('Save the playlist in Ember to manage the link.',
                                            'Сохрани плейлист в Ember, чтобы управлять ссылкой.'))

    def save_local(self, *_):
        try:
            self.playlist = self.store.add(self.playlist['title'], self.playlist['description'], self.playlist['items'])
        except (ValueError, OSError):
            self.local_status.set_text(text('Could not save this playlist.','Не удалось сохранить плейлист.'))
            self.local_status.show()
            return
        self.local_status.hide()
        self.saved(self.playlist)
        self.refresh()

    def refresh(self):
        saved = next((p for p in self.store.playlists if p['id'] == self.playlist.get('id')), {})
        apple = getattr(self.host, 'apple_web', None)
        yandex = getattr(self.host, 'yandex_web', None)
        connected = {
            APPLE: bool(getattr(apple, 'state', {}).get('authorized')),
            YANDEX: bool(getattr(yandex, 'connected', False)),
        }
        for source, (control, status, check) in self.checks.items():
            state = saved.get(FIELDS[source])
            if not saved:
                message = text('Save in Ember first','Сначала сохрани в Ember')
            elif state == 'pending':
                message = text('Check your library','Проверь медиатеку')
            elif state:
                message = text('Added','Добавлено')
            else:
                message = text('Private copy','Приватная копия') if connected[source] else text('Sign in','Нужен вход')
            status.set_text(message)
            check.set_visible(control.get_active() and not state)
            control.set_sensitive(bool(saved and connected[source] and not state and not self.pending))
        self.receipt = saved.get('published') or {}
        self.publish.set_label(text('Copy link','Скопировать ссылку') if self.receipt else text('Create link','Создать ссылку'))
        self.publish.set_sensitive(bool(saved) and not self.pending)
        for control in (self.open_link, self.revoke_link):
            control.set_visible(bool(self.receipt))
            control.set_sensitive(not self.pending)
        self.save.set_sensitive(not saved and not self.pending)
        self.save.set_label(text('✓ Saved in Ember','✓ Сохранено в Ember') if saved else text('Save in Ember','Сохранить в Ember'))
        self.accounts.set_visible(not all(connected.values()))
        self.update_button()

    def targets(self):
        return [source for source, (check, _, _) in self.checks.items() if check.get_sensitive() and check.get_active()]

    def selection_changed(self, *_):
        self.preview = None
        if hasattr(self, 'status') and not self.pending:
            self.status.set_text('')
            self.refresh()

    def update_button(self):
        self.submit.set_sensitive(not self.pending and bool(self.targets()))
        if self.preview:
            label = text('Confirm transfer','Подтвердить перенос')
        elif YANDEX in self.targets():
            label = text('Find recordings','Найти записи')
        else:
            label = text('Transfer','Перенести')
        self.submit.set_label(label)

    def run_job(self, task, finished):
        self.pending = True
        self.refresh()

        def apply(future):
            self.pending = False
            finished(future)
            if not self.stop.is_set():
                self.refresh()
            return False

        self.executor.submit(task).add_done_callback(lambda future: GLib.idle_add(apply, future))

    def advance(self, *_):
        targets = self.targets()
        if not targets:
            return
        if YANDEX in targets and self.preview is None:
            self.status.set_text(text('Finding recordings in Yandex Music…','Ищу записи в Яндекс Музыке…'))
            transport = self.host.yandex_web

            def prepared(future):
                if self.stop.is_set():
                    return
                try:
                    account, matches, missing = future.result()
                except Exception:
                    self.status.set_text(text('Yandex Music search failed. Try again.',
                                              'Поиск в Яндекс Музыке не удался. Попробуй ещё раз.'))
                    return
                if not matches:
                    self.status.set_text(text('No reliable matches in Yandex Music.',
                                              'В Яндекс Музыке нет уверенных совпадений.'))
                    return
                self.preview = account, matches
                message = text(f'Yandex Music found {len(matches)} of {len(matches) + len(missing)}.',
                               f'Яндекс Музыка нашла {len(matches)} из {len(matches) + len(missing)}.')
                if missing:
                    omitted = ', '.join(item['title'] for item in missing[:4])
                    suffix = '…' if len(missing) > 4 else ''
                    message += text(f' Skipped: {omitted}{suffix}', f' Пропустим: {omitted}{suffix}')
                self.status.set_text(message)

            self.run_job(lambda: transport.prepare_playlist_transfer(self.playlist['items'], lambda: not self.stop.is_set()),
                         prepared)
            return
        self.export(targets)

    def export(self, targets):
        playlist = self.playlist
        key = playlist['id']
        preview = self.preview
        # Reserve all requested destinations in one atomic local write.
        fields = {FIELDS[source]: 'pending' for source in targets}
        try:
            self.store.write([dict(value, **fields) if value['id'] == key else value for value in self.store.playlists])
        except OSError:
            self.status.set_text(text('Could not save transfer status.','Не удалось сохранить статус переноса.'))
            return
        self.status.set_text(text('Creating private playlists…','Создаю приватные плейлисты…'))

        def create():
            results = {}
            for source in targets:
                try:
                    if source == APPLE:
                        web = self.host.apple_web
                        if not web.state.get('authorized'):
                            raise PermissionError
                        result = web.request('smartImport', action='create', name=playlist['title'],
                                             description=playlist['description'], ids=[item['id'] for item in playlist['items']])
                        ident = result['id']
                    else:
                        account, items = preview
                        ident = self.host.yandex_web.export_playlist(account, playlist['title'], items)
                    if isinstance(ident, str) and ident:
                        results[source] = ident
                except Exception:
                    # An interrupted response may have applied the write remotely.
                    continue
            return results

        def done(future):
            try:
                results = future.result()
                finished = {FIELDS[source]: ident for source, ident in results.items()}
                self.store.write([dict(value, **finished) if value['id'] == key else value for value in self.store.playlists])
            except CancelledError:
                # The worker never started, so neither service received a write.
                reset = dict.fromkeys(fields, '')
                try:
                    self.store.write([dict(value, **reset) if value['id'] == key else value for value in self.store.playlists])
                except OSError:
                    pass
                results = {}
            except OSError:
                results = {}
            self.preview = None
            if not self.stop.is_set():
                self.status.set_text(text(f'Confirmed by {len(results)} of {len(targets)} services. Check any unconfirmed copies in your library.',
                                          f'Подтвердили перенос {len(results)} из {len(targets)} сервисов. Неподтверждённые копии проверь в медиатеке.')
                                     if len(results) != len(targets) else
                                     text('Done. Your copies are in the selected libraries.',
                                          'Готово. Копии появились в выбранных медиатеках.'))

        self.run_job(create, done)

    def copy_link(self, receipt):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(share_url(receipt), -1)
        self.share_status.set_text(text('Link copied','Ссылка скопирована'))

    def publish_link(self, *_):
        if self.receipt:
            self.copy_link(self.receipt)
            return
        playlist = self.playlist
        self.share_status.set_text(text('Creating link…','Создаю ссылку…'))

        def done(future):
            try:
                receipt = future.result()
                self.store.set_published(playlist['id'], receipt)
            except Exception:
                if not self.stop.is_set():
                    self.share_status.set_text(text('Could not create the link. Try again.',
                                                    'Не удалось создать ссылку. Попробуй ещё раз.'))
                return
            if not self.stop.is_set():
                self.copy_link(receipt)

        self.run_job(lambda: publish_playlist(playlist), done)

    def open_shared_link(self, *_):
        if not self.receipt:
            return
        try:
            Gtk.show_uri_on_window(self.get_toplevel(), share_url(self.receipt), Gdk.CURRENT_TIME)
        except GLib.Error:
            self.share_status.set_text(text('Could not open the browser.','Не удалось открыть браузер.'))

    def disable_link(self, *_):
        receipt = self.receipt
        key = self.playlist['id']
        confirm = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.CANCEL,
            text=text('Disable this shared link?', 'Отключить эту ссылку?'))
        confirm.format_secondary_text(text('The playlist stays in your Ember collection.',
                                           'Плейлист останется в твоей коллекции Ember.'))
        confirm.add_button(text('Disable link','Отключить ссылку'), Gtk.ResponseType.ACCEPT)
        response = confirm.run()
        confirm.destroy()
        if response != Gtk.ResponseType.ACCEPT:
            return

        def done(future):
            try:
                future.result()
                self.store.set_published(key, {})
                note = text('Link disabled','Ссылка отключена')
            except Exception:
                note = text('Could not disable the link.','Не удалось отключить ссылку.')
            if not self.stop.is_set():
                self.share_status.set_text(note)

        self.run_job(lambda: revoke_share(receipt), done)
