(() => {
    'use strict';

    const trackSelector = '.audio_item, .audio_row, [data-audio-id][data-testentitytag="audio"]';
    const cardSelector = '.audioPlaylistsPage__item, .audioPlaylistSnippet, .audio_pl, [data-testentitytag="playlist"], [data-testentitytag="album"]';
    const ids = new WeakMap();
    let activeItems = new Map();
    let sequence = 0;
    let pendingNavigation = null;

    function musicPage() {
        return /^\/(?:audio|music|audios-?\d+|music\/(?:album|playlist))(?:\/|$)/.test(location.pathname);
    }

    function title(node, selectors) {
        return (node.querySelector(selectors)?.innerText || '').trim().slice(0, 250);
    }

    function image(node) {
        const img = node.querySelector('img');
        return img?.currentSrc || img?.src || '';
    }

    function id(node) {
        if (!ids.has(node)) ids.set(node, String(++sequence));
        return ids.get(node);
    }

    function releaseLink(link) {
        try {
            const url = new URL(link.href, location.href);
            return url.origin === location.origin && (/^\/music\/(?:playlist|album|catalog)\//.test(url.pathname)
                || (/^\/(?:audio|music)\/?$/.test(url.pathname) && /^audio_playlist-?\d+_\d+$/.test(url.searchParams.get('act') || ''))
                || (/^\/audio\/?$/.test(url.pathname) && /^(?:playlist|album)\/-?\d+_\d+$/.test(url.searchParams.get('z') || '')));
        } catch { return false; }
    }

    function scan() {
        activeItems = new Map();
        if (!musicPage()) return null;
        const items = [];
        const cards = new Set(document.querySelectorAll(cardSelector));
        for (const link of document.querySelectorAll('[role="heading"] a[href^="/music/catalog/"]')) {
            cards.add(link.closest('[role="heading"]'));
        }
        for (const link of document.querySelectorAll('a[href^="/music/playlist/"], a[href^="/music/album/"]')) {
            if (!link.closest(cardSelector) && !link.closest(trackSelector)) cards.add(link);
        }
        for (const card of cards) {
            if (items.length >= 100) break;
            if (!card.getClientRects().length) continue;
            const link = card.matches('a[href]') ? (releaseLink(card) ? card : null)
                : [...card.querySelectorAll('a[href]')].find(releaseLink);
            if (!link) continue;
            const route = new URL(link.href).pathname;
            const group = route.startsWith('/music/catalog/');
            const heading = group ? [...card.children].find((item) => !item.contains(link))?.innerText : '';
            const name = (heading || title(card, '.audioPlaylistsPage__itemTitle, .audioPlaylistSnippet__title, .audio_pl__title')
                || link.innerText || link.getAttribute('aria-label') || '').trim().slice(0, 250);
            if (!name) continue;
            const key = id(card);
            const kind = group ? 'collection' : route.startsWith('/music/album/') || card.dataset.testentitytag === 'album'
                ? 'album' : 'playlist';
            activeItems.set(key, link);
            items.push({key, title: name, kind, image: image(card)});
        }
        for (const row of document.querySelectorAll(trackSelector)) {
            if (items.length >= 200) break;
            if (!row.getClientRects().length || row.classList.contains('audio_item_disabled')) continue;
            const name = title(row, '.ai_title, .audio_row__title_inner, .audio_row__title, [data-allow-link-onclick-web]');
            const play = row.querySelector('.audio_row__play_btn, .ai_play, .ai_play_btn, [aria-label^="Воспроизвести"], '
                + '[aria-label^="Начать прослушивание"], [aria-label^="Приостановить прослушивание"], [aria-label^="Play"]');
            if (!name || !play) continue;
            const key = id(row);
            activeItems.set(key, play);
            items.push({key, title: name, kind: 'song', image: image(row),
                        artist: title(row, '.ai_artist, .audio_row__performer, a[href*="performer="]')});
        }
        return items;
    }

    function activate(key) {
        const button = activeItems.get(key);
        if (!musicPage() || !button?.isConnected || !button.getClientRects().length) return false;
        if (button instanceof HTMLAnchorElement && !releaseLink(button)) return false;
        button.click();
        return true;
    }

    function openSection(category) {
        const links = [...document.querySelectorAll('a[href]')].filter((link) => {
            try {
                const url = new URL(link.href, location.href);
                return url.origin === location.origin && /^\/(?:audio|music|audios-?\d+)(?:\/|$)/.test(url.pathname)
                    && link.getClientRects().length;
            } catch { return false; }
        });
        const name = (link) => (link.innerText || link.getAttribute('aria-label') || '').trim().toLowerCase();
        const parameter = (link) => new URL(link.href).searchParams.get('section');
        const musicLink = links.find((item) => /^(?:музыка|music)$/.test(name(item)));
        const personalPage = /^\/audios-?\d+\/?$/.test(location.pathname)
            || new URLSearchParams(location.search).get('section') === 'all';
        let link;
        if (!musicPage()) {
            link = musicLink;
        } else {
            if (category === 'current') return 'ready';
            const personal = links.find((item) => item.getAttribute('role') === 'tab' && parameter(item) === 'all');
            if (category === 'albums' || category === 'playlists') {
                const pattern = category === 'albums' ? /^(?:альбомы|мои альбомы|albums|my albums)$/ :
                    /^(?:плейлисты|мои плейлисты|все плейлисты|playlists|my playlists|all playlists)$/;
                link = links.find((item) => pattern.test(name(item))) || personal;
            } else if (category === 'home') {
                link = links.find((item) => item.getAttribute('role') === 'tab' && parameter(item) === 'general')
                    || (personalPage ? musicLink : null);
            } else {
                link = personal;
            }
            if (!link) return (category === 'home') !== personalPage ? 'ready' : 'waiting';
            if (link.getAttribute('aria-selected') === 'true' || link.href === location.href) return 'ready';
        }
        if (!link) return 'waiting';
        if (pendingNavigation?.href === link.href && performance.now() < pendingNavigation.until) return 'moving';
        pendingNavigation = {href: link.href, until: performance.now() + 4000};
        link.click();
        return 'moving';
    }

    Object.defineProperty(window, 'emberboxVKCollections', {value: Object.freeze({scan, activate, openSection})});
})();
