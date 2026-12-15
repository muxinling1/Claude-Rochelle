from pathlib import Path
import sys,re,numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'hand-shape-review'))
from sample_all_motion import models,MemoryBuffer
from SourceIO.library.models.mdl.v49.mdl_file import MdlHeaderV49,Bone,StudioAnimDesc
q={};total=0;both=0
for model,raw in models():
 try:
  b=MemoryBuffer(raw);h=MdlHeaderV49.from_buffer(b);b.seek(h.bone_offset)
  bones=[Bone.from_buffer(b,h.version) for i in range(h.bone_count)]
  for i,o in enumerate(bones):o.bone_id=i
  names={o.name.lower():o for o in bones}
  hands=['valvebiped.bip01_'+s+'_hand' for s in 'lr']
  if not all(n in names for n in hands):continue
  total+=1
  helpers=[n for n in names if 'ulna' in n or 'forearm_driven' in n]
  both+=int(all('valvebiped.bip01_'+s+'_driven_ulna' in names for s in 'lr'))
  print(model,','.join(helpers))
  b.seek(h.local_animation_offset)
  ds=[StudioAnimDesc.from_buffer(b) for _ in range(h.local_animation_count)]
  for d in ds:
   if d.flags&4 or 'layer' in d.name.lower() or not re.search('idle|walk|run|item|help|reload|swing|draw|deploy|inspect',d.name,re.I):continue
   try:
    data=d.read_animations(b,bones)
    if not data:continue
    vals=[]
    for n in hands+['valvebiped.bip01_'+s+'_'+j for j in ('driven_ulna','forearm_driven') for s in 'lr']:
     o=names[n];v=np.tile(o.quat,(d.frame_count,1))
     if o.name in data:
      rot=data[o.name]['rot'];good=np.linalg.norm(rot,axis=1)>.5;v[good]=rot[good]
     pos=np.tile(o.position,(d.frame_count,1))
     if o.name in data:pos[good]=data[o.name]['pos'][good]
     vals.append(np.column_stack([v[:,[3,0,1,2]],pos]))
    q[model+'_'+d.name]=np.stack(vals,1).astype('f')
   except Exception:continue
 except Exception as e:print('skip',model,type(e).__name__)
print(total,both,len(q),sum(map(len,q.values())))
np.savez_compressed(here/'wrists.npz',**q)

