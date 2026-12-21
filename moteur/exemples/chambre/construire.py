#!/usr/bin/env python3
"""Assemble balade-chambre.html : une seule page, three.js, le modèle glTF et les textures cuites intégrés.
usage : construire.py [dossier des textures et de chambre.glb] [page de sortie]"""
import os, base64, json, pathlib, sys

ICI = pathlib.Path(__file__).parent
T = pathlib.Path(os.environ.get("M3D_MOTEUR", ICI / ".." / "..")) / "three"   # three.js livré avec le moteur
SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ICI
SORTIE = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ICI / "balade-chambre.html"
TEXTURES = ("mur", "blanc", "sol", "divers", "lit", "papier_tropiques-centre", "papier_tropiques-gauche", "papier_blanc")

def data_js(src: str) -> str:
    return "data:text/javascript;base64," + base64.b64encode(src.encode()).decode()

core = (T / "three.core.js").read_text()
module = (T / "three.module.js").read_text().replace("'./three.core.js'", "'three-core'")
bgu = (T / "jsm/BufferGeometryUtils.js").read_text()
sku = (T / "jsm/SkeletonUtils.js").read_text()
gltf = (T / "jsm/GLTFLoader.js").read_text() \
    .replace("'../utils/BufferGeometryUtils.js'", "'bgu'").replace("'../utils/SkeletonUtils.js'", "'sku'")
importmap = {"three-core": data_js(core), "three": data_js(module), "bgu": data_js(bgu), "sku": data_js(sku), "gltf": data_js(gltf)}
page = (ICI / "balade.tpl.html").read_text()
page = page.replace("__IMPORTMAP__", json.dumps({"imports": importmap}))
page = page.replace("__GLB__", base64.b64encode((SRC / "chambre.glb").read_bytes()).decode())
tex = {g: "data:image/jpeg;base64," + base64.b64encode((SRC / f"tex_{g}.jpg").read_bytes()).decode() for g in TEXTURES}
page = page.replace("__TEX__", json.dumps(tex))
SORTIE.write_text(page)
print(SORTIE, round(SORTIE.stat().st_size / 1e6, 1), "Mo")
