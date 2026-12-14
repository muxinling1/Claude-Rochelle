from pathlib import Path
import sys,json,re
here=Path(__file__).resolve().parent
prev=here.parent/'finger-detail'
sys.path.insert(0,str(prev))
import refine as r
from refine import bpy,np,Quaternion,Vector
sys.path.insert(0,str(here))
from fit import fit_weights
r.HERE=here;r.BASE=prev/'Claude_Rochelle_Finger_Detail.vpk';r.OUT=here/'Claude_Rochelle_Inspect.vpk'
assert r.compiler.sha256(r.BASE).lower()=='ec834e0b794b43ecf59049f2583023bc4340f6cde3de126ffb8ceaa23c875516'
bpy.ops.wm.open_mainfile(filepath=str(prev/'Claude_Finger_Detail.blend'),use_scripts=False)
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
skin=bpy.data.objects['skin']
xyz,g,w,f,uv=r.topology(skin)
rest=[]
for n in r.FINGERS:
 b=rig.data.bones[n];rest.append(tuple((b.parent.matrix_local.inverted()@b.matrix_local).translation))
rest=np.array(rest)
q=np.load(here/'clips.npz');p=np.load(here/'pos.npz')
train=[];check=[]
for k in q.files:
 if 'layer' in k.lower() or not re.search('help|item|inspect',k,re.I):continue
 a=q[k];t=p[k]
 if len(a)<3 or not np.isfinite(a).all() or np.max(np.linalg.norm(t-rest,axis=2))>2.1:continue
 for j in sorted(set([len(a)//4,len(a)//2,3*len(a)//4])):
  if j==len(a)//2: check.append((a[j],t[j]))
  elif k.startswith('custom-') and 'help' not in k.lower():train.append((a[j],t[j]))
base,normal,_=r.poses()
train=train[::max(1,len(train)//28)][:36]+[(v,rest) for v in base[::max(1,len(base)//12)][:12]]
print('POSES',len(train),len(check),flush=True)
def matrices(samples):
 result=np.tile(np.eye(4),(len(samples),len(g),1,1))
 for i,(pose,pos) in enumerate(samples):
  world={}
  for name,rot,loc in zip(r.FINGERS,pose,pos):
   b=rig.data.bones[name];parent=b.parent
   local=Quaternion(rot.tolist()).to_matrix().to_4x4();local.translation=Vector(loc)
   world[name]=world.get(parent.name,parent.matrix_local)@local
   result[i,g.index(name)]=np.asarray(world[name]@b.matrix_local.inverted())
 return result[:,:,:3,:]
assert len(check)>10
tests={'inspect':matrices(check[::max(1,len(check)//60)]),'normal':r.transforms(rig,g,normal[::15])}
def metrics(weights):
 return {k:r.check_bends(xyz,f,*r.bind_data(xyz,weights,g),g,m) for k,m in tests.items()}
res={'before':metrics(w)}
print(res,flush=True)
fit_weights(rig,skin,train,r.FINGERS)
xx,gg,ww,ff,_=r.topology(skin)
assert np.array_equal(xyz,xx) and gg==g and np.array_equal(f,ff)
res['after']=metrics(ww);res['changed']=int(np.sum(np.abs(ww-w).max(axis=1)>.0005))
print(res,flush=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(here/'Claude_Inspect.blend'))
res['entries']=r.compile_trial(rig,skin)
res['sha256']=r.compiler.sha256(r.OUT)
(here/'validation.json').write_text(json.dumps(res,indent=2))
print('SUCCESS',res['sha256'],flush=True)
