'use strict';
let audio, play, processContext, node, sid;
let revision, nap;
let enabled=false,frames=0,repair=null,epoch=0;
const emit = data => chrome.runtime.sendMessage({to:'worker', sid, ...data}).catch(stop);
function stop() {
  clearTimeout(nap);revision=undefined;
  sid = null; enabled=false;epoch++;repair=null;
  if (node) node.port.onmessage = null;
  audio?.getTracks().forEach(t => t.stop());
  play?.close().catch(()=>{});
  processContext?.close().catch(()=>{});
  audio = play = processContext = node = null;
}
async function attach(key,stamp,expired=()=>false){
  const ctx=new AudioContext({sampleRate:16000,latencyHint:'interactive'});
  const stale=()=>expired()||sid!==key||stamp!==epoch||!enabled||!audio?.active;
  try{
    await ctx.audioWorklet.addModule('frames.js');
    if(stale())return false;
    const next=new AudioWorkletNode(ctx,'caption-frames',{channelCount:1,channelCountMode:'explicit',numberOfOutputs:1,outputChannelCount:[1]});
    next.port.onmessage=({data})=>{
      if(next!==node||!enabled||key!==sid)return;
      frames++;
      emit({type:'pcm',revision,pcm:btoa(String.fromCharCode(...new Uint8Array(data.buf))),audible:data.audible});
    };
    next.onprocessorerror=()=>{if(next===node)emit({type:'ended'})};
    ctx.createMediaStreamSource(audio).connect(next).connect(ctx.destination);
    await ctx.resume();
    if(stale())return false;
    const old=processContext;
    if(node)node.port.onmessage=null;
    processContext=ctx;node=next;
    old?.close().catch(()=>{});
    return true;
  }finally{if(ctx!==processContext)ctx.close().catch(()=>{})}
}
const delay=ms=>new Promise(ok=>setTimeout(ok,ms));
// A running AudioContext can have a silent, stalled worklet. PCM includes
// digital silence. Verify actual delivery before acknowledging a recovery.
async function recover(key,stamp){
  const stale=()=>sid!==key||epoch!==stamp||!enabled;
  if(stale())return {ok:true,skipped:true};
  if(!audio?.active)return {ok:false};
  const before=frames;
  await Promise.race([Promise.all([play.resume(),processContext.resume()]).catch(()=>{}),delay(240)]);
  await delay(320);
  if(stale())return {ok:true,skipped:true};
  if(before!==frames)return {ok:true};
  // Keep the original tab capture and audible context. Only replace the
  // analyzer, once. A stale completion cannot replace a later session.
  let expired=false;
  const rebuilt=await Promise.race([attach(key,stamp,()=>expired).catch(()=>false),delay(1500).then(()=>{expired=true;return false})]);
  if(rebuilt)await delay(510);
  if(stale())return {ok:true,skipped:true};
  return {ok:frames!==before,rebuilt};
}
async function open(msg) {
  stop();
  sid=msg.sid;enabled=true;
  try {
    audio = await navigator.mediaDevices.getUserMedia({
      audio: {mandatory:{chromeMediaSource:'tab',chromeMediaSourceId:msg.id}},
      video:false
    });
    // The capture API suppresses ordinary playback. Restore the original stream
    // via its own context; the mono analysis graph has no audible output.
    play=new AudioContext({latencyHint:'interactive'});
    play.createMediaStreamSource(audio).connect(play.destination);
    await play.resume();
    if(!await attach(sid,epoch))throw Error('analysis');
    audio.getAudioTracks()[0].onended=()=>{if(sid)emit({type:'ended'})};
    return {ok:play.state==='running' && processContext.state==='running'};
  } catch(e) {
    stop();
    return {ok:false,error:String(e.name||'AudioError')};
  }
}
chrome.runtime.onMessage.addListener((msg,from,reply)=>{
  if(msg.to!=='sound')return;
  if(msg.type==='open'){open(msg).then(reply);return true;}
  if(msg.type==='analysis'&&msg.sid===sid&&processContext){
    clearTimeout(nap);
    if(revision!==msg.revision){revision=msg.revision;epoch++;repair=null;node.port.postMessage('reset')}
    if(enabled!==!!msg.enabled){enabled=!!msg.enabled;epoch++;repair=null;}
    if(!enabled){
      node.port.postMessage('reset');
      // A seek can fire pause/play in the same tick. Gate the packets
      // immediately and suspend only after a stable pause or cache hit.
      const ctx=processContext;
      nap=setTimeout(()=>{if(!enabled&&ctx===processContext)ctx.suspend().catch(()=>{})},650);
      reply({ok:true});return;
    }
    node.port.postMessage('reset');
    processContext.resume().then(()=>reply({ok:true}),()=>reply({ok:false}));
    return true;
  }
  if(msg.type==='resume'&&msg.sid===sid){
    if(!repair){
      const pending=recover(sid,epoch).catch(()=>({ok:false}));
      repair=pending;
      pending.finally(()=>{if(repair===pending)repair=null});
    }
    repair.then(reply);
    return true;
  }
  if(msg.type==='stop'){stop();reply({ok:true});}
});
