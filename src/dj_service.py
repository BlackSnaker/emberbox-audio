"""A source-aware personal DJ shared by the room and its existing music queue."""
from concurrent.futures import ThreadPoolExecutor
import re,threading,time
from dataclasses import replace
from gi.repository import GLib
from paths import CONFIG_DIR
from source_picker import text,RU
from music_library import snapshot,NAMES
from dj_intent import Intent,choice_number
from dj_reply import playlist_question,reply,summary,spoken_reply
from dj_memory import ListeningMemory
from dj_brain import LocalBrain
from dj_catalog import DJCatalog,PlaylistChoices,rank,title_key
from dj_setup import ready,prepare,ROOT
from dj_voice import DJVoice
from profile_preferences import ProfilePreferences
from listening_queue import LIMIT, track, matches, genre_labels

MOOD_LABEL={
 'any':('Your own wavelength','На твоей частоте'),'relax':('On a softer frequency','На мягких частотах'),
 'focus':('Room to concentrate','Пространство для мыслей'),'energy':('Sparks in every beat','Искры в каждом такте'),
 'happy':('A little more sunshine','Солнечные ноты'),'romance':('A little closer','Тепло между строк'),
 'party':('Where rhythm lives','Там, где живёт ритм'),'melancholy':('A feeling between the notes','Чувства между нотами'),
 'discover':('Somewhere you have not been','Знакомые чувства. Новые имена.')}


class DJService:
    def __init__(self,music):
        self.music=music;self.host=music.host
        self.memory=ListeningMemory(CONFIG_DIR/'dj-preferences.json')
        self.profile_preferences=ProfilePreferences(CONFIG_DIR/'listening-profile.json')
        self.discoveries=[];self.discovery_key=None;self.discovery_busy=False;self.discovery_error=''
        self.bookmark_at=0.;self.resume_timer=0
        if not self.memory.path.exists():self.memory.settings['language']='ru' if RU else 'en'
        self.brain=LocalBrain();self.catalog=DJCatalog(music)
        self.voice=DJVoice(self.host,self.voice_event,lambda value:self.ask(value))
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='ember-dj')
        self.setup_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='ember-dj-setup')
        self.save_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='ember-dj-memory')
        self.listeners=[];self.closed=False;self.generation=0;self.cancelled=threading.Event()
        self.source=self.host.source;self.intents={};self.last_wishes={};self.last_request={};self.choices=();self.items=[];self.prompt='';self.partial=''
        self.phase='welcome';self.error='';self.intro='';self.mix_intro='';self.understood='';self.engine='';self.models=[];self.probed=False
        self.busy=False;self.session=False;self.played=set();self.refill_after=0.;self.refilling=False
        self.setup_kind='';self.setup_phase='';self.setup_fraction=0.;self.setup_stop=threading.Event()
        self.save_busy=False;self.last_save=0.;self.last_track=''
        self.timer=GLib.timeout_add(500,self.poll)

    def subscribe(self,callback):
        self.listeners.append(callback)
        return lambda:self.listeners.remove(callback) if callback in self.listeners else None

    def changed(self):
        if not self.closed:
            for callback in tuple(self.listeners):callback()

    @property
    def language(self):return 'ru' if self.memory.settings.get('language')=='ru' else 'en'

    def enable_memory(self):
        if not self.memory.settings['enabled']:
            self.memory.settings['enabled']=True;self.memory.dirty=True

    def activate(self):
        self.enable_memory()
        if not self.probed:
            self.probed=True;future=self.pool.submit(self.brain.models)
            future.add_done_callback(lambda result:GLib.idle_add(self.probe_done,result,priority=GLib.PRIORITY_DEFAULT))
        if self.memory.settings.get('ai') and not self.brain.available.is_set():self.setup_pool.submit(self.brain.warm)
        self.changed()

    def probe_done(self,future):
        if not self.closed:
            try:self.models=future.result()
            except Exception:self.models=[]
            self.changed()
        return False

    def option(self,key,value):
        if key not in ('voice','language','ai','model','nickname'):return
        if key=='language':self.voice.cancel()
        self.memory.settings[key]=value;self.memory.dirty=True;self.changed()

    def cancel(self):
        self.generation+=1;self.cancelled.set();self.cancelled=threading.Event()
        self.busy=self.refilling=False;self.voice.cancel()

    def play_taste(self,mood='any'):
        self.ask('',taste=True,mood=mood)

    def refresh(self):
        intent=self.intents.get(self.host.source)
        if self.busy or self.choices or not intent:return
        if intent.mode=='taste':self.play_taste(intent.mood)
        else:self.ask(self.last_request.get(self.host.source,''),repeat=intent)

    def ask(self,prompt,*,taste=False,mood='any',repeat=None):
        prompt=str(prompt).strip()[:500]
        if (not prompt and not taste) or self.closed:return
        if self.source!=self.host.source:self.switch_source()
        choice=None
        if self.choices and not taste and not repeat:
            number=choice_number(prompt)
            if number is not None:
                if not 1<=number<=len(self.choices):
                    self.prompt=prompt;self.changed();return
                choice=replace(self.last_wishes[self.source],playlist_id=self.choices[number-1][0])
        self.choices=()
        self.cancel();self.prompt=prompt;self.partial='';self.error='';self.intro='';self.understood='';self.phase='understand';self.busy=True
        source=self.host.source;generation=self.generation;cancelled=self.cancelled
        if source=='vk-music':
            self.busy=False;self.phase='empty'
            self.error=text('Use the VK Music website to explore recommendations.',
                            'Рекомендации VK Музыки доступны на её сайте.')
            self.changed();return
        previous=self.intents.get(source)
        if re.search(r'^(?:нет|не то|именно|(?:я )?имела? в виду|i meant|no|от|в исполнении|группы|by)\b',prompt,re.I):
            previous=self.last_wishes.get(source,previous)
        previous_played=set(self.played)
        settings=dict(self.memory.settings)
        favorites=tuple(dict(item,_favorite=True) for item in self.music.favorites.items.values()
                        if item.get('source')==source and item.get('kind')!='episode') if taste else ()
        alive=lambda:not self.closed and not cancelled.is_set() and source==self.host.source
        def progress(phase):GLib.idle_add(self.progress,generation,phase,priority=GLib.PRIORITY_DEFAULT)
        def build():
            if taste:
                mood_key=mood if mood in ('relax','focus','energy') else 'any'
                intent=Intent(mode='taste',mood=mood_key,familiarity=.46,
                              caption=text(*MOOD_LABEL[mood_key]) if mood_key!='any' else text('Made for you','Для тебя'))
                engine='taste'
            elif repeat:intent,engine=repeat,'local'
            elif choice:intent,engine=choice,'local'
            else:
                intent,engine=self.brain.interpret(prompt,previous,settings.get('ai',True),settings.get('model','qwen3.5:2b'),alive)
            if not alive():raise InterruptedError('cancelled')
            if intent.action=='clarify':return intent,engine,[],[]
            if intent.action!='mix':return intent,engine,[],[]
            def affinities():
                affinity=self.memory.artist_affinity(source)
                if taste:
                    weights={}
                    for item in favorites:
                        artist=item.get('artist','').casefold().strip()
                        if artist:weights[artist]=min(8,weights.get(artist,0)+3)
                    for artist,weight in weights.items():affinity[artist]=affinity.get(artist,0)+weight
                hidden={name.casefold().strip() for name in self.profile_preferences.state(source)['hidden']}
                return {name:weight for name,weight in affinity.items() if name not in hidden}
            affinity=affinities()
            # Late catalogue results remain in the single-flight cache. Keep
            # waiting in this worker, with cancellation, rather than asking the
            # listener to retype the wish or rerunning the language model.
            for attempt in range(3):
                had_anchors=any(weight>0 for weight in affinity.values())
                if intent.target_kind=='daily':
                    from datetime import date
                    daily=self.profile_preferences.state(source).get('daily_mix') or {}
                    values=daily.get('items',[]) if daily.get('day')==date.today().isoformat() else []
                    intent=replace(intent,query=text('Daily playlist','Плейлист дня'))
                    recent=[];warnings=[] if values else ['no-daily']
                else:values,recent,warnings=self.catalog.collect(source,intent,affinity,alive,progress)
                if not alive():raise InterruptedError('cancelled')
                resolved=next((v.get('_requested_artist') for v in values if v.get('_requested_artist')),None)
                if resolved:intent=replace(intent,artists=(resolved,),mode='artist')
                elif intent.mode=='lookup' and intent.target_kind=='auto' and values:
                    if any(title_key(v.get('title'))==title_key(intent.query) for v in values):
                        intent=replace(intent,target_kind='track')
                self.memory.import_recent(source,recent)
                profile=self.memory.profile(source);affinity=affinities()
                if taste and attempt==0 and not had_anchors and any(weight>0 for weight in affinity.values()):
                    continue
                if taste:
                    heard=[item for item in profile.values() if item.get('listen',0)>0 or item.get('vote',0)>0]
                    values=[*values,*favorites,*heard]
                continuing_artist=bool(intent.mode=='artist' and previous and previous.mode=='artist' and intent.artists==previous.artists)
                exclude=previous_played if intent.mode not in ('artist','lookup','playlist') or continuing_artist else set()
                values=self.allowed(source,values)
                selected=rank(values,source,intent,profile,affinity,exclude,seed=str(generation)+prompt)
                if not selected and exclude:
                    current=self.music.book.current(source) or {}
                    selected=rank(values,source,intent,profile,affinity,{current.get('uri','')},seed=str(generation)+prompt)
                if selected or 'pending' not in warnings:break
            return intent,engine,selected,warnings
        future=self.pool.submit(build)
        future.add_done_callback(lambda result:GLib.idle_add(self.built,generation,source,result,priority=GLib.PRIORITY_DEFAULT))
        self.changed()

    def progress(self,generation,phase):
        if generation==self.generation and not self.closed:self.phase=phase;self.changed()
        return False

    def built(self,generation,source,future):
        if self.closed or generation!=self.generation or source!=self.host.source:return False
        self.busy=False
        try:intent,engine,items,warnings=future.result()
        except InterruptedError:return False
        except Exception:
            self.phase='error';self.error=text('The source did not return a mix. Check its connection and try again.',
                'Источник не вернул подборку. Проверь подключение и попробуй ещё раз.');self.changed();return False
        self.engine=engine
        if intent.action=='clarify':
            self.phase='clarify';self.intro=intent.question;self.understood=''
            self.changed();return False
        if intent.action!='mix':self.command(intent.action);return False
        taste=intent.mode=='taste'
        self.last_wishes[source]=intent
        self.understood='' if taste else summary(intent)
        if not items:
            self.phase='empty'
            self.error=text('No matching playable tracks were found. Try a different wish or connect your library.',
                'Подходящие доступные треки не нашлись. Попробуй другое пожелание или подключи медиатеку.')
            if 'pending' in warnings:self.error=text('The source is still responding. Results are being cached; try your wish again shortly.',
                'Источник ещё отвечает. Сохраняю результаты в кэш — повтори пожелание чуть позже.')
            elif 'no-daily' in warnings:
                self.error=text('Open For You in Collection to prepare today’s playlist.',
                                'Открой «Для тебя» в коллекции, чтобы собрать сегодняшний плейлист.')
            elif options:=next((w.options for w in warnings if isinstance(w,PlaylistChoices)),None):
                self.phase='clarify';self.error='';self.choices=options
                self.intro=playlist_question(intent.query,options)
            elif 'playlist-unsupported' in warnings:
                self.error=text('This source cannot look up playlists by name. Ask for a track or genre.',
                                'У этого источника нет поиска плейлистов по названию. Попроси трек или жанр.')
            elif 'source-unavailable' in warnings:
                self.error=text('The source did not respond. Check the connection and try again.',
                                'Источник не ответил. Проверь подключение и повтори просьбу.')
            elif intent.mode=='playlist':
                self.error=text(f'No playable playlist named “{intent.query}” here. Check the name and source.',
                                f'Не нашла доступный плейлист «{intent.query}». Проверь название и источник.')
            elif intent.target_kind=='track':
                self.error=text('No matching recording. Try the title and artist together.',
                                'Не нашла нужную запись. Уточни название и исполнителя.')
            elif intent.instrumental is True:self.error=text('No clearly labelled instrumental versions were found. Try an artist or genre.',
                'Не нашлись явно обозначенные инструментальные версии. Попробуй указать исполнителя или жанр.')
            elif taste:self.error=text('Listen to some music or add tracks to Favourites to give your mix a starting point.',
                'Послушай немного музыки или добавь треки в избранное, чтобы было из чего собрать подборку.')
            self.changed();return False
        if intent.mode=='playlist':
            book=self.music.saved_book or self.music.book
            pending=sum(item.get('origin')!='dj' for _,item in book.upcoming(source))
            room=LIMIT-pending-int(bool(book.current(source)))
            if room<len(items):
                items=items[:max(0,room)]
                warnings.append('playlist-limit')
        if not self.music.play_dj(items):
            self.phase='error';self.error=text('The queue is full. Free a little space for the DJ.',
                'Очередь заполнена. Освободи немного места для DJ.');self.changed();return False
        self.last_request[source]=self.prompt
        self.intents[source]=intent
        self.items=items;self.played={v['uri'] for v in items};self.source=source;self.session=True
        self.refill_after=time.monotonic()+15;self.phase='playing'
        self.intro=text('A mix shaped by what you listen to and save. Use the reactions to tune the next one.',
            'Подборка по тому, что ты слушаешь и сохраняешь. Реакции помогут точнее собрать следующую.') if taste else reply(intent,items,NAMES[source])
        self.mix_intro=self.intro if intent.mode in ('mix','taste') else ''
        if 'playlist-limit' in warnings:
            self.intro+=text(' Only part of the playlist fits in the queue.',
                             ' В очередь поместилась только часть плейлиста.')
        if not taste and self.memory.settings.get('voice') and ready('voice',self.language):
            self.voice.launch('speak',self.language,spoken_reply(intent,items,self.language))
        self.changed();return False

    def state(self):
        value=snapshot(self.host);source=self.host.source
        if value.get('kind')=='episode' or source=='vk-music':
            return {**value,'valid':False}
        if not value.get('uri') and value.get('id') and source in ('spotify','apple-music','youtube','yandex-music'):
            ident=str(value['id'])
            prefix={'spotify':'spotify:track:','apple-music':'apple:'+('library-songs:' if ident.startswith('i.') else 'songs:'),
                    'youtube':'youtube:','yandex-music':'yandex:track:'}[source]
            value['uri']=prefix+ident
        current=self.music.book.current(source)
        if current and matches(current,value):
            value['genres']=genre_labels(current)
        value.update(image=self.host.art_url or '',album=self.host.album.get_text())
        return value

    def allowed(self,source,values):
        hidden={name.casefold().strip() for name in self.profile_preferences.state(source)['hidden']}
        return [item for item in values if item.get('artist','').casefold().strip() not in hidden]

    def prepare_discoveries(self,refresh=False):
        source=self.host.source
        if source=='vk-music' or self.closed or self.discovery_busy:return
        affinity=self.memory.artist_affinity(source)
        favorites=tuple(self.music.favorites.items.values())
        for item in favorites:
            if item.get('source')==source:
                artist=item.get('artist','').casefold().strip()
                if artist:affinity[artist]=affinity.get(artist,0)+3
        hidden={name.casefold().strip() for name in self.profile_preferences.state(source)['hidden']}
        affinity={name:weight for name,weight in affinity.items() if weight>0 and name not in hidden}
        key=(source,tuple((name,round(weight,1)) for name,weight in sorted(affinity.items())),tuple(sorted(hidden)))
        if not refresh and key==self.discovery_key:return
        self.discovery_key=key;self.discovery_busy=True;self.discovery_error=''
        profile=self.memory.profile(source)
        exclude={item['uri'] for item in favorites if item.get('source')==source}
        exclude.update(item.get('uri','') for item in profile.values() if item.get('listen',0)>0)
        alive=lambda:not self.closed and self.host.source==source
        def build():
            if not affinity:return []
            values,_,warnings=self.catalog.collect(source,Intent(mode='taste'),affinity,alive)
            if not values and 'pending' in warnings:
                values,_,_=self.catalog.collect(source,Intent(mode='taste'),affinity,alive)
            # Only service-grounded neighbours qualify as new discoveries.
            values=[item for item in values if item.get('_dj_related')]
            return rank(self.allowed(source,values),source,Intent(mode='taste',familiarity=.2),
                        profile,affinity,exclude,limit=6,seed=str(time.time()))
        def complete(result):
            if self.closed:return False
            self.discovery_busy=False
            if self.host.source==source and self.discovery_key==key:
                try:self.discoveries=result.result()
                except Exception:
                    self.discoveries=[];self.discovery_error=text('The source could not return discoveries. Try again.',
                        'Источник не вернул открытия. Попробуй ещё раз.')
            else:self.discoveries=[];self.discovery_key=None
            self.changed()
            if self.host.source!=source and not self.closed:self.prepare_discoveries()
            return False
        future=self.pool.submit(build)
        future.add_done_callback(lambda result:GLib.idle_add(complete,result))
        self.changed()

    def remember_position(self):
        if self.music.loading or not self.host.playing:return
        state=self.state()
        item=track(dict(state,duration_ms=round(state.get('duration',0)*1000)),self.host.source)
        if not item or not state.get('valid') or item['kind']=='episode':return
        position=state.get('position',0)
        if position<2 or position>=item['duration_ms']/1000-2:return
        queue=[]
        if self.music.book.active==self.host.source:
            current=self.music.book.current(self.host.source)
            if current and matches(current,state):
                item={**current,'image':item['image'] or current.get('image','')}
            queue=[item,*[v for _,v in self.music.book.upcoming(self.host.source)]][:100]
        self.profile_preferences.update(self.host.source,resume={'track':item,'position':position,'queue':queue})

    def resume_listening(self):
        source=self.host.source
        bookmark=self.profile_preferences.state(source)['resume']
        if not bookmark or self.closed or self.resume_timer:return
        item=bookmark['track']
        if matches(item,self.state()):
            if not self.host.playing:self.host.on_action(None,'toggle')
            return
        self.music.play_now(item,context=bookmark['queue'] or None)
        generation=self.music.play_generation;deadline=time.monotonic()+25
        def seek():
            if (self.closed or self.host.source!=source or self.music.play_generation!=generation
                    or time.monotonic()>deadline or self.music.error):
                self.resume_timer=0;return False
            if self.music.loading or not matches(item,self.state()):return True
            self.host.seek_to(bookmark['position'])
            self.resume_timer=0;return False
        self.resume_timer=GLib.timeout_add(200,seek)

    def feedback(self,vote):
        current=self.state()
        if current.get('valid'):
            self.memory.record(self.host.source,current,'like' if vote>0 else 'dislike')
            self.intro=text('Remembered for your Ember DJ mixes.','Запомнила для твоих подборок Ember DJ.')
            if vote<0:self.next()
            self.changed()

    def next(self):
        current=self.state()
        if current.get('valid'):self.memory.record(self.host.source,current,'skip')
        if self.music.book.active==self.host.source:self.music.step(1)
        else:self.host.on_action(None,'next')

    def command(self,action):
        self.phase='playing' if self.session else 'welcome'
        if action in ('like','dislike'):self.feedback(1 if action=='like' else -1)
        elif action=='next':self.next()
        elif action=='pause':
            if self.host.playing:self.host.on_action(None,'toggle')
        elif action=='resume':
            if not self.host.playing:self.host.on_action(None,'toggle')
        self.changed()

    def stop(self):
        self.cancel();self.choices=();self.session=False;self.phase='welcome'
        self.items=[];self.prompt=self.partial=self.intro=self.error=self.understood=''
        self.music.clear_dj(self.source);self.changed()

    def switch_source(self):
        previous=self.source;self.cancel();self.choices=();self.session=False;self.items=[]
        self.prompt=self.partial=self.intro=self.error=self.understood=''
        self.discoveries=[];self.discovery_key=None
        self.source=self.host.source;self.phase='welcome';self.music.clear_dj(previous);self.changed()

    def play_item(self,item):
        source=self.host.source
        for index,value in enumerate(self.music.book.queues[source]):
            if value.get('uri')==item.get('uri') and value.get('origin')=='dj':
                self.music.start(index);self.session=True;self.source=source;self.changed();return
        self.music.play_dj([item]);self.session=True;self.source=source;self.changed()

    def forget(self):
        self.choices=();self.last_wishes.clear();self.last_request.clear();self.intents.clear()
        self.memory.clear();self.profile_preferences.clear_daily_mixes();self.catalog.cache.clear();self.discoveries=[];self.discovery_key=None
        self.intro=text('A fresh start. Tell me what you would like to hear.',
            'Начнём с чистого листа. Расскажи, что хочется послушать.');self.changed()

    def poll(self):
        if self.closed:return False
        now=time.monotonic()
        if not self.busy and self.brain.process and now-self.brain.last_use>30:self.brain.park()
        if self.source!=self.host.source:
            self.switch_source()
        if self.memory.settings.get('enabled'):
            try:self.memory.observe(self.host.source,self.state(),now)
            except (AttributeError,ValueError,KeyError):pass
            if now-self.bookmark_at>5:
                self.bookmark_at=now;self.remember_position()
        if self.memory.dirty and not self.save_busy and now-self.last_save>3:
            self.save_busy=True;self.last_save=now;future=self.save_pool.submit(self.memory.save)
            future.add_done_callback(lambda result:GLib.idle_add(self.saved,result))
        current=self.music.book.current(self.source)
        track_key=(self.music.book.active,current.get('uri') if current else '',self.host.playing)
        if track_key!=self.last_track:self.last_track=track_key;self.changed()
        if self.session and not self.busy:
            current=self.music.book.current(self.source)
            if self.music.book.active!=self.source or current and current.get('origin')!='dj':
                self.session=False;self.music.clear_dj(self.source);self.changed()
            elif current:
                pending=[v for _,v in self.music.book.upcoming(self.source) if v.get('origin')=='dj']
                if len(pending)<=3 and now>=self.refill_after:self.refill()
        return True

    def saved(self,future):
        self.save_busy=False
        try:future.result()
        except OSError:pass
        return False

    def refill(self):
        intent=self.intents.get(self.source)
        if intent is None or intent.mode in ('taste','playlist') or intent.target_kind=='track':return
        source=self.source;generation=self.generation;cancelled=self.cancelled;exclude=set(self.played)
        self.busy=self.refilling=True;self.refill_after=time.monotonic()+60
        alive=lambda:not self.closed and not cancelled.is_set() and source==self.host.source
        def build():
            affinity=self.memory.artist_affinity(source)
            values,_,_=self.catalog.collect(source,intent,affinity,alive)
            values=self.allowed(source,values)
            selected=rank(values,source,intent,self.memory.profile(source),affinity,exclude,seed=str(time.time()))
            if not selected and intent.mode=='artist':
                current=self.music.book.current(source) or {}
                selected=rank(values,source,intent,self.memory.profile(source),affinity,
                    {current.get('uri','')},seed=str(time.time()))
            return selected
        future=self.pool.submit(build)
        def done(result):
            if self.closed or generation!=self.generation or source!=self.host.source:return False
            self.busy=self.refilling=False
            try:items=result.result()
            except Exception:items=[]
            if items:
                self.music.extend_dj(items,before_pending=intent.mode=='artist');self.played.update(v['uri'] for v in items)
                self.items=(self.items+items)[-40:]
            self.changed();return False
        future.add_done_callback(lambda result:GLib.idle_add(done,result,priority=GLib.PRIORITY_DEFAULT))
        self.changed()

    def voice_event(self,event,data):
        if event=='level':return  # The animation samples DJVoice.level on its own clock.
        if event=='partial':self.partial=data.get('text','')
        elif event=='voice-error':self.error=text('Could not hear that. Try the microphone again or type your wish.',
            'Не удалось расслышать. Попробуй ещё раз или напиши пожелание.')
        self.changed()

    def microphone(self):
        if self.voice.mode=='listen':
            if self.voice.phase=='preparing-voice':self.voice.cancel();self.changed()
            else:self.voice.stop_listening()
            return
        if not ready('voice',self.language):self.setup('voice');return
        self.partial='';self.error='';self.voice.launch('listen',self.language);self.changed()

    def setup(self,kind):
        if self.setup_kind:return
        self.voice.cancel();self.setup_kind=kind;self.setup_phase='download';self.setup_fraction=0.;self.error=''
        self.setup_stop=threading.Event();language=self.language
        def progress(phase,fraction):
            GLib.idle_add(self.setup_progress,phase,fraction,priority=GLib.PRIORITY_DEFAULT)
        def install():
            try:return prepare(kind,language,progress,self.setup_stop)
            except InterruptedError:raise
            except Exception as error:
                try:
                    ROOT.mkdir(parents=True,exist_ok=True,mode=0o700)
                    log=ROOT/'setup.log'
                    with log.open('a') as stream:stream.write('\n'+type(error).__name__+': '+str(error)[:1000]+'\n')
                    log.chmod(0o600)
                except OSError:pass
                raise
        future=self.setup_pool.submit(install)
        future.add_done_callback(lambda result:GLib.idle_add(self.setup_done,result,priority=GLib.PRIORITY_DEFAULT))
        self.changed()

    def setup_progress(self,phase,fraction):
        if not self.closed and self.setup_kind:self.setup_phase=phase;self.setup_fraction=fraction;self.changed()
        return False

    def setup_done(self,future):
        kind=self.setup_kind;self.setup_kind=''
        try:
            future.result();self.error=''
            self.intro=text('Voice is ready. Press the microphone to say your wish.','Голос готов. Нажми микрофон и скажи своё пожелание.') if kind=='voice' else text('Local AI is ready. Tell me what you would like to hear.','Локальный ИИ готов. Расскажи, что хочется послушать.')
        except InterruptedError:pass
        except Exception:self.error=text('Could not prepare the DJ. Check the connection and retry; details are in the private setup log.',
            'Не удалось подготовить DJ. Проверь сеть и повтори; подробности — в приватном журнале установки.')
        self.changed();return False

    def close(self):
        if self.closed:return
        self.remember_position()
        if self.resume_timer:GLib.source_remove(self.resume_timer);self.resume_timer=0
        self.closed=True;self.cancel();self.setup_stop.set();self.voice.close();self.brain.close();self.catalog.close()
        GLib.source_remove(self.timer)
        try:self.memory.save()
        except OSError:pass
        self.listeners.clear()
        for pool in (self.pool,self.setup_pool,self.save_pool):pool.shutdown(wait=False,cancel_futures=True)
