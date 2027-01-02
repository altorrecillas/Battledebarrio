"""Escribe el GLB de cada coche (tres niveles y colisión) a partir de lo que dejan saca.py, laminas.py y pintura.py, lo comprime y publica
los archivos en una carpeta con la forma de public/assets/env/props/.
   python3 -m costa_veh.salida <carpeta de trabajo> <carpeta de salida> mp_coche_01 [...]"""
import json
import os
import shutil
import struct
import subprocess
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", "..", "..", ".."))
VPACK = os.path.join(AQUI, "..", "props", "_vpack.mjs")
COMUNES = ["mp_coches_color.webp", "mp_coches_normal.webp", "mp_coches_orm.webp", "mp_coches_detalle.webp"]
FICHA = dict(
    mp_coche_01=dict(notas="Utilitario inventado de cinco puertas (2015)", tinte="plata"),
    mp_coche_02=dict(notas="SUV compacto inventado (2019)", tinte="azul"),
    mp_coche_03=dict(notas="Furgoneta de reparto pequeña inventada (2016)", tinte="blanco"),
)
TINTES = dict(blanco=[0.80, 0.80, 0.78], plata=[0.50, 0.51, 0.52], gris=[0.16, 0.165, 0.175], azul=[0.028, 0.050, 0.105], negro=[0.012, 0.012, 0.014], rojo=[0.38, 0.022, 0.020], arena=[0.42, 0.37, 0.29])


def ejes(P):
    return np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)


class Glb:
    def __init__(self):
        self.bin, self.vistas, self.acc = bytearray(), [], []

    def vista(self, b, blanco=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = dict(buffer=0, byteOffset=len(self.bin), byteLength=len(b))
        if blanco:
            v["target"] = blanco
        self.bin += b
        self.vistas.append(v)
        return len(self.vistas) - 1

    def arreglo(self, A, comp, tipo, blanco, norm=False, lim=False):
        a = dict(bufferView=self.vista(A.tobytes(), blanco), componentType=comp, count=len(A), type=tipo)
        if norm:
            a["normalized"] = True
        if lim:
            a["min"], a["max"] = [float(q) for q in A.min(0)], [float(q) for q in A.max(0)]
        self.acc.append(a)
        return len(self.acc) - 1

    def prim(self, P, N, T, mat=None, UV=None, ao=None):
        usa, T = np.unique(np.asarray(T).ravel(), return_inverse=True)          # sin vértices sueltos: _vpack.mjs los recoloca mal
        T = T.reshape(-1, 3)
        P, N = P[usa], N[usa]
        UV, ao = UV if UV is None else UV[usa], ao if ao is None else ao[usa]
        P, N = ejes(P).astype(np.float32), ejes(N).astype(np.float32)
        at = dict(POSITION=self.arreglo(P, 5126, "VEC3", 34962, lim=True), NORMAL=self.arreglo(N, 5126, "VEC3", 34962))
        if UV is not None:
            at["TEXCOORD_0"] = self.arreglo(UV.astype(np.float32), 5126, "VEC2", 34962)
        if ao is not None:
            c = np.repeat((np.clip(ao, 0, 1) * 255 + 0.5).astype(np.uint8)[:, None], 4, 1)
            c[:, 3] = 255
            at["COLOR_0"] = self.arreglo(c, 5121, "VEC4", 34962, norm=True)
        i = T.astype(np.uint32).ravel()
        idx = self.arreglo(i if len(P) > 65535 else i.astype(np.uint16), 5125 if len(P) > 65535 else 5123, "SCALAR", 34963)
        p = dict(attributes=at, indices=idx)
        if mat is not None:
            p["material"] = mat
        return p


def escribe(cid, tra, sal):
    d = np.load(os.path.join(tra, cid + ".npz"))
    h = json.load(open(os.path.join(tra, cid + ".hoja.json")))
    g = Glb()
    img = []
    for n in ("pintura", "lunas"):
        img.append(dict(bufferView=g.vista(open(os.path.join(tra, "tex", f"{cid}_{n}.webp"), "rb").read()), mimeType="image/webp", name=f"{cid}_{n}"))
    img += [dict(uri=u, mimeType="image/webp", name=u[:-5]) for u in COMUNES]
    tex = [dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=i))) for i in range(len(img))]
    capa = dict(clearcoatFactor=1.0, clearcoatRoughnessFactor=0.05, clearcoatTexture=dict(index=5))
    mats = [
        dict(name=f"{cid}_paint", pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicFactor=0.0, roughnessFactor=0.4),
             extensions=dict(KHR_materials_clearcoat=capa), extras=dict(coche="pintura", metros=round(1024 / h["k_p"], 4))),
        dict(name="mp_coches", pbrMetallicRoughness=dict(baseColorTexture=dict(index=2), metallicRoughnessTexture=dict(index=4), metallicFactor=1.0, roughnessFactor=1.0),
             normalTexture=dict(index=3), occlusionTexture=dict(index=4), extras=dict(coche="comun")),
        dict(name=f"{cid}_glass", pbrMetallicRoughness=dict(baseColorTexture=dict(index=1), metallicFactor=0.0, roughnessFactor=0.05), alphaMode="BLEND",
             extensions=dict(KHR_materials_clearcoat=capa), extras=dict(coche="luna", metros=round(1024 / h["k_l"], 4))),
    ]
    nodos, mallas, tris = [], [], []
    for n in range(3):
        pr, tt = [], 0
        for i, m in enumerate(("paint", "comun", "glass")):
            if f"{n}|{m}|P" not in d:
                continue
            q = {k: d[f"{n}|{m}|{k}"] for k in ("P", "N", "UV", "T", "ao")}
            pr.append(g.prim(q["P"], q["N"], q["T"], i, q["UV"], q["ao"]))
            tt += len(q["T"])
        tris.append(tt)
        mallas.append(dict(name=f"{cid}_LOD{n}", primitives=pr))
        nodos.append(dict(name=f"{cid}_LOD{n}", mesh=len(mallas) - 1, extras=dict(surface="metal")))
    fija = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "colision.json"))).get(cid)
    V, T = (np.array(fija["P"]), np.array(fija["T"])) if fija else (d["COL|P"], d["COL|T"])       # la publicada no se mueve: de ella dependen las coberturas
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    fn = np.cross(b - a, c - a)
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
    mallas.append(dict(name="COL", primitives=[g.prim(V[T].reshape(-1, 3), np.repeat(fn, 3, 0), np.arange(len(T) * 3).reshape(-1, 3))]))
    nodos.append(dict(name="COL", mesh=3, extras=dict(surface="metal", collider=True)))
    nodos.append(dict(name=cid, children=[0, 1, 2, 3], extras=dict(prop=cid, surface="metal", category="vehicle", pivot="bottom", texture_size=2048, lod_dist=14, lod2_dist=45)))
    while len(g.bin) % 4:
        g.bin.append(0)
    J = dict(asset=dict(version="2.0", generator="costa_vehiculos.py"), extensionsUsed=["KHR_materials_clearcoat", "EXT_texture_webp"], extensionsRequired=["EXT_texture_webp"],
             scene=0, scenes=[dict(nodes=[4])], nodes=nodos, meshes=mallas, materials=mats, textures=tex, images=img,
             samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], accessors=g.acc, bufferViews=g.vistas, buffers=[dict(byteLength=len(g.bin))])
    j = json.dumps(J, separators=(",", ":"), ensure_ascii=False).encode()
    j += b" " * (-len(j) % 4)
    crudo = os.path.join(tra, cid + ".crudo.glb")
    with open(crudo, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 20 + len(j) + 8 + len(g.bin)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(g.bin), 0x004E4942) + g.bin)
    fin = os.path.join(sal, cid + ".glb")
    subprocess.run(["node", VPACK, crudo, fin + ".tmp~", "--quiet"], check=True, cwd=RAIZ)
    os.replace(fin + ".tmp~", fin)
    os.remove(crudo)
    P0 = np.vstack([ejes(d[f"0|{m}|P"]) for m in ("paint", "comun", "glass")])
    F = FICHA[cid]
    e = dict(id=cid, file=cid + ".glb", node=cid, size=[round(float(q), 3) for q in np.ptp(P0, axis=0)], tris=tris[0], sizeKB=os.path.getsize(fin) // 1024, surface="metal", category="vehicle",
             collider="mesh", colliderNode="COL", lod1=f"{cid}_LOD1", lod1Tris=tris[1], lod2Tris=tris[2], materials=[m["name"] for m in mats], pivot="bottom",
             notes=F["notas"] + f". Frente a +Z. Pintura '{cid}_paint' (color de instancia = color del coche), lunas '{cid}_glass', lo demás en el atlas común 'mp_coches' (archivos sueltos mp_coches_*.webp, junto al GLB).",
             tint=dict(default=TINTES[F["tinte"]], suggested=TINTES), meshopt=True)
    print(cid, "LOD", tris, "COL", len(T), "peso", e["sizeKB"], "KB, tamaño", e["size"])
    return e


def funde(ruta, clave, nuevo, base=None):
    j = json.load(open(ruta)) if os.path.exists(ruta) else (base or {})
    j.setdefault(clave, {}).update(nuevo)
    with open(ruta + ".tmp~", "w") as f:
        json.dump(j, f, ensure_ascii=False, indent=1)
    os.replace(ruta + ".tmp~", ruta)


if __name__ == "__main__":
    tra, sal, *ids = sys.argv[1:]
    os.makedirs(sal, exist_ok=True)
    for u in COMUNES:
        shutil.copyfile(os.path.join(tra, "tex", u), os.path.join(sal, u + ".tmp~"))
        os.replace(os.path.join(sal, u + ".tmp~"), os.path.join(sal, u))
    M = {c: escribe(c, tra, sal) for c in ids}
    funde(os.path.join(sal, "props_manifest.mas.coches.json"), "props", M)
    print("comunes", sum(os.path.getsize(os.path.join(sal, u)) for u in COMUNES) // 1024, "KB; coches", sum(e["sizeKB"] for e in M.values()), "KB")
