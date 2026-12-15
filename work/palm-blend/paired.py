import sys,numpy as np
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parents[1]/'tools'),str(here.parent/'tpose-reference/import')]
from vpk import entries
from SourceIO.library.utils.pylib.vtf import load_vtf_texture
base=here.parent/'smooth-hands/Claude_Rochelle_Rose_Pearl_Smooth.vpk'
def read(pkg):
 for n,c,p,f,o,s in entries(pkg):
  if n.endswith('/view_hands.vtf'):
   with f.open('rb') as stream:
    stream.seek(o);raw,w,h,_=load_vtf_texture(p+stream.read(s))
   return np.frombuffer(raw,np.uint8).reshape(h,w,4)
def border():
 d=np.load(here.parent/'mesh-detail/skin.npz');x=d['x'];f=d['f'];u=d['u']*[2048,-2048]+[-.5,921.5]
 edges={}
 for face,uv in zip(f[x[f[:,0],0]>0],u[x[f[:,0],0]>0]):
  for i in range(3):
   j=(i+1)%3;a,b=face[i],face[j];p,q=uv[i],uv[j]
   if a>b:a,b,p,q=b,a,q,p
   if (a,b) in edges:
    r,t=edges[a,b]
    if np.linalg.norm(r-p)>2 and max(p[0],q[0],r[0],t[0])<875:
     yield np.array([p,q,r,t]),x[a]
   else:edges[a,b]=(p,q)
if __name__=='__main__':
 tex=read(base)[1126:,:880,:3]
 def c(p):return tex[round(p[1]),round(p[0])].tolist()
 lines=list(border())
 print(len(lines))
 for (p,q,r,t),x in lines[::24]:print(x.round(1),p.round(),c(p),r.round(),c(r))

