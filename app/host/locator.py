"""Bounded causal GTCRN side chain. No enhanced samples enter the ASR buffer."""
from collections import deque
import numpy as np

class Locator:
    def __init__(self):
        self.net=None
        self.disabled=False
        self.window=np.sqrt(np.hanning(513)[:-1]).astype('f')
        self.reset()

    def reset(self):
        self.frames=self.starts=self.hits=self.errors=0
        self.active=False
        self.spent=deque()
        self.memory=None
        self.h=self.c=self.overlap=self.half=self.context=None
        self.last=-1000
        self.sleep=0

    def start(self,at):
        if self.net is None:
            from jp_asr import model
            self.net=model('gtcrn_simple.onnx')
            self.inputs=self.net.get_inputs()
        self.memory=[np.zeros(f.shape,'f') for f in self.inputs[1:]]
        self.h=np.zeros((1,1,128),'f')
        self.c=self.h.copy()
        self.half=np.zeros(256,'f')
        self.overlap=self.half.copy()
        self.context=np.zeros(64,'f')
        self.active=True
        self.last=at
        self.starts+=1

    def piece(self,y):
        window=np.concatenate((self.half,y))*self.window
        self.half=y
        spec=np.fft.rfft(window).astype(np.complex64).view('f').reshape(1,257,1,2)
        out,*self.memory=self.net.run(None,{k.name:v for k,v in zip(self.inputs,[spec,*self.memory])})
        signal=np.fft.irfft(out.reshape(-1).view(np.complex64))*self.window
        z=self.overlap+signal[:256]
        self.overlap=signal[256:].astype('f')
        return z

    def locate(self,seg,frame,p):
        i=seg.frame_no
        if self.disabled or not seg.filter_allowed or not seg.background.active:
            self.active=False
            return p
        while self.spent and i-self.spent[0]>=1875:self.spent.popleft()
        # Only open a secondary detector after a missed onset is plausible.
        # Stop between utterances. At most 12.8 s of extra compute per minute.
        if not self.active:
            if (seg.speech or i<self.sleep or not seg.supplement or i-seg.history.edge<65 or
                    p>=.21 or len(self.spent)>360):return p
        if len(self.spent)>=400 or (not seg.supplement and not seg.speech):
            self.active=False
            return p
        try:
            if not self.active:self.start(i)
            self.spent.append(i)
            self.frames+=1
            y=np.concatenate((self.piece(frame[:256]),self.piece(frame[256:]))).astype('f')
            out,self.h,self.c=seg.vad.run(None,dict(input=np.concatenate((self.context,y))[None,:],h=self.h,c=self.c))
            self.context=y[-64:]
            alt=float(out.reshape(-1)[0])
            if i-self.last>=106 and not seg.speech and alt<.16:
                self.active=False
                self.sleep=i+42
            if alt>=.2 and p<.2:self.hits+=1
            # A strong ordinary VAD onset is sufficient. Don't extend it by
            # merging a trailing sound detected only by the side chain.
            if p>=.63:
                self.active=False
                return p
            return max(p,alt)
        except Exception:
            self.active=False
            self.disabled=True
            self.errors+=1
            return p
