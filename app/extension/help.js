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
'use strict';
// Read only a File/Blob handed to the extension by the user. Progressive MP4
// with one unprotected AAC-LC track. Unfamiliar layouts use ordinary capture.
(()=>{
  const rate=16000, limit=8*1024*1024;
  function check(b){if(!b)throw new Error('Unsupported media timeline')}
  const tag=(v,i)=>String.fromCharCode(...new Uint8Array(v.buffer,v.byteOffset+i,4));
  const wide=(v,i)=>{const n=Number(v.getBigUint64(i));check(Number.isSafeInteger(n));return n};
  function boxes(v,type,at=0){
    const found=[];
    for(let i=at,count=0;i<v.byteLength;count++){
      check(count<8192);
      let n=v.getUint32(i),h=8;
      const kind=tag(v,i+4);
      if(n===1){n=wide(v,i+8);h=16}
      check(n>=h&&n<=v.byteLength-i);
      if(kind===type)found.push(new DataView(v.buffer,v.byteOffset+i+h,n-h));
      i+=n;
    }
    return found;
  }
  const box=(v,k,i=0)=>{const list=boxes(v,k,i);check(list.length===1);return list[0]};
  async function slice(f,a,b,signal){
    signal.throwIfAborted();check(a>=0&&a<b&&b<=f.size&&b-a<=limit);
    const buf=await f.slice(a,b).arrayBuffer();
    signal.throwIfAborted();check(buf.byteLength===b-a);return new DataView(buf);
  }
  function descriptor(v,p,type){
    check(v.getUint8(p++)===type);
    let length=0,n;
    for(let i=0;i<4;i++){n=v.getUint8(p++);length=length*128+(n&127);if(n<128)break}
    check(n<128&&p+length<=v.byteLength);
    return new DataView(v.buffer,v.byteOffset+p,length);
  }
  function audioHeader(table){
    const stsd=box(table,'stsd');check(stsd.getUint32(4)===1);
    const mp4a=box(stsd,'mp4a',8);
    check(mp4a.getUint16(8)===0&&!boxes(mp4a,'sinf',28).length);
    const es=descriptor(box(mp4a,'esds',28),4,3);check(!(es.getUint8(2)&224));
    const config=descriptor(es,3,4);check(config.getUint8(0)===64);
    const bytes=descriptor(config,13,5),asc=bytes.getUint16(0);check(bytes.byteLength<=12);
    const ch=asc>>3&15,index=asc>>7&15;
    const hz=[96000,88200,64000,48000,44100,32000,24000,22050,16000,12000,11025,8000,7350][index];
    check((asc>>11)===2&&!(asc&7)&&[1,2].includes(ch)&&hz>=16000&&hz<=48000);
    return {hz,index,ch,asc:btoa(String.fromCharCode(...new Uint8Array(bytes.buffer,bytes.byteOffset,bytes.byteLength)))};
  }
  function indexTrack(meta,mdat){
    check(!boxes(meta,'mvex').length&&!boxes(meta,'pssh').length);
    const tracks=boxes(meta,'trak').filter(t=>tag(box(box(t,'mdia'),'hdlr'),8)==='soun');
    check(tracks.length===1);
    const t=tracks[0],mdia=box(t,'mdia'),mdhd=box(mdia,'mdhd'),tab=box(box(mdia,'minf'),'stbl');
    const {hz,index,ch,asc}=audioHeader(tab);
    check(mdhd.getUint8(0)<=1&&mdhd.getUint32(mdhd.getUint8(0)?20:12)===hz);
    for(const key of ['ctts','senc','saiz','saio'])check(boxes(tab,key).length===0);
    let trim=0;
    if(boxes(t,'edts').length){
      const el=box(box(t,'edts'),'elst'),large=el.getUint8(0);
      check(large<=1&&el.getUint32(4)===1&&el.getUint32(large?24:16)===65536);
      trim=large?Number(el.getBigInt64(16)):el.getInt32(12);
      check(trim>=0&&trim<hz);
    }
    const sizes=box(tab,'stsz'),count=sizes.getUint32(8);
    check(count>2&&count<600000&&sizes.getUint32(4)===0&&sizes.byteLength===12+count*4);
    const times=box(tab,'stts'),groups=times.getUint32(4);
    check(groups===1||groups===2);
    check(times.getUint32(8)===count-(groups-1)&&times.getUint32(12)===1024);
    if(groups===2)check(times.getUint32(16)===1&&times.getUint32(20)<=1024);
    const large=!!boxes(tab,'co64').length,offset=box(tab,large?'co64':'stco'),chunks=offset.getUint32(4);
    const stsc=box(tab,'stsc'),rows=stsc.getUint32(4);
    check(rows>0&&rows<=chunks&&chunks<=count&&stsc.getUint32(8)===1);
    const starts=new Float64Array(count),lens=new Uint16Array(count);
    let j=0,k=0,end=mdat[0];
    for(let i=0;i<chunks;i++){
      if(k+1<rows&&stsc.getUint32(20+12*k)===i+1)k++;
      let pos=large?wide(offset,8+8*i):offset.getUint32(8+4*i);
      const n=stsc.getUint32(12+12*k);
      check(pos>=end&&n>0&&n<=count-j&&stsc.getUint32(16+12*k)===1);
      for(let x=0;x<n;x++,j++){
        const len=sizes.getUint32(12+4*j);
        check(len>0&&len<=8184);starts[j]=pos;lens[j]=len;pos+=len;
      }
      end=pos;check(end<=mdat[1]);
    }
    check(j===count&&k===rows-1);
    return {starts,lens,hz,index,ch,trim,count,asc};
  }
  async function open(file,duration,signal){
    check(file instanceof Blob&&Number.isFinite(duration)&&duration>0);
    let meta,mdat;
    for(let pos=0,k=0;pos<file.size;k++){
      check(k<80);
      const head=await slice(file,pos,Math.min(file.size,pos+16),signal);
      const kind=tag(head,4),sz=head.getUint32(0),h=sz===1?16:8,n=sz===1?wide(head,8):sz;
      check(n>=h&&n<=file.size-pos&&!['moof','pssh'].includes(kind));
      if(kind==='moov'){check(!meta);meta=await slice(file,pos+h,pos+n,signal)}
      if(kind==='mdat'){check(!mdat);mdat=[pos+h,pos+n]}
      pos+=n;
    }
    check(meta&&mdat);
    const info=indexTrack(meta,mdat),{hz,count,trim}=info;
    const total=Math.round((count*1024-trim)*rate/hz);
    check(Math.abs(total/rate-duration)<.14);
    async function packet(first,sig){
      const {starts,lens}=info;
      const end=Math.min(count,first+Math.min(16,Math.max(1,Math.floor(hz*.245/1024))));
      let n=0;const lengths=[];
      for(let i=first;i<end&&n+lens[i]<=32768;i++){
        lengths.push(lens[i]);n+=lens[i];
      }
      const last=first+lengths.length-1;
      const start=starts[first];
      const v=await slice(file,start,starts[last]+lens[last],sig);
      const bytes=new Uint8Array(n);
      for(let i=first,k=0;i<=last;i++){
        bytes.set(new Uint8Array(v.buffer,starts[i]-start,lens[i]),k);k+=lens[i];
      }
      const data=bytes.toBase64?bytes.toBase64():btoa(String.fromCharCode(...bytes));
      return {index:first,data,lengths,last:last===count-1};
    }
    const transport={packet,asc:info.asc,hz,count,trim};
    return transport;
  }
  globalThis.FileAudio={open};
})();
'use strict';
// The clock uses the currentTime of the visible video. A bounded window
// supplies a single recognizer and holds text until its own media interval.
class FileWindow {
  constructor(v,index,send,display,fallback){
    this.v=v;this.index=index;this.send=send;this.display=display;this.fallback=fallback;
    this.g=0;this.closed=false;this.reset();
  }
  reset(){
    if(this.closed)return;
    clearTimeout(this.timer);
    this.abort?.abort();this.abort=new AbortController();this.g++;
    this.pending=[];this.busy=false;this.last=-1;this.start=Math.floor(this.v.currentTime*16000);
    this.i=Math.max(0,Math.floor((this.start/16000*this.index.hz+this.index.trim)/1024)-4);
    this.first=true;
  }
  clock(m){
    if(this.closed)return;
    if(m.reset)this.reset();
    if(!m.eco||m.rate!==1)return this.fail();
    this.enabled=m.playing&&!m.cached;
    clearTimeout(this.timer);if(this.enabled)this.run();
  }
  cue(m){
    if(m.amend){
      if(this.closed||m.fileGen!==this.g||!m.text||m.partial)return;
      const entry=this.pending.find(c=>c.key===m.key&&c.gen===m.gen&&c.end===m.end);
      if(entry){if(!entry.corrected){entry.text=m.text;entry.corrected=true}}
      else if(m.key<=this.last)this.display(m);
      return;
    }
    if(this.closed||m.fileGen!==this.g||m.partial||m.key<=this.last||!Number.isFinite(m.begin)||!Number.isFinite(m.end))return;
    if(this.pending.length>=24)return this.fail();
    this.last=m.key;this.pending.push(m);this.flush();
    if(this.i>=this.index.count)this.run();
  }
  active(){return !this.closed&&this.enabled&&!this.v.paused&&!this.v.seeking&&!this.v.ended&&this.v.readyState>=2}
  flush(){
    if(!this.active())return;
    const t=this.v.currentTime;
    while(this.pending.length&&this.pending[0].begin+.15<=t){
      const cue=this.pending.shift();
      if(t<cue.end+1.5)this.display(cue);
    }
  }
  async run(){
    if(!this.active()||this.busy)return;
    clearTimeout(this.timer);this.flush();
    const g=this.g,src=this.index,signal=this.abort.signal;
    const lead=()=>((this.i*1024-src.trim)/src.hz)-this.v.currentTime;
    let wait=165;
    if(this.v.playbackRate!==1||this.v.mediaKeys||this.v.srcObject||lead() < -1.2)return this.fail();
    if(this.i<src.count&&lead()<4.68){
      this.busy=true;
      try{
        const packet=await src.packet(this.i,signal);
        if(signal.aborted||!this.active()||g!==this.g)return;
        if(this.first)packet.format={asc:src.asc,hz:src.hz,trim:src.trim,start:this.start};
        this.send({...packet,type:'aac',fileGen:g});
        this.i+=packet.lengths.length;this.first=false;
        wait=lead()<4.36?14:135;
      }catch{if(!signal.aborted)this.fail();return}
      finally{if(this.g===g)this.busy=false}
    }
    if(this.pending.length)wait=Math.min(wait,Math.max(20,1000*(this.pending[0].begin+.14-this.v.currentTime)));
    if(this.active()&&!signal.aborted&&(this.pending.length||this.i<src.count))
      this.timer=setTimeout(()=>this.run(),wait);
  }
  fail(){if(this.closed)return;this.stop();this.fallback()}
  stop(){
    this.closed=true;clearTimeout(this.timer);this.abort?.abort();this.pending=[];
    this.index=null;this.g++;
  }
}

let localMedia=null;
const fileTracks=new Map();
async function liveFallback(s){
  if(s!==active||s.switching)return;
  s.switching=true;s.window?.stop();s.window=null;s.index=null;
  try{
    if(s.clock&&s.client)s.client.postMessage({...s.clock,reset:true});
    if(!s.node)await attachAudio(s);
    if(active===s)report('本机听译已开启');
  }catch{if(active===s)closeSession('音频处理未就绪，请重新开启字幕')}
  finally{s.switching=false}
}

let selected='',active=null,audio=null,source=null,track=null,operation=0,loading=false,pendingSub=null;
const info=text=>{$('notice').hidden=!text;$('notice').textContent=text};
const report=text=>{$('state').textContent=text};
const update=()=>{
  $('toggle').disabled=loading||!selected;
  $('toggle').textContent=active?'关闭字幕':track?.cues?.length?(track.language==='ja'?'开启日译中':'开启中文字幕'):'开启听译';
  $('useAudio').hidden=$('swapLang').hidden=!track?.cues?.length;
  $('swapLang').textContent=track?.language==='ja'?'改作中文原文':'改作日文翻译';
};
async function releaseUI(manual=false,refreshOnly=false){
  const status=$('releaseStatus');
  const check=$('releaseCheck');
  check.disabled=true;
  if(manual)status.textContent='正在查询…';
  try{
    const msg=await chrome.runtime.sendMessage({to:'releases',manual,refreshOnly});
    const {releaseInfo:r,releaseHint:tag,releaseOff}=await chrome.storage.local.get(['releaseInfo','releaseHint','releaseOff']);
    $('allowCheck').checked=!releaseOff;
    status.textContent=manual?msg||'':(releaseOff?'已关闭自动提醒':'');
    const shown=manual&&msg?.startsWith('有新版 ')?r?.tag:tag;
    const visible=Boolean(r?.channel&&r.installed===ext&&shown&&r.tag===shown&&(!releaseOff||manual));
    $('releaseBox').hidden=!visible;
    if(visible){
      $('releaseName').textContent='有新版 · 随声字幕 '+shown;
      $('releaseLink').href='https://github.com/'+r.channel+'/releases/tag/v'+shown;
      $('ignoreRelease').onclick=async()=>{
        await chrome.storage.local.set({skipRelease:shown});
        await releaseUI(false,true);
      };
    }
  }catch{status.textContent='稍后再试'}
  finally{check.disabled=false}
}
$('allowCheck').onchange=async()=>{
  const enabled=$('allowCheck').checked;
  await chrome.storage.local.set({releaseOff:!enabled});
  await releaseUI(false,!enabled);
};
$('releaseCheck').onclick=async()=>{
  await chrome.storage.local.remove('skipRelease');
  await releaseUI(true);
};
const deskMac=/Mac/.test(navigator.platform);
const deskWhere=deskMac?'Mac 屏幕右上方菜单栏':'Windows 任务栏右下角（可能收在 ∧ 里）';
let deskState='',deskBusy=false;
function deskRender(state){
  deskState=state;
  const present=state==='installed',outdated=state==='upgrade';
  $('desktopCard').hidden=!['available','installed','upgrade','unsupported'].includes(state);
  $('deskHint').textContent=present?'已安装 · '+deskWhere+'点「译」启停。右键可选应用。':
    outdated?'桌面版有更新。请退出桌面版再更新，保留原来的设置。':
    state==='unsupported'?'需要 Apple 芯片 Mac（macOS 14.2 起）或 Windows x64（10 22H2 起）。':'用喜欢的播放器听音声、看直播，直接看中文。';
  $('deskAbout').hidden=state==='unsupported';
  $('deskAbout').textContent=present?'使用方法':outdated?'更新桌面版':'了解并安装';
}
function deskShow(){
  if(deskBusy||$('deskDialog').open)return;
  const present=deskState==='installed',outdated=deskState==='upgrade';
  $('deskOS').textContent=deskMac?'Mac':'Windows 预览版';
  $('deskIntro').textContent=present?'从安装目录 app → Desktop 打开'+(deskMac?'「随声字幕.app」':' Captions.exe')+'，然后看'+deskWhere+'。':
    '在'+deskWhere+'加一个「译」图标。原来的网页插件照常使用，不用同时开两边。';
  $('deskNeeds').textContent=deskMac?'安装需要 Apple 命令行工具。首次启用时，允许系统音频录制即可，不需要麦克风。':'Windows 10 可听默认播放设备的声音。单应用听译建议使用 Windows 11。';
  $('deskLoginRow').hidden=present||outdated;
  $('deskLogin').checked=false;
  if(outdated)$('deskIntro').textContent='先右键「译」退出桌面版，再更新。原有的登录启动和音源设置会保留。';
  $('deskLater').textContent=present?'知道了':outdated?'以后再说':'暂不安装';
  $('deskInstall').hidden=present;
  $('deskInstall').textContent=outdated?'更新并打开':'安装并打开';
  $('deskResult').textContent='';
  $('deskReturn').textContent=present?'右键「译」可更改登录启动和字幕外观。':'以后可以右键扩展图标，在「选项」里安装。';
  $('deskDialog').showModal();
}
async function deskCheck(state){
  deskRender(state);
  const {desktopPending}=await chrome.storage.local.get(['desktopPending']);
  if(!desktopPending)return;
  if(state==='available'){
    if(active||selected)return;
    if(document.visibilityState!=='visible'){
      document.addEventListener('visibilitychange',()=>{if(!document.hidden)check()},{once:true});
      return;
    }
    deskShow();
  }
  await chrome.storage.local.set({desktopPending:false,desktopOffered:true});
}
$('deskAbout').onclick=deskShow;
$('deskLater').onclick=()=>$('deskDialog').close();
$('deskDialog').oncancel=e=>{if(deskBusy)e.preventDefault()};
$('deskInstall').onclick=async e=>{
  if(!e.isTrusted||deskBusy||!['available','upgrade'].includes(deskState))return;
  const status=$('deskResult');
  if(active||selected){status.textContent='请先关闭本机播放器，再安装桌面字幕。';return}
  deskBusy=true;
  $('deskInstall').disabled=$('deskLater').disabled=$('deskLogin').disabled=true;
  status.textContent='正在准备桌面字幕，请保留此页，完成后会显示「译」。';
  try{
    const m=await chrome.runtime.sendNativeMessage('local.suisheng.captions',
      {type:'init',check:true,desktop:'install',login:$('deskLogin').checked&&!$('deskLoginRow').hidden});
    if(!['ready','installed'].includes(m?.state))throw Error(m?.text||'');
    deskRender('installed');
    await chrome.storage.local.set({desktopOffered:true,desktopPending:false});
    $('deskInstall').hidden=$('deskLoginRow').hidden=true;
    $('deskLater').textContent='完成';
    status.textContent='已安装。播放日语音声或直播，点'+deskWhere+'的「译」。再点一次停止。';
    $('deskReturn').textContent='右键「译」可以更改登录启动和字幕外观。';
  }catch(err){
    status.textContent=err.message?.includes('xcode-select')?err.message:'安装未完成。请先退出桌面版，打开 app 里的 '+(deskMac?'Mac.command':'Windows.cmd')+'，选择桌面版查看提示。网页插件仍可用。';
  }finally{
    deskBusy=false;
    $('deskInstall').disabled=$('deskLater').disabled=$('deskLogin').disabled=false;
  }
};
let maintaining=false;
async function maintain(e,action){
  if(!e.isTrusted||maintaining||deskBusy)return;
  const status=$('maintenanceStatus');
  if(active||selected){status.textContent='请先关闭本机播放器。';return}
  maintaining=true;
  $('maintenance').classList.add('busy');
  for(const k of ['repair','installUpdate','deskAbout','demo','choose'])$(k).disabled=true;
  status.textContent=action==='update'?'正在校验新版，保留已有模型。请勿关页…':'正在检查并修复，请保留此页。只补齐需要修复或更新的组件…';
  $('maintenance').scrollIntoView({block:'nearest'});
  try{
    const m=await chrome.runtime.sendNativeMessage('local.suisheng.captions',{type:'init',check:true,maintain:action});
    if(m?.type!=='maintenance')throw Error();
    status.textContent=m.text||'请重试';
    if(m.ok&&m.version!==ext){
      const disk=await (await fetch(chrome.runtime.getURL('manifest.json'),{cache:'no-store'})).json();
      if(disk.version===m.version&&!active&&!selected){
        status.textContent='已更新到 '+m.version+'，正在重新加载…';
        setTimeout(()=>chrome.runtime.reload(),800);return;
      }
    }
    if(m.ok)await check();
  }catch{status.textContent='请从原 app 目录打开 '+(deskMac?'Mac.command':'Windows.cmd')+'，点「检查并修复」。'}
  finally{
    maintaining=false;
    $('maintenance').classList.remove('busy');
    for(const k of ['repair','installUpdate','deskAbout','demo','choose'])$(k).disabled=false;
  }
}
$('repair').onclick=e=>maintain(e,'repair');
$('installUpdate').onclick=e=>maintain(e,'update');
async function check(){
  const box=$('version');
  $('retry').hidden=true;$('retry').textContent='重新连接';$('retry').onclick=check;
  box.textContent='扩展 '+ext+' · 正在检查本机连接';
  try{
    const m=await chrome.runtime.sendNativeMessage('local.suisheng.captions',{type:'init',check:true});
    if(m.type!=='connected')throw Error();
    const matches=ext===m.version;
    $('releaseOptions').hidden=!(matches&&m.channel);
    $('maintenance').hidden=!(matches&&m.managed);
    $('installUpdate').hidden=!(matches&&m.managed&&m.channel);
    if(m.repairNeeded)$('maintenanceStatus').textContent='检测到语音组件缺失或大小异常，点右侧修复。';
    else if(m.decoderUpdate)$('maintenanceStatus').textContent='本机视频预读组件过旧，点「检查并修复」更新。仍可实时听译。';
    if(matches&&m.desktop)deskCheck(m.desktop).catch(()=>{});
    if(matches&&m.channel)releaseUI();
    document.title='随声字幕 '+ext+(matches?' · 已连接':' · 本机服务 '+m.version+' · 版本不一致');
    box.className=matches?'ok':'error';$('retry').hidden=matches;
    box.textContent='扩展 '+ext+' · 本机服务 '+(m.version||'版本未知')+(matches?' · 已连接':' · 版本不一致，请在应用管理中重新加载随声字幕');
    if(!matches&&!active&&!selected){
      // A local update can replace files while Chromium still has the old
      // manifest loaded. Only offer a reload for a matching on-disk release.
      try{
        const disk=await (await fetch(chrome.runtime.getURL('manifest.json'),{cache:'no-store'})).json();
        if(disk.version===m.version&&!active&&!selected){
          const reload=()=>{if(!active&&!selected)chrome.runtime.reload()};
          $('retry').textContent='重新加载扩展';
          $('retry').onclick=reload;
          if(location.hash==='#reload'){
            history.replaceState(null,'',location.pathname);
            box.textContent='正在加载本机已安装的版本 '+m.version;
            reload();
          }
        }
      }catch{}
    }
  }catch{box.className='error';box.textContent='听译暂未连接。打开原 app 里的 '+(deskMac?'Mac.command':'Windows.cmd')+'，点「检查并修复」';$('retry').hidden=false}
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
  s.read?.abort();s.window?.stop();s.window=null;s.index=null;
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
  operation++;pendingSub=null;localMedia=null;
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
  if(m.type==='clock'){s.clock=m;syncAnalysis(s);s.window?.clock(m)}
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
    if(response.mode==='audio'){
      if(localMedia&&response.eco&&video.playbackRate===1&&!video.mediaKeys){
        s.read=new AbortController();
        try{s.index=await FileAudio.open(localMedia,video.duration,s.read.signal)}catch{}
      }
      if(s!==active)return;
      if(!s.index)await attachAudio(s);
    }
    if(s!==active)return;
    const port=s.client=chrome.runtime.connect({name:'local-file'});
    port.onDisconnect.addListener(()=>{
      const ignored=chrome.runtime.lastError;
      if(s===active)closeSession('字幕连接已断开，点「开启听译」重试',false);
    });
    port.onMessage.addListener(m=>{
      if(s!==active||m.sid!==s.sid)return;
      if(m.type==='stop'){closeSession(m.error||'字幕已关闭',false);return}
      if(m.type==='fallback'){
        if(s.window?.g===m.fileGen)liveFallback(s);return
      }
      if(m.type==='cue'&&m.fileGen!=null){
        s.window?.cue(m);return;
      }
      captionOverlay.receive(m);
      if(m.type==='notice')report(m.text);
      if(m.type==='ready'){
        s.ready=true;
        if(s.index){
          s.window?.stop();
          if(m.localFile&&s.clock?.eco&&video.playbackRate===1){
            s.window=new FileWindow(video,s.index,
              packet=>emit({...packet,sid:s.sid}),msg=>{if(s===active)captionOverlay.receive(msg)},()=>liveFallback(s));
            if(s.clock)s.window.clock(s.clock);
          }else liveFallback(s);
        }
        report(m.mode==='zh'?'原片中文字幕 · 无需听译':m.mode==='ja'?'日文字幕翻译中':s.window?'本机听译已开启 · 音频预读':'本机听译已开启');
        if(s.play){
          s.play=false;
          video.play().catch(()=>{if(active===s)report('字幕已就绪，点视频播放')});
        }
      }
    });
    port.postMessage({type:'begin',localFile:!!s.index,sid:s.sid,mode:response.mode,fast:s.clock?.fast??response.fast,eco:s.clock?.eco??response.eco});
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
  localMedia=file;selected=URL.createObjectURL(file);loading=true;pendingSub=sub;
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
