#!/usr/bin/env python3
"""Assemble balade.html : une seule page, three.js et le modèle glTF intégrés."""
import os, base64, pathlib, sys

ICI = pathlib.Path(__file__).parent
T = pathlib.Path(os.environ.get("M3D_MOTEUR", ICI / ".." / "..")) / "three"   # three.js livré avec le moteur

def data_js(src: str) -> str:
    return "data:text/javascript;base64," + base64.b64encode(src.encode()).decode()

core = (T / "three.core.js").read_text()
module = (T / "three.module.js").read_text().replace("'./three.core.js'", "'three-core'")
bgu = (T / "jsm/BufferGeometryUtils.js").read_text()
sku = (T / "jsm/SkeletonUtils.js").read_text()
gltf = (T / "jsm/GLTFLoader.js").read_text() \
    .replace("'../utils/BufferGeometryUtils.js'", "'bgu'").replace("'../utils/SkeletonUtils.js'", "'sku'")
importmap = {
    "three-core": data_js(core), "three": data_js(module),
    "bgu": data_js(bgu), "sku": data_js(sku), "gltf": data_js(gltf),
}
glb = base64.b64encode((ICI / "couloir.glb").read_bytes()).decode()
page = (ICI / "balade.tpl.html").read_text()
import json
page = page.replace("__IMPORTMAP__", json.dumps({"imports": importmap}))
page = page.replace("__GLB__", glb)
tex = {g: "data:image/jpeg;base64," + base64.b64encode((ICI / f"tex_{g}_web.jpg").read_bytes()).decode() for g in ("mur", "blanc", "sol", "divers")}
page = page.replace("__TEX__", json.dumps(tex))
sortie = ICI / (sys.argv[1] if len(sys.argv) > 1 else "balade-couloir.html")
sortie.write_text(page)
print(sortie, round(sortie.stat().st_size / 1e6, 1), "Mo")
