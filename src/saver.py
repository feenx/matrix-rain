"""Standard Windows screen saver entry point. Independent of the wallpaper process."""
import ctypes as C
import sys
import time
import traceback
from display import (api,init,displays,Display,P,I,U,L,W,dll,user,kernel,ref,size,RECT,
                     MSG,is_window,visible,bounds,cls)
from desktop import (WindowClass,proc_type,default,peek,dispatch,create,destroy,module,position,
                     get_parent,is_iconic)
from renderer import Engine,Surface

from preferences import ROOT, SAVE, DESKTOP, LIMITS, load, save

def arguments(argv):
    text=' '.join(argv).strip().lower().replace(':',' ')
    if not text:
        return 'c',None
    words=text.split()
    option=words[0].lstrip('-/')
    h=None
    if len(words)>1:
        try:
            h=int(words[1],0)
        except ValueError:
            pass
    if option=="p" and (not h or not is_window(h)):
        return 'invalid',None
    return option,h if h and is_window(h) else None

get_client=api(user,'GetClientRect',I,P,P)
show=api(user,'ShowWindow',I,P,I)
translate=api(user,'TranslateMessage',I,P)
foreground=api(user,'SetForegroundWindow',I,P)
set_cursor=api(user,'SetCursor',P,P)
last_input=api(user,'GetLastInputInfo',I,P)
message=api(user,'SendMessageW',L,P,U,L,L)
class_name="MatrixRain.SaverView"

def input_time():
    data=(U*2)(8,0)
    last_input(ref(data))
    return data[1]

def register(name,callback,brush=None,cursor=None):
    wc=WindowClass(size(WindowClass),0,callback,0,0,module,None,cursor,brush,None,name,None)
    if not api(user,"RegisterClassExW",U,P)(ref(wc)):
        raise C.WinError(C.get_last_error())

def tick(deadline,fps):
    deadline+=1./fps
    now=time.perf_counter()
    time.sleep(max(0.,deadline-now))
    return max(deadline,now)

class Screensaver:
    def __init__(self):
        self.quit=False
        self.full=False
        self.msg=MSG()
        @proc_type
        def handle(h,msg,w,l):
            if msg in (0x10,0x16,0x7e): # close, session end, display change
                self.quit=True
                return 0
            if msg==0x14:
                return 1
            if self.full:
                if msg==0x20:
                    set_cursor(None)
                    return 1
                if msg in (0x100,0x104,0x201,0x204,0x207,0x20a,0x20b,0x246) or (msg==0x1c and not w):
                    self.quit=True
                    return 0
                if msg==0x218 and w==4:
                    self.quit=True
            return default(h,msg,w,l)
        self.proc=handle
        register(class_name,handle)

    def pump(self,dialog=None):
        while peek(ref(self.msg),None,0,0,1):
            if self.msg.message==0x12:
                self.quit=True
            if dialog and dialog.keyboard(self.msg):
                continue
            translate(ref(self.msg))
            dispatch(ref(self.msg))

    def fullscreen(self,cfg,test_duration=None):
        if api(user,'FindWindowW',P,W,W)(class_name,'Matrix Rain Screen Saver'):
            return
        self.full=True
        gpu=Engine()
        surfaces=[]
        windows=[]
        try:
            screens=displays()
            if not screens:
                return
            primary=None
            for i,screen in enumerate(screens):
                h=create(0x00200080,class_name,"Matrix Rain Screen Saver",0x86000000,
                         *screen.bounds[:2],*screen.wh,None,None,module,None)
                if not h:
                    raise C.WinError(C.get_last_error())
                windows.append(h)
                if screen.bounds[:2]==(0,0):
                    primary=h
                s=Surface(gpu,screen,2027+11477*i,h,cfg)
                surfaces.append(s)
                s.render(21.5)
            for h in windows:
                position(h,-1,0,0,0,0,0x53)
            foreground(primary or windows[0])
            set_cursor(None)
            self.pump()
            start=deadline=time.perf_counter()
            last=input_time()
            while not self.quit:
                self.pump()
                elapsed=time.perf_counter()-start
                current=input_time()
                if current!=last and elapsed>.18:
                    break
                last=current
                if (test_duration and elapsed>test_duration) or self.quit:
                    break
                for surf in surfaces:
                    surf.render(21.5+elapsed)
                deadline=tick(deadline,cfg['fps'])
        finally:
            for surf in surfaces:
                surf.close()
            gpu.close()
            for h in windows:
                if is_window(h):
                    destroy(h)
            self.full=False

    def miniature(self,owner,cfg):
        space=RECT()
        if not get_client(owner,ref(space)) or space.right<2 or space.bottom<2:
            return
        gpu=Engine()
        child=None
        try:
            child=Preview(gpu,owner,0,0,space.right,space.bottom,True)
            key=profile(displays())
            child.update(cfg,key)
            t0=deadline=time.perf_counter()
            reload_at=0.
            while not self.quit and is_window(owner) and is_window(child.h) and get_parent(child.h)==owner:
                self.pump()
                now=time.perf_counter()
                if now>reload_at:
                    updated=load()
                    if updated!=cfg:
                        cfg=updated
                        child.update(cfg,key)
                    reload_at=now+1
                if visible(child.h):
                    child.draw(now-t0)
                deadline=tick(deadline,min(20,cfg['fps']))
        finally:
            if child:
                child.close()
            gpu.close()

def profile(screens):
    main=next((m for m in screens if m.bounds[:2]==(0,0)),screens[0] if screens else None)
    if not main:
        return ''
    w,h=main.wh
    return '_4k' if min(w,h)>=2000 and max(w,h)>=3600 else ('_1440p' if min(w,h)>=1400 else '')

class Preview:
    def __init__(self,gpu,owner,x,y,w,h,tiny=False):
        self.h=create(0x08200000,class_name,'Matrix Rain Preview',0x46000000,
                      x,y,w,h,owner,None,module,None)
        if not self.h:
            raise C.WinError(C.get_last_error())
        self.scale=min(.95,max(.37,w/850.)) if not tiny else max(.35,min(.62,w/620))
        self.s=Surface(gpu,Display('preview',(0,0,w,h),()),781,self.h)
        show(self.h,4)
    def update(self,settings,key):
        cfg=dict(settings,size=settings['size'+key],density=settings['density'+key])
        self.s.layout(781,cfg,self.scale)
    def draw(self,t):
        self.s.render(12.6+t)
    def close(self):
        self.s.close()
        if is_window(self.h):
            destroy(self.h)

def main(args):
    init()
    mode,owner=arguments(args)
    cfg=load()
    saver=Screensaver()
    if mode=="s":
        saver.fullscreen(cfg)
    elif mode=="p":
        saver.miniature(owner,cfg)
    elif mode=="c":
        from options import Settings
        Settings(saver,owner,cfg).run()

def entry():
    try:
        main(sys.argv[1:])
    except Exception:
        try:
            (ROOT/'saver-error.txt').write_text(traceback.format_exc(),encoding='utf8')
        except OSError:
            pass
        if sys.stderr:
            raise
