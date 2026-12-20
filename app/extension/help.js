'use strict';
(()=>{
const $=id=>document.getElementById(id);
const video=$('video'),panel=$('player'),stage=$('stage');
if(location.protocol!=='chrome-extension:'||!globalThis.chrome?.runtime?.id){
  $('demo').hidden=true;$('static').hidden=false;$('choose').hidden=true;return;
}
const ext=chrome.runtime.getManifest().version;
if(!/Mac/.test(navigator.platform)){
  $('webkey').textContent='Alt + Shift + J';$('webkey').ariaLabel='Alt Shift J';
  $('localkey').textContent='Alt + Shift + L';
}
const fileTracks=new Map();
let selected='',active=null,audio=null,source=null,track=null,operation=0,loading=false,pendingSub=null;
const info=text=>{$('notice').hidden=!text;$('notice').textContent=text};
const report=text=>{$('state').textContent=text};
const update=()=>{
  $('toggle').disabled=loading||!selected;
  $('toggle').textContent=active?'关闭字幕':track?.cues?.length?(track.language==='ja'?'开启日译中':'开启中文字幕'):'开启听译';
  $('useAudio').hidden=$('swapLang').hidden=!track?.cues?.length;
  $('swapLang').textContent=track?.language==='ja'?'改作中文原文':'改作日文翻译';
};
async function check(){
  const box=$('version');
  $('retry').hidden=true;
  box.textContent='扩展 '+ext+' · 正在检查本机连接';
  try{
    const m=await chrome.runtime.sendNativeMessage('local.suisheng.captions',{type:'init',check:true});
    if(m.type!=='connected')throw Error();
    const matches=ext===m.version;
    box.className=matches?'ok':'error';$('retry').hidden=matches;
    box.textContent='扩展 '+ext+' · 本机服务 '+(m.version||'版本未知')+(matches?' · 已连接':' · 版本不一致，请在应用管理中重新加载随声字幕');
  }catch{box.className='error';box.textContent='听译暂未连接 · 仍可使用中文字幕文件';$('retry').hidden=false}
}
$('retry').onclick=check;
check();
chrome.commands.getAll().then(list=>{
  const command=name=>list.find(c=>c.name===name)?.shortcut;
  const web=command('_execute_action'),local=command('open-local');
  if(web&&!/^(?:⌥⇧|⇧⌥|Alt\+Shift\+)J$/i.test(web)){
    $('webkey').textContent=web;$('webkey').ariaLabel=web;
  }else if(web==='')$('webkey').textContent='快捷键未分配，请点随声字幕图标';
  if(local!==undefined)$('localkey').textContent=local||'扩展快捷键设置里分配的按键';
}).catch(()=>{});
function releaseAudio(s){
  if(s.node){s.node.port.onmessage=null;s.node.disconnect()}
  if(s.bus){try{source.disconnect(s.bus)}catch{}s.bus.stream.getTracks().forEach(t=>t.stop())}
  if(s.analysis)s.analysis.close().catch(()=>{});
}
function closeSession(text='字幕已关闭',tell=true){
  const s=active;
  if(!s)return;
  active=null;
  releaseAudio(s);
  if(tell){
    try{s.client?.postMessage({sid:s.sid,type:'end',reason:'manual'})}catch{}
  }
  try{s.client?.disconnect()}catch{}
  captionOverlay.receive({sid:s.sid,type:'stop'});
  update();report(text);
}
function clearTrack(){
  if(!track)return;
  track.mode='hidden';
  for(const c of Array.from(track.cues||[]))track.removeCue(c);
  track.mode='disabled';update();
}
function clearFile(){
  operation++;pendingSub=null;
  closeSession();video.pause();clearTrack();
  video.removeAttribute('src');video.load();
  if(selected)URL.revokeObjectURL(selected);
  selected='';loading=false;panel.hidden=true;
  if(audio)audio.suspend().catch(()=>{});
  if(document.fullscreenElement===stage)document.exitFullscreen().catch(()=>{});
  info('');update();
}
function emit(m){
  const s=active;
  if(!s||s.sid!==m.sid)return;
  if(m.type==='manual'){
    if(document.fullscreenElement)document.exitFullscreen().catch(()=>{});
    $('guide').scrollIntoView({behavior:'smooth'});return;
  }
  if(m.type==='end'){closeSession();return}
  if(m.type==='clock'){s.clock=m;syncAnalysis(s)}
  if(s.client)try{s.client.postMessage(m)}catch{closeSession('连接已断开，请重新开启')}
}
globalThis.localCaptions={emit};
function readyAudio(){
  if(!audio){
    audio=new AudioContext({latencyHint:'interactive'});
    source=audio.createMediaElementSource(video);
    source.connect(audio.destination);
  }
  return audio.resume();
}
function syncAnalysis(s){
  if(!s.node||!s.clock||s!==active)return;
  const enabled=s.clock.playing&&!s.clock.cached;
  if(s.enabled===enabled)return;
  s.enabled=enabled;
  if(!enabled)s.node.port.postMessage('reset');
  (enabled?s.analysis.resume():s.analysis.suspend()).catch(()=>{s.enabled=undefined});
}
async function attachAudio(s){
  // Keep the original playback graph at the hardware rate, and analyze a
  // separate mono branch at 16 kHz. No microphone, screen or tab capture.
  const play=readyAudio();
  const ctx=s.analysis=new AudioContext({sampleRate:16000,latencyHint:'interactive'});
  await Promise.all([play,ctx.resume(),ctx.audioWorklet.addModule('frames.js')]);
  if(s!==active)return;
  s.bus=audio.createMediaStreamDestination();source.connect(s.bus);
  const node=s.node=new AudioWorkletNode(ctx,'caption-frames',{channelCount:1,channelCountMode:'explicit',numberOfOutputs:1,outputChannelCount:[1]});
  node.port.onmessage=({data})=>{
    if(s!==active||!s.ready||video.paused||video.seeking||!s.clock?.playing||s.clock.cached)return;
    emit({type:'pcm',sid:s.sid,at:video.currentTime,rate:video.playbackRate||1,
      pcm:btoa(String.fromCharCode(...new Uint8Array(data.buf))),audible:data.audible});
  };
  node.onprocessorerror=()=>{if(s===active)closeSession('音频处理已中断，请重新开启')};
  ctx.createMediaStreamSource(s.bus.stream).connect(node).connect(ctx.destination);
  syncAnalysis(s);
}
async function begin(play=false){
  if(!selected||loading||active)return;
  if(track?.cues?.length)track.mode='hidden';
  const s=active={sid:crypto.randomUUID(),ready:false,play};
  update();info('');report('正在准备字幕…');
  try{
    const response=captionOverlay.start(s.sid);
    if(!response.ok)throw Error('画面未就绪');
    if(response.mode==='audio')await attachAudio(s);
    if(s!==active)return;
    const port=s.client=chrome.runtime.connect({name:'local-file'});
    port.onDisconnect.addListener(()=>{
      const ignored=chrome.runtime.lastError;
      if(s===active)closeSession('字幕连接已断开，点「开启听译」重试',false);
    });
    port.onMessage.addListener(m=>{
      if(s!==active||m.sid!==s.sid)return;
      if(m.type==='stop'){closeSession(m.error||'字幕已关闭',false);return}
      captionOverlay.receive(m);
      if(m.type==='notice')report(m.text);
      if(m.type==='ready'){
        s.ready=true;
        report(m.mode==='zh'?'原片中文字幕 · 无需听译':m.mode==='ja'?'日文字幕翻译中':'本机听译已开启');
        if(s.play){
          s.play=false;
          video.play().catch(()=>{if(active===s)report('字幕已就绪，点视频播放')});
        }
      }
    });
    port.postMessage({type:'begin',sid:s.sid,mode:response.mode,fast:s.clock?.fast??response.fast,eco:s.clock?.eco??response.eco});
    if(s.clock)port.postMessage(s.clock);
  }catch{
    if(active===s)closeSession('字幕未能启动，请检查本机服务后重试');
  }
}
function toggle(){
  if(active)closeSession();
  else if(selected)begin(video.paused);
  else $('file').click();
}
function selectFile(file,sub=null){
  if(!file)return;
  clearFile();
  selected=URL.createObjectURL(file);loading=true;pendingSub=sub;
  panel.hidden=false;report('正在读取文件…');update();
  // Unlock audio during the file selection gesture, before model loading.
  if(!sub||audio)try{readyAudio().catch(()=>{})}catch{}
  video.src=selected;
  panel.scrollIntoView({block:'start'});
}
video.addEventListener('loadedmetadata',()=>{
  if(!selected||video.currentSrc!==selected||!loading)return;
  loading=false;update();
  if(!video.videoWidth){report('文件没有可解码的视频画面，请更换文件');return}
  if(pendingSub){
    const sub=pendingSub;pendingSub=null;
    subtitles(sub,true);
  }else begin(true);
});
video.addEventListener('error',()=>{
  if(!selected||!video.error)return;
  clearFile();info('浏览器无法播放该视频。请选择浏览器支持的编码，建议使用 H.264 视频和 AAC 音频的 MP4 文件。');
});
video.addEventListener('play',()=>{
  if(audio)audio.resume().catch(()=>{});
  active?.analysis?.resume().catch(()=>{});
});
function parseSubtitles(text){
  const stamp=x=>x.replace(',','.').split(':').reduce((a,b)=>a*60+Number(b),0);
  const cues=[];
  for(const block of text.replace(/\r/g,'').split(/\n[ \t]*\n/)){
    const m=block.match(/^(\d{1,3}:\d\d(?::\d\d)?[.,]\d{1,3})\s*-->\s*(\d{1,3}:\d\d(?::\d\d)?[.,]\d{1,3})[^\n]*\n([\s\S]*)/m);
    if(!m)continue;
    const a=stamp(m[1]),b=stamp(m[2]),line=m[3].replace(/<[^>]*>/g,'').trim();
    if(line&&Number.isFinite(b)&&b>a)cues.push(new VTTCue(a,b,line));
    if(cues.length>30000)throw Error();
  }
  if(!cues.length)throw Error();
  return cues;
}
function installTrack(cues,lang,play){
  closeSession();clearTrack();
  if(!fileTracks.has(lang))fileTracks.set(lang,video.addTextTrack('subtitles',lang==='ja'?'本机日文字幕':'本机中文字幕',lang));
  track=fileTracks.get(lang);
  track.mode='hidden';
  for(const c of cues)track.addCue(c);
  update();begin(play);
}
$('swapLang').onclick=()=>{
  if(track?.cues?.length)installTrack(Array.from(track.cues),track.language==='ja'?'zh-CN':'ja',false);
};
async function subtitles(f,paired=false){
  if(!f||!selected)return;
  if(loading){pendingSub=f;return}
  const waiting=paired||!!active?.play;
  const id=++operation;
  try{
    if(f.size>8*1024*1024)throw Error();
    const raw=await f.arrayBuffer();
    if(id!==operation)return;
    const bytes=new Uint8Array(raw);
    const encoding=bytes[0]===255&&bytes[1]===254?'utf-16le':bytes[0]===254&&bytes[1]===255?'utf-16be':'utf-8';
    let text;
    try{text=new TextDecoder(encoding,{fatal:true}).decode(raw)}
    catch{text=new TextDecoder('gb18030',{fatal:true}).decode(raw)}
    const cues=parseSubtitles(text);
    if(!cues.some(c=>c.endTime>video.currentTime)){report('当前位置之后没有字幕，请先回到片头再载入');return}
    const sample=cues.slice(0,80);
    const kana=sample.filter(c=>/[ぁ-ゖァ-ヺ]/.test(c.text)).length;
    const ja=/[._-](ja(-jp)?|jpn)\.(srt|vtt)$/i.test(f.name)||
      (!/[._-](zh(-cn|-hans)?|chs)\.(srt|vtt)$/i.test(f.name)&&kana>=Math.ceil(sample.length*.35));
    installTrack(cues,ja?'ja':'zh-CN',waiting&&video.paused);
  }catch{
    if(id!==operation)return;
    if(paired)report('字幕没能打开，换个字幕文件或点「开启听译」');
    info('请选择可读的中文或日文 SRT 或 VTT 文件，大小不超过 8 MB。');
  }
}
$('choose').disabled=false;
$('demo').onclick=async()=>{
  const id=++operation;
  try{
    const res=await fetch(chrome.runtime.getURL('example.mp4'));
    if(!res.ok)throw Error();
    const file=await res.blob();
    if(id===operation)selectFile(file);
  }catch{info('示例文件未能打开，请使用本机视频。')}
};
$('choose').onclick=$('swap').onclick=()=>$('file').click();
function chooseFiles(files){
  const items=Array.from(files);
  if(!items.length)return;
  const subs=items.filter(f=>/\.(srt|vtt)$/i.test(f.name));
  const videos=items.filter(f=>f.type.startsWith('video/')||/\.(mp4|mkv|mov|webm|m4v)$/i.test(f.name));
  if(subs.length>1||videos.length>1||subs.length+videos.length!==items.length){
    info('一次请选择一个视频，可以同时选一份中文 SRT 或 VTT。');return;
  }
  if(videos.length)selectFile(videos[0],subs[0]);
  else if(selected)subtitles(subs[0]);
  else info('请把视频和字幕一起拖进来，或先选视频。');
}
$('file').onchange=e=>{chooseFiles(e.target.files);e.target.value=''};
$('clear').onclick=clearFile;
$('toggle').onclick=toggle;
$('sub').onchange=e=>{subtitles(e.target.files[0]);e.target.value=''};
document.querySelector('label[for=sub]').onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();$('sub').click()}};
$('useAudio').onclick=()=>{closeSession();clearTrack();begin(false)};
$('screen').onclick=()=>{(document.fullscreenElement?document.exitFullscreen():stage.requestFullscreen()).catch(()=>report('无法进入全屏，请使用窗口播放'))};
document.addEventListener('fullscreenchange',()=>{$('screen').textContent=document.fullscreenElement?'退出全屏':'全屏'});
window.addEventListener('dragover',e=>{e.preventDefault();$('picker').classList.add('over')});
window.addEventListener('dragleave',()=>$('picker').classList.remove('over'));
window.addEventListener('drop',e=>{
  e.preventDefault();$('picker').classList.remove('over');
  chooseFiles(e.dataTransfer.files);
});
chrome.runtime.onMessage.addListener(m=>{
  if(m.to==='local-player'&&m.type==='toggle')chrome.tabs.getCurrent(t=>{if(t?.id===m.tab)toggle()});
});
window.addEventListener('pagehide',clearFile);
})();
