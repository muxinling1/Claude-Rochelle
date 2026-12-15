from pathlib import Path
import sys,json,shutil,zlib,struct
from tempfile import TemporaryDirectory
import bpy,numpy as np
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parent/'finger-detail'),str(here.parent/'tpose-reference/import')]
import refine as r
from SourceIO.library.utils.pylib.vtf import VTFFile, TextureFlags, MipFilter, ImageFormat
c=r.compiler
prev=here.parent/'forearm-twist'
base=here.parent/'palm-blend/Claude_Rochelle_Rose_Pearl_Blend.vpk'
assert c.sha256(base)=='d3b97c0842bf7103922aa6af3da8845ac8a311e15bb80fa0cf714a8d1dd67846'
out=here/'Claude_Rochelle_Anime_Outline.vpk'
bpy.ops.wm.open_mainfile(filepath=str(prev/'Claude_Twist.blend'),use_scripts=False)
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
meshes={k:(bpy.data.objects[n],r.get_weights(bpy.data.objects[n])) for k,n in [('view_hands','skin'),('jacket','jacket')]}
colors={'ink_rose':(102,57,65),'ink_plum':(62,52,71)}
def ink(obj,name,weights):
 shell=obj.copy();shell.data=obj.data.copy();shell.name=name;shell.data.name=name
 bpy.context.scene.collection.objects.link(shell)
 m=shell.data;m.calc_loop_triangles()
 x=np.array([v.co[:] for v in m.vertices]);f=np.array([t.vertices[:] for t in m.loop_triangles])
 unique,inv=np.unique(np.round(x,5),axis=0,return_inverse=True);inv=inv.ravel()
 a,b,d=x[f].transpose(1,0,2);face=np.cross(b-a,d-a)
 def norm(v):return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-12)
 n=np.zeros_like(unique)
 for j in range(3):np.add.at(n,inv[f[:,j]],norm(face))
 n=norm(n)
 edges=np.array([e.vertices[:] for e in m.edges]);i,j=inv[edges].T
 for step in range(2):
  s=np.zeros_like(n);np.add.at(s,i,n[j]);np.add.at(s,j,n[i]);n=norm(n*.68+norm(s)*.32)
 if name=='ink_rose':
  finger=np.array([sum(w for k,w in v.items() if '_Finger' in k) for v in weights])
  width=.026-.009*np.minimum(1,finger*1.6)
 else:
  width=.039-.018*np.clip((abs(x[:,0])-24)/2.5,0,1)
 # Taper the extrusion locally at tightly folded or very short triangles.
 offset=n[inv]*width[:,None]
 for _ in range(18):
  a,b,d=(x+offset)[f].transpose(1,0,2)
  bad=(np.cross(b-a,d-a)*face).sum(1)<.3*(face*face).sum(1)
  if not bad.any():break
  offset[np.isin(inv,np.unique(inv[f[bad]]))]*=.52
 assert not bad.any()
 m.vertices.foreach_set('co',np.ascontiguousarray((x+offset).ravel(),dtype='f'));m.flip_normals();m.update()
 mat=bpy.data.materials.new(name);mat.diffuse_color=tuple((v/255)**2.2 for v in colors[name])+(1.,);mat.use_backface_culling=True
 m.materials.clear();m.materials.append(mat)
 assert r.get_weights(shell)==weights
 print(name,len(x),len(f),np.percentile(np.linalg.norm(offset,axis=1),[0,50,100]),flush=True)
 return shell,weights
for k,name in [('view_hands','ink_rose'),('jacket','ink_plum')]:
 obj,w=meshes[k];meshes[name]=ink(obj,name,w)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(here/'Claude_Anime_Outline.blend'))
folder=here/'compile';folder.mkdir(exist_ok=True);qc='v_arms_producer_new.qc'
shutil.copy2(prev/'compile'/qc,folder/qc)
c.OUT=folder;c.SMD='claude_continuous.smd';c.export_smd(rig,meshes)
old=(prev/'compile'/c.SMD).read_text(encoding='ascii');new=(folder/c.SMD).read_text(encoding='ascii')
assert new.split('\nink_rose\n',1)[0]==old.rsplit('\nend',1)[0]
(folder/c.SMD).write_text(old,encoding='ascii')
header=old.split('triangles\n')[0]+'triangles\n'
(folder/'claude_ink.smd').write_text(header+'ink_rose\n'+new.split('\nink_rose\n',1)[1],encoding='ascii')
q=(folder/qc).read_text(encoding='ascii').replace('$surfaceprop', '$body "claude_ink" "claude_ink.smd"\n\n$surfaceprop')
(folder/qc).write_text(q,encoding='ascii')
with TemporaryDirectory(dir=here) as tmp:
 stage=Path(tmp);before={};added=[]
 changed={'models/'+c.MODEL+ext for ext in c.EXTENSIONS}
 for key,crc,pre,file,off,size in c.entries(base):
  before[key]=crc
  if key in changed:continue
  with file.open('rb') as stream:stream.seek(off);data=pre+stream.read(size)
  assert zlib.crc32(data)==crc
  dst=stage/key;dst.parent.mkdir(exist_ok=True,parents=True);dst.write_bytes(data)
 for name,rgb in colors.items():
  stem='materials/models/claude_rochelle/'+name
  v=VTFFile();v.create_from_data(bytes([*rgb,255])*256,16,16,1,1,1,ImageFormat.RGBA8888,ImageFormat.BGRA8888,MipFilter.CATROM,TextureFlags.SRGB,True,True,0,4096,4096)
  v.set_version(7,4);v.save(str(stage/(stem+'.vtf')))
  text='"UnlitGeneric"\n{\n    "$basetexture" "models/claude_rochelle/'+name+'"\n    "$model" "1"\n    "$nodecal" "1"\n    "$nocull" "0"\n}\n'
  (stage/(stem+'.vmt')).write_text(text,encoding='ascii');(here/(name+'.vmt')).write_text(text,encoding='ascii')
  added.extend([stem+'.vtf',stem+'.vmt'])
 c.valve_compile(folder/qc,c.GAME,model=c.MODEL,companions=c.EXTENSIONS,source_dir=folder,staging_dir=stage)
 mdl=stage/'models'/(c.MODEL+'.mdl');c.remove_compiler_provenance(mdl)
 assert all(k.encode()+b'\0' in mdl.read_bytes() for k in meshes)
 c.pack_v1(stage,list(before)+added,out)
 after={n:crc for n,crc,*_ in c.entries(out)}
 assert {n for n in before if before[n]!=after[n]}==changed and set(after)-set(before)==set(added)
 count=c.verify_vpk(out,{'vpk_entry_crc32':{n:f'{v:08x}' for n,v in after.items()}},approved=True)
 result=dict(base=c.sha256(base),sha256=c.sha256(out),changed=sorted(changed),added=added,entries=count,colors=colors)
 (here/'validation.json').write_text(json.dumps(result,indent=2))
 print('SUCCESS',result)
