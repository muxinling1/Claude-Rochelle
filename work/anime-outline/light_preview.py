import bpy,sys,numpy as np
from pathlib import Path
from mathutils import Vector
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'tpose-reference/import'))
from SourceIO.library.utils.pylib.vtf import load_vtf_texture
bpy.ops.wm.open_mainfile(filepath=str(here/'Claude_Anime_Outline.blend'),use_scripts=False)
s=bpy.context.scene
skin=bpy.data.objects['skin']
for o in s.objects:o.hide_render=o.name not in ('skin','jacket','ink_rose','ink_plum')
s.render.engine='CYCLES';s.cycles.samples=8;s.cycles.use_denoising=True;s.cycles.max_bounces=3
s.render.resolution_x=1280;s.render.resolution_y=740;s.render.resolution_percentage=100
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
sys.path.insert(0,str(here.parents[1]/'tools'))
from vpk import entries
pkg=here/'Claude_Rochelle_Anime_Outline.vpk'
for path,crc,pre,file,off,size in entries(pkg):
 name=Path(path).stem
 if name not in ('view_hands','jacket','ink_rose','ink_plum') or not path.endswith('.vtf'):continue
 with file.open('rb') as stream:stream.seek(off);raw,w,h,_=load_vtf_texture(pre+stream.read(size))
 tex=np.frombuffer(raw,np.uint8).reshape(h,w,4)[::-1].astype('f')/255
 o=bpy.data.objects['skin' if name=='view_hands' else name]
 mat=bpy.data.materials.new('Preview '+name);mat.use_nodes=True;o.data.materials[0]=mat
 tree=mat.node_tree;nodes=tree.nodes;links=tree.links
 bs=nodes.get('Principled BSDF')
 if name.startswith('ink'):
  geo=nodes.new('ShaderNodeNewGeometry');mix=nodes.new('ShaderNodeMixShader');trans=nodes.new('ShaderNodeBsdfTransparent');emit=nodes.new('ShaderNodeEmission')
  emit.inputs[0].default_value=tuple(tex[0,0,:3]**2.2)+(1.,)
  links.new(geo.outputs['Backfacing'],mix.inputs[0]);links.new(emit.outputs[0],mix.inputs[1]);links.new(trans.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],nodes.get('Material Output').inputs[0])
  o.visible_shadow=False;o.visible_diffuse=False;o.visible_glossy=False;mat.use_backface_culling=True
 else:
  img=bpy.data.images.new(name,w,h,alpha=False);img.colorspace_settings.name='sRGB'
  img.pixels.foreach_set(np.ascontiguousarray(tex.ravel(),dtype='f'));img.update();img.pack()
  it=nodes.new('ShaderNodeTexImage');it.image=img;links.new(it.outputs[0],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.54
geo=bg.id_data.nodes.new('ShaderNodeLightPath')
mix=bg.id_data.nodes.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.093,.125,.18,1);mix.inputs[2].default_value=(.99,1.12,1.22,1)
bg.id_data.links.new(geo.outputs['Is Camera Ray'],mix.inputs[0]);bg.id_data.links.new(mix.outputs[0],bg.inputs[0])
for title,loc,direction,scale in [('full',(30.15,2.28,56.9),(1,-2.6,11),14.4),('fingers',(32.6,2.52,57.15),(1,-1,10),10.9)]:
 view=Vector(direction);cam.location=Vector(loc)+view;cam.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
 for tag in ('before','after'):
  for n in ['ink_rose','ink_plum']:bpy.data.objects[n].hide_render=tag=='before'
  s.render.filepath=str(here/(tag+'-'+title+'.png'));bpy.ops.render.render(write_still=True)

