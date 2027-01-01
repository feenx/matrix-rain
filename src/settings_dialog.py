"""Start menu entry for wallpaper preferences, independent of the running renderer."""
import ctypes as C
from display import api,user,kernel,init,dll,P,I,W,U
from saver import Screensaver
from preferences import DESKTOP,load
from options import Settings,desktopclass

def main():
    init()
    other=api(user,'FindWindowW',P,W,W)(desktopclass,None)
    if other:
        api(user,'ShowWindow',I,P,I)(other,9)
        api(user,'SetForegroundWindow',I,P)(other)
        return
    api(dll('shell32'),'SetCurrentProcessExplicitAppUserModelID',I,W)('MatrixRain.Wallpaper.Settings')
    Settings(Screensaver(),None,load(DESKTOP),wallpaper=True).run()

if __name__=='__main__':
    try:
        main()
    except Exception as error:
        api(user,'MessageBoxW',I,P,W,W,U)(None,str(error),'Matrix Rain Settings',0x10)
