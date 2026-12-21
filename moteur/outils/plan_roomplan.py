#!/usr/bin/env python3
"""Plan d'un room.json RoomPlan (export OpenPlan3D « Full Dataset ») : image PNG vue de dessus + relevé texte.

usage : "$M3D_PYTHON" plan_roomplan.py room.json sortie.png

Sans dépendance autre que numpy (fourni avec le Python de Blender).
Le relevé texte donne tout dans un repère ALIGNÉ (a, b) : rotation de (x, z) RoomPlan
par l'axe dominant des murs. Attention : (x, z) vu de dessus est en miroir (y vers le haut) ;
« à gauche » d'une direction d = (da, db) vaut (db, -da).

Image : murs noirs, portes orange, fenêtres bleues, ouvertures vertes, objets violets
(escaliers rouges), grille tous les 1 m, 60 px par mètre.
"""
import json, math, struct, sys, zlib
import numpy as np

r = json.load(open(sys.argv[1]))
SORTIE = sys.argv[2]
PX = 60

# axe dominant des murs (modulo 90°), pondéré par la longueur
acc = np.zeros(2)
for w in r["walls"]:
    t = w["transform"]; ang = math.atan2(t[2], t[0]) * 4
    acc += w["dimensions"][0] * np.array([math.cos(ang), math.sin(ang)])
th = math.atan2(acc[1], acc[0]) / 4
UX, UZ = math.cos(th), math.sin(th)
def ab(x, z): return (x * UX + z * UZ, -x * UZ + z * UX)
def seg(e):
    t = e["transform"]; w = e["dimensions"][0] / 2; x, z = t[12], t[14]
    return ab(x - t[0] * w, z - t[2] * w), ab(x + t[0] * w, z + t[2] * w)
def boite(o):
    t = o["transform"]; dx, _, dz = o["dimensions"]; x, z = t[12], t[14]
    ux, uz = t[0], t[2]; vx, vz = t[8], t[10]
    return [ab(x + sx * ux * dx / 2 + sz * vx * dz / 2, z + sx * uz * dx / 2 + sz * vz * dz / 2) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

sol = min((o["transform"][13] - o["dimensions"][1] / 2 for o in r["objects"]), default=0.0)
print(f"axe des murs : ({UX:.4f}, {UZ:.4f}) — (a, b) = (x·{UX:.4f} + z·{UZ:.4f}, -x·{UZ:.4f} + z·{UX:.4f})")
print(f"sol estimé (bas des objets) : y = {sol:.2f}")
for k in ("walls", "doors", "windows", "openings"):
    print(f"== {k}")
    for e in r.get(k, []):
        p, q = seg(e); h = e["dimensions"][1]; y = e["transform"][13]
        print(f"  ({p[0]:6.2f},{p[1]:6.2f}) → ({q[0]:6.2f},{q[1]:6.2f})  long. {e['dimensions'][0]:.2f}  haut {h:.2f}  bas à {y - h / 2 - sol:+.2f}  id {e['identifier'][:4]} parent {str(e.get('parentIdentifier'))[:4]}")
print("== objets")
for o in r["objects"]:
    a, b = ab(o["transform"][12], o["transform"][14]); y = o["transform"][13]; d = o["dimensions"]
    print(f"  {list(o['category'])[0]:10s} centre ({a:6.2f},{b:6.2f})  {d[0]:.2f}×{d[2]:.2f}  de {y - d[1] / 2 - sol:+.2f} à {y + d[1] / 2 - sol:+.2f} m")
print("== pièces reconnues")
for s in r.get("sections", []):
    a, b = ab(s["center"][0], s["center"][2]); print(f"  {s['label']:12s} ({a:6.2f},{b:6.2f})")

# --- image ---
pts = [p for k in ("walls", "doors", "windows") for e in r.get(k, []) for p in seg(e)]
amin, amax = min(p[0] for p in pts) - 0.5, max(p[0] for p in pts) + 0.5
bmin, bmax = min(p[1] for p in pts) - 0.5, max(p[1] for p in pts) + 0.5
W, H = int((amax - amin) * PX), int((bmax - bmin) * PX)
img = np.full((H, W, 3), 255, np.uint8)
def pix(a, b): return (a - amin) * PX, (b - bmin) * PX
def trait(p, q, col, ep):
    (x0, y0), (x1, y1) = pix(*p), pix(*q); n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n; y = y0 + (y1 - y0) * i / n
        if -ep <= x < W + ep and -ep <= y < H + ep:   # hors cadre : un indice négatif viderait la tranche
            img[max(0, int(y - ep)):max(0, int(y + ep) + 1), max(0, int(x - ep)):max(0, int(x + ep) + 1)] = col
def remplir(poly, col):
    P = [pix(*p) for p in poly]; ys = [p[1] for p in P]
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        xs = []
        for (xa, ya), (xb, yb) in zip(P, P[1:] + P[:1]):
            if (ya <= y < yb) or (yb <= y < ya): xs.append(xa + (y - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for x0, x1 in zip(xs[::2], xs[1::2]):
            zone = img[y, max(0, int(x0)):min(W, int(x1))]; zone[:] = (zone * 0.6 + np.array(col) * 0.4).astype(np.uint8)
for g in range(math.floor(amin), math.ceil(amax) + 1): trait((g, bmin), (g, bmax), (225, 225, 225), 0)
for g in range(math.floor(bmin), math.ceil(bmax) + 1): trait((amin, g), (amax, g), (225, 225, 225), 0)
trait((0, bmin), (0, bmax), (170, 170, 255), 0); trait((amin, 0), (amax, 0), (170, 170, 255), 0)
for o in r["objects"]: remplir(boite(o), (220, 40, 40) if "stairs" in o["category"] else (140, 60, 170))
for e in r["walls"]: trait(*seg(e), (0, 0, 0), 2)
for e in r.get("openings", []): trait(*seg(e), (40, 170, 40), 3)
for e in r["doors"]: trait(*seg(e), (245, 150, 0), 3)
for e in r["windows"]: trait(*seg(e), (0, 170, 240), 3)
raw = b"".join(b"\x00" + img[y].tobytes() for y in range(H))
def bloc(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
open(SORTIE, "wb").write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(raw, 6)) + bloc(b"IEND", b""))
print(f"image : {SORTIE} ({W}×{H}) — a vers la droite de {amin:.1f} à {amax:.1f}, b vers le bas de {bmin:.1f} à {bmax:.1f}, grille 1 m (axes a=0 et b=0 en bleu)")
