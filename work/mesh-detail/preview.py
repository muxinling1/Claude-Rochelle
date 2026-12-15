from pathlib import Path
import bpy
from mathutils import Vector
here=Path(__file__).resolve().parent
for tag,path in [('before',here.parent/'inspect-hands/Claude_Inspect.blend'),('after',here/'Claude_Mesh_Detail.blend')]:
 bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False)
 s=bpy.context.scene
 for o in s.objects:o.hide_render=o.name not in ('skin','jacket')
 s.render.engine='BLENDER_WORKBENCH'
 sh=s.display.shading;sh.light='STUDIO';sh.color_type='SINGLE';sh.single_color=(.72,.67,.63);sh.show_cavity=True;sh.cavity_type='BOTH';sh.show_shadows=True;sh.show_specular_highlight=True
 s.world=bpy.data.worlds.new('Slate');s.world.color=(.035,.046,.062)
 camera=bpy.data.objects.new('Detail',bpy.data.cameras.new('Detail'));s.collection.objects.link(camera);s.camera=camera;camera.data.type='ORTHO'
 s.render.resolution_x=960;s.render.resolution_y=620;s.render.resolution_percentage=100
 for title,center,view,scale in [('nails',(34.7,2.64,57.19),(3,0.8,8),4.3),('cuff',(28.6,2.58,57.16),(4,-7,5),8.7),('hand',(31.35,2.6,56.9),(2,-3,10),11.8)]:
  camera.location=Vector(center)+Vector(view);camera.rotation_euler=(-Vector(view)).to_track_quat('-Z','Y').to_euler();camera.data.ortho_scale=scale
  s.render.filepath=str(here/(tag+'-'+title+'.png'));bpy.ops.render.render(write_still=True)
