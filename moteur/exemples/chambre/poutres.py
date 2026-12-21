# Plafond de la chambre : hauteurs des sous-faces (plafond, solives, poutre, linteau) et position des solives le long de L.
# usage : blender -b --python poutres.py -- scaniverse.glb
import bpy,sys,collections
from mathutils import Vector
GLB=sys.argv[sys.argv.index("--")+1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
o=[o for o in bpy.data.objects if o.type=='MESH'][0];M=o.matrix_world;R=M.to_3x3()
C=Vector((0.151,-0.143,0));U=Vector((-0.809,-0.588,0)).normalized();RT=Vector((0,0,1)).cross(U)
zones={"poutre T0.30-0.55":(0.30,0.55),"travee_fenetre T0.7-2.0":(0.7,2.0),"travee_placard T-1.4-0.1":(-1.4,0.1),"linteau T-1.85--1.45":(-1.85,-1.45),"renfoncement T-2.4--1.9":(-2.4,-1.9)}
hz={k:collections.Counter() for k in zones};hl={k:collections.Counter() for k in zones}
for p in o.data.polygons:
    n=(R@p.normal).normalized()
    if n.z>-0.8: continue
    c=M@p.center
    if c.z<1.5: continue
    v=c-C;v.z=0;t=v.dot(U);l=v.dot(RT)
    for k,(a,b) in zones.items():
        if a<t<b and -2.3<l<1.7:
            hz[k][round(c.z*50)/50]+=p.area
            if c.z<2.15: hl[k][round(l*20)/20]+=p.area
for k in zones:
    print("==",k,"Z :",[(z,round(a,2)) for z,a in sorted(hz[k].items()) if a>0.03])
    print("   sous 2,15 m, par L :",[(l,round(a*100)) for l,a in sorted(hl[k].items()) if a>0.004])
