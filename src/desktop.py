"""Host the render surfaces strictly below Explorer's desktop icon view."""
import os
import time
from display import (
    C,P,I,U,L,W,POINT,RECT,MSG,api,dll,user,kernel,guid,ref,size,
    find,children,get_next,get_style,visible,is_window,get_rect,cls,bounds
)

proc_type=C.WINFUNCTYPE(L,P,U,L,L)
class WindowClass(C.Structure):
    _fields_=[('cbSize',U),('style',U),('proc',proc_type),('extraClass',I),('extraWindow',I),
              ('instance',P),('icon',P),('cursor',P),('brush',P),('menu',W),('cls',W),('small',P)]

default=api(user,'DefWindowProcW',L,P,U,L,L)
create=api(user,'CreateWindowExW',P,U,W,W,U,I,I,I,I,P,P,P,P)
destroy=api(user,'DestroyWindow',I,P)
position=api(user,'SetWindowPos',I,P,P,I,I,I,I,U)
get_parent=api(user,'GetParent',P,P)
screen_to_client=api(user,'ScreenToClient',I,P,P)
module=api(kernel,'GetModuleHandleW',P,W)(None)
dwm_attr=api(dll('dwmapi'),'DwmGetWindowAttribute',I,P,U,P,U)
is_iconic=api(user,'IsIconic',I,P)
send=api(user,'SendMessageTimeoutW',L,P,U,L,L,U,U,P)
peek=api(user,'PeekMessageW',I,P,P,U,U,U)
dispatch=api(user,'DispatchMessageW',L,P)
name="MatrixRain.Desktop"

class Session:
    power=True
    awake=True
    unlocked=True
    quit=False
    refresh=False
    def __init__(self):
        @proc_type
        def proc(hwnd,msg,w,l):
            if msg==0x84: # WM_NCHITTEST
                return -1
            if msg==0x21:
                return 3 # MA_NOACTIVATE
            if msg==0x218:
                if w==0x8013 and l:
                    self.power=bool(U.from_address(l+20).value)
                elif w==4:
                    self.awake=False
                elif w in (7,18):
                    self.awake=True
                    self.refresh=True
                return 1
            if msg==0x2b1 and w in (7,8):
                self.unlocked=(w==8)
                return 0
            if msg==0x7e:
                self.refresh=True
            if msg==0x11:
                return 1
            if msg==0x16 and w:
                self.quit=True
            if msg==0x10:
                self.quit=True
                return 0
            return default(hwnd,msg,w,l)
        self.callback=proc
        wc=WindowClass(size(WindowClass),0,proc,0,0,module,None,None,None,None,name,None)
        if not api(user,"RegisterClassExW",U,P)(ref(wc)):
            raise C.WinError(C.get_last_error())
        # Hidden message receiver. No app window, tray icon or hotkey.
        self.events=create(0x08000080,name,"Matrix Rain",0x80000000,0,0,0,0,None,None,module,None)
        if not self.events:
            raise C.WinError(C.get_last_error())
        self.wts=dll("wtsapi32")
        api(self.wts,"WTSRegisterSessionNotification",I,P,U)(self.events,0)
        self.notification=api(user,"RegisterPowerSettingNotification",P,P,P,U)(
            self.events,guid("6fe69556-704a-47a0-8f24-c28d936fda47"),0)
        self.msg=MSG()
        self.can_draw=True

    def pump(self):
        while peek(ref(self.msg),None,0,0,1):
            if self.msg.message==0x12:
                self.quit=True
            dispatch(ref(self.msg))
        self.can_draw=self.power and self.awake and self.unlocked

    def close(self):
        if self.notification:
            api(user,"UnregisterPowerSettingNotification",I,P)(self.notification)
        api(self.wts,"WTSUnRegisterSessionNotification",I,P)(self.events)
        destroy(self.events)

def shell():
    # New Windows 11 shell: DefView and the wallpaper WorkerW are siblings.
    # Older layouts: Explorer provides an empty WorkerW below the icon host.
    prog=find(None,None,"Progman",None)
    if not prog:
        raise RuntimeError("Explorer is starting")
    def locate():
        view=find(prog,None,"SHELLDLL_DefView",None)
        back=find(prog,None,"WorkerW",None)
        if view and back and get_style(prog,-20)&0x00200000:
            return prog,view,back
        for top in children(None):
            if find(top,None,"SHELLDLL_DefView",None):
                wall=find(None,top,"WorkerW",None)
                if wall and visible(wall) and not find(wall,None,"SHELLDLL_DefView",None):
                    return wall,None,wall
        return None
    host=locate()
    if not host:
        result=L()
        for wp,lp in ((13,0),(13,1),(0,0)):
            send(prog,0x052c,wp,lp,2,500,ref(result))
            host=locate()
            if host:
                break
    if not host:
        raise RuntimeError("Waiting for Explorer wallpaper host")
    return host

class Window:
    def __init__(self,host,screen):
        self.parent,self.icons,self.back=host
        x,y,r,b=screen.bounds
        location=POINT(x,y)
        if not screen_to_client(self.parent,ref(location)):
            raise RuntimeError("Desktop coordinate mapping failed")
        self.geometry=(location.x,location.y,r-x,b-y)
        # DirectComposition supplies the content. Avoid an extra GDI redirection surface.
        self.handle=create(0x082000a0,name,"Matrix Rain "+screen.name,
            0x46000000,*self.geometry,self.parent,None,module,None)
        if not self.handle:
            raise C.WinError(C.get_last_error())

    def show(self):
        if not position(self.handle,self.icons,*self.geometry,0x50):
            raise C.WinError(C.get_last_error())

    def valid(self,screen):
        if not is_window(self.handle) or not is_window(self.back):
            return False
        if get_parent(self.handle)!=self.parent or bounds(self.handle)!=screen.bounds:
            return False
        if self.icons:
            if not is_window(self.icons):
                return False
            stack=list(children(self.parent))
            if not all(h in stack for h in (self.icons,self.handle,self.back)):
                return False
            if not stack.index(self.icons)<stack.index(self.handle)<stack.index(self.back):
                self.show()
        return True

    def close(self):
        if self.handle and is_window(self.handle):
            destroy(self.handle)
        self.handle=None

def covered(screens):
    # Test only top-level visible, non-cloaked, opaque windows. No titles or screen content.
    paused=set()
    area=RECT()
    for h in children(None):
        if not visible(h) or is_iconic(h) or not get_rect(h,ref(area)):
            continue
        for s in screens:
            if s.name in paused:
                continue
            l,t,r,b=s.work
            if area.left>l+2 or area.top>t+2 or area.right<r-2 or area.bottom<b-2:
                continue
            if cls(h) in ("WorkerW","Progman","Shell_TrayWnd","Shell_SecondaryTrayWnd","Windows.UI.Core.CoreWindow"):
                continue
            if get_style(h,-20)&0x80020: # layered windows or click-through overlays
                continue
            cloaked=U()
            dwm_attr(h,14,ref(cloaked),size(cloaked))
            if not cloaked.value:
                paused.add(s.name)
        if len(paused)==len(screens):
            break
    return paused
