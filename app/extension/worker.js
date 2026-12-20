'use strict';
const host='local.suisheng.captions';
const soundURL=chrome.runtime.getURL('offscreen.html');
let current=null, closing=Promise.resolve();
const badge=(id,text,color='#08796e')=>{
  chrome.action.setBadgeBackgroundColor({tabId:id,color}).catch(()=>{});
  chrome.action.setBadgeText({tabId:id,text}).catch(()=>{});
};
const manualURL=chrome.runtime.getURL('help.html');
const openManual=()=>chrome.runtime.openOptionsPage();
chrome.commands?.onCommand.addListener(command=>{if(command==='open-local')openManual()});
async function toPage(s,m){
  const msg={...m,to:'overlay',sid:s.sid};
  if(s.client){s.client.postMessage(msg);return true}
  return chrome.tabs.sendMessage(s.tab,msg,{frameId:0});
}
const notify=(s,text)=>toPage(s,{type:'notice',text}).catch(()=>{});
const resetHost=s=>post(s,{type:'reset',gen:s.gen,fast:s.fast,eco:s.eco});
function trace(reason){
  // One event code and time only. No origin or media data.
  chrome.storage.local.set({lastEvent:{reason,at:Date.now()}}).catch(()=>{});
}
function post(s,msg){
  if(s!==current||!s.port)return;
  try{s.port.postMessage(msg)}catch{retry(s,s.port)}
}
function retry(s,p){
  if(!p||s!==current||s.port!==p)return;
  resetAudio(s);syncAnalysis(s);s.lead=[];s.graceful=false;s.port=null;s.ready=false;s.connected=false;s.gen++;
  try{p.disconnect()}catch{}
  if(Date.now()-s.lastRetry>120000)s.retries=0;
  s.lastRetry=Date.now();s.retries++;
  if(s.retries>2)return stop(s,'本机字幕程序连接失败，请点扩展图标重试','host_error');
  trace('host_restart');notify(s,'正在重新连接本机字幕程序…');
  badge(s.tab,'…');clearTimeout(s.timer);
  s.retry=setTimeout(()=>{
    if(current!==s)return;
    s.timer=setTimeout(()=>stop(s,'字幕服务启动超时','host_timeout'),45000);
    connect(s);
  },750*s.retries);
}
function connect(s){
  const port=s.port=chrome.runtime.connectNative(host);
  s.lastBeat=Date.now();
  let closingTimer;
  s.finish=reason=>{
    try{
      port.postMessage({type:'stop',reason});
      if(s.graceful){
        closingTimer=setTimeout(()=>{try{port.disconnect()}catch{}},2600);
        return;
      }
    }catch{}
    try{port.disconnect()}catch{}
  };
  port.onDisconnect.addListener(()=>{
    if(closingTimer)clearTimeout(closingTimer);
    const reason=chrome.runtime.lastError?.message||'';
    if(current!==s||port!==s.port)return;
    if(reason.includes('not found'))stop(s,'未找到本机字幕程序，请检查安装。','host_error');
    else retry(s,port);
  });
  port.onMessage.addListener(msg=>{
    if(s!==current||s.port!==port)return;
    s.lastBeat=Date.now();
    if(msg.type==='pong'){if(!msg.healthy)retry(s,port);return}
    if(msg.type==='handoff'){notify(s,'已切换到桌面字幕');return stop(s,'','handoff')}
    if(msg.type==='error')return stop(s,msg.text,'host_error');
    if(msg.type==='warning')return notify(s,msg.text);
    if(msg.type==='fallback'&&s.client&&msg.gen===s.gen){
      s.fileEnabled=false;toPage(s,{type:'fallback',fileGen:s.fileGen}).catch(()=>{});return;
    }
    if(msg.type==='ready'){
      s.fileEnabled=!!s.localFile&&!!msg.localFile;s.fileGen=undefined;
      s.graceful=msg.graceful===true;s.version=msg.version||'';s.ranked=msg.ranked===true;s.connected=true;
      if(s.retries)post(s,{type:'event',reason:'host_recovered'});
      return ready(s);
    }
    if(msg.type==='cue'&&msg.gen===s.gen){
      if(msg.queue>.45)s.slowUntil=Date.now()+6000;
      toPage(s,s.client?{...msg,fileGen:s.fileGen}:{...msg,revision:s.revision}).catch(()=>{s.misses++});
    }
  });
  post(s,{type:'init',resume:!!s.retries,audio:s.mode==='audio',localFile:!!s.client&&!!s.localFile});
}
function check(s){
  if(current!==s||!s.ready)return;
  if(s.mode!=='zh'){
    if(Date.now()-s.lastBeat>30000){retry(s,s.port);return}
    post(s,{type:'ping'});
  }
  if(s.misses>=3)return stop(s,'字幕页已断开','pagehide');
  if(!s.clock||Date.now()-s.clock.when>5000){
    toPage(s,{type:'probe'}).then(ok=>{s.misses=ok?0:s.misses+1}).catch(()=>s.misses++);
  }
  if(s.capture&&s.enabled&&!s.repairing&&s.clock?.playing&&!s.clock.cached&&Date.now()-s.lastPacket>2200){
    s.repairing=true;
    chrome.runtime.sendMessage({to:'sound',type:'resume',sid:s.sid}).then(r=>{
      if(s!==current||!s.clock?.playing||s.clock.cached||r?.skipped)return;
      if(!r?.ok&&Date.now()-s.lastPacket>2200)stop(s,'音频共享已结束，点扩展图标重新开启','audio_ended');
      else if(r?.ok&&Date.now()-s.lastPacket<2200&&Date.now()-s.lastResume>15000){
        s.lastResume=Date.now();post(s,{type:'event',reason:'audio_resumed'});
      }
    }).catch(()=>{if(s===current&&s.enabled)stop(s,'音频页面不可用，请重新开启','offscreen')})
      .finally(()=>{s.repairing=false});
  }
}
function stop(s,error='',reason='manual'){
  if(!s||s!==current)return closing;
  current=null;trace(reason);removeBuffer(s);clearTimeout(s.rebind);
  chrome.tabs.onRemoved.removeListener?.(removed);
  chrome.tabs.onUpdated.removeListener?.(updated);
  clearTimeout(s.timer);clearTimeout(s.retry);clearInterval(s.watch);
  s.lead=[];if(s.port)s.finish(reason);
  badge(s.tab,error?'!':null,error?'#b54926':'#a14700');
  closing=(async()=>{
    await toPage(s,{type:'stop',error}).catch(()=>{});
    if(s.capture){
      if(s.opening)await s.opening.catch(()=>{});
      await chrome.runtime.sendMessage({to:'sound',type:'stop'}).catch(()=>{});
      await chrome.offscreen.closeDocument().catch(()=>{});
    }
  })();
  return closing;
}
function syncAnalysis(s){
  if(!s.audioOpen||!s.clock||s!==current)return;
  const enabled=!!s.clock.playing&&!s.clock.cached&&!s.skipLive;
  if(s.enabled===enabled&&s.audioRevision===s.revision)return;
  s.audioRevision=s.revision;
  s.enabled=enabled;
  if(enabled)s.lastPacket=Date.now();
  chrome.runtime.sendMessage({to:'sound',type:'analysis',sid:s.sid,enabled,revision:s.revision}).then(r=>{
    if(!r?.ok&&s.enabled===enabled)s.enabled=undefined;
  }).catch(()=>{s.enabled=undefined});
}
async function capture(s){
  s.capture=true;
  const exists=chrome.offscreen.hasDocument?await chrome.offscreen.hasDocument():
    (await chrome.runtime.getContexts({contextTypes:['OFFSCREEN_DOCUMENT']})).length>0;
  if(s!==current)return;
  if(!exists){
    s.opening=chrome.offscreen.createDocument({url:'offscreen.html',reasons:['USER_MEDIA'],justification:'仅获取当前标签页原声，在本机生成中文字幕。'});
    await s.opening;
  }
  if(s!==current)return;
  const id=await chrome.tabCapture.getMediaStreamId({targetTabId:s.tab});
  if(s!==current)return;
  const res=await chrome.runtime.sendMessage({to:'sound',type:'open',id,sid:s.sid});
  if(!res?.ok)throw new Error(res?.error||'音频未启动');
  s.audioOpen=true;syncAnalysis(s);
}
function ready(s) {
  if(s!==current||!s.connected||!s.captured||s.ready)return;
  s.ready=true;
  clearTimeout(s.timer);
  badge(s.tab,'中');
  resetHost(s);
  // On a webpage playback continues while the local recognizer starts.
  // Drain only this generation's last 40 mono frames (2.56 s) after reset.
  const lead=s.lead||[];s.lead=[];
  if(s.clock?.playing&&!s.clock.cached){
    const now=Date.now();
    for(const frame of lead){
      if(!s.ready)break;
      if(frame.packet.gen===s.gen&&now-frame.when<=2600)post(s,frame.packet);
    }
  }
  toPage(s,{type:'ready',mode:s.mode,localFile:!!s.fileEnabled,version:s.version||'',ranked:s.ranked===true}).catch(()=>stop(s,'','pagehide'));
}
async function toggle(tab){
  if(!tab?.id)return;
  if(tab.url?.split('#')[0]===manualURL){
    chrome.runtime.sendMessage({to:'local-player',type:'toggle',tab:tab.id}).catch(()=>{});
    return;
  }
  if(current){
    const again=current.tab===tab.id;
    await stop(current,'',again?'manual':'switch');
    if(again)return;
  }
  await closing;
  const s=current={tab:tab.id,sid:crypto.randomUUID(),gen:0,ready:false,mode:'audio',page:(tab.url||'').split(/[?#]/)[0],clock:null,retries:0,lastRetry:0,misses:0,lastPacket:Date.now(),lastResume:0,fast:false,eco:true};
  badge(s.tab,'…');
  observe(s);
  s.timer=setTimeout(()=>stop(s,'启动超时，请确认本机 Ollama 可以运行。','timeout'),65000);
  try{
    const rows=await chrome.scripting.executeScript({target:{tabId:s.tab},files:['overlay.js']});
    s.doc=rows?.[0]?.documentId;
    if(current!==s)return;
    const answer=await toPage(s,{type:'start'});
    if(current!==s)return;
    if(!answer?.ok)return stop(s,'没有找到视频，请在网页播放器内开启。');
    s.mode=answer.mode;
    if(s.mode==='zh'){
      s.connected=s.captured=true;
      ready(s);return;
    }
    connect(s);
    if(s.mode==='audio'){startBuffer(s);await capture(s)}
    s.captured=true;
    ready(s);
  }catch(e){
    if(s===current)stop(s,'无法开启字幕 · '+String(e.message).slice(0,110));
  }
}
chrome.action.onClicked.addListener(toggle);
chrome.runtime.onMessage.addListener((m,sender)=>{
  const s=current;
  if(!s||m.to!=='worker'||m.sid!==s.sid||sender.id!==chrome.runtime.id)return;
  if(sender.url===soundURL){
    if(m.type==='ended'){stop(s,'标签页音频已停止','audio_ended');return}
    if(m.type==='pcm'){
      if(m.revision!==s.revision&&s.audioOpen)return;
      s.lastPacket=Date.now();
    }
    if(m.type!=='pcm'||s.mode!=='audio'||!s.capture||!s.clock?.playing||s.clock.cached)return;
    const c=s.clock;
    const elapsed=(Date.now()-c.when)/1000;
    if(elapsed>1.5)return;
    const packet={type:'pcm',pcm:m.pcm,audible:m.audible,rate:c.rate,gen:s.gen,at:c.t+elapsed*c.rate};
    livePacket(s,packet);
    return;
  }
  if(s.client||sender.tab?.id!==s.tab||sender.frameId!==0)return;
  if(m.type==='manual'){openManual();return}
  pageEvent(s,m);
});
function pageEvent(s,m){
  if(m.type==='end'){stop(s,'',m.reason||'manual');return}
  if(m.type==='event'){
    if(s.capture&&['source_rebound','element_rebound'].includes(m.reason)){
      clearTimeout(s.rebind);
      removeBuffer(s).then(()=>{if(current===s)s.rebind=setTimeout(()=>startBuffer(s),250)});
    }
    post(s,{type:'event',reason:m.reason});return
  }
  if(m.type==='clock'){
    if(m.reset||!m.playing||m.cached)s.lead=undefined;
    if(!s.client&&Number.isInteger(m.revision))s.revision=m.revision;
    if(m.reset)resetAudio(s);
    s.fast=!!m.fast;s.eco=!!m.eco;s.misses=0;
    s.clock={t:m.t,rate:m.rate,playing:m.playing,when:Date.now(),cached:m.cached};
    syncAnalysis(s);scheduleAudio(s);
    if(m.reset){
      s.gen++;
      if(s.ready)resetHost(s);
    }
  }else if(m.type==='track'&&s.ready&&s.mode==='ja'){
    post(s,{type:'track',text:m.text,begin:m.begin,end:m.end,key:m.key,gen:s.gen});
  }else if(m.type==='paint'&&s.ready){
    post(s,{type:'paint',lag:m.lag,asr:m.asr,tr:m.tr,queue:m.queue,preview:m.preview,length:m.length,cache:m.cache,visible:m.visible});
  }
}
// A local file never needs tabCapture. One shared session and one native host.
chrome.runtime.onConnect?.addListener(client=>{
  const from=client.sender;
  if(client.name!=='local-file'||from?.id!==chrome.runtime.id||from.url?.split('#')[0]!==manualURL||!from.tab?.id)return;
  let live=true,s;
  client.onDisconnect.addListener(()=>{live=false;if(s===current)stop(s,'','pagehide')});
  client.onMessage.addListener(async m=>{
    if(!live)return;
    if(m.type==='begin'&&!s){
      s={client,localFile:m.localFile===true,tab:from.tab.id,sid:m.sid,gen:0,ready:false,mode:m.mode==='zh'?'zh':m.mode==='ja'?'ja':'audio',page:manualURL,
        retries:0,lastRetry:0,misses:0,lastResume:0,fast:!!m.fast,eco:!!m.eco,captured:true};
      if(current)await stop(current,'','switch');
      await closing;
      if(!live||current){try{client.disconnect()}catch{}return}
      current=s;
      badge(s.tab,'…');
      observe(s);
      s.timer=setTimeout(()=>stop(s,'字幕程序启动超时，请重试','timeout'),65000);
      if(s.mode==='zh'){s.connected=true;ready(s);return}
      try{connect(s)}catch{stop(s,'本机字幕连接失败，请重试','host_error')}
      return;
    }
    if(!s||s!==current||s.sid!==m.sid)return;
    if(m.type==='aac'){
      if(s.fileEnabled&&s.mode==='audio'&&s.ready&&s.clock?.playing&&!s.clock.cached&&Number.isSafeInteger(m.fileGen)){
        if(m.format){s.fileGen=m.fileGen;s.gen++;resetHost(s)}
        if(m.fileGen===s.fileGen)post(s,{...m,gen:s.gen});
      }
      return;
    }
    if(m.type==='clock'&&m.reset)s.fileGen=undefined;
    if(m.type==='pcm'){
      if(s.mode==='audio'&&s.ready&&s.clock?.playing&&!s.clock.cached)
        post(s,{type:'pcm',gen:s.gen,pcm:m.pcm,audible:m.audible,at:m.at,rate:m.rate});
      return;
    }
    pageEvent(s,m);
  });
});
// Register tab observers only while there is an active session.
function observe(s){
  chrome.tabs.onRemoved.addListener(removed);chrome.tabs.onUpdated.addListener(updated);
  s.watch=setInterval(()=>check(s),2200);
}
function removed(id){if(id===current?.tab)stop(current,'','removed')}
function updated(id,change){
  const s=current;
  if(id!==s?.tab)return;
  if(change.url&&change.url.split(/[?#]/)[0]!==s.page){stop(s,'','navigation');return}
  // A 115 quality change can update the URL or player in place. Real document
  // navigations trigger pagehide; require a live overlay before continuing.
  if(change.status==='loading'&&s.ready){
    s.clock=null;s.lead=[];
    toPage(s,{type:'probe'}).then(ok=>{
      if(!ok&&s===current)stop(s,'','navigation')
    }).catch(()=>stop(s,'','navigation'));
  }
}

// Installed only for one active 115 player. Keep verified AAC units in memory
// on the page. No resource URLs, cache reads, credentials or page messages.
function attachBuffer(token){
  if(location.protocol!=='https:'||!/(^|\.)(115\.com|115vod\.com|115cdn\.com)$/.test(location.hostname))return false;
  const media=document.querySelector('video'),proto=window.SourceBuffer?.prototype;
  if(!media||!proto||document.querySelectorAll('video').length!==1||!media.currentSrc.startsWith('blob:')||
     media.mediaKeys||media.srcObject||!document.getElementById('suisheng-115-subtitles'))return false;
  const src=media.currentSrc,orig=proto.appendBuffer;
  if(!/\[native code\]/.test(String(orig)))return false;
  const ac=new AbortController(),opts={signal:ac.signal},pool=[];
  let track=null,pending=null,serial=0,closed=false,bytes=0,ctx,lease,wake,seen=0,failed=0;
  function close(){
    if(closed)return;
    closed=true;
    if(proto.appendBuffer===observe)proto.appendBuffer=orig;
    ac.abort();clearTimeout(lease);pending=track=ctx=null;pool.length=0;wake?.();
  }
  function renew(){clearTimeout(lease);lease=setTimeout(close,14000)}
  function allowed(){
    if(!closed&&(media.mediaKeys||media.srcObject||!media.isConnected||src!==media.currentSrc||
       !document.getElementById('suisheng-115-subtitles')||document.querySelectorAll('video').length!==1))close();
    return !closed;
  }
  for(const event of ['encrypted','emptied','abort'])media.addEventListener(event,close,opts);
  window.addEventListener('pagehide',close,opts);
  media.addEventListener('seeking',()=>{serial++;pending=null;wake?.()},opts);
  media.addEventListener('timeupdate',()=>wake?.(),opts);
  function offer(aac,start,duration){
    const now=media.currentTime;
    if(!allowed()||!Number.isFinite(start)||!Number.isFinite(duration)||start<-.08||duration<=0||
       duration>14||start>now+210||start+duration<now-12||aac.length>900000)return;
    const dup=pool.findIndex(r=>Math.abs(r.start-start)<.01);
    if(dup>=0)bytes-=pool.splice(dup,1)[0].aac.length;
    pool.push({aac,start,end:start+duration});seen++;bytes+=aac.length;
    while(pool.length>120||bytes>5*1024*1024)bytes-=pool.shift().aac.length;
    wake?.();
  }
  function inspect(sb,x){
    if(!allowed()||track&&sb!==track||sb.mode!=='segments')return;
    if(!x||x.byteLength>950000)return;
    const b=ArrayBuffer.isView(x)?new Uint8Array(x.buffer,x.byteOffset,x.byteLength):new Uint8Array(x);
    if(b.length<8)return;
    const view=new DataView(b.buffer,b.byteOffset,b.length),u=i=>view.getUint32(i);
    const tag=i=>String.fromCharCode(...b.subarray(i+4,i+8));
    let k=0;
    if(tag(0)==='moof'&&u(0)<=32768&&u(0)<=b.length){
      const index=new Map();
      function scan(i,end){
        let count=0;
        while(i<end){
          if(++count>18||i+8>end)throw Error();
          const l=u(i),t=tag(i);
          if(l<8||i+l>end||index.has(t))throw Error();
          if(!['mfhd','traf','tfhd','tfdt','trun','sdtp'].includes(t))throw Error();
          index.set(t,i);if(t==='traf')scan(i+8,i+l);i+=l;
        }
      }
      pending=null;
      try{scan(8,u(0))}catch{return}
      const t=index.get('trun'),d=index.get('tfdt');
      if(t===undefined||d===undefined||!index.has('tfhd')||!index.has('traf'))return;
      const flags=u(t+8)&0xffffff,count=u(t+12);
      if((flags&0x300)!==0x300||!count||count>750||b[d+8]>1)return;
      const time=b[d+8]?u(d+12)*4294967296+u(d+16):u(d+12);
      let p=t+16+(flags&1?4:0)+(flags&4?4:0);
      const sizes=[];
      for(let i=0;i<count;i++){
        if(p+8>t+u(t)||u(p)!==1024||!u(p+4)||u(p+4)>8184)return;
        sizes.push(u(p+4));p+=8+(flags&1024?4:0)+(flags&2048?4:0);
      }
      if(p!==t+u(t)||!Number.isSafeInteger(time))return;
      k=u(0);pending={sb,sizes,time};if(k===b.length)return;
    }
    if(k+8>b.length){pending=null;return}
    const info=pending;pending=null;
    if(!info||info.sb!==sb||tag(k)!=='mdat'||u(k)+k!==b.length||u(k)>900000)return;
    const {sizes,time}=info;
    if(sizes.reduce((a,z)=>a+z,8)!==u(k))return;
    const raw=b.slice(k+8),epoch=serial,offset=sb.timestampOffset;
    sb.addEventListener('updateend',()=>{
      if(!allowed()||epoch!==serial||offset!==sb.timestampOffset)return;
      try{
        const rs=sb.buffered;
        const rates=[96000,88200,64000,48000,44100,32000,24000,22050,16000];
        let rate=0;
        for(let i=0;i<rs.length;i++)for(const hz of rates.slice(3)){
          if(Math.abs((time+1024*sizes.length)/hz+offset-rs.end(i))<.032){
            if(rate&&rate!==hz)return;
            rate=hz;
          }
        }
        if(!rate)return;
        const start=time/rate+offset;
        let channels=0,at=0;
        for(const size of sizes){
          const kind=raw[at]>>5;
          if(kind<=1){if(channels&&channels!==kind+1)return;channels=kind+1}
          at+=size;
        }
        if(!channels||track&&track!==sb)return;
        track=sb;
        // Wrap only AAC-LC units whose duration, sample clock and lengths agree.
        const aac=new Uint8Array(raw.length+7*sizes.length);
        const ix=rates.indexOf(rate);
        let i=0,j=0;
        for(const size of sizes){
          const n=size+7;
          aac.set([255,241,64+(ix<<2)+(channels>>2),((channels&3)<<6)+(n>>11),n>>3,((n&7)<<5)+31,252],i);
          aac.set(raw.subarray(j,j+size),i+7);i+=n;j+=size;
        }
        offer(aac,start,1024*sizes.length/rate);
      }catch{pending=null}
    },{once:true,signal:ac.signal});
  }

  function observe(x){
    const result=Reflect.apply(orig,this,arguments);
    try{inspect(this,x)}catch{pending=null}
    return result;
  }
  function pick(after){
    if(media.paused||media.seeking||media.playbackRate!==1||media.readyState<2||!pool.length)return;
    const now=media.currentTime;
    let best;
    for(const r of pool){
      if(r.bad||r.end<=Math.max(now+.18,after+.008)||r.start>now+5.15)continue;
      if(!best||r.start<best.start)best=r;
    }
    if(!best)return;
    const ranges=media.buffered;
    for(let i=0;i<ranges.length;i++){
      if(ranges.start(i)<=Math.max(now,best.start)+.08&&ranges.end(i)>=best.end-.12)return best;
    }
  }
  // A long poll returns only the next useful sound fragment. No polling
  // timer at audio rate. The lease also cleans up on extension reload.
  async function read(secret,after,stop){
    if(secret!==token)return;
    if(stop){close();return}
    if(!allowed()||wake)return;
    renew();
    const epoch=serial;
    const part=await new Promise(resolve=>{
      const timer=setTimeout(()=>done(null),4000);
      function done(r){clearTimeout(timer);wake=null;resolve(r)}
      wake=()=>{
        if(closed||epoch!==serial)return done(null);
        const r=pick(after);
        if(r)done(r)
      };
      wake();
    });
    if(!allowed())return;
    if(!part||epoch!==serial)return {seen};
    try{
      ctx??=new OfflineAudioContext(1,16000,16000);
      const wave=await ctx.decodeAudioData(part.aac.buffer.slice(0));
      if(!allowed()||epoch!==serial||media.seeking||media.playbackRate!==1)return {seen};
      if(wave.numberOfChannels>2||Math.abs(wave.duration-(part.end-part.start))>.004)throw Error();
      const l=wave.getChannelData(0),r=wave.numberOfChannels===2?wave.getChannelData(1):l;
      const mono=new Int16Array(l.length);
      for(let i=0;i<mono.length;i++)mono[i]=Math.round(32767*Math.min(1,Math.max(-1,(l[i]+r[i])/2)));
      const view=new Uint8Array(mono.buffer);
      let raw='';
      for(let i=0;i<view.length;i+=8192)raw+=String.fromCharCode(...view.subarray(i,i+8192));
      return {seen,start:part.start,now:media.currentTime,pcm:btoa(raw)};
    }catch{part.bad=true;if(++failed>=3)close();return {seen}}
  }
  try{
    Object.defineProperty(observe,'readCaptionAudio',{value:read});
    proto.appendBuffer=observe;renew();
    if(proto.appendBuffer!==observe)throw Error();
    return true;
  }catch{close();return false}
}
function readBuffer(token,after,stop){
  const read=window.SourceBuffer?.prototype.appendBuffer?.readCaptionAudio;
  if(typeof read==='function')return read(token,after,stop)
}

// Align nonintegral AAC timestamps to one 16 kHz sample clock. Live audio
// owns the first incomplete block. Carry the tail across continuous packets.
function makeReblocker(block,accept,stats){
  let end=-1,tail='',at=0;
  return function feed(start,data){
    const delta=start-end;
    if(end>=0&&Math.abs(delta)<=4){
      if(delta)stats.adjusted+=Math.abs(delta);
      start=end;
    }else{
      if(end>=0&&start<end)return;
      if(end>=0)stats.discontinuities++;
      tail='';at=Math.ceil(start/block)*block;
    }
    end=start+data.length/2;
    // Skip at most one incomplete leading block on each new timeline.
    const skip=Math.max(0,at-start)*2;
    if(skip>=data.length)return;
    const join=tail+data.slice(skip);
    let i=0;
    for(;i+block*2<=join.length;i+=block*2){
      accept(at,join.slice(i,i+block*2));
      at+=block;
    }
    tail=join.slice(i);
    stats.residual=tail.length/2;
  }
}

// There is one time cursor and one recognizer. Never send a packet twice
// when falling back from future audio to live sound, even after a gap.
function projected(s){
  const c=s.clock,dt=c?(Date.now()-c.when)/1000:Infinity;
  return c?.playing&&!c.cached&&c.rate===1&&dt>=0&&dt<.85?c.t+dt:null;
}
function resetAudio(s){
  const b=s.buffer;
  if(!b)return;
  b.epoch++;b.after=-1;b.sent=null;b.frames.clear();b.last=0;
  clearInterval(b.timer);b.timer=null;s.skipLive=false;
  b.feed=makeReblocker(1024,(point,value)=>{
    if(b.frames.size<300&&point>=Math.round((b.sent??0)*16000)-2)b.frames.set(point,value);
  },b);
}
function pumpAudio(s){
  const b=s.buffer;
  if(!b||s!==current)return;
  const now=projected(s);
  if(now===null||!s.ready){
    if(s.skipLive){s.skipLive=false;syncAnalysis(s)}
    if(!s.clock?.playing||s.clock?.cached){clearInterval(b.timer);b.timer=null}
    return;
  }
  const cursor=Math.max(now-.035,b.sent??0);
  let next=Infinity;
  for(const at of b.frames.keys()){
    if(at/16000<cursor-.034)b.frames.delete(at);
    else if(at<next)next=at;
  }
  if(next/16000<=cursor+.066&&next/16000<=now+4.82){
    const cap=now+(s.slowUntil>Date.now()?2.2:4.85);
    // Bound catch-up to one 256 ms packet and return to real time at the cap.
    let raw='';
    while(raw.length<8192&&b.frames.has(next)&&(next+1024)/16000<=cap){
      raw+=b.frames.get(next);b.frames.delete(next);next+=1024;
    }
    if(raw){
      const at=next/16000;
      if(b.sent==null||at>b.sent){
        b.sent=at;
        post(s,{type:'pcm',web:true,gen:s.gen,rate:1,at,lead:at-now,pcm:btoa(raw)});
      }
    }
  }
  const lead=(b.sent??0)-now;
  const skip=lead>(s.skipLive ? .65 : 1.25);
  if(skip!==!!s.skipLive){s.skipLive=skip;syncAnalysis(s)}
  if(!b.frames.size&&!skip){clearInterval(b.timer);b.timer=null}
}
function scheduleAudio(s){
  const b=s.buffer;
  if(b&&!b.timer&&b.frames.size&&s.clock?.playing&&!s.clock.cached&&s.clock.rate===1)
    b.timer=setInterval(()=>pumpAudio(s),90);
}
function livePacket(s,packet){
  const b=s.buffer;
  if(b&&s.clock.rate===1){
    // A frame in this interval was already decoded or is about to be
    // delivered from the aligned queue. Advance only after it is sent.
    if(b.sent!==null&&packet.at<=b.sent+.031)return;
    if(b.frames.size&&s.ready){
      const first=Math.round((packet.at-.064)*16000/1024)*1024;
      if(b.frames.has(first)&&first/16000>=(b.sent??0)-.032){scheduleAudio(s);return}
    }
    b.sent=packet.at;
  }
  if(s.ready)post(s,packet);
  else if(typeof packet.pcm==='string'&&packet.pcm.length<=2800){
    const lead=s.lead??=[];
    lead.push({when:Date.now(),packet});
    if(lead.length>40)lead.shift();
  }
}
async function removeBuffer(s){
  const b=s.buffer;
  if(!b)return;
  resetAudio(s);s.buffer=null;
  if(s===current)syncAnalysis(s);
  try{await chrome.scripting.executeScript({target:b.target,world:'MAIN',func:readBuffer,args:[b.token,0,true]})}catch{}
}
async function startBuffer(s){
  if(s!==current||s.client||s.mode!=='audio'||s.buffer||!s.doc||
     !/^https:\/\/(?:[\w-]+\.)*(?:115\.com|115vod\.com|115cdn\.com)(?:\/|$)/i.test(s.page))return;
  const target={tabId:s.tab,documentIds:[s.doc]},token=crypto.randomUUID();
  const b=s.buffer={target,token,epoch:0,frames:new Map(),adjusted:0,discontinuities:0};
  resetAudio(s);
  const run=async(func,args)=>{
    const [row]=await chrome.scripting.executeScript({target,world:'MAIN',func,args});
    return row?.documentId===s.doc&&row.frameId===0?row.result:null;
  };
  try{
    if(!await run(attachBuffer,[token]))return;
    let seen=0;
    while(current===s&&s.buffer===b){
      const epoch=b.epoch;
      const r=await run(readBuffer,[token,b.after,false]);
      if(s!==current||s.buffer!==b||!r||!Number.isSafeInteger(r.seen)||r.seen<0)break;
      if(r.seen!==seen&&s.ready){
        seen=r.seen;post(s,{type:'buffer',gen:s.gen,segments:Math.min(100000,seen)});
      }
      if(epoch!==b.epoch||!r.pcm)continue;
      if(typeof r.pcm!=='string'||r.pcm.length>600000||!Number.isFinite(r.start)||!Number.isFinite(r.now)||
         r.start<-.08||r.start>r.now+5.3||r.start<r.now-14)break;
      const raw=atob(r.pcm);
      if(!raw.length||raw.length%2||raw.length>448000)break;
      const end=r.start+raw.length/32000;
      if(end<=b.after+.001)break;
      b.after=end;
      // Record time only in the native diagnostic counters. Page data can
      // never select a native message, file, address or generation number.
      if(!s.clock||s.clock.rate!==1||Math.abs(r.now-s.clock.t)>1.5)continue;
      b.feed(Math.round(r.start*16000),raw);scheduleAudio(s);
    }
  }catch{}finally{
    if(s.buffer===b)await removeBuffer(s);
  }
}

// Check a release tag only when idle. No media, page URL or user identifier.
function newer(tag,installed){
  if(!/^(0|[1-9]\d{0,4})(\.(0|[1-9]\d{0,4})){2}$/.test(tag||''))return false;
  const a=tag.split('.').map(Number),b=installed.split('.').map(Number);
  for(let i=0;i<3;i++)if(a[i]!==b[i])return a[i]>b[i];
  return false;
}
let releaseTask;
async function showRelease(){
  const {releaseInfo:r,skipRelease,releaseOff}=await chrome.storage.local.get(['releaseInfo','skipRelease','releaseOff']);
  const info=chrome.runtime.getManifest();
  const tag=(!releaseOff&&r?.channel&&newer(r.tag,info.version)&&r.tag!==skipRelease)?r.tag:'';
  await chrome.storage.local.set({releaseHint:tag});
  if(tag)await chrome.action.setBadgeBackgroundColor({color:'#a14700'});
  await chrome.action.setBadgeText({text:tag?'新':''});
  await chrome.action.setTitle({title:tag?'随声字幕 · 有新版 '+tag+'，右键打开选项查看':info.action.default_title});
}
async function queryRelease(manual){
  const {releaseInfo:old,releaseOff}=await chrome.storage.local.get(['releaseInfo','releaseOff']);
  const now=Date.now(),installed=chrome.runtime.getManifest().version;
  if(current){await showRelease();return '听译结束后再检查'}
  if(!manual&&(releaseOff||(old?.installed===installed&&now>=old.at&&now-old.at<86400000))){
    await showRelease();return '';
  }
  const m=await chrome.runtime.sendNativeMessage(host,{type:'init',check:true,release:true});
  if(m.type!=='connected'||m.version!==installed)return '请先确认本机服务与扩展版本一致';
  const channel=m.channel||'';
  const tag=m.available||(channel&&old?.channel===channel?old.tag:'');
  await chrome.storage.local.set({releaseInfo:{channel,tag,at:now,installed}});
  await showRelease();
  if(!channel)return '离线安装包不联网检查版本';
  if(!m.available)return '暂时无法获取版本，稍后再试';
  return newer(m.available,installed)?'有新版 '+m.available:'已是最新版';
}
function checkReleases(manual=false){
  if(!releaseTask)releaseTask=queryRelease(manual).catch(()=>'暂时无法检查更新').finally(()=>{releaseTask=null});
  return releaseTask;
}
// An update may offer the desktop client once. It never installs or captures.
async function offerDesktop(event){
  if(event?.reason!=='update'||!event.previousVersion||event.previousVersion===chrome.runtime.getManifest().version)return;
  const {desktopOffered}=await chrome.storage.local.get(['desktopOffered']);
  if(desktopOffered)return;
  const m=await chrome.runtime.sendNativeMessage(host,{type:'init',check:true});
  if(m?.type!=='connected'||m.version!==chrome.runtime.getManifest().version)return;
  if(m.desktop==='installed'||m.desktop==='upgrade'){
    await chrome.storage.local.set({desktopOffered:true,desktopPending:false});
    return;
  }
  if(m.desktop!=='available')return;
  await chrome.storage.local.set({desktopOffered:true,desktopPending:true});
  if(!current)await openManual();
}
if(chrome.runtime.onStartup){
  chrome.runtime.onStartup.addListener(()=>checkReleases());
  chrome.runtime.onInstalled.addListener(event=>{offerDesktop(event).catch(()=>{});checkReleases()});
  chrome.runtime.onMessage.addListener((m,sender,reply)=>{
    if(sender.id!==chrome.runtime.id||sender.url?.split('#')[0]!==manualURL||m?.to!=='releases')return;
    (m.refreshOnly?showRelease():checkReleases(m.manual===true)).then(reply,()=>reply('无法检查更新'));
    return true;
  });
}
