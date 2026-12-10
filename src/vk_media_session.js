(() => {
    'use strict';
    const mediaSession = navigator.mediaSession;
    if (!mediaSession) return;

    const handlers = new Map();
    const watched = new WeakSet();
    let active = null;
    let rememberedPosition = null;
    const setHandler = mediaSession.setActionHandler.bind(mediaSession);
    const setPositionState = mediaSession.setPositionState.bind(mediaSession);
    mediaSession.setActionHandler = (action, handler) => {
        setHandler(action, handler);
        if (typeof handler === 'function') handlers.set(action, handler);
        else handlers.delete(action);
    };
    mediaSession.setPositionState = (state) => {
        setPositionState(state);
        rememberedPosition = state?.duration > 0 ? state : null;
    };

    function watch(element) {
        if (watched.has(element)) return;
        watched.add(element);
        element.addEventListener('play', () => { active = element; });
    }
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function (...args) {
        watch(this);
        return play.apply(this, args);
    };
    document.addEventListener('play', (event) => {
        if (event.target instanceof HTMLMediaElement) active = event.target;
    }, true);

    function current() {
        if (active && !active.paused && !active.ended) return active;
        const nodes = [...document.querySelectorAll('audio, video')];
        return nodes.find((item) => !item.paused && !item.ended) || active;
    }

    function number(value) {
        return Number.isFinite(value) ? Math.max(0, value) : 0;
    }

    function snapshot() {
        const item = current();
        const metadata = mediaSession.metadata;
        const playing = item ? !item.paused && !item.ended : mediaSession.playbackState === 'playing';
        if (!metadata?.title && !playing && !item) return null;
        const artwork = [...(metadata?.artwork || [])].reverse().map(({src}) => src);
        return {
            title: metadata?.title || '',
            artist: metadata?.artist || '',
            album: metadata?.album || '',
            image: artwork.find((src) => src.startsWith('https://')) || '',
            playing,
            position: number(item?.currentTime ?? rememberedPosition?.position),
            duration: number(item?.duration ?? rememberedPosition?.duration),
            canSeek: Boolean(handlers.has('seekto') || item?.seekable.length),
            canToggle: Boolean(item || (handlers.has('play') && handlers.has('pause'))),
            canNext: handlers.has('nexttrack'),
            canPrevious: handlers.has('previoustrack'),
        };
    }

    async function command(action, position) {
        const item = current();
        if (action === 'toggle') action = snapshot()?.playing ? 'pause' : 'play';
        const handler = handlers.get(action);
        if (handler) {
            const details = action === 'seekto' ? {action, seekTime: position} : {action};
            await handler.call(mediaSession, details);
            return true;
        }
        if (!item) return false;
        if (action === 'play') await item.play();
        else if (action === 'pause') item.pause();
        else if (action === 'seekto' && item.seekable.length) item.currentTime = position;
        else return false;
        return true;
    }

    Object.defineProperty(window, 'emberboxVKMedia', {value: Object.freeze({snapshot, command})});
})();
