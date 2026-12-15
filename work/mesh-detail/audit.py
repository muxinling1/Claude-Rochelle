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
for obj in (skin,jacket):
 x,g,w,f,u=r.topology(obj)
 print(obj.name,len(x),len(f),[m.name for m in obj.data.materials],x.min(0),x.max(0))
 e,*_=r.adjacency(f,len(x));labels=np.arange(len(x))
 for _ in range(200):
  a=labels.copy();np.minimum.at(labels,e[:,0],a[e[:,1]]);np.minimum.at(labels,e[:,1],a[e[:,0]])
  if np.array_equal(a,labels):break
 np.savez(here/(obj.name+'.npz'),x=x,g=g,w=w,f=f,u=u,l=labels,n=np.array([tuple(v.normal) for v in obj.data.vertices]))
 for i in sorted(set(labels),key=lambda i:-sum(labels==i))[:16]:
  m=labels==i;print(i,sum(m),x[m].min(0).round(2),x[m].max(0).round(2),g[w[m].sum(0).argmax()])
for n in r.FINGERS[:15]:
 b=rig.data.bones[n];print(n, np.array(b.head_local).round(2), np.array(b.matrix_local)[:3,0].round(2))
