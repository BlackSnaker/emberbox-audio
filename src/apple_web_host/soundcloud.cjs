'use strict';

const { app, BrowserWindow, components } = require('electron');
const fs = require('node:fs');
const net = require('node:net');
const { attach } = require('./media_quality.cjs');

const home = 'https://soundcloud.com/';
const site = new Set(['soundcloud.com', 'www.soundcloud.com', 'm.soundcloud.com']);
const signIn = new Set(['secure.soundcloud.com', 'accounts.google.com', 'appleid.apple.com',
  'account.apple.com', 'www.facebook.com', 'm.facebook.com']);
const startup = phase => {
  if (process.env.EMBERBOX_APPLE_STATUS)
    fs.writeFileSync(process.env.EMBERBOX_APPLE_STATUS,JSON.stringify({startupPhase:phase}),{mode:0o600});
};

function parse(value) {
  try {
    const url = new URL(value);
    if (url.protocol === 'https:' && !url.username && !url.password && !url.port) return url;
  } catch {}
  return null;
}

function trackPage(value) {
  const url = parse(value);
  return site.has(url?.hostname) ? url.origin + url.pathname : '';
}

function safeNavigation(value) {
  const host = parse(value)?.hostname;
  return site.has(host) || signIn.has(host);
}

function allowArtwork(value) {
  const url = parse(value);
  return url?.hostname.endsWith('.sndcdn.com') ? url.href : '';
}

const options = { nodeIntegration:false, contextIsolation:true, sandbox:true, webSecurity:true,
  webviewTag:false, safeDialogs:true, backgroundThrottling:false };
const guard = contents => {
  const check = (event, url) => { if (!safeNavigation(typeof url === 'string' ? url : event.url)) event.preventDefault(); };
  contents.on('will-navigate', check);
  contents.on('will-redirect', check);
  contents.setWindowOpenHandler(({url}) => safeNavigation(url) ? {
    action:'allow', overrideBrowserWindowOptions:{autoHideMenuBar:true, webPreferences:options},
  } : {action:'deny'});
  contents.on('did-create-window', window => guard(window.webContents));
};

app.setName('Emberbox Audio');
app.setDesktopName?.('emberbox-audio-player.desktop');
app.enableSandbox();
app.setPath('userData', process.env.EMBERBOX_APPLE_PROFILE);
startup('starting');

app.whenReady().then(async () => {
  startup('ready');
  if (components?.whenReady)
    await Promise.race([components.whenReady(), new Promise(resolve => setTimeout(resolve,3000))]);
  const window = new BrowserWindow({title:'Emberbox Audio · SoundCloud', show:false,
    width:1150, height:760, autoHideMenuBar:true, backgroundColor:'#191715', webPreferences:options});
  const contents = window.webContents;
  startup('window');
  window.setMenu(null);
  window.on('close', event => { if (!app.isQuitting) { event.preventDefault(); window.hide(); } });
  window.on('page-title-updated', event => event.preventDefault());
  guard(contents);
  const canPlayLicensedAudio = (permission, url) => permission === 'mediaKeySystem' && Boolean(trackPage(url));
  contents.session.setPermissionCheckHandler((_contents, permission, origin) => canPlayLicensedAudio(permission, origin));
  contents.session.setPermissionRequestHandler((sender, permission, callback, details) =>
    callback(canPlayLicensedAudio(permission, details?.requestingUrl || sender?.getURL())));
  contents.setUserAgent(contents.getUserAgent().replace(/\s(?:Electron|EmberboxAudio|emberbox-audio)\/[^\s]+/g,''));
  const quality = attach(contents);
  const script = fs.readFileSync(process.env.EMBERBOX_SOUNDCLOUD_MEDIA_SCRIPT, 'utf8');
  // Observe only the official media page. Sign-in documents run untouched.
  const hook = `if (${JSON.stringify([...site])}.includes(location.hostname) && location.protocol==='https:') { ${script} }`;
  try {
    await Promise.race([contents.debugger.sendCommand('Page.addScriptToEvaluateOnNewDocument', {source:hook}),
      new Promise((_,reject) => setTimeout(() => reject(Error('MEDIA_HOOK_TIMEOUT')),3000))]);
  } catch {
    contents.on('did-finish-load', () => {
      if (trackPage(contents.getURL())) contents.executeJavaScript(`if (!window.emberboxVKMedia) { ${hook} }`).catch(() => {});
    });
  }
  let enabled = false;
  contents.setAudioMuted(true);

  async function command({method, params={}}) {
    const currentPage = contents.getURL();
    const url = trackPage(currentPage);
    if (method === 'open' || method === 'show') {
      const target = params.url ? trackPage(params.url) : '';
      if (params.url && !target) throw Error('INVALID_URL');
      window.show(); window.focus();
      if ((target && url !== target) || !safeNavigation(currentPage))
        window.loadURL(target || home).catch(() => {});
      return {shown:true};
    }
    if (method === 'enable') {
      enabled = params.enabled === true;
      contents.setAudioMuted(!enabled);
      if (!enabled && url) await media('pause').catch(() => {});
      return {enabled};
    }
    if (method === 'status') {
      if (!url || contents.isLoadingMainFrame()) return {ready:false, authorized:false};
      const value = await contents.executeJavaScript('window.emberboxVKMedia?.snapshot() ?? null');
      if (!value) return {ready:true, authorized:false};
      const safe = key => typeof value[key] === 'string' ? value[key].slice(0,320) : '';
      const title = safe('title');
      return {ready:true, authorized:!!title, url, title, artist:safe('artist'), album:safe('album'),
        image:allowArtwork(value.image), playing:enabled && value.playing === true,
        duration:value.duration, position:value.position, canSeek:value.canSeek === true,
        canNext:value.canNext === true, canPrevious:value.canPrevious === true,
        audioQuality:quality.snapshot(title ? `${url}|${title}` : '')};
    }
    if (!url || !enabled) return {};
    if (method === 'seek' && Number.isFinite(params.position) && params.position >= 0)
      return {sent:await media('seekto', params.position)};
    const transport = {toggle:'toggle', pause:'pause', next:'nexttrack', previous:'previoustrack'};
    if (method === 'transport' && Object.hasOwn(transport,params.action))
      return {sent:await media(transport[params.action])};
    return {};
  }

  function media(action, position=0) {
    return contents.executeJavaScript(`window.emberboxVKMedia?.command(...${JSON.stringify([action,position])}) ?? false`, true);
  }

  const connect = () => {
    const socket = net.createConnection(process.env.EMBERBOX_APPLE_SOCKET);
    socket.setEncoding('utf8');
    let buffer = '';
    socket.on('error', () => {});
    socket.on('data', chunk => {
      buffer += chunk;
      if (buffer.length > 200000) { socket.destroy(); return; }
      let end;
      while ((end=buffer.indexOf('\n')) >= 0) {
        const line=buffer.slice(0,end); buffer=buffer.slice(end+1);
        let request;
        try { request = JSON.parse(line); } catch { socket.destroy(); return; }
        if (typeof request?.id !== 'string' || request.id.length > 100) continue;
        const reply = result => { if (!socket.destroyed) socket.write(JSON.stringify({id:request.id,...result})+'\n'); };
        command(request).then(result => reply({result}), () => reply({error:'SOUNDCLOUD_REQUEST_FAILED'}));
      }
    });
    socket.on('close', () => {
      enabled = false; contents.setAudioMuted(true);
      if (!app.isQuitting) setTimeout(connect,700).unref();
    });
  };
  connect();
  startup('connecting');
}).catch(() => { startup('failed'); app.exit(1); });

app.on('before-quit', () => { app.isQuitting=true; });
process.on('SIGTERM', () => app.quit());
