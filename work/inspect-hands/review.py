from pathlib import Path
import sys,bpy,numpy as np
from mathutils import Quaternion,Vector
here=Path(__file__).resolve().parent
prev=here.parent/"finger-detail"
sys.path.insert(0,str(prev))
from refine import FINGERS
bpy.ops.wm.open_mainfile(filepath=str(here/"Claude_Inspect.blend"),use_scripts=False)
s=bpy.context.scene
rig=next(o for o in s.objects if o.type=="ARMATURE")
skin=bpy.data.objects["skin"]
with bpy.data.libraries.load(str(prev/"Claude_Finger_Detail.blend"),link=False) as (src,dst):
 dst.objects=["skin"]
old=dst.objects[0]
s.collection.objects.link(old)
for m in old.modifiers:
 if m.type=="ARMATURE":m.object=rig
old.parent=skin.parent
old.matrix_world=skin.matrix_world.copy()
old.name="01  修改前（隐藏）";skin.name="02  检视修复"
for o in list(s.objects):
 if o!=skin:o.hide_set(True)
rig.animation_data_clear();rig.data.pose_position='POSE'
s.timeline_markers.clear()
q=np.load(here/'clips.npz');p=np.load(here/'pos.npz')
frame=1
for model in ['smg','desert_eagle','rifle']:
 for phase in ['extend','loop','retract']:
  name='custom-'+model+'_@item_'+phase
  s.timeline_markers.new(model+' '+phase,frame=frame)
  for rots,locs in zip(q[name],p[name]):
   for label,rot,loc in zip(FINGERS,rots,locs):
    pb=rig.pose.bones[label]
    rest=pb.parent.bone.matrix_local.inverted()@pb.bone.matrix_local
    pb.rotation_mode='QUATERNION'
    turn=rest.to_quaternion().inverted()@Quaternion(rot.tolist())
    if turn.dot(pb.rotation_quaternion)<0:turn.negate()
    pb.rotation_quaternion=turn
    pb.location=rest.inverted()@Vector(loc)
    pb.keyframe_insert("rotation_quaternion",frame=frame)
    pb.keyframe_insert("location",frame=frame)
   frame+=1
s.frame_start=1;s.frame_end=frame-1;s.render.fps=30;s.frame_set(45)
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='SINGLE'
  space.shading.show_cavity=True;space.overlay.show_overlays=False
  view=space.region_3d;view.view_rotation=Vector((30,-19,-40)).to_track_quat("Z","Y")
  view.view_location=rig.data.bones["ValveBiped.Bip01_L_Hand"].head_local+Vector((2.4,0,-1.05))
  view.view_distance=10.2
bpy.context.view_layer.update()
assert len(old.data.vertices)==len(skin.data.vertices)
print('frames',s.frame_end,[(o.name,[m.type for m in o.modifiers]) for o in [skin,old]],flush=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(here/'Inspect_Motion_Review.blend'))
