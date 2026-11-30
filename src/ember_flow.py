"""Bounded two-deck crossfades for Ember's shared queue and vinyl room."""
import json,time
from listening_queue import matches
from source_picker import text
from flow_plans import FlowPlans,duration as plan_duration,configuration


class EmberFlow:
    DURATION=8.
    ALBUM_OVERLAP=1.5
    def __init__(self,music,path):
        self.music=music;self.host=music.host;self.path=path;self.enabled=False;self.closed=False
        self.plans=FlowPlans(path.with_name('flow-transitions.json'))
        self.context=None;self.ready=False;self.busy=False;self.preparing=False;self.attempted=False
        self.beat_sync=True;self.beat_status=None
        self.error='';self.youtube=None;self.apple=None;self.pending_item=None
        self.last_position=None;self.last_time=None;self.mixing_until=0.;self.clock=time.monotonic
        self.quiet_since=None
        self.scene_token=None
        try:
            if path.stat().st_size<4096:
                saved=json.loads(path.read_text());self.enabled=saved.get('enabled') is True
                self.beat_sync=saved.get('beat_sync',True) is True
        except (OSError,ValueError,TypeError,AttributeError):pass

    @property
    def mixing_enabled(self):
        return self.enabled or self.music.album_listening

    @property
    def supported(self):
        h=self.host
        return h.source=='youtube' and h.youtube_mode=='native' or (h.source=='apple-music' and h.apple_mode=='native'
            and getattr(h.apple_web,'state',{}).get('emberFlow') is True)

    @property
    def beats_supported(self):
        h=self.host
        return self.supported and not (h.source=='apple-music' and h.apple_mode=='native'
            and getattr(h.apple_web,'state',{}).get('emberBeatSync') is False)

    @property
    def eq_supported(self):
        return self.supported and self.host.source=='apple-music' and getattr(self.host.apple_web,'state',{}).get('emberFlowEQ') is True

    @property
    def message(self):
        if not self.supported:return text('Available with in-player Apple Music and YouTube','Для встроенных Apple Music и YouTube')
        if not self.mixing_enabled:return text('Gentle blends between tracks','Мягкое смешивание треков')
        karaoke=getattr(getattr(getattr(self.host,'fullscreen',None),'karaoke',None),'audio',None)
        if karaoke and (karaoke.active or karaoke.starting):return text('Flow waits while vocal reduction is on','Flow ждёт, пока включено приглушение вокала')
        if self.error:return self.error
        if self.busy or self.mixing_until>self.clock():
            if self.beat_status:return text('Beats aligned','Биты совмещены')+f" · {self.beat_status['bpm']:g} BPM"
            return text('Two songs, one flow','Две песни — один поток')
        if self.preparing:return text('Preparing the next track','Готовим следующий трек')
        if self.music.book.active!=self.host.source or not self.music.book.upcoming(self.host.source):
            return text('Add a next track to the Ember queue','Добавь следующий трек в очередь Ember')
        current=self.music.book.current(self.host.source);pending=self.music.book.upcoming(self.host.source)
        if self.music.album_listening:return text('Short blends in album order','Короткие переходы по порядку альбома')
        plan=self.plans.for_tracks(current,pending[0][1]) if current and pending else None
        if plan:
            if plan['mode']=='cut':return text('This pair plays without overlap','Эта пара — без смешивания')
            if plan['mode']=='manual':return text(f"Your transition · {plan['seconds']:g} s",f"Твой переход · {plan['seconds']:g} с")
            return text('Ember adapts this transition during playback','Эмбер подбирает переход при воспроизведении')
        return text('Beat sync when the rhythm is clear','Сводим биты, когда ритм распознан') if self.beat_sync and self.beats_supported else text('Layered mix · up to 8 seconds','Сведение · до 8 секунд')

    def set_enabled(self,enabled):
        self.enabled=bool(enabled);self.error='';self.cancel()
        self.save();self.music.changed()

    def set_beat_sync(self,enabled):
        self.beat_sync=bool(enabled);self.cancel();self.save();self.music.changed()

    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        temporary=self.path.with_suffix('.next.json')
        temporary.write_text(json.dumps({'enabled':self.enabled,'beat_sync':self.beat_sync}));temporary.chmod(0o600);temporary.replace(self.path)

    def cancel(self,preserve_apple=False):
        self.context=None;self.ready=self.busy=self.preparing=self.attempted=False;self.pending_item=None
        self.last_position=self.last_time=None;self.mixing_until=0.
        self.quiet_since=None
        self.beat_status=None
        meter=getattr(self.host,'meter',None)
        if meter and hasattr(meter,'set_rhythm'):meter.set_rhythm(None)
        if self.youtube:self.youtube.cancel()
        if self.apple:
            if preserve_apple:self.apple.cancel(preserve=True)
            else:self.apple.cancel()

    def adopt(self,item,duration,extra=0.):
        s=self.music;source=self.host.source;pending=s.book.upcoming(source)
        if not pending or pending[0][1]['entry']!=item['entry']:
            self.cancel();return
        s.book.select(source,pending[0][0]);s.watch.reset();s.started=time.monotonic();s.loading=False
        meter=getattr(self.host,'meter',None)
        if meter and hasattr(meter,'set_rhythm'):meter.set_rhythm(None)
        self.context=None;self.pending_item=None;self.mixing_until=self.clock()+duration+extra+.3;s.changed()

    def tick(self,state):
        if self.closed:return
        h=self.host;s=self.music;source=h.source;now=self.clock()
        album=s.album_listening;enabled=self.mixing_enabled
        if source=='apple-music' and h.apple_mode=='native':
            scene=getattr(h.apple_web,'state',{}).get('spatial',{}).get('scene') or {}
            token=(scene.get('mode'),scene.get('angle') if scene.get('mode')=='speakers' else scene.get('hrtf'))
            if token!=self.scene_token:
                previous=self.scene_token;self.scene_token=token
                if previous is not None:self.cancel();s.changed()
        else:self.scene_token=None
        fast_apple=source=='apple-music' and h.apple_mode=='native' and getattr(h.apple_web,'state',{}).get('spatial',{}).get('fastSwitch') is True
        if (enabled or fast_apple) and self.supported and s.book.active is None and state.get('playing') and not s.loading:
            current=s.book.current(source)
            if current and s.book.upcoming(source) and matches(current,state):
                s.book.active=source;s.watch.reset();s.started=time.monotonic();s.changed()
        karaoke=getattr(getattr(getattr(h,'fullscreen',None),'karaoke',None),'audio',None)
        if not (enabled or fast_apple) or not self.supported or s.book.active!=source or s.loading or (
                karaoke and (karaoke.active or karaoke.starting)):
            if self.context or self.mixing_until or self.busy:self.cancel();s.changed()
            return
        if self.busy:
            # MusicKit can mark its old SDK player paused while its authorized
            # HTML tail continues. Wait for the engine's confirmed promotion.
            try:
                result=self.apple.result()
                if result is None:return
                self.busy=False
                if result.get('started') is not True:raise RuntimeError('Flow did not start')
                self.beat_status=result.get('beatSync');self.adopt(self.pending_item,float(result.get('duration',self.DURATION)),float(result.get('recovery',0)))
            except Exception:
                self.busy=False;self.error=text('The transition was not ready; continuing normally','Переход не готов — продолжаем обычное воспроизведение')
                self.apple.cancel()
            s.changed();return
        if self.mixing_until>now:
            # The 750 ms source snapshot may still describe the outgoing track.
            current=s.book.current(source)
            if current and not matches(current,state):return
            if state.get('playing'):return
        if not state.get('playing'):
            if self.context or self.mixing_until:
                self.cancel(preserve_apple=album and state.get('ended',False));s.changed()
            return
        current=s.book.current(source);pending=s.book.upcoming(source)
        if not current or not pending or not matches(current,state) or state.get('duration',0)<(3 if album else 20):return
        next_item=pending[0][1];plan=None if album else self.plans.for_tracks(current,next_item)
        context=(current['entry'],next_item['entry'],tuple(sorted(plan.items())) if plan else None)
        mixing=not plan or plan['mode']!='cut'
        # Keep the record's tempo and the original timing of short album tracks.
        beats=not album and (plan['beats'] if plan else self.beat_sync) and self.beats_supported
        if self.context!=context:self.cancel();self.context=context;self.error=''
        meter=getattr(h,'meter',None)
        if meter and hasattr(meter,'set_rhythm'):meter.set_rhythm(context[0] if enabled and mixing and (beats and source=='youtube' or plan and plan['mode']=='auto') else None)
        if not mixing and not fast_apple:return
        remaining=state['duration']-state.get('position',0);position=state.get('position',0)
        if self.last_position is not None and abs(position-self.last_position)>max(1.5,now-self.last_time+1.5):
            self.cancel();return
        self.last_position=position;self.last_time=now
        if not self.attempted and (1.5 if album else 7)<remaining and (
                remaining<=max(28.,(plan or {}).get('seconds',8)+24) or fast_apple and position>=1):
            self.attempted=True;self.preparing=True;self.prepare_started=now
            if source=='apple-music':
                if self.apple is None:
                    from flow_apple import AppleDecks
                    self.apple=AppleDecks(h)
                deck=self.apple
            else:
                if self.youtube is None:
                    from flow_youtube import YouTubeDecks
                    self.youtube=YouTubeDecks(h)
                deck=self.youtube
            deck.beat_sync=beats and mixing and enabled
            deck.shape=plan['shape'] if plan else 'shared'
            deck.point=list(plan['curve_point']) if plan else [.5,.5]
            deck.eq=configuration(plan) if self.eq_supported else None
            try:deck.prepare(next_item)
            except Exception:self.preparing=False;deck.cancel()
            s.changed()
        deck=self.apple if source=='apple-music' else self.youtube
        if self.preparing:
            failed=self.apple.failed if source=='apple-music' else bool(deck.standby and deck.standby.failed)
            if deck.ready:self.ready=True;self.preparing=False;s.changed()
            elif failed or now-self.prepare_started>20:
                self.preparing=False;deck.cancel();self.error=text('Next track is not ready; using the normal transition',
                    'Следующий трек не готов — обычное переключение');s.changed()
        # Reuse the lamp meter; no extra recorder, FFT or beat-analysis model.
        # Long silence in an outro should not turn into another long fade-in.
        meter=getattr(h,'meter',None)
        quiet=bool(meter and 0<=now-getattr(meter,'last_sample',0)<.35
                   and not getattr(getattr(h,'sound',None),'muted',False)
                   and getattr(meter,'rms_level',1)<.28)
        if quiet:
            if self.quiet_since is None:self.quiet_since=now
        else:self.quiet_since=None
        duration=plan_duration(plan,state['duration'],float(next_item.get('duration_ms') or 0)/1000,
            self.quiet_since is not None and now-self.quiet_since>=.6,getattr(meter,'beat_grid',None))
        if album:duration=min(duration,self.ALBUM_OVERLAP,state['duration']*.25)
        beat_apple=source=='apple-music' and beats and getattr(h.apple_web,'state',{}).get('emberBeatSync') is True
        lead=duration+(10. if beat_apple else 2.5 if source=='apple-music' else 1.2 if beats else .4)
        if enabled and mixing and self.ready and .5<remaining<=lead:
            self.busy=True;self.ready=False;duration=min(duration,remaining-.2)
            if source=='apple-music':self.pending_item=next_item;deck.transition(duration)
            else:
                try:
                    if deck.transition(duration):
                        self.beat_status=deck.beat_plan if isinstance(deck.beat_plan,dict) else None
                        self.adopt(next_item,duration,2.+getattr(deck,'recovery',0.))
                except Exception:deck.cancel()
                self.busy=False
            s.changed()

    def close(self):
        if self.closed:return
        self.cancel();self.closed=True
        if self.apple:self.apple.close()
