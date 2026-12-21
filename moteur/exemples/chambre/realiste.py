# Maquette de la chambre, dessinée aux mesures du scan (repère local : X = T le long de U, Y = L vers la gauche de U, Z depuis le sol).
# Repère du scan : C=(0.151,-0.143), U=(-0.809,-0.588) (calage.py, sol à z=0).
#   mur A (tête de lit, papier peint) : Y = -2.40      mur C (pied, niche) : Y = +1.78
#   mur B (placard, porte, radiateur) : X = -1.80 (façade du placard) / -2.52 (renfoncement de la porte)
#   mur D (fenêtre)                    : X = +2.24
# usage : blender -b --python realiste.py -- (essai|planches|web|film) prefixe_sortie
#   REALISTE=1 : matières photographiées, chanfreins, AgX, profondeur de champ
#   PAPIERS='[["nom","chemin.jpg",53],...]' : motifs de papier peint (chemin, largeur du raccord en cm)
import bpy,sys,math,os,json,random,bmesh
from mathutils import Vector
MODE,OUT=sys.argv[-2:]
DOSSIER=os.path.dirname(os.path.abspath(__file__))
random.seed(4)
def lin(h):
    h=h.lstrip("#");c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in c)
def chemin(nom):
    """Cherche une image à côté du script, dans papiers/, puis dans textures/."""
    if os.path.isabs(nom) and os.path.exists(nom): return nom
    for d in (DOSSIER,os.path.join(DOSSIER,"papiers"),os.path.join(DOSSIER,"textures")):
        p=os.path.join(d,nom)
        if os.path.exists(p): return p
    raise FileNotFoundError(nom)

# ---------- le papier peint : le seul élément de couleur, interchangeable ----------
# (nom, image du motif, largeur du raccord en cm). L'image est répétée telle quelle : elle doit raccorder.
PAPIERS=[("botanique","botanique.jpg",53),("rayure","rayure.jpg",53),("geometrique","geometrique.jpg",53)]
if os.environ.get("PAPIERS"): PAPIERS=[tuple(x) for x in json.loads(os.environ["PAPIERS"])]

# ---------- mesures (relevées sur le scan, voir elevation.py et poutres.py) ----------
XB,XR,XD=-1.80,-2.52,2.24          # façade du placard, mur du renfoncement (porte), mur de la fenêtre
YA,YC=-2.40,1.78                   # mur de tête de lit, mur du pied
HP=2.20                            # plafond entre solives (donné par l'utilisateur)
HS=2.10                            # dessous des solives
HPOU=1.92                          # dessous de la poutre maîtresse et du linteau du placard
POUTRE=(0.32,0.52)                 # poutre maîtresse, X ; elle va du mur A au mur C
LINTEAU=(-1.80,-1.58)              # poutre au-dessus du placard, X
SOLIVES=[-2.02,-1.58,-1.15,-0.75,-0.33,0.07,0.50,0.92,1.35]   # Y des solives (entraxe ≈ 0,42), qui vont de B à D
PLACARD=(YA,-0.15)                 # Y du placard : trois portes coulissantes jusque sous le linteau
PORTE=(0.02,0.80,2.00)             # porte d'entrée dans le renfoncement : y0, y1, hauteur ; poignée côté y0
RADIATEUR=(0.87,1.73,0.12,0.95)    # y0, y1, z0, z1
FEN=(-0.20,0.93,0.62,2.05,0.70)    # embrasure : y0, y1, appui, linteau, profondeur du mur
FENX=XD+0.48                       # plan de la fenêtre dans l'embrasure
NICHE=(0.97,1.86,1.79,0.30,[0.40,0.76,1.39])   # x0, x1, hauteur, profondeur, tablettes
LIT=(-0.90,0.70,YA+0.02,YA+1.98)   # sommier 160 x 196
BANC=(-0.95,0.75,-0.31,0.02)       # banc de bois brut, au pied du lit, à 10 cm du sommier
TAPIS=(-1.25,1.10,-0.65,0.92)
LAMPES=[-1.07,0.82]                # baladeuses, X, sur le mur A
EPM=0.25                           # épaisseur des murs ordinaires

bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
def mat(nom,col,rough=0.6,**kw):
    m=bpy.data.materials.new(nom);m.use_nodes=True;b=m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*(lin(col) if isinstance(col,str) else col),1);b.inputs["Roughness"].default_value=rough
    for k,v in kw.items(): b.inputs[k].default_value=v
    return m
PEINTURE=mat("peinture","#EFEBE3",0.92)    # murs : blanc mat
BLANC=mat("boiseries","#ECE8DF",0.35)      # poutres, solives, menuiseries, placard, niche : blanc satiné
PLAF=mat("plafond_blanc","#F2EEE6",0.85)
PORTEM=mat("porte","#ECE8DF",0.33)
PVC=mat("pvc","#F4F3EF",0.25)
FER=mat("fer","#1A1A1A",0.4,Metallic=0.6)
LAITON=mat("laiton","#B08D57",0.3,Metallic=0.9)
BOIS_CLAIR=mat("echelle","#8B6A45",0.6)
BOIS_COURBE=mat("bistrot","#4A3020",0.45)
CANNAGE=mat("cannage","#A8865A",0.7)
OSIER=mat("osier","#9C7A4E",0.85)
VELOURS=mat("fauteuil","#45594C",0.85)
ETOILE=mat("etoile","#A3141C",0.6)
VERRE=bpy.data.materials.new("verre");VERRE.use_nodes=True;b=VERRE.node_tree.nodes["Principled BSDF"]
b.inputs["Transmission Weight"].default_value=1;b.inputs["Roughness"].default_value=0.05;b.inputs["IOR"].default_value=1.45

def boite(x0,x1,y0,y1,z0,z1,m,nom="b"):
    bpy.ops.mesh.primitive_cube_add(size=1,location=((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))
    o=bpy.context.object;o.name=nom;o.scale=(abs(x1-x0),abs(y1-y0),abs(z1-z0))
    bpy.ops.object.transform_apply(scale=True);o.data.materials.append(m);return o
def cyl(r,p0,p1,m,nom="cyl",v=16):
    p0,p1=Vector(p0),Vector(p1);d=p1-p0
    bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d.length,location=(p0+p1)/2,vertices=v);o=bpy.context.object;o.name=nom
    o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(m);return o
def sphere(r,p,m,nom="sph"):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r,location=p,segments=24,ring_count=12);o=bpy.context.object;o.name=nom
    bpy.ops.object.shade_smooth();o.data.materials.append(m);return o

# ---------- papier peint (mur A) ----------
PAPIER=bpy.data.materials.new("papier_peint");PAPIER.use_nodes=True;nt=PAPIER.node_tree;bs=nt.nodes["Principled BSDF"]
geo=nt.nodes.new("ShaderNodeNewGeometry");sep=nt.nodes.new("ShaderNodeSeparateXYZ");cmb=nt.nodes.new("ShaderNodeCombineXYZ")
nt.links.new(geo.outputs["Position"],sep.inputs[0])
PAP_MAP=nt.nodes.new("ShaderNodeMapping")
nt.links.new(sep.outputs["X"],cmb.inputs["X"]);nt.links.new(sep.outputs["Z"],cmb.inputs["Y"]);nt.links.new(cmb.outputs[0],PAP_MAP.inputs[0])
PAP_IMG=nt.nodes.new("ShaderNodeTexImage");PAP_IMG.extension='REPEAT';nt.links.new(PAP_MAP.outputs[0],PAP_IMG.inputs[0])
nt.links.new(PAP_IMG.outputs[0],bs.inputs["Base Color"]);bs.inputs["Roughness"].default_value=0.75
# NB : la projection rend l'image en miroir vue depuis la chambre ; fournir le motif retourné horizontalement (cas des panoramiques).
def papier_peint(image,raccord_cm,x0=XB):
    """Pose le motif `image` au raccord `raccord_cm` (largeur d'un lé) sur le mur A, en partant de l'angle du placard."""
    im=bpy.data.images.load(chemin(image),check_existing=True);PAP_IMG.image=im
    w=raccord_cm/100;h=w*im.size[1]/im.size[0]
    PAP_MAP.inputs["Scale"].default_value=(1/w,1/h,1);PAP_MAP.inputs["Location"].default_value=(-x0/w,0,0)
papier_peint(*PAPIERS[0][1:])

# ---------- sol : stratifié chêne blanchi ----------
SOL=mat("sol","#CFC8BC",0.45)

# ---------- sol, murs, plafond ----------
boite(XR,XD+0.02,YA,YC,-0.05,0,SOL,"sol")
boite(XB-0.002,XD+0.002,YA-0.012,YA,0,HP+0.01,PAPIER,"papier_peint")          # le lé posé sur le mur A
boite(XR-EPM,XD+EPM,YA-EPM,YA-0.012,-0.05,HP+0.05,PEINTURE,"mur_A")
def mur_C(x0,x1,z0=-0.05,z1=HP+0.05): boite(x0,x1,YC,YC+0.45,z0,z1,PEINTURE,"mur_C")
x0n,x1n,hn,pn,tabl=NICHE
mur_C(XR-EPM,x0n);mur_C(x1n,XD+EPM);mur_C(x0n,x1n,hn,HP+0.05)
boite(x0n,x1n,YC+pn,YC+pn+0.1,-0.05,hn,PEINTURE,"fond_niche")
# mur D, percé de l'embrasure de la fenêtre (mur épais)
fy0,fy1,fz0,fz1,fp=FEN
def mur_D(y0,y1,z0=-0.05,z1=HP+0.05): boite(XD,XD+fp,y0,y1,z0,z1,PEINTURE,"mur_D")
mur_D(YA-EPM,fy0);mur_D(fy1,YC+EPM);mur_D(fy0,fy1,-0.05,fz0-0.04);mur_D(fy0,fy1,fz1,HP+0.05)
boite(XD-0.03,FENX,fy0-0.02,fy1+0.02,fz0-0.04,fz0,mat("tablette","#E9E5DC",0.4),"tablette")
# mur B : placard plein jusqu'au mur du renfoncement, porte et radiateur dans le renfoncement
boite(XR-EPM,XB-0.06,YA,PLACARD[1],-0.05,HP+0.05,PEINTURE,"fond_placard")
boite(XR,XB,PLACARD[1],PLACARD[1]+0.08,-0.05,HP+0.05,PEINTURE,"joue_placard")
py0,py1,ph=PORTE
def mur_B(y0,y1,z0=-0.05,z1=HP+0.05): boite(XR-EPM,XR,y0,y1,z0,z1,PEINTURE,"mur_B")
mur_B(PLACARD[1],py0);mur_B(py1,YC+EPM);mur_B(py0,py1,ph,HP+0.05)
# plafond, solives, poutre maîtresse, linteau du placard
boite(XR-0.05,XD+0.05,YA-0.05,YC+0.05,HP,HP+0.06,PLAF,"plafond")
for y in SOLIVES: boite(XR,XD,y-0.045,y+0.045,HS,HP-0.002,BLANC,"solive")
boite(POUTRE[0],POUTRE[1],YA,YC,HPOU,HS,BLANC,"poutre")
boite(LINTEAU[0]-0.06,LINTEAU[1],YA,YC,HPOU,HS,BLANC,"linteau")
# plinthes (blanches)
def plinthe_x(x0,x1,y,s_): boite(x0,x1,y,y+s_*0.012,0,0.08,BLANC,"plinthe")
def plinthe_y(y0,y1,x,s_): boite(x,x+s_*0.012,y0,y1,0,0.08,BLANC,"plinthe")
plinthe_x(XB,XD,YA,1);plinthe_x(XR,x0n,YC,-1);plinthe_x(x1n,XD,YC,-1)
plinthe_y(YA,fy0,XD,-1);plinthe_y(fy1,YC,XD,-1);plinthe_y(py1+0.07,YC,XR,1)

# ---------- placard : trois portes coulissantes blanches, sur deux rails ----------
n=3;w=(PLACARD[1]-PLACARD[0])/n
for i in range(n):
    y0=PLACARD[0]+i*w-(0.02 if i else 0);y1=PLACARD[0]+(i+1)*w+(0.02 if i<n-1 else 0)
    xa=XB-(0.025 if i%2 else 0.0)
    boite(xa-0.02,xa,y0,y1,0.01,HPOU-0.005,BLANC,"porte_placard")
    for yy in (y0,y1-0.018): boite(xa-0.028,xa,yy,yy+0.018,0.01,HPOU-0.005,mat("profil","#D9D6CF",0.3,Metallic=0.4),"profil")
boite(XB-0.05,XB,PLACARD[0],PLACARD[1],0,0.012,FER,"rail_bas")

# ---------- porte d'entrée : à panneaux, blanche ----------
e=0.065;xp=XR+0.005
boite(xp,xp+0.015,py0-e,py0,0,ph+e,PORTEM,"chambranle");boite(xp,xp+0.015,py1,py1+e,0,ph+e,PORTEM,"chambranle");boite(xp,xp+0.015,py0-e,py1+e,ph,ph+e,PORTEM,"chambranle")
xv=XR-0.03   # vantail en retrait dans l'huisserie
boite(xv-0.04,xv,py0,py1,0,ph,PORTEM,"vantail")
for z0,z1 in ((0.15,0.85),(1.00,ph-0.15)):
    boite(xv,xv+0.008,py0+0.10,py1-0.10,z0,z1,PORTEM,"moulure_cadre")
    boite(xv,xv+0.012,py0+0.13,py1-0.13,z0+0.03,z1-0.03,PORTEM,"panneau")
cyl(0.009,(xv+0.005,py0+0.07,1.0),(xv+0.07,py0+0.07,1.0),LAITON,"poignee")
cyl(0.009,(xv+0.065,py0+0.07,1.0),(xv+0.065,py0+0.16,1.0),LAITON,"poignee")
boite(xv,xv+0.006,py0+0.045,py0+0.095,0.90,1.10,LAITON,"plaque")
for z in (0.25,ph-0.3): boite(xv,xv+0.02,py1-0.02,py1,z,z+0.11,LAITON,"charniere")

# ---------- radiateur à panneaux et sa colonne ----------
ry0,ry1,rz0,rz1=RADIATEUR
boite(XR+0.02,XR+0.10,ry0,ry1,rz0,rz1,BLANC,"radiateur")
k=ry0+0.02
while k<ry1-0.02: boite(XR+0.10,XR+0.115,k,k+0.012,rz0+0.04,rz1-0.04,BLANC,"ailette");k+=0.035
cyl(0.012,(XR+0.06,ry0-0.04,0.10),(XR+0.06,ry0-0.04,HP),BLANC,"colonne")
for z in (0.25,1.7): boite(XR,XR+0.012,ry0-0.07,ry0-0.01,z,z+0.03,BLANC,"collier")

# ---------- niche-bibliothèque, encadrement blanc ----------
ee=0.06
boite(x0n-ee,x0n,YC-0.02,YC,0,hn+ee,BLANC,"encadrement");boite(x1n,x1n+ee,YC-0.02,YC,0,hn+ee,BLANC,"encadrement");boite(x0n-ee,x1n+ee,YC-0.02,YC,hn,hn+ee,BLANC,"encadrement")
for z in tabl: boite(x0n,x1n,YC,YC+pn,z-0.025,z,BLANC,"tablette_niche")
cols=["#7A2E2E","#2E4A6B","#B89B5E","#3E5B45","#8C6D4F","#D9CBB0","#4B3B55","#A0522D","#556B7A","#3A3A3A"]
for z,remp in ((tabl[0],0.85),(tabl[1],0.55),(tabl[2],0.75)):
    x=x0n+0.03
    while x<x0n+0.03+(x1n-x0n-0.06)*remp:
        wl=random.uniform(0.02,0.045);hl=random.uniform(0.18,0.27)
        boite(x,x+wl,YC+0.04,YC+pn-0.04+random.uniform(-0.02,0.0),z,z+hl,mat("livre",random.choice(cols),0.6),"livre");x+=wl+0.002
cyl(0.11,(x0n+0.25,YC+0.05,0),(x0n+0.25,YC+0.05,0.25),OSIER,"panier",24)
boite(x1n-0.32,x1n-0.05,YC+0.05,YC+0.25,tabl[1],tabl[1]+0.12,OSIER,"boite_osier")
cyl(0.07,(x0n+0.15,YC+0.12,tabl[1]+0.17),(x0n+0.15,YC+0.12,tabl[1]+0.33),mat("abat_jour","#4A4136",0.9),"lampe_niche",24)

# ---------- fenêtre PVC blanche à deux vantaux, dans l'embrasure ----------
wy0,wy1=fy0+0.06,fy1-0.06;wz0,wz1=fz0+0.02,fz1-0.05;cf=0.07
boite(FENX,FENX+0.07,wy0,wy1,wz0,wz0+cf,PVC,"dormant");boite(FENX,FENX+0.07,wy0,wy1,wz1-cf,wz1,PVC,"dormant")
boite(FENX,FENX+0.07,wy0,wy0+cf,wz0,wz1,PVC,"dormant");boite(FENX,FENX+0.07,wy1-cf,wy1,wz0,wz1,PVC,"dormant")
ym=(wy0+wy1)/2;boite(FENX-0.01,FENX+0.07,ym-0.05,ym+0.05,wz0,wz1,PVC,"battement")
for a,b_ in ((wy0+cf,ym-0.05),(ym+0.05,wy1-cf)):
    boite(FENX-0.005,FENX+0.06,a,a+0.05,wz0+cf,wz1-cf,PVC,"ouvrant");boite(FENX-0.005,FENX+0.06,b_-0.05,b_,wz0+cf,wz1-cf,PVC,"ouvrant")
    boite(FENX-0.005,FENX+0.06,a,b_,wz0+cf,wz0+cf+0.06,PVC,"ouvrant");boite(FENX-0.005,FENX+0.06,a,b_,wz1-cf-0.06,wz1-cf,PVC,"ouvrant")
    boite(FENX+0.025,FENX+0.03,a+0.05,b_-0.05,wz0+cf+0.06,wz1-cf-0.06,VERRE,"vitre")
boite(FENX-0.06,FENX-0.005,ym+0.02,ym+0.04,1.20,1.32,PVC,"cremone")
# dehors : volets ouverts, cour claire (lumière du jour)
DEHORS=bpy.data.materials.new("dehors");DEHORS.use_nodes=True;bb=DEHORS.node_tree.nodes["Principled BSDF"]
bb.inputs["Base Color"].default_value=(*lin("#C9CFC8"),1);bb.inputs["Emission Color"].default_value=(*lin("#DDE3E6"),1);bb.inputs["Emission Strength"].default_value=2.5
boite(XD+fp+0.6,XD+fp+0.65,fy0-1,fy1+1,fz0-1,fz1+1,DEHORS,"dehors")

# ---------- rideaux rayés sur tringle, du sol au plafond ----------
RIDEAU=bpy.data.materials.new("rideau");RIDEAU.use_nodes=True;nt=RIDEAU.node_tree;bs=nt.nodes["Principled BSDF"]
g2=nt.nodes.new("ShaderNodeNewGeometry");sp2=nt.nodes.new("ShaderNodeSeparateXYZ");nt.links.new(g2.outputs["Position"],sp2.inputs[0])
mt=nt.nodes.new("ShaderNodeMath");mt.operation='MULTIPLY';mt.inputs[1].default_value=1/0.045;nt.links.new(sp2.outputs["Y"],mt.inputs[0])
fr=nt.nodes.new("ShaderNodeMath");fr.operation='FRACT';nt.links.new(mt.outputs[0],fr.inputs[0])
cr=nt.nodes.new("ShaderNodeValToRGB");cr.color_ramp.interpolation='CONSTANT'
cr.color_ramp.elements[0].color=(*lin("#CDBFA6"),1);cr.color_ramp.elements[1].position=0.78;cr.color_ramp.elements[1].color=(*lin("#6B5A47"),1)
e3=cr.color_ramp.elements.new(0.88);e3.color=(*lin("#CDBFA6"),1)
nt.links.new(fr.outputs[0],cr.inputs[0]);nt.links.new(cr.outputs[0],bs.inputs["Base Color"]);bs.inputs["Roughness"].default_value=0.95
bs.inputs["Subsurface Weight"].default_value=0.0
def rideau(y0,y1,x,z0,z1,plis=9,amp=0.035):
    # plis inégaux d'un pli à l'autre, plus creusés en bas qu'à la tringle, légère ondulation en long
    bm=bmesh.new();nw=plis*12;nz=16;rng=random.Random(int(y0*1000));ph=[rng.uniform(0.7,1.35) for _ in range(plis+2)];dec=[rng.uniform(-0.15,0.15) for _ in range(plis+2)]
    rangs=[]
    for k in range(nz+1):
        h=k/nz;z=z0+(z1-z0)*h;rg=[]
        for i in range(nw+1):
            t=i/nw;p_=t*plis;ia=min(int(p_),plis);fa=p_-ia;a_=ph[ia]*(1-fa)+ph[ia+1]*fa;dd=dec[ia]*(1-fa)+dec[ia+1]*fa
            ampz=amp*a_*(1.3-0.45*h)
            y=y0+(y1-y0)*t;xx=x-ampz*(0.5+0.5*math.cos(2*math.pi*(plis*t+dd*(1-h))))
            rg.append(bm.verts.new((xx,y,z)))
        rangs.append(rg)
    for k in range(nz):
        for i in range(nw): bm.faces.new((rangs[k][i],rangs[k][i+1],rangs[k+1][i+1],rangs[k+1][i]))
    me=bpy.data.meshes.new("rideau");bm.to_mesh(me);o=bpy.data.objects.new("rideau",me);bpy.context.collection.objects.link(o)
    me.materials.append(RIDEAU);sd=o.modifiers.new("ep","SOLIDIFY");sd.thickness=0.006;ss=o.modifiers.new("lisse","SUBSURF");ss.levels=1;ss.render_levels=1
    for p in me.polygons: p.use_smooth=True
    return o
TRINGLE=(-0.55,1.25,2.03)
rideau(TRINGLE[0]+0.02,0.02,XD-0.09,0.01,TRINGLE[2]-0.03);rideau(0.70,TRINGLE[1]-0.02,XD-0.09,0.01,TRINGLE[2]-0.03)
cyl(0.010,(XD-0.11,TRINGLE[0]-0.04,TRINGLE[2]),(XD-0.11,TRINGLE[1]+0.04,TRINGLE[2]),FER,"tringle")
for y in (TRINGLE[0],TRINGLE[1]): cyl(0.008,(XD,y,TRINGLE[2]),(XD-0.12,y,TRINGLE[2]),FER,"support")

# ---------- lit : textiles tombés par simulation de tissu, coussins gonflés, peau de mouton à poils ----------
# Rien n'est une boîte : sommier et matelas arrondis, couette puis plaid lâchés sur le lit (cloth, modificateur appliqué),
# coussins et oreillers modelés en forme de coussin, peau de mouton drapée sur le banc puis couverte de poils (hors web).
lx0,lx1,ly0,ly1=LIT
WEB=(MODE=="web")
def objet_bm(bm,nom,m):
    me=bpy.data.meshes.new(nom);bm.to_mesh(me);bm.free();o=bpy.data.objects.new(nom,me);bpy.context.collection.objects.link(o)
    if m: me.materials.append(m)
    return o
def actif(o):
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
def appliquer(o,noms=None):
    actif(o)
    for md in list(o.modifiers):
        if noms is None or md.name in noms: bpy.ops.object.modifier_apply(modifier=md.name)
def lisse(o,angle=None):
    actif(o)
    if angle is None: bpy.ops.object.shade_smooth()
    else:
        try: bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
        except Exception: bpy.ops.object.shade_smooth()
def boite_ronde(x0,x1,y0,y1,z0,z1,m,nom,r,seg=5):
    o=boite(x0,x1,y0,y1,z0,z1,m,nom);md=o.modifiers.new("arrondi","BEVEL");md.width=r;md.segments=seg
    appliquer(o);lisse(o,35);return o
def uv_metres(o):
    """UV « metres » posée par projection en boîte, en mètres : les motifs gardent leur taille réelle."""
    me=o.data;uv=me.uv_layers.new(name="metres")
    for p in me.polygons:
        n=p.normal;ax=max(range(3),key=lambda k:abs(n[k]))
        for li in p.loop_indices:
            c=me.vertices[me.loops[li].vertex_index].co;w=o.matrix_world@c
            uv.data[li].uv=(w.y,w.z) if ax==0 else (w.x,w.z) if ax==1 else (w.x,w.y)
def nappe(x0,x1,y0,y1,z,nx,ny,nom,m,forme=None,rot=0.0,onde=None):
    """Drap plat quadrillé (UV « metres »), éventuellement découpé par forme(x,y) et tourné de rot autour de son centre."""
    bm=bmesh.new();uv=bm.loops.layers.uv.new("metres")
    vs=[[bm.verts.new((x0+(x1-x0)*i/nx,y0+(y1-y0)*j/ny,z)) for j in range(ny+1)] for i in range(nx+1)]
    for i in range(nx):
        for j in range(ny):
            f=bm.faces.new((vs[i][j],vs[i+1][j],vs[i+1][j+1],vs[i][j+1]))
            for l in f.loops: l[uv].uv=(l.vert.co.x,l.vert.co.y)
    if forme: bmesh.ops.delete(bm,geom=[v for v in bm.verts if not forme(v.co.x,v.co.y)],context='VERTS')
    cx,cy=(x0+x1)/2,(y0+y1)/2;c,s_=math.cos(rot),math.sin(rot)
    for v in bm.verts:
        dx,dy=v.co.x-cx,v.co.y-cy;v.co.x,v.co.y=cx+c*dx-s_*dy,cy+s_*dx+c*dy
        if onde: v.co.z+=onde(dx,dy)
    o=objet_bm(bm,nom,m);lisse(o);return o
def tomber(o,obstacles,images,masse=0.3,raideur=15,flexion=0.5,friction=5,dist=0.01,retrait=0.0,qualite=8,epais={}):
    """Simulation de tissu de `images` pas, puis modificateur appliqué : la forme reste, la simulation disparaît."""
    # l'obstacle sans ses modificateurs : un coussin à couture en lame de couteau, ou une couette épaissie qui se recoupe
    # dans ses plis, piègent le tissu et le font exploser (essais du 06/12) ; `epais` remplace l'épaisseur omise
    caches=[md for c in obstacles for md in c.modifiers if md.type!='COLLISION' and md.show_viewport]
    for md in caches: md.show_viewport=False
    for c in obstacles:
        if not any(md.type=='COLLISION' for md in c.modifiers): c.modifiers.new("collision","COLLISION")
        c.collision.thickness_outer=epais.get(c.name,0.01);c.collision.cloth_friction=friction   # plus mince, le tissu traverse (essai du 06/12)
    if os.environ.get("DEBUG_TISSU"): print("obstacles",[(c.name,c.collision.use,[m.type for m in c.modifiers],tuple(round(x,2) for x in c.location)) for c in obstacles],flush=True)
    cl=o.modifiers.new("tissu","CLOTH");st=cl.settings
    st.quality=qualite;st.mass=masse;st.tension_stiffness=raideur;st.compression_stiffness=raideur;st.shear_stiffness=raideur/3
    st.bending_stiffness=flexion;st.air_damping=1.5;st.shrink_min=retrait
    cs=cl.collision_settings;cs.distance_min=dist;cs.collision_quality=3;cs.use_self_collision=False
    cl.point_cache.frame_start=1;cl.point_cache.frame_end=images
    for f in range(1,images+1): s.frame_set(f)
    appliquer(o,["tissu"]);s.frame_set(1)
    for md in caches: md.show_viewport=True
    for c in obstacles:
        for md in [md for md in c.modifiers if md.type=='COLLISION']: c.modifiers.remove(md)
    me=o.data;lg=max((me.vertices[e.vertices[0]].co-me.vertices[e.vertices[1]].co).length for e in me.edges)
    zs=[v.co.z for v in me.vertices];xs=[v.co.x for v in me.vertices];ys=[v.co.y for v in me.vertices]
    print("tissu tombé :",o.name,"arête max %.3f"%lg,"x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f"%(min(xs),max(xs),min(ys),max(ys),min(zs),max(zs)),flush=True)
def coussin(L,H,T,nom,m,n=30,creux=0.07,frange=None,mf=None):
    """Coussin gonflé : deux faces bombées qui se rejoignent sur une couture pincée ; frange de brins sur le pourtour."""
    def P(u,v,sg):
        f=(max(0.0,1-u*u)**0.42)*(max(0.0,1-v*v)**0.42)
        return (u*L/2*(1-creux*(1-v*v)),v*H/2*(1-creux*(1-u*u)),sg*T*f)
    bm=bmesh.new();uv=bm.loops.layers.uv.new("metres")
    for sg in (1,-1):
        g=[[bm.verts.new(P(-1+2*i/n,-1+2*j/n,sg)) for j in range(n+1)] for i in range(n+1)]
        for i in range(n):
            for j in range(n):
                q=(g[i][j],g[i+1][j],g[i+1][j+1],g[i][j+1])
                f=bm.faces.new(q if sg>0 else q[::-1])
                for l in f.loops: l[uv].uv=(l.vert.co.x+(0 if sg>0 else 1),l.vert.co.y)
    bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5)
    for f in bm.faces:   # normales vers l'extérieur (recalc_face_normals en laissait la moitié dedans : coussins cuits en noir)
        if f.normal.dot(f.calc_center_median())<0: f.normal_flip()
    o=objet_bm(bm,nom,m);lisse(o);sd=o.modifiers.new("lisse","SUBSURF");sd.levels=1;sd.render_levels=2
    fr=None
    if frange:
        bm=bmesh.new();rng=random.Random(len(nom)+int(L*100));k=0
        for cote in range(4):
            for t in [-1+2*i/int(L/0.003) for i in range(int(L/0.003)+1)]:
                u,v=[(t,-1),(1,t),(t,1),(-1,t)][cote];du,dv=[(0,-1),(1,0),(0,1),(-1,0)][cote]
                b=Vector(P(u,v,1));d=Vector((du,dv,0));tg=Vector((-dv,du,0))
                lg=frange*rng.uniform(0.6,1.15);w=0.0013;dz=rng.uniform(-0.014,0.006)
                a=b-tg*w;b2=b+tg*w;e=b+d*lg+Vector((0,0,dz))+tg*rng.uniform(-0.004,0.004)
                vs=[bm.verts.new(a),bm.verts.new(b2),bm.verts.new(e+tg*w*0.6),bm.verts.new(e-tg*w*0.6)];bm.faces.new(vs)
        fr=objet_bm(bm,nom+"_frange",mf)
    return o,fr
def place(o,fr,loc,rot):
    o.location=loc;o.rotation_euler=rot
    if fr: fr.location=loc;fr.rotation_euler=rot

# --- matières des textiles : motifs en UV « metres », relief de lin photographié, sheen de tissu ---
def textile(nom,couleur=None,image=None,tuile=0.30,rough=0.85,sheen=0.4,relief=("rough_linen",0.22,0.5),piquage=None,poils=0.0):
    m=bpy.data.materials.new(nom);m.use_nodes=True;nt=m.node_tree;b=nt.nodes["Principled BSDF"];L=nt.links
    co=nt.nodes.new("ShaderNodeUVMap");co.uv_map="metres"
    def tex(fichier,nc,ech):
        it=nt.nodes.new("ShaderNodeTexImage");it.image=bpy.data.images.load(chemin(fichier),check_existing=True)
        if nc: it.image.colorspace_settings.name='Non-Color'
        mp=nt.nodes.new("ShaderNodeMapping");mp.inputs["Scale"].default_value=(1/ech,1/ech,1)
        L.new(co.outputs[0],mp.inputs[0]);L.new(mp.outputs[0],it.inputs[0]);return it
    if image: L.new(tex(image,False,tuile).outputs[0],b.inputs["Base Color"])
    else: b.inputs["Base Color"].default_value=(*lin(couleur),1)
    b.inputs["Roughness"].default_value=rough;b.inputs["Sheen Weight"].default_value=sheen;b.inputs["Sheen Roughness"].default_value=0.45
    nrm=None
    if relief:
        base,ech,force=relief;n=tex(base+"_nor_gl.jpg",True,ech);nm=nt.nodes.new("ShaderNodeNormalMap");nm.uv_map="metres";nm.inputs["Strength"].default_value=force
        L.new(n.outputs["Color"],nm.inputs["Color"]);nrm=nm.outputs["Normal"]
    if piquage:   # matelassé : carrés gonflés de `piquage` m, coutures creuses
        nzq=nt.nodes.new("ShaderNodeTexNoise");nzq.inputs["Scale"].default_value=3.0;L.new(co.outputs[0],nzq.inputs["Vector"])
        ofs=nt.nodes.new("ShaderNodeVectorMath");ofs.operation='MULTIPLY_ADD';ofs.inputs[1].default_value=(0.03,0.03,0);ofs.inputs[2].default_value=(-0.015,-0.015,0)
        L.new(nzq.outputs["Color"],ofs.inputs[0]);ad_=nt.nodes.new("ShaderNodeVectorMath");ad_.operation='ADD';L.new(co.outputs[0],ad_.inputs[0]);L.new(ofs.outputs[0],ad_.inputs[1])
        sep=nt.nodes.new("ShaderNodeSeparateXYZ");L.new(ad_.outputs[0],sep.inputs[0]);mins=[]
        for ax in ("X","Y"):
            mu=nt.nodes.new("ShaderNodeMath");mu.operation='MULTIPLY';mu.inputs[1].default_value=math.pi/piquage;L.new(sep.outputs[ax],mu.inputs[0])
            si=nt.nodes.new("ShaderNodeMath");si.operation='SINE';L.new(mu.outputs[0],si.inputs[0])
            ab=nt.nodes.new("ShaderNodeMath");ab.operation='ABSOLUTE';L.new(si.outputs[0],ab.inputs[0]);mins.append(ab)
        mi=nt.nodes.new("ShaderNodeMath");mi.operation='MINIMUM';L.new(mins[0].outputs[0],mi.inputs[0]);L.new(mins[1].outputs[0],mi.inputs[1])
        pw=nt.nodes.new("ShaderNodeMath");pw.operation='POWER';pw.inputs[1].default_value=0.35;L.new(mi.outputs[0],pw.inputs[0])
        bp=nt.nodes.new("ShaderNodeBump");bp.inputs["Strength"].default_value=0.3;bp.inputs["Distance"].default_value=0.008
        L.new(pw.outputs[0],bp.inputs["Height"])
        if nrm: L.new(nrm,bp.inputs["Normal"])
        nrm=bp.outputs["Normal"]
        # la couture fonce un peu le tissu (ombre du pli)
        if not image:
            cr=nt.nodes.new("ShaderNodeMapRange");cr.inputs[3].default_value=0.55;cr.inputs[4].default_value=1.0;L.new(pw.outputs[0],cr.inputs[0])
            mx=nt.nodes.new("ShaderNodeMix");mx.data_type='RGBA';mx.blend_type='MULTIPLY';mx.inputs[0].default_value=1.0
            mx.inputs[6].default_value=(*lin(couleur),1);L.new(cr.outputs[0],mx.inputs[7]);L.new(mx.outputs[2],b.inputs["Base Color"])
    if nrm: L.new(nrm,b.inputs["Normal"])
    return m
COUETTE=textile("couette",image="couette_fleurs.jpg",tuile=0.40,rough=0.8,sheen=0.35,relief=("rough_linen",0.18,0.35))
KAKI=textile("plaid","#2B3020",rough=0.9,sheen=0.25,relief=("rough_linen",0.15,0.9),piquage=0.19)
ROUILLE=textile("coussins","#52301A",rough=0.92,sheen=0.3,relief=("rough_linen",0.12,1.0))
FRANGE=mat("frange","#6A3C22",0.9);FRANGE.node_tree.nodes["Principled BSDF"].inputs["Sheen Weight"].default_value=0.6
DRAP=textile("drap","#EDE8DE",rough=0.85,sheen=0.3,relief=("rough_linen",0.2,0.3))
HOUSSE=textile("housse","#E6E0D3",image="housse_sommier.jpg",tuile=0.30,rough=0.85,sheen=0.3,relief=("rough_linen",0.2,0.4))
MOUTON=mat("mouton","#EFE9DD",0.9);MOUTON.node_tree.nodes["Principled BSDF"].inputs["Sheen Weight"].default_value=1.0
BOIS_PIED=mat("pied_lit","#A27C52",0.55)
LINGE=[COUETTE,KAKI,ROUILLE,FRANGE,DRAP,HOUSSE,MOUTON]     # le groupe « lit » de la balade web

# --- sommier tapissier (housse claire), pieds tournés, matelas ---
for x in (lx0+0.08,lx1-0.08):
    for y in (ly0+0.08,ly1-0.08): o=cyl(0.026,(x,y,0),(x,y,0.125),BOIS_PIED,"pied_lit",24);lisse(o,40)
SOMMIER=boite_ronde(lx0,lx1,ly0,ly1,0.12,0.36,HOUSSE,"sommier",0.025,4);uv_metres(SOMMIER)
MATELAS=boite_ronde(lx0+0.005,lx1-0.005,ly0+0.005,ly1-0.005,0.36,0.56,DRAP,"matelas",0.06,6);uv_metres(MATELAS)
# --- deux oreillers à plat à la tête, sous la couette ---
OREILLERS=[]
for x in (-0.47,0.28):
    o,_=coussin(0.66,0.46,0.065,"oreiller",DRAP,creux=0.05);place(o,None,(x,ly0+0.29,0.56+0.055),(0,0,random.uniform(-0.04,0.04)))
    OREILLERS.append(boite_ronde(x-0.30,x+0.30,ly0+0.09,ly0+0.49,0.56,0.67,DRAP,"gabarit_oreiller",0.05,4))   # gabarit de collision, retiré après
# --- couette : 2,24 x 2,19 m lâchée sur le lit, elle recouvre les oreillers et retombe sur les côtés et au pied ---
bpy.ops.object.select_all(action='DESELECT')
COU=nappe(lx0-0.22,lx1+0.22,ly0+0.03,ly1+0.19,0.76,84,82,"couette",COUETTE,onde=lambda dx,dy:0.012*math.sin(dx*9+1)*math.cos(dy*6))
tomber(COU,[SOMMIER,MATELAS]+OREILLERS,int(os.environ.get("IMG_COUETTE","45")),masse=0.4,raideur=12,flexion=2.0,friction=30)
for o in OREILLERS: bpy.data.objects.remove(o)
d_=COU.modifiers.new("gonfle","DISPLACE");tx=bpy.data.textures.new("gonfle","CLOUDS");tx.noise_scale=0.25;d_.texture=tx;d_.strength=0.018;d_.mid_level=0.5
sd=COU.modifiers.new("epaisseur","SOLIDIFY");sd.thickness=0.035;sd.offset=1;sd.use_even_offset=False
ss=COU.modifiers.new("lisse","SUBSURF");ss.levels=1;ss.render_levels=2
appliquer(COU,["gonfle","epaisseur"])
# le plaid tombe sur un gabarit du lit couvert (sur la couette elle-même, il se prenait dans ses plis et explosait)
GAB=boite_ronde(lx0-0.05,lx1+0.05,ly0+0.6,ly1+0.05,0.12,0.625,DRAP,"gabarit_lit",0.07,5)
# --- banc en planches anciennes (posé avant le plaid : le plaid peut l'effleurer) ---
bx0,bx1,by0,by1=BANC
BOIS_BRUT=mat("banc","#4A3A2C",0.75)
BANC_O=[boite_ronde(bx0,bx1,by0,by1,0.405,0.46,BOIS_BRUT,"banc",0.006,2)]
for x in (bx0+0.12,bx1-0.18): BANC_O.append(boite_ronde(x,x+0.055,by0+0.01,by1-0.01,0,0.405,BOIS_BRUT,"pied_banc",0.005,2))
boite_ronde(bx0+0.12,bx1-0.13,(by0+by1)/2-0.012,(by0+by1)/2+0.012,0.09,0.16,BOIS_BRUT,"traverse_banc",0.004,2)
# --- plaid en lin lavé matelassé, en travers de la moitié basse, un peu de biais, froissé ---
PLA=nappe(lx0-0.40,lx1+0.40,ly0+0.86,ly1+0.20,0.86,90,52,"plaid",KAKI,rot=math.radians(-3.5),
          onde=lambda dx,dy:0.05*math.sin(dx*5.3+0.7)*math.sin(dy*4.1+0.3)+0.02*math.sin(dx*13+dy*7))
tomber(PLA,[GAB]+BANC_O,int(os.environ.get("IMG_PLAID","40")),masse=0.25,raideur=10,flexion=0.25,friction=20)
bpy.data.objects.remove(GAB)
d_=PLA.modifiers.new("froisse","DISPLACE");tx=bpy.data.textures.new("froisse","CLOUDS");tx.noise_scale=0.15;tx.noise_depth=4;d_.texture=tx;d_.strength=0.03
sd=PLA.modifiers.new("epaisseur","SOLIDIFY");sd.thickness=0.014;sd.offset=1;sd.use_even_offset=False
ss=PLA.modifiers.new("lisse","SUBSURF");ss.levels=1;ss.render_levels=2
appliquer(PLA,["froisse","epaisseur"])
# --- deux coussins carrés rouille à franges, appuyés contre les oreillers, posés sur la couette ---
def appui(x,y):
    hit=s.ray_cast(bpy.context.evaluated_depsgraph_get(),Vector((x,y,2.0)),Vector((0,0,-1)))
    return hit[1].z if hit[0] else 0.70
for i,x in enumerate((-0.47,0.26)):
    a=math.radians(130+5*i);yb=ly0+0.42;zb=appui(x,yb)   # 40° en arrière, le haut contre le mur
    up=Vector((0,math.cos(a),math.sin(a)))
    o,fr=coussin(0.50,0.50,0.10,"coussin",ROUILLE,creux=0.10,frange=0.026,mf=FRANGE)
    d_=o.modifiers.new("plis","DISPLACE");tx=bpy.data.textures.new("plis","CLOUDS");tx.noise_scale=0.06;d_.texture=tx;d_.strength=0.008
    c=Vector((x,yb,zb+0.02))+up*0.25+Vector((0,math.sin(a),-math.cos(a)))*0.03
    place(o,fr,c,(a,0,math.radians((-4,5)[i])))
# --- peau de mouton : découpe irrégulière drapée sur le banc, elle pend devant ; poils longs (hors web) ---
mcx,mcy=bx0+0.62,by1+0.03
def peau(x,y):
    dx,dy=(x-mcx)/0.36,(y-mcy)/0.40;r=math.hypot(dx,dy);th=math.atan2(dy,dx)
    return r<1+0.10*math.sin(3*th+0.8)+0.07*math.sin(5*th+2.1)+0.05*math.sin(9*th)
MOU=nappe(mcx-0.40,mcx+0.40,mcy-0.58,mcy+0.58,0.50,48,70,"mouton",MOUTON,forme=peau,rot=math.radians(8))
SOLO=bpy.data.objects.get("sol")
tomber(MOU,BANC_O+[SOLO],int(os.environ.get("IMG_PEAU","16")),masse=0.5,raideur=8,flexion=0.6,dist=0.008,friction=60)   # au-delà, elle glisse du banc
if WEB:   # la balade n'a pas de poils : une toison en relief
    d_=MOU.modifiers.new("toison","DISPLACE");tx=bpy.data.textures.new("toison","CLOUDS");tx.noise_scale=0.035;d_.texture=tx;d_.strength=0.03
    sd=MOU.modifiers.new("epaisseur","SOLIDIFY");sd.thickness=0.02;sd.offset=1;appliquer(MOU)
else:
    # pas de SOLIDIFY sous les poils : ils naissent alors de la face du dessous et pointent tous vers le bas
    ps=MOU.modifiers.new("poils","PARTICLE_SYSTEM");pst=ps.particle_system.settings
    pst.type='HAIR';pst.count=int(os.environ.get("POILS","9000"));pst.hair_length=0.065;pst.hair_step=6;pst.emit_from='FACE';pst.use_emit_random=True
    # NB : hair_length règle normal_factor (= longueur/4) ; ne fixer ni normal_factor (poils de 4 m) ni object_align_factor (poils sous la peau)
    pst.factor_random=0.006
    pst.child_type='INTERPOLATED';pst.child_percent=6;pst.rendered_child_count=28;pst.child_radius=0.02
    pst.clump_factor=0.65;pst.clump_shape=0.2;pst.roughness_1=0.008;pst.roughness_1_size=0.5;pst.roughness_2=0.015;pst.roughness_endpoint=0.02
    pst.kink='CURL';pst.kink_amplitude=0.008;pst.kink_frequency=2.0
    pst.root_radius=1.0;pst.tip_radius=0.3;pst.radius_scale=0.0025;pst.use_close_tip=True;pst.material=1
# --- tapis de jute tressé : tresse concentrique, toile de jute photographiée ---
JUTE=bpy.data.materials.new("jute");JUTE.use_nodes=True;nt=JUTE.node_tree;bs=nt.nodes["Principled BSDF"];L=nt.links
tx0,tx1,ty0,ty1=TAPIS
g4=nt.nodes.new("ShaderNodeNewGeometry");vm=nt.nodes.new("ShaderNodeVectorMath");vm.operation='SUBTRACT';vm.inputs[1].default_value=((tx0+tx1)/2,(ty0+ty1)/2,0)
L.new(g4.outputs["Position"],vm.inputs[0]);va=nt.nodes.new("ShaderNodeVectorMath");va.operation='ABSOLUTE';L.new(vm.outputs[0],va.inputs[0])
vs_=nt.nodes.new("ShaderNodeVectorMath");vs_.operation='SUBTRACT';vs_.inputs[1].default_value=((tx1-tx0)/2,(ty1-ty0)/2,0);L.new(va.outputs[0],vs_.inputs[0])
sp=nt.nodes.new("ShaderNodeSeparateXYZ");L.new(vs_.outputs[0],sp.inputs[0])
mx_=nt.nodes.new("ShaderNodeMath");mx_.operation='MAXIMUM';L.new(sp.outputs["X"],mx_.inputs[0]);L.new(sp.outputs["Y"],mx_.inputs[1])
# tresse : rangs concentriques de 2,2 cm, torsadés en chevrons le long du rang
sm=nt.nodes.new("ShaderNodeMath");sm.operation='ADD';L.new(sp.outputs["X"],sm.inputs[0]);L.new(sp.outputs["Y"],sm.inputs[1])
ch=nt.nodes.new("ShaderNodeMath");ch.operation='MULTIPLY';ch.inputs[1].default_value=1/0.012;L.new(g4.outputs["Position"],ch.inputs[0])
sx=nt.nodes.new("ShaderNodeSeparateXYZ");L.new(g4.outputs["Position"],sx.inputs[0])
ad=nt.nodes.new("ShaderNodeMath");ad.operation='ADD';L.new(sx.outputs["X"],ad.inputs[0]);L.new(sx.outputs["Y"],ad.inputs[1])
c1=nt.nodes.new("ShaderNodeMath");c1.operation='MULTIPLY';c1.inputs[1].default_value=1/0.011;L.new(ad.outputs[0],c1.inputs[0])
c2=nt.nodes.new("ShaderNodeMath");c2.operation='PINGPONG';c2.inputs[1].default_value=0.5;L.new(c1.outputs[0],c2.inputs[0])
r1=nt.nodes.new("ShaderNodeMath");r1.operation='MULTIPLY';r1.inputs[1].default_value=1/0.022;L.new(mx_.outputs[0],r1.inputs[0])
r2=nt.nodes.new("ShaderNodeMath");r2.operation='ADD';L.new(r1.outputs[0],r2.inputs[0]);L.new(c2.outputs[0],r2.inputs[1])
r3=nt.nodes.new("ShaderNodeMath");r3.operation='PINGPONG';r3.inputs[1].default_value=0.5;L.new(r2.outputs[0],r3.inputs[0])
nz=nt.nodes.new("ShaderNodeTexNoise");nz.inputs["Scale"].default_value=300;nz.inputs["Detail"].default_value=6;L.new(g4.outputs["Position"],nz.inputs["Vector"])
hh=nt.nodes.new("ShaderNodeMath");hh.operation='MULTIPLY_ADD';hh.inputs[1].default_value=0.3;L.new(nz.outputs["Fac"],hh.inputs[0]);L.new(r3.outputs[0],hh.inputs[2])
bpj=nt.nodes.new("ShaderNodeBump");bpj.inputs["Strength"].default_value=0.8;bpj.inputs["Distance"].default_value=0.004;L.new(hh.outputs[0],bpj.inputs["Height"]);L.new(bpj.outputs["Normal"],bs.inputs["Normal"])
crj=nt.nodes.new("ShaderNodeValToRGB");crj.color_ramp.elements[0].color=(*lin("#8C7650"),1);crj.color_ramp.elements[1].color=(*lin("#C2AE88"),1)
L.new(hh.outputs[0],crj.inputs[0]);L.new(crj.outputs[0],bs.inputs["Base Color"]);bs.inputs["Roughness"].default_value=0.95;bs.inputs["Sheen Weight"].default_value=0.3
boite_ronde(tx0,tx1,ty0,ty1,0,0.012,JUTE,"tapis",0.005,2)

# ---------- chevets, baladeuses, chaises, échelle, étoile, fauteuil, miroir, prises ----------
cyl(0.21,(1.13,YA+0.30,0),(1.13,YA+0.30,0.30),OSIER,"chevet_osier",32);cyl(0.24,(1.13,YA+0.30,0.30),(1.13,YA+0.30,0.40),OSIER,"plateau_osier",32)
def bistrot(x,y,rot):
    import mathutils
    R=mathutils.Matrix.Rotation(rot,3,'Z');P=lambda a,b,c: Vector((x,y,0))+R@Vector((a,b,c))
    cyl(0.20,P(0,0,0.44),P(0,0,0.47),CANNAGE,"assise",32);cyl(0.215,P(0,0,0.43),P(0,0,0.44),BOIS_COURBE,"ceinture",32)
    for a in range(4):
        th=a*math.pi/2+math.pi/4;cyl(0.013,P(0.20*math.cos(th),0.20*math.sin(th),0.44),P(0.24*math.cos(th),0.24*math.sin(th),0),BOIS_COURBE,"pied")
    for sgn in (1,-1): cyl(0.012,P(-0.18,sgn*0.08,0.0),P(-0.19,sgn*0.11,0.90),BOIS_COURBE,"montant")
    bpy.ops.mesh.primitive_torus_add(major_radius=0.13,minor_radius=0.012,location=P(-0.19,0,0.86),rotation=(math.pi/2,0,rot+math.pi/2));bpy.context.object.data.materials.append(BOIS_COURBE)
bistrot(-1.22,YA+0.32,math.pi/2)        # au chevet, côté placard
bistrot(1.92,-0.88,math.pi)                   # contre le mur de la fenêtre, dos au mur
GLOBE=bpy.data.materials.new("globe");GLOBE.use_nodes=True;bb=GLOBE.node_tree.nodes["Principled BSDF"]
bb.inputs["Base Color"].default_value=(*lin("#F6E7C8"),1);bb.inputs["Emission Color"].default_value=(1,0.72,0.38,1);bb.inputs["Emission Strength"].default_value=6;bb.inputs["Roughness"].default_value=0.4
for x in LAMPES:
    g_=sphere(0.065,(x,YA+0.08,1.12),GLOBE,"globe");g_.visible_shadow=False;cyl(0.003,(x,YA+0.02,1.36),(x,YA+0.08,1.185),FER,"cordon",6)
    boite(x-0.01,x+0.01,YA-0.0,YA+0.025,1.35,1.37,LAITON,"crochet");cyl(0.003,(x,YA+0.02,1.10),(x+0.05,YA+0.02,0.0),FER,"fil",6)
    bpy.ops.object.light_add(type='POINT',location=(x,YA+0.08,1.12));l=bpy.context.object;l.data.energy=12;l.data.color=(1,0.72,0.42);l.data.shadow_soft_size=0.06
# échelle en bois appuyée sur le mur D, étoile rouge
for y in (-1.15,-1.57): cyl(0.022,(XD-0.42,y,0),(XD-0.04,y,2.08),BOIS_CLAIR,"montant_echelle",8)
for k in range(1,8):
    z=k*0.27;dx=0.42*(1-z/2.08);boite(XD-0.04-dx-0.06,XD-0.04-dx+0.06,-1.57,-1.15,z-0.015,z+0.015,BOIS_CLAIR,"barreau")
bm=bmesh.new();pts=[]
for i in range(16):
    r=0.24 if i%2==0 else 0.09;a=i*math.pi/8;pts.append(bm.verts.new((0,r*math.cos(a),r*math.sin(a))))
f=bm.faces.new(pts);ex=bmesh.ops.extrude_face_region(bm,geom=[f]);bmesh.ops.translate(bm,vec=(-0.05,0,0),verts=[v for v in ex["geom"] if isinstance(v,bmesh.types.BMVert)])
me=bpy.data.meshes.new("etoile");bm.to_mesh(me);o=bpy.data.objects.new("etoile",me);bpy.context.collection.objects.link(o);o.location=(XD-0.02,-1.83,1.62);me.materials.append(ETOILE)
# fauteuil vert près de la niche
import mathutils
R=mathutils.Matrix.Rotation(math.radians(-110),3,'Z');O=Vector((1.62,1.32,0))
def piece(cx,cy,cz,sx,sy,sz,m,nom):
    o=boite(-sx/2,sx/2,-sy/2,sy/2,-sz/2,sz/2,m,nom);o.location=O+R@Vector((cx,cy,cz));o.rotation_euler=(0,0,math.radians(-110))
# assise et dossier rembourrés : des coussins bombés dans le cadre de bois, pas des pavés
o,_=coussin(0.52,0.50,0.05,"assise",VELOURS,creux=0.04);o.location=O+R@Vector((0.01,0,0.41));o.rotation_euler=(0,0,math.radians(-110))
o,_=coussin(0.46,0.46,0.04,"dossier",VELOURS,creux=0.05);o.location=O+R@Vector((-0.22,0,0.70));o.rotation_euler=(0,math.radians(-80),math.radians(-110))
piece(-0.25,0,0.68,0.03,0.50,0.50,BOIS_COURBE,"dos_bois")
for sgn in (1,-1):
    piece(0,sgn*0.27,0.60,0.50,0.04,0.03,BOIS_COURBE,"accoudoir")
    for cx in (-0.22,0.22): piece(cx,sgn*0.25,0.30,0.04,0.04,0.60 if cx<0 else 0.60,BOIS_COURBE,"pied")
# miroir rond sur le mur D, prises sur le mur C
cyl(0.11,(XD,1.28,1.59),(XD-0.02,1.28,1.59),LAITON,"miroir_cadre",32);cyl(0.095,(XD-0.019,1.28,1.59),(XD-0.022,1.28,1.59),mat("miroir","#DDDDDD",0.02,Metallic=1.0),"miroir",32)
for x in (0.60,0.68): boite(x-0.035,x+0.035,YC-0.012,YC,0.29,0.36,BLANC,"prise")

# appoint doux : vers le plafond, depuis mi-hauteur, invisible
for x,y in ((-0.6,-0.8),(1.2,-0.8),(-0.6,1.0),(1.2,1.0)):
    bpy.ops.object.light_add(type='AREA',location=(x,y,0.9),rotation=(math.pi,0,0));f_=bpy.context.object;f_.data.size=0.8
    f_.data.energy=8;f_.data.color=(1,0.92,0.82);f_.visible_camera=False;f_.visible_glossy=False
# jour par la fenêtre
bpy.ops.object.light_add(type='AREA',location=(FENX-0.04,(fy0+fy1)/2,(fz0+fz1)/2),rotation=(0,math.pi/2,0));lj=bpy.context.object
lj.data.shape='RECTANGLE';lj.data.size=fz1-fz0-0.1;lj.data.size_y=fy1-fy0-0.1;lj.data.energy=float(os.environ.get("JOUR","90"));lj.data.color=(0.92,0.95,1);lj.visible_camera=False

# ---------- rendu réaliste (REALISTE=1) : matières, arêtes, lumière, optique ----------
REAL=bool(os.environ.get("REALISTE"))
def bosse(m,echelle,force,rough=None,var=0.0):
    nt=m.node_tree;b=nt.nodes["Principled BSDF"];L=nt.links
    n=nt.nodes.new("ShaderNodeTexNoise");n.inputs["Scale"].default_value=echelle;n.inputs["Detail"].default_value=8
    bp=nt.nodes.new("ShaderNodeBump");bp.inputs["Strength"].default_value=force;bp.inputs["Distance"].default_value=0.002
    L.new(n.outputs["Fac"],bp.inputs["Height"]);L.new(bp.outputs["Normal"],b.inputs["Normal"])
    if rough is not None:
        r=nt.nodes.new("ShaderNodeMapRange");r.inputs[3].default_value=rough-var;r.inputs[4].default_value=rough+var
        L.new(n.outputs["Fac"],r.inputs[0]);L.new(r.outputs[0],b.inputs["Roughness"])
if REAL:
    bosse(PEINTURE,260,0.06,0.86,0.05)
    bosse(BLANC,180,0.03,0.35,0.04);bosse(PORTEM,180,0.03,0.33,0.04)
    bosse(PAPIER,400,0.04)                         # grain du papier
    bosse(OSIER,220,0.6)
    bosse(RIDEAU,30,0.2)
    for o in bpy.data.objects:   # arêtes adoucies
        if o.type=='MESH' and len(o.data.polygons)<=6 and not o.name.startswith(("vitr","papier","dehors","sol","plafond","mur","fond","joue")):
            md=o.modifiers.new("chanfrein","BEVEL");md.width=0.004 if not o.name in ("matelas","sommier","couette","plaid","oreiller","coussin","mouton","assise","dossier") else 0.03;md.segments=2 if md.width<0.01 else 4;md.limit_method='ANGLE'

# ---------- textures photographiées (Poly Haven, CC0) ----------
if REAL and os.environ.get("TEXTURES","1")=="1":
    def img(nt,nom,non_couleur,echelle,rot=0.0):
        it=nt.nodes.new("ShaderNodeTexImage");it.image=bpy.data.images.load(chemin(nom),check_existing=True)
        if non_couleur: it.image.colorspace_settings.name='Non-Color'
        it.projection='BOX';it.projection_blend=0.15
        geo=nt.nodes.new("ShaderNodeNewGeometry");mp=nt.nodes.new("ShaderNodeMapping");mp.inputs["Scale"].default_value=(1/echelle,)*3
        mp.inputs["Rotation"].default_value=(0,0,rot)
        nt.links.new(geo.outputs["Position"],mp.inputs[0]);nt.links.new(mp.outputs[0],it.inputs[0]);return it
    def relief(m,base,echelle,force,r0,r1):
        nt=m.node_tree;b=nt.nodes["Principled BSDF"];L=nt.links
        for l in list(b.inputs["Normal"].links)+list(b.inputs["Roughness"].links): L.remove(l)
        n=img(nt,base+"_nor_gl.jpg",True,echelle);nm=nt.nodes.new("ShaderNodeNormalMap");nm.inputs["Strength"].default_value=force
        L.new(n.outputs["Color"],nm.inputs["Color"]);L.new(nm.outputs["Normal"],b.inputs["Normal"])
        r=img(nt,base+"_Rough.jpg",True,echelle);mr=nt.nodes.new("ShaderNodeMapRange");mr.inputs[3].default_value=r0;mr.inputs[4].default_value=r1
        L.new(r.outputs["Color"],mr.inputs[0]);L.new(mr.outputs[0],b.inputs["Roughness"])
    relief(PEINTURE,"beige_wall_001",1.8,0.8,0.80,0.95)     # enduit sous la peinture mate
    relief(BLANC,"beige_wall_001",1.8,0.3,0.30,0.40)        # bois peint
    relief(PLAF,"beige_wall_001",1.8,0.5,0.80,0.92)
    relief(PORTEM,"beige_wall_001",1.8,0.3,0.30,0.38)
    relief(PAPIER,"beige_wall_001",1.8,0.25,0.65,0.80)      # le papier suit un peu l'enduit
    # stratifié chêne blanchi : chêne Poly Haven désaturé et éclairci, lames dans le sens de L (du mur A au mur C)
    nt=SOL.node_tree;b=nt.nodes["Principled BSDF"];L=nt.links
    for l in list(b.inputs["Base Color"].links)+list(b.inputs["Normal"].links)+list(b.inputs["Roughness"].links): L.remove(l)
    R90=math.pi/2
    d=img(nt,"oak_wood_planks_Diffuse.jpg",False,1.7,R90)
    hs=nt.nodes.new("ShaderNodeHueSaturation");hs.inputs["Saturation"].default_value=float(os.environ.get("SOL_SAT","0.22"));hs.inputs["Value"].default_value=float(os.environ.get("SOL_VAL","1.45"))
    L.new(d.outputs["Color"],hs.inputs["Color"])
    tint=nt.nodes.new("ShaderNodeMix");tint.data_type='RGBA';tint.blend_type='MIX';tint.inputs[0].default_value=0.35;tint.inputs[7].default_value=(*lin("#C9C4BA"),1)
    L.new(hs.outputs["Color"],tint.inputs[6])
    ao=img(nt,"oak_wood_planks_AO.jpg",True,1.7,R90);mx=nt.nodes.new("ShaderNodeMix");mx.data_type='RGBA';mx.blend_type='MULTIPLY';mx.inputs[0].default_value=0.5
    L.new(tint.outputs[2],mx.inputs[6]);L.new(ao.outputs["Color"],mx.inputs[7]);L.new(mx.outputs[2],b.inputs["Base Color"])
    n=img(nt,"oak_wood_planks_nor_gl.jpg",True,1.7,R90);nm=nt.nodes.new("ShaderNodeNormalMap");nm.inputs["Strength"].default_value=0.7
    L.new(n.outputs["Color"],nm.inputs["Color"]);L.new(nm.outputs["Normal"],b.inputs["Normal"])
    r=img(nt,"oak_wood_planks_Rough.jpg",True,1.7,R90);mr=nt.nodes.new("ShaderNodeMapRange");mr.inputs[3].default_value=0.35;mr.inputs[4].default_value=0.6
    L.new(r.outputs["Color"],mr.inputs[0]);L.new(mr.outputs[0],b.inputs["Roughness"])
    # banc : vieilles planches patinées (Poly Haven weathered_brown_planks), assombries ; fil du bois le long du banc
    nt=BOIS_BRUT.node_tree;b=nt.nodes["Principled BSDF"];L=nt.links
    d=img(nt,"weathered_brown_planks_Diffuse.jpg",False,2.2);hs=nt.nodes.new("ShaderNodeHueSaturation");hs.inputs["Value"].default_value=0.62;hs.inputs["Saturation"].default_value=0.85
    L.new(d.outputs["Color"],hs.inputs["Color"]);L.new(hs.outputs["Color"],b.inputs["Base Color"])
    relief(BOIS_BRUT,"weathered_brown_planks",2.2,1.0,0.55,0.85)

# ---------- rendu ----------
w=bpy.data.worlds.new("w");s.world=w;w.use_nodes=True;w.node_tree.nodes["Background"].inputs[1].default_value=0.03
s.render.engine='CYCLES';s.cycles.use_denoising=True;s.cycles.max_bounces=12;s.cycles.diffuse_bounces=6;s.cycles.transmission_bounces=12;s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast' if REAL else 'AgX - Base Contrast'
s.view_settings.exposure=float(os.environ.get("EXPO","0.5"))
try:
    pr=bpy.context.preferences.addons['cycles'].preferences;pr.compute_device_type='METAL';pr.get_devices()
    for dv in pr.devices: dv.use=True
    s.cycles.device='GPU'
except Exception as ex: print("GPU indisponible",ex);s.cycles.device='CPU'
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam;cam.data.sensor_width=36
def vise(x,y,cible,lens,z=1.6):
    cam.location=(x,y,z);cam.rotation_euler=(Vector(cible)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens
    if REAL: cam.data.dof.use_dof=True;cam.data.dof.aperture_fstop=5.6;cam.data.dof.focus_distance=(Vector(cible)-cam.location).length
# vues : nom -> (x, y, cible, focale, hauteur de l'œil)
VUES={"entree":(-1.70,0.75,(1.9,-1.7,0.95),17,1.6),          # depuis la porte, vers l'angle tête de lit / fenêtre
      "tete":((XB+XD)/2,YC-0.15,((XB+XD)/2,YA,1.05),27,1.35),   # face au mur de tête de lit : le papier peint
      "fenetre":(-1.45,-0.15,(XD,0.37,1.15),20,1.55)}        # vers la fenêtre
if os.environ.get("VUES_DETAIL"):   # gros plans de mise au point, jamais dans les planches
    VUES={"banc":(0.3,1.0,(-0.35,-0.15,0.35),35,1.0),"coussins":(0.2,-0.6,(-0.1,-2.2,0.85),30,1.25)}
if os.environ.get("VUES"): VUES={k:v for k,v in VUES.items() if k in os.environ["VUES"].split(",")}

if MODE=="web":
    # Cuisson de la lumière réaliste dans des textures, puis export glTF (sans images) pour la balade.
    # Le papier peint est cuit une fois par cadrage (et une fois en blanc) : la page échange la texture.
    TEX=int(os.environ.get("TEX","4096"))
    s.cycles.samples=int(os.environ.get("ECH","160"));s.render.bake.use_pass_direct=True;s.render.bake.use_pass_indirect=True
    if hasattr(s.render.bake,"use_pass_glossy"): s.render.bake.use_pass_glossy=False
    s.render.bake.margin=6
    s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=90   # sinon save_render écrit du PNG sous un nom .jpg
    for m in bpy.data.materials:   # sans reflets cuits, le métal serait noir : on le cuit en diffus
        b_=m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
        if b_ and b_.inputs["Metallic"].default_value>0: b_.inputs["Metallic"].default_value=0.0
    et=bpy.data.objects.get("etoile")   # l'étoile est dessinée à la main : normales vers l'intérieur, la cuisson la rendait noire
    if et:
        bm=bmesh.new();bm.from_mesh(et.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(et.data);bm.free()
    # balade légère : pas de subdivision, textiles décimés (la cuisson garde l'ombrage des plis)
    for o in bpy.data.objects:
        if o.type!='MESH': continue
        for md in o.modifiers:
            if md.type=='SUBSURF': md.levels=0
        if o.data.materials and o.data.materials[0] in LINGE and len(o.data.polygons)>3000:
            dc=o.modifiers.new("allege","DECIMATE");dc.ratio=0.4
    papier_peint(*PAPIERS[0][1:])
    vitres=[o for o in bpy.data.objects if o.type=='MESH' and o.data.materials and o.data.materials[0]==VERRE]
    groupes={"mur":[],"blanc":[],"sol":[],"papier":[],"divers":[],"lit":[]}
    for o in bpy.data.objects:
        if o.type!='MESH' or o in vitres or not o.data.materials: continue
        m=o.data.materials[0]
        g="mur" if m in (PEINTURE,PLAF) else "blanc" if m in (BLANC,PORTEM,PVC) else "sol" if m==SOL else "papier" if m==PAPIER else "lit" if m in LINGE else "divers"
        groupes[g].append(o)
    sortie=os.path.dirname(OUT) or "."
    joints={}
    for g,objs in groupes.items():
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active=objs[0]
        bpy.ops.object.convert(target='MESH')          # applique chanfreins et épaisseurs
        if len(objs)>1: bpy.ops.object.join()
        j=bpy.context.view_layer.objects.active;j.name="grp_"+g
        uv=j.data.uv_layers.new(name="cuisson");j.data.uv_layers.active=uv
        if g=="papier":
            # une seule face utile, celle qui regarde la chambre : elle prend toute l'image
            bm=bmesh.new();bm.from_mesh(j.data)
            bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.normal.y<0.9],context='FACES')
            lu=bm.loops.layers.uv["cuisson"];xs=[v.co.x for v in bm.verts];zs=[v.co.z for v in bm.verts]
            for f in bm.faces:
                for l in f.loops: l[lu].uv=((l.vert.co.x-min(xs))/(max(xs)-min(xs)),(l.vert.co.z-min(zs))/(max(zs)-min(zs)))
            bm.to_mesh(j.data);bm.free();j.data.update()
            larg,haut=TEX,TEX//2
        elif g=="lit":   # surfaces lisses et nombreuses : îlots par projection, pas une face par îlot
            bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.smart_project(angle_limit=math.radians(60),island_margin=0.004)
            bpy.ops.object.mode_set(mode='OBJECT')
            larg=haut=TEX
        else:
            bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.lightmap_pack(PREF_CONTEXT='ALL_FACES',PREF_PACK_IN_ONE=True,PREF_MARGIN_DIV=0.15)
            bpy.ops.object.mode_set(mode='OBJECT')
            larg=haut=TEX
        img=bpy.data.images.new("tex_"+g,larg,haut,float_buffer=True)
        cibles=[]
        for m in j.data.materials:
            nt=m.node_tree;it=nt.nodes.new("ShaderNodeTexImage");it.image=img
            uvn=nt.nodes.new("ShaderNodeUVMap");uvn.uv_map="cuisson";nt.links.new(uvn.outputs[0],it.inputs[0]);nt.nodes.active=it;cibles.append(it)
        joints[g]=(j,img,cibles)
    def cuire(g,nom):
        j,img,_=joints[g]
        bpy.ops.object.select_all(action='DESELECT');j.select_set(True);bpy.context.view_layer.objects.active=j
        print("cuisson",nom,flush=True)
        bpy.ops.object.bake(type='COMBINED')
        img.save_render(f"{sortie}/tex_{nom}.jpg",scene=s)   # avec le rendu AgX et l'exposition
    for g in ("mur","blanc","sol","divers","lit"): cuire(g,g)
    # le papier : un cadrage après l'autre, puis sans papier (blanc des murs)
    for nom,image,raccord in PAPIERS:
        papier_peint(image,raccord);cuire("papier","papier_"+nom)
    blanc=bpy.data.images.new("blanc_mur",4,4);blanc.pixels[:]=[0xEF/255,0xEB/255,0xE3/255,1.0]*16;PAP_IMG.image=blanc   # image sRGB
    cuire("papier","papier_blanc")
    # export : une matière simple par groupe ; la page charge elle-même les textures
    for g,(j,img,_) in joints.items():
        j.data.materials.clear();j.data.materials.append(mat("web_"+g,"#FFFFFF"))
        for u in [u for u in j.data.uv_layers if u.name!="cuisson"]: j.data.uv_layers.remove(u)
    bpy.ops.object.select_all(action='DESELECT')
    for o in vitres: o.select_set(True)
    bpy.context.view_layer.objects.active=vitres[0];bpy.ops.object.convert(target='MESH');bpy.ops.object.join();bpy.context.view_layer.objects.active.name="grp_verre"
    bpy.ops.object.select_all(action='DESELECT')
    for o in bpy.data.objects:
        if o.name.startswith("grp_"): o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f"{sortie}/chambre.glb",export_format='GLB',use_selection=True,export_materials='NONE',export_apply=True)
    print("export fini",flush=True)
    sys.exit(0)
if MODE in("essai","planches"):
    s.cycles.samples=(96 if MODE=="essai" else 256);s.render.resolution_x=1400 if (REAL and MODE=="planches") else 1000;s.render.resolution_y=1050 if (REAL and MODE=="planches") else 750
    for v,(x,y,cib,lens,z) in VUES.items():
        vise(x,y,cib,lens,z)
        sel=PAPIERS if (v=="tete" or MODE=="planches") else PAPIERS[:1]
        for i,(nom,image,raccord) in enumerate(sel):
            papier_peint(image,raccord);s.render.filepath=f"{OUT}{v}-{i}-{nom}.png";bpy.ops.render.render(write_still=True)
else:
    # film : 2 s par papier peint, de l'entrée vers la tête de lit
    fps=24;seg=2*fps;TOT=seg*len(PAPIERS);s.frame_start=1;s.frame_end=TOT;s.render.fps=fps
    s.cycles.samples=(48 if REAL else 20);s.render.resolution_x=1024;s.render.resolution_y=768;s.render.use_overwrite=False
    s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=92
    for i,(nom,image,raccord) in enumerate(PAPIERS):
        papier_peint(image,raccord)
        for f in range(1+i*seg,1+(i+1)*seg):
            # départ devant le placard : depuis le renfoncement, son angle masquait la moitié de l'image
            t=(f-1)/max(1,TOT-1);x=-1.55+t*1.7;vise(x,0.45-t*0.9,((XB+XD)/2,YA,1.05),18)
            s.frame_set(f);s.render.filepath=f"{OUT}{f:04d}.jpg";bpy.ops.render.render(write_still=True)
