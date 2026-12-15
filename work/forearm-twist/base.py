from pathlib import Path
import sys,bpy,numpy as np
here=Path(__file__).resolve().parent
prev=here.parent/'mesh-detail'
sys.path.insert(0,str(here.parent/'finger-detail'))
import refine as r
r.HERE=here;r.BASE=prev/'Claude_Rochelle_Mesh_Detail.vpk';r.OUT=here/'Claude_Rochelle_Twist.vpk'
assert r.compiler.sha256(r.BASE)=='3010559e5979df8e21d582117542076d076e8098fe86dbbbc12db153091a908a'
bpy.ops.wm.open_mainfile(filepath=str(prev/'Claude_Mesh_Detail.blend'),use_scripts=False)
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
skin=bpy.data.objects['skin'];jacket=bpy.data.objects['jacket']
import json
sys.path.insert(0,str(here))
from compile_twist import compile_trial
