"""Shared validation for two independent settings files."""
import json
import math
import os
from pathlib import Path

ROOT=Path(os.environ["LOCALAPPDATA"])/"MatrixRain"
ROOT.mkdir(exist_ok=True)
ASSETS=Path(__file__).resolve().parent
SAVE=ROOT/"screen-saver.json"
DESKTOP=ROOT/"settings.json"
LIMITS={'speed':(.25,2.5,1.),'brightness':(.15,1.35,1.),'fps':(12,60,30),
        'highlight_nits':(100,900,500),'size':(.55,2,1.),'density':(.5,1.5,1.),
        'size_1440p':(.45,2,.85),'density_1440p':(.5,1.5,.95),
        'size_4k':(.35,2,.70),'density_4k':(.5,1.5,.90)}

def raw(file):
    try:
        data=json.loads(file.read_text(encoding="utf-8-sig"))
    except (OSError,ValueError):
        return {}
    return data if isinstance(data,dict) else {}

def load(file=SAVE):
    data=raw(file)
    out={}
    for key,(lo,hi,default) in LIMITS.items():
        x=data.get(key,default)
        out[key]=max(lo,min(hi,x)) if isinstance(x,(float,int)) and math.isfinite(x) else default
    if file==DESKTOP:
        out['pause_when_covered']=data.get('pause_when_covered',True) is not False
    return out

def save(cfg,file=SAVE):
    # Retain unrelated keys and only persist controls for the chosen mode.
    data=raw(file)
    data.update({k:cfg[k] for k in LIMITS})
    if file==DESKTOP:
        data['pause_when_covered']=cfg['pause_when_covered']
    tmp=file.with_suffix('.%d.tmp'%os.getpid())
    tmp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    tmp.replace(file)
