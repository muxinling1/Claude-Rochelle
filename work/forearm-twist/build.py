from pathlib import Path
exec(Path(__file__).with_name('base.py').read_text(encoding='utf-8-sig'))
from mathutils import Quaternion,Vector
clips=np.load(here/'wrists.npz')
pairs=[(name,clips[name]) for name in clips if len(clips[name])>1]
frames=np.stack([a[len(a)//2] for name,a in pairs])
x=np.array([tuple(v.co) for v in jacket.data.vertices])
edges=np.array([tuple(e.vertices) for e in jacket.data.edges])
orig=r.get_weights(jacket)
results={}
for si,side in enumerate('LR'):
 prefix='ValveBiped.Bip01_'+side+'_'
 arm,hand,helper=[prefix+n for n in ('Forearm','Hand','Forearm_driven')]
 mat=rig.data.bones[arm].matrix_local
 axis=np.asarray(mat.inverted())
 local=x@axis[:3,:3].T+axis[:3,3]
 fw=np.array([v.get(arm,0.) for v in orig])
 hw=np.array([v.get(hand,0.) for v in orig])
 ramp=np.clip((local[:,0]-1.35)/6.8,0,1)
 ramp=ramp*ramp*(3-2*ramp)
 ramp[fw<.002]=0
 nodes=np.where(ramp>0)[0]
 print(side,len(nodes),local[nodes,0].min(),local[nodes,0].max(),flush=True)
 assert all(len(orig[i])<=2 for i in nodes)
 # Include sleeve and cuff edges with a longitudinal component.
 a,b=edges.T
 rest=np.linalg.norm(x[a]-x[b],axis=1)
 select=(fw[a]+fw[b]>.2)&(rest>.25)&(local[a,0]>1)&(local[b,0]>1)&(abs(local[a,0]-local[b,0])>.16)
 a,b,rest=a[select],b[select],rest[select]
 ids=np.unique(np.r_[a,b]);a=np.searchsorted(ids,a);b=np.searchsorted(ids,b)
 def offsets(name,idx):
  bind=mat.inverted()@rig.data.bones[name].matrix_local
  poses=[];valid=[]
  for frame in frames:
   v=frame[idx];m=Quaternion(v[:4].tolist()).normalized().to_matrix().to_4x4();m.translation=Vector(v[4:])
   valid.append((m.translation-bind.translation).length<2.0)
   poses.append(np.asarray(mat@m@bind.inverted()@mat.inverted()))
  t=np.array(poses)
  return (np.einsum('fij,vj->fvi',t[:,:3,:3],x[ids])+t[:,None,:3,3]-x[ids])*1.,np.array(valid)
 dh,hgood=offsets(hand,si);df,fgood=offsets(helper,4+si)
 ok=hgood&fgood
 current=x[ids]+dh[ok]*hw[ids,None]
 twist=df[ok]*(fw*ramp)[ids,None]
 def score(k):
  y=current+twist*k
  ratio=np.linalg.norm(y[:,a]-y[:,b],axis=2)/rest
  return [round(float(v),6) for v in [np.mean((ratio-1)**2),np.mean(ratio<.65),np.mean(ratio>1.35),np.percentile(abs(ratio-1),95)]]
 scores={k:score(k) for k in [0,.15,.3,.45,.6,.75,.9]}
 print(side,len(a),ok.sum(),scores,flush=True)
 results[side]=dict(samples=int(ok.sum()),scores=scores)
 k=min((v for v in scores if scores[v][1]-scores[0][1]<=.01),key=lambda v:scores[v][0])
 if k==0:continue
 group=jacket.vertex_groups.get(helper) or jacket.vertex_groups.new(name=helper)
 for i in nodes:
  weight=fw[i]*ramp[i]*k
  if weight<.001:continue
  jacket.vertex_groups[arm].add([int(i)],float(fw[i]-weight),'REPLACE')
  group.add([int(i)],float(weight),'REPLACE')
 results[side].update(factor=k,vertices=int(np.sum(fw*ramp*k>=.001)))
assert all('factor' in results[s] for s in 'LR')
assert all(1<=len(v.groups)<=3 and abs(sum(z.weight for z in v.groups)-1)<1e-5 for v in jacket.data.vertices)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(here/'Claude_Twist.blend'))
results['entries']=compile_trial(rig,skin)
results['sha256']=r.compiler.sha256(r.OUT)
(here/'validation.json').write_text(json.dumps(results,indent=2))
print('SUCCESS',results['sha256'])
