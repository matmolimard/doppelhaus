import bpy,sys,collections
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
o=[o for o in bpy.data.objects if o.type=='MESH'][0];M=o.matrix_world;R=M.to_3x3()
C=Vector((-1.385,-0.264,0));U=Vector((-0.07,0.998,0)).normalized();RT=U.cross(Vector((0,0,1)))
h=collections.Counter();hz=collections.Counter()
for p in o.data.polygons:
    c=M@p.center;n=(R@p.normal).normalized()
    v=c-C;v.z=0;t=v.dot(U);l=v.dot(RT)
    if n.z<-0.8 and -1.1<l<-0.3 and c.z>3.8:
        h[(round(t*20)/20,round(c.z,2) if False else round(c.z*20)/20)]+=p.area
        hz[round(c.z*50)/50]+=p.area
print("Z",sorted((k,round(v,2)) for k,v in hz.items() if v>0.05))
Zs=sorted(set(k[1] for k in h))
for t in [x/20 for x in range(-125,80)]:
    row=" ".join(f"{h.get((t,z),0)*100:4.0f}" for z in Zs)
    print(f"T {t:6.2f} {row}")
print("Zs",Zs)
