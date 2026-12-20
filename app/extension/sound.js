'use strict';
let audio, play, processContext, node, sid;
const emit = data => chrome.runtime.sendMessage({to:'worker', sid, ...data}).catch(stop);
function stop() {
  sid = null;
  if (node) node.port.onmessage = null;
  audio?.getTracks().forEach(t => t.stop());
  play?.close().catch(()=>{});
  processContext?.close().catch(()=>{});
  audio = play = processContext = node = null;
}
async function open(msg) {
  stop();
  sid=msg.sid;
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
    processContext=new AudioContext({sampleRate:16000,latencyHint:'interactive'});
    await processContext.audioWorklet.addModule('frames.js');
    node=new AudioWorkletNode(processContext,'caption-frames',{channelCount:1,channelCountMode:'explicit',numberOfOutputs:1,outputChannelCount:[1]});
    node.port.onmessage=({data})=>{
      if (sid) emit({type:'pcm',pcm:btoa(String.fromCharCode(...new Uint8Array(data.buf))),audible:data.audible});
    };
    node.onprocessorerror=()=>emit({type:'ended'});
    processContext.createMediaStreamSource(audio).connect(node).connect(processContext.destination);
    await processContext.resume();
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
    if(!msg.enabled)node.port.postMessage('reset');
    (msg.enabled?processContext.resume():processContext.suspend())
      .then(()=>reply({ok:true}),()=>reply({ok:false}));
    return true;
  }
  if(msg.type==='resume'&&msg.sid===sid){
    if(!audio?.active){reply({ok:false});return;}
    Promise.all([play.resume(),processContext.resume()]).then(()=>reply({ok:true}),()=>reply({ok:false}));
    return true;
  }
  if(msg.type==='stop'){stop();reply({ok:true});}
});
