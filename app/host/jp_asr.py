"""Japanese Zipformer transducer. All state and audio are local to this session."""
from collections import deque
from pathlib import Path
import re,sys,platform
import numpy as np
import onnxruntime as ort
ROOT=Path(__file__).resolve().with_name('japanese')
def model(file):
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=opt.inter_op_num_threads=1
    # Retain the bounded per-session allocator across variable utterances
    # on Apple Silicon. Avoid rerunning the allocation path on every frame.
    opt.enable_cpu_mem_arena=sys.platform=='darwin' and platform.machine()=='arm64'
    # Variable-length encoder inputs rarely reuse a memory plan.
    # Keep the normal decoder/joiner settings and pre-packed weights.
    if file.startswith('encoder-'):opt.enable_mem_pattern=False
    opt.log_severity_level=3
    opt.add_session_config_entry('session.intra_op.allow_spinning','0')
    return ort.InferenceSession(str(ROOT/file),opt,providers=['CPUExecutionProvider'])

class History:
    """An acoustic pre-roll, indexed by audio frame, never by title or video time."""
    def __init__(self):
        self.frames=deque(maxlen=244)
        self.activity=deque(maxlen=136)
        self.long_activity=deque(maxlen=self.frames.maxlen)
        self.edge=0
        self.next_gap=0
    def push(self,frame,p):
        self.frames.append(frame)
        self.activity.append(p)
        self.long_activity.append(p)
    def attach(self,job,index,rate,pad):
        # Only frames already received are available. Keep the true pauses.
        frame0=index-len(job['data'])//512
        gap=frame0-self.edge
        left=max(0,index-len(self.frames),frame0-(78 if job.get("isolated") else 57))
        if self.edge and gap<=17:
            left=max(0,index-len(self.frames),self.edge-69)
        else:left=max(left,self.edge)
        if left<frame0:
            x=np.concatenate(list(self.frames)[left-index:])
            job['data']=x
        else:left=frame0
        job['cut']=max(0,self.edge-left)
        job['boundary']=self.edge
        # Reuse VAD from the exact audio span, including its leading padding.
        # Never read the preceding turn or require another VAD pass.
        n=index-max(self.edge,left)
        if 16<=n<=self.activity.maxlen and not job.get('rescue'):
            v=list(self.activity)[-n:]
            job['onset']=next((i for i,q in enumerate(v) if q>=.20),0)
            if not job['cut'] and 55<=n and not job.get('masked'):
                # A distant weak island can be hidden in the pre-roll.
                for k in range(10,min(52,n-20)):
                    if (sum(q>=.14 for q in v[k-5:k])>=3 and max(v[k-5:k])>=.22
                        and max(v[k:k+10])<.12 and max(v[k+10:])>=.62):
                        job['island']=k+6
                        break
        job['edge']=index-pad
        # Include newly recovered material in the actual signal interval.
        job['begin']=max(0,job['begin']-max(0,frame0-max(left,self.edge))*.032*rate)
        if not job['partial']:self.edge=index-pad
    def faint(self,seg,end,rate):
        # A short cluster can fall between the normal onset and completion
        # thresholds. Only recover within a nearby turn, never from silence.
        i=seg.frame_no
        span=i-self.edge
        if (not self.edge or not 35<=span<=78 or seg.support<5 or seg.hits<2
            or max(seg.peak,seg.weak_peak)<.215 or seg.silent<6 or i<getattr(self,'again',0)):return
        history=list(self.frames)
        offset=min(span+6,len(history))
        data=np.concatenate(history[-offset:])
        if np.max(np.abs(data))<.009:return
        self.again=i+81
        # No mutation of the main decoder's history on a speculative detection.
        return dict(kind='asr',data=data,begin=max(0,end-span*.032*rate),end=end-seg.silent*.032*rate,
                    key=seg.seq,partial=False,confidence=max(seg.peak,seg.weak_peak),voice=seg.hits,
                    rescue=True,weak_turn=True,masked=seg.background.active,cut=0,
                    boundary=self.edge,edge=i-seg.silent)
    def recover(self,seg,end,rate):
        i=seg.frame_no
        if (i-self.edge<136 or i<self.next_gap or not seg.background.active
            or not seg.supplement or not seg.filter_allowed or seg.candidate):return
        self.next_gap=i+52
        if sum(p>.055 for p in self.activity)<10:return
        data=np.concatenate(list(self.frames)[-136:])
        if np.max(np.abs(data))<.015:return
        seg.seq+=1
        job=dict(kind='asr',data=data,begin=max(0,end-136*.032*rate),end=end-.16*rate,
                 key=seg.seq,partial=False,confidence=max(self.activity),voice=sum(p>.055 for p in self.activity),
                 rescue=True,masked=True,gap=True,cut=0,boundary=self.edge,edge=i-5,
                 voicing=[int(p*100+.5)for p in list(self.activity)[:-5]])
        self.edge=i-5
        return job

def trim(pieces,cut,previous):
    if not cut or not pieces:return pieces
    limit=cut*.032
    # The first token is often emitted at frame zero, even after silence.
    # Prefer matching the actual suffix to dropping a fixed character count.
    w=''.join(p[0] for p in pieces)
    pivot=sum(t<limit-.17 for _,t,_ in pieces)
    if previous:
        # Tokens can appear several frames before a pause. An exact previous
        # string followed by a high-scoring compound is stronger evidence
        # than cutting the compound at the timestamp. Require both sides.
        k=len(previous)
        if (2<=k<=pivot<=k+2 and pivot+1<len(pieces) and k<pivot and
                w.startswith(previous) and len(w)==len(pieces) and
                re.fullmatch('[一-鿿々]{2,}|[ァ-ヺー]{2,}',w[k:pivot+1]) and
                not re.search('^[ぁぃぅぇぉぁあっんー]+$',previous) and
                limit-.55<=pieces[k][1] and pieces[pivot][1]<=limit+.24 and
                pieces[k][1]-pieces[k-1][1]>.11 and
                min(p[2] for p in pieces[k:pivot+1])>=-.40):
            return pieces[k:]
        # If a prefix repeats several already emitted tokens, prefer the
        # exact overlap even when the transducer shifted the boundary.
        for n in range(min(16,len(previous),len(w)-1),2,-1):
            if previous.endswith(w[:n]) and pieces[n-1][1]<=limit+.32:return pieces[n:]
        for n in range(min(12,len(previous)),0,-1):
            pos=w.rfind(previous[-n:],0,pivot+2)
            if pos<0:continue
            stop=pos+n
            if abs(pieces[stop-1][1]-limit)<.64 and (n>=2 or abs(stop-pivot)<=1):
                return pieces[stop:]
    if not previous and (not pivot or len(pieces)<=1 or pieces[min(pivot,len(pieces)-1)][1]>=limit-.25):
        if len(pieces)>1 and pieces[1][1]>=limit-.42:pivot=0
        elif pivot>0 and pieces[pivot-1][1]>limit-.38:pivot-=1
    # One initial subword can be aligned to the beginning of a long
    # pre-roll. Keep it when there is no evidence that it belongs to history.
    if pivot==1 and len(pieces)>1 and pieces[1][1]>limit-.16 and (pieces[1][1]>limit+.09 or
            (previous and pieces[0][1]<.12 and not previous.endswith(pieces[0][0]))):pivot=0
    if pivot==3 and len(pieces)>3 and pieces[0][1]<.12 and pieces[1][1]>limit-.55 and previous and not previous.endswith(w[:pivot]) and re.match('^(?:こんな|そんな|あんな|どんな|いつも|どうし)',w):
        pivot=0
    # The timestamp can cut through one katakana word. Keep its initial
    # moras only when a preceding turn corroborates the entire compound.
    if previous and 0<pivot<len(pieces) and re.fullmatch('[ァ-ヺー]',pieces[pivot][0]):
        left=pivot
        while left>0 and re.fullmatch('[ァ-ヺー]',pieces[left-1][0]):left-=1
        full=re.match('[ァ-ヺー]{3,}',w[left:])
        if (full and left<pivot and pieces[left][1]>=limit-.4
            and full[0] in previous and not previous.endswith(full[0])):return pieces[left:]
    if previous:
        for n in range(min(10,len(w),len(previous)),1,-1):
            if w.startswith(previous[-n:]) and n>pivot and pieces[n-1][1]<=limit+.19:
                pivot=n
                break
    if 2<=pivot<len(pieces) and previous and pieces[pivot][0] in ('が','は','を','に'):
        from domain import reclaim_subject
        if reclaim_subject(pieces,cut,previous):return pieces
    return pieces[pivot:]

_NOISE=re.compile(r'^(?:[あぁアァうぅおぉえぇんンっッはハーへフふっ・…]+|拍手|笑い声|音楽|悲鳴|歓声|心の声)$')
def clean(s,p,job):
    text=re.sub(r'[≪≫《》♪～]+','',s).strip()
    text=re.sub(r'^(?:心の声|ナレーション|笑い声|せき払い)','',text)
    if not re.search('[ぁ-んァ-ヶ一-鿿]',text) or p<-.81 or re.search(r'(.{2,10})\1{3,}',text):return ''
    if _NOISE.fullmatch(text) and not (text in ('うん','ううん','ええ','え') and not job.get('rescue') and job['voice']>=7 and p>-.28):return ''
    if len(text)==1 and (p<-.29 or text in 'よなのさわやがだをにでとてねちょい'):return ''
    if job.get('rescue') and (len(text)<3 or p<-.46 or not re.search('[ぁ-ヿ]',text)):return ''
    if len(text)>max(8,len(job['data'])//1150):return ''
    if text in ('ちょ','えっ','フフ'):return ''
    text=re.sub(r'^([なくだで])(?=\1[一-鿿])','',text)
    return text[:120]

class Japanese:
    backend='ReazonSpeech K2 v2 int8'
    def __init__(self):
        if str(ROOT/'lib') not in sys.path:sys.path.insert(0,str(ROOT/'lib'))
        import kaldi_native_fbank as kf
        self.kf=kf
        self.enc,self.dec,self.join=[model(n+'-epoch-99-avg-1.int8.onnx') for n in ('encoder','decoder','joiner')]
        self.tokens={int(t):word for word,t in (l.split('\t') for l in (ROOT/'tokens.txt').read_text(encoding='utf-8').splitlines())}
        assert self.tokens[0]=='<blk>' and self.tokens[5222]=='<unk>'
        self.opt=kf.FbankOptions()
        self.opt.frame_opts.dither=0.
        self.opt.frame_opts.snip_edges=False
        self.opt.mel_opts.num_bins=80
        self.opt.mel_opts.high_freq=-400.
        self.vocab={v:k for k,v in self.tokens.items()}
        self.probe=None
        self.gt=None
        # Retain only this job's emitted frame logits until the selector runs.
        self.frameset=None
        self.capture=False
        # Stateless prediction network. A two-token history fully specifies
        # its output. Keep a bounded cache per recognizer, never persist it.
        from functools import lru_cache
        @lru_cache(maxsize=384)
        def predict(a,b):
            return self.dec.run(None,dict(y=np.array([[a,b]],dtype=np.int64)))[0]
        self.predict=predict
    def decode(self,x,*,soft=False,cut=0,previous=''):
        fb=self.kf.OnlineFbank(self.opt)
        # Cap the temporary Python float list at 4096 samples. Feeding the
        # same contiguous signal and padding leaves mel windows unchanged.
        for offset in range(0,len(x),4096):
            fb.accept_waveform(16000,x[offset:offset+4096].tolist())
        fb.accept_waveform(16000,[0.]*4800)
        fb.input_finished()
        n=fb.num_frames_ready
        f=np.empty((n,80),dtype=np.float32)
        for i in range(n):f[i]=fb.get_frame(i)
        del fb
        y,l=self.enc.run(None,dict(x=f[None,:,:],x_lens=np.array([n],dtype=np.int64)))
        ids=[-1,0]
        def state():return self.predict(ids[-2],ids[-1])
        emb=state()
        words=[]
        tracks=[]
        self.frameset=None
        # Maintain the last two emitting rows only. Blank frames need no copy.
        emitted=deque(maxlen=2)
        self.probe=None
        for i in range(int(l[0])):
            z=self.join.run(None,dict(encoder_out=y[:,i],decoder_out=emb))[0][0]
            best=int(z.argmax())
            if best not in (0,5222,5223):
                words.append((self.tokens[best],i*.04,-float(np.log(np.exp(z-z[best]).sum()))))
                emitted.append((i,best,z))
                if self.capture and len(tracks)<94:tracks.append((i,ids[-1],best,z))
                ids.append(best)
                emb=state()
        before=words
        self.last_words=words=trim(words,cut,previous)
        if self.capture and len(tracks)==len(before):
            self.frameset=(y[0,:int(l[0])],tracks,len(before)-len(words),before)
        if len(words)>=4 and min(p[2] for p in words[-2:])<-.72:
            self.probe=self._alternates(tuple(emitted),ids[-3],y)
        return ''.join(t for t,_,_ in words),sum(s for _,_,s in words)/max(1,len(words)),float(not words)
    def _alternates(self,emitted,prev,y):
        # Re-evaluate the joiner at the second emission under a rival
        # decoder history, using the resident encoded frame. Never edit
        # the predicate, a speaker, or the direction of the original.
        (i,a,u),(k,b,v)=emitted
        def probe(dictionary):
            candidates=[]
            if k-i>13:return
            alt={}
            for term in dictionary:
                x,z=self.vocab.get(term[0]),self.vocab.get(term[1])
                if x is None or z is None:continue
                loss=float(u[a]-u[x])
                if loss>1.7:continue
                if x==a:row=v
                else:
                    if x not in alt:
                        if len(alt)>=3:continue
                        alt[x]=self.join.run(None,dict(encoder_out=y[:,k],decoder_out=self.predict(prev,x)))[0][0]
                    row=alt[x]
                diff=float(row.max()-row[z])
                if diff>1.7 or loss+diff>2.1:continue
                candidates.append((loss+diff,term))
            candidates.sort()
            if not candidates or len(candidates)>1 and candidates[1][0]-candidates[0][0]<.40:return
            return candidates[0][1],candidates[0][0]
        return probe
    def enhance(self,x):
        if self.gt is None:self.gt=model('gtcrn_simple.onnx')
        inputs=self.gt.get_inputs()
        state=[np.zeros(f.shape,'f') for f in inputs[1:]]
        w=np.sqrt(np.hanning(513)[:-1]).astype('f')
        s=np.pad(x,(256,256+(-len(x))%256))
        out=np.zeros_like(s)
        for i in range(0,len(s)-511,256):
            z=np.fft.rfft(w*s[i:i+512]).astype(np.complex64)
            a=z.view('f').reshape(1,257,1,2)
            y,*state=self.gt.run(None,{k.name:v for k,v in zip(inputs,[a,*state])})
            out[i:i+512]+=w*np.fft.irfft(y.reshape(-1).view(np.complex64))
        return out[256:256+len(x)]
    def close(self):
        self.probe=None
        self.frameset=None
        self.predict.cache_clear()
        self.enc=self.dec=self.join=self.gt=None

# A pause inside a single recognizer pass may separate different clauses.
# Require a real drop in acoustic energy as well as a delayed next token.
# Do not cut particles, auxiliaries, quoted speech or negative verb endings.
_FINAL=re.compile('(?:です|ます|でした|ました|だった|かった|れる|する|[たるいだ]よ|[たるいだ]ね|ている|ていた|らない|せない|できた|しまった|ください|だろう)$')
_BOUND=re.compile('^(?:[はがをのにもかとでってばけら]|そう|まで|まま|つもり|なら|だけ|よう|こと|もの|んだ|んです|でしょう|な[いか]|ところ|ため|とき|べき|わけ|限り|ほど|みたい|しか|しな|しよ|[。！？」])')
def punctuate(text,words,x):
    if (len(words)<5 or len(text)<6 or text!=''.join(w[0] for w in words)
        or re.search('[。？！「」!?]',text)):return text
    for i in range(2,len(words)-2):
        t,u=words[i-1][1],words[i][1]
        if not .63<=u-t<1.65 or min(words[i-1][2],words[i][2])<-.6:continue
        a=''.join(w[0] for w in words[:i])
        b=text[len(a):]
        if not _FINAL.search(a) or _BOUND.search(b):continue
        span=x[round(t*16000):round(u*16000)]
        n=len(span)//512
        if n<17:continue
        f=span[:n*512].reshape(n,512)
        energy=np.mean(f*f,axis=1)
        floor=min(max(energy[:6]),max(energy[-6:]))
        valley=np.convolve((energy<.12*floor).astype('i'),np.ones(4,'i'),'valid')
        if max(valley)>=4:return a+'。'+b
    return text
