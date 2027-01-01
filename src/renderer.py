"""Direct3D 11 renderer. One shared device, one independent flip chain per screen."""
import ctypes as C
import math
import glyphs
from pathlib import Path
from display import P,I,U,F,L,ref,size,dll,api,method,check,release,Owned,factory,guid

HERE = Path(__file__).resolve().parent
FP16, BGRA, SRGB = 10, 87, 91
ROOT = (F*4)(0,0,0,1)
LEVELS = (
    # x pitch, y pitch, relative luminance, defocus, stream spacing, speed
    (10., 13., .043, .86, 1.22, .57),
    (14., 18., .20, .30, 1.53, .79),
    (18., 22., 1.00, .00, 1.12, .98),
    (26., 32., .42, .14, 3.52, 1.11),
)
class Data(C.Structure):
    _fields_ = [('data',P),('pitch',U),('slice',U)]

def compile_shader(entry, target):
    compiler = api(dll("d3dcompiler_47"),"D3DCompile",I,P,L,P,P,P,P,P,U,U,P,P)
    data = (HERE/'rain.hlsl').read_bytes()
    code, error = P(),P()
    def blob(ptr):
        return C.string_at(method(ptr,3,P)(),method(ptr,4,L)())
    try:
        hr=compiler(data,len(data),None,None,None,entry,target,1<<15,0,ref(code),ref(error))
        if hr<0 and error:
            raise RuntimeError(blob(error).decode('utf8','replace'))
        check(hr,entry.decode())
        return blob(code)
    finally:
        release(error)
        release(code)

class Engine(Owned):
    def __init__(self,software=False):
        super().__init__()
        self.dev, self.ctx = self.new(),self.new()
        d,c = self.dev,self.ctx
        try:
            create = api(dll("d3d11"),"D3D11CreateDevice",I,P,I,P,U,P,U,U,P,P,P)
            # Use the Windows software rasterizer only in offline CI tests.
            check(create(None,5 if software else 1,None,0x20,ref(U(0xb000)),1,7,ref(d),None,ref(c)),"D3D11 device")
            self.factory = factory(self)
            self.current = method(self.factory,13,I)
            self.dx = self.query(d,"77db970f-6276-48ba-ba28-070143b4392c")
            check(method(self.dx,12,I,U)(1),"Frame queue")
            self.compositor = None
            vs,ps = self.new(),self.new()
            for slot,entry,target,obj in ((12,b'VS',b'vs_5_0',vs),(15,b'PS',b'ps_5_0',ps)):
                code=compile_shader(entry,target)
                check(method(d,slot,I,P,L,P,P)(code,len(code),None,ref(obj)),"Create shader")
            method(c,11,None,P,P,U)(vs,None,0)
            method(c,9,None,P,P,U)(ps,None,0)
            method(c,24,None,U)(5) # D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP

            self.constants=self.new()
            buf=(U*6)(64,0,4,0,0,0)
            check(method(d,3,I,P,P,P)(ref(buf),None,ref(self.constants)),"Constant buffer")
            method(c,7,None,U,U,P)(0,1,ref(self.constants))
            rgba=glyphs.cached()
            if len(rgba)!=1024*512*4:
                raise ValueError("Invalid glyph texture")
            ptr=C.c_char_p(rgba)
            source=Data(C.cast(ptr,P),1024*4,0)
            texture=self.texture(1024,512,28,1,8,0,ref(source))
            srv=self.new()
            check(method(d,7,I,P,P,P)(texture,None,ref(srv)),"Glyph view")
            method(c,8,None,U,U,P)(0,1,ref(srv))
            sampler=self.new()
            sd=(U*13)(0x15,3,3,3,0,1,1,0,0,0,0,0,0)
            check(method(d,23,I,P,P)(ref(sd),ref(sampler)),"Linear sampler")
            method(c,10,None,U,U,P)(0,1,ref(sampler))
            blend=self.new()
            bd=(U*66)(0,0,*([1,2,2,1,1,2,1,7]*8))
            check(method(d,20,I,P,P)(ref(bd),ref(blend)),"Additive blend")
            method(c,35,None,P,P,U)(blend,None,0xffffffff)
            self.bind=method(c,33,None,U,P,P)
            self.viewport=method(c,44,None,U,P)
            self.clear=method(c,50,None,P,P)
            self.update=method(c,48,None,P,U,P,P,U,U)
            self.draw=method(c,21,None,U,U,U,U)
        except Exception:
            self.close()
            raise

    def composition(self):
        if not self.compositor:
            self.compositor=self.new()
            check(api(dll('dcomp'),'DCompositionCreateDevice',I,P,P,P)(
                self.dx,guid("c37ea93a-e7aa-450d-b16f-9746cb0407f3"),ref(self.compositor)),"DirectComposition")
        return self.compositor

    def texture(self,w,h,fmt,usage,bind,access,data=None):
        tex=self.new()
        desc=(U*11)(w,h,1,1,fmt,1,0,usage,bind,access,0)
        check(method(self.dev,5,I,P,P,P)(ref(desc),data,ref(tex)),"Texture")
        return tex

    def close(self):
        if self.ctx:
            method(self.ctx,110,None)() # ClearState
            method(self.ctx,111,None)() # Flush
        super().close()

class Surface(Owned):
    def __init__(self, engine, screen, seed, hwnd=None, settings=None):
        super().__init__()
        self.engine = e = engine
        self.screen = screen
        self.hwnd = hwnd
        self.w,self.h = w,h = screen.wh
        self.fmt = fmt = FP16 if screen.hdr else BGRA
        self.present = None
        self.frames = 0
        self.t = 0
        self.paused = False
        self.seed = seed
        self.layout(seed,settings)
        self.view=(F*6)(0,0,w,h,0,1)
        try:
            if hwnd:
                self.back=self.chain(e,hwnd)
            else:
                self.back=e.texture(w,h,FP16 if fmt==FP16 else SRGB,0,0x20,0)
            self.rtv=self.new()
            vd=(U*5)(FP16 if fmt==FP16 else SRGB,4,0,0,0)
            check(method(e.dev,9,I,P,P,P)(self.back,ref(vd),ref(self.rtv)),"Render target")
        except Exception:
            self.close()
            raise

    def layout(self,seed,settings,preview_scale=None):
        w,h,screen=self.w,self.h,self.screen
        self.layers=[]
        options = settings or {}
        white = screen.white/80.
        # Reserve headroom for overlapping glyphs and the green halos.
        peak = min(screen.peak or 480., options.get("highlight_nits",500.))
        ratio = max(1.,min(3.,peak / screen.white)) if screen.hdr else 1.
        if min(w,h) >= 2000 and max(w,h) >= 3600:
            self.grid_scale = options.get("size_4k",.70)
            self.density = options.get("density_4k",.90)
        elif min(w,h) >= 1400:
            self.grid_scale = options.get("size_1440p",.85)
            self.density = options.get("density_1440p",.95)
        else:
            self.grid_scale = options.get("size",1.)
            self.density = options.get("density",1.)
        scale = (preview_scale or min(w * .85,h) / 1080.) * self.grid_scale
        for idx,(x,y,power,blur,spacing,rate) in enumerate(LEVELS):
            px,py=x*scale,y*scale
            cols, rows=math.ceil(w/px)+3,math.ceil(h/py)+6
            params=(F*16)(w,h,0,seed,white,ratio,options.get("speed",1.),
                          options.get("brightness",1.),px,py,cols,idx,power,blur,
                          spacing/self.density,rate)
            self.layers.append((params,cols*rows))

    def chain(self,e,hwnd):
        chain=self.new()
        # DXGI_SCALING_STRETCH, FLIP_SEQUENTIAL, ALPHA_IGNORE
        desc=(U*12)(self.w,self.h,self.fmt,0,1,0,0x20,2,0,3,3,0)
        check(method(e.factory,24,I,P,P,P,P)(e.dev,ref(desc),None,ref(chain)),"Composition swap chain")
        if self.screen.hdr:
            sc3=self.query(chain,"94d99bdb-f1f8-4ab0-b236-7da0170edab1")
            supports=U()
            check(method(sc3,37,I,U,P)(1,ref(supports)),"Check scRGB")
            if not supports.value&1:
                raise OSError("scRGB composition not supported on this device")
            check(method(sc3,38,I,U)(1),"Set scRGB")
        back=self.new()
        check(method(chain,9,I,U,P,P)(0,guid("6f15aaf2-d208-4e89-9ab4-489535d34f9c"),ref(back)),"Back buffer")
        comp=e.composition()
        target,visual=self.new(),self.new()
        check(method(comp,6,I,P,I,P)(hwnd,1,ref(target)),"Composition target")
        check(method(comp,7,I,P)(ref(visual)),"Composition visual")
        check(method(visual,15,I,P)(chain),"Visual content")
        check(method(target,3,I,P)(visual),"Visual root")
        check(method(comp,3,I)(),"Composition commit")
        self.present=method(chain,8,I,U,U)
        return back

    def render(self,time):
        e=self.engine
        e.bind(1,ref(self.rtv),None)
        e.viewport(1,ref(self.view))
        e.clear(self.rtv,ROOT)
        for params,instances in self.layers:
            params[2]=time
            e.update(e.constants,0,None,ref(params),0,0)
            e.draw(4,instances,0,0)
        if self.present:
            check(self.present(0,0),"Present")
        self.frames+=1

    def readback(self):
        # For offline QA only. The desktop loop never reads GPU memory back to the CPU.
        e=self.engine
        staging=e.texture(self.w,self.h,self.fmt,3,0,0x20000)
        e.bind(0,None,None)
        method(e.ctx,47,None,P,P)(staging,self.back)
        mem=Data()
        check(method(e.ctx,14,I,P,U,U,U,P)(staging,0,1,0,ref(mem)),"Readback")
        try:
            size_row=self.w*(8 if self.fmt==FP16 else 4)
            return b''.join(C.string_at(mem.data+y*mem.pitch,size_row) for y in range(self.h))
        finally:
            method(e.ctx,15,None,P,U)(staging,0)
            release(staging)
