from pathlib import Path
import sys,bpy,numpy as np
here=Path(__file__).resolve().parent
prev=here.parent/'inspect-hands'
sys.path.insert(0,str(here.parent/'finger-detail'))
import refine as r
r.HERE=here;r.BASE=prev/'Claude_Rochelle_Inspect.vpk';r.OUT=here/'Claude_Rochelle_Mesh_Detail.vpk'
assert r.compiler.sha256(r.BASE)=='8f33d38cfd5bb0899181d4aaf377c3b28c9fe6764cee7dc2125c695653b5fb37'
bpy.ops.wm.open_mainfile(filepath=str(prev/'Claude_Inspect.blend'),use_scripts=False)
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
skin=bpy.data.objects['skin'];jacket=bpy.data.objects['jacket']
import json
sys.path.insert(0,str(here))
from compile_mesh import compile_trial
x,g,w,f,u=r.topology(skin)
def normals(x,f):
 n=np.zeros_like(x);a,b,c=x[f].transpose(1,0,2)
 v=np.cross(b-a,c-a)
 for j in range(3):np.add.at(n,f[:,j],v)
 return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
n=normals(x,f)
p=u.reshape(-1,2)*[2048,-2048]+[0,922]
ids=f.ravel()
digs=[(322,120,457,250,20,15,.42,.75),(127,176,305,278,18,12,.33,.64),(67,331,274,326,18,12,.32,.64),(102,422,287,390,17,11,.32,.64),(193,543,333,440,15,9,.32,.64)]
height=np.zeros(len(x));ridge=np.zeros(len(x));rim=np.zeros(len(x))
stats={}
for j,(cx,cy,bx,by,long,wide,first,second) in enumerate(digs):
 dx,dy=bx-cx,by-cy;length=np.hypot(dx,dy)
 t=((p[:,0]-cx)*dx+(p[:,1]-cy)*dy)/length
 v=((p[:,1]-cy)*dx-(p[:,0]-cx)*dy)/length
 dist=(abs((t-1.2)/(long*.89))**2.6+abs(v/(wide*.9))**2.6)**(1/2.6)
 radius=np.full(len(x),100.);np.minimum.at(radius,ids,dist)
 for side in [-1,1]:
  mask=(radius<1)&(x[:,0]*side>0)
  assert mask.sum()>25
  stats[str((side,j))]=int(mask.sum())
 plate=np.clip((1.02-radius)/.27,0,1)
 height+=plate**2*(3-2*plate)*(.021+.016*np.maximum(1-radius**2,0))
 rim+=.005*np.exp(-((radius-1.07)/.12)**2)
 for frac in (first,second):
  k=t-length*frac
  np.maximum.at(ridge,ids,.017*np.exp(-(k/10)**2-(v/14)**2))
edges,_,cnt,_,_,links,deg=r.adjacency(f,len(x))
def avg(a):
 out=np.zeros_like(a);np.add.at(out,links[:,0],a[links[:,1]])
 return out/np.maximum(deg,1)[:,None]
digit=w[:,[g.index(z) for z in r.FINGERS]].sum(1)
fade=np.clip((digit-.18)/.65,0,1)
fade[np.unique(edges[cnt!=2])]=0
y=x.copy()
for _ in range(2):
 for k in (.41,-.36):
  y+=k*fade[:,None]*(avg(y)-y)
delta=y-x
y=x+delta*np.minimum(1,.014/np.maximum(np.linalg.norm(delta,axis=1,keepdims=True),1e-9))
relief=(height-rim+ridge)*fade
y+=n*(.72*relief+.28*avg(relief[:,None])[:,0])[:,None]
assert np.max(np.linalg.norm(y-x,axis=1))<.055
def quality(a,b,f):
 def area(z):
  i,j,k=z[f].transpose(1,0,2);return np.cross(j-i,k-i)
 v=area(a);t=area(b)
 return int(np.sum((v*t).sum(1)<=0))
print('nails',stats,'flips',quality(x,y,f),flush=True)
assert quality(x,y,f)==0
_,inv=np.unique(np.round(np.array([tuple(v.co) for v in skin.data.vertices]),5),axis=0,return_inverse=True)
skin.data.vertices.foreach_set('co',np.ascontiguousarray(y[inv.ravel()].ravel(),dtype=np.float32));skin.data.update()
a,b,c,d,e=r.topology(jacket)
labels=np.load(here/'jacket.npz')['l']
mask=np.isin(labels,[0,102,2287,2446]);assert mask.sum()==1736
sel=mask[d].all(1);assert np.all(sel==mask[d].any(1))
def remap(mask):return np.cumsum(mask)-1
cf=remap(mask)[d[sel]];cx=a[mask];cw=c[mask];cu=e[sel]
ed,idx,count,left,right,ln,degree=r.adjacency(cf,len(cx))
i,j=ed.T
mid=(cx[i]+cx[j])*.5
border=count==1
assert np.all(count<=2)
mid[~border]+=.13*((cx[left[~border]]+cx[right[~border]])*.5-mid[~border])
bound=ed[border];nb=np.zeros_like(cx);bd=np.zeros(len(cx))
for pa,pb in (bound.T,bound.T[::-1]):
 np.add.at(nb,pa,cx[pb]);np.add.at(bd,pa,1)
assert np.all(bd[bound]==2)
mid[border]+=.043*(cx[i[border]]+cx[j[border]]-(nb[i[border]]-cx[j[border]])-(nb[j[border]]-cx[i[border]]))
offset=mid-(cx[i]+cx[j])*.5
mid=(cx[i]+cx[j])*.5+offset*np.minimum(1,.045/np.maximum(np.linalg.norm(offset,axis=1,keepdims=True),1e-9))
aa=np.vstack([a[~mask],cx,mid])
cc=np.vstack([c[~mask],cw,(cw[i]+cw[j])*.5])
i,j,k=cf.T;h,l,m=(idx+len(cx)).T
sub=np.vstack([np.column_stack(parts) for parts in ((i,h,m),(j,l,h),(k,m,l),(h,l,m))])
dd=np.vstack([remap(~mask)[d[~sel]],sub+sum(~mask)])
corners=np.concatenate((cu,(cu+np.roll(cu,-1,axis=1))*.5),axis=1)
ee=np.vstack([e[~sel]]+[corners[:,list(part)] for part in ((0,3,5),(1,4,3),(2,5,4),(3,4,5))])
orig=np.vstack([a[~mask],cx,(cx[ed[:,0]]+cx[ed[:,1]])*.5])
def vectors(z):
 a1,b1,c1=z[dd].transpose(1,0,2);return np.cross(b1-a1,c1-a1)
ref=vectors(orig)
for iteration in range(18):
 bad=(ref*vectors(aa)).sum(1)<.56*(ref*ref).sum(1)
 if not bad.any():break
 nodes=np.unique(dd[bad]);aa[nodes]=orig[nodes]+.45*(aa[nodes]-orig[nodes])
print('cuff',len(d),len(dd),'flips',quality(orig,aa,dd),flush=True)
assert quality(orig,aa,dd)==0
r.install(jacket,aa,*r.bind_data(aa,cc,b),b,dd,ee)
jacket.data.name='Claude layered cuffs'
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(here/'Claude_Mesh_Detail.blend'))
result=dict(nails=stats,skin_max_shift=float(np.max(np.linalg.norm(y-x,axis=1))),jacket_faces=[len(d),len(dd)],entries=compile_trial(rig,skin),sha256=r.compiler.sha256(r.OUT))
(here/'validation.json').write_text(json.dumps(result,indent=2))
print(result)
