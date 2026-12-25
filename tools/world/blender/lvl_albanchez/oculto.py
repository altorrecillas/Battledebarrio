"""Quita lo que no se ve desde ningún sitio pisable y dice a qué paredes no vale la pena darles lightmap.

El presupuesto se gasta en triángulos que nadie mira: patios interiores, la cara de arriba de un alero que da a un tejado, traseras que solo
ven otras traseras… Se tiran rayos desde los ojos de quien anda por todo lo alcanzable (juego.Sitio.alcance), a la altura de la vista y subido
a un estorbo, contra la propia malla del pueblo. Se decide por grupos de 60 cm con la misma orientación, nunca pieza a pieza: así un
barrote no pierde la mitad. De cada cara se prueban el centro y las esquinas. Lo que no se ve pero da la espalda al sol se queda si es grande, porque la sombra la proyectan esas caras.

`poda(B, ctx)` lo llama level.build() antes de agrupar las mallas; ALB_SIN_PODA=1 la salta. Tarda cinco minutos."""
import math
import os
import time

import numpy as np

from . import base as b

TRASLUCIDO = {'glass', 'shopglass', 'foliage', 'alb_calcas', 'water', 'estancias', 'netting', 'scrim'}
HORIZONTE = {'alb_sierra_cerca', 'alb_sierra_lejos'}
SOL = (-0.694, 0.643, 0.324)          # hacia el sol del mapa: acimut 245°, altura 40°
OJOS = (1.65, 3.1)                    # de pie; y encima de un coche o de un murete, o saltando


class _Malla:
    """Los polígonos de un cubo, en arrays."""

    def __init__(self, k, q):
        self.k, self.q = k, q
        self.V = np.array(q.verts, float).reshape(-1, 3)
        self.n = np.fromiter((len(p) for p in q.polys), int, len(q.polys))
        self.L = np.fromiter((i for p in q.polys for i in p), int, int(self.n.sum()))
        self.ini = np.concatenate(([0], np.cumsum(self.n)[:-1]))
        P = self.V[self.L]
        self.cen = np.add.reduceat(P, self.ini, 0) / self.n[:, None]
        # normal de Newell: vale para cualquier polígono
        sig = np.arange(len(self.L)) + 1
        sig[self.ini + self.n - 1] = self.ini
        d = P[sig]
        N = np.stack([(P[:, 1] - d[:, 1]) * (P[:, 2] + d[:, 2]), (P[:, 2] - d[:, 2]) * (P[:, 0] + d[:, 0]), (P[:, 0] - d[:, 0]) * (P[:, 1] + d[:, 1])], 1)
        N = np.add.reduceat(N, self.ini, 0)
        A2 = np.linalg.norm(N, axis=1)
        self.N, self.A = N / np.maximum(A2, 1e-12)[:, None], A2 / 2

    def tris(self):
        T, m = [], int(self.n.max())
        for k in range(1, m - 1):
            f = self.n > k + 1
            T.append(np.stack([self.L[self.ini[f]], self.L[self.ini[f] + k], self.L[self.ini[f] + k + 1]], 1))
        return np.concatenate(T) if T else np.zeros((0, 3), int)

    def deja(self, ok):
        """se queda solo con los polígonos ok."""
        q, W = self.q, np.repeat(ok, self.n)
        L = self.L[W]
        usa, nuevo = np.unique(L, return_inverse=True)
        n = self.n[ok]
        q.verts = self.V[usa].ravel().tolist()
        c, q.polys = nuevo.ravel().tolist(), []
        i = 0
        for k in n.tolist():
            q.polys.append(tuple(c[i:i + k]))
            i += k
        f = lambda a, m: np.array(a, float).reshape(-1, m)[W].ravel().tolist()  # noqa: E731
        q.uv, q.col = f(q.uv, 2), f(q.col, 4)
        if q.nrm is not None:
            q.nrm = f(q.nrm, 3)
        q.smooth = np.array(q.smooth, dtype=object)[ok].tolist()
        if q.isl is not None:
            q.isl = np.array(q.isl)[ok].tolist()
        q.npoly = len(q.polys)


def poda(B, ctx):
    S = getattr(ctx, 'juego', None)
    if S is None or getattr(S, 'V', None) is None or ctx.solo_desgaste or os.environ.get('ALB_SIN_PODA') == '1':
        return
    try:
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
    except ImportError:
        return
    t0 = time.time()
    M = [_Malla(k, q) for k, q in B.buckets.items() if q.npoly]
    V, F, m0 = [], [], 0
    for m in M:
        if m.k[0] in TRASLUCIDO:
            continue
        T = m.tris()
        c = m.V[T]
        T = T[np.linalg.norm(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]), axis=1) > .024]          # lo menudo no tapa nada
        V.append(m.V)
        F.append(T + m0)
        m0 += len(m.V)
    arbol = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(F).tolist())
    j, i = np.nonzero(S.V)
    k = (j % 4 == 0) & (i % 4 == 0)
    j, i = j[k], i[k]
    E = np.stack([S.ox + i * S.RASTER, S.H[j, i], S.oz + j * S.RASTER], 1)
    E = np.concatenate([E + (0, h, 0) for h in OJOS])
    azar = np.random.default_rng(3)
    menu = [q[k] for q in (getattr(ctx, 'camaras_menu', None) or ()) for k in ('frm', 'to')]
    menu = np.array([p for p in menu if len(p) == 3], float).reshape(-1, 3)
    E_lejos = np.concatenate([azar.choice(E, min(len(E), 500), replace=False), menu])
    celdas = {}

    def ojos(p):
        c = int(p[0] // 4), int(p[2] // 4)
        e = celdas.get(c)
        if e is None:
            d = np.hypot(E[:, 0] - c[0] * 4 - 2, E[:, 2] - c[1] * 4 - 2)
            e = [np.flatnonzero((d >= a) & (d < z)) for a, z in ((0, 9), (9, 30), (30, 160))]
            e = [w if len(w) <= 170 else azar.choice(w, 170, replace=False) for w in e]
            e = celdas[c] = np.concatenate([E[np.concatenate(e)], menu])
        return e

    def se_ve(P, n, tope, lejos=False):
        O = E_lejos if lejos else ojos(P)
        P = P + n * .012
        d = O - P
        L = np.sqrt((d * d).sum(1))
        f = np.flatnonzero((L < tope) & (d @ n > .02 * L))
        if not len(f):
            return False
        f = f[np.argsort(L[f])]
        if len(f) > 90 and not lejos:
            f = np.concatenate([f[:40], f[40::max(1, (len(f) - 40) // 50)]])
        o = Vector(P)
        return any(arbol.ray_cast(o, Vector(d[e] / L[e]), float(L[e]))[0] is None for e in f)

    def puntos(m, t):
        """centro y, si la cara no es menuda, cerca de cada esquina: a una jamba o a una puerta les tapa el centro la persiana o un listón, y se ven."""
        c = m.cen[t]
        yield c
        C = m.V[m.L[m.ini[t]:m.ini[t] + m.n[t]]]
        if np.abs(C - c).max() > .06:
            for v in C[:8]:
                yield c + (v - c) * .88
            if len(C) == 4 and np.abs(C - c).max() > .5:
                for i in range(4):
                    yield c + ((C[i] + C[(i + 1) % 4]) / 2 - c) * .92

    quita = {}
    ctx.lm_oculto = set()
    fuera = {}
    for m in M:
        mat, modo, _ = m.k
        if mat in b.SUELOS and modo != 'lm' or mat in HORIZONTE or mat == 'alb_calcas':               # los suelos también son colisión
            continue
        if modo == 'lm':                                                  # no se quita: solo pierde densidad de lightmap
            ve = np.zeros(len(m.n), bool)
            for g in range(len(m.n)):
                C = m.V[m.L[m.ini[g]:m.ini[g] + m.n[g]]]
                Q = [m.cen[g]] + ([] if m.A[g] < .3 else [m.cen[g] + (v - m.cen[g]) * .8 for v in C[:6]])
                ve[g] = any(se_ve(v, m.N[g], 160) for v in Q)
            for c in m.cen[~ve]:
                ctx.lm_oculto.add(_llave(c[0], c[1], c[2]))
            fuera[('lm', '')] = fuera.get(('lm', ''), 0) + float(m.A[~ve].sum())
            continue
        lejos = modo == 'nb'
        G = np.concatenate([np.floor(m.cen / .6), np.round(m.N * 1.2)], 1).astype(int)
        _, g = np.unique(G, axis=0, return_inverse=True)
        g = g.ravel()
        orden = np.lexsort((-m.A, g))
        cor = np.flatnonzero(np.diff(np.concatenate(([-1], g[orden], [-2]))))
        ok = np.ones(len(m.n), bool)
        for a, z in zip(cor, cor[1:]):
            q = orden[a:z]
            s = q if len(q) < 3 else q[[0, len(q) // 2, -1]]
            if not any(se_ve(p, m.N[t], max(60.0, 900 * math.sqrt(m.A[t]))) or lejos and se_ve(p, m.N[t], 1e9, True) for t in s for p in puntos(m, t)):
                ok[q] = False
        if not lejos:                                                    # sombra: caras grandes de espaldas al sol
            ok |= (m.A > .015) & (m.N @ np.array(SOL) < .02)
        if not ok.all():
            quita[id(m)] = (m, ok)
    n = 0
    for m, ok in quita.values():
        k = int((m.n[~ok] - 2).sum())
        n += k
        fuera[m.k[:2]] = fuera.get(m.k[:2], 0) + k
        m.deja(ok)
    B.tri_count -= n
    lm = fuera.pop(('lm', ''), 0)
    print(f'[oculto] {n} triángulos que no se ven desde ningún sitio, fuera; {lm:.0f} m² de lightmap a baja densidad; {time.time() - t0:.0f} s')
    print('[oculto]', sorted(((v, *k) for k, v in fuera.items()), reverse=True)[:12])


def _llave(x, y, z):
    return round(float(x) * 50), round(float(y) * 50), round(float(z) * 50)
