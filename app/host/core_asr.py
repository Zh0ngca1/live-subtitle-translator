"""Per-session Japanese Whisper small. Compute policy is CPU + Neural Engine."""
import ctypes as c
from pathlib import Path
import numpy as np
from spoken import finish
ROOT=Path(__file__).resolve().with_name('core')
class CoreASR:
    backend='whisper.cpp 1.9.6 / Core ML (CPU + Neural Engine), small Q8_0'
    def __init__(self,threads=2):
        self.threads=threads
        self.lib=lib=c.CDLL(str(ROOT/'jpc_asr.dylib'))
        lib.jpc_load.argtypes=[c.c_char_p]
        lib.jpc_load.restype=c.c_void_p
        lib.jpc_free.argtypes=[c.c_void_p]
        lib.jpc_free.restype=None
        self.fp=c.POINTER(c.c_float)
        lib.jpc_decode.argtypes=[c.c_void_p,self.fp,c.c_int,c.c_char_p,c.c_int,self.fp,c.c_int,c.c_char_p]
        lib.jpc_decode.restype=c.c_int
        self.focus=None
        try:
            self.choices=c.CDLL(str(ROOT/'jpc_choices.dylib'))
            self.focus=self.choices.jpc_decode_choices
            self.focus.argtypes=lib.jpc_decode.argtypes[:-1]+[c.c_int]
            self.focus.restype=c.c_int
        except (OSError,AttributeError):
            # The optional re-ranker must never prevent ordinary recognition.
            self.focus=None
        self.ctx=lib.jpc_load(bytes((ROOT/'ggml-small-q8_0.bin').resolve()))
        if not self.ctx:raise RuntimeError('Whisper Core ML encoder did not load')
    def decode(self,audio,hint='',*,soft=False):
        if not self.ctx:raise RuntimeError('Core ML session closed')
        audio=np.ascontiguousarray(audio,dtype=np.float32)
        data=c.create_string_buffer(2048)
        scores=(c.c_float*3)()
        args=(self.ctx,audio.ctypes.data_as(self.fp),audio.size,data,len(data),scores,self.threads)
        eligible=self.focus is not None and not hint and audio.size>=(16000 if soft else 11200)
        n=self.focus(*args,1) if eligible else self.lib.jpc_decode(*args,hint.encode("utf-8"))
        if n<0:raise RuntimeError('Whisper Core ML inference error %d'%n)
        text=data.value.decode('utf8',errors='replace').strip()
        if not hint:text=finish(text,int(scores[2]) if eligible else 0,True)
        return text,float(scores[0]),float(scores[1])
    def close(self):
        if self.ctx:
            self.lib.jpc_free(self.ctx)
            self.ctx=None
