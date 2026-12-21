#!/usr/bin/env python3
"""Place les maquettes du couloir et de la chambre dans le plan RoomPlan de l'étage (repère aligné a,b),
et dessine la superposition. Repère aligné : (a,b) = rotation de (x,z) RoomPlan par l'axe des murs.
Attention : (x,z) vu de dessus est en miroir (y vers le haut) ; « à gauche » de la direction d vaut (d_b, -d_a)."""
import json, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
UX, UZ = -0.4797891, 0.87738377
def ab(x, z): return x*UX + z*UZ, -x*UZ + z*UX
# maquette (X le long, Y à gauche) -> (a,b)
PIECES = {
  # couloir : X le long du couloir vers l'escalier (= +b), Y à gauche (= +a)
  "couloir": lambda X, Y: (0.075 + Y, X - 3.35),
  # chambre : X vers la fenêtre (= -a), Y à gauche (= +b) ; placard X=-1.80 -> a=-1.12 ; tête de lit Y=-2.40 -> b=-7.79
  "chambre": lambda X, Y: (-1.12 - (X + 1.80), Y - 5.39),
}
MURS = {
  "couloir": [((-6.05,0.55),(6.3,0.55)), ((-6.05,-0.55),(0.15,-0.55)), ((0.35,-0.73),(5.3,-0.73)), ((-6.05,-0.55),(-6.05,0.55))],
  "chambre": [((-1.80,-2.40),(2.24,-2.40)), ((-1.80,1.78),(2.24,1.78)), ((2.24,-2.40),(2.24,1.78)), ((-1.80,-2.40),(-1.80,-0.15)), ((-2.52,0.02),(-2.52,0.80))],
}
REPERES = {  # (pièce, X, Y, nom)
  "couloir": [(-5.89,-0.55,"porte 1"),(-5.10,-0.55,""),(-1.95,-0.55,"porte chambre"),(-1.19,-0.55,""),(3.45,0,"haut escalier"),(0.35,-0.73,"verrière"),(5.3,-0.73,"")],
  "chambre": [(-2.52,0.02,"porte"),(-2.52,0.80,"")],
}
r = json.load(open("room.json"))
fig, ax = plt.subplots(figsize=(8, 14)); ax.set_aspect("equal")
def seg(e):
    t=e["transform"]; w=e["dimensions"][0]/2; x,z=t[12],t[14]; a,b=t[0],t[2]
    return ab(x-a*w,z-b*w), ab(x+a*w,z+b*w)
for k,c,lw in (("walls","k",3),("doors","orange",5),("windows","deepskyblue",5)):
    for e in r[k]:
        p,q=seg(e); ax.plot([p[0],q[0]],[p[1],q[1]],"-",color=c,lw=lw,alpha=.5)
for o in r["objects"]:
    if "stairs" in o["category"]:
        a,b=ab(o["transform"][12],o["transform"][14]); ax.plot(a,b,"rs",ms=10)
for nom,f in PIECES.items():
    col = "crimson" if nom=="couloir" else "seagreen"
    for (p,q) in MURS[nom]:
        P,Q=f(*p),f(*q); ax.plot([P[0],Q[0]],[P[1],Q[1]],"-",color=col,lw=2)
    for X,Y,t in REPERES[nom]:
        A,B=f(X,Y); ax.plot(A,B,"o",color=col,ms=5); ax.text(A+.1,B,t,fontsize=8,color=col)
for s in r["sections"]:
    a,b=ab(s["center"][0],s["center"][2]); ax.text(a,b,s["label"],fontsize=11,color="blue",ha="center")
ax.set_title("Étage — plan RoomPlan (gris) et maquettes calées\n(rouge : couloir, vert : chambre)")
ax.grid(alpha=.3); fig.savefig("calage-etage.png",dpi=100,bbox_inches="tight")
