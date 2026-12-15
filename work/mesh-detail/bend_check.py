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
from mathutils import Quaternion,Vector
q=np.load(prev/'clips.npz');p=np.load(prev/'pos.npz')
poses=[]
for key in q.files:
 if 'layer' in key.lower() or not ('item' in key.lower() or 'help' in key.lower()):continue
 if len(q[key])<3:continue
 rest=np.array([tuple((rig.data.bones[name].parent.matrix_local.inverted()@rig.data.bones[name].matrix_local).translation) for name in r.FINGERS])
 if np.max(np.linalg.norm(p[key]-rest,axis=2))>2.1:continue
 poses.append((q[key][len(q[key])//2],p[key][len(q[key])//2]))
def check():
 x,g,w,f,u=r.topology(bpy.data.objects['skin'])
 rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
 mats=np.tile(np.eye(4),(len(poses),len(g),1,1))
 for k,(rots,locs) in enumerate(poses):
  world={}
  for name,rot,loc in zip(r.FINGERS,rots,locs):
   b=rig.data.bones[name];local=Quaternion(rot.tolist()).to_matrix().to_4x4();local.translation=Vector(loc)
   world[name]=world.get(b.parent.name,b.parent.matrix_local)@local
   mats[k,g.index(name)]=np.asarray(world[name]@b.matrix_local.inverted())
 return r.check_bends(x,f,*r.bind_data(x,w,g),g,mats[:,:,:3,:])
res={'samples':len(poses),'before':check()}
bpy.ops.wm.open_mainfile(filepath=str(here/'Claude_Mesh_Detail.blend'),use_scripts=False)
res['after']=check()
print(res)
(here/'bend-check.json').write_text(json.dumps(res,indent=2))
