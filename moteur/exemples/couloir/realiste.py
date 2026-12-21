# Maquette du couloir, dessinée aux mesures du scan (repère local : X le long du couloir, Y vers la gauche, Z depuis le sol).
# usage : blender -b --python maquette.py -- (essai|planches|film) prefixe_sortie [dossier_gravures]
import bpy,sys,math,os,json,random
from mathutils import Vector
MODE,OUT=sys.argv[-2:]
DOSSIER=os.path.dirname(os.path.abspath(__file__))
random.seed(4)
def lin(h):
    h=h.lstrip("#");c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in c)
COULEURS=[("actuel","#ECE5D6"),("sauge","#A3B49A"),("bleu-gris","#97A6B6"),("terracotta","#B5654A"),("vert-olive","#6E7148"),("bleu-nuit","#1F2B48")]
if os.environ.get("COULEURS"): COULEURS=[tuple(x) for x in json.loads(os.environ["COULEURS"])]

# ---------- mesures (relevées sur le scan) ----------
YG,YD=0.55,-0.55          # murs gauche / droit
YV=-0.73                  # plan de la verrière (en retrait)
X0=-6.05                  # mur d'entrée
XP=(0.15,0.35)            # pilier avant la verrière
XV=(0.35,5.3)             # verrière
XE=3.45                   # haut de l'escalier
PORTES=[(-5.89,-5.10,2.02,4,"#C8D8E6"),(-1.95,-1.19,1.98,3,"#F1ECE2")]   # x0,x1,hauteur,rangs de carreaux,lumière derrière
APPLIQUES=[-5.05,-0.35]   # mur gauche, à 1,75 m
GRAVURES=[(-0.38,0.14,1.455,1.83,"gravure0.png"),(-0.96,-0.465,1.495,1.83,"gravure1.png")]
HMUR=2.45

bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
def mat(nom,col,rough=0.6,**kw):
    m=bpy.data.materials.new(nom);m.use_nodes=True;b=m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*(lin(col) if isinstance(col,str) else col),1);b.inputs["Roughness"].default_value=rough
    for k,v in kw.items(): b.inputs[k].default_value=v
    return m
PEINTURE=mat("peinture","#ECE5D6",0.92)
BLANC=mat("boiseries","#E8E0D1",0.33)     # Slipper Satin n° 2004, Flat Eggshell : solives, verrière, plinthes
PLAF=mat("plafond_blanc","#F2EEE6",0.85)   # plafond : reste blanc mat
PORTE=mat("porte","#E8E0D1",0.33)          # portes : Slipper Satin, Flat Eggshell
FER=mat("fer","#1A1A1A",0.4,Metallic=0.6)
ESC=mat("marches","#8A5A34",0.45)
BOIS=mat("banc","#9C7650",0.55)
CADRE=mat("cadre","#A88A55",0.35,Metallic=0.5)
VERRE=bpy.data.materials.new("verre");VERRE.use_nodes=True;b=VERRE.node_tree.nodes["Principled BSDF"]
b.inputs["Transmission Weight"].default_value=1;b.inputs["Roughness"].default_value=0.07;b.inputs["IOR"].default_value=1.45

def boite(x0,x1,y0,y1,z0,z1,m,nom="b"):
    bpy.ops.mesh.primitive_cube_add(size=1,location=((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))
    o=bpy.context.object;o.name=nom;o.scale=(abs(x1-x0),abs(y1-y0),abs(z1-z0))
    bpy.ops.object.transform_apply(scale=True);o.data.materials.append(m);return o

# ---------- parquet procédural (lames de chêne le long du couloir) ----------
SOL=bpy.data.materials.new("parquet");SOL.use_nodes=True;nt=SOL.node_tree;L=nt.links;bs=nt.nodes["Principled BSDF"]
tc=nt.nodes.new("ShaderNodeTexCoord");br=nt.nodes.new("ShaderNodeTexBrick")
L.new(tc.outputs["Object"],br.inputs["Vector"]);br.inputs["Scale"].default_value=1.0
br.inputs["Brick Width"].default_value=1.3;br.inputs["Row Height"].default_value=0.16;br.inputs["Mortar Size"].default_value=0.002
br.inputs["Color1"].default_value=(*lin("#B89B78"),1);br.inputs["Color2"].default_value=(*lin("#A68664"),1);br.inputs["Mortar"].default_value=(*lin("#6B5640"),1)
br.offset=0.37;br.inputs["Bias"].default_value=0.0
ns=nt.nodes.new("ShaderNodeTexNoise");mp=nt.nodes.new("ShaderNodeMapping");mp.inputs["Scale"].default_value=(0.6,18,1)
L.new(tc.outputs["Object"],mp.inputs[0]);L.new(mp.outputs[0],ns.inputs[0]);ns.inputs["Scale"].default_value=6
mx=nt.nodes.new("ShaderNodeMix");mx.data_type='RGBA';mx.blend_type='MULTIPLY';mx.inputs[0].default_value=0.25
L.new(br.outputs["Color"],mx.inputs[6]);L.new(ns.outputs["Color"],mx.inputs[7]);L.new(mx.outputs[2],bs.inputs["Base Color"])
bs.inputs["Roughness"].default_value=0.42

# ---------- sol, murs, plafonds ----------
boite(X0,XE,YD,YG,-0.05,0,SOL,"sol");boite(XP[0],XE,YV-0.05,YD,-0.05,0,SOL,"sol_verriere")
boite(X0-0.1,8.3,YG,YG+0.12,-3.0,HMUR,PEINTURE,"mur_gauche")
WC=(-0.39,0.39,2.0)   # porte des toilettes, au fond du mur d'entrée
boite(X0-0.12,X0,WC[1],YG+0.1,-0.05,HMUR,PEINTURE,"mur_entree");boite(X0-0.12,X0,YD-0.2,WC[0],-0.05,HMUR,PEINTURE,"mur_entree")
boite(X0-0.12,X0,WC[0],WC[1],WC[2]+0.06,HMUR,PEINTURE,"mur_entree")
def mur_droit(x0,x1,z0=0): boite(x0,x1,YD-0.12,YD,z0,HMUR,PEINTURE,"mur_droit")
xs=[X0]+[v for p in PORTES for v in p[:2]]+[XP[0]]
for i in range(0,len(xs),2): mur_droit(xs[i],xs[i+1])
for x0,x1,h,_,_ in PORTES: mur_droit(x0,x1,h+0.06)
boite(XP[0],XP[1],YV-0.12,YD,0,HMUR,PEINTURE,"pilier")
boite(XV[1],8.3,YV-0.12,YV,-3.0,HMUR,PEINTURE,"mur_cage")
# plafonds et solives
def plafond(x0,x1,z,y0=YD,y1=YG): boite(x0,x1,y0-0.2,y1+0.1,z,z+0.05,PLAF,"plafond")
plafond(X0,-5.15,2.30);boite(-5.15,-4.5,YD-0.2,YG+0.1,2.02,2.35,BLANC,"poutre")
plafond(-4.5,-0.2,2.20)
x=-4.30
while x<-0.35: boite(x-0.045,x+0.045,YD-0.15,YG+0.05,2.07,2.21,BLANC,"solive");x+=0.40
boite(-0.2,0.4,YV-0.2,YG+0.1,2.0,2.4,BLANC,"poutre2")
plafond(0.4,8.3,2.35,YV)
x=0.65
while x<8.2:
    if not 1.95<x<2.35: boite(x-0.045,x+0.045,YV-0.1,YG+0.05,2.21,2.36,BLANC,"solive")
    x+=0.45
boite(2.05,2.2,YV-0.1,YG+0.05,2.10,2.36,BLANC,"poutre3")
boite(XE,XV[1],YV-0.12,YV,-3.0,0,PEINTURE,"cage_droite")
# plinthes
def plinthe(x0,x1,y,s_): boite(x0,x1,y,y+s_*0.015,0,0.08,BLANC,"plinthe")
plinthe(X0,XE,YG,-1)
xs=[X0]+[v for p in PORTES for v in p[:2]]+[XP[0]]
for i in range(0,len(xs),2): plinthe(xs[i]+(0.07 if i else 0),xs[i+1]-0.07,YD,1)

# ---------- portes vitrées ----------
for x0,x1,h,rangs,lum in PORTES:
    e=0.06;boite(x0-e,x0,YD,YD+0.015,0,h,PORTE);boite(x1,x1+e,YD,YD+0.015,0,h,PORTE);boite(x0-e,x1+e,YD,YD+0.015,h,h+e,PORTE)
    yb=YD-0.04;bt=0.07   # vantail en retrait
    boite(x0,x0+0.012,yb,YD,0,h,PORTE,"huisserie");boite(x1-0.012,x1,yb,YD,0,h,PORTE,"huisserie");boite(x0,x1,yb,YD,h-0.012,h,PORTE,"huisserie")
    hb=0.85;boite(x0,x1,yb-0.035,yb,0,hb,PORTE,"panneau")
    boite(x0+0.08,x1-0.08,yb,yb+0.01,0.12,hb-0.1,PORTE,"moulure")
    boite(x0,x0+bt,yb-0.035,yb,hb+0.05,h-0.07,PORTE,"montant");boite(x1-bt,x1,yb-0.035,yb,hb+0.05,h-0.07,PORTE,"montant")
    boite(x0,x1,yb-0.035,yb,h-0.07,h,PORTE,"traverse");boite(x0,x1,yb-0.035,yb,hb,hb+0.05,PORTE,"traverse")
    lm=bpy.data.materials.new("lum");lm.use_nodes=True;bb=lm.node_tree.nodes["Principled BSDF"]
    bb.inputs["Base Color"].default_value=(*lin(lum),1);bb.inputs["Emission Color"].default_value=(*lin(lum),1);bb.inputs["Emission Strength"].default_value=1.2;bb.inputs["Roughness"].default_value=0.9
    za0,za1=hb+0.05,h-0.07
    boite(x0,x1,yb-0.075,yb-0.07,0,h,lm,"rideau");boite(x0+bt,x1-bt,yb-0.02,yb-0.016,za0,za1,VERRE,"vitre")
    xm=(x0+x1)/2;boite(xm-0.015,xm+0.015,yb-0.03,yb,za0,za1,PORTE,"petit_bois")
    for j in range(1,rangs):
        zz=za0+j*(za1-za0)/rangs;boite(x0+bt,xm-0.015,yb-0.028,yb-0.002,zz-0.015,zz+0.015,PORTE,"petit_bois");boite(xm+0.015,x1-bt,yb-0.028,yb-0.002,zz-0.015,zz+0.015,PORTE,"petit_bois")
    bpy.ops.mesh.primitive_cylinder_add(radius=0.012,depth=0.1,location=(x1-0.07,yb+0.05,1.0),rotation=(math.pi/2,0,0));bpy.context.object.data.materials.append(FER)

# ---------- porte des toilettes (mur d'entrée, côté couloir vers +x) ----------
y0,y1,h=WC;e=0.06;xa=X0;xb=X0-0.04;bt=0.07;hb=0.85
boite(xa,xa+0.015,y0-e,y0,0,h,PORTE);boite(xa,xa+0.015,y1,y1+e,0,h,PORTE);boite(xa,xa+0.015,y0-e,y1+e,h,h+e,PORTE)
boite(xb,xa,y0,y0+0.012,0,h,PORTE);boite(xb,xa,y1-0.012,y1,0,h,PORTE);boite(xb,xa,y0,y1,h-0.012,h,PORTE)
boite(xb-0.035,xb,y0,y1,0,hb,PORTE);boite(xb,xb+0.01,y0+0.08,y1-0.08,0.12,hb-0.1,PORTE)
boite(xb-0.035,xb,y0,y0+bt,hb+0.05,h-0.07,PORTE);boite(xb-0.035,xb,y1-bt,y1,hb+0.05,h-0.07,PORTE)
boite(xb-0.035,xb,y0,y1,h-0.07,h,PORTE);boite(xb-0.035,xb,y0,y1,hb,hb+0.05,PORTE)
lw_=bpy.data.materials.new("lum_wc");lw_.use_nodes=True;bb=lw_.node_tree.nodes["Principled BSDF"]
bb.inputs["Base Color"].default_value=(*lin("#C9D8E8"),1);bb.inputs["Emission Color"].default_value=(*lin("#C9D8E8"),1);bb.inputs["Emission Strength"].default_value=1.2
boite(xb-0.075,xb-0.07,y0,y1,0,h,lw_,"rideau");boite(xb-0.02,xb-0.016,y0+bt,y1-bt,hb+0.05,h-0.07,VERRE,"vitre")
ym=(y0+y1)/2;boite(xb-0.03,xb,ym-0.015,ym+0.015,hb+0.05,h-0.07,PORTE)
for j in (1,2):
    zz=hb+0.05+j*(h-0.07-hb-0.05)/3
    boite(xb-0.028,xb-0.002,y0+bt,ym-0.015,zz-0.015,zz+0.015,PORTE);boite(xb-0.028,xb-0.002,ym+0.015,y1-bt,zz-0.015,zz+0.015,PORTE)
bpy.ops.mesh.primitive_cylinder_add(radius=0.012,depth=0.1,location=(xb+0.05,y0+0.07,1.0),rotation=(0,math.pi/2,0));bpy.context.object.data.materials.append(FER)

# ---------- verrière (bois blanc à petits bois) ----------
yv=YV
PC=(1.525,2.30)   # porte coulissante : vitrée jusqu'au sol
for a,b_ in ((XV[0],PC[0]),(PC[1],XV[1])):
    boite(a,b_,yv-0.04,yv,0,0.92,BLANC,"soubassement");boite(a,b_,yv-0.05,yv+0.01,0.90,0.95,BLANC,"appui")
    for k in range(int((b_-a)/0.11)): boite(a+k*0.11+0.05,a+k*0.11+0.056,yv,yv+0.004,0.05,0.88,BLANC,"lambris")
boite(XV[0],XV[1],yv-0.05,yv,1.97,2.36,BLANC,"imposte")
ouvertures=[(0.475,1.375,0.95,1.97,2,2),(1.525,2.30,0.0,1.97,1,4),(2.725,3.6,0.95,1.97,2,2),(4.0,4.9,0.95,1.97,2,2)]
plein=[XV[0]]+[v for o in ouvertures for v in o[:2]]+[XV[1]]
for i in range(0,len(plein),2): boite(plein[i],plein[i+1],yv-0.05,yv,0.0 if plein[i]==PC[1] or plein[i+1]==PC[0] else 0.92,1.97,BLANC,"montant")
for xa,xb,za,zb,nc,nr in ouvertures:
    if za==0: boite(xa,xb,yv-0.05,yv-0.04,0,0.10,BLANC,"bas_de_porte")
    boite(xa,xb,yv-0.028,yv-0.022,za,zb,VERRE,"vitrage")
    for i in range(nc+1): xx=xa+i*(xb-xa)/nc;boite(xx-0.02,xx+0.02,yv-0.045,yv-0.005,za,zb,BLANC,"petit_bois")
    for j in range(nr+1): zz=za+j*(zb-za)/nr;boite(xa+0.02,xb-0.02,yv-0.043,yv-0.007,zz-0.02,zz+0.02,BLANC,"petit_bois")
boite(1.4,2.45,yv+0.01,yv+0.03,2.0,2.03,FER,"rail")

# ---------- bibliothèque derrière la verrière ----------
boite(XP[0],XV[1],-4.6,YV-0.05,-0.05,0,SOL,"sol_biblio")
boite(XP[0],XV[1],-4.6,YV-0.05,2.35,2.4,PLAF,"plafond_biblio")
MB=mat("murs_biblio","#EFEAE0",0.9)
boite(XP[0]-0.1,XP[0],-4.6,YV-0.12,0,2.4,MB);boite(XV[1],XV[1]+0.1,-4.6,YV-0.12,0,2.4,MB);boite(XP[0],XV[1],-4.7,-4.6,0,2.4,MB)
boite(0.8,4.8,-4.6,-4.28,0,2.25,BLANC,"etagere")
cols=["#7A2E2E","#2E4A6B","#B89B5E","#3E5B45","#8C6D4F","#D9CBB0","#4B3B55","#A0522D","#556B7A"]
for z in (0.05,0.48,0.91,1.34,1.77):
    boite(0.8,4.8,-4.6,-4.28,z-0.02,z,BLANC,"tablette");x=0.85
    while x<4.7:
        w=random.uniform(0.02,0.05);h=random.uniform(0.2,0.33)
        if random.random()<0.08: x+=0.12;continue
        boite(x,x+w,-4.58,-4.32+random.uniform(-0.02,0.02),z,z+h,mat("livre",random.choice(cols),0.6),"livre");x+=w+0.003
boite(1.6,3.8,-3.4,-2.55,0,0.42,mat("canape","#56604F",0.9),"canape");boite(1.6,3.8,-3.4,-3.15,0.42,0.85,mat("dossier","#56604F",0.9))
boite(1.5,3.9,-2.45,-1.3,0,0.008,mat("tapis","#8E1F25",0.95),"tapis")
bpy.ops.object.light_add(type='AREA',location=(2.8,-2.6,2.3));la=bpy.context.object;la.data.size=3;la.data.energy=350;la.data.color=(1,0.97,0.93)

# ---------- escalier ----------
for i in range(16):
    xa=XE+i*0.26;boite(xa,xa+0.26,YV,YG,-3.0,-(i+1)*0.18,ESC,"marche")
boite(XE+16*0.26,8.3,YV,YG,-3.05,-2.88,SOL,"sol_bas")
MURBLANC=mat("mur_blanc","#F2EEE6",0.92)   # mur du fond de la cage d'escalier : reste blanc
boite(8.3,8.4,YV-0.1,YG+0.1,-3.0,HMUR,MURBLANC,"mur_bas")
bpy.ops.object.light_add(type='AREA',location=(8.0,-0.1,-1.6),rotation=(0,-math.pi/2,0));lb=bpy.context.object;lb.data.size=1.5;lb.data.energy=700;lb.data.color=(0.95,0.97,1)
bpy.ops.object.light_add(type='AREA',location=(5.6,-0.1,2.25));lc=bpy.context.object;lc.data.shape='RECTANGLE';lc.data.size=2.2;lc.data.size_y=0.9;lc.data.energy=40;lc.data.color=(1,0.9,0.78);lc.visible_camera=False
# main courante sur le mur gauche
p0=Vector((3.25,YG-0.05,0.9));p1=Vector((7.6,YG-0.05,-2.0));d=p1-p0
bpy.ops.mesh.primitive_cylinder_add(radius=0.018,depth=d.length,location=(p0+p1)/2);o=bpy.context.object
o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(FER)

# ---------- appliques, interrupteurs, gravures, banc ----------
for x in APPLIQUES:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.055,depth=0.14,location=(x,YG-0.075,1.75));bpy.context.object.data.materials.append(BLANC)
    boite(x-0.03,x+0.03,YG-0.03,YG,1.72,1.78,BLANC,"patte")
    for sens in (1,-1):
        bpy.ops.object.light_add(type='SPOT',location=(x,YG-0.075,1.75+sens*0.08));sp=bpy.context.object
        sp.data.energy=140;sp.data.spot_size=math.radians(55);sp.data.spot_blend=0.6;sp.data.color=(1,0.78,0.55);sp.data.shadow_soft_size=0.03
        sp.rotation_euler=(0 if sens>0 else math.pi,0,0)
for x,z,y,s_ in ((-2.22,1.25,YD,1),(3.1,1.3,YG,-1)): boite(x-0.04,x+0.04,y,y+s_*0.01,z-0.04,z+0.04,BLANC,"interrupteur")
for x0,x1,z0,z1,img in GRAVURES:
    boite(x0,x1,YD,YD+0.025,z0,z1,CADRE,"cadre")
    gm=bpy.data.materials.new(img);gm.use_nodes=True;n2=gm.node_tree;it=n2.nodes.new("ShaderNodeTexImage")
    it.image=bpy.data.images.load(os.path.join(DOSSIER,img));n2.links.new(it.outputs[0],n2.nodes["Principled BSDF"].inputs["Base Color"])
    n2.nodes["Principled BSDF"].inputs["Roughness"].default_value=0.3
    bpy.ops.mesh.primitive_plane_add(size=1,location=((x0+x1)/2,YD+0.026,(z0+z1)/2),rotation=(math.pi/2,0,0));o=bpy.context.object
    o.scale=((x1-x0)-0.05,(z1-z0)-0.05,1);o.rotation_euler=(math.pi/2,0,math.pi);o.data.materials.append(gm)
boite(0.45,1.40,YV+0.03,YV+0.33,0.42,0.46,BOIS,"banc")
for xx in (0.50,1.31):
    for yy in (YV+0.05,YV+0.27): boite(xx,xx+0.04,yy,yy+0.03,0,0.42,BOIS,"pied")
for i,(c,w) in enumerate((("#7A2E2E",0.05),("#2E4A6B",0.04),("#3E5B45",0.06))):
    boite(1.0+sum(x[1]+0.005 for x in (("",0.05),("",0.04),("",0.06))[:i]),1.0+sum(x[1]+0.005 for x in (("",0.05),("",0.04),("",0.06))[:i])+w,YV+0.06,YV+0.28,0.46,0.70,mat("livre_b",c,0.6))

for x in (-5.0,-2.8,-0.6,1.6):   # appoint doux : vers le plafond, depuis mi-hauteur, invisible
    bpy.ops.object.light_add(type='AREA',location=(x,0,0.9),rotation=(math.pi,0,0));f_=bpy.context.object;f_.data.size=0.8
    f_.data.energy=18;f_.data.color=(1,0.9,0.78);f_.visible_camera=False;f_.visible_glossy=False;f_.visible_diffuse=True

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
    bosse(PEINTURE,260,0.06,0.86,0.05)            # peau d'orange de la peinture mate
    bosse(BLANC,180,0.03,0.33,0.04)               # Flat Eggshell : 20 % de brillance
    bosse(PORTE,180,0.03,0.33,0.04)
    # parquet : lames, veinage, vernis
    nt=SOL.node_tree;L=nt.links;bs=nt.nodes["Principled BSDF"]
    wv=nt.nodes.new("ShaderNodeTexWave");wv.wave_type='BANDS';wv.bands_direction='Y'
    mp2=nt.nodes.new("ShaderNodeMapping");mp2.inputs["Scale"].default_value=(0.25,7,1)
    L.new(nt.nodes["Texture Coordinate"].outputs["Object"],mp2.inputs[0]);L.new(mp2.outputs[0],wv.inputs[0])
    wv.inputs["Scale"].default_value=3;wv.inputs["Distortion"].default_value=6;wv.inputs["Detail"].default_value=6
    mx2=nt.nodes.new("ShaderNodeMix");mx2.data_type='RGBA';mx2.blend_type='MULTIPLY';mx2.inputs[0].default_value=0.30
    old=[l for l in bs.inputs["Base Color"].links][0].from_socket
    L.new(old,mx2.inputs[6]);L.new(wv.outputs["Color"],mx2.inputs[7]);L.new(mx2.outputs[2],bs.inputs["Base Color"])
    br=[n for n in nt.nodes if n.type=='TEX_BRICK'][0]
    bp=nt.nodes.new("ShaderNodeBump");bp.inputs["Strength"].default_value=0.25;L.new(br.outputs["Fac"],bp.inputs["Height"]);L.new(bp.outputs["Normal"],bs.inputs["Normal"])
    bs.inputs["Roughness"].default_value=0.32;bs.inputs["Coat Weight"].default_value=0.35;bs.inputs["Coat Roughness"].default_value=0.12
    # rideaux derrière les vitres : plis
    for m in bpy.data.materials:
        if m.name.startswith("lum"):
            nt=m.node_tree;b=nt.nodes["Principled BSDF"];w_=nt.nodes.new("ShaderNodeTexWave");w_.inputs["Scale"].default_value=14;w_.inputs["Distortion"].default_value=1.5
            r=nt.nodes.new("ShaderNodeMapRange");r.inputs[3].default_value=0.7;r.inputs[4].default_value=1.4
            nt.links.new(w_.outputs["Fac"],r.inputs[0]);nt.links.new(r.outputs[0],b.inputs["Emission Strength"])
    # arêtes adoucies
    for o in bpy.data.objects:
        if o.type=='MESH' and len(o.data.polygons)<=6 and not o.name.startswith(("vitr","bas","rideau","carreau")):
            md=o.modifiers.new("chanfrein","BEVEL");md.width=0.004;md.segments=2;md.limit_method='ANGLE'
    # charnières et entrées de serrure
    for x0,x1,h,_,_ in PORTES:
        for z in (0.25,h-0.3): boite(x0+0.005,x0+0.02,YD-0.045,YD-0.025,z,z+0.11,FER,"charniere")
        boite(x1-0.085,x1-0.055,YD-0.04,YD-0.036,0.86,0.98,FER,"plaque")
    # lumière : appliques plus chaudes, jour par la verrière, moins d'appoint
    for o in bpy.data.objects:
        if o.type=='LIGHT':
            if o.data.type=='SPOT': o.data.color=(1,0.70,0.42);o.data.energy=260
            elif o.data.type=='AREA' and o.data.size>2: o.data.energy=float(os.environ.get('BIBLIO','650'));o.data.color=(0.93,0.96,1)
            elif o.data.type=='AREA' and abs(o.location.z-0.9)<0.01: o.data.energy=12

# ---------- textures photographiées (Poly Haven, CC0) ----------
if REAL and os.environ.get("TEXTURES","1")=="1":
    def img(nt,nom,non_couleur,echelle):
        it=nt.nodes.new("ShaderNodeTexImage");it.image=bpy.data.images.load(os.path.join(DOSSIER,nom),check_existing=True)
        if non_couleur: it.image.colorspace_settings.name='Non-Color'
        it.projection='BOX';it.projection_blend=0.15
        geo=nt.nodes.new("ShaderNodeNewGeometry");mp=nt.nodes.new("ShaderNodeMapping");mp.inputs["Scale"].default_value=(1/echelle,)*3
        nt.links.new(geo.outputs["Position"],mp.inputs[0]);nt.links.new(mp.outputs[0],it.inputs[0]);return it
    def relief(m,base,echelle,force,r0,r1):
        nt=m.node_tree;b=nt.nodes["Principled BSDF"];L=nt.links
        for l in list(b.inputs["Normal"].links)+list(b.inputs["Roughness"].links): L.remove(l)
        n=img(nt,base+"_nor_gl.jpg",True,echelle);nm=nt.nodes.new("ShaderNodeNormalMap");nm.inputs["Strength"].default_value=force
        L.new(n.outputs["Color"],nm.inputs["Color"]);L.new(nm.outputs["Normal"],b.inputs["Normal"])
        r=img(nt,base+"_Rough.jpg",True,echelle);mr=nt.nodes.new("ShaderNodeMapRange");mr.inputs[3].default_value=r0;mr.inputs[4].default_value=r1
        L.new(r.outputs["Color"],mr.inputs[0]);L.new(mr.outputs[0],b.inputs["Roughness"])
    relief(PEINTURE,"beige_wall_001",1.8,0.8,0.80,0.95)     # enduit sous la peinture mate
    relief(MURBLANC,"beige_wall_001",1.8,0.8,0.80,0.95)
    relief(BLANC,"beige_wall_001",1.8,0.3,0.30,0.38)        # bois peint, Flat Eggshell
    relief(PLAF,"beige_wall_001",1.8,0.5,0.80,0.92)
    relief(PORTE,"beige_wall_001",1.8,0.3,0.30,0.38)
    # parquet de chêne vernis, lames dans le sens du couloir, éclairci vers le chêne clair du scan
    nt=SOL.node_tree;b=nt.nodes["Principled BSDF"];L=nt.links
    for l in list(b.inputs["Base Color"].links)+list(b.inputs["Normal"].links)+list(b.inputs["Roughness"].links): L.remove(l)
    d=img(nt,"oak_wood_planks_Diffuse.jpg",False,1.7)
    hs=nt.nodes.new("ShaderNodeHueSaturation");hs.inputs["Saturation"].default_value=0.78;hs.inputs["Value"].default_value=1.35
    L.new(d.outputs["Color"],hs.inputs["Color"])
    ao=img(nt,"oak_wood_planks_AO.jpg",True,1.7);mx=nt.nodes.new("ShaderNodeMix");mx.data_type='RGBA';mx.blend_type='MULTIPLY';mx.inputs[0].default_value=0.6
    L.new(hs.outputs["Color"],mx.inputs[6]);L.new(ao.outputs["Color"],mx.inputs[7]);L.new(mx.outputs[2],b.inputs["Base Color"])
    n=img(nt,"oak_wood_planks_nor_gl.jpg",True,1.7);nm=nt.nodes.new("ShaderNodeNormalMap");nm.inputs["Strength"].default_value=1.0
    L.new(n.outputs["Color"],nm.inputs["Color"]);L.new(nm.outputs["Normal"],b.inputs["Normal"])
    r=img(nt,"oak_wood_planks_Rough.jpg",True,1.7);mr=nt.nodes.new("ShaderNodeMapRange");mr.inputs[3].default_value=0.22;mr.inputs[4].default_value=0.5
    L.new(r.outputs["Color"],mr.inputs[0]);L.new(mr.outputs[0],b.inputs["Roughness"])

# ---------- rendu ----------
w=bpy.data.worlds.new("w");s.world=w;w.use_nodes=True;w.node_tree.nodes["Background"].inputs[1].default_value=0.03
s.render.engine='CYCLES';s.cycles.use_denoising=True;s.cycles.max_bounces=12;s.cycles.diffuse_bounces=6;s.cycles.transmission_bounces=12;s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast' if os.environ.get('REALISTE') else 'AgX - Base Contrast'
s.view_settings.exposure=float(os.environ.get("EXPO","0.9"))
try:
    pr=bpy.context.preferences.addons['cycles'].preferences;pr.compute_device_type='METAL';pr.get_devices()
    for dv in pr.devices: dv.use=True
    s.cycles.device='GPU'
except Exception as ex: print("GPU indisponible",ex);s.cycles.device='CPU'
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam
if REAL: cam.data.dof.use_dof=True;cam.data.dof.aperture_fstop=4.0;cam.data.dof.focus_distance=3.2
def vise(x,y,cible,lens):
    cam.location=(x,y,1.6);cam.rotation_euler=(Vector(cible)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens
B=PEINTURE.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
def couleur(hx): B.default_value=(*lin(hx),1)
VUES={"e":(1.6,0.05,(5.0,0.0,-0.6),18)} if os.environ.get("VUE_E") else {"d":(-3.8,0.1,(-6.05,0,1.05),20)} if os.environ.get("VUE_D") else {"c":(1.9,0.45,(1.9,-0.73,1.0),16)} if os.environ.get("VUE_C") else {"a":(-5.3,0.0,(3.4,-0.1,1.15),18),"b":(-2.3,0.25,(2.6,-0.75,1.0),20)}

if MODE=="web":
    # Cuisson de la lumière réaliste dans des textures, puis export glTF pour la balade.
    couleur(COULEURS[0][1])      # murs à la couleur actuelle : la page web recolore par rapport à elle
    s.cycles.samples=int(os.environ.get("ECH","160"));s.render.bake.use_pass_direct=True;s.render.bake.use_pass_indirect=True
    s.render.bake.use_pass_glossy=False if hasattr(s.render.bake,"use_pass_glossy") else None
    s.render.bake.margin=6
    vitres=[o for o in bpy.data.objects if o.type=='MESH' and o.data.materials and o.data.materials[0]==VERRE]
    groupes={"mur":[], "blanc":[], "sol":[], "divers":[]}
    for o in bpy.data.objects:
        if o.type!='MESH' or o in vitres or not o.data.materials: continue
        m=o.data.materials[0]
        g="mur" if m==PEINTURE else "blanc" if m==BLANC else "sol" if m==SOL else "divers"
        groupes[g].append(o)
    TAILLE={"mur":4096,"blanc":4096,"sol":4096,"divers":4096}
    sortie=os.path.dirname(OUT) or "."
    joints={}
    for g,objs in groupes.items():
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active=objs[0]
        bpy.ops.object.convert(target='MESH')          # applique les chanfreins
        bpy.ops.object.join();j=bpy.context.object;j.name="grp_"+g
        uv=j.data.uv_layers.new(name="cuisson");j.data.uv_layers.active=uv
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.lightmap_pack(PREF_CONTEXT='ALL_FACES',PREF_PACK_IN_ONE=True,PREF_MARGIN_DIV=0.15)
        bpy.ops.object.mode_set(mode='OBJECT')
        img=bpy.data.images.new("tex_"+g,TAILLE[g],TAILLE[g],float_buffer=True)
        for m in j.data.materials:
            nt=m.node_tree;it=nt.nodes.new("ShaderNodeTexImage");it.image=img
            uvn=nt.nodes.new("ShaderNodeUVMap");uvn.uv_map="cuisson";nt.links.new(uvn.outputs[0],it.inputs[0]);nt.nodes.active=it
        joints[g]=(j,img)
    for g,(j,img) in joints.items():
        bpy.ops.object.select_all(action='DESELECT');j.select_set(True);bpy.context.view_layer.objects.active=j
        print("cuisson",g,flush=True)
        bpy.ops.object.bake(type='COMBINED')
        img.filepath_raw=f"{sortie}/tex_{g}.png"
        img.save_render(f"{sortie}/tex_{g}.jpg",scene=s)   # avec le rendu AgX et l'exposition
    # export : une matière simple par groupe, texture cuite
    for g,(j,img) in joints.items():
        im2=bpy.data.images.load(f"{sortie}/tex_{g}.jpg")
        m=bpy.data.materials.new("web_"+g);m.use_nodes=True;nt=m.node_tree;b=nt.nodes["Principled BSDF"]
        it=nt.nodes.new("ShaderNodeTexImage");it.image=im2;uvn=nt.nodes.new("ShaderNodeUVMap");uvn.uv_map="cuisson"
        nt.links.new(uvn.outputs[0],it.inputs[0]);nt.links.new(it.outputs[0],b.inputs["Base Color"])
        j.data.materials.clear();j.data.materials.append(m)
        for u in [u for u in j.data.uv_layers if u.name!="cuisson"]: j.data.uv_layers.remove(u)
    bpy.ops.object.select_all(action='DESELECT')
    for o in vitres: o.select_set(True)
    bpy.context.view_layer.objects.active=vitres[0];bpy.ops.object.convert(target='MESH');bpy.ops.object.join();bpy.context.object.name="grp_verre"
    bpy.ops.object.select_all(action='DESELECT')
    for o in bpy.data.objects:
        if o.name.startswith("grp_"): o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f"{sortie}/couloir.glb",export_format='GLB',use_selection=True,export_materials='NONE',export_apply=True)
    print("export fini",flush=True)
    sys.exit(0)
if MODE in("essai","planches"):
    s.cycles.samples=(96 if MODE=="essai" else 256);s.render.resolution_x=1400 if (REAL and MODE=="planches") else 1000;s.render.resolution_y=1050 if (REAL and MODE=="planches") else 750
    sel=COULEURS if MODE=="planches" else [COULEURS[0],COULEURS[-1]]
    for v,(x,y,cib,lens) in VUES.items():
        vise(x,y,cib,lens)
        for i,(nom,hx) in enumerate(sel):
            couleur(hx);s.render.filepath=f"{OUT}{v}{i}-{nom}.png";bpy.ops.render.render(write_still=True)
else:
    fps=24;seg=2*fps;TOT=seg*len(COULEURS);s.frame_start=1;s.frame_end=TOT;s.render.fps=fps
    s.cycles.samples=(48 if REAL else 20);s.render.resolution_x=1024;s.render.resolution_y=768;s.render.use_overwrite=False
    for i,(nom,hx) in enumerate(COULEURS):
        couleur(hx);B.keyframe_insert("default_value",frame=1+i*seg)
    ad=PEINTURE.node_tree.animation_data
    act=ad.action
    try: fcs=list(act.fcurves)
    except AttributeError: fcs=[fc for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in fcs:
        for kp in fc.keyframe_points: kp.interpolation='CONSTANT'
    for f,x,cib in ((1,-5.3,(-2,0,1.45)),(int(0.75*TOT),-2.4,(1.5,-0.1,1.3)),(TOT,-1.4,(2.8,-0.6,1.1))):
        vise(x,0.05,cib,18);cam.keyframe_insert("location",frame=f);cam.keyframe_insert("rotation_euler",frame=f)
    s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=92;s.render.filepath=OUT
    bpy.ops.render.render(animation=True)
