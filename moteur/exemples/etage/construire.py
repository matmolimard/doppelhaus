#!/usr/bin/env python3
"""Assemble balade-etage.html : une seule page, three.js, les deux maquettes (couloir, chambre) et leurs textures cuites.
usage : construire.py [page de sortie] [dossier du couloir] [dossier de la chambre]"""
import os, base64, json, pathlib, sys
ICI = pathlib.Path(__file__).parent
T = pathlib.Path(os.environ.get("M3D_MOTEUR", ICI / ".." / "..")) / "three"   # three.js livré avec le moteur
# Les dossiers où les pièces ont cuit leurs textures et exporté leur GLB (ici : le couloir et la chambre de l'exemple).
CO = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path("couloir/sortie")
CH = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else pathlib.Path("chambre/sortie")
SORTIE = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ICI / "balade-etage.html"
def data_js(src): return "data:text/javascript;base64," + base64.b64encode(src.encode()).decode()
b64 = lambda p: base64.b64encode(p.read_bytes()).decode()
core = (T / "three.core.js").read_text()
module = (T / "three.module.js").read_text().replace("'./three.core.js'", "'three-core'")
gltf = (T / "jsm/GLTFLoader.js").read_text().replace("'../utils/BufferGeometryUtils.js'", "'bgu'").replace("'../utils/SkeletonUtils.js'", "'sku'")
imports = {"three-core": data_js(core), "three": data_js(module), "bgu": data_js((T / "jsm/BufferGeometryUtils.js").read_text()),
           "sku": data_js((T / "jsm/SkeletonUtils.js").read_text()), "gltf": data_js(gltf)}
tex = {f"co_{g}": "data:image/jpeg;base64," + b64(CO / f"tex_{g}_web.jpg") for g in ("mur", "blanc", "sol", "divers")}
tex |= {f"ch_{g}": "data:image/jpeg;base64," + b64(CH / f"tex_{g}.jpg")
        for g in ("mur", "blanc", "sol", "divers", "lit", "papier_tropiques-centre", "papier_tropiques-gauche", "papier_blanc")}
page = (ICI / "balade.tpl.html").read_text()
page = page.replace("__IMPORTMAP__", json.dumps({"imports": imports})).replace("__TEX__", json.dumps(tex))
page = page.replace("__GLB_COULOIR__", b64(CO / "couloir.glb")).replace("__GLB_CHAMBRE__", b64(CH / "chambre.glb"))
SORTIE.write_text(page)
print(SORTIE, round(SORTIE.stat().st_size / 1e6, 1), "Mo")
