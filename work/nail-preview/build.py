"""Compile a material-only first-person skin variant from the approved SMD."""
import json
import shutil
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(HERE.parent / "tpose-reference/import")]
from compile_body import valve_compile, remove_compiler_provenance
from rebuild_final import sha256, verify_vpk
from vpk import entries, pack_v1
from SourceIO.library.utils.pylib.vtf import VTFFile, TextureFlags, MipFilter, ImageFormat, load_vtf_texture

GAME = Path("D:/steam/steamapps/common/Left 4 Dead 2")
BASE = ROOT / "snapshots/2026-12-14-hud-portrait/Claude_Rochelle_HUD_Portrait.vpk"
SOURCE = ROOT / "snapshots/2026-12-14-motion-fit/source/arms"
QC = ROOT / "release/checkpoints/2026-12-14-motion-fit/v_arms_producer_new.qc"
MODEL = "weapons/arms/v_arms_producer_new"
MAT = "models/claude_rochelle"
OUT = HERE / "Claude_Rochelle_Hand_Material.vpk"


def vtf(path, rgba, kind):
    h,w,_ = rgba.shape
    normal = kind=="normal"
    ramp = kind=="ramp"
    flags = TextureFlags.NORMAL if normal else TextureFlags.SRGB if kind in ("color","ramp") else 0
    packed = VTFFile()
    fmt = ImageFormat.DXT5 if kind=="color" else ImageFormat.BGRA8888
    packed.create_from_data(np.uint8(np.clip(rgba,0,255)+.5).tobytes(),w,h,1,1,1,
                            ImageFormat.RGBA8888,fmt,MipFilter.CATROM,flags,not ramp,not ramp,0,4096,4096)
    if flags:
        packed.set_flag(flags,1)
    if ramp:
        for flag in (TextureFlags.CLAMPS,TextureFlags.CLAMPT,TextureFlags.NOMIP,TextureFlags.NOLOD):
            packed.set_flag(flag,1)
    if normal:
        packed.set_flag(TextureFlags.EIGHTBITALPHA,1)
    packed.set_version(7,4)
    packed.save(str(path))
    buf,width,height,_=load_vtf_texture(path.read_bytes())
    assert (width,height)==(w,h)
    if normal:
        arr=np.frombuffer(buf,np.uint8).reshape(h,w,4)
        assert arr[...,3].max()>150 and arr[...,3].min()<55


def surface(materials):
    raw,w,h,_ = load_vtf_texture((materials/"skin.vtf").read_bytes())
    assert (w,h)==(2048,2048)
    pixels=np.frombuffer(raw,np.uint8).reshape(h,w,4).astype(np.float32)
    # Author relief in the two mirrored hand islands of the supplied body atlas.
    # Coordinates are in texels relative to the top of the hand region.
    y,x=np.mgrid[0:922,0:880].astype(np.float32)
    color=pixels[1126:,:880,:3]
    height=np.zeros_like(x)
    nail=np.zeros_like(x)
    warmth=np.zeros_like(x)
    shade=np.zeros_like(x)

    def oval(cx,cy,rx,ry):
        return np.exp(-((x-cx)/rx)**2-((y-cy)/ry)**2)

    # Tip, root, nail half length, nail half width, and two joint fractions.
    digits=[(322,120,457,250,20,15,(.42,.75)),
            (127,176,305,278,18,12,(.33,.64)),
            (67,331,274,326,18,12,(.32,.64)),
            (102,422,287,390,17,11,(.32,.64)),
            (193,543,333,440,15,9,(.32,.64))]
    for cx,cy,bx,by,long,wide,bends in digits:
        dx,dy=bx-cx,by-cy
        length=np.hypot(dx,dy)
        u=((x-cx)*dx+(y-cy)*dy)/length
        v=((y-cy)*dx-(x-cx)*dy)/length
        radius=(np.abs(u/long)**2.5+np.abs(v/wide)**2.5)**.4
        plate=np.clip((1.08-radius)*5,0,1)
        nail=np.maximum(nail,plate)
        height+=1.7*np.maximum(1-radius**2,0)**1.45-.31*np.exp(-((radius-1.05)/.13)**2)
        shade+=.7*np.exp(-((radius-1.05)/.145)**2)
        warmth+=np.exp(-(u/44)**2-(v/30)**2)
        for fraction in bends:
            k=u-length*fraction
            warmth+=.52*np.exp(-(k/22)**2-(v/26)**2)
            height+=.50*np.exp(-(k/12)**2-(v/19)**2)
            for offset in (-3.4,2.2):
                arc=k-offset+.009*v*v
                crease=np.exp(-(arc/1.75)**2-(v/14)**2)
                height-=.25*crease
                shade+=.44*crease
        warmth+=.47*oval(bx,by,34,27)
    # Finger pads, palm folds, and contact shading at the webbing.
    for cx,cy,bx,by in [(354,546,421,637),(622,426,528,584),(729,480,590,628),
                         (778,615,625,675),(751,761,620,749)]:
        warmth+=.85*oval(cx,cy,36,36)
        dx,dy=bx-cx,by-cy
        length=np.hypot(dx,dy)
        u=((x-cx)*dx+(y-cy)*dy)/length
        v=((y-cy)*dx-(x-cx)*dy)/length
        for t in (.31,.64):
            fold=np.exp(-((u-length*t-.007*v*v)/2.2)**2-(v/18)**2)
            height-=.31*fold
            shade+=.6*fold
            warmth+=.37*np.exp(-((u-length*t)/19)**2-(v/23)**2)
    for a,b,c,start,end in ((.001, .13,624,427,612),(.002,-.28,711,441,631),(.004,.47,726,385,525)):
        distance=y-(a*(x-516)**2+b*(x-516)+c)
        edge=np.clip(np.minimum(x-start,end-x)/28,0,1)
        fold=np.exp(-(distance/2.9)**2)*edge
        height-=.29*fold
        shade+=.43*fold
    for cx,cy in [(286,224),(249,270),(248,376),(281,441),(423,576),(582,551),(651,609),(651,704)]:
        shade+=.85*oval(cx,cy,27,23)
    # Keep the art's highlights and pink undertones distinct in overbright maps.
    skin_mask=np.clip((pixels[1126:,:880,3]-10)/190,0,1)
    color *= np.array([.975,.938,.925],np.float32)
    color -= (warmth*skin_mask)[...,None]*np.array([4,23,21])
    color -= (shade*skin_mask)[...,None]*np.array([20,33,32])
    color[:] = color*(1-nail[...,None]*.78)+np.array([250,185,171])*nail[...,None]*.78
    # Coated pink bed, opaline sidewall and a translucent-looking ivory free edge.
    def smooth(z):
        z=np.clip(z,0,1)
        return z*z*(3-2*z)
    for cx,cy,bx,by,long,wide,_ in digits:
        dx,dy=bx-cx,by-cy
        size=np.hypot(dx,dy)
        u=(((x-cx)*dx+(y-cy)*dy)/size-1.1)/(long*.91)
        v=((y-cy)*dx-(x-cx)*dy)/size/(wide*.93)
        r=(abs(u)**2.6+abs(v)**2.6)**(1/2.6)
        m=smooth((1.1-r)/.22)
        def blend(a,b,t):return a+(np.float32(b)-a)*t[...,None]
        bed=blend(np.float32([252,189,202]),[236,145,164],smooth((u+.75)/1.65))
        bed=blend(bed,[222,209,248],.52*smooth((r-.48)/.56))
        bed=blend(bed,[255,235,232],.9*smooth((-.49-u+.14*v*v)/.4))
        bed=blend(bed,[255,228,244],.30*np.exp(-((v+.36+.07*u)**2/.045+u*u/.74)))
        color[:]=blend(color,bed,m)
        height+=.42*np.maximum(1-r*r,0)**1.8-.09*np.exp(-((r-1)/.14)**2)
    pixels[:,:,3]=255
    vtf(materials/"view_hands.vtf",pixels,"color")
    # Half-size tangent normals and specular controls use exactly the same UVs.
    small=height.reshape(461,2,440,2).mean(axis=(1,3))
    gy,gx=np.gradient(small,2.0)
    length=np.sqrt(1+gx*gx+gy*gy)
    normal=np.empty((1024,1024,4),np.float32)
    normal[:]=[128,128,255,28]
    area=normal[563:,:440]
    area[:,:,0]=127.5*(1-gx/length)
    area[:,:,1]=127.5*(1-gy/length)
    area[:,:,2]=127.5*(1+1/length)
    gloss=nail.reshape(461,2,440,2).mean(axis=(1,3))
    area[:,:,3]=30+gloss*223
    vtf(materials/"view_hands_normal.vtf",normal,"normal")
    exponent=np.zeros((512,512,4),np.float32)
    exponent[:]=[14,0,0,255]
    exponent[282:,:220,0]+=97*gloss[1:].reshape(230,2,220,2).mean(axis=(1,3))
    vtf(materials/"view_hands_exp.vtf",exponent,"exponent")

if __name__=='__main__':
    from tempfile import TemporaryDirectory
    BASE=HERE.parent/'forearm-twist/Claude_Rochelle_Twist.vpk'
    OUT=HERE/'Claude_Rochelle_Rose_Pearl.vpk'
    assert sha256(BASE)=='4c5de8bf2ee6d99f7c3d7971f3c61633dbbe644846a3a6303074a58acdd7468f'
    before={}
    with TemporaryDirectory(dir=HERE) as temp:
        folder=Path(temp)
        for name,crc,pre,file,off,size in entries(BASE):
            with file.open('rb') as f:
                f.seek(off);data=pre+f.read(size)
            assert zlib.crc32(data)==crc
            before[name]=crc
            dst=folder/name;dst.parent.mkdir(exist_ok=True,parents=True);dst.write_bytes(data)
        surface(folder/'materials'/MAT)
        pack_v1(folder,list(before),OUT)
    after={n:c for n,c,*_ in entries(OUT)}
    changed=sorted(n for n in before if before[n]!=after[n])
    assert before.keys()==after.keys() and set(changed)=={f'materials/{MAT}/view_hands{suffix}.vtf' for suffix in ('','_normal','_exp')}
    count=verify_vpk(OUT,{'vpk_entry_crc32':{n:f'{c:08x}' for n,c in after.items()}},approved=True)
    res=dict(sha256=sha256(OUT),base=sha256(BASE),changed=changed,entries=count)
    print(res);(HERE/'validation.json').write_text(json.dumps(res,indent=2))

