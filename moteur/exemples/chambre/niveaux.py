import bpy,sys,collections,math
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
o=[o for o in bpy.data.objects if o.type=='MESH'][0]
M=o.matrix_world; R=M.to_3x3()
up=collections.Counter(); dn=collections.Counter(); vert=0
for p in o.data.polygons:
    n=(R@p.normal).normalized(); z=(M@p.center).z; a=p.area
    if n.z>0.9: up[round(z,1)]+=a
    elif n.z<-0.9: dn[round(z,1)]+=a
    elif abs(n.z)<0.2: vert+=a
print("SOLS (face vers le haut, m2):",sorted([(k,round(v,1)) for k,v in up.items() if v>0.3]))
print("PLAFONDS:",sorted([(k,round(v,1)) for k,v in dn.items() if v>0.3]))
print("verticales m2",round(vert,1))
