"""Matrix Rain for Windows. No console, taskbar window, hotkey or tray UI."""
import ctypes as C
import json
import os
import sys
import time
import traceback
import zlib

from display import api,kernel,P,I,U,init,monitors,displays,bounds
from desktop import Session,Window,shell,covered
from renderer import Engine,Surface
from preferences import load,ROOT,DESKTOP

CONFIG=DESKTOP
STATUS=ROOT/'status.json'

def status(state,**data):
    try:
        data.update(state=state,pid=os.getpid(),timestamp=time.strftime("%Y-%m-%d %H:%M:%S"))
        temp=ROOT/'status.tmp'
        temp.write_text(json.dumps(data,indent=2),encoding='utf8')
        temp.replace(STATUS)
    except OSError:
        pass

def settings():
    return load(CONFIG)

def run(session):
    windows=[]
    surfaces=[]
    gpu=None
    try:
        config=settings()
        screens=displays()
        if not screens:
            raise RuntimeError("Waiting for a display")
        host=shell()
        gpu=Engine()
        layout={s.name:(s.bounds,s.work) for s in screens}
        for i,s in enumerate(screens):
            window=Window(host,s)
            windows.append(window)
            seed=781 if i==0 else zlib.crc32(s.name.encode('utf8'))%900000+113
            surf=Surface(gpu,s,seed,window.handle,config)
            surfaces.append(surf)
            surf.t=12.6
            surf.render(surf.t)
        for w in windows:
            w.show()
        interval=1./config['fps']
        last=time.perf_counter()
        start=last
        deadline=last
        verify=last+1.15
        next_check=last+.40
        next_layout=last+2.
        active=True
        reported=False
        session.refresh=False
        while not session.quit:
            session.pump()
            now=time.perf_counter()
            if session.refresh:
                return
            if now>=next_layout:
                next_layout=now+2.
                if not gpu.current() or layout!={s.name:(s.bounds,s.work) for s in monitors().values()}:
                    return
                if not all(w.valid(s) for w,s in zip(windows,screens)):
                    return
                updated=settings()
                if config!=updated:
                    for surf in surfaces:
                        surf.layout(surf.seed,updated)
                    config=updated
                    interval=1./config['fps']
                    reported=False
                    next_check=now
            if now>=next_check:
                next_check=now+.55
                blocked=covered(screens) if config["pause_when_covered"] and session.can_draw else set()
                for surf in surfaces:
                    surf.paused=surf.screen.name in blocked
                active=any(not s.paused for s in surfaces)
            if not reported and now>=verify:
                if not all(w.valid(s) for w,s in zip(windows,screens)):
                    raise RuntimeError("Explorer layout changed during attachment")
                status("attached",fps_limit=config['fps'],checked_after_seconds=round(now-start,2),
                       screens=[dict(display=s.screen.name,rect=bounds(w.handle),hwnd=w.handle,
                            mode="FP16 scRGB HDR" if s.screen.hdr else "sRGB SDR",
                            reference_white_nits=s.screen.white,display_peak_nits=s.screen.peak,
                            grid_scale=s.grid_scale,stream_density=s.density,
                            frames_at_check=s.frames,paused_at_check=s.paused or not session.can_draw)
                                for w,s in zip(windows,surfaces)])
                reported=True
            if session.can_draw and active:
                step=min(.075,max(0.,now-last))
                for s in surfaces:
                    if not s.paused:
                        s.t+=step
                        s.render(s.t)
                deadline+=interval
                if deadline<now:
                    deadline=now+interval
                time.sleep(max(0.,deadline-time.perf_counter()))
            else:
                time.sleep(.22)
                deadline=time.perf_counter()
            last=now
    finally:
        for surf in surfaces:
            surf.close()
        if gpu:
            gpu.close()
        for w in windows:
            w.close()

def main():
    mutex=api(kernel,"CreateMutexW",P,P,I,C.c_wchar_p)(None,0,"Local\\MatrixRain.Desktop.1")
    if not mutex or C.get_last_error()==183:
        return
    try:
        init()
        session=Session()
        try:
            failures=0
            while not session.quit:
                began=time.monotonic()
                try:
                    run(session)
                    failures=0
                except Exception:
                    failures=1 if time.monotonic()-began>15 else failures+1
                    if failures<=4:
                        status("waiting",error=traceback.format_exc())
                # Recover after display hotplug, graphics driver reset or an Explorer restart.
                if failures>=12:
                    status("stopped",error="Could not attach to the desktop after repeated attempts.")
                    break
                for _ in range(min(100,2**min(failures+1,7))):
                    session.pump()
                    if session.quit:
                        break
                    time.sleep(.10)
        finally:
            session.close()
    finally:
        api(kernel,"CloseHandle",I,P)(mutex)

if __name__=="__main__":
    try:
        main()
    except Exception:
        status("error",error=traceback.format_exc())
        if sys.stderr:
            raise
