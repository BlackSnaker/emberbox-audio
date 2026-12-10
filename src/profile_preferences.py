"""Private profile choices and a resumable source-owned listening session."""
from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile

from listening_queue import SOURCES, track


class ProfilePreferences:
    def __init__(self,path):
        self.path=Path(path);self.sources={};self.revision=0
        try:
            if self.path.stat().st_size>2_000_000:return
            data=json.loads(self.path.read_text())
            for source in SOURCES:
                value=data.get(source,{})
                if not isinstance(value,dict):continue
                entries=value.get('pins',[])
                pins=[self.album(item) for item in entries[:6] if isinstance(item,dict)] if isinstance(entries,list) else []
                hidden=value.get('hidden',[])
                self.sources[source]={'pins':[item for item in pins if item],
                    'hidden':[str(name)[:300] for name in hidden[:200] if isinstance(name,str)] if isinstance(hidden,list) else [],
                    'daily_mix':self.daily_mix(source,value.get('daily_mix')),
                    'resume':self.session(source,value.get('resume',{}))}
        except (OSError,ValueError,TypeError,AttributeError):pass

    @staticmethod
    def album(item):
        if not isinstance(item,dict) or not item.get('title'):return None
        return {key:str(item.get(key) or '')[:500] for key in
                ('id','uri','title','name','artist','kind','image','songUri','songId','songKind')}

    @staticmethod
    def session(source,value):
        if not isinstance(value,dict):return {}
        item=track(value.get('track'),source)
        if not item or item['kind']=='episode':return {}
        try:position=max(0,min(item['duration_ms']/1000,float(value.get('position',0))))
        except (ValueError,TypeError,OverflowError):return {}
        if not math.isfinite(position):return {}
        queue=value.get('queue',[])
        queue=[clean for raw in queue[:100] if (clean:=track(raw,source))] if isinstance(queue,list) else []
        return {'track':item,'position':position,'queue':queue}

    @staticmethod
    def daily_mix(source,value):
        if not isinstance(value,dict) or not isinstance(value.get('items'),list):return {}
        day=value.get('day')
        if not isinstance(day,str) or len(day)!=10:return {}
        items=[item for raw in value['items'][:18] if (item:=track(raw,source)) and item['kind']!='episode']
        seen=value.get('seen')
        seen=[item for raw in seen[-90:] if (item:=track(raw,source)) and item['kind']!='episode'] if isinstance(seen,list) else []
        return {'day':day,'items':items,'seen':seen}

    def clear_daily_mixes(self):
        for source in tuple(self.sources):
            if self.sources[source].get('daily_mix'):
                self.update(source,daily_mix={})

    def state(self,source):
        return deepcopy(self.sources.get(source,{'pins':[],'hidden':[],'resume':{}}))

    def update(self,source,**values):
        if 'resume' in values:values['resume']=self.session(source,values['resume'])
        if 'daily_mix' in values:values['daily_mix']=self.daily_mix(source,values['daily_mix'])
        state=self.state(source);state.update(values)
        previous=self.sources.get(source)
        self.sources[source]=state
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            with tempfile.NamedTemporaryFile(mode='w',dir=self.path.parent,prefix='.profile-',delete=False) as handle:
                temporary=Path(handle.name)
                json.dump(self.sources,handle,ensure_ascii=False)
            try:temporary.replace(self.path)
            finally:temporary.unlink(missing_ok=True)
        except OSError:
            if previous is None:self.sources.pop(source,None)
            else:self.sources[source]=previous
            return False
        self.revision+=1
        return True

    def toggle_pin(self,source,item):
        album=self.album(item)
        if not album:return False
        pins=self.state(source)['pins']
        match=lambda entry:(entry['id'] or entry['songUri'] or entry['title'])==(album['id'] or album['songUri'] or album['title'])
        if any(match(entry) for entry in pins):pins=[entry for entry in pins if not match(entry)]
        elif len(pins)<6:pins.append(album)
        else:return False
        return self.update(source,pins=pins)

    def hide_artist(self,source,name,hidden=True):
        names=self.state(source)['hidden'];key=name.casefold().strip()
        names=[name for name in names if name.casefold().strip()!=key]
        if hidden and key:names.append(str(name)[:300])
        return self.update(source,hidden=names[-200:])
