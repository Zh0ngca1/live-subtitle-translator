"""Windows native traditional to simplified conversion, no system packages."""
import ctypes as c
from functools import lru_cache

_map = c.WinDLL("kernel32", use_last_error=True).LCMapStringEx
_map.argtypes = [c.c_wchar_p, c.c_uint32, c.c_wchar_p, c.c_int, c.c_wchar_p,
                 c.c_int, c.c_void_p, c.c_void_p, c.c_ssize_t]
_map.restype = c.c_int

@lru_cache(maxsize=128)
def simplified(text):
    src = text.replace('\0','')
    args = ('zh-CN', 0x02000000, src, -1)  # LCMAP_SIMPLIFIED_CHINESE
    size = _map(*args, None, 0, None, None, 0)
    if not size:
        return src
    out = c.create_unicode_buffer(size)
    return out.value if _map(*args, out, size, None, None, 0) else src
