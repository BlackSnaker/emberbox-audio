"""Small, rounded artwork thumbnails loaded without blocking GTK."""

from collections import OrderedDict, deque
import hashlib
import logging
import io
import time
import threading
import urllib.request
from urllib.parse import urlparse, unquote
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from paths import CACHE_DIR, CONFIG_DIR

from gi.repository import GdkPixbuf, GLib
from PIL import Image, ImageDraw, ImageOps, ImageFilter
from cover_sources import still_candidates


class Artwork:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix='spotify-art')
        # A long list of slow CDN requests must not block the player or renderer.
        self.thumbnails = ThreadPoolExecutor(max_workers=4, thread_name_prefix='ember-thumb')
        self.pending = {}
        self.ready = deque()
        self.delivery = 0
        self.cache = OrderedDict()
        self.cache_bytes = 0
        self.closed = False
        self.folder = CACHE_DIR / 'thumbnails'
        self.folder.mkdir(parents=True, exist_ok=True)
        self.placeholder = Path(__file__).parent / 'placeholder.png'
        self.placeholders = {}

    def cached_uri(self,widget):
        token = getattr(widget,'_art_token',None)
        if token:
            path = self.folder/(hashlib.sha256(repr(token).encode()).hexdigest()+'.png')
            if path.is_file():
                return path.as_uri()
        return ''

    def load(self, widget, url, size, radius=8, preserve=False, on_loaded=None, high_quality=False,
             keep_aspect=False, *, resolve_url=None, wide=False, foreground=False):
        if self.closed:return
        existing = widget.get_pixbuf() if preserve else None
        height=round(size*9/16) if wide else size
        widget.set_size_request(size, height)
        token = (url, size, radius) + (('original-v1',) if high_quality else ())
        # Spotify library rows now supply 64px artwork. Separate the corrected
        # source from already cached, enlarged thumbnails at every view size.
        if '/image/ab67616d' in str(url) and still_candidates(url)[0]!=url:
            token+=('spotify-original-v2',)
        if wide:token+=('wide-v1',)
        if high_quality and not keep_aspect and str(url).startswith('https://i.ytimg.com/vi/'):
            token+=('youtube-square-v1',)
        if keep_aspect:token+=('aspect-v1',)
        if resolve_url is not None:token+=('resolved-url-v1',)
        previous = getattr(widget, '_art_token', None)
        if previous != token:
            self._detach(widget)
        widget._art_token = token
        if not getattr(widget, '_art_destroy_connected', False):
            widget.connect('destroy', self._detach)
            widget._art_destroy_connected = True
        if token in self.cache:
            pixels, expires = self.cache.pop(token)
            if time.time() < expires:
                self.cache[token] = (pixels, expires)
                self._apply_pixels(widget, token, pixels, on_loaded)
                return
            self.cache_bytes -= pixels.get_byte_length()
        if not wide and size not in self.placeholders:
            self.placeholders[size] = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                str(self.placeholder), size, size, True)
        if wide:
            widget.clear()
        elif existing:
            if existing.get_width()!=size or existing.get_height()!=size:
                widget.set_from_pixbuf(existing.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR))
        else:
            widget.set_from_pixbuf(self.placeholders[size])
        if token in self.pending:
            self.pending[token][1][id(widget)] = (widget, on_loaded)
            return
        pool = self.pool if foreground or size>=360 else self.thumbnails
        job = pool.submit(self._fetch, token, resolve_url)
        self.pending[token] = (job, {id(widget): (widget, on_loaded)})
        job.add_done_callback(lambda future: GLib.idle_add(self._complete, token, future))

    def _detach(self, widget):
        token = getattr(widget, '_art_token', None)
        widget._art_token = None
        if token in self.pending:
            job, targets = self.pending[token]
            targets.pop(id(widget), None)
            if not targets and job.cancel():
                del self.pending[token]

    def _complete(self, token, job):
        if self.closed or token not in self.pending or self.pending[token][0] is not job:
            return False
        _, targets = self.pending.pop(token)
        try:
            result = job.result()
        except Exception:
            logging.debug('Could not prepare artwork', exc_info=True)
            return
        if result is None:
            return False
        pixels, expires = result
        size = pixels.get_byte_length()
        if size <= 8*1024*1024:
            self.cache[token] = (pixels, expires)
            self.cache_bytes += size
            while self.cache_bytes > 32*1024*1024 or len(self.cache) > 384:
                _, (old, _) = self.cache.popitem(last=False)
                self.cache_bytes -= old.get_byte_length()
        for widget, callback in targets.values():
            self.ready.append((widget, token, pixels, callback))
        if self.ready and not self.delivery:
            self.delivery = GLib.idle_add(self._deliver)
        return False

    def _deliver(self):
        deadline = time.perf_counter() + .003
        while self.ready:
            try:
                self._apply_pixels(*self.ready.popleft())
            except Exception:
                logging.exception('Artwork listener failed')
            if time.perf_counter() >= deadline:
                return True
        self.delivery = 0
        return False

    def close(self):
        self.closed = True
        if self.delivery:
            GLib.source_remove(self.delivery)
            self.delivery = 0
        self.pending.clear()
        self.ready.clear()
        self.cache.clear()
        self.cache_bytes = 0
        for pool in (self.thumbnails, self.pool):
            pool.shutdown(wait=False, cancel_futures=True)

    def _fetch(self, token, resolve_url=None):
        """Decode disk hits and new downloads off the GTK thread."""
        url, size, radius = token[:3]
        name = hashlib.sha256(repr(token).encode()).hexdigest() + '.png'
        path = self.folder / name
        try:
            if not path.exists() or time.time() - path.stat().st_mtime > 86400:
                if resolve_url is not None:
                    url = resolve_url(url)
                    if not url:
                        return
                if url.startswith('https://'):
                    source = None
                    candidates = still_candidates(url, max(1200, size*2)) if ('original-v1' in token or 'spotify-original-v2' in token) else [url]
                    for candidate in candidates:
                        if self.closed:
                            return
                        try:
                            with urllib.request.urlopen(candidate, timeout=7) as response:
                                raw = response.read(15_000_001)
                            if len(raw)>15_000_000:
                                continue
                            item = Image.open(io.BytesIO(raw))
                            if item.width*item.height>20_000_000:
                                continue
                            item.load()
                            # Some CDNs return a tiny placeholder with HTTP 200.
                            # Retain the real larger response rather than stretching it.
                            if source is None or min(item.size)>min(source.size):
                                source = item
                            if min(item.size)>=size:
                                break
                        except (OSError, ValueError, Image.DecompressionBombError):
                            continue
                    if source is None:
                        return
                elif url.startswith('file://') and urlparse(url).netloc in ('', 'localhost'):
                    local = Path(unquote(urlparse(url).path))
                    if local.stat().st_size > 5_000_000:
                        raise ValueError('Artwork too large')
                    source = Image.open(local)
                else:
                    source = Image.open(self.placeholder)
                source = ImageOps.exif_transpose(source).convert('RGBA')
                if 'aspect-v1' in token:
                    # Artist portraits keep their real proportions, without
                    # square padding or a thumbnail crop before composition.
                    source.thumbnail((size,size),Image.Resampling.LANCZOS)
                    image = source
                else:
                    height = round(size*9/16) if 'wide-v1' in token else size
                    if 'youtube-square-v1' in token and source.width>source.height:
                        if source.width*3==source.height*4:
                            band=round(source.height/8)
                            source=source.crop((0,band,source.width,source.height-band))
                        image=ImageOps.fit(source,(size,size)).filter(ImageFilter.GaussianBlur(size/18))
                        face=ImageOps.contain(source,(size,size),Image.Resampling.LANCZOS)
                        image.alpha_composite(face,((size-face.width)//2,(size-face.height)//2))
                    else:
                        image = (ImageOps.pad if 'original-v1' in token else ImageOps.fit)(source, (size, height), Image.Resampling.LANCZOS)
                    mask = Image.new('L', (size*3, height*3))
                    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size*3 - 1, height*3 - 1), radius*3, fill=255)
                    mask = mask.resize((size,height),Image.Resampling.LANCZOS)
                    image.putalpha(mask)
                temp = path.with_suffix(f'.{threading.get_ident()}.next.png')
                image.save(temp,compress_level=2)
                temp.replace(path)
                # Reuse the RGBA buffer instead of decoding our own PNG again.
                pixels = GdkPixbuf.Pixbuf.new_from_bytes(
                    GLib.Bytes.new(image.tobytes()), GdkPixbuf.Colorspace.RGB, True,
                    8, image.width, image.height, image.width*4)
            else:
                pixels = GdkPixbuf.Pixbuf.new_from_file(str(path))
            return pixels, path.stat().st_mtime + 86400
        except (OSError, ValueError, GLib.Error, Image.DecompressionBombError):
            return None

    @staticmethod
    def _apply_pixels(widget, token, pixels, on_loaded):
        if widget and getattr(widget,'_art_token',None) == token:
            widget.set_from_pixbuf(pixels)
            if on_loaded:
                on_loaded(pixels)
        return False
