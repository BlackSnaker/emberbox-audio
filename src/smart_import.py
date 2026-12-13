"""Ordered text-to-catalogue matching for Smart Import."""
import csv
from dataclasses import dataclass
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import tempfile
import time
import unicodedata
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from listening_queue import track

SOURCE = 'apple-music'
LIMIT = 32
TEXT_LIMIT = 12_000
DESCRIPTION_LIMIT = 1200
DESCRIPTION_TIMEOUT = 75
SEPARATOR = re.compile(r'\s+(?:[-–—]|::)\s+')
VERSION = re.compile(r'\b(live|remaster\w*|remix|acoustic|demo|instrumental|radio edit|extended|концерт\w*|ремастер\w*|ремикс\w*|демо)\b', re.I)
VERSION_SUFFIX = re.compile(r'\s*[([]([^\])]+)[\])]\s*$')
FIELD = {'title': ('title','track','song','трек','песня','название','композиция'),
         'artist': ('artist','performer','артист','исполнитель'),
         'album': ('album','альбом')}


@dataclass(frozen=True)
class Request:
    title: str
    artist: str = ''
    album: str = ''
    catalog_id: str = ''
    year: str = ''
    prefer_title_first: bool = False

    @property
    def query(self):
        return ' '.join(filter(None, (self.title, self.artist, self.album)))[:200]

    @property
    def display(self):
        return ' — '.join(filter(None, (self.artist, self.title))) or f'Apple Music · {self.catalog_id}'


def normalize(value):
    decomposed = unicodedata.normalize('NFKD', str(value or '').casefold())
    return re.sub(r'[\W_]+',' ',''.join(c for c in decomposed if not unicodedata.combining(c))).strip()


def clean(value):
    return str(value or '').strip().strip('"“”«»`*_ ').strip()[:180]


def catalog_id(link):
    url = urlsplit(link)
    if url.scheme != 'https' or url.netloc != 'music.apple.com':
        return ''
    match = re.fullmatch(r'/[a-z]{2}/(album|song)/(?:[^/]+/)?(\d{1,20})/?',url.path)
    if not match:
        return ''
    value = parse_qs(url.query).get('i',[''])[0] if match[1]=='album' else match[2]
    return value if re.fullmatch(r'\d{1,20}',value) else ''


def from_mapping(mapping):
    data = {str(k).strip().casefold():v for k,v in mapping.items()}
    parts = {key: next((clean(data[k]) for k in aliases if isinstance(data.get(k),str) and clean(data[k])), '')
             for key,aliases in FIELD.items()}
    year = str(data.get('year') or data.get('год') or '')
    parts['year'] = year if re.fullmatch(r'\d{4}',year) else ''
    return Request(**parts) if parts['title'] else None


def parse_text(value):
    value = value[:TEXT_LIMIT].strip().lstrip('\ufeff')
    if not value:
        return []
    raw = value.removeprefix('```json').removesuffix('```').strip()
    if raw.startswith(('[','{')):
        try:
            rows = json.loads(raw)
        except (ValueError, RecursionError):
            pass
        else:
            if isinstance(rows,dict):
                rows=rows.get('tracks') or rows.get('songs') or [rows]
            if isinstance(rows,list):
                return [item for row in rows[:LIMIT]
                        if (item:=from_mapping(row) if isinstance(row,dict) else line_request(row) if isinstance(row,str) else None)]
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    if lines:
        for separator in ('|','\t',';',','):
            header = lines[0].strip('|').split(separator)
            if set(map(normalize,header)).intersection(FIELD['title']) and separator in lines[0]:
                if separator=='|':
                    mapping = (dict(zip(header,line.strip('|').split('|'))) for line in lines[1:]
                               if not re.fullmatch(r'[|:\- ]+',line))
                else:
                    mapping = csv.DictReader(lines,delimiter=separator,skipinitialspace=True)
                return [item for row in list(mapping)[:LIMIT] if (item:=from_mapping(row))]
    items = []
    structured = any(SEPARATOR.search(line) or re.search(r'https://music\.apple\.com/',line)
                     for line in lines)
    for line in lines:
        if structured and not (SEPARATOR.search(line) or 'https://' in line
                               or re.match(r'^(?:[-*+•]|\d+[.)])\s+',line)):
            continue
        item = line_request(line)
        if item:items.append(item)
        if len(items)>=LIMIT:break
    return items


def line_request(line):
    if re.match(r'^#{1,6}\s|^```|^[-=]{3,}$',line):
        return None
    line = re.sub(r'^(?:\s*[-*+•]|\d+[.)])\s+','',line).strip()
    links = re.findall(r'https://[^\s)>]+',line)
    for link in links:
        try:
            ident = catalog_id(link)
        except ValueError:
            continue
        if ident:return Request('',catalog_id=ident)
    line = re.sub(r'\[([^]]+)\]\(https?://[^)]+\)',r'\1',line)
    line = re.sub(r'<?https?://[^\s>]+>?','',line).strip()
    if not line:
        return None
    parts = SEPARATOR.split(line,maxsplit=1)
    if len(parts)==2 and all(clean(part) for part in parts):
        artist,title = map(clean,parts)
        return Request(title,artist,prefer_title_first=True)
    name = clean(line)
    if not name or len(name.split())>12 or name.endswith((':','!','?')) or not re.search(r'\w',name):
        return None
    return Request(name)


def base_title(value):
    match = VERSION_SUFFIX.search(value)
    while match and VERSION.search(match[1]):
        value = value[:match.start()]
        match = VERSION_SUFFIX.search(value)
    return normalize(value)


def variants(value):
    return {normalize(match) for match in VERSION.findall(value)}


def compare(request,item):
    title,artist = normalize(item['title']),normalize(item['artist'])
    wanted_title,wanted_artist = normalize(request.title),normalize(request.artist)
    reversed_match = request.prefer_title_first and title==wanted_artist and artist==wanted_title
    if reversed_match:
        wanted_title,wanted_artist = wanted_artist,wanted_title
    expected_raw = request.artist if reversed_match else request.title
    exact_title = title==wanted_title
    name_score = 1. if exact_title else .88 if base_title(item['title'])==base_title(expected_raw) else (
        SequenceMatcher(None,title,wanted_title).ratio())
    artist_score = SequenceMatcher(None,artist,wanted_artist).ratio() if wanted_artist else 0.
    if name_score<.6 or wanted_artist and artist_score<.5:
        return 0.,False
    exact_artist = bool(wanted_artist and wanted_artist==artist)
    album_ok = not request.album or normalize(request.album)==normalize(item.get('album'))
    year_ok = not request.year or str(item.get('releaseDate') or '').startswith(request.year)
    edition_ok = variants(item['title'])==variants(expected_raw)
    score=.66*name_score + (.22*artist_score if wanted_artist else 0.) + .06*album_ok + .03*edition_ok + .03*year_ok
    return score, exact_title and exact_artist and album_ok and year_ok and edition_ok


@dataclass
class Match:
    request: Request
    candidates: list
    state: str
    chosen: int = -1


class Resolver:
    def __init__(self, repository, lookup):
        self.repository = repository
        self.lookup = lookup
        self.cache = {}

    def resolve(self, request, *, refresh=False):
        key = request.catalog_id or normalize(request.query)
        if refresh or key not in self.cache:
            if request.catalog_id:
                result=self.lookup('smartImport', action='lookup', id=request.catalog_id)
            else:
                result=self.repository.load(SOURCE,'search',term=request.query)
            if len(self.cache)>=160:self.cache.pop(next(iter(self.cache)))
            items=result.get('items') if isinstance(result,dict) else None
            if not isinstance(items,list):raise ValueError('Unexpected catalogue response')
            self.cache[key]=items[:25]
        scored = []
        seen = set()
        for value in self.cache[key][:25]:
            if not isinstance(value,dict):continue
            item = track(value,SOURCE)
            if not item or item['kind']!='songs' or item['uri'] in seen:continue
            seen.add(item['uri'])
            if request.catalog_id:
                if item['id']==request.catalog_id:return Match(request,[item],'exact',0)
            else:
                score,exact = compare(request,dict(item,releaseDate=value.get('releaseDate')))
                if score:scored.append((score,exact,item))
        scored.sort(key=lambda entry:-entry[0])
        candidates = [item for _,_,item in scored[:5]]
        exact = bool(scored and scored[0][1] and (len(scored)==1 or scored[0][0]-scored[1][0]>.025))
        if not candidates:
            return Match(request,[],'missing')
        return Match(request,candidates,'exact' if exact else 'suggested',0)


MODEL_SCHEMA = {'type':'object','additionalProperties':False,'required':['tracks'],
                'properties':{'tracks':{'type':'array','maxItems':12,'items':{'type':'object',
                'required':['title','artist'],'properties':{'title':{'type':'string'},'artist':{'type':'string'}},
                'additionalProperties':False}}}}


def from_description(brain, description, alive):
    from dj_setup import ready
    def active():
        if not alive():return False
        brain.last_use=time.monotonic()
        return True
    if not active():raise InterruptedError('cancelled')
    messages=[{'role':'system','content':'Suggest real released tracks for the music description. Follow the requested count up to 12, or suggest six when no count is given. Return compact JSON with tracks containing title and artist. Do not invent releases or provide URLs.'},
              {'role':'user','content':description[:DESCRIPTION_LIMIT]}]
    if ready('brain'):
        url,token=brain.native(active)
        response=brain.generate(url+'/v1/chat/completions',{'messages':messages,'stream':False,'temperature':.2,
            'response_format':{'type':'json_object','schema':MODEL_SCHEMA},'max_tokens':460},active,budget=DESCRIPTION_TIMEOUT,token=token)
        content=response['choices'][0]['message']['content']
    else:
        models=[name for name in brain.models() if 'cloud' not in name.casefold()]
        if not models:raise FileNotFoundError('Local model not installed')
        preferred=('qwen3:1.7b','qwen2.5:1.5b','qwen3.5:2b')
        model=next((name for name in preferred if name in models),models[0])
        response=brain.generate('http://127.0.0.1:11434/api/chat',{'model':model,'messages':messages,
            'stream':False,'format':MODEL_SCHEMA,'think':False,'keep_alive':'30s',
            'options':{'num_ctx':1536,'num_predict':460,'num_thread':3}},active,budget=DESCRIPTION_TIMEOUT)
        content=response['message']['content']
    return [request for request in parse_text(content)[:12] if request.artist and request.title]


def share_receipt(value):
    if not isinstance(value, dict):
        return {}
    ident = value.get('id')
    secret = value.get('owner_key')
    if (isinstance(ident, str) and re.fullmatch(r'[0-9a-f]{14}', ident)
            and isinstance(secret, str) and re.fullmatch(r'[0-9a-f]{48}', secret)):
        return {'id': ident, 'owner_key': secret}
    return {}


class PlaylistStore:
    """Atomic local storage of reviewed selections, without the pasted input."""
    def __init__(self,path):
        self.path=Path(path)
        self.playlists=[]
        try:
            if self.path.stat().st_size>3_000_000:return
            values=json.loads(self.path.read_text())
            for value in values[-60:]:
                if not isinstance(value,dict):continue
                items=self.tracks(value.get('items',[]))
                if items:
                    self.playlists.append({'id':str(value['id'])[:40],'title':clean(value['title']),
                        'description':clean(value.get('description')),'items':items,
                        'export':str(value.get('export',''))[:200],
                        'yandex_export':str(value.get('yandex_export',''))[:200],
                        'published':share_receipt(value.get('published'))})
        except (OSError,ValueError,TypeError,KeyError):pass

    @staticmethod
    def tracks(items):
        return [item for value in items[:LIMIT] if (item:=track(value,SOURCE)) and item['kind']=='songs'] if isinstance(items,list) else []

    def write(self,playlists):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,delete=False) as out:
            temporary=Path(out.name)
            try:
                json.dump(playlists,out,ensure_ascii=False)
                out.flush()
                temporary.replace(self.path)
            finally:
                temporary.unlink(missing_ok=True)
        self.playlists=playlists

    def add(self,title,description,items):
        if not clean(title) or not (items:=self.tracks(items)):raise ValueError('Empty playlist')
        playlist={'id':uuid4().hex,'title':clean(title),'description':clean(description),'items':items,'export':'','yandex_export':'','published':{}}
        self.write((self.playlists+[playlist])[-60:])
        return playlist

    def exported(self, ident, result, source=SOURCE):
        field = {SOURCE: 'export', 'yandex-music': 'yandex_export'}[source]
        self.write([dict(value, **{field: result}) if value['id']==ident else value for value in self.playlists])

    def set_published(self, ident, receipt):
        self.write([dict(value, published=share_receipt(receipt)) if value['id']==ident else value
                    for value in self.playlists])
