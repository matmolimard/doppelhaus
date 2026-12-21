import bpy,sys,math,collections
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-2])
Z0=float(sys.argv[-1])
o=[o for o in bpy.data.objects if o.type=='MESH'][0];M=o.matrix_world;R=M.to_3x3()
ang=collections.Counter();F=[];W=[]
for p in o.data.polygons:
    n=(R@p.normal).normalized();c=M@p.center
    if abs(n.z)<0.3 and Z0+0.1<c.z<Z0+2.3:
        ang[round(math.degrees(math.atan2(n.y,n.x))%180)]+=p.area;W.append((c,p.area))
    if n.z>0.85 and abs(c.z-Z0)<0.15: F.append((c,p.area))
a=max(range(180),key=lambda k:sum(ang.get((k+i)%180,0) for i in (-2,-1,0,1,2)))
print("normale murs dominante",a)
# axe du couloir = perpendiculaire à la normale dominante
th=math.radians(a+90);U=Vector((math.cos(th),math.sin(th),0));RT=U.cross(Vector((0,0,1)))
fx=sum(c.x*w for c,w in F)/sum(w for c,w in F);fy=sum(c.y*w for c,w in F)/sum(w for c,w in F);C=Vector((fx,fy,0))
h=collections.Counter()
for c,w in W:
    v=c-C;v.z=0;h[(round(v.dot(U)*2)/2,round(v.dot(RT)*4)/4)]+=w
Ts=sorted(set(k[0] for k in h));Ls=sorted(set(k[1] for k in h))
print("C",round(fx,3),round(fy,3),"U",round(U.x,3),round(U.y,3))
print("        "+" ".join(f"{t:5.1f}" for t in Ts if -8<=t<=8))
for L in Ls:
    if -2.5<=L<=2.5: print(f"L {L:5.2f} "+" ".join(f"{h.get((t,L),0):5.2f}" for t in Ts if -8<=t<=8))
hf=collections.Counter()
for c,w in F:
    v=c-C;v.z=0;hf[(round(v.dot(U)),round(v.dot(RT)*2)/2)]+=w
print("SOL");Lf=sorted(set(k[1] for k in hf))
for L in Lf:
    if -3<=L<=3: print(f"L {L:5.2f} "+" ".join(f"{hf.get((t,L),0):4.1f}" for t in range(-8,9)))
