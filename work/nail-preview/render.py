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
s.render.resolution_x=1000;s.render.resolution_y=710;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.world=bpy.data.worlds.new('Soft slate');s.world.use_nodes=True
bg=s.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.093,.125,.18,1);bg.inputs[1].default_value=.52
cam=bpy.data.objects.new('Macro',bpy.data.cameras.new('Macro'));s.collection.objects.link(cam);s.camera=cam;cam.data.type='ORTHO'
center=Vector((34.95,2.68,57.23));view=Vector((3.3,-1.2,9))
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
raw,w,h,_=load_vtf_texture(next((here.parent/'hand-material/addon').rglob('view_hands.vtf')).read_bytes())
tex=np.frombuffer(raw,np.uint8).reshape(h,w,4)[::-1].astype('f')/255
img=bpy.data.images.new('Claude skin',w,h,float_buffer=True);img.colorspace_settings.name='Non-Color'
tex[:,:,:3]=np.power(tex[:,:,:3],2.2);img.pixels.foreach_set(tex.ravel());img.update()
it=nodes.new('ShaderNodeTexImage');it.image=img
mesh=skin.data
uv=np.array([v.uv[:] for v in mesh.uv_layers.active.data])*[2048,-2048]+[0,922]
coords=np.full((len(uv),3),8.,dtype='f')
for cx,cy,bx,by,a,b in [(322,120,457,250,20,15),(127,176,305,278,18,12),(67,331,274,326,18,12),(102,422,287,390,17,11),(193,543,333,440,15,9)]:
 dx,dy=bx-cx,by-cy;l=np.hypot(dx,dy)
 x,y=(uv-[cx,cy]).T;u=((x*dx+y*dy)/l-1.1)/(a*.91);v=(y*dx-x*dy)/l/(b*.93)
 mask=(abs(u)<2.4)&(abs(v)<2.4)
 coords[mask]=np.stack([u[mask],v[mask],0*u[mask]],1)
attr=mesh.attributes.new('nailUV','FLOAT_VECTOR','CORNER');attr.data.foreach_set('vector',coords.ravel())
at=nodes.new('ShaderNodeAttribute');at.attribute_name='nailUV'
sep=nodes.new('ShaderNodeSeparateXYZ');links.new(at.outputs['Vector'],sep.inputs[0]);u,v=sep.outputs[:2]
def put(a,b):
 if isinstance(a,(float,int,tuple)):b.default_value=a
 else:links.new(a,b)
def op(kind,a,b=0):
 n=nodes.new('ShaderNodeMath');n.operation=kind;put(a,n.inputs[0]);put(b,n.inputs[1]);return n.outputs[0]
def ramp(x,a,b):
 n=nodes.new('ShaderNodeMapRange');n.interpolation_type='SMOOTHSTEP';put(x,n.inputs[0]);n.inputs[1].default_value=a;n.inputs[2].default_value=b;return n.outputs[0]
def mix(t,a,b):
 n=nodes.new('ShaderNodeMixRGB');put(t,n.inputs[0]);put(a,n.inputs[1]);put(b,n.inputs[2]);return n
rad=op('POWER',op('ADD',*[op('POWER',op('ABSOLUTE',i),2.6) for i in (u,v)]),1/2.6)
mask=ramp(rad,1.05,.915);edge=ramp(rad,.52,1.05);tip=ramp(op('SUBTRACT',u,op('MULTIPLY',.16,op('MULTIPLY',v,v))),-.55,-.9)
base=mix(ramp(u,-.7,.86),(.9,.42,.4,1),(.97,.6,.59,1))
border=mix(op('MULTIPLY',edge,.38),base.outputs[0],(1,.8,.77,1))
finish=mix(tip,border.outputs[0],(1,.88,.84,1))
color=mix(mask,it.outputs[0],finish.outputs[0]);put(color.outputs[0],bs.inputs['Base Color'])
def control(name,skin,plate):
 val=op('MULTIPLY',mask,plate-skin);put(op('ADD',skin,val),bs.inputs[name]);return val.node.inputs[1]
rough=control('Roughness',.54,.22);coat=control('Coat Weight',0,.85);metal=control('Metallic',0,0);iri=control('Thin Film Thickness',0,0)
bs.inputs['Coat Roughness'].default_value=.115;bs.inputs['Coat IOR'].default_value=1.49

for name,c1,c2,c3,c4,ro,co,me,ir in [
 ('pink',(.96,.49,.52,1),(.83,.28,.33,1),(1,.78,.7,1),(1,.83,.77,1),.21,.85,0,0),
 ('ice',(.34,.8,1,1),(.71,.62,.86,1),(.69,.93,1,1),(.78,.96,1,1),.145,1,.09,.1),
 ('pearl',(.95,.74,.9,1),(.81,.49,.69,1),(.66,.83,1,1),(1,.91,.83,1),.285,.55,.32,.78),
 ('base',(.94,.52,.46,1),(.94,.52,.46,1),(.94,.52,.46,1),(.94,.52,.46,1),.41,0,0,0)]:
 base.inputs[1].default_value=c1;base.inputs[2].default_value=c2;border.inputs[2].default_value=c3;finish.inputs[2].default_value=c4
 rough.default_value=ro-.54;coat.default_value=co;metal.default_value=me;iri.default_value=ir*510
 if name=='base':put(it.outputs[0],bs.inputs['Base Color'])
 s.render.filepath=str(here/(name+'.png'));bpy.ops.render.render(write_still=True)
