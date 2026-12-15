import sys,json,zlib
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'smooth-hands')]
from paired import base,border,read
from build import sha256,entries,pack_v1,verify_vpk,vtf,load_vtf_texture
OUT=HERE/'Claude_Rochelle_Rose_Pearl_Blend.vpk'
key='materials/models/claude_rochelle/view_hands.vtf'
assert sha256(base)=='146d9122348188fe461340d8e454d269eaa331f392bc28d3a4c5db1d66df72dc'
# Reconstruct the uncompressed skin colour before DXT encoding.
import build
def capture(path,rgba,kind):
 if kind=='color':global original;original=rgba.copy()
build.vtf=capture
def samples():
 both=[]
 for (a,b,c,d),pos in border():
  n=max(1,int(np.ceil(max(np.linalg.norm(b-a),np.linalg.norm(c-d))*2)))
  t=(np.arange(n)[:,None]+.5)/n
  both.append(np.stack([a+(b-a)*t,c+(d-c)*t],1))
 return np.concatenate(both)
uv=samples()
def fetch(img,p):
 x,y=p[...,0],p[...,1];i=x.astype(int);j=y.astype(int)
 dx=(x-i)[...,None];dy=(y-j)[...,None]
 return ((1-dx)*img[j,i]+dx*img[j,i+1])*(1-dy)+((1-dx)*img[j+1,i]+dx*img[j+1,i+1])*dy
def metric(rgb):
 a,b=fetch(rgb,uv).transpose(1,0,2)
 dist=np.abs(a-b).mean(1)
 return dict(mean=float(dist.mean()),p95=float(np.percentile(dist,95)),samples=len(dist))
def blend(img):
 target=fetch(img,uv).mean(1)
 weight=np.zeros(img.shape[:2]);acc=np.zeros(img.shape)
 # Feather matched seam colours across the UV borders, including the mip padding.
 for p,col in zip(uv.reshape(-1,2),np.repeat(target,2,axis=0)):
  x,y=p;xx,yy=round(x),round(y)
  box=np.s_[yy-12:yy+13,xx-12:xx+13]
  r2=(np.arange(xx-12,xx+13)-x)**2+(np.arange(yy-12,yy+13)[:,None]-y)**2
  w=np.exp(-r2/13)+.035*np.exp(-r2/48)
  weight[box]+=w;acc[box]+=w[...,None]*col
 y,x=np.indices(weight.shape)
 mask=np.clip(weight/.48,0,1);mask=mask*mask*(3-2*mask)
 for cx,cy,bx,by,a,b in [(322,120,457,250,20,15),(127,176,305,278,18,12),(67,331,274,326,18,12),(102,422,287,390,17,11),(193,543,333,440,15,9)]:
  dx,dy=bx-cx,by-cy;l=np.hypot(dx,dy)
  u=((x-cx)*dx+(y-cy)*dy)/l;v=((y-cy)*dx-(x-cx)*dy)/l
  radius=(abs(u/a)**2.5+abs(v/b)**2.5)**.4
  mask*=np.clip((radius-.98)/.25,0,1)
 img+=(acc/np.maximum(weight[...,None],1e-9)-img)*mask[...,None]
before={}
with TemporaryDirectory(dir=HERE) as tmp:
 folder=Path(tmp)
 for name,crc,pre,file,off,size in entries(base):
  with file.open('rb') as f:
   f.seek(off);data=pre+f.read(size)
  assert zlib.crc32(data)==crc
  before[name]=crc;dst=folder/name;dst.parent.mkdir(exist_ok=True,parents=True);dst.write_bytes(data)
 build.surface((folder/key).parent)
 blend(original[1126:,:880,:3])
 vtf(folder/key,original,'color')
 pack_v1(folder,list(before),OUT)
after={n:c for n,c,*_ in entries(OUT)}
assert before.keys()==after.keys() and [n for n in before if before[n]!=after[n]]==[key]
count=verify_vpk(OUT,{'vpk_entry_crc32':{n:f'{c:08x}' for n,c in after.items()}},approved=True)
res=dict(base=sha256(base),sha256=sha256(OUT),changed=[key],entries=count,before=metric(read(base)[1126:,:880,:3]),after=metric(read(OUT)[1126:,:880,:3]))
print(res);(HERE/'validation.json').write_text(json.dumps(res,indent=2))
