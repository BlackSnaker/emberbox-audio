// Run only on an allowlisted music origin, never in the identity provider.
async function emberSite(request, allowed) {
  const {method, params = {}} = request;
  const vk = ['vk.com','vk.ru','music.vk.com'].includes(location.hostname);
  const media = window.emberboxVKMedia;
  if (method === 'status') {
    const snapshot = media?.snapshot() || {};
    const signedIn = !!document.querySelector(vk
      ? '#top_profile_link, .TopNavBtn__profileName, [data-testid="header-profile"]'
      : '.header__userNav .userNav__username, .header__userNav a.userNav__avatar, .userNav__username');
    let image = '';
    try {
      const url = new URL(snapshot.image);
      if (url.protocol === 'https:' && !url.username && !url.password &&
          (vk ? /\.(userapi\.com|vk\.com|vk\.ru|vkuserphoto\.ru)$/ : /\.sndcdn\.com$/).test(url.hostname))
        image = url.href;
    } catch {}
    return {ready:document.readyState !== 'loading', authorized:signedIn,
      title:String(snapshot.title || '').slice(0,320), artist:String(snapshot.artist || '').slice(0,320),
      album:String(snapshot.album || '').slice(0,320), image, playing:allowed && !!snapshot.playing,
      position:Number(snapshot.position)||0, duration:Number(snapshot.duration)||0,
      canToggle:!!snapshot.canToggle, canSeek:!!snapshot.canSeek, canNext:!!snapshot.canNext,
      canPrevious:!!snapshot.canPrevious, page:performance.timeOrigin};
  }
  if (method === 'enable') {
    if (!allowed) {
      document.querySelectorAll('audio,video').forEach(item => item.pause());
      await media?.command('pause');
    }
    return {};
  }
  if (!allowed) return {};
  if (vk && method === 'collection') {
    const c = window.emberboxVKCollections;
    if (params.op === 'scan') return {value:c?.scan() || []};
    if (params.op === 'openSection') return {value:c?.openSection(params.value) || 'waiting'};
    if (params.op === 'activate' && /^\d{1,10}$/.test(params.value))
      return {value:!!c?.activate(params.value)};
    if (params.op === 'back') history.back();
    return {};
  }
  if (method === 'seek' && Number.isFinite(params.position) && params.position >= 0)
    return {sent:!!(await media?.command('seekto',params.position))};
  const actions = {toggle:'toggle',resume:'play',pause:'pause',next:'nexttrack',previous:'previoustrack'};
  if (method === 'transport' && Object.hasOwn(actions,params.action))
    return {sent:!!(await media?.command(actions[params.action]))};
  return {};
}
