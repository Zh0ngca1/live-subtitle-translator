"""Causal spectral subtraction for the detector only. No second VAD or ASR."""
from collections import deque
import numpy as np

class Background:
    # 512 samples = 32 ms. Estimate sustained noise from the lower tail,
    # never from a single loud word or impact. No FFT on ordinary dialogue.
    def __init__(self):
        self.history=deque(maxlen=80)
        self.last=np.zeros(512,dtype='f')
        self.overlap=np.zeros(512,dtype='f')
        self.window=np.sqrt(np.hanning(1024)).astype('f')
        self.floor=None
        self.active=False
        self.frames=0
        self.strong=deque(maxlen=80)
    def probe(self,frame,prob,allowed):
        power=float(np.dot(frame,frame))/512.
        self.history.append(power)
        self.strong.append(prob>=.50)
        if not allowed or (self.active and sum(x<.00012 for x in self.history)>=15):
            self.active=False
        elif not self.active and len(self.history)==80:
            # Allow detection on a sustained, loud bed of sound masking speech.
            self.active=(sum(x>.00068 for x in self.history)>=65
                         and sum(x>.002 for x in self.history)>=46 and sum(self.strong)<=14)
        if not self.active:
            self.last=frame
            if self.floor is not None:
                self.floor=None
                self.overlap.fill(0)
            return frame
        self.frames+=1
        f=np.fft.rfft(np.concatenate((self.last,frame))*self.window)
        self.last=frame
        strength=np.abs(f)
        if self.floor is None:self.floor=strength.copy()
        else:
            self.floor*=.95
            self.floor+=strength*.05
        f*=np.clip(1.-1.15*self.floor/(strength+1e-6),.03,1.)
        f[:12]=0
        decoded=np.fft.irfft(f)*self.window
        result=self.overlap+decoded[:512]
        self.overlap=decoded[512:].copy()
        return result.astype('f',copy=False)
