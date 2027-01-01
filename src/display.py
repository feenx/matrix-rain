"""Windows display enumeration, DXGI colorimetry and small COM helpers. 64-bit Windows."""
import ctypes as C
from ctypes.wintypes import RECT, POINT, MSG
from uuid import UUID
from dataclasses import dataclass

P, I, U, F, L, W = C.c_void_p, C.c_int32, C.c_uint32, C.c_float, C.c_ssize_t, C.c_wchar_p
ref, size, dll = C.byref, C.sizeof, C.WinDLL
user = dll("user32", use_last_error=True)
kernel = dll("kernel32", use_last_error=True)
dxgi = dll("dxgi")

def api(lib, name, ret, *args):
    f = getattr(lib, name)
    f.argtypes, f.restype = args, ret
    return f

def guid(value):
    return (C.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le)

def method(ptr, slot, ret=I, *types):
    """Bind caller-owned Windows COM interface with its documented method signature."""
    if not ptr:
        raise RuntimeError("Null interface at slot %d" % slot)
    addr = C.cast(ptr, C.POINTER(C.POINTER(P)))[0][slot]
    f = C.WINFUNCTYPE(ret, P, *types)(addr)
    return lambda *args: f(ptr, *args)

def check(hr, operation="DirectX"):
    if hr < 0:
        raise OSError("%s failed (0x%08x)" % (operation, hr & 0xffffffff))
    return hr

def release(p):
    if p:
        method(p, 2, U)()
        p.value = None

class Owned:
    def __init__(self):
        self._owned = []

    def new(self):
        p = P()
        self._owned.append(p)
        return p

    def query(self, p, iid):
        obj = self.new()
        check(method(p, 0, I, P, P)(guid(iid), ref(obj)), "QueryInterface")
        return obj

    def close(self):
        for p in reversed(self._owned):
            release(p)
        self._owned.clear()

def factory(owner):
    f = owner.new()
    check(api(dxgi, "CreateDXGIFactory1", I, P, P)(
        guid("50c83a1c-e072-4c48-87b0-3630fa36a6d0"), ref(f)), "DXGI factory")
    return f

def init():
    api(user, "SetProcessDpiAwarenessContext", I, P)(-4)
    check(api(dll("ole32"), "CoInitializeEx", I, P, U)(None, 2), "COM")

def white_levels():
    # Query active paths and match each GDI device to its target's SDR reference.
    n, m = U(), U()
    result = {}
    if api(user, "GetDisplayConfigBufferSizes", I, U, P, P)(2, ref(n), ref(m)):
        return result
    paths, modes = C.create_string_buffer(n.value * 72), C.create_string_buffer(m.value * 64)
    if api(user, "QueryDisplayConfig", I, U, P, P, P, P, P)(2, ref(n), paths, ref(m), modes, None):
        return result
    def request(offset, kind, length):
        q = (U * (length//4))(kind, length)
        C.memmove(ref(q, 8), ref(paths, offset), 12)
        if not api(user, "DisplayConfigGetDeviceInfo", I, P)(ref(q)):
            return q
    for i in range(n.value):
        src, level = request(72*i, 1, 84), request(72*i+20, 11, 24)
        if src and level and level[5]:
            name = C.wstring_at(C.addressof(src)+20, 32).split('\0', 1)[0]
            result[name] = max(80., min(480., level[5] * .08))
    return result

class Desc(C.Structure):
    _fields_ = [('name',C.c_wchar*32),('rect',RECT),('attached',I),('rotation',I),
                ('monitor',P),('bits',U),('space',U),('primaries',F*8),
                ('minimum',F),('peak',F),('average',F)]

class MonitorInfo(C.Structure):
    _fields_ = [('length',U),('rc',RECT),('work',RECT),('flags',U),('name',C.c_wchar*32)]

@dataclass
class Display:
    name: str
    bounds: tuple
    work: tuple
    hdr: bool = False
    white: float = 80.
    peak: float = 0.
    bits: int = 8

    @property
    def wh(self):
        x,y,r,b = self.bounds
        return r-x, b-y

def rect(r):
    return (r.left, r.top, r.right, r.bottom)

def monitors():
    result = {}
    @C.WINFUNCTYPE(I,P,P,P,L)
    def visit(h,dc,r,arg):
        info = MonitorInfo(size(MonitorInfo))
        if api(user,"GetMonitorInfoW",I,P,P)(h,ref(info)):
            result[info.name] = Display(info.name, rect(info.rc), rect(info.work))
        return 1
    api(user,"EnumDisplayMonitors",I,P,P,P,L)(None,None,visit,0)
    return result

def displays():
    screens = monitors()
    owner = Owned()
    try:
        f = factory(owner)
        levels = white_levels()
        for i in range(32):
            adapter = owner.new()
            if method(f,12,I,U,P)(i,ref(adapter)) != 0:
                break
            for j in range(32):
                o = owner.new()
                if method(adapter,7,I,U,P)(j,ref(o)) != 0:
                    break
                try:
                    six = owner.query(o,"068346e8-aaec-4b84-add7-137f513f77a1")
                except OSError:
                    continue
                d = Desc()
                if method(six,27,I,P)(ref(d)) == 0 and d.attached and d.name in screens:
                    screen = screens[d.name]
                    screen.hdr, screen.bits, screen.peak = d.space == 12, d.bits, d.peak
                    if screen.hdr:
                        screen.white = levels.get(d.name, 160.)
    finally:
        owner.close()
    return sorted(screens.values(), key=lambda s:s.name)

find = api(user, 'FindWindowExW', P, P, P, W, W)
get_rect = api(user, 'GetWindowRect', I, P, P)
get_style = api(user, 'GetWindowLongW', I, P, I)
get_class = api(user, 'GetClassNameW', I, P, W, I)
is_window = api(user, 'IsWindow', I, P)
visible = api(user,'IsWindowVisible',I,P)
get_next = api(user,'GetWindow',P,P,U)
get_pid = api(user,'GetWindowThreadProcessId',U,P,P)

def cls(hwnd):
    buf = C.create_unicode_buffer(256)
    get_class(hwnd,buf,256)
    return buf.value

def bounds(hwnd):
    r = RECT()
    get_rect(hwnd,ref(r))
    return rect(r)

def children(h):
    child = find(h,None,None,None)
    while child:
        yield child
        child = find(h,child,None,None)

def report():
    for m in displays():
        print(m)
    def log(h,indent=""):
        pid = U()
        get_pid(h,ref(pid))
        print(indent,hex(h), cls(h), pid.value, bounds(h), "style %08x/%08x" %
              (get_style(h,-16)&0xffffffff,get_style(h,-20)&0xffffffff), "visible",visible(h))
    for h in children(None):
        if cls(h) in ("Progman","WorkerW") and bounds(h)[2]>bounds(h)[0]:
            log(h)
            for c in children(h):
                log(c,"   ")

if __name__ == "__main__":
    init()
    report()
