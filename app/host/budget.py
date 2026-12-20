"""On-demand, in-process macOS resource sampling. No system commands or polling thread."""
import ctypes as ct
import time

class Machine:
    def __init__(self):
        p=ct.c_void_p
        self.foundation=ct.CDLL('/System/Library/Frameworks/Foundation.framework/Foundation')
        self.obj=ct.CDLL('/usr/lib/libobjc.A.dylib')
        self.obj.objc_getClass.argtypes=[ct.c_char_p]
        self.obj.objc_getClass.restype=p
        self.obj.sel_registerName.argtypes=[ct.c_char_p]
        self.obj.sel_registerName.restype=p
        self.send=self.obj.objc_msgSend
        self.send.argtypes=[p,p]
        self.send.restype=p
        self.process=self.send(self.obj.objc_getClass(b'NSProcessInfo'),self.obj.sel_registerName(b'processInfo'))
        self.selector=self.obj.sel_registerName(b'thermalState')
        self.sysctl=ct.CDLL(None).sysctlbyname
        self.sysctl.argtypes=[ct.c_char_p,p,ct.POINTER(ct.c_size_t),p,ct.c_size_t]
        self.sysctl.restype=ct.c_int
        if not self.process:raise OSError('NSProcessInfo')
    def read(self):
        pressure=ct.c_int()
        size=ct.c_size_t(ct.sizeof(pressure))
        if self.sysctl(b'kern.memorystatus_vm_pressure_level',ct.byref(pressure),ct.byref(size),None,0):
            raise OSError('memory pressure')
        return int(self.send(self.process,self.selector) or 0),pressure.value

class Budget:
    """Never shed a final sentence. Spend spare time on optional work only."""
    def __init__(self,read=None):
        self.read=read
        self.until=0
        self.state=(-1,-1)
        self.load=0.
        self.next_retry=0.
        self.finals=0
        self.last_try=-10
    def sample(self):
        now=time.monotonic()
        if now>=self.until:
            try:
                if self.read is None:self.read=Machine().read
                self.state=self.read()
            except (OSError,AttributeError,TypeError,ValueError):
                self.state=(-1,-1)
            self.until=now+4.
        return self.state
    def spare(self):
        thermal,pressure=self.sample()
        return thermal==0 and pressure==1 and self.load<.88
    def record(self,duration):
        self.load=.72*self.load+.28*min(4.,duration)
    def allow_retry(self):
        return (self.finals-self.last_try>=8 and time.monotonic()>=self.next_retry and self.spare())
    def spend(self):
        self.next_retry=time.monotonic()+12.
        self.last_try=self.finals
