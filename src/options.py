"""Shared Win32 settings for Matrix Rain's wallpaper and screen saver."""
import ctypes as C
import time
from display import (P,I,U,L,W,api,user,dll,rect,bounds,ref,size,RECT,displays,is_window)
from desktop import proc_type,default,create,destroy,module,position,is_iconic
from saver import register,profile,Engine,Preview,message,show,foreground,tick
from preferences import load,save,DESKTOP,SAVE,ASSETS,LIMITS

gdi=dll("gdi32")
common=dll("comctl32")
focus=api(user,'SetFocus',P,P)
settext=api(user,'SetWindowTextW',I,P,W)
dialog_key=api(user,'IsDialogMessageW',I,P,P)
font=api(gdi,"CreateFontW",P,I,I,I,I,I,U,U,U,U,U,U,U,U,W)
delete=api(gdi,'DeleteObject',I,P)
setbg=api(gdi,'SetBkColor',U,P,U)
setfg=api(gdi,'SetTextColor',U,P,U)
brush=api(gdi,'CreateSolidBrush',P,U)
winclass='MatrixRain.ScreenSaver.Settings'
desktopclass='MatrixRain.Wallpaper.Settings'
profiles=['','_1440p','_4k']
base_color=0xFAFAFA
dark=0x201E1A
gray=0x685E58
green=0x426300

class Settings:
    def __init__(self,saver,owner,cfg,wallpaper=False):
        self.saver=saver
        self.owner=owner
        self.wallpaper=wallpaper
        self.target=DESKTOP if wallpaper else SAVE
        self.window_class=desktopclass if wallpaper else winclass
        self.icons=[]
        self.cfg=cfg.copy()
        self.pending=True
        self.h=None
        self.preview=None
        self.fatal=None
        self.screens=displays()
        self.key=profile(self.screens)
        self.colors={}
        self.controls={}
        self.sliders={}
        self.brush=brush(base_color)
        self.objects=[self.brush]
        @proc_type
        def handle(h,msg,w,l):
            try:
                if msg==0x10 or msg==0x16:
                    self.pending=False
                    return 0
                if msg==0x138: # WM_CTLCOLORSTATIC
                    setbg(w,base_color)
                    setfg(w,self.colors.get(l,dark))
                    return self.brush
                if msg==0x111:
                    ident=w&65535
                    if ident==120 and w>>16==1:
                        idx=message(l,0x147,0,0)
                        if 0<=idx<3:
                            self.key=profiles[idx]
                            self.refresh()
                    elif ident==1:
                        self.commit()
                    elif ident==2:
                        self.pending=False
                    elif ident==3:
                        other=load(SAVE if self.wallpaper else DESKTOP)
                        self.cfg.update({k:other[k] for k in LIMITS})
                        self.refresh()
                    elif ident==5:
                        self.cfg['pause_when_covered']=bool(message(l,0xf0,0,0))
                    return 0
                if msg==0x114 and l in self.sliders:
                    key,label,unit,step=self.sliders[l]
                    value=message(l,0x400,0,0)
                    self.cfg[self.option(key)]=round(value/step,3) if step>1 else int(value)
                    settext(label,str(value)+unit)
                    self.preview.update(self.cfg,self.key)
                    return 0
                if msg==0x2e0 and self.h:
                    area=C.cast(l,C.POINTER(RECT)).contents
                    position(h,None,area.left,area.top,0,0,0x15)
                    return 0
            except Exception as exc:
                self.fatal=exc
                self.pending=False
                return 0
            return default(h,msg,w,l)
        self.proc=handle

    def commit(self):
        try:
            save(self.cfg,self.target)
        except OSError as error:
            api(user,'MessageBoxW',I,P,W,W,U)(self.h,str(error),"Matrix Rain",0x10)
            return
        self.pending=False

    def keyboard(self,msg):
        if msg.message==0x0100 and msg.wParam in (13,27):
            if message(self.controls[120],0x157,0,0): # drop-down open
                return False
            if msg.wParam==13 and msg.hWnd in (self.controls[2],self.controls[3]):
                message(msg.hWnd,0xf5,0,0)
            elif msg.wParam==13:
                self.commit()
            else:
                self.pending=False
            return True
        return bool(dialog_key(self.h,ref(msg)))

    def option(self,k):
        return k+self.key if k in ('size','density') else k

    def refresh(self):
        for hwnd,(k,val,unit,mult) in self.sliders.items():
            current=self.option(k)
            lo,hi,_=LIMITS[current]
            message(hwnd,0x407,0,round(lo*mult))
            message(hwnd,0x408,1,round(hi*mult))
            number=round(self.cfg[current]*mult)
            message(hwnd,0x405,1,number)
            settext(val,str(number)+unit)
        if self.wallpaper:
            message(self.controls[5],0xf1,int(self.cfg['pause_when_covered']),0)
        self.preview.update(self.cfg,self.key)

    def px(self,n):
        return int(n*self.scale+.5)
    def child(self,kind,text,ident,styles,x,y,w,h,ft=None):
        window=create(0,kind,text,0x50000000|styles,self.px(x),self.px(y),self.px(w),self.px(h),
                      self.h,ident,module,None)
        if not window:
            raise C.WinError(C.get_last_error())
        message(window,0x30,ft or self.normal,1)
        if ident:
            self.controls[ident]=window
        return window

    def label(self,text,x,y,width,color=dark,bold=False,right=False):
        v=self.child('STATIC',text,0,0x280|(2 if right else 0),x,y,width,24,
                     self.strong if bold else self.normal)
        self.colors[v]=color
        return v

    def slider(self,k,caption,ident,y,unit='%',factor=100):
        self.label(caption,22,y,125)
        ctrl=self.child('msctls_trackbar32','',ident,0x10010,151,y,258,25)
        value=self.label('',411,y,75,green,True,True)
        self.sliders[ctrl]=(k,value,unit,factor)
        lo,hi,_=LIMITS[k]
        message(ctrl,0x407,0,round(lo*factor))
        message(ctrl,0x408,1,round(hi*factor))
        message(ctrl,0x415,0,5 if factor==100 else (1 if k=='fps' else 10))
        message(ctrl,0x414,0,10 if factor==100 else (5 if k=='fps' else 50))

    def setup(self,gpu):
        api(common,'InitCommonControlsEx',I,P)(ref((U*2)(8,0x4004)))
        cursor=api(user,"LoadCursorW",P,P,P)(None,32512)
        register(self.window_class,self.proc,self.brush,cursor)
        screen=next((s for s in self.screens if s.bounds[:2]==(0,0)),self.screens[0])
        if self.owner:
            l,t,r,b=bounds(self.owner)
            for s in self.screens:
                a,c,d,e=s.bounds
                if a<=(l+r)/2<d and c<=(t+b)/2<e:
                    screen=s
        l,t,r,b=screen.work
        dpi=api(user,"GetDpiForWindow",U,P)(self.owner) if self.owner else api(user,"GetDpiForSystem",U)()
        cy=584 if self.wallpaper else 558
        self.scale=min((dpi or 96)/96,(b-t-82)/cy,(r-l-42)/508)
        self.normal=font(-self.px(14),0,0,0,400,0,0,0,1,0,0,5,0,'Segoe UI')
        self.strong=font(-self.px(14),0,0,0,600,0,0,0,1,0,0,5,0,'Segoe UI')
        self.objects.extend([self.normal,self.strong])
        style=0x02c80000
        client=RECT(0,0,self.px(508),self.px(cy))
        api(user,'AdjustWindowRectExForDpi',I,P,U,I,U,U)(ref(client),style,0,1,dpi or 96)
        w,h=client.right-client.left,client.bottom-client.top
        title="Wallpaper settings" if self.wallpaper else "Screen saver settings"
        self.h=create(1,self.window_class,"Matrix Rain  \u00b7  "+title,style,
                      (l+r-w)//2,(t+b-h)//2,w,h,self.owner,None,module,None)
        if not self.h:
            raise C.WinError(C.get_last_error())
        for slot,pixels in enumerate((16,32)):
            n=self.px(pixels)
            icon=api(user,"LoadImageW",P,P,W,U,I,I,U)(None,str(ASSETS/'MatrixRain.ico'),1,n,n,0x10)
            if icon:
                message(self.h,0x80,slot,icon)
                self.icons.append(icon)
        self.preview=Preview(gpu,self.h,0,0,self.px(508),self.px(128))
        self.label("Animation",22,142,130,green,True)
        self.label("Wallpaper only" if self.wallpaper else "Screen saver only",248,142,238,gray,False,True)
        self.slider("speed","Fall speed",101,175)
        self.slider("brightness","Brightness",102,210)
        self.slider("fps","Frame rate",103,245," fps",1)
        self.slider("highlight_nits","HDR highlights",104,280," nits",1)
        self.child("STATIC","",0,0x10,22,320,464,2)
        self.label("Display profile",22,337,138,green,True)
        combo=self.child('COMBOBOX','',120,0x210103,155,337,170,145)
        for text in ("1080p","1440p","4K"):
            buf=C.create_unicode_buffer(text)
            message(combo,0x143,0,C.addressof(buf))
        message(combo,0x14e,profiles.index(self.key),0)
        self.slider("size","Text size",105,375)
        self.slider("density","Rain density",106,410)
        self.label("Each display uses the profile for its resolution.",22,449,464,gray)
        if self.wallpaper:
            self.child("BUTTON","Pause when a window covers the display",5,0x10003,22,478,464,26)
        self.child("STATIC","",0,0x10,22,cy-69,464,2)
        self.child("BUTTON","Use screen saver settings" if self.wallpaper else "Use wallpaper settings",
                   3,0x10000,22,cy-53,209,32)
        self.child("BUTTON","OK",1,0x10001,302,cy-53,86,32)
        self.child("BUTTON","Cancel",2,0x10000,398,cy-53,88,32)
        self.refresh()
        self.preview.draw(0.)
        show(self.h,5)
        foreground(self.h)
        focus(self.controls[101])

    def run(self):
        gpu=Engine()
        try:
            self.setup(gpu)
            deadline=start=time.perf_counter()
            while self.pending and not self.saver.quit and is_window(self.h):
                self.saver.pump(self)
                if self.owner and not is_window(self.owner):
                    break
                if not is_iconic(self.h):
                    self.preview.draw(time.perf_counter()-start)
                deadline=tick(deadline,min(30,self.cfg['fps']))
            if self.fatal:
                raise self.fatal
        finally:
            if self.preview:
                self.preview.close()
            gpu.close()
            if self.h and is_window(self.h):
                destroy(self.h)
            for icon in self.icons:
                api(user,'DestroyIcon',I,P)(icon)
            for o in self.objects:
                delete(o)
