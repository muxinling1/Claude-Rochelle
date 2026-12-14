import sys,re,numpy as np
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'hand-shape-review'))
from sample_all_motion import models,LABELS,MemoryBuffer
from SourceIO.library.models.mdl.v49.mdl_file import MdlHeaderV49,Bone,StudioAnimDesc
out={};pos={}
for key,raw in models():
 try:
  b=MemoryBuffer(raw); h=MdlHeaderV49.from_buffer(b); b.seek(h.bone_offset)
  bones=[Bone.from_buffer(b,h.version) for i in range(h.bone_count)]
  for i,o in enumerate(bones):o.bone_id=i
  lookup={o.name.lower():o for o in bones}
  if not all(n.lower() in lookup for n in LABELS):continue
  b.seek(h.local_animation_offset)
  ds=[StudioAnimDesc.from_buffer(b) for i in range(h.local_animation_count)]
  for d in ds:
   if not re.search('help|pick|extend|retract|inspect|lookat|look_at|reach|check|loop',d.name,re.I) or d.flags&4:continue
   try:
    data=d.read_animations(b,bones)
    if not data: continue
    n=d.frame_count
    q=np.zeros((n,30,4));p=np.zeros((n,30,3));used=0
    for i,l in enumerate(LABELS):
     o=lookup[l.lower()];q[:,i]=o.quat;p[:,i]=o.position
     if o.name in data:
      a=data[o.name];v=a['rot'];ok=np.linalg.norm(v,axis=1)>.5
      q[:,i][ok]=v[ok];p[:,i][ok]=a['pos'][ok];used+=1
    if not used: continue
    q/=np.linalg.norm(q,axis=2,keepdims=True)
    name=key+'_'+d.name
    pos[name]=p.astype("f");out[name]=q[:,:,[3,0,1,2]].astype('f')
    print(name,n,used,round(float(np.max(np.linalg.norm(p-p[:1],axis=2))),4),flush=True)
   except Exception as e: print('CLIPERR',key,d.name,repr(e)[:90])
 except Exception as e:print('ERR',key,repr(e)[:90])
np.savez_compressed(here/'pos.npz',**pos)
np.savez_compressed(here/'clips.npz',**out)
