# Vues orthographiques du scan dans le repère de la pièce (T le long de U, L à gauche) avec grille tous les 0,5 m.
# usage : blender -b --python plan.py -- scan.glb prefixe
import bpy,sys,math
from mathutils import Vector
A=sys.argv[sys.argv.index("--")+1:];GLB,OUT=A[:2];ZG=float(A[2]) if len(A)>2 else 1.5
C=Vector((0.151,-0.143,0));U=Vector((-0.809,-0.588,0)).normalized();RT=Vector((0,0,1)).cross(U)  # RT : à gauche de U
def P(t,l,z): return C+t*U+l*RT+Vector((0,0,z))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
for m in bpy.data.materials:
    nt=m.node_tree;tex=[x for x in nt.nodes if x.type=='TEX_IMAGE'][0];e=nt.nodes.new("ShaderNodeEmission")
    nt.links.new(tex.outputs[0],e.inputs[0]);nt.links.new(e.outputs[0],nt.nodes["Material Output"].inputs[0])
def em(col):
    mm=bpy.data.materials.new("g");mm.use_nodes=True;e=mm.node_tree.nodes.new("ShaderNodeEmission");e.inputs[0].default_value=(*col,1)
    mm.node_tree.links.new(e.outputs[0],mm.node_tree.nodes["Material Output"].inputs[0]);return mm
def barre(a,b,ep,col):
    d=b-a;bpy.ops.mesh.primitive_cylinder_add(radius=ep,depth=d.length,location=(a+b)/2);o=bpy.context.object
    o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(em(col))
ROUGE=(1,0,0);BLEU=(0,0.3,1);VERT=(0,0.8,0)
for k in range(-8,9):
    v=k/2;col=ROUGE if k==0 else (BLEU if k%2==0 else (0.5,0.5,0.5))
    barre(P(v,-4,ZG),P(v,4,ZG),0.008 if k%2 else 0.014,col)
    barre(P(-4,v,ZG),P(4,v,ZG),0.008 if k%2 else 0.014,VERT if k==0 else col)
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=4;s.cycles.device='CPU';s.view_settings.view_transform='Standard'
ppm=150;s.render.resolution_x=int(7*ppm);s.render.resolution_y=int(7*ppm)
bpy.ops.object.camera_add();c=bpy.context.object;s.camera=c;c.data.type='ORTHO';c.data.ortho_scale=7
# dessus : image horizontale = +T, verticale = +L ; coupe à z<ZG+0.05
c.location=P(0,0,10);c.data.clip_start=10-ZG-0.05;c.data.clip_end=20
up=U  # haut de l'image = +U ? on veut T à droite : haut = +L
c.rotation_euler=Vector((0,0,-1)).to_track_quat('-Z','Y').to_euler()
# oriente : axe Y caméra = +L
import mathutils
m=mathutils.Matrix((U,RT,Vector((0,0,1)))).transposed()  # colonnes : X=U, Y=RT, Z=up
c.rotation_euler=m.to_euler()
s.render.filepath=OUT+"dessus.png";bpy.ops.render.render(write_still=True)
# dessous : plafond vu d'en bas, coupe à z>1.4 ; X=U, Y=-RT (miroir corrigé : haut = +L vu d'en bas => Y=RT, Z=-up => X=-U) 
m2=mathutils.Matrix((-U,RT,Vector((0,0,-1)))).transposed()
c.location=P(0,0,-8);c.rotation_euler=m2.to_euler();c.data.clip_start=8+1.4
for o in bpy.data.objects:
    if o.name.startswith("Cyl"): o.location.z=1.45 if False else o.location.z
s.render.filepath=OUT+"dessous.png";bpy.ops.render.render(write_still=True)
