"""Use the system's Chinese script conversion without network services."""
import ctypes as c
from functools import lru_cache
cf=c.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
ptr=c.c_void_p
i=c.c_long
utf8=0x08000100
def api(key,ret,*args):
    f=getattr(cf,key)
    f.restype=ret
    f.argtypes=list(args)
    return f
create=api('CFStringCreateWithCString',ptr,ptr,c.c_char_p,c.c_uint32)
copy=api('CFStringCreateMutableCopy',ptr,ptr,i,ptr)
convert=api('CFStringTransform',c.c_bool,ptr,ptr,ptr,c.c_bool)
export=api('CFStringGetCString',c.c_bool,ptr,ptr,i,c.c_uint32)
release=api('CFRelease',None,ptr)
identity=create(None,b'Traditional-Simplified',utf8)
@lru_cache(maxsize=128)
def simplified(text):
    s=create(None,text.replace('\0','').encode('utf-8'),utf8)
    if not s:return text
    p=copy(None,0,s)
    release(s)
    if not p:return text
    try:
        buf=c.create_string_buffer(4096)
        if convert(p,None,identity,False) and export(p,buf,len(buf),utf8):
            return buf.value.decode('utf-8')
        return text
    finally:release(p)
