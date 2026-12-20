(()=>{
'use strict';
if(!globalThis.chrome?.runtime?.id)return;
const extVersion=chrome.runtime.getManifest().version;
if(globalThis.__suishengInstalled===extVersion)return;
globalThis.__suishengInstalled=extVersion;
document.getElementById?.('suisheng-115-subtitles')?.remove();
let session;
// Two reading slots. Use elapsed viewing time, independent of video speed.
// Ordered short replies can share a slot. Never evict a protected final.
class Reader {
  constructor(paint,overflow){this.paint=paint;this.overflow=overflow;this.clear()}
  clear(){this.rows=[];this.waiting=[];this.now=0;this.paint(this.rows)}
  duration(text){
    const n=Array.from(text.replace(/\s/g,'')).length;
    return Math.max(2300,Math.min(9000,1550+n*185));
  }
  amend(id,text){
    for(const r of [...this.rows,...this.waiting]){
      if(r.partial||r.replay)continue;
      const parts=r.pieces||[r],part=parts.find(p=>p.id===id);
      if(!part||part.corrected||part.text===text)continue;
      part.text=text;part.corrected=true;
      if(r.pieces)r.text=parts.map(p=>p.text).join('　');
      const visible=this.rows.includes(r);
      // Give the changed text time to be read without evicting the other row.
      r.left=Math.max(r.left,visible?Math.min(this.duration(text),3000):this.duration(text));
      if(visible)this.paint(this.rows);
      return true;
    }
    return false;
  }
  put(c){
    const all=[...this.rows,...this.waiting];
    const preview=all.find(x=>x.id===c.id);
    if(preview){
      if(!preview.partial||c.partial&&preview.text===c.text)return;
      Object.assign(preview,c,{left:this.duration(c.text)});
      if(this.rows.includes(preview))this.paint(this.rows,c);
      return;
    }
    if(c.partial&&(this.rows.length>=2||this.waiting.length))return;
    if(!c.partial)this.rows=this.rows.filter(row=>!row.partial);
    this.waiting.push({...c,left:this.duration(c.text),queued:this.now});
    this.advance(0);
  }
  advance(ms){
    this.now+=ms;
    const n=this.rows.length;
    this.rows=this.rows.filter(r=>(r.left-=ms)>0);
    if(n!==this.rows.length)this.paint(this.rows);
    while(this.waiting.length){
      const next=this.waiting[0],last=this.rows.at(-1);
      if(this.now-next.queued>2800||this.waiting.length>4){
        this.waiting.shift();this.overflow();continue;
      }
      if(this.rows.length===2){
        // Append, never replace. Keep the old deadline even for a tiny reply.
        if(!last.partial&&!next.partial&&last.text.length+next.text.length<=18&&
           next.text.length<=8&&(last.parts||1)<3){
          this.waiting.shift();
          last.pieces??=[{id:last.id,text:last.text,corrected:last.corrected}];
          last.pieces.push({id:next.id,text:next.text,corrected:next.corrected});
          last.text+='　'+next.text;last.parts=(last.parts||1)+1;
          last.left=Math.max(last.left,next.left);this.paint(this.rows,next);
          continue;
        }
        break;
      }
      this.rows.push(this.waiting.shift());this.paint(this.rows,next);
    }
  }
}
const local=location.protocol==='chrome-extension:' && location.pathname==='/help.html';


const clock=()=>performance.now();
const pick=()=>[...document.querySelectorAll('video')].filter(v=>v.getBoundingClientRect().width>80).sort((a,b)=>{
  const size=v=>v.clientWidth*v.clientHeight*(v.paused?1:4);
  return size(b)-size(a);
})[0];
function setup(sid){
  if(session)session.close();
  let video=pick(), mode='audio', track, oldMode, ready=false, done=false, lastURL=location.href;
  let ranked=false,timerGen=0;
  const currentLags=[];
  function discardTimes(){timerGen++;currentLags.length=0}
  function speedInfo(){
    if(mode!=='audio')return '';
    let txt=ranked?' · 候选纠错已加载':' · 标准听译';
    if(webLead>=.3)txt+=' · 预读 '+webLead.toFixed(1)+' 秒';
    if(!currentLags.length)return txt+' · 等待有效样本';
    const a=currentLags.slice().sort((l,r)=>l-r),n=a.length;
    const med=(a[(n-1)>>1]+a[n>>1])/2;
    return txt+' · 近 '+n+' 条上屏中位 '+med.toFixed(2)+' 秒'+(n>=10?' · P90 '+a[Math.ceil(.9*n)-1].toFixed(2)+' 秒':'');
  }
  let hostVersion="",eco=true,fast=false,heartbeat=0,missed=0,videoPort=new AbortController(),mending=0;
  let prefs={scale:1,y:13,x:50}, lastTick=0, painted=0, cached=false;
  let noticeTimer,blurTimer,monitor,latest=0, broken=0, lastTime=0, lastRead=clock(), idleAt=0, reviewOpen=false, resumeReview=false;
  const port=new AbortController(), signal=port.signal;
  const host=document.createElement('div');
  host.id='suisheng-115-subtitles';
  const root=host.attachShadow({mode:'closed'});
  root.innerHTML=`
  <style>
    :host{all:initial!important;display:block!important;position:fixed!important;inset:0!important;pointer-events:none!important;z-index:2147483647!important;isolation:isolate!important;}
    *{box-sizing:border-box}
    .area{position:absolute;overflow:hidden;text-align:center;pointer-events:none;user-select:none;color:#fff;font:14px -apple-system,"PingFang SC",sans-serif}
    .cap{position:absolute;left:4%;width:92%;text-wrap:balance;line-height:1.46;font-weight:600;letter-spacing:.02em;overflow-wrap:anywhere;text-align:center;color:#fff;font-family:"PingFang SC","Microsoft YaHei",sans-serif;text-shadow:0 1px 3px #000}
    .cap span{padding:.11em .42em;background:rgba(8,12,16,.78);border-radius:.21em;-webkit-box-decoration-break:clone;box-decoration-break:clone;}
    .cap span:empty,[hidden]{display:none!important}
    .cap{display:flex;flex-direction:column;align-items:center;gap:.16em;max-height:95%;line-height:1.34}
    .cap span{display:block;max-width:100%;white-space:pre-line;pointer-events:auto;touch-action:none;cursor:grab}.cap.moving span{cursor:grabbing}
    .cap span:first-child:not(:last-child){background:rgba(8,12,16,.83)}
    .review{position:absolute;bottom:8%;right:3%;width:min(460px,94%);max-height:74%;display:flex;flex-direction:column;text-align:left;pointer-events:auto;background:#0c191cf5;border:1px solid #ffffff35;border-radius:14px;overflow:hidden;box-shadow:0 8px 28px #0005}
    .review header{display:flex;align-items:center;justify-content:space-between;padding:9px 13px;border-bottom:1px solid #ffffff20;gap:6px}
    .review header b{font-size:15px;color:#bcf8e1}
    .review .list{overflow:auto;overscroll-behavior:contain;padding:5px 8px;min-height:0}
    .review button[data-time]{width:100%;height:auto;text-align:left;display:flex;align-items:baseline;gap:12px;line-height:1.6;padding:8px;font-size:16px;color:white;overflow-wrap:anywhere;white-space:pre-wrap}
    .review time{font-size:12px;font-variant-numeric:tabular-nums;color:#92e0c6;flex:none}
    .review footer{font-size:12px;color:#bed0ce;padding:9px 15px;border-top:1px solid #ffffff20}
    .review header button{color:white;background:#ffffff15}
    .bar button[data-btn=review]{color:#baf6df}
    .review button:hover{background:#ffffff16}
    .bar,.toast{background:rgba(13,23,27,.94);border:1px solid #ffffff2e;box-shadow:0 3px 16px #0003;position:absolute;display:flex;align-items:center;gap:4px;border-radius:11px}
    .bar{top:10%;right:3%;padding:5px;pointer-events:auto;transition:opacity .18s;opacity:0;max-width:94%;flex-wrap:wrap;justify-content:flex-end}
    .bar:not(:hover):not(.show):not(:focus-within){pointer-events:none}
    .bar:hover,.bar.show,.bar:focus-within{opacity:1}
    .mark{font-size:13px;white-space:nowrap;font-weight:600;padding:0 8px;color:#b9f5df}
    .dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#78ebbd;margin-right:7px;vertical-align:2px}
    .toast{top:23%;left:50%;transform:translateX(-50%);padding:9px 14px;max-width:94%;width:max-content;line-height:1.4}
    .toast:empty{display:none}
    button{font:500 14px -apple-system,"PingFang SC",sans-serif;border:none;border-radius:6px;min-width:30px;height:30px;background:transparent;color:white;cursor:pointer;padding:0 6px}
    button:hover,button:focus-visible{background:#ffffff26}
    button[data-btn=mode]{font-size:12px;background:#ffffff16}
    button:last-child{color:#ffc7c7}
  </style>
  <div class="area">
    <div class="cap" role="status" aria-label="随声简体中文字幕"><span></span><span class="bottom"></span></div>
    <div id="status-message" class="toast" role="status"></div>
    <div class="bar show" role="toolbar" aria-label="随声字幕控制">
      <span class="mark"><i class="dot"></i><span class="tag">随声字幕</span></span>
      <button type="button" data-btn="mode" title="点击切换 低耗 → 稳句 → 抢先">低耗</button>
      <button type="button" data-btn="small" aria-label="缩小字幕" title="缩小字幕">A−</button>
      <button type="button" data-btn="big" aria-label="放大字幕" title="放大字幕">A+</button>
      <button type="button" data-btn="up" aria-label="上移字幕" title="上移字幕">↑</button>
      <button type="button" data-btn="down" aria-label="下移字幕" title="下移字幕">↓</button>
      <button type="button" data-btn="review" title="暂停并查看最近字幕" aria-expanded="false">回看</button>
      <button type="button" data-btn="info" aria-controls="status-message" aria-expanded="false" aria-label="查看字幕状态" title="字幕状态 · 再点收起">ⓘ</button>
      <button type="button" data-btn="resetPos" title="恢复字幕位置" aria-label="恢复字幕位置">◎</button>
      <button type="button" data-btn="help" aria-label="打开使用手册" title="本机视频和使用手册">?</button>
      <button type="button" data-btn="exit" aria-label="关闭随声字幕" title="关闭字幕">×</button>
    </div>
    <section class="review" hidden aria-label="字幕回看">
      <header><b>字幕回看</b><button type="button" class="save" title="把本次已收录的中文字幕保存为文件">保存 SRT</button><button type="button" class="back">返回</button></header>
      <div class="list"></div>
      <footer>点一句跳回原处 · 列表最近 80 句，保存本次已收录的最多 2500 句</footer>
    </section>
  </div>`;
  const el=q=>root.querySelector(q);
  const cap=el('.cap'), line=el('.cap span'), toast=el('.toast'), bar=el('.bar'), tag=el('.tag'), area=el('.area');
  const bottom=el('.bottom'), panel=el('.review'), list=el('.list'), back=el('.back'), reviewBtn=el('[data-btn=review]');
  // Timed results stay outside the reading slots until the spoken onset.
  const future=[];
  let revision=0,webLead=0;
  const cache=[], pending=new Map(), translated=new Map(), recent=[];
  let slotEpoch=0, replayed=new Set(), highWater=0, replayMode=false, pin=null, overflowAt=-Infinity;
  let baseFont=24,available=0,fitTask=false;
  const reader=new Reader(render,()=>{
    if(clock()-overflowAt>12000){message('对白密集，点「回看」可查看完整字幕',2200);overflowAt=clock()}
  });
  let cueList=[], lastSource=video?.currentSrc||'', lastPlay=0;
  const modeBtn=el('[data-btn=mode]');
  const identity=()=>location.origin+location.pathname;
  const initialPage=identity();
  function emit(m){
    if(done)return;
    try{
      if(local){globalThis.localCaptions.emit({...m,sid});return}
      chrome.runtime.sendMessage({...m,sid,to:'worker'}).then(()=>missed=0,()=>{
        if(++missed>=5)close('字幕连接已中断，请点扩展图标重新开启')
      })
    }catch{close()}
  }
  const infoButton=el('[data-btn=info]');
  function message(text,duration=3300,isInfo=false){
    clearTimeout(noticeTimer);toast.textContent=text;
    infoButton.setAttribute('aria-expanded',String(isInfo));
    if(duration)noticeTimer=setTimeout(()=>{
      toast.textContent='';
      infoButton.setAttribute('aria-expanded','false');
    },duration);
  }
  function focus(){
    bar.classList.add('show');clearTimeout(blurTimer);
    blurTimer=setTimeout(()=>bar.classList.remove('show'),2600);
  }
  let drag=null;
  function anchor(){
    const dx=(prefs.x-50)*area.clientWidth/100;
    const limit=Math.max(0,(area.clientWidth-Math.max(line.offsetWidth,bottom.offsetWidth))/2-4);
    const pos=Math.max(-limit,Math.min(limit,dx));
    cap.style.left='calc(4% + '+pos+'px)';
  }
  cap.title='拖动字幕调整位置 · 点一下回看';
  cap.addEventListener('pointerdown',e=>{
    if(e.button!==0||!e.isPrimary||drag||reviewOpen)return;
    e.stopPropagation();e.preventDefault();
    const a=area.getBoundingClientRect(),r=cap.getBoundingClientRect();
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,left:r.left+r.width/2-a.left,bottom:a.bottom-r.bottom,original:{...prefs},moved:false};
    cap.setPointerCapture(e.pointerId);
  },{signal});
  cap.addEventListener('pointermove',e=>{
    if(!drag||e.pointerId!==drag.id)return;
    e.stopPropagation();
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(!drag.moved&&Math.hypot(dx,dy)<5)return;
    drag.moved=true;cap.classList.add('moving');
    prefs.x=Math.max(1,Math.min(99,(drag.left+dx)*100/Math.max(area.clientWidth,1)));
    prefs.y=Math.max(1,Math.min(94,(drag.bottom-dy)*100/Math.max(area.clientHeight,1)));
    layout();anchor();
  },{signal});
  for(const kind of ['pointerup','pointercancel','lostpointercapture'])cap.addEventListener(kind,e=>{
    if(!drag||drag.id!==e.pointerId)return;
    e.stopPropagation();
    const d=drag;drag=null;cap.classList.remove('moving');
    if(kind!=='pointerup'){prefs=d.original;layout();anchor();return}
    if(d.moved)chrome.storage.local.set({style:prefs}).catch(()=>{});
    else review();
  },{signal});
  cap.addEventListener('click',e=>{e.preventDefault();e.stopPropagation()},{signal});
  function layout(){
    const full=document.fullscreenElement;
    const target=full&&full.tagName!=='VIDEO'?full:document.documentElement;
    if(host.parentElement!==target)target.appendChild(host);
    const r=video?.getBoundingClientRect()||{left:0,top:0,width:innerWidth,height:innerHeight};
    let w=r.width,h=r.height,x=r.left,y=r.top;
    if(video?.videoWidth&&video.videoHeight&&getComputedStyle(video).objectFit==='contain'){
      const k=Math.min(w/video.videoWidth,h/video.videoHeight);
      const nw=video.videoWidth*k,nh=video.videoHeight*k;
      x+=(w-nw)/2;y+=(h-nh)/2;w=nw;h=nh;
    }
    const geometry='left:'+x+'px;top:'+y+'px;width:'+w+'px;height:'+h+'px';
    if(area.dataset.g!==geometry){area.style.cssText=geometry;area.dataset.g=geometry;}
    const font=Math.round(Math.max(19,Math.min(41,Math.min(h*.053,w*.033)))*prefs.scale);
    const offset=local&&video?.paused?Math.max(h*prefs.y/100,Math.min(h*.32,68)):h*prefs.y/100;
    const room=h*.96-offset;
    if(font!==baseFont||room!==available||cap.dataset.width!==String(w)){
      if(!cap.style.fontSize)cap.style.fontSize=font+'px';
      baseFont=font;available=room;cap.dataset.width=String(w);fit();
    }
    cap.style.bottom=offset+'px';
    if(prefs.x!==50||cap.style.left)anchor();
    if(local)bar.style.top=Math.max(48,h*.1)+'px';
  }
  function fit(){
    if(fitTask)return;
    fitTask=true;
    requestAnimationFrame(()=>{
      fitTask=false;if(done)return;
      cap.style.fontSize=baseFont+'px';
      cap.style.transform='';
      if(!available||!(line.textContent||bottom.textContent))return;
      // Fit wrapped sentences after resize or moving the subtitles upwards.
      const room=Math.max(available,area.clientHeight*.44);
      let px=baseFont;
      while(px>15&&cap.scrollHeight>room){
        px=Math.max(15,px-2);cap.style.fontSize=px+'px';
      }
      const dy=Math.min(parseFloat(cap.style.bottom)-4,cap.scrollHeight-available);
      if(dy>0)cap.style.transform='translateY('+dy+'px)';
      anchor();
    });
  }
  function close(error){
    if(done)return;
    done=true;port.abort();videoPort.abort();clearInterval(monitor);clearTimeout(blurTimer);clearTimeout(noticeTimer);
    if(track&&oldMode!==undefined)try{track.mode=oldMode}catch{}
    clearSource();
    bar.remove();session=null;
    if(error){
      toast.textContent=error;
      if(!video||!video.isConnected||video.clientWidth<100){area.style.cssText='inset:0';}
      setTimeout(()=>host.remove(),6500);
    }else host.remove();
  }
  function exit(reason='manual'){emit({type:'end',reason});close()}
  function clear(){
    slotEpoch++;reader.clear();replayed.clear();lastRead=clock();pin=null;
  }
  function advance(frozen=false){
    const now=clock();
    if(!frozen&&!reviewOpen&&!document.hidden)reader.advance(Math.max(0,now-lastRead));
    lastRead=now;
  }
  function remember(c){
    const prev=recent.findLast(x=>Math.abs(x.begin-c.begin)<.35&&x.text===c.text);
    if(prev)return prev;
    const entry={begin:c.begin,end:c.end,text:c.text};
    recent.push(entry);if(recent.length>2500)recent.shift();
    if(reviewOpen)fillReview(reviewEntries());
    return entry;
  }
  function stamp(t){
    const n=Math.floor(Math.max(0,t));
    return (n>=3600?Math.floor(n/3600)+':':'')+String(Math.floor(n/60)%60).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
  }
  function hideReview(resume=false){
    if(!reviewOpen)return;
    reviewOpen=false;panel.hidden=true;list.replaceChildren();
    reviewBtn.setAttribute('aria-expanded','false');lastRead=clock();
    if(resume&&resumeReview&&!video.ended)video.play().catch(()=>{});
    resumeReview=false;
  }
  function review(){
    if(reviewOpen){hideReview(true);return}
    const entries=reviewEntries();
    if(!entries.length&&mode!=='audio'){message('还没有可以回看的字幕',1800);return}
    resumeReview=!video.paused&&!video.ended;
    reviewOpen=true;video.pause();
    back.textContent=resumeReview?'继续播放':'返回';
    reviewBtn.setAttribute('aria-expanded','true');
    panel.hidden=false;message('',0);
    fillReview(entries,true);
    back.focus({preventScroll:true});
  }
  function reviewEntries(){
    return recent.filter(c=>c.begin<=video.currentTime+.5).sort((a,b)=>a.begin-b.begin).slice(-80);
  }
  function fillReview(entries,follow=false){
    // A translation can finish just after pause. Keep the reader's place.
    const stick=follow||list.scrollHeight-list.clientHeight-list.scrollTop<22;
    const pos=list.scrollTop;
    const focused=root.activeElement?.dataset.time;
    list.replaceChildren();
    el('.save').disabled=!recent.length;
    if(!entries.length){
      const tip=document.createElement('div');
      tip.style.padding='12px';tip.textContent='还没有字幕，刚说完的句子译好后会出现在这里。';list.appendChild(tip);
    }
    for(const c of entries){
      const b=document.createElement('button'),t=document.createElement('time');
      b.type='button';b.dataset.time=String(c.begin);t.textContent=stamp(c.begin);
      b.append(t,document.createTextNode(c.text));
      b.addEventListener('click',()=>{
        const target=Math.max(0,c.begin-.22);
        if(!Number.isFinite(video.duration)&&!video.seekable?.length){
          message('这个视频不支持跳转');return;
        }
        try{
          hideReview();video.currentTime=target;
          video.play().catch(()=>message('请按播放键继续'));
        }catch{message('无法跳转，请使用播放器进度条')}
      });
      list.appendChild(b);
    }
    list.scrollTop=stick?list.scrollHeight:pos;
    if(focused)Array.from(list.children).find(b=>b.dataset.time===focused)?.focus({preventScroll:true});
  }
  function render(rows,c){
    const a=rows[0]?.text||'',b=rows[1]?.text||'';
    if(line.textContent!==a)line.textContent=a;
    if(bottom.textContent!==b)bottom.textContent=b;
    if(!rows.length)return;
    fit();
    if(!c)return;
    const lag=()=>Math.max(0,(video.currentTime-c.end)/(video.playbackRate||1));
    const stamp=timerGen,epoch=slotEpoch;
    const row=rows.at(-1);
    requestAnimationFrame(()=>requestAnimationFrame(()=>{
      if(done||epoch!==slotEpoch||!reader.rows.includes(row)||!row.text.includes(c.text))return;
      const r=(reader.rows.indexOf(row)===0?line:bottom).getBoundingClientRect();
      const visible=!document.hidden&&!reviewOpen&&r.width>0&&r.height>0&&r.bottom>0&&r.top<innerHeight&&r.left<innerWidth&&r.right>0&&host.isConnected;
      if(visible)painted++;
      if(visible&&stamp===timerGen&&mode==='audio'&&!c.partial&&!c.replay&&!video.paused&&!video.seeking&&
         Number.isFinite(c.end)&&video.currentTime>=c.end&&video.playbackRate>0&&video.readyState>=2){
        currentLags.push(lag());if(currentLags.length>30)currentLags.shift();
      }
      bar.setAttribute('aria-label','随声字幕控制 · 已显示 '+painted+' 条');
      emit({type:'paint',lag:lag(),queue:c.queue||0,tr:c.tr||0,asr:c.asr||0,
        length:c.text.length,preview:+!!c.partial,cache:+!!c.replay,visible:+visible});
    }));
  }
  function draw(c,replay=false){
    if(!c?.text||done)return;
    advance(video.paused||video.seeking||video.readyState<2);
    const item={...c,text:String(c.text).trim(),replay,id:replay?'r'+c.key+':'+c.begin:'l'+timerGen+':'+c.key};
    if(item.text)reader.put(item);
  }
  function playDue(t){
    while(future.length&&future[0].due<=t+.035){
      const m=future.shift();
      if(!video.seeking&&m.revision===revision&&m.end>=t-1.8)receive(m);
    }
  }
  function refreshClock(reset=false){
    if(!video||done)return;
    const t=video.currentTime,rate=video.playbackRate||1;
    if(reset){revision++;future.length=0;webLead=0;latest=0}
    emit({type:'clock',revision,t,rate,fast,eco,playing:video.isConnected&&!mending&&!video.paused&&!video.ended&&!video.seeking&&video.readyState>=2,reset,cached});
  }
  function reset(){
    if(!video)return;
    discardTimes();hideReview();clear();latest=0;pending.clear();
    lastTime=video.currentTime;
    replayMode=mode==='audio'&&lastTime<=highWater+.2;
    cached=replayMode&&cache.some(c=>c.begin<=lastTime+.26&&c.end>=lastTime);
    if(!video.seeking&&replayMode)replayAt(lastTime);
    refreshClock(true);
  }
  function replayAt(t){
    let hit=false;
    for(const c of cache){
      if(c.begin>t+.06||t>=c.end+.18)continue;
      hit=true;
      if(!replayed.has(c)){replayed.add(c);draw(c,true)}
    }
    if(cached!==hit){cached=hit;refreshClock(true)}
    if(!hit&&t>highWater+.22)replayMode=false;
  }
  function originalTrack(){
    const list=Array.from(video.textTracks||[]).filter(t=>t.kind==='subtitles'||t.kind==='captions');
    for(const lang of ['zh','ja']){
      const found=list.find(t=>(lang==='zh'?/^(zh(-hans|-cn)?|cmn)$/i:/^(ja(-jp)?|jpn)$/i).test(t.language)
                   &&t.cues?.length&&Array.from(t.cues).some(c=>c.text&&c.endTime>video.currentTime));
      if(!found)continue;
      track=found;oldMode=track.mode;track.mode='hidden';mode=lang;return;
    }
  }
  function trackTick(t){
    if(track?.cues?.length!==cueList.length)cueList=Array.from(track?.cues||[]);
    if(!cueList.length)return;
    let lo=0,hi=cueList.length;
    while(lo<hi){const mid=(lo+hi)>>1;if(cueList[mid].endTime<t)lo=mid+1;else hi=mid}
    const active=[];
    for(let i=lo;i<Math.min(cueList.length,lo+4);i++){
      const c=cueList[i],key='t'+i;
      if(c.startTime>t+14)break;
      const text=(c.text||'').replace(/<[^>]*>/g,'').trim();
      if(!text)continue;
      if(mode==='ja'&&!translated.has(key)&&(clock()-(pending.get(key)??-30000)>15000)&&pending.size<4){
        pending.set(key,clock());
        emit({type:'track',key,text,begin:c.startTime,end:c.endTime});
      }
      if(t>=c.startTime&&t<c.endTime){
        const out=mode==='zh'?{text,key,begin:c.startTime,end:c.endTime}:translated.get(key);
        if(out)active.push(out)
      }
    }
    for(const [k,when] of pending)if(clock()-when>16000)pending.delete(k);
    // File/embedded tracks retain their authored timecodes.
    const signature=active.map(c=>c.key).join(',');
    if(signature!==pin){
      clear();pin=signature;
      active.forEach(remember);
      if(active.length)draw({...active[0],text:active.map(c=>c.text).join('\n')});
    }
  }
  function clearSource(){
    discardTimes();hideReview();clear();recent.length=0;cache.length=0;translated.clear();pending.clear();cueList=[];highWater=0;replayMode=false;
    cached=false;latest=0;
  }
  function bindVideo(){
    videoPort.abort();videoPort=new AbortController();
    const opts={signal:videoPort.signal};
    for(const event of ['seeking','seeked'])video.addEventListener(event,reset,opts);
    video.addEventListener('emptied',()=>{clearSource();refreshClock(true)},opts);
    video.addEventListener('ratechange',()=>{discardTimes();latest=0;refreshClock(true)},opts);
    video.addEventListener('pause',()=>{advance(true);refreshClock()},opts);
    video.addEventListener('playing',()=>{hideReview();advance(true);refreshClock()},opts);
    video.addEventListener('ended',()=>refreshClock(),opts);
  }
  function tick(){
    if(done||!video)return;
    if(location.href!==lastURL){
      if(identity()!==initialPage)return exit('navigation');
      lastURL=location.href;emit({type:'event',reason:'same_page_url'});
    }
    if(!host.isConnected)layout();
    if(!video.isConnected||mending){
      if(!mending){mending=Date.now();clearSource();refreshClock(true)}
      const next=pick();
      if(!next||!next.isConnected){
        if(Date.now()-mending>12000)return exit('removed');
        return;
      }
      if(mode!=='audio')return exit('new_video');
      video=next;lastSource=next.currentSrc;mending=0;bindVideo();layout();refreshClock(true);
      emit({type:'event',reason:'element_rebound'});
    }
    if(lastSource&&video.currentSrc&&lastSource!==video.currentSrc){
      if(mode!=='audio')return exit('new_video');
      clearSource();lastSource=video.currentSrc;refreshClock(true);
      emit({type:'event',reason:'source_rebound'});
    }
    if(!lastSource)lastSource=video.currentSrc;
    if(video.ended){
      if(!broken)broken=Date.now();
      if(!reviewOpen&&Date.now()-broken>11000)return exit('end');
    }else broken=0;
    const t=video.currentTime;
    if(video.paused&&!video.ended||reviewOpen){
      if(!idleAt)idleAt=clock();
      if(clock()-idleAt>=300000)return exit('idle');
    }else idleAt=0;
    if(clock()-lastTick>240){layout();refreshClock();lastTick=clock()}
    if(!ready)return;
    if(mode!=='audio'){trackTick(t);return}
    advance((video.paused||video.readyState<2)&&!video.ended||video.seeking);
    if(video.seeking)return;
    if(replayMode)replayAt(t);
    if(!video.paused&&video.readyState>=2)playDue(t);
    lastTime=t;
  }
  function receive(m){
    if(m.type==='stop'){close(m.error);return}
    if(m.type==='probe'){refreshClock();return}
    if(m.type==='notice'){message(m.text);return}
    if(m.type==='ready'){
      if(ready){latest=0;pending.clear();future.length=0;clear()}
      ranked=m.ranked===true;discardTimes();hostVersion=m.version||'';ready=true;
      tag.textContent=mode==='audio'?'日译中':mode==='ja'?'字幕翻译':'中文字幕';
      message(mode==='audio'?'本机日译中已开启 · 等待对白':'已使用视频字幕轨',2000);
      focus();refreshClock();tick();return;
    }
    if(m.type!=='cue'||(!fast&&m.partial))return;
    if(m.kind==='track'){pending.delete(m.key);translated.set(m.key,m);tick();return}
    if(!local&&m.revision!==undefined&&m.revision!==revision)return;
    if(m.amend){
      if(mode!=='audio'||video.seeking||typeof m.text!=='string'||!m.text.trim()||m.partial)return;
      const match=x=>x.key===m.key&&x.gen===m.gen&&x.end===m.end&&!x.corrected;
      const early=future.find(match);
      if(early){early.text=m.text;early.corrected=true;return}
      const item=cache.findLast(c=>match(c)&&c.epoch===timerGen);
      if(!item)return;
      item.text=m.text;item.corrected=true;
      if(reviewOpen)fillReview(reviewEntries());
      advance(video.paused||video.readyState<2);
      reader.amend('l'+timerGen+':'+m.key,m.text);
      return;
    }
    if(m.web&&m.due===undefined){
      if(video.seeking||!m.text||!Number.isFinite(m.begin)||!Number.isFinite(m.end)||m.end<video.currentTime-2||
         m.end>video.currentTime+5.5||m.end<m.begin||m.partial)return;
      const due=Number.isFinite(m.onset)?Math.max(m.begin,Math.min(m.end,m.onset)):m.begin;
      webLead=Math.max(0,m.end-video.currentTime);
      if(due>video.currentTime+.035||video.paused){
        if(future.length<24&&!future.some(q=>q.key===m.key)){
          future.push({...m,due});future.sort((a,b)=>a.due-b.due);
        }
        return;
      }
    }else if(!m.web)webLead=0;
    if(!m.partial){
      if(!m.text||!Number.isFinite(m.begin)||!Number.isFinite(m.end)||video.seeking||video.currentTime<m.begin-.5)return;
      const entry=remember(m.web?{...m,begin:m.due??m.onset??m.begin}:m);
      if(entry)Object.assign(entry,{gen:m.gen,key:m.key,epoch:timerGen,corrected:!!m.corrected});
      if(!cache.includes(entry)){
        entry.key=m.key;cache.push(entry);if(cache.length>2500)cache.shift();
      }
      highWater=Math.max(highWater,m.end);
      if(replayMode&&replayed.has(entry))return;
      if(replayMode)replayed.add(entry);
    }
    if(cached||video.seeking||m.key<latest||video.currentTime<m.begin-.5||video.currentTime-m.end>6*video.playbackRate)return;
    latest=m.key;
    if(toast.textContent.includes('等待对白'))message('',0);
    draw(m);
  }
  session={sid,close,receive};layout();
  if(!video){close();return {ok:false}};
  originalTrack();
  message('正在启动本机字幕…',0);
  modeBtn.hidden=mode!=='audio';
  function releaseLabel(tag){
    if(done||local)return;
    const link=el('[data-btn=help]');
    link.textContent=tag?'有新版':'?';
    link.style.color=tag?'#ffdb8d':'';
    link.title=tag?'随声字幕 '+tag+' · 查看更新':'本机视频和使用手册';
    link.setAttribute('aria-label',link.title);
  }
  function releaseChanged(changes,area){
    if(area==='local'&&changes.releaseHint)releaseLabel(changes.releaseHint.newValue);
  }
  if(!local&&chrome.storage.onChanged){
    chrome.storage.onChanged.addListener(releaseChanged);
    signal.addEventListener('abort',()=>chrome.storage.onChanged.removeListener(releaseChanged),{once:true});
  }
  chrome.storage.local.get(['style','fast','eco','releaseHint']).then(({style,fast:f,eco:e,releaseHint})=>{
    releaseLabel(releaseHint);
    if(done)return;
    if(style){prefs={...prefs,...style};layout()}
    fast=f===true;eco=!fast&&e!==false;
    modeBtn.textContent=eco?'低耗':fast?'抢先':'稳句';
    refreshClock(true);
  }).catch(()=>{});
  bar.addEventListener('click',ev=>{
    const action=ev.target.closest('button')?.dataset.btn;
    if(!action)return;
    ev.preventDefault();ev.stopPropagation();focus();
    if(action==='exit'){hideReview(true);return exit()}
    if(action==='review')return review();
    if(action==='mode'){
      const oldFast=fast;fast=!eco&&!fast;eco=oldFast;modeBtn.textContent=eco?'低耗':fast?'抢先':'稳句';
      message(eco?'低耗 · 保留主模型，减少额外补听':fast?'抢先 · 长句先预览，稍后补全':'稳句 · 等停顿后一次显示');
      chrome.storage.local.set({fast,eco}).catch(()=>{});
      refreshClock(true);return;
    }
    if(action==='help'){emit({type:'manual'});return}
    if(action==='info'){
      // Do not pin the toolbar after a pointer click. Keep keyboard focus.
      if(ev.detail>0)infoButton.blur();
      if(infoButton.getAttribute('aria-expanded')==='true'){message('',0);return}
      const source=mode==='audio'?(local?'本机文件听译':'网页听译'):mode==='ja'?'日文字幕翻译':'原片中文字幕';
      const mismatch=mode!=='zh'&&hostVersion&&hostVersion!==extVersion;
      const state=mode==='zh'?'无需听译':hostVersion?'服务 '+hostVersion:ready?'服务版本未知':'正在连接';
      message(source+' · 扩展 '+extVersion+' · '+state+(mismatch?' · 版本不一致，请重新加载扩展':'')+' · 已显示 '+painted+' 条'+speedInfo(),2000,true);return;
    }
    if(action==='resetPos'){prefs.x=50;prefs.y=13}
    else if(action==='up'||action==='down')prefs.y=Math.min(94,Math.max(3,prefs.y+(action==='up'?4:-4)));
    else prefs.scale=Math.max(.65,Math.min(2,prefs.scale+(action==='big'?.1:-.1)));
    layout();chrome.storage.local.set({style:prefs}).catch(()=>{});
  },{signal});
  // Export only on a viewer's click. A neutral filename avoids leaking page titles.
  el('.save').addEventListener('click',event=>{
    if(!event.isTrusted||!reviewOpen||!recent.length)return;
    const time=ms=>[Math.floor(ms/3600000),Math.floor(ms/60000)%60,Math.floor(ms/1000)%60]
      .map(n=>String(n).padStart(2,'0')).join(':')+','+String(ms%1000).padStart(3,'0');
    const rows=recent.filter(c=>Number.isFinite(c.begin)&&Number.isFinite(c.end)&&c.text.trim())
      .sort((a,b)=>a.begin-b.begin);
    const blocks=rows.map((c,i)=>{
      const begin=Math.max(0,Math.round(c.begin*1000));
      const end=Math.max(begin+1,Math.round(c.end*1000));
      return [String(i+1),time(begin)+' --> '+time(end),c.text.trim().replace(/\r?\n\s*/g,'\r\n')].join('\r\n');
    });
    if(!blocks.length)return;
    const url=URL.createObjectURL(new Blob(['\uFEFF',blocks.join('\r\n\r\n'),'\r\n'],{type:'text/plain;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download='Subtitles.zh-CN.srt';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  },{signal});
  back.addEventListener('click',()=>hideReview(true),{signal});
  panel.addEventListener('click',e=>e.stopPropagation(),{signal});
  panel.addEventListener('pointerdown',e=>e.stopPropagation(),{signal});
  document.addEventListener('keydown',e=>{
    if(reviewOpen&&e.key==='Escape'){e.preventDefault();e.stopPropagation();hideReview(true)}
  },{capture:true,signal});
  bar.addEventListener('pointerdown' ,e=>e.stopPropagation(),{signal});
  document.addEventListener('pointermove',e=>{
    const r=area.getBoundingClientRect();
    if(e.clientX>r.left+r.width*.48&&e.clientY<r.top+r.height*.3)focus();
  },{signal,passive:true});
  for(const event of ['resize','scroll','fullscreenchange'])window.addEventListener(event,layout,{capture:true,signal});
  // Background tabs can be throttled for minutes. Do not spend the remaining
  // reading time during the first frame after returning to the player.
  document.addEventListener('visibilitychange',()=>{lastRead=clock()},{signal});
  bindVideo();
  window.addEventListener('pagehide',()=>exit('pagehide'),{signal});
  monitor=setInterval(tick,100);
  refreshClock();focus();
  return {ok:true,mode,fast,eco};
}
if(local){
  globalThis.captionOverlay={start:setup,receive(m){if(session?.sid===m.sid)session.receive(m)}};
  return;
}
chrome.runtime.onMessage.addListener((m,from,reply)=>{
  if(m.to!=='overlay'||from.id!==chrome.runtime.id)return;
  if(m.type==='start'){reply(setup(m.sid));return;}
  if(session&&m.sid===session.sid){session.receive(m);reply(true);}
});
})();
