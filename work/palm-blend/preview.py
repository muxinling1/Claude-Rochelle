import bpy,sys,numpy as np
from pathlib import Path
from mathutils import Vector
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'tpose-reference/import'))
from SourceIO.library.utils.pylib.vtf import load_vtf_texture
bpy.ops.wm.open_mainfile(filepath=str(here.parent/'forearm-twist/Claude_Twist.blend'),use_scripts=False)
s=bpy.context.scene
skin=bpy.data.objects['skin']
for o in s.objects:o.hide_render=o!=skin
s.render.engine='CYCLES';s.cycles.samples=10;s.cycles.use_denoising=True;s.cycles.max_bounces=3
s.render.resolution_x=1024;s.render.resolution_y=550;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.world=bpy.data.worlds.new('Soft slate');s.world.use_nodes=True
bg=s.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.093,.125,.18,1);bg.inputs[1].default_value=.52
cam=bpy.data.objects.new('Macro',bpy.data.cameras.new('Macro'));s.collection.objects.link(cam);s.camera=cam;cam.data.type='ORTHO'
center=Vector((31.4,2.4,56.9));view=Vector((3.3,-1.2,9))
cam.location=center+view;cam.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=3.68
def panel(pos,energy,dx,dy,color):
 o=bpy.data.objects.new('Softbox',bpy.data.lights.new('Studio','AREA'));s.collection.objects.link(o)
 o.data.shape='RECTANGLE';o.data.size=dx;o.data.size_y=dy;o.data.energy=energy;o.data.color=color
 o.location=center+Vector(pos);o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
panel((-1,3.6,5.8),198,5.5,1.25,(1,.94,.92))
panel((2,-4,3.2),115,3.7,2.5,(.83,.92,1))
panel((1,2,-1),66,4,.6,(1,.73,.65))
panel((4,1,4.5),55,1,.32,(1,1,1))
mat=bpy.data.materials.new('Nail finish study');mat.use_nodes=True;skin.data.materials[0]=mat
tree=mat.node_tree;nodes=tree.nodes;links=tree.links
bs=nodes.get('Principled BSDF')
sys.path.insert(0,str(here))
from paired import base,read
bs.inputs['Roughness'].default_value=.55
for tag,file in [('before',base),('after',here/'Claude_Rochelle_Rose_Pearl_Blend.vpk')]:
 tex=read(file)[::-1].astype('f')/255
 img=bpy.data.images.new(tag,2048,2048,float_buffer=True);img.colorspace_settings.name='Non-Color'
 tex[:,:,:3]=np.power(tex[:,:,:3],2.2);img.pixels.foreach_set(tex.ravel());img.update()
 it=nodes.new('ShaderNodeTexImage');it.image=img;links.new(it.outputs[0],bs.inputs['Base Color'])
 for name,loc,direction,scale in [('thumb',(31.4,1.1,56.7),(1,-9,1),5.1),('side',(31.3,4.45,57.1),(1,9,.5),6.9),('web',(31.7,2.85,57.3),(7,1,5),4.1)]:
  view=Vector(direction);cam.location=Vector(loc)+view;cam.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
  s.render.filepath=str(here/(tag+'-'+name+'.png'));bpy.ops.render.render(write_still=True)
