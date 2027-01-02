"""Monta un coche entero en un nivel de detalle: chapa, forro de dentro, piezas, UV definitivas y oclusión por vértice."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import atlas_plan as A
from . import carroceria as C
from . import piezas as Z
from . import solidos as S
from .hoja import Hoja
from .malla import Malla, unit

PLASTICO = {"cerco_d", "cerco_t", "cerco_l", "vierteaguas"}


def redes(s, nivel):
    if not hasattr(s, "_redes"):
        s._redes = {}
    if nivel not in s._redes:
        s._redes[nivel] = C.redes(s, nivel)
        for k, r in s._redes[nivel].items():
            r.nombre_vista = k
    return s._redes[nivel]


def forro(s, nivel):
    """Cara de dentro de puertas, montantes, techo y portón, con los mismos huecos que la chapa, y los cantos de las ventanas."""
    if nivel == 2:                                            # de lejos basta un bulto oscuro que llene la cabina
        z0, z1, y0, y1 = s.hab["tablero"] - 0.05, s.z_col[1], s.z_col[2], s.z_col[3]
        q = [(s.costado_x(y, z) - 0.07, y, z) for y, z in ((y0 - 0.15, z0), (y1, z0), (y1 - 0.12, z1 - 0.03), (y0 + 0.30, z1 - 0.03))]
        P = np.array(q + [(0, y, z) for _, y, z in q])
        T = np.array([(0, 1, 2), (0, 2, 3), (3, 2, 6), (3, 6, 7), (0, 3, 7), (0, 7, 4), (1, 5, 6), (1, 6, 2)])
        c = np.array([0, (y0 + y1) / 2, (z0 + z1) / 2])
        return S.pieza(P, P - c, T, "negro", et="forro")
    n2 = min(nivel + 1, 2)
    R = redes(s, n2)
    M = Malla()
    gr = 0.045
    for k, regs in (("costado", ("puerta_d", "puerta_t", "cerco_d", "cerco_t", "cerco_l", "lateral")), ("capo", ("techo",)), ("cola", ("porton",))):
        for r in regs:
            if r not in R[k].lazos or (s.ciego and r == "porton"):
                continue
            T = Malla()
            C.panel(T, s, R[k], r, n2, estilo=lambda v, nv: None)
            for t in T.tr:
                P, N, V = t["P"] - t["N"] * (gr if r != "techo" else s.forro_techo), -t["N"], t["UV"]
                if r == "lateral":                              # solo de la cintura al techo: lo demás lo tapan asientos y bandeja
                    q = P[t["T"]].mean(1)
                    m = (q[:, 2] > s.hab["suelo"]) & (q[:, 1] < s.hab["fondo"] + (0.10 if s.ciego else 0.35)) & (q[:, 1] > s.hab["pies"] - 0.05)
                    t["T"] = t["T"][m]
                if r.startswith("puerta"):
                    a, b = V.min(0), V.max(0)
                    f = (V - a) / (b - a)
                    U = A.uv("panel_puerta", f[:, 0], f[:, 1])
                elif r == "techo":
                    U = A.metros("techo_int", V[:, 0], V[:, 1], 260)
                else:
                    U = A.metros("plastico_int", V[:, 0], V[:, 1], 300)
                M.mete(P, N, U, t["T"][:, ::-1], "comun", "forro")
    if nivel:                                                 # el canto de las lunas solo se ve de cerca
        return M
    for k, regs in (("costado", ("luna_dd", "luna_dt")), ("luna", ("parabrisas",)), ("cola", ("luneta",))):
        for r in regs:
            for l in R[k].lazos.get(r, []):
                ids = [q for q, _ in l]
                P = R[k].P[ids]
                N = s.normal(P)
                eje = np.abs(P[:, 0]) < 3e-4
                n = len(P)
                j = (np.arange(n) + 1) % n
                usa = ~(eje & eje[j])
                i0 = int(np.nonzero(~usa & np.roll(usa, -1))[0][0] + 1) % n if (~usa).any() else 0
                o = (np.arange(n + 1) + i0) % n if usa.all() else (np.arange(usa.sum() + 1) + i0) % n
                t = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
                w = unit(np.cross(N, t))
                M.suma(S.cinta(P[o] - N[o] * 0.004, P[o] - N[o] * (gr + 0.004) - w[o] * 0.004, "goma_n", normal=w[o], et="forro"))
    return M


def monta(s, nivel):
    """Devuelve (Malla entera con UV de glTF, sitios de las placas)."""
    R = redes(s, nivel)
    if not hasattr(s, "hoja"):
        s.hoja = Hoja(s, redes(s, 0))
    H = s.hoja
    izq, bordes, _ = C.viste(s, nivel, R)
    der = izq.espejo()
    for lado, ref in ((izq, False), (der, True)):
        for t in lado.tr:
            r = t["et"]
            if r in PLASTICO or r in s.plastico:
                t["mat"] = "comun"
                t["UV"] = A.metros("plastico", t["UV"][:, 0], t["UV"][:, 1], 480)
            elif r == "reflectante":
                t["mat"], t["UV"] = "comun", A.muestra("rojo", len(t["P"]))
            elif r == "negro":
                t["mat"], t["UV"] = "comun", A.muestra("negro", len(t["P"]))
            else:
                t["UV"] = H.uv(r, t["UV"], ref)
                if t["mat"] == "lente":
                    t["mat"] = "glass"
    lado = Malla().suma(Z.luces(s, bordes, nivel)).suma(Z.huecos(s, bordes, nivel)).suma(Z.fuera_lado(s, nivel)).suma(Z.interior_lado(s, nivel)).suma(Z.bajos(s, nivel)).suma(forro(s, nivel))
    if s.extra_lado:
        lado.suma(s.extra_lado(s, nivel, bordes, R))
    todo = Malla().suma(izq).suma(der).suma(lado).suma(lado.espejo())
    pla, sitios = Z.matriculas(s, bordes, nivel)
    todo.suma(pla).suma(Z.ruedas(s, nivel)).suma(Z.interior(s, nivel) if nivel < 2 else Malla()).suma(Z.limpias(s, nivel)).suma(Z.escape(s, nivel))
    for t in todo.tr:                                         # piezas sueltas pintadas
        if t["mat"] == "paint" and t["UV"].max() < -4:
            q = np.stack([np.abs(t["P"][:, 0]) * 0.5 + t["P"][:, 1] * 0.8, t["P"][:, 2]], 1)
            if t["et"] == "espejo":                            # casco del retrovisor: desplegado alrededor de su punta de delante
                P = np.abs(t["P"]) * [1, 0, 0] + t["P"] * [0, 1, 1]
                p0 = P[np.argmin(P[:, 1])]
                d = (P - p0)[:, [0, 2]]
                q = d * (1 + 0.75 * (P[:, 1] - p0[1]) / np.maximum(np.linalg.norm(d, axis=1), 1e-4))[:, None]
            q -= q.min(0)
            q = np.minimum(q * min(1, 0.56 / max(q[:, 0].max(), 1e-6), 0.30 / max(q[:, 1].max(), 1e-6)) + 0.02, [0.60, 0.32])
            t["UV"] = H.uv(None, q, clave="sueltas")
    return todo, sitios


MENUDO = {"tirador", "moldura", "antena", "limpia", "limpias", "placa", "luz", "barra", "bisagra", "espejo", "marco", "banda"}      # no dan sombra a la chapa: sus vértices están lejos y saldrían manchas


def sin_motas(T, ao):
    """Un vértice del interior de un panel que queda un pelo por debajo de los triángulos de al lado sale negro y deja una mota en la chapa:
    toma la luz de sus vecinos. Los de los bordes (cantos de las juntas) no se tocan."""
    n = len(ao)
    E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    E, c = np.unique(E, axis=0, return_counts=True)
    borde = np.zeros(n, bool)
    borde[E[c != 2].ravel()] = True
    a, b = np.concatenate([E, E[:, ::-1]]).T
    lo, su, cu = np.full(n, 9.0), np.zeros(n), np.bincount(a, minlength=n)
    np.minimum.at(lo, a, ao[b])
    np.add.at(su, a, ao[b])
    mota = ~borde & (cu >= 3) & (lo > 0.55) & (ao < 0.55 * lo)
    return np.where(mota, su / np.maximum(cu, 1), ao)


def oclusion(M, rayos=28, alcance=1.6, suelo=0.55, semilla=3):
    """Parte de cielo que ve cada vértice (multiplica la que ya traiga). Los cristales no tapan."""
    T, P, off = [], [], 0
    for t in M.tr:
        if t["mat"] == "glass" or t["et"] in MENUDO:
            continue
        P.append(t["P"]); T.append(t["T"] + off); off += len(t["P"])
    P, T = np.concatenate(P), np.concatenate(T)
    bvh = BVHTree.FromPolygons([Vector(p) for p in P], [tuple(int(i) for i in f) for f in T])
    rng = np.random.default_rng(semilla)
    # direcciones repartidas con peso de coseno
    k = np.arange(rayos) + 0.5
    r, a = np.sqrt(k / rayos), k * 2.399963
    D = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)], 1)
    for t in M.tr:
        if t["mat"] == "glass":
            continue
        N = t["N"]
        h = np.where(np.abs(N[:, 2:3]) < 0.9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
        X = unit(np.cross(h, N))
        Y = np.cross(N, X)
        out = np.empty(len(N))
        for i in range(len(N)):
            g = rng.random() * 6.283
            c, s = np.cos(g), np.sin(g)
            d = (D[:, :1] * c - D[:, 1:2] * s) * X[i] + (D[:, :1] * s + D[:, 1:2] * c) * Y[i] + D[:, 2:] * N[i]
            o = t["P"][i] + N[i] * 0.004
            v = 0.0
            for q in d:
                hit = bvh.ray_cast(o, q, alcance)
                if hit[0] is None:
                    v += 1.0 if q[2] > -0.02 or o[2] / max(-q[2], 1e-3) > alcance else suelo + (1 - suelo) * min(1, o[2] / 0.9)
                else:
                    v += 0.35 * (hit[3] / alcance) ** 1.5
            out[i] = v / rayos
        ao = np.clip(t["ao"] * out, 0.02, 1) ** 0.9
        t["ao"] = sin_motas(t["T"], ao) if t["mat"] == "paint" else ao
    return M
