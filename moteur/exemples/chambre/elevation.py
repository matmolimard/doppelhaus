# Vues de face des quatre murs de la chambre, prises dans le scan (textures en émission), grille tous les 0,5 m.
# Le mobilier devant le mur est coupé par le plan de découpe de la caméra (clip_start).
# usage : blender -b --python elevation.py -- scaniverse.glb prefixe_sortie
import bpy,sys,mathutils
from mathutils import Vector
A=sys.argv[sys.argv.index("--")+1:];GLB,OUT=A[:2]
C=Vector((0.151,-0.143,0));U=Vector((-0.809,-0.588,0)).normalized();RT=Vector((0,0,1)).cross(U)
Z=Vector((0,0,1))
def P(t,l,z): return C+t*U+l*RT+Vector((0,0,z))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
for m in bpy.data.materials:
    nt=m.node_tree;tex=[x for x in nt.nodes if x.type=='TEX_IMAGE'][0];e=nt.nodes.new("ShaderNodeEmission")
    nt.links.new(tex.outputs[0],e.inputs[0]);nt.links.new(e.outputs[0],nt.nodes["Material Output"].inputs[0])
def em(col):
    mm=bpy.data.materials.new("g");mm.use_nodes=True;e=mm.node_tree.nodes.new("ShaderNodeEmission");e.inputs[0].default_value=(*col,1)
    mm.node_tree.links.new(e.outputs[0],mm.node_tree.nodes["Material Output"].inputs[0]);return mm
GR=em((0,0.4,1));RO=em((1,0,0))
def barre(a,b,ep,m):
    d=b-a;bpy.ops.mesh.primitive_cylinder_add(radius=ep,depth=d.length,location=(a+b)/2);o=bpy.context.object
    o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(m)
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=4;s.cycles.device='CPU';s.view_settings.view_transform='Standard'
bpy.ops.object.camera_add();c=bpy.context.object;s.camera=c;c.data.type='ORTHO'
ppm=180
# nom : (axe regardé, coordonnée du mur, intervalle horizontal, profondeur gardée devant le mur, au-delà)
MURS={"A-tete":("L",-2.40,(-2.7,2.4),0.75,0.5),"C-pied":("L",1.78,(-2.7,2.4),0.75,0.5),
      "B-placard":("T",-2.52,(-2.6,2.0),1.15,0.3),"D-fenetre":("T",2.20,(-2.6,2.0),0.75,0.9)}
grille=[]
for nom,(ax,w,(h0,h1),av,ap) in MURS.items():
    for o in grille: bpy.data.objects.remove(o)
    grille=[]
    sens=1 if w>0 else -1                       # on regarde vers le mur, depuis l'intérieur
    dirn=(U if ax=="T" else RT)*sens; lat=dirn.cross(Z)   # droite de l'image
    def Q(h,zz,d): 
        base=(P(w,0,0) if ax=="T" else P(0,w,0))
        axe=(RT if ax=="T" else U)
        # h : coordonnée le long du mur (L pour B/D, T pour A/C)
        return base+axe*h+Z*zz+dirn*d
    for k in range(int(h0*2)-1,int(h1*2)+2):
        barre(Q(k/2,-0.1,-av+0.05),Q(k/2,2.5,-av+0.05),0.004 if k%2 else 0.007,RO if k==0 else GR);grille.append(bpy.context.object)
    for k in range(0,5):
        barre(Q(h0,k/2,-av+0.05),Q(h1,k/2,-av+0.05),0.004 if k%2 else 0.007,GR);grille.append(bpy.context.object)
    W=h1-h0;H=2.6
    s.render.resolution_x=int(W*ppm);s.render.resolution_y=int(H*ppm);c.data.ortho_scale=W
    hm=(h0+h1)/2;c.location=Q(hm,1.15,-av-5);c.data.clip_start=5;c.data.clip_end=5+av+ap
    m=mathutils.Matrix((lat,Z,-dirn)).transposed();c.rotation_euler=m.to_euler()
    # sens de lecture : la droite de l'image va-t-elle vers +h ?
    axe=(RT if ax=="T" else U);print("ELEV",nom,"droite = +h" if lat.dot(axe)>0 else "droite = -h",flush=True)
    s.render.filepath=OUT+nom+".png";bpy.ops.render.render(write_still=True)
