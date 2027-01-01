"""Draw the Start menu icon at native Windows icon sizes."""
import struct,math,zlib
from pathlib import Path
def chunk(typ,data):
    return struct.pack('>I',len(data))+typ+data+struct.pack('>I',zlib.crc32(typ+data))
def make(n):
    w=bytearray()
    for j in range(n):
        w.append(0)
        for i in range(n):
            x,y=(i+.5)/n,(j+.5)/n
            dist=math.hypot(max(0,abs(x-.5)-.255),max(0,abs(y-.5)-.255))
            a=max(0,min(255,round(((.215-dist)*n+.5)*255)))
            k=max(0,min(4,round((x-.5)/.155)+2))
            dx=abs(x-(.5+(k-2)*.155))
            dy=(.54,.75,.385,.815,.585)[k]-y
            jn=round(dy/.144)
            cy=dy-.144*jn
            delta=math.hypot(max(0,dx-.027),max(0,abs(cy)-.037))-.020
            f=max(0,min(1,.5-delta*n)) if 0<=jn and y>.14 else 0.
            f*=max(0,min(1,(y-.14)*n+.5))
            shine=math.exp(-((dx/.069)**2+(dy/.083)**2))
            if jn==0:
                col=(205,255,224) if k in (1,3) else (69,252,139)
            else: col=(0,228*.64**(jn-1),102*.65**(jn-1))
            bg=(4+shine*12,24+65*shine+9*(1-y),18+35*shine)
            w.extend([int(a0*f+b0*(1-f)) for a0,b0 in zip(col,bg)]+[a])
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(w,9))+chunk(b'IEND',b'')
icons=[(n,make(n)) for n in [16,20,24,32,40,48,64,96,128,256]]
head=struct.pack('<HHH',0,1,len(icons))
pos=len(head)+len(icons)*16
for n,data in icons:
    head+=struct.pack('<BBBBHHII',n%256,n%256,0,0,1,32,len(data),pos)
    pos+=len(data)
root=Path(__file__).resolve().parent.parent/'src'
(root/'MatrixRain.ico').write_bytes(head+b''.join(data for n,data in icons))
