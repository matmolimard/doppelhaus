import bpy,sys,math
from mathutils import Vector
GLB,OUT=sys.argv[-2:]
C=Vector((-1.385,-0.264,0));U=Vector((-0.07,0.998,0)).normalized();RT=U.cross(Vector((0,0,1)))
Z0=2.0;ZP=4.27;LG=-1.25;LD=-0.25;T0,T1=-6.4,6.6
def P(t,l,z): return C+t*U+l*RT+Vector((0,0,z))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
for m in bpy.data.materials:
    nt=m.node_tree;tex=[x for x in nt.nodes if x.type=='TEX_IMAGE'][0];e=nt.nodes.new("ShaderNodeEmission")
    nt.links.new(tex.outputs[0],e.inputs[0]);nt.links.new(e.outputs[0],nt.nodes["Material Output"].inputs[0])
# repères : rouge à T=0, bleu à T=5, au sol des deux murs
for t,col in ((0,(1,0,0)),(5,(0,0,1))):
    for l in (LG+0.05,LD-0.05):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06,location=P(t,l,Z0+0.1))
        mm=bpy.data.materials.new("r");mm.use_nodes=True;e=mm.node_tree.nodes.new("ShaderNodeEmission");e.inputs[0].default_value=(*col,1)
        mm.node_tree.links.new(e.outputs[0],mm.node_tree.nodes["Material Output"].inputs[0]);bpy.context.object.data.materials.append(mm)
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=4;s.cycles.device='CPU';s.view_settings.view_transform='Standard'
W=T1-T0;H=ZP-Z0+0.2;ppm=200
s.render.resolution_x=int(W*ppm);s.render.resolution_y=int(H*ppm)
bpy.ops.object.camera_add();c=bpy.context.object;s.camera=c;c.data.type='ORTHO';c.data.ortho_scale=W;c.data.clip_start=0.01
for nom,l_cam,l_vise in (("gauche",LD-0.15,LG),("droite",LG+0.15,LD+0.3)):
    tm=(T0+T1)/2;c.location=P(tm,l_cam,Z0+H/2-0.1)
    d=(P(tm,l_vise,Z0+H/2-0.1)-c.location).normalized()
    c.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    s.render.filepath=OUT+nom+".png";bpy.ops.render.render(write_still=True)
