'use strict';
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const host='https://audio-ssl.itunes.apple.com',requests=[],fetches=[];
const key=n=>Buffer.from(Uint8Array.from({length:16},(_,i)=>i+n)).toString('base64');
let noAtmos=false,heldSegment=null,transientBody=false,advertiseAtmos=false;
const files={
 '/master':()=>`#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=768000,CODECS="${noAtmos?'mp4a.40.2':'ec-3'}"\neac3.m3u8?session=NEVER_EXPORT\n`,
 '/extended':()=>`#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1800000,CODECS="alac"\nlossless.m3u8?session=NEVER_EXPORT\n`,
 '/lossless.m3u8':()=>`#EXTM3U\n#EXT-X-KEY:METHOD=SAMPLE-AES,KEYFORMAT="com.apple.streamingkeydelivery",URI="skd://NEVER_EXPORT"\n#EXTINF:10,\nprivate-audio.mp4\n`,
 '/eac3.m3u8':()=>`#EXTM3U\n#EXT-X-KEY:METHOD=SAMPLE-AES,KEYFORMAT="com.widevine",URI="data:;base64,${key(0)}"\n#EXT-X-MAP:URI="audio.mp4",BYTERANGE="100@0"\n#EXT-X-KEY:METHOD=SAMPLE-AES,KEYFORMAT="com.widevine",URI="data:;base64,${key(1)}"\n#EXTINF:10,\n#EXT-X-BYTERANGE:20@100\naudio.mp4\n#EXT-X-ENDLIST\n`,
 '/certificate':()=>new Uint8Array([1,2,3]),'/audio.mp4':()=>Uint8Array.from({length:120},(_,i)=>i)
};
const music={isAuthorized:true,storefrontId:'us',api:{music:async(url)=>{assert.equal(url,'/v1/catalog/us/songs/789');return {data:{data:[{id:'789',attributes:{name:'Next song',artistName:'Example',durationInMillis:180000,audioTraits:advertiseAtmos?['atmos','lossless']:[],playParams:{id:'789',kind:'song'},extendedAssetUrls:{enhancedHls:host+'/extended?session=NEVER_EXPORT'}}}]}};}},nowPlayingItem:{id:'123',privateToken:'NEVER_EXPORT'},
 _playbackController:{services:{store:{storekit:{hasMusicSubscription:async()=>true}}}},
 services:{assetResolver:{resolveCatalogSongAsset:async(item,options)=>{
  assert.equal(options.hlsEnhancedAsset,true);assert.equal(options.subscription,true);
  return {assetURL:host+'/master?session=NEVER_EXPORT',keyServerURL:host+'/license',keyCertURL:host+'/certificate'};
 }},license:{requestLicense:async(item,params)=>{requests.push(params);return {status:0,license:'b3BhcXVl'};},revokeLicense:async()=>{}}}};
const context=vm.createContext({location:{origin:'https://music.apple.com'},window:{MusicKit:{getInstance:()=>music}},
 crypto:{randomUUID:()=>String(Math.random())},URL,TextEncoder,TextDecoder,Uint8Array,Map,AbortController,setTimeout,clearTimeout,
 atob:s=>Buffer.from(s,'base64').toString('binary'),btoa:s=>Buffer.from(s,'binary').toString('base64'),
 fetch:async(url,options)=>{
  fetches.push(String(url));
  const u=new URL(url);assert.equal(u.origin,host);assert.equal(options.credentials,'omit');
  if(u.pathname==='/audio.mp4'&&options.headers.Range==='bytes=100-119'){
   if(heldSegment)await heldSegment;
   if(transientBody){transientBody=false;return {ok:false,status:503};}
  }
  const file=files[u.pathname];assert(file,u.pathname);const raw=file();let bytes=typeof raw==='string'?new TextEncoder().encode(raw):raw;
  const range=options.headers.Range;let status=200;
  if(range){const m=/bytes=(\d+)-(\d+)/.exec(range);assert(m);bytes=bytes.slice(Number(m[1]),Number(m[2])+1);status=206;}
  let read=false;return {ok:true,status,body:{getReader:()=>({read:async()=>read?{done:true}:(read=true,{done:false,value:bytes}),cancel:async()=>{}})}};
 }});
vm.runInContext(fs.readFileSync('src/apple_web_host/spatial_source.js','utf8'),context);
const call=params=>context.emberboxSpatialSource(params);
(async()=>{
 const prepared=await call({action:'prepare'});
 assert.equal(prepared.segments.length,1);assert.equal(prepared.segments[0].keyIndex,1);
 assert.equal(prepared.licences.length,2);assert(!JSON.stringify(prepared).includes('NEVER_EXPORT'));
 const id=prepared.contextId;
 transientBody=true;const first=await call({action:'segment',contextId:id,index:0,offset:0});
 assert(!transientBody,'A temporary CDN error should be retried once');
 assert.equal(first.total,120);assert.deepEqual(Buffer.from(first.data,'base64'),Buffer.from(Uint8Array.from({length:120},(_,i)=>i)));
 const rest=await call({action:'segment',contextId:id,index:0,offset:100});assert.equal(Buffer.from(rest.data,'base64').length,20);
 // A slow pre-seek segment must not overwrite the newly selected segment's
 // cache, or cause duplicate downloads for concurrent reads of that segment.
 const ctx=context.window.__emberSpatialContexts.get(id);ctx.cache=null;
 files['/second.mp4']=()=>new Uint8Array(120).fill(9);
 ctx.segments.push({...ctx.segments[0],url:host+'/second.mp4'});
 let releaseSegment;heldSegment=new Promise(resolve=>releaseSegment=resolve);
 const late=call({action:'segment',contextId:id,index:0,offset:0});
 await new Promise(resolve=>setImmediate(resolve));
 const fetchCount=fetches.length;
 const pair=await Promise.all([call({action:'segment',contextId:id,index:1,offset:0}),call({action:'segment',contextId:id,index:1,offset:100})]);
 assert.equal(fetches.length-fetchCount,2,'Concurrent reads must share the same init/body request');
 assert.equal(Buffer.from(pair[0].data,'base64').at(-1),9);
 releaseSegment();heldSegment=null;
 assert.equal(Buffer.from((await late).data,'base64').at(-1),119);
 assert.equal(ctx.cache.index,1,'The superseded segment replaced the current seek cache');
 await call({action:'license',contextId:id,index:1,challenge:'Y2hhbGxlbmdl'});
 assert(requests.at(-1).keyuri.endsWith(key(1)),'License must correspond to the active media key, not initialization key');
 await assert.rejects(call({action:'segment',contextId:id,index:-1}),/INVALID_ARGUMENTS/);
 await assert.rejects(call({action:'segment',contextId:id,index:0,offset:120}),/INVALID_ARGUMENTS/);
 const prefetch=await call({action:'prefetch',contextId:id,index:1});
 assert.equal(prefetch.ready,true);assert.equal(prefetch.data,undefined);const beforePrefetch=fetches.length;await call({action:'segment',contextId:id,index:1});
 assert.equal(fetches.length,beforePrefetch,'The prefetch cache was not shared with the decoder');
 files['/hires.mp4']=()=>new Uint8Array(3*1024*1024).fill(9);
 ctx.segments.push({...ctx.segments[0],url:host+'/hires.mp4',range:null});
 const large=await call({action:'segment',contextId:id,index:2});
 assert.equal(Buffer.from(large.data,'base64').length,2*1024*1024);
 assert(Buffer.byteLength(JSON.stringify({type:'response',result:large})+'\n')<4*1024*1024,'Chunk exceeds the native worker protocol bound');
 const largeTail=await call({action:'segment',contextId:id,index:2,offset:2*1024*1024});
 const reconstructed=Buffer.concat([Buffer.from(large.data,'base64'),Buffer.from(largeTail.data,'base64')]);
 assert.equal(reconstructed.length,3*1024*1024+100);assert(reconstructed.subarray(100).every(v=>v===9));
 await call({action:'close',contextId:id});await assert.rejects(call({action:'segment',contextId:id,index:0}),/STALE/);
 noAtmos=true;await assert.rejects(call({action:'prepare'}),/NO_ATMOS_ASSET/);
 const stereo=await call({action:'prepare',allowStereo:true,kind:'songs',id:'789'});
 assert.equal(stereo.codec,'aac');assert.equal(stereo.metadata.id,'789');assert.equal(stereo.metadata.title,'Next song');
 assert(!JSON.stringify(stereo).includes('NEVER_EXPORT'));await call({action:'close',contextId:stereo.contextId});
 const count=requests.length;
 const inspection=await call({action:'inspect',kind:'songs',id:'789',extended:true});
 assert.equal(inspection.variants[0].codecs[0],'alac');assert.equal(inspection.protection[0].fairplay,true);
 assert.equal(inspection.protection[0].widevine,false);assert.equal(requests.length,count,'Format inspection must not request a license');
 assert(!JSON.stringify(inspection).includes('NEVER_EXPORT'));assert.equal(context.window.__emberSpatialContexts.size,0);
 files['/lossless.m3u8']=()=>`#EXTM3U\n#EXT-X-KEY:METHOD=SAMPLE-AES,KEYFORMAT="com.apple.streamingkeydelivery",URI="skd://itunes.apple.com/P000000000/s1/e1"\n#EXT-X-MAP:URI="audio.mp4",BYTERANGE="100@0"\n#EXT-X-KEY:METHOD=SAMPLE-AES,KEYFORMAT="com.apple.streamingkeydelivery",URI="skd://itunes.apple.com/P123456789/s1/e1"\n#EXTINF:10,\n#EXT-X-BYTERANGE:20@100\naudio.mp4\n#EXT-X-ENDLIST\n`;
 const lossless=await call({action:'prepare',fairplay:true,allowStereo:true,kind:'songs',id:'789'});
 assert.equal(lossless.codec,'alac');assert.equal(lossless.drm,'fairplay');assert.equal(lossless.certificate,'');
 assert.equal(lossless.segments[0].keyIndex,1);assert.equal(lossless.licences.length,2);
 assert.equal(lossless.licences[1].uri,'skd://itunes.apple.com/P123456789/s1/e1');
 assert(!JSON.stringify(lossless).includes('NEVER_EXPORT'));assert.equal(requests.length,count);
 await call({action:'close',contextId:lossless.contextId});
 advertiseAtmos=true;
 const missingAtmos=await call({action:'prepare',fresh:true,fairplay:true,allowStereo:true,kind:'songs',id:'789'});
 assert.equal(missingAtmos.codec,'alac','A catalogue Atmos badge does not justify dropping to AAC when only ALAC is offered');
 await call({action:'close',contextId:missingAtmos.contextId});
 const originalLossless=files['/lossless.m3u8'];
 files['/lossless.m3u8']=()=> '#EXTM3U';
 await assert.rejects(call({action:'prepare',fresh:true,fairplay:true,allowStereo:true,kind:'songs',id:'789'}),/PREMIUM_UNAVAILABLE/);
 files['/lossless.m3u8']=originalLossless;advertiseAtmos=false;
 // Browsing/hover primes the exact maximum-quality descriptor without a
 // decoder context, licence request or audio download, even with both decks
 // occupied. Playback still gets a fresh context and checks subscription.
 context.window.__emberSpatialRecent.items.clear();
 const slotA=await call({action:'prepare',fairplay:true,allowStereo:true,kind:'songs',id:'789'});
 const slotB=await call({action:'prepare',fairplay:true,kind:'songs',id:'789'});
 context.window.__emberSpatialRecent.items.clear();
 const audioBefore=fetches.filter(u=>new URL(u).pathname==='/audio.mp4').length;
 const primed=await call({action:'prime',requestKey:'native-90',fairplay:true,allowStereo:true,kind:'songs',id:'789'});
 assert.equal(primed.ready,true);assert.deepEqual(Object.keys(primed),['ready']);
 assert.equal(context.window.__emberSpatialContexts.size,2);assert.equal(requests.length,count);
 assert.equal(fetches.filter(u=>new URL(u).pathname==='/audio.mp4').length,audioBefore);
 await call({action:'close',contextId:slotA.contextId});await call({action:'close',contextId:slotB.contextId});
 const primeFetches=fetches.length;
 const primedPlay=await call({action:'prepare',fairplay:true,allowStereo:true,kind:'songs',id:'789'});
 assert.equal(primedPlay.codec,'alac','Manifest priming must never cache web AAC in place of Lossless');
 assert.equal(primedPlay.drm,'fairplay');assert.equal(fetches.length,primeFetches);
 await call({action:'close',contextId:primedPlay.contextId});
 noAtmos=false;
 const spatial=await call({action:'prepare',fairplay:true,kind:'songs',id:'789'});
 assert.equal(spatial.codec,'eac3','Atmos retains priority over the optional stereo Lossless path');
 await call({action:'close',contextId:spatial.contextId});
 const recoveredLossless=await call({action:'prepare',fairplay:true,kind:'songs',id:'789',preferLossless:true,fresh:true});
 assert.equal(recoveredLossless.codec,'alac','An Atmos recovery can request the available ALAC instead of AAC');
 await call({action:'close',contextId:recoveredLossless.contextId});
 const fetched=fetches.length;
 const replay=await call({action:'prepare',fairplay:true,kind:'songs',id:'789'});
 assert.equal(replay.codec,'eac3');assert.notEqual(replay.contextId,spatial.contextId);
 assert.equal(fetches.length,fetched,'Replaying a recent track should reuse bounded manifest descriptors');
 assert.equal(context.window.__emberSpatialContexts.size,1);
 assert(!context.window.__emberSpatialContexts.get(replay.contextId).licences.some(v=>v.response),'A descriptor cache must not retain DRM leases');
 await call({action:'close',contextId:replay.contextId});
 assert(context.window.__emberSpatialRecent.items.size<=4);
 // A new click can finish while an old catalogue API is still waiting.
 const originalApi=music.api.music;let unblockOld;
 music.api.music=async(url,options)=>{
  if(url.endsWith('/111'))await new Promise(resolve=>unblockOld=resolve);
  return originalApi('/v1/catalog/us/songs/789',options);
 };
 const outdated=call({action:'prepare',requestKey:'native-100',kind:'songs',id:'111',fairplay:true});
 await new Promise(resolve=>setImmediate(resolve));
 const latest=await call({action:'prepare',requestKey:'native-101',kind:'songs',id:'789',fairplay:true});
 assert.equal(context.window.__emberSpatialContexts.size,1);
 unblockOld();await assert.rejects(outdated,/SPATIAL_CANCELLED/);
 assert.equal(context.window.__emberSpatialContexts.size,1,'A cancelled preparation leaked another source context');
 assert.equal(context.window.__emberSpatialPreparing.size,0);await call({action:'close',contextId:latest.contextId});music.api.music=originalApi;
 const lateContext=await call({action:'prepare',requestKey:'native-102',kind:'songs',id:'789',fairplay:true});
 assert.equal(context.window.__emberSpatialContexts.size,1);
 await call({action:'cancel-prepare',requestKey:'native-102'});assert.equal(context.window.__emberSpatialContexts.size,0);
 await assert.rejects(call({action:'segment',contextId:lateContext.contextId,index:0}),/STALE/);
 // The analyzer has one separate context; both playback decks retain theirs.
 const playerA=await call({action:'prepare',kind:'songs',id:'789',fairplay:true});
 const playerB=await call({action:'prepare',kind:'songs',id:'789',fairplay:true});
 const peaks=await call({action:'prepare',kind:'songs',id:'789',fairplay:true,waveform:true,requestKey:'native-103'});
 assert.equal(context.window.__emberSpatialContexts.size,3);
 await assert.rejects(call({action:'prepare',kind:'songs',id:'789',fairplay:true}),/SPATIAL_BUSY/);
 await assert.rejects(call({action:'prepare',kind:'songs',id:'789',fairplay:true,waveform:true}),/SPATIAL_BUSY/);
 await call({action:'close',contextId:peaks.contextId});
 assert(context.window.__emberSpatialContexts.has(playerA.contextId)&&context.window.__emberSpatialContexts.has(playerB.contextId));
 await call({action:'close',contextId:playerA.contextId});await call({action:'close',contextId:playerB.contextId});
 // Saved-playlist IDs resolve through their exact catalogue mapping, never
 // the library relationship endpoint which may be unavailable or stalled.
 const savedPlaylistApi=music.api.music,libraryCalls=[];
 music.api.music=async endpoint=>{
  libraryCalls.push(endpoint);
  if(endpoint==='/v1/me/library/songs/i.legacy')return {data:{data:[{attributes:{playParams:{catalogId:'789'}}}]}};
  assert.equal(endpoint,'/v1/catalog/us/songs/789','Unexpected library relationship round trip');
  return savedPlaylistApi(endpoint);
 };
 context.window.__emberLibraryCatalog=new Map([['i.saved','789']]);
 const saved=await call({action:'prepare',kind:'library-songs',id:'i.saved',fairplay:true,allowStereo:true});
 assert.equal(saved.metadata.id,'i.saved');assert.equal(saved.metadata.catalogId,'789');
 assert.deepEqual(libraryCalls,['/v1/catalog/us/songs/789']);
 await call({action:'close',contextId:saved.contextId});libraryCalls.length=0;
 const legacy=await call({action:'prepare',kind:'library-songs',id:'i.legacy',fairplay:true,allowStereo:true});
 assert.equal(legacy.metadata.catalogId,'789');
 assert.deepEqual(libraryCalls,['/v1/me/library/songs/i.legacy','/v1/catalog/us/songs/789']);
 await call({action:'close',contextId:legacy.contextId});
 music.api.music=savedPlaylistApi;
 // A hung Apple lookup must fail with a bounded error and free the job.
 music.api.music=()=>new Promise(()=>{});
 context.setTimeout=(fn,ms)=>setTimeout(fn,ms===4500?5:ms);
 await assert.rejects(call({action:'prepare',requestKey:'native-900',kind:'library-songs',id:'i.stalled',fairplay:true}),/SPATIAL_NETWORK/);
 assert.equal(context.window.__emberSpatialPreparing.size,0);
 assert.equal(context.window.__emberSpatialContexts.size,0);
 context.setTimeout=setTimeout;music.api.music=savedPlaylistApi;
 music.isAuthorized=false;await assert.rejects(call({action:'prepare'}),/SIGN_IN_REQUIRED/);
 assert.equal(context.window.__emberSpatialRecent,undefined,'Sign-out must discard recent descriptors');
 console.log('PASS spatial source: enhanced rendition, key rotation, ranges, bounds, stale contexts and private URL/token isolation');
})().catch(e=>{console.error(e);process.exitCode=1;});
