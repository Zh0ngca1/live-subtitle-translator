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
  s.lead=[];s.graceful=false;s.port=null;s.ready=false;s.connected=false;s.gen++;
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
    if(msg.type==='cue'&&msg.gen===s.gen)toPage(s,s.client?{...msg,fileGen:s.fileGen}:msg).catch(()=>{s.misses++});
  });
  post(s,{type:'init',audio:s.mode==='audio',localFile:!!s.client&&!!s.localFile});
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
  if(s.capture&&s.clock?.playing&&!s.clock.cached&&Date.now()-s.lastPacket>6500){
    chrome.runtime.sendMessage({to:'sound',type:'resume',sid:s.sid}).then(r=>{
      if(!r?.ok)stop(s,'音频共享已结束，点扩展图标重新开启','audio_ended');
      else if(Date.now()-s.lastResume>15000){
        s.lastResume=Date.now();post(s,{type:'event',reason:'audio_resumed'});
      }
    }).catch(()=>stop(s,'音频页面不可用，请重新开启','offscreen'));
  }
}
function stop(s,error='',reason='manual'){
  if(!s||s!==current)return closing;
  current=null;trace(reason);
  chrome.tabs.onRemoved.removeListener?.(removed);
  chrome.tabs.onUpdated.removeListener?.(updated);
  clearTimeout(s.timer);clearTimeout(s.retry);clearInterval(s.watch);
  s.lead=[];if(s.port)s.finish(reason);
  badge(s.tab,error?'!':'','#b54926');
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
  const enabled=!!s.clock.playing&&!s.clock.cached;
  if(s.enabled===enabled)return;
  s.enabled=enabled;
  if(enabled)s.lastPacket=Date.now();
  chrome.runtime.sendMessage({to:'sound',type:'analysis',sid:s.sid,enabled}).then(r=>{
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
    await chrome.scripting.executeScript({target:{tabId:s.tab},files:['overlay.js']});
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
    if(s.mode==='audio')await capture(s);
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
    if(m.type==='pcm')s.lastPacket=Date.now();
    if(m.type!=='pcm'||s.mode!=='audio'||!s.capture||!s.clock?.playing||s.clock.cached)return;
    const c=s.clock;
    const elapsed=(Date.now()-c.when)/1000;
    if(elapsed>1.5)return;
    const packet={type:'pcm',pcm:m.pcm,audible:m.audible,rate:c.rate,gen:s.gen,at:c.t+elapsed*c.rate};
    if(s.ready)post(s,packet);
    else if(typeof m.pcm==='string'&&m.pcm.length<=2800){
      const lead=s.lead??=[];
      lead.push({when:Date.now(),packet});
      if(lead.length>40)lead.shift();
    }
    return;
  }
  if(s.client||sender.tab?.id!==s.tab||sender.frameId!==0)return;
  if(m.type==='manual'){openManual();return}
  pageEvent(s,m);
});
function pageEvent(s,m){
  if(m.type==='end'){stop(s,'',m.reason||'manual');return}
  if(m.type==='event'){post(s,{type:'event',reason:m.reason});return}
  if(m.type==='clock'){
    if(m.reset||!m.playing||m.cached)s.lead=undefined;
    s.fast=!!m.fast;s.eco=!!m.eco;s.misses=0;
    s.clock={t:m.t,rate:m.rate,playing:m.playing,when:Date.now(),cached:m.cached};
    syncAnalysis(s);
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
  s.watch=setInterval(()=>check(s),5000);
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
