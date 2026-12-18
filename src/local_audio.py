"""Local-only libmpv transport with the same controls as connected sources."""
import os
import sys
from paths import CONFIG_DIR
from youtube_audio import YouTubeAudio
from local_library import audio_path


class NativeLibraryAudio(YouTubeAudio):
    @property
    def connected(self):return True

    @property
    def pid(self):return os.getpid()

    @property
    def state(self):
        item=self.current or {}
        return {**item,'ready':True,'authorized':True,'audioQuality':self.quality if self.loaded else {},
                'playing':self.loaded and not self.paused and not self.eof,
                'duration':self.duration,'position':self.position,'ended':self.eof,
                'canSeek':bool(self.loaded and self.duration),'canNext':self.index+1<len(self.queue),
                'canPrevious':self.index>0 or self.position>3}

    def action(self,method,**values):
        if method=='seek':self.seek(values['position'])
        elif method=='transport':
            action=values.get('action')
            if action=='toggle':self.toggle()
            elif action=='pause':
                self.paused=True
                if self.mpv:self.mpv.command_async('set','pause','yes')
            elif action in ('previous','next'):self.skip(-1 if action=='previous' else 1)

    def restart(self):
        if self.current:self.play(self.current,start=self.position)


MATCH_RATE = CONFIG_DIR / 'match-local-rate'


class LocalAudio(NativeLibraryAudio):
    client_name='Emberbox Local Music'
    source_name='Local music / Локальная музыка'
    media_tags=False

    def __init__(self,changed,library):
        super().__init__(changed,persistent=False)
        self.library=library

    def player_options(self):
        options=dict(ytdl=False,load_scripts=False,demuxer_lavf_o='protocol_whitelist=file')
        if sys.platform=='darwin' and MATCH_RATE.is_file():
            options['coreaudio_change_physical_format']=True
        return options

    def media_url(self,item):
        return str(audio_path(self.library.get(item['id'])['path']))

    def play(self,item,queue=None,start=0):
        if self.closed or not self.enabled:return
        try:
            value=self.library.get(item['id'])
            value['duration']=value.get('duration_ms',0)/1000
            super().play(value,queue or [value],start)
        except (OSError,ValueError,KeyError) as error:
            self.current=dict(item);self.position=0;self.duration=0
            if self.mpv:self.mpv.command_async('stop')
            self._failure(str(error))
