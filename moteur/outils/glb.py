import bpy,sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
for o in bpy.data.objects:
    if o.type=='MESH':
        import mathutils
        bb=[o.matrix_world@mathutils.Vector(c) for c in o.bound_box]
        print("MESH",o.name,len(o.data.vertices),len(o.data.polygons),[round(min(v[i] for v in bb),2) for i in range(3)],[round(max(v[i] for v in bb),2) for i in range(3)],[m.name for m in o.data.materials])
for i in bpy.data.images: print("IMG",i.name,i.size[:])
