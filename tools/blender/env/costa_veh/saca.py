"""Dentro de Blender: monta los tres niveles de cada coche y los deja en .npz (con sus .json) para que salida.py escriba el GLB.
   blender -b --factory-startup -t 3 -P costa_veh/saca.py -- <carpeta> mp_coche_01 [...] [--rapido]"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bmesh  # noqa: E402
import numpy as np  # noqa: E402

from costa_veh import modelos, monta  # noqa: E402


def casco(P):
    bm = bmesh.new()
    for p in P:
        bm.verts.new(tuple(p))
    q = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({g for g in q["geom_interior"] + q["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    V, F = np.array([v.co[:] for v in bm.verts]), np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free()
    return V, F


def colision(s):
    """Dos cascos convexos: la caja hasta la cintura y la cabina."""
    zc = s.hab["tablero"] + 0.04
    P = []
    for y in np.linspace(s.eje_d - 0.62, s.eje_t + 0.58, 9):
        for z in (0.20, 0.45, 0.70, zc - 0.10):
            x = s.costado_x(y, z)
            if x > 0.2:
                P += [(x, y, z), (-x, y, z)]
    pl = s.vistas["planta"]
    q = np.array([(x, y) for y in (s.eje_d - 0.50, s.eje_d - 0.1, s.eje_d + 0.35) for x in (0, 0.5)])
    for p in pl.a3d(s, q):
        P += [tuple(p), (-p[0], p[1], p[2])]
    y0 = s.vistas["frente"].a3d(s, np.array([(0, 0.35), (0, 0.6), (0.6, 0.35), (0.6, 0.6)]))
    y1 = s.vistas["cola"].a3d(s, np.array([(0, 0.40), (0, 0.85), (0.6, 0.40), (0.6, 0.85)]))
    for p in np.vstack([y0, y1]):
        P += [tuple(p), (-p[0], p[1], p[2])]
    A = casco(P)
    C = []
    for z in (zc - 0.12, zc + 0.25, s.z_col[1]):
        for y in np.linspace(s.z_col[2], s.z_col[3], 7):
            x = s.costado_x(y, z)
            if 0.25 < x < 1.1:
                C += [(x, y, z), (-x, y, z)]
    q = np.array([(x, y) for y in np.linspace(s.z_col[0], s.z_col[3], 6) for x in (0, 0.45)])
    for p in pl.a3d(s, q):
        C += [tuple(p), (-p[0], p[1], p[2])]
    B = casco(C)
    return np.vstack([A[0], B[0]]), np.vstack([A[1], B[1] + len(A[0])])


def guarda_hoja(H, sitios, ruta):
    """El reparto de las hojas de pintura y lunas, para pintura.py y salida.py."""
    lim = lambda R: {k: dict(o=[float(q) for q in t["o"]], a=list(map(float, t["a"])), b=list(map(float, t["b"])), entera=bool(t["entera"]), giro=bool(t["giro"]), red=t["red"]) for k, t in R.items()}
    json.dump(dict(pintura=lim(H.pintura), k_p=float(H.k_p), lunas=lim(H.lunas), k_l=float(H.k_l), placas=sitios), open(ruta, "w"), indent=1)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    rapido = "--rapido" in a
    a = [x for x in a if not x.startswith("--")]
    sal = a.pop(0)
    os.makedirs(sal, exist_ok=True)
    for cid in a:
        s = modelos.COCHES[cid]()
        niv = {}
        for n in range(3):
            t0 = time.time()
            M, sitios = monta.monta(s, n)
            for t in M.tr:
                malo = ~np.isfinite(t["P"]).all(1) | ~np.isfinite(t["UV"]).all(1)
                if malo.any():
                    print("AVISO: puntos nulos en", t["et"], malo.sum())
                    t["P"][malo] = 0
            monta.oclusion(M, rayos=10 if rapido else (30, 20, 14)[n])
            por = {}
            for t in M.tr:
                por[t["et"]] = por.get(t["et"], 0) + len(t["T"])
            print(f"{cid} LOD{n}: {M.tris()} triángulos {dict((m, M.tris(m)) for m in M.mats())} en {time.time() - t0:.0f} s", dict(sorted(por.items(), key=lambda q: -q[1])[:14]))
            for m in M.mats():
                d = M.junta(m)
                for k, v in d.items():
                    niv[f"{n}|{m}|{k}"] = v
        V, F = colision(s)
        niv["COL|P"], niv["COL|T"] = V, F
        np.savez_compressed(os.path.join(sal, cid + ".npz"), **niv)
        H = s.hoja
        guarda_hoja(H, sitios, os.path.join(sal, cid + ".hoja.json"))
        print("hoja", cid, round(H.k_p), "px/m chapa,", round(H.k_l), "px/m lunas; COL", len(F))
