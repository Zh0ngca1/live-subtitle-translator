"""One streaming recognizer and a bounded, ordered translation stage per browser session."""
import base64, pathlib, queue, re, threading, time, unicodedata
from collections import deque
from translator import LocalTranslator
import numpy as np
from core_asr import CoreASR
from budget import Budget
import inside
from listening import filler
from background import Background
from revisit import muffled
from revisit import clean_result, eligible, alternate, prefer, preview_safe

def voice_session():
    import onnxruntime as ort
    path=pathlib.Path(__file__).resolve().parent/'lib/faster_whisper/assets/silero_vad_v6.onnx'
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=opts.inter_op_num_threads=1
    opts.enable_cpu_mem_arena=False
    opts.log_severity_level=4
    opts.add_session_config_entry('session.intra_op.allow_spinning','0')
    return ort.InferenceSession(str(path),sess_options=opts,providers=['CPUExecutionProvider'])

class Segmenter:
    """32 ms frames. Pause-based segmentation plus one preview for longer speech."""
    def __init__(self):
        self._vad=None
        self._input=np.empty((1,576),np.float32)
        self.eco=False
        self.zero_frames=0
        from locator import Locator
        self.locator=Locator()
        self.japanese=False
        self.seq=0
        self.rejected=0
        self.soft=0
        self.fast=False
        self.reset()

    def reset(self):
        self.h=np.zeros((1,1,128),np.float32)
        self.c=self.h.copy()
        self.context=np.zeros(64,np.float32)
        if self.japanese:
            from jp_asr import History
            self.history=History()
        self.locator.reset()
        self.level=0.
        self.pre=deque(maxlen=25)
        self.probs=deque(maxlen=9)
        self.frame_no=0
        self.zero_frames=0
        self.supplement=True
        self.background=Background()
        self.filter_allowed=True
        self.prev_prob=0.
        self.filtered=0
        self.weak_slots=deque()
        self.bridged=0
        self.rescues=0
        self.dips=0
        self.last_dip=-400
        self.weak_frames=0
        self.extra=True
        self.speech=[]
        self.silent=0
        self.voiced=0
        self.peak=0
        self.preview=False
        self.candidate=None
        self.cool_until=0
        self.attempts=0

    @property
    def vad(self):
        if self._vad is None:self._vad=voice_session()
        return self._vad
    @vad.setter
    def vad(self,value):self._vad=value

    def feed(self,frame,end,rate):
        # Skip digital silence only. Keep the entire release and lead-in,
        # the timeline and the previous speech history. Never use an RMS
        # threshold here, so even a one-LSB breath wakes the detector.
        if self.eco and not frame.any() and not self.speech and not self.candidate and not self.background.active:
            self.zero_frames+=1
            if self.zero_frames>35 and self.prev_prob<.08:
                self.frame_no+=1
                if self.zero_frames==36:
                    self.h.fill(0);self.c.fill(0);self.context=np.zeros(64,np.float32)
                    self.prev_prob=0.;self.level=0.;self.weak_frames=0;self.probs.clear()
                if self.japanese:self.history.push(frame,0.)
                self.pre.append(frame)
                return
        else:self.zero_frames=0
        # Track a decaying peak on the VAD branch. A loud transient immediately
        # removes gain. The unmodified waveform goes to the utterance buffer,
        # so consonants and pauses retain their original relative level.
        self.level=max(self.level*.91,float(np.max(np.abs(frame))))
        probe=self.background.probe(frame,self.prev_prob,self.filter_allowed)
        self.filtered=self.background.frames
        if 0<self.level<.025:
            probe=frame*min(20.,.025/self.level)
        self._input[0,:64]=self.context
        self._input[0,64:]=probe
        out,self.h,self.c=self.vad.run(None,dict(input=self._input,h=self.h,c=self.c))
        self.context=probe[-64:]
        p=self.prev_prob=float(out.reshape(-1)[0])
        if self.candidate is not None and p>=.20:
            self.cool_until=self.seq+6
            self.candidate['cancelled']=True
            self.candidate['confirmed'].set()
            self.candidate=None
        self.frame_no+=1
        if self.japanese:
            p=self.locator.locate(self,frame,p)
            self.history.push(frame,p)
        if not self.speech:
            self.probs.append(p)
            # Accept a sustained low-probability onset, never a single weak spike.
            self.weak_frames=self.weak_frames+1 if p>=.16 else 0
            # In a breathy onset, a single weak frame can interrupt several
            # consonants. Look for a cluster, never open on an isolated spike.
            cluster=(self.supplement and .14<=p<.36 and len(self.probs)>=6 and
                     sum(t>=.21 for t in self.probs)>=3 and sum(t>=.14 for t in self.probs)>=5)
            if p<.36 and self.weak_frames<4 and not cluster:
                self.pre.append(frame)
                if self.japanese:
                    lost=self.history.recover(self,end,rate)
                    if lost is None and not self.eco and 30<=self.frame_no-self.history.edge<81:
                        from weak_gap import weak_burst
                        lost=weak_burst(self.history,self,end,rate)
                    if lost is None and 84<=self.frame_no-self.history.edge<=136:
                        from weak_gap import find
                        lost=find(self.history,self,end,rate)
                    if lost is not None:
                        self.rescues+=1
                        yield lost
                return
            self.weak_frames=0
            self.seq+=1
            wider=(p<.36 or cluster or self.frame_no==self.last_dip+1)
            self.speech=list(self.pre)[-25 if self.frame_no==self.last_dip+1 else -14 if wider else -9:]
            self.support=sum(z>=.14 for z in list(self.probs)[:-1]) if wider else 0
            self.hits=sum(z>=.21 for z in list(self.probs)[:-1]) if wider else 0
            self.weak_peak=max(self.probs) if wider else 0.
            self.probs.clear()
            self.vfloor=[]
            self.energy=0.
            self.merged=False
            self.pre.clear()
            self.silent=self.voiced=0
            self.peak=0
            self.preview=False
            self.attempts=0
            self.onset_at=max(0,end-.064*rate)
            self.begin=max(0,end-(len(self.speech)+1)*.032*rate)
        self.speech.append(frame)
        self.support+=int(p>=.14)
        self.hits+=int(p>=.21)
        if not self.merged and self.silent>=9 and p>=.23:
            self.merged=True;self.bridged+=1
        self.silent=self.silent+1 if p<.20 else 0
        self.voiced+=int(p>=.23)
        self.peak=max(self.peak,p)
        n=len(self.speech)
        # Stable mode tolerates a short breath. If a sentence runs on, split
        # at a natural pause near 4 s or cap the segment length to bound latency.
        # A long high-confidence run may contain two turns. End at an
        # acoustic valley only after a sustained fall in both energy and VAD.
        energy=float(np.dot(frame,frame))
        self.energy=max(energy,self.energy*.965)
        self.vfloor.append((p,energy/max(1e-10,self.energy)))
        valley=self.vfloor[-30:-22]
        trough=(n>=88 and self.peak>=.93 and self.voiced>=40 and p>=.85
                and sum(z[0]>.80 for z in self.vfloor[-22:])>=21 and min(x[0] for x in valley)>=.18
                and sum(z<.78 and y<.45 for z,y in valley)>=5 and not self.candidate
                and not self.preview and self.supplement and self.vfloor[-22][1]>.40)
        trough=trough and self.frame_no-self.last_dip>=92
        if trough:
            self.dips+=1;self.last_dip=self.frame_no
        force=trough or n>=(147 if self.fast else 162)
        required=(6 if n>=37 else 8) if self.fast else (7 if n>=118 else 9 if n>=37 else 10)
        # Spend extra endpoint time only on material the old gate would
        # discard. Coalesce adjacent weak islands instead of decoding each one.
        weak=max(self.peak,self.weak_peak)<.57
        evidence=self.support>=5 and self.hits>=3 and max(self.peak,self.weak_peak)>=.235
        if weak and self.supplement and evidence and (self.voiced<8 or self.peak<.29):
            required=max(required,20 if self.hits>=5 else 15)
        if self.background.active:
            # A music bed often breaks a word up. Permit a short internal
            # interruption, and avoid speculative or redundant weak passes.
            required=max(required,10 if n<50 else 7)
        complete=self.silent>=required or force
        # Only preview mode may spend CPU on an unconfirmed sentence end.
        soft=self.peak<.57
        eligible=n>=12 and ((not soft and self.voiced>=4) or (soft and self.peak>=.29 and self.voiced>=8))
        rescued=False
        if complete and weak and not eligible and not self.background.active and self.supplement and evidence and n>=18:
            while self.weak_slots and self.frame_no-self.weak_slots[0]>=1875:self.weak_slots.popleft()
            if len(self.weak_slots)<5 and (not self.weak_slots or self.frame_no-self.weak_slots[-1]>=106):
                rescued=eligible=True
        ahead=(not self.japanese and self.fast and self.extra and not self.background.active and self.candidate is None and self.seq>self.cool_until and self.silent==4 and not force and eligible and self.attempts<1 and not soft)
        preview=(not self.japanese and self.fast and self.extra and not self.background.active and not complete and not self.preview and self.seq>self.cool_until and n>=91 and self.silent==0)
        if complete and not eligible:
            self.rejected+=1
            if self.japanese and self.supplement and self.filter_allowed and weak:
                lost=self.history.faint(self,end,rate)
                if lost is not None:
                    self.rescues+=1
                    yield lost
        finished=complete
        if complete and self.candidate:
            with self.candidate['gate']:
                self.candidate['confirmed'].set()
                complete=self.candidate.get('expired',False)
            self.candidate=None
        if (complete or ahead or preview) and eligible:
            # A confirmed restart contributes only a small safety margin to
            # the first turn. Replay all of the new onset into the second.
            a=np.concatenate(self.speech[:-18] if trough and not self.japanese else self.speech)
            peak=float(np.max(np.abs(a)))
            # Only lift very faint utterances with sustained speech evidence.
            faint=peak<.02 and peak>=.00045 and self.voiced>=8 and self.peak>=.57
            # Very short tonal hums can look like breathy syllables to VAD.
            # Only check fallback segments, never reject ordinary speech here.
            hum=rescued and muffled(a,limit=.00035)
            if hum:self.rejected+=1
            if not hum and (faint or peak>.002):
                if peak<.1:a=a*min(64. if faint else 5.,.14/peak)
                if soft:self.soft+=1
                if rescued:
                    self.weak_slots.append(self.frame_no)
                    self.rescues+=1
                job=dict(kind='asr',data=a,begin=self.begin,onset_at=self.onset_at,end=max(self.begin,end-.032*(20 if trough else self.silent)*rate),
                         key=self.seq,partial=preview,confidence=self.peak,voice=self.voiced,
                         rescue=rescued,masked=self.background.active,isolated=self.locator.active)
                if self.japanese:
                    if len(a)>=48000:
                        job['first_voice']=sum(v>=.23 for v,_ in self.vfloor[:32])
                    if self.filter_allowed:self.history.attach(job,self.frame_no,rate,20 if trough else self.silent)
                    else:self.history.edge=self.frame_no-self.silent
                    if self.filter_allowed and not job['partial']:
                        from turn_repair import attach
                        attach(job,self.history.activity,20 if trough else self.silent)
                        inside.attach(job,self.history.long_activity,20 if trough else self.silent)
                if ahead:
                    self.attempts+=1
                    job['confirmed']=threading.Event()
                    job['gate']=threading.Lock()
                    job['cancelled']=False
                    self.candidate=job
                    job['data']=np.pad(a,(0,(required-self.silent)*512))
                yield job
            if preview:self.preview=True
        if finished:
            self.locator.active=False
            self.pre.extend(self.speech[-(25 if trough else 5 if force else 2):])
            self.speech=[]


def normalized(txt):return re.sub(r'[^ぁ-ヿ一-鿿0-9a-zA-Z]','',unicodedata.normalize('NFKC',txt))

class Engine:
    def __init__(self,send):
        from domain import Window
        self.future=Window()
        self.send=send
        self.generation=0
        self.tasks=queue.Queue(maxsize=6)
        # Exactly one ordered translation worker. Allow one decoded turn to
        # wait, so audio cannot grow into an unbounded second backlog.
        self.decoded=queue.Queue(maxsize=1)
        self.mt_busy=threading.Event()
        self.delivery=None
        self.heat_key=None
        self.seg=Segmenter()
        self.budget=Budget()
        self.translator=LocalTranslator()
        self.audio=True
        self.model=None
        self.pending_topic=None
        self.ear=None
        self.calls=inside.Calls()
        self.domain=inside.Domain()
        self.stopping=False
        self.dropped=0
        self.counters=dict(overlap=0,speech=0,cancelled=0,skipped=0,fail=0,shared=0,done=0,quiet=0,second_pass=0,recovered=0,no_translation=0,uncertain=0,replaced=0,retry_deferred=0,retry_error=0,preview_held=0,limited_blocks=0,nonverbal=0)
        from alternatives import Alternatives
        self.alternatives=Alternatives()
        self.last_eval=0
        self.last_final=None

    def load(self):
        if self.model:return
        try:
            from jp_asr import Japanese,History
            from second_listen import Limit
            self.retry_limit=Limit()
            from spoken_context import Echo
            self.echo=Echo()
            self.seg.vad  # Load VAD only for audio, never for embedded subtitles.
            self.model=Japanese()
            self.seg.history=History()
            self.seg.japanese=True
            self.counters.update(japanese=1,music_recheck=0,gap_checks=0,acoustic_context=0)
        except Exception:
            self.model=CoreASR(threads=2)
            self.counters['japanese']=0

        if self.seg.japanese:
            try:
                from acoustic_head import Selector
                self.ear=Selector()
                self.model.capture=True
                self.counters.update(sound_ready=1,sound_edits=0,sound_errors=0)
            except Exception:
                self.counters['sound_ready']=0
            self.counters.update(merged_onsets=0,isolated_units=0,inside_pass=0,inside_keep=0,call_keep=0,inside_split=0)
    def recognize(self,data,retry=False,soft=False):
        if retry:data=np.pad(data,(2048,3072))
        return clean_result(*self.model.decode(data,soft=soft),data,soft)

    def transcribe(self,job,stamp,wait):
        if self.seg.japanese:return self.japanese(job,stamp,wait)
        data=job['data']
        soft=job['confidence']<.57
        raw,score,quiet=self.model.decode(data,soft=soft)
        ja=clean_result(raw,score,quiet,data,soft)
        if ja and filler(ja):
            self.counters['nonverbal']+=1
            return ''
        if job.get('masked') and (score<-.94 or quiet>.48 or len(normalized(ja))>max(7,int(data.size/1350))):
            return ''
        if job.get('rescue'):
            # Very weak candidates must decode confidently, without hallucinated
            # long sentences, and cannot trigger preview/re-decode.
            if score<-.73 or quiet>.23 or len(normalized(ja))>min(15,3+int(len(data)/1600)):return ''
        if job['voice']<8 and len(normalized(ja))>9:return ''
        if job['partial']:
            if not preview_safe(ja,score,quiet) or not self.budget.spare():
                self.counters['preview_held']+=1
                return ''
            return ja
        if job.get('cancelled') or 'confirmed' in job or job.get('masked'):return ja
        self.budget.finals+=1
        if (self.stopping or job['gen']!=self.generation or not eligible(job,ja,score,quiet)):return ja
        self.counters['uncertain']+=1
        if self.mt_busy.is_set() or not self.decoded.empty() or wait>.07 or time.monotonic()-stamp>.51 or not self.tasks.empty() or not self.budget.allow_retry():
            self.counters['retry_deferred']+=1
            return ja
        # Never retry a preview, an unconfirmed cut, or an obsolete turn.
        if self.stopping or job['gen']!=self.generation or not self.tasks.empty():return ja
        self.budget.spend()
        self.counters['second_pass']+=1
        try:
            newdata=alternate(data,ja)
            raw2,p2,q2=self.model.decode(newdata,soft=soft)
            new=clean_result(raw2,p2,q2,newdata,soft)
            if prefer(ja,score,new,p2,q2):
                self.counters['replaced' if ja else 'recovered']+=1
                return new
        except Exception:
            self.counters['retry_error']+=1
        return ja

    def japanese(self,job,stamp,wait):
        from jp_asr import clean
        x=job['data']
        carried,self.pending_topic=self.pending_topic,None
        key=(job['gen'],job.get('boundary'))
        prev=getattr(self,'tail',None)
        prior=prev[1] if prev and prev[0]==key else ''
        cut=job.get('cut',0)
        self.counters['acoustic_context']+=bool(cut)
        self.counters['gap_checks']+=bool(job.get('gap'))
        if job.get('weak_turn'):
            heat,pressure=self.budget.sample()
            if (heat or pressure not in (1,2) or self.budget.load>.69 or wait>.055
                or self.stopping or job['gen']!=self.generation or self.mt_busy.is_set()
                or not self.tasks.empty() or not self.decoded.empty()
                or not self.retry_limit.take(len(x),time.monotonic(),optional=bool(job.get('lead')))):
                self.counters['weak_deferred']=self.counters.get('weak_deferred',0)+1
                return ''
            self.counters['weak_probe']=self.counters.get('weak_probe',0)+1
        text,p,q=self.model.decode(x,cut=cut,previous=prior)
        if cut and prior and text and getattr(self.model,'last_words',None) and not job.get('rescue') and not job.get('partial'):
            from recover import discard_echo
            if discard_echo(self.model.last_words,cut,prior):
                self.model.last_words=self.model.last_words[1:]
                text=text[1:]
                self.model.frameset=None
                job['echo_trimmed']=True
        if job.get('lead'):
            from domain import evidence
            evidence(job,self.model,text,prior)
        ja=clean(text,p,job)
        self.budget.finals+=1
        if self.ear and self.model.frameset is not None:
            try:
                if self.domain.live(job):job["domain_live"]=True
                ans=self.ear.select(self.model,self.model.frameset,job,text,p,prior)
                if not ja and ans and ans[1]=='reply' and not job.get('masked'):
                    from inside import _evidence
                    # Raw lexical output and an independently detected *same*
                    # intent are both necessary for a two-kana weak reply.
                    if _evidence(text) in job.get('sound_hits',()) and p>=-.19:
                        ja=text
                        job['reply_restored']=True
                if (not ja and job.get('sound_hits') and not self.stopping and job['gen']==self.generation
                        and wait<.026 and self.tasks.empty() and self.decoded.empty() and not self.mt_busy.is_set()
                        and self.budget.load<.56 and self.budget.sample() in ((0,1),(0,2))):
                    from recover import rejoin
                    revived=rejoin(self.model,self.model.frameset,job,text,prior,job['sound_hits'])
                    if revived:
                        ja=revived
                        job['reply_restored']=True
                if ans and ja==text and ans[0]!=text and not job.get('weak_turn') and not job.get('gap'):
                    ja,reason=ans
                    job['acoustic_choice']=reason
                    self.counters['sound_edits']+=1
            except Exception:
                self.counters['sound_errors']+=1
            finally:
                self.model.frameset=None
        if job.get('reply_restored'):
            self.counters['reply_restored']=self.counters.get('reply_restored',0)+1
            return ja
        if job.get('uncovered'):
            from weak_gap import acceptable, rescue_reply
            if not ja:ja=rescue_reply(text,p,job)
            if not acceptable(ja,p):ja=''
            if ja and p>=-.17 and job['voice']>=7:job['response_clear']=True
            if ja:self.counters['island_kept']=self.counters.get('island_kept',0)+1
            return ja
        if job.get('weak_turn'):
            # Only a strong short lexical result can open this otherwise rejected gate.
            if p<-.32 or not re.search(r'(?:待って|やめて|ないで|ください|助けて|お願い|てくれ|止めて|離して|駄目|だめ|ダメ|無理|苦しい|痛い|いけない|好き|やめろ|ほしい|嫌だ|しない|しよう|したい|ごめん|ありがとう|いいの|大丈夫|ですか|ますか|だろう|しなさい|気持ちいい|じゃない|できない|言うな|出すな|もういい|いった|かった)[ねよぞなわのっ]*$',ja):
                ja=''
            # Short, strongly identified past forms can be below the
            # rescue length threshold. Keep only a complete finite verb.
            if not ja and p>=-.17 and job['voice']>=7 and job['confidence']>=.32 and re.fullmatch('[一-鿿]た',text):
                ja=clean(text,p,dict(job,rescue=False))
            if not ja and self.echo.accept(job,text,p):
                ja=clean(text,p,dict(job,rescue=False))
                if ja:self.counters['echo_kept']=self.counters.get('echo_kept',0)+1
            if not ja and job.get('lead'):
                from domain import echo
                ja=echo(self,job,text,p,stamp,wait)
            if ja:self.counters['weak_kept']=self.counters.get('weak_kept',0)+1
        probe=getattr(self.model,'probe',None)
        if probe:self.model.probe=None
        if ja==text and not self.stopping and job['gen']==self.generation and wait<.055 and self.tasks.empty():
            ja=self.alternatives.choose(job,ja,p,prior,probe)
            if job.get('lexical_probe'):
                self.counters['term_probes']=self.counters.get('term_probes',0)+1
            if job.get('lexical_kept'):
                self.counters['term_adopted']=self.counters.get('term_adopted',0)+1
        from second_listen import listen
        words=getattr(self.model,'last_words',())
        ja=listen(self,job,stamp,wait,ja,text,p,prior)
        if job.get('lead') and ja:
            from domain import extend
            try:ja=extend(self,job,ja,text,wait)
            except Exception:self.counters['tail_errors']=self.counters.get('tail_errors',0)+1
        if ja==text and ja and not job.get('rescue'):
            from jp_asr import punctuate
            segmented=inside.punctuate(ja,words,job)
            if segmented!=ja:
                self.counters['inside_split']+=1
                job['pause_choice']=True
            else:segmented=punctuate(ja,words,x)
            if segmented!=ja:
                self.counters['pauses']=self.counters.get('pauses',0)+1
                ja=segmented
        if not ja:self.counters['nonverbal']+=1
        if job['gen']==self.generation and ja and ja==text:
            self.echo.record(job,ja,p)
            self.calls.note(job,ja,p)
            self.domain.note(job,ja,p)
        if carried and job['gen']==self.generation and ja:
            from turn_repair import carry
            joined=carry(carried,job,ja)
            if joined!=ja:
                self.counters['topic_rejoined']=self.counters.get('topic_rejoined',0)+1
                job['topic_rejoined']=True
                ja=joined
        if job['gen']==self.generation:self.tail=((job['gen'],job.get('edge')),ja[-16:])
        return ja

    def reset(self,generation):
        self.future.clear()
        self.tail=None
        self.pending_topic=None
        if self.ear:self.ear.clear()
        self.calls=inside.Calls()
        self.domain=inside.Domain()
        from alternatives import Alternatives
        self.alternatives=Alternatives()
        if getattr(self.model,'predict',None) is not None:self.model.predict.cache_clear()
        from spoken_context import Echo
        self.echo=Echo()
        self.last_final=None
        self.generation=generation
        self.seg.reset()
        for stage in (self.tasks,self.decoded):
            while True:
                try:stage.get_nowait()
                except queue.Empty:break

    def add(self,job):
        job.update(gen=self.generation,submitted=time.monotonic())
        if job.get('partial') and (not self.tasks.empty() or self.mt_busy.is_set() or not self.decoded.empty() or self.last_eval>1.45):return
        if not job.get('partial'):self.last_final=(self.generation,job['key'])
        if job['kind']=='asr':self.counters['speech']+=1
        if self.tasks.full():
            try:self.tasks.get_nowait();self.dropped+=1
            except queue.Empty:pass
        self.tasks.put_nowait(job)

    def handle(self,m):
        g=m.get('gen',0)
        if m['type']=='reset':
            self.reset(g)
            self.seg.eco=bool(m.get("eco",False))
            self.seg.fast=not self.seg.eco and bool(m.get("fast",False))
            self.translator.eco=self.seg.eco
            return
        if g!=self.generation:return
        if m['type']=='track' and isinstance(m.get('text'),str):
            self.add(dict(kind='track',data=m['text'][:180],key=m['key'],partial=False,begin=m['begin'],end=m['end']))
        if m['type']!='pcm':return
        a=np.frombuffer(base64.b64decode(m['pcm'],validate=True),dtype='<i2').astype(np.float32)/32768
        rate=min(4,max(.25,float(m['rate'])))
        if len(a)>8192 or len(a)%512:return
        heat,pressure=self.budget.sample()
        self.seg.filter_allowed=(heat==0 and pressure in (1,2) and self.budget.load<1.16
                                and self.tasks.qsize()<2)
        self.seg.supplement=(heat==0 and pressure in (1,2) and self.budget.load<.96
                            and self.tasks.empty() and self.decoded.empty())
        if self.seg.fast:
            self.seg.extra=self.tasks.empty() and self.decoded.empty() and not self.mt_busy.is_set() and self.budget.spare()
            if not self.seg.extra:self.counters['limited_blocks']+=1
        # Acoustic context is optional when there is actual backpressure.
        if self.seg.japanese and not self.seg.filter_allowed:self.seg.supplement=False
        lead=m.get('lead',0.)
        advance=(m.get('web') is True and type(lead) in (int,float) and 0<lead<=5.1 and rate==1)
        if advance:self.future.feed(g,float(m['at']),a)
        elif self.future.gen is not None:self.future.clear()
        if advance:self.counters['web_blocks']=self.counters.get('web_blocks',0)+len(a)//1024
        for i in range(0,len(a),512):
            end=float(m['at'])-(len(a)-i-512)/16000*rate
            for job in self.seg.feed(a[i:i+512],end,rate):
                if advance:
                    job.update(web=True,input_edge=round(end*16000),timeline=self.future.serial)
                    job['lead']=max(0.,lead-(float(m['at'])-job['end']))
                self.add(job)
            if self.seg.japanese:
                loc=self.seg.locator
                self.counters.update(locator_frames=loc.frames,locator_hits=loc.hits,
                                     locator_starts=loc.starts,locator_errors=loc.errors)
            if (self.seg.speech and self.seg.voiced>=5 and self.seg.peak>=.57
                    and self.heat_key!=self.seg.seq):
                self.heat_key=self.seg.seq
                heat,pressure=self.budget.sample()
                if heat==0 and pressure in (1,2) and not self.mt_busy.is_set():
                    self.translator.preheat()

    def consume(self):
        self.delivery=threading.Thread(target=self._translate,name='caption-translate',daemon=True)
        self.delivery.start()
        try:self._recognize()
        finally:
            self.stopping=True
            try:self.decoded.put_nowait(None)
            except queue.Full:pass
            self.delivery.join(timeout=.8)

    def _superseded(self,job):
        last=self.last_final
        return (job['partial'] and last is not None and last[0]==job['gen']
                and isinstance(last[1],int) and last[1]>=job['key'])

    def _recognize(self):
        while not self.stopping:
            job=self.tasks.get()
            if job is None:return
            g=job['gen']
            if g!=self.generation:continue
            stamp=time.monotonic()
            wait=stamp-job['submitted']
            try:
                if job.get('cancelled'):
                    self.counters['cancelled']+=1
                    continue
                if job['kind']=='asr':
                    if wait>(.65 if job['partial'] else 3.5):
                        self.dropped+=1
                        continue
                    if self.mt_busy.is_set() or not self.decoded.empty():
                        if job['partial']:
                            self.counters['skipped']+=1
                            continue
                        heat,pressure=self.budget.sample()
                        if heat not in (0,1) or pressure not in (1,2):
                            while (self.mt_busy.is_set() or not self.decoded.empty()) and not self.stopping and g==self.generation:
                                time.sleep(.01)
                            if self.stopping or g!=self.generation:continue
                            stamp=time.monotonic()
                            wait=stamp-job['submitted']
                        else:self.counters['overlap']+=1
                    self.load()
                    ja=self.transcribe(job,stamp,wait)
                    if job.get('cancelled'):
                        self.counters['cancelled']+=1
                        continue
                    if 'confirmed' in job and not job['confirmed'].wait(.65):
                        # A stall may outlast the speculative result. The segmenter
                        # must still submit the final if audio resumes after a stall.
                        with job['gate']:
                            if not job['confirmed'].is_set():
                                job['expired']=True
                                self.counters['cancelled']+=1
                                continue
                    if job.get('cancelled'):
                        self.counters['cancelled']+=1
                        continue
                    if self._superseded(job):
                        self.counters['skipped']+=1
                        continue
                    if not ja:self.counters['quiet']+=1
                else:ja=job['data']
                if self.stopping or g!=self.generation:continue
                asr=max(0.,time.monotonic()-stamp-job.get("audio_wait",0.))
                # Keep a boundary for rejected turns, without retaining PCM.
                job.pop('data',None)
                while not self.stopping and g==self.generation:
                    try:
                        self.decoded.put((job,ja,stamp,asr),timeout=.08)
                        break
                    except queue.Full:continue
            except Exception:
                self.counters['fail']+=1
                self.send(dict(type='warning',text='本机识别失败，正在等待下一句。'))

    def _translate(self):
        from continuity import Continuity
        from domain import topic,ReadyTurn,sense_event,intimate_predicate
        upcoming=ReadyTurn(self)
        # Keep only the generation and media time of the last clear cue.
        scene=None
        context=Continuity()
        from continuity import SenseMemory,neutral_title,register
        senses=SenseMemory()
        last_route=None
        covered=None
        preview=None
        while not self.stopping:
            item=upcoming.get()
            if item is None:return
            self.mt_busy.set()
            try:
                job,ja,stamp,asr=item
                g=job['gen']
                if self.stopping or g!=self.generation or not ja:
                    if not job['partial']:
                        preview=None
                        if not ja and g==self.generation:context.silence(job)
                        else:context.clear()
                    continue
                if self._superseded(job):
                    self.counters['skipped']+=1
                    continue
                last,covered=covered,None
                if (last and (g,job['key'],job.get('timeline'))==last[:3]
                    and job['kind']=='asr' and job['begin']-last[3]<=.35
                    and job['end']-last[3]<=1.35 and ja==last[4] and len(ja)>=3):
                    continue
                after_asr=time.monotonic()
                wait=max(0.,after_asr-job['submitted']-asr-job.get('planning',0)-job.get('audio_wait',0))
                from domain import bind
                job,ja=bind(self,upcoming,job,ja)
                route=(g,job.get('timeline'),bool(job.get('web')),job['kind'])
                if route!=last_route:
                    context.clear()
                    senses.clear()
                    scene=None
                    last_route=route
                prior=context.history(job,ja)
                sense=topic(ja) if job['kind']=='asr' else 0
                active=bool(scene and scene[0]==g and 0<=job['end']-scene[1]<=10
                            and job['kind']=='asr' and not job.get('weak_turn') and sense>=0)
                if not job['partial']:
                    if sense<0 or job['kind']!='asr':scene=None
                    elif sense and not any(job.get(k) for k in ('weak_turn','rescue','gap')):
                        scene=(g,job['end'])
                if job.get('suffix_part') and upcoming.pending is not upcoming._none:
                    following=upcoming.pending[0]
                    piece=ja+job['suffix_part']
                    previous=prior[0] if prior else ''
                    exact=sense_event(piece,previous,prior[2] if prior and len(prior)>2 else '',active) or intimate_predicate(piece,previous,active)
                    if exact and g==self.generation and following['gen']==g:
                        upcoming.pending=upcoming._none
                        job=dict(job,end=following['end'],key=following['key'])
                        ja=piece
                        self.counters['negative_rejoined']=self.counters.get('negative_rejoined',0)+1
                if job.get('topic_part') and not active:
                    previous=prior[0] if prior else ''
                    if topic(previous)>=0 and topic(ja)>=0 and sense_event(ja,previous,active=True):
                        active=True
                        self.counters['next_topic']=self.counters.get('next_topic',0)+1
                special=None
                if job['kind']=='asr' and not job['partial']:
                    from domain import resolve
                    from continuity import families,counter,literal,_GO_FORMS,short_default
                    prior_ja=prior[0] if prior else ''
                    later=job.get('next_ja','')
                    detail=senses.infer(job,ja,prior_ja,later)
                    if job.get('travel_context'):
                        special=self.translator.translate(ja,(),12)
                    else:
                        special=detail or resolve(self,job,ja,prior) or short_default(ja,prior_ja,later)
                    if not special and job.get('sense_term'):
                        term=job['sense_term']
                        special=self.translator.translate(ja,((term,_GO_FORMS[term]),),12)
                        self.counters['embedded_sense']=self.counters.get('embedded_sense',0)+1
                    if detail:self.counters['context_frame']=self.counters.get('context_frame',0)+1
                if special:
                    zh=special
                elif preview and preview[:3]==(g,job['key'],ja):
                    zh=preview[3]
                    self.counters['shared']+=1
                elif job.get('confirmed_method') and '。' in ja:
                    method,body=ja.split('。',1)
                    spoken=inside.conditional(method)
                    part=self.translator.run(body,prior,speech=True)
                    zh=(spoken or '')+(part or '')
                elif active:zh=self.translator.run(ja,prior,speech=True,scene=True)
                else:zh=self.translator.run(ja,prior,speech=job["kind"]=="asr")
                if self.stopping or g!=self.generation:continue
                if zh and job['kind']=='asr':
                    # Collapse adjacent repeated nouns, never repeated verbs or denials.
                    from domain import unique_term
                    zh=register(ja,neutral_title(ja,unique_term(ja,zh)))
                    if not job.get('partial') and job.get('next_ja'):
                        indices=families(ja,zh)
                        if indices and counter(indices,job['next_ja']):
                            zh=literal(self,ja,indices,job['next_ja'],zh) or zh
                if not zh:
                    if not job['partial']:
                        context.clear()
                        preview=None
                    self.counters['no_translation']+=1
                    continue
                if job['partial']:
                    preview=(g,job['key'],ja,zh)
                    if self._superseded(job):
                        self.counters['skipped']+=1
                        continue
                else:
                    preview=None
                    self.counters['done']+=1
                    context.commit(job,ja,prior)
                    if job.get('extended'):
                        covered=(g,job['key']+1,job.get('timeline'),job['end'],job['extended'])
                finish=time.monotonic()
                self.last_eval=asr+finish-after_asr
                if job['kind']=='asr' and not job['partial']:self.budget.record(self.last_eval+wait)
                message=dict(type='cue',gen=g,kind=job['kind'],key=job['key'],partial=job['partial'],
                   web=bool(job.get('web')),onset=round(min(job['end'],max(job['begin'],job.get('onset_at',job['begin']))),3),
                   begin=round(job['begin'],3),end=round(job['end'],3),text=zh,
                   queue=round(wait,3),asr=round(asr,3),tr=round(finish-after_asr,3),drops=self.dropped)
                self.send(message)
                if not job.get('partial'):upcoming.review.remember(job,ja,zh,message)
            except Exception:
                senses.clear()
                upcoming.review.pending=None
                context.clear()
                preview=None
                self.counters['fail']+=1
                self.send(dict(type='warning',text='本机处理失败，正在等待下一句。请确认 Ollama 已启动。'))
            finally:self.mt_busy.clear()
