"""Private local catalogue. Audio files are read, never modified or uploaded."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import threading
from PIL import Image, ImageOps
from paths import CONFIG_DIR

EXTENSIONS = frozenset(('.mp3','.flac','.wav','.m4a','.aac','.ogg','.opus','.aiff','.aif','.wma','.ape','.alac','.mka'))
LIMIT = 10000
PRESETS = next((base / 'assets' / 'local-covers' for base in
                (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent)
                if (base / 'assets' / 'local-covers').is_dir()),
               Path(__file__).resolve().parent.parent / 'assets' / 'local-covers')


def identifier(path):
    return hashlib.sha256(os.fsencode(str(path))).hexdigest()


def audio_path(value):
    path = Path(value).expanduser().resolve()
    if path.suffix.lower() not in EXTENSIONS or not path.is_file():
        raise ValueError('Audio file is missing or unsupported / Аудиофайл отсутствует или не поддерживается')
    return path


class LocalLibrary:
    def __init__(self, folder=None):
        self.folder = Path(folder) if folder is not None else CONFIG_DIR / 'local-music'
        self.path = self.folder / 'library.json'
        self.lock = threading.RLock()
        self.items = {}
        self.revision = 0
        try:
            if self.path.stat().st_size <= 20_000_000:
                for item in json.loads(self.path.read_text()).get('tracks', [])[:LIMIT]:
                    if (isinstance(item,dict) and isinstance(item.get('path'),str)
                            and Path(item['path']).is_absolute() and item.get('id') == identifier(item['path'])):
                        self.items[item['id']] = item
        except (OSError,ValueError,TypeError,AttributeError):pass

    def save(self):
        self.folder.mkdir(parents=True,exist_ok=True,mode=0o700)
        temporary=self.path.with_suffix('.next.json')
        temporary.write_text(json.dumps({'tracks':list(self.items.values())},ensure_ascii=False))
        temporary.chmod(0o600);temporary.replace(self.path)
        self.revision += 1

    def get(self, ident):
        with self.lock:
            item = dict(self.items.get(ident) or {})
            if not item:raise ValueError('Track is not in the local library / Трека нет в локальной медиатеке')
            return item

    def import_paths(self, paths):
        added=failed=0;seen=set()
        for value in paths:
            root=Path(value).expanduser()
            if root.is_dir():
                def walk():
                    for folder,_dirs,files in os.walk(root,followlinks=False):
                        for name in sorted(files):yield Path(folder)/name
                candidates=walk()
            else:candidates=iter((root,))
            for candidate in candidates:
                if candidate.suffix.lower() not in EXTENSIONS:continue
                if len(seen)>=LIMIT:break
                try:
                    path=audio_path(candidate);ident=identifier(path)
                    if ident in seen:continue
                    seen.add(ident)
                    with self.lock:
                        if ident in self.items:continue
                        if len(self.items)>=LIMIT:break
                    item=self.read_track(path)
                    with self.lock:self.items[ident]=item
                    added+=1
                except (OSError,ValueError,subprocess.SubprocessError):failed+=1
        with self.lock:self.save()
        return added,failed

    def read_track(self,path):
        tags={};duration=0.;embedded=False;depth=0
        try:
            result=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file',
                '-show_format','-show_streams','-of','json',str(path)],capture_output=True,timeout=12,check=True)
            if len(result.stdout)>2_000_000:raise ValueError('Metadata too large')
            data=json.loads(result.stdout);streams=data.get('streams',[])
            if not any(s.get('codec_type')=='audio' for s in streams):raise ValueError('No audio stream')
            tags={str(k).lower():str(v)[:1000] for k,v in data.get('format',{}).get('tags',{}).items()}
            audio=[s for s in streams if s.get('codec_type')=='audio']
            if len(audio)==1 and audio[0].get('codec_name') in ('flac','alac'):
                raw=str(audio[0].get('bits_per_raw_sample') or audio[0].get('bits_per_sample'))
                if raw in ('8','16','20','24','32'):depth=int(raw)
            for stream in streams:
                if stream.get('codec_type')=='audio':
                    tags={**{str(k).lower():str(v)[:1000] for k,v in stream.get('tags',{}).items()},**tags}
            duration=float(data.get('format',{}).get('duration') or 0)
            if not math.isfinite(duration):duration=0.
            duration=min(86400.,max(0.,duration))
            embedded=any(s.get('disposition',{}).get('attached_pic') for s in streams)
        except FileNotFoundError:pass
        ident=identifier(path);image=''
        if embedded:
            out=self.folder/'embedded'/(ident+'.jpg');out.parent.mkdir(parents=True,exist_ok=True)
            try:
                subprocess.run(['ffmpeg','-v','error','-nostdin','-protocol_whitelist','file','-i',str(path),
                    '-map','0:v:0','-frames:v','1','-vf','scale=1200:1200:force_original_aspect_ratio=decrease',
                    '-y',str(out)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,check=True)
                if out.is_file():image=out.as_uri()
            except (OSError,subprocess.SubprocessError):pass
        if not image:
            for name in ('cover.jpg','folder.jpg','front.jpg','cover.png','folder.png'):
                cover=path.parent/name
                if cover.is_file():
                    try:image=self.copy_cover(cover);break
                    except (OSError,ValueError):pass
        if not image:image=(PRESETS/'amber.png').as_uri()
        def number(key):
            try:return int(tags.get(key,'0').split('/')[0])
            except ValueError:return 0
        album=tags.get('album') or path.parent.name
        artist=tags.get('artist') or tags.get('album_artist') or tags.get('albumartist') or ''
        album_id=identifier(str(path.parent)+'\0'+album)
        return {'source':'local','id':ident,'uri':'local:track:'+ident,'kind':'track','path':str(path),
                'bitDepth':depth,'title':tags.get('title') or path.stem,'artist':artist,'album':album,'album_id':album_id,
                'duration_ms':max(0,int(duration*1000)),'disc':number('disc'),'track':number('track'),
                'image':image,'original_image':image,'composer':tags.get('composer',''),'playable':True}

    def copy_cover(self,path):
        path=Path(path)
        if path.stat().st_size>20_000_000:raise ValueError('Image too large / Изображение слишком большое')
        with Image.open(path) as source:
            if source.width*source.height>30_000_000:raise ValueError('Image too large')
            image=ImageOps.exif_transpose(source).convert('RGB')
            image.thumbnail((1600,1600),Image.Resampling.LANCZOS)
            key=hashlib.sha256(str(image.size).encode()+image.tobytes()).hexdigest()
            dest=self.folder/'covers'/(key+'.jpg');dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():image.save(dest,quality=95)
        return dest.as_uri()

    def set_cover(self,ident,*,path=None,preset=None,album=False):
        if preset is not None and preset not in ('amber','velvet','aurora'):raise ValueError('Unknown cover')
        image=self.copy_cover(path) if path is not None else (PRESETS/(preset+'.png')).as_uri() if preset else None
        with self.lock:
            item=self.get(ident)
            for key,value in self.items.items():
                if key==ident or album and value.get('album_id')==item.get('album_id'):
                    value['image']=image or value.get('original_image','')
            self.save()

    def browse(self,category='home',term='',collection=None,offset=0):
        with self.lock:items=[dict(v) for v in self.items.values()]
        if collection:
            items=[v for v in items if v.get('album_id')==collection['id']]
            items.sort(key=lambda v:(v.get('disc',0),v.get('track',0),v['title'].casefold()))
        elif term:
            words=term.casefold().split()
            items=[v for v in items if all(w in ' '.join(v.get(k,'') for k in ('title','artist','album')).casefold() for w in words)]
        else:items.sort(key=lambda v:(v.get('artist','').casefold(),v.get('album','').casefold(),v.get('disc',0),v.get('track',0),v['title'].casefold()))
        if category=='albums' and not collection:
            albums={}
            for value in items:
                key=value['album_id']
                if key not in albums:albums[key]=dict(id=key,uri='local:album:'+key,kind='album',title=value['album'],artist=value['artist'],image=value['image'],trackCount=0)
                albums[key]['trackCount']+=1
            items=list(albums.values())
        end=offset+200
        return {'items':items[offset:end],'next':end if end<len(items) else None,'total':len(items),'release':collection or {}}
