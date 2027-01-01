"""Build a local phosphor texture from installed Japanese and Latin typefaces.
The wallpaper uses only the finished texture. No font files are copied."""
import ctypes as C
import zlib
import os
from pathlib import Path
from display import dll,api,P,I,U,W,ref

kana = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン"
marks = "日月田目山川千十下上下大木天口力正水火士米中工王人耳光文字本入"
latin = "012345678901234567890123456789ZXNORMSTUA+=:<>-#/|"
letters = (kana+latin+marks+"イオネリロ")[:128]
assert len(letters)==128
tile = 64
w,h = tile*16,tile*8
def raster():
    g = dll('gdi32')
    dc = api(g,'CreateCompatibleDC',P,P)(None)
    S = 160
    header = (I*11)(40,S,-S,1+(32<<16))
    data=P()
    bmp = api(g,'CreateDIBSection',P,P,P,U,P,P,U)(dc,ref(header),0,ref(data),None,0)
    select=api(g,'SelectObject',P,P,P)
    old_bitmap=select(dc,bmp)
    font=api(g,'CreateFontW',P,I,I,I,I,I,U,U,U,U,U,U,U,U,W)
    jpn=font(-128,0,0,0,540,0,0,0,128,0,0,4,0,"MS Gothic")
    eng=font(-130,0,0,0,460,0,0,0,1,0,0,4,0,"Consolas")
    previous=select(dc,jpn)
    index=C.c_ushort()
    count=api(g,'GetGlyphIndicesW',U,P,W,I,P,U)(dc,kana[0],1,ref(index),1)
    available=count==1 and index.value not in (0,65535)
    api(g,'SetTextColor',U,P,U)(dc,0xffffff)
    api(g,'SetBkMode',I,P,I)(dc,1)
    out=api(g,'TextOutW',I,P,I,I,W,I)
    img=bytearray(w*h)
    for n,char in enumerate(letters):
        if not available and not char.isascii():
            char=latin[n%len(latin)]
        select(dc,eng if char.isascii() else jpn)
        C.memset(data,0,4*S*S)
        out(dc,10,2,char,1)
        g.GdiFlush()
        raw=C.string_at(data,S*S*4)[::4]
        ys=[i//S for i,v in enumerate(raw) if v]
        xs=[i%S for i,v in enumerate(raw) if v]
        x0,y0=min(xs),min(ys)
        sx,sy=max(xs)-x0+1,max(ys)-y0+1
        tw=round(max(4,min(19, sx * (.245 if char.isascii() else .172))))
        th=round(max(4,min(28,sy * (.308 if char.isascii() else .240))))
        if char in '10': tw=14
        if char.isdigit(): th=26
        for y in range(th):
            for x in range(tw):
                v=0
                for yy in range(5):
                    row=(y0+int((y+.1+.2*yy)*sy/th))*S
                    for xx in range(5):
                        v+=raw[row+x0+int((x+.1+.2*xx)*sx/tw)]
                u=(n%16)*tile+(tile-tw)//2+(x if char in marks else tw-1-x)
                j=(n//16)*tile+(tile-th)//2+y
                img[j*w+u]=min(255,round(v/25*1.12))
    select(dc,previous)
    select(dc,old_bitmap)
    for p in [eng,jpn,bmp]:
        api(g,'DeleteObject',I,P)(p)
    api(g,'DeleteDC',I,P)(dc)
    return img

def blur(src,r):
    # Three box kernels approximate the optical spread around the bright strokes.
    a=src
    for _ in range(3):
        for width,height in [(w,h),(h,w)]:
            b=bytearray(w*h)
            div=2*r+1
            for j in range(height):
                line=a[j*width:(j+1)*width]
                s=sum(line[:r])
                for i in range(width):
                    if i+r<width: s+=line[i+r]
                    if i>r: s-=line[i-r-1]
                    b[i*height+j]=(s+r)//div
            a=b
    return a

def make():
    a=raster()
    rgba=bytearray(4*w*h)
    rgba[0::4]=a
    for channel,r in enumerate([1,3,7],1):
        rgba[channel::4]=blur(a,r)
    return zlib.compress(rgba,9)

def cached():
    from preferences import ROOT
    path=ROOT/'glyphs-v1.bin'
    try:
        data=zlib.decompress(path.read_bytes())
        if len(data)==w*h*4:
            return data
    except (OSError,zlib.error):
        pass
    compressed=make()
    tmp=path.with_suffix('.%d.tmp'%os.getpid())
    tmp.write_bytes(compressed)
    tmp.replace(path)
    return zlib.decompress(compressed)

if __name__=='__main__':
    cached()
