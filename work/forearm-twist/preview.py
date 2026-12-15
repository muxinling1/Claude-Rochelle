from pathlib import Path
import bpy,numpy as np
from mathutils import Vector,Quaternion
here=Path(__file__).resolve().parent
clips=np.load(here/'wrists.npz')
for tag,path in [('before',here.parent/'mesh-detail/Claude_Mesh_Detail.blend'),('after',here/'Claude_Twist.blend')]:
 bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False)
 s=bpy.context.scene;rig=next(o for o in s.objects if o.type=='ARMATURE')
 for o in s.objects:o.hide_render=o.name!='jacket'
 s.render.engine='BLENDER_WORKBENCH'
 sh=s.display.shading;sh.light='STUDIO';sh.color_type='SINGLE';sh.single_color=(.72,.67,.63);sh.show_cavity=True;sh.cavity_type='BOTH';sh.show_shadows=True
 s.world=bpy.data.worlds.new('Slate');s.world.color=(.035,.046,.062)
 camera=bpy.data.objects.new('Detail',bpy.data.cameras.new('Detail'));s.collection.objects.link(camera);s.camera=camera;camera.data.type='ORTHO'
 s.render.resolution_x=960;s.render.resolution_y=560;s.render.resolution_percentage=100
 for title,key,si in [('left','stock-rifle_@item_loop',0),('right','custom-smg_@item_loop',1),('turn','custom-rifle_@item_loop',0)]:
  clip=clips[key];frame=clip[len(clip)//2]
  side='LR'[si];prefix='ValveBiped.Bip01_'+side+'_'
  for bone,index in [('Hand',si),('Forearm_driven',4+si)]:
   pb=rig.pose.bones[prefix+bone];bind=pb.parent.bone.matrix_local.inverted()@pb.bone.matrix_local
   v=frame[index];q=Quaternion(v[:4].tolist()).normalized();local=q.to_matrix().to_4x4();local.translation=Vector(v[4:])
   pb.matrix_basis=bind.inverted()@local
  bpy.context.view_layer.update()
  sign=1-2*si;center=Vector((sign*23.8,2.65,57.13));view=Vector((sign*2,-5,10))
  camera.location=center+view;camera.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler();camera.data.ortho_scale=14.3
  s.render.filepath=str(here/(tag+'-'+title+'.png'));bpy.ops.render.render(write_still=True)
