"""VK's existing catalogue and media controls over the isolated WKWebView."""
from gi.repository import GLib
from vk_catalog import VKCatalog, media_snapshot
from platforms.macos.web_player import WebPlayer


class MacVKCatalog(VKCatalog):
    def __init__(self, browser, changed, collection):
        super().__init__(browser, changed, collection)
        self.player = WebPlayer('vk-music', self.update)

    def update(self):
        state = self.player.state
        self.load_id = state.get('page', 0)
        self._set_session(media_snapshot(state) if self.player.enabled else None)

    def show(self):
        self.player.ensure_started()
        self.player.action('show')
        return self.player.connected

    def poll(self):
        self.player.poll()

    def action(self, method, args=None):
        actions = {'PlayPause':'toggle', 'Play':'resume', 'Pause':'pause',
                   'Next':'next', 'Previous':'previous'}
        if method in actions:
            self.player.action('transport', action=actions[method])
        elif method == 'SetPosition':
            self.player.action('seek', position=args.unpack()[1] / 1_000_000)

    def browse_collection(self, category, done):
        self.cancel_browse()
        generation = self.browse_generation
        self.player.ensure_started()

        def attempt(left):
            self.browse_timer = 0
            if generation != self.browse_generation:
                return False
            def completed(result):
                if generation != self.browse_generation:
                    return
                if result == 'ready':
                    self.scan_collection(lambda items: done(items) if generation == self.browse_generation else None)
                elif left:
                    self.browse_timer = GLib.timeout_add(500, attempt, left-1)
                else:
                    done(None)
            self.query('openSection', category, completed)
            return False
        attempt(30)

    def back_to_collection(self):
        if not self.player.connected:
            return False
        self.query('back', None, lambda _: None)
        return True

    def query(self, op, value, done):
        player = self.player
        if player.closed or not player.connected:
            done(None)
            return
        page = self.load_id
        def finish(future):
            if not player.closed:
                valid = not future.exception() and (op != 'scan' or page == self.load_id)
                done(future.result().get('value') if valid else None)
            return False
        future = player.pool.submit(player.bridge.request, 'collection', op=op, value=value)
        future.add_done_callback(lambda f: GLib.idle_add(finish, f))

    def close(self):
        self.cancel_browse()
        self.player.close()
