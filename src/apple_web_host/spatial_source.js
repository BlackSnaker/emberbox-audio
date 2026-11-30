/* Private native-audio source adapter. Signed URLs and account tokens stay here. */
async function emberboxSpatialSource(params) {
 'use strict';
 if(location.origin!=='https://music.apple.com')throw Error('SIGN_IN_REQUIRED');
 const music=window.MusicKit?.getInstance?.();
 if(!music?.isAuthorized){delete window.__emberSpatialRecent;throw Error('SIGN_IN_REQUIRED');}
 const attr=line=>Object.fromEntries([...line.matchAll(/(?:^|,)([A-Z0-9-]+)=("[^"]*"|[^,]*)/g)].map(m=>[m[1],m[2].replace(/^"|"$/g,'')]));
 const decode=value=>Uint8Array.from(atob(value),c=>c.charCodeAt(0));
 const encode=value=>{let s='';for(let i=0;i<value.length;i+=16384)s+=String.fromCharCode(...value.subarray(i,i+16384));return btoa(s);};
 const canonical=uri=>{const raw=uri.includes('base64,')?decode(uri.split('base64,')[1]):new TextEncoder().encode(uri);return raw.length===16?'data:;base64,'+encode(raw):uri;};
 const widevine=a=>a.KEYFORMAT==='com.widevine'||a.KEYFORMAT==='urn:uuid:edef8ba9-79d6-4ace-a3c8-27dcd51d21ed';
 const contexts=window.__emberSpatialContexts||(window.__emberSpatialContexts=new Map());
 const analysis=params.waveform===true;
 const room=()=>analysis?[...contexts.values()].filter(v=>v.analysis).length<1&&contexts.size<3:[...contexts.values()].filter(v=>!v.analysis).length<2;
 const preparing=window.__emberSpatialPreparing||(window.__emberSpatialPreparing=new Map());
 const cancel=job=>{job.cancelled=true;for(const controller of job.controllers)controller.abort();};
 const close=(id,ctx)=>{
  ctx.cancelled=true;for(const controller of ctx.controllers)controller.abort();
  contexts.delete(id);ctx.cache=null;
  for(const licence of ctx.licences)if(licence.response)Promise.resolve().then(()=>music.services.license.revokeLicense(ctx.item,{keyuri:licence.keyuri},{userInitiated:false,stkn:licence.response.stkn})).catch(()=>{});
 };
 if(params.action==='cancel-prepare'){
  if(typeof params.requestKey!=='string'||!/^native-[0-9]{1,16}$/.test(params.requestKey))throw Error('INVALID_ARGUMENTS');
  const job=preparing.get(params.requestKey);if(job)cancel(job);
  // The descriptor may have completed in the renderer before its response
  // reaches the controller. Cancel its newly allocated context as well.
  for(const [id,ctx] of contexts)if(ctx.requestKey===params.requestKey)close(id,ctx);
  return {cancelled:true};
 }
 let job=null;
 const playback=params.action==='prepare',priming=params.action==='prime';
 if((playback||priming)&&params.requestKey!==undefined){
  if(typeof params.requestKey!=='string'||!/^native-[0-9]{1,16}$/.test(params.requestKey))throw Error('INVALID_ARGUMENTS');
  for(const older of preparing.values())if(playback&&!analysis||!!older.analysis===analysis)cancel(older);
  job={cancelled:false,controllers:new Set(),analysis};preparing.set(params.requestKey,job);
 }
 const check=()=>{if(job?.cancelled)throw Error('SPATIAL_CANCELLED');};
 // Short-lived manifest descriptors only. No decrypted audio or DRM session is
 // cached; playback authorization remains with the bounded licensed host.
 const scope=String(music.storefrontId||music.storefrontCountryCode||'us');
 let recent=window.__emberSpatialRecent;
 if(!recent||recent.music!==music||recent.scope!==scope)recent=window.__emberSpatialRecent={music,scope,items:new Map()};
 const cacheKey=JSON.stringify([params.kind,params.id,params.fairplay===true,params.allowStereo===true,params.enhanced!==false,params.preferLossless===true]);
 const safeUrl=value=>{const u=new URL(value);if(u.protocol!=='https:'||u.username||u.password||!['apple.com','applemusic.com','cdn-apple.com','mzstatic.com'].some(h=>u.hostname===h||u.hostname.endsWith('.'+h)))throw Error('SPATIAL_SOURCE_UNSUPPORTED');return u;};
 async function bytes(value,max=524288,range,owner=job,retry=false){
  const u=safeUrl(value);
  // Give media fragments one bounded retry inside the original read budget.
  // Non-transient HTTP errors and cancelled seeks are never retried.
  for(const timeout of retry?[3000,4000]:[7000]){
   check();if(owner?.cancelled)throw Error('SPATIAL_CANCELLED');
   const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
   owner?.controllers.add(controller);
   try {
    const response=await fetch(u,{signal:controller.signal,credentials:'omit',headers:range?{Range:'bytes='+range.start+'-'+(range.start+range.length-1)}:{}});
    if(!response.ok||range&&response.status!==206){
     const error=Error('SPATIAL_NETWORK');error.retryable=response.status===408||response.status===429||response.status>=500;throw error;
    }
    const reader=response.body.getReader(),parts=[];let size=0;
    try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>max)throw Error('SPATIAL_SOURCE_LIMIT');parts.push(value);}}
    finally{await reader.cancel();}
    const data=new Uint8Array(size);let offset=0;for(const part of parts){data.set(part,offset);offset+=part.length;}return data;
   }catch(error){
    if(owner?.cancelled)throw Error('SPATIAL_CANCELLED');
    const transient=error.retryable||['AbortError','TypeError','NetworkError'].includes(error.name);
    if(!retry||!transient)throw error;
    retry=false;
   }finally{clearTimeout(timer);owner?.controllers.delete(controller);}
  }
 }
 function range(value,fallback=0){
  const m=/^(\d+)(?:@(\d+))?$/.exec(value||'');if(!m)throw Error('SPATIAL_SOURCE_UNSUPPORTED');
  const length=Number(m[1]),start=m[2]?Number(m[2]):fallback;
  if(!Number.isSafeInteger(start)||!Number.isSafeInteger(length)||!Number.isSafeInteger(start+length)||length<1||length>16777216)throw Error('SPATIAL_SOURCE_LIMIT');
  return {start,length};
 }
 if(playback||priming||params.action==='inspect') {
  try{
  if(params.action==='prepare'&&!room())throw Error('SPATIAL_BUSY');
  for(const [key,value] of recent.items)if(Date.now()-value.time>60000)recent.items.delete(key);
  const cached=(playback||priming)&&params.fresh!==true&&params.id!==undefined?recent.items.get(cacheKey):null;
  if(cached){
   if(await music._playbackController?.services?.store?.storekit?.hasMusicSubscription?.()!==true){recent.items.clear();throw Error('SUBSCRIPTION_REQUIRED');}
   check();if(priming)return {ready:true};
   if(!room())throw Error('SPATIAL_BUSY');
   const contextId=crypto.randomUUID(),c=cached.context;
   contexts.set(contextId,{...c,licences:c.licences.map(v=>({...v})),cache:null,controllers:new Set(),requestKey:params.requestKey,analysis});
   return {...cached.prepared,contextId};
  }
  const subscriptionReady=Promise.resolve(music._playbackController?.services?.store?.storekit?.hasMusicSubscription?.()).catch(()=>false);
  let current=music.nowPlayingItem;
  if(params.id!==undefined){
   if(!['songs','library-songs'].includes(params.kind)||!/^\w[\w.-]{0,199}$/.test(String(params.id)))throw Error('INVALID_ARGUMENTS');
   const sf=String(music.storefrontId||music.storefrontCountryCode||'us').toLowerCase();
   if(!/^[a-z]{2}$/.test(sf))throw Error('SPATIAL_SOURCE_UNSUPPORTED');
   // Library IDs are not catalogue IDs. Prefer the exact mapping already
   // delivered with a saved playlist, without another relationship request.
   async function lookup(endpoint){
    let timer;
    try{
     const response=await Promise.race([Promise.resolve().then(()=>music.api.music(endpoint,{extend:'audioVariants,extendedAssetUrls'})),
      new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('SPATIAL_NETWORK')),4500);})]);
     check();return (response?.data?.data||response?.data||[])[0];
    }finally{clearTimeout(timer);}
   }
   let resource;
   if(params.kind==='library-songs'){
    let catalogId=window.__emberLibraryCatalog?.get(String(params.id));
    if(!/^\d{1,20}$/.test(String(catalogId||''))){
     const library=await lookup('/v1/me/library/songs/'+encodeURIComponent(params.id));
     catalogId=library?.attributes?.playParams?.catalogId||library?.relationships?.catalog?.data?.[0]?.id;
    }
    if(/^\d{1,20}$/.test(String(catalogId||'')))resource=await lookup('/v1/catalog/'+sf+'/songs/'+catalogId);
    else resource=await lookup('/v1/me/library/songs/'+encodeURIComponent(params.id)+'/catalog');
   }else resource=await lookup('/v1/catalog/'+sf+'/songs/'+params.id);
   check();if(!resource?.attributes?.playParams)throw Error('SPATIAL_SOURCE_UNSUPPORTED');
   const a=resource.attributes,clone=Object.create(current||null);
   for(const [key,value] of Object.entries({id:resource.id,catalogId:resource.id,type:'song',attributes:a,playParams:a.playParams,isLibrary:false,isLibraryItem:false,isSong:true,isMusicVideo:false}))Object.defineProperty(clone,key,{value});
   current=clone;
  }
  const subscription=await subscriptionReady;check();
  if(subscription!==true)throw Error('SUBSCRIPTION_REQUIRED');
  const asset=await music.services.assetResolver.resolveCatalogSongAsset(current,{hlsEnhancedAsset:params.enhanced!==false,subscription,...(['CBC','CTR'].includes(params.encryption)?{hlsEncryption:params.encryption}:{})});
  if(params.action==='inspect'&&params.extended===true){
   const url=current.attributes?.extendedAssetUrls?.enhancedHls;
   if(typeof url!=='string')throw Error('SPATIAL_NO_ATMOS_ASSET');asset.assetURL=safeUrl(url).href;
  }
  check();
  const extended=current.attributes?.extendedAssetUrls?.enhancedHls;
  const hints=[current.attributes?.audioVariants,current.attributes?.audioTraits].flatMap(v=>Array.isArray(v)?v:[]);
  const masterReady=bytes(asset.assetURL);
  const extendedReady=(playback||priming)&&params.fairplay===true&&typeof extended==='string'&&(params.preferLossless===true||!hints.some(v=>['atmos','dolby-atmos'].includes(v)))?
   (extended===asset.assetURL?masterReady:bytes(extended)).catch(()=>null):null;
  const lines=new TextDecoder().decode(await masterReady).split(/\r?\n/).map(s=>s.trim()),variants=[],offered=[];
  let lossless=null;
  for(let i=0;i<lines.length;i++)if(lines[i].startsWith('#EXT-X-STREAM-INF:')){
   const a=attr(lines[i].slice(18));
   offered.push({codecs:String(a.CODECS||'').split(',').filter(v=>['ec-3','ac-3','alac','flac','mp4a.40.2','mp4a.40.5','mp4a.40.29'].includes(v)),bandwidth:Number(a.BANDWIDTH)||0,sampleRate:Number(a['SAMPLE-RATE'])||0});
   if(((a.CODECS||'').split(',').includes('ec-3')||params.allowStereo===true&&(a.CODECS||'').includes('mp4a.40.2'))&&lines[i+1]&&!lines[i+1].startsWith('#'))variants.push({a,uri:lines[i+1]});
  }
  const hasAtmos=variants.some(v=>v.a.CODECS.split(',').includes('ec-3'));
  // A native retry can choose stereo ALAC if the Atmos path failed. Search
  // both Apple manifests; keep any optional failure separate from usable Atmos.
  if((playback||priming)&&params.fairplay===true&&(!hasAtmos||params.preferLossless===true)){
   const candidates=[];
   function collect(base,master){
    for(let i=0;i<master.length;i++)if(master[i].startsWith('#EXT-X-STREAM-INF:')){
     const a=attr(master[i].slice(18));
     if(String(a.CODECS||'').split(',').includes('alac')&&master[i+1]&&!master[i+1].startsWith('#')){
      const leaf=new URL(master[i+1],base).href;
      if(!candidates.some(v=>v.leaf===leaf))candidates.push({a,leaf});
     }
    }
   }
   collect(asset.assetURL,lines);
   const manifest=await (extendedReady||(typeof extended==='string'?
    (extended===asset.assetURL?masterReady:bytes(extended)).catch(()=>null):null));
   if(manifest)collect(extended,new TextDecoder().decode(manifest).split(/\r?\n/).map(s=>s.trim()));
   const ranked=candidates.sort((a,b)=>(Number(b.a['SAMPLE-RATE'])||0)-(Number(a.a['SAMPLE-RATE'])||0)||
     (Number(b.a.BANDWIDTH)||0)-(Number(a.a.BANDWIDTH)||0)).slice(0,4);
   // Start candidate reads together to bound time when the highest rendition is unavailable.
   const results=await Promise.allSettled(ranked.map(async v=>({...v,
    list:new TextDecoder().decode(await bytes(v.leaf)).split(/\r?\n/).map(s=>s.trim())})));
   check();
   lossless=results.find(v=>v.status==='fulfilled'&&v.value.list.some(s=>s.startsWith('#EXT-X-KEY:')&&
    attr(s.slice(11)).KEYFORMAT==='com.apple.streamingkeydelivery'))?.value||null;
   if(!lossless&&!hasAtmos&&results.some(v=>v.status==='rejected'))throw Error('SPATIAL_NETWORK');
  }
  const premiumHint=hints.some(v=>['atmos','dolby-atmos','lossless','hi-res-lossless','hiResLossless'].includes(v));
  if((playback||priming)&&!lossless&&!hasAtmos&&premiumHint&&(params.fairplay===true||
    hints.some(v=>['atmos','dolby-atmos'].includes(v))))throw Error('SPATIAL_PREMIUM_UNAVAILABLE');
  if(params.action==='inspect'){
   const protection=[];
   if(params.extended===true){
    for(let i=0;i<lines.length;i++)if(lines[i].startsWith('#EXT-X-STREAM-INF:')){
     const a=attr(lines[i].slice(18)),codecs=String(a.CODECS||'').split(',');
     if(codecs.some(v=>['alac','flac'].includes(v))&&lines[i+1]&&!lines[i+1].startsWith('#')&&protection.length<4){
      const list=new TextDecoder().decode(await bytes(new URL(lines[i+1],asset.assetURL).href));
      const keys=list.split(/\r?\n/).filter(s=>s.startsWith('#EXT-X-KEY:')).map(s=>attr(s.slice(11)));
      protection.push({codecs:codecs.filter(v=>['alac','flac'].includes(v)),widevine:keys.some(widevine),fairplay:keys.some(a=>a.KEYFORMAT==='com.apple.streamingkeydelivery'),
       methods:[...new Set(keys.map(a=>a.METHOD).filter(v=>['SAMPLE-AES','SAMPLE-AES-CTR','NONE','AES-128'].includes(v)))],
       widevineInitBytes:keys.filter(widevine).slice(0,16).map(a=>a.URI?.includes('base64,')?decode(a.URI.split('base64,')[1]).length:0),
       ...(params.fairplayMetadata===true?{licenseUris:[...new Set(keys.filter(a=>a.KEYFORMAT==='com.apple.streamingkeydelivery').map(a=>a.URI).filter(v=>typeof v==='string'&&v.length<=512&&/^skd:\/\/itunes\.apple\.com\/[A-Za-z0-9/_=.-]+$/.test(v)))].slice(0,16)}:{})});
     }
    }
   }
   return {enhanced:params.enhanced!==false,extended:params.extended===true,variants:offered.slice(0,128),protection};
  }
  if(!lossless&&!variants.length)throw Error('SPATIAL_NO_ATMOS_ASSET');
  const selected=lossless||variants.sort((a,b)=>Number(b.a.CODECS.includes('ec-3'))-Number(a.a.CODECS.includes('ec-3'))||Number(b.a.BANDWIDTH)-Number(a.a.BANDWIDTH))[0];
  let leaf=lossless?.leaf||new URL(selected.uri,asset.assetURL).href;
  const audio=lines.filter(s=>s.startsWith('#EXT-X-MEDIA:')).map(s=>attr(s.slice(13))).find(a=>a.TYPE==='AUDIO'&&a['GROUP-ID']===selected.a.AUDIO&&a.URI&&/JOC/.test(a.CHANNELS||''));
  if(audio&&!lossless)leaf=new URL(audio.URI,asset.assetURL).href;
  const [mediaBytes,certificate]=lossless?[null,new Uint8Array()]:await Promise.all([bytes(leaf),bytes(asset.keyCertURL,131072)]);
  const media=lossless?.list||new TextDecoder().decode(mediaBytes).split(/\r?\n/).map(s=>s.trim());
  const licences=[],segments=[];let map=null,slice=null,end=0,previous='',duration=0,start=0,keyIndex=-1;
  for(const line of media){
   if(line.startsWith('#EXT-X-KEY:')){
    const a=attr(line.slice(11));
    if(lossless){
     if(a.KEYFORMAT!=='com.apple.streamingkeydelivery')continue;
     if(a.METHOD!=='SAMPLE-AES'||typeof a.URI!=='string'||a.URI.length>512||!/^skd:\/\/itunes\.apple\.com\/[A-Za-z0-9/_=.-]+$/.test(a.URI))throw Error('SPATIAL_SOURCE_UNSUPPORTED');
     keyIndex=licences.findIndex(v=>v.keyuri===a.URI);
     if(keyIndex<0){if(licences.length>=16)throw Error('SPATIAL_SOURCE_LIMIT');keyIndex=licences.length;licences.push({keyuri:a.URI});}
     continue;
    }
    if(!widevine(a))continue;
    const keyuri=canonical(a.URI);keyIndex=licences.findIndex(v=>v.keyuri===keyuri);
    if(keyIndex<0){
     const raw=a.URI.includes('base64,')?decode(a.URI.split('base64,')[1]):new TextEncoder().encode(a.URI);let pssh=raw;
     if(raw.length===16){pssh=new Uint8Array(52);pssh.set([0,0,0,52,112,115,115,104,0,0,0,0,237,239,139,169,121,214,74,206,163,200,39,220,213,29,33,237,0,0,0,20,8,1,18,16]);pssh.set(raw,36);}
     if(pssh.length>131072||licences.length>=16)throw Error('SPATIAL_SOURCE_LIMIT');
     keyIndex=licences.length;licences.push({keyuri,pssh:encode(pssh)});
    }
   } else if(line.startsWith('#EXT-X-MAP:')){const a=attr(line.slice(11));map={url:new URL(a.URI,leaf).href,range:a.BYTERANGE?range(a.BYTERANGE):null};}
   else if(line.startsWith('#EXT-X-BYTERANGE:'))slice=line.slice(17);
   else if(line.startsWith('#EXTINF:'))duration=Number(line.slice(8).split(',')[0]);
   else if(line&&!line.startsWith('#')){
    if(!map||keyIndex<0||!Number.isFinite(duration)||duration<=0||duration>30||segments.length>=4096)throw Error('SPATIAL_SOURCE_UNSUPPORTED');
    const url=new URL(line,leaf).href,part=slice?range(slice,url===previous?end:0):null;
    segments.push({url,range:part,map,keyIndex,start,duration});start+=duration;previous=url;end=part?part.start+part.length:0;slice=null;duration=0;
   }
  }
  if(!segments.length)throw Error('SPATIAL_SOURCE_UNSUPPORTED');
  check();if(playback&&!room())throw Error('SPATIAL_BUSY');
  const item=Object.create(current),contextId=playback?crypto.randomUUID():undefined;
  Object.defineProperty(item,'keyURLs',{value:{'hls-key-server-url':asset.keyServerURL,'widevine-cert-url':asset.keyCertURL}});
  if(playback)contexts.set(contextId,{item,asset,licences,segments,cache:null,controllers:new Set(),requestKey:params.requestKey,analysis});
  const a=current.attributes||{},art=a.artwork?.url||'';
  const names={'atmos':'dolby-atmos','surround':'dolby-audio','hiResLossless':'hi-res-lossless'};
  const formats=[...new Set([...(Array.isArray(a.audioVariants)?a.audioVariants:[]),...(Array.isArray(a.audioTraits)?a.audioTraits:[])].map(v=>names[v]||v).filter(v=>['dolby-atmos','dolby-audio','hi-res-lossless','lossless','lossy-stereo'].includes(v)))];
  const metadata={id:String(params.id||current.id),catalogId:String(current.catalogId||current.id),title:String(a.name||''),artist:String(a.artistName||''),album:String(a.albumName||''),duration:Number(a.durationInMillis||0)/1000,image:art.replace('{w}','1200').replace('{h}','1200'),availableFormats:formats.length?formats:lossless?['lossless']:selected.a.CODECS.includes('ec-3')?['dolby-atmos']:['lossy-stereo'],authorized:true,ready:true};
  const prepared={metadata,codec:lossless?'alac':selected.a.CODECS.includes('ec-3')?'eac3':'aac',drm:lossless?'fairplay':'widevine',contextId,certificate:encode(certificate),licences:licences.map(v=>lossless?{uri:v.keyuri}:{pssh:v.pssh}),segments:segments.map(({start,duration,keyIndex})=>({start,duration,keyIndex}))};
  if(params.id!==undefined){
   recent.items.delete(cacheKey);
   recent.items.set(cacheKey,{time:Date.now(),context:{item,asset,licences:licences.map(v=>({...v})),segments},prepared:{...prepared,contextId:undefined}});
   while(recent.items.size>4)recent.items.delete(recent.items.keys().next().value);
  }
  return priming?{ready:true}:prepared;
  }finally{if(job&&preparing.get(params.requestKey)===job)preparing.delete(params.requestKey);}
 }
 const ctx=contexts.get(params.contextId);if(!ctx)throw Error('SPATIAL_STALE_CONTEXT');
 if(params.action==='license'){
  const index=Number(params.index),licence=ctx.licences[index];
  if(!Number.isInteger(index)||!licence||typeof params.challenge!=='string'||params.challenge.length>174764)throw Error('INVALID_ARGUMENTS');
  const response=await music.services.license.requestLicense(ctx.item,{keyuri:licence.keyuri,licenseChallenge:decode(params.challenge)},{userInitiated:true});
  if(response.status!==0||typeof response.license!=='string'){
   const error=Error(response.status===-1004?'DEVICE_LIMIT':'SPATIAL_LICENSE_REJECTED');
   if(Number.isInteger(response.status))error.appleStatus=response.status;throw error;
  }
  licence.response=response;return {license:response.license};
 }
 if(params.action==='segment'||params.action==='prefetch'){
  const index=Number(params.index),offset=Number(params.offset||0),segment=ctx.segments[index];
  if(!Number.isInteger(index)||!segment||!Number.isSafeInteger(offset)||offset<0||offset>18874368)throw Error('INVALID_ARGUMENTS');
  if(ctx.cache?.index!==index){
   const cache={index};ctx.cache=cache;
   cache.loading=Promise.all([bytes(segment.map.url,1048576,segment.map.range,ctx,true),bytes(segment.url,16777216,segment.range,ctx,true)]).then(([init,body])=>{
    const data=new Uint8Array(init.length+body.length);data.set(init);data.set(body,init.length);
    Object.assign(cache,{data,bodyKind:new TextDecoder().decode(body.subarray(4,8)).replace(/[^a-z0-9 ]/gi,'?'),initBytes:init.length,originalOffset:new URL(segment.map.url).origin+new URL(segment.map.url).pathname===new URL(segment.url).origin+new URL(segment.url).pathname?(segment.range?.start||0):0});
   }).catch(error=>{if(ctx.cache===cache)ctx.cache=null;throw error;});
  }
  // A cancelled read may finish after a seek starts another segment. Capture
  // its own entry before awaiting; never splice bytes from the newer entry.
  const cache=ctx.cache;await cache.loading;
  if(params.action==='prefetch')return {ready:true};
  const data=cache.data;if(offset>=data.length)throw Error('INVALID_ARGUMENTS');
  // Stay below the worker's 4 MiB JSON input bound after base64, while
  // avoiding dozens of renderer round trips for a Hi-Res opening segment.
  return {data:encode(data.subarray(offset,offset+2097152)),total:data.length,initBytes:cache.initBytes,originalOffset:cache.originalOffset,bodyKind:cache.bodyKind};
 }
 if(params.action==='close'){
  close(params.contextId,ctx);
  return {closed:true};
 }
 throw Error('UNSUPPORTED');
}
