"""Lo vivido: churretes, humedad, desconchones, remiendos, óxido, verdín, hierba y restos en el suelo. Se dibuja EL ÚLTIMO.

No sabe cómo está hecha cada casa: recoge las caras ya dibujadas de los materiales que admiten suciedad (Receptor), y cada calca se proyecta
sobre ellas y se recorta en huecos, esquinas y escalones. Así sigue valiendo aunque los demás módulos cambien. Dónde va cada cosa sí sale de
los datos: el plan de las casas (casas.casas_del_pueblo), las tapias y tapas de terreno (ctx.terreno) y las zonas de suelo.

Todo va en `alb_calcas` (un material, ya presente): sin colisión, sin sombra y sin mallas nuevas salvo las del propio atlas.
    ALB_SUCIEDAD=0…2   densidad (1 por defecto; 0 lo apaga)          ALB_SUCIEDAD_LISTA=archivo.json   qué hay y dónde, para ir a mirarlo
Con make_wear.py (ctx.solo_desgaste) solo se añaden los rasgos de B.wear.
"""
import json
import math
import os
from collections import Counter, defaultdict

import numpy as np

import decals_albanchez as C

from . import base as b
from .base import geo

DENSIDAD = float(os.environ.get('ALB_SUCIEDAD', '1'))
CAL = {'alb_cal', 'alb_cal_vieja', 'alb_mamposteria_cal', 'plaster'}
PIEDRA = {'alb_laja', 'alb_esquisto', 'alb_ladrillo', 'brick', 'alb_bancal', 'stone_smooth'}
OBRA = {'alb_zocalo', 'concrete', 'alb_cemento', 'alb_hormigon', 'alb_gunita'}
TEJA = {'alb_teja'}
RECIBE = CAL | PIEDRA | OBRA | TEJA | b.SUELOS
ALZA = 0.0045                 # lo que se separa de la superficie; el material lleva además su propio desplazamiento de profundidad
TIRAS, MANCHAS, PARCHES, HIERRO, TAPAS = range(5)       # orden de pintado: lo último queda encima
BAJO = dict(alero_teja=0.05, cornisa=0.47, dientes=0.31, dientes_vistos=0.31, rasilla=0.235, losa=0.12, chapa=0.07, pretil=0.02)


# ------------------------------------------------------------------------------------------------ proyección
class Receptor:
    """Las caras que admiten suciedad, en una rejilla en planta de 2 m."""
    CELDA = 2.0

    def __init__(s, B):
        P, M = [], []
        s.mats = []
        for (mat, modo, _), q in B.buckets.items():
            if mat not in RECIBE or modo == 'nb' or not q.npoly:
                continue
            v = np.array(q.verts, float).reshape(-1, 3)
            i = len(s.mats)
            s.mats.append(mat)
            por_n = defaultdict(list)
            for p in q.polys:
                por_n[len(p)].append(p)
            for n, ps in por_n.items():
                ps = np.array(ps)
                if n == 3:
                    ps = ps[:, [0, 1, 2, 2]]
                elif n > 4:                                  # en abanico: aquí solo hay polígonos convexos
                    ps = np.concatenate([ps[:, [0, k, k + 1, k + 1]] for k in range(1, n - 1)])
                P.append(v[ps])
                M.append(np.full(len(ps), i))
        s.P, s.M = np.concatenate(P), np.concatenate(M)
        g = np.cross(s.P[:, 2] - s.P[:, 0], s.P[:, 3] - s.P[:, 1])
        L = np.linalg.norm(g, axis=1)
        ok = L > 2e-4
        s.P, s.M, g, L = s.P[ok], s.M[ok], g[ok], L[ok]
        s.N, s.A = g / L[:, None], L / 2
        lo, hi = s.P.min(1), s.P.max(1)
        s.lo, s.hi = lo, hi
        i0, i1 = np.floor(lo[:, [0, 2]] / s.CELDA).astype(int), np.floor(hi[:, [0, 2]] / s.CELDA).astype(int)
        s.rej = defaultdict(list)
        una = (i0 == i1).all(1)
        for k, (i, j) in zip(np.flatnonzero(una).tolist(), i0[una].tolist()):
            s.rej[i, j].append(k)
        for k in np.flatnonzero(~una).tolist():
            for i in range(i0[k, 0], i1[k, 0] + 1):
                for j in range(i0[k, 1], i1[k, 1] + 1):
                    s.rej[i, j].append(k)
        s.rej = {k: np.array(v) for k, v in s.rej.items()}

    def cerca(s, lo, hi):
        c = s.CELDA
        L = [s.rej[q] for i in range(math.floor(lo[0] / c), math.floor(hi[0] / c) + 1) for j in range(math.floor(lo[2] / c), math.floor(hi[2] / c) + 1)
             if (q := (i, j)) in s.rej]
        if not L:
            return np.zeros(0, int)
        k = np.unique(np.concatenate(L)) if len(L) > 1 else L[0]
        return k[((s.lo[k] <= hi) & (s.hi[k] >= lo)).all(1)]

    def suelo(s, x, z, y=None, alcance=0.6):
        """(y, material, normal) de la cara más alta que mira arriba en (x, z), cerca de la cota y si se da; o None."""
        k = s.rej.get((math.floor(x / s.CELDA), math.floor(z / s.CELDA)))
        if k is None:
            return None
        k = k[(s.N[k, 1] > 0.6) & (s.lo[k, 0] <= x) & (s.hi[k, 0] >= x) & (s.lo[k, 2] <= z) & (s.hi[k, 2] >= z)]
        mejor = None
        for i in k:
            q = s.P[i]
            c = 0
            for a, e in zip(q, np.roll(q, -1, 0)):           # dentro del cuadro, en planta
                d = (e[0] - a[0]) * (z - a[2]) - (e[2] - a[2]) * (x - a[0])
                if abs(d) > 1e-9:
                    c |= 1 if d > 0 else 2
            if c == 3:
                continue
            n = s.N[i]
            h = q[0, 1] - (n[0] * (x - q[0, 0]) + n[2] * (z - q[0, 2])) / n[1]
            if y is not None and abs(h - y) > alcance:
                continue
            if mejor is None or h > mejor[0]:
                mejor = (float(h), s.mats[s.M[i]], n)
        return mejor


def _recorta(q, e, v, signo):
    """Sutherland-Hodgman contra el plano coordenada[e] = v (se queda signo·(c − v) ≥ 0)."""
    out = []
    n = len(q)
    for i in range(n):
        a, c = q[i - 1], q[i]
        da, dc = signo * (a[e] - v), signo * (c[e] - v)
        if (da >= 0) != (dc >= 0):
            t = da / (da - dc)
            out.append(tuple(a[k] + (c[k] - a[k]) * t for k in range(3)))
        if dc >= 0:
            out.append(c)
    return out


def _area2(q):
    s = 0.0
    for i in range(len(q)):
        s += q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1]
    return s / 2


def _pule(q):
    """Sin vértices repetidos ni alineados."""
    q = [p for i, p in enumerate(q) if math.dist(p, q[i - 1]) > 1e-3]
    out = []
    for i, p in enumerate(q):
        a, c = q[i - 1], q[(i + 1) % len(q)]
        L = math.dist(a, c)
        if L > 1e-6 and abs((c[0] - a[0]) * (p[1] - a[1]) - (c[1] - a[1]) * (p[0] - a[0])) / L < 1.2e-3 and abs(p[2] - a[2] - (c[2] - a[2]) * math.dist(a, p) / L) < 2.5e-3:
            continue
        out.append(p)
    return out if len(out) > 2 else q


def funde_convexos(T, llano):
    """Une los trozos del mismo plano que comparten una arista mientras el conjunto siga siendo convexo."""
    T = [q for q in map(_pule, T) if len(q) > 2]
    G = []
    for q in T:
        K = np.array([(p[0], p[1], 1.0) for p in q])
        g, *_ = np.linalg.lstsq(K, np.array([p[2] for p in q]), rcond=None)
        G.append(g)
    otra = True
    while otra:
        otra = False
        for i in range(len(T)):
            for j in range(i + 1, len(T)):
                P, Q = T[i], T[j]
                m = None
                for a in range(len(P)):
                    for e in range(len(Q)):
                        if math.dist(P[a], Q[(e + 1) % len(Q)]) < 3e-3 and math.dist(P[(a + 1) % len(P)], Q[e]) < 3e-3:
                            m = [P[(a + 1 + k) % len(P)] for k in range(len(P))] + [Q[(e + 2 + k) % len(Q)] for k in range(len(Q) - 2)]
                            break
                    if m:
                        break
                if not m or any(abs(G[i][0] * p[0] + G[i][1] * p[1] + G[i][2] - p[2]) > llano for p in Q):
                    continue
                m = _pule(m)
                if any((m[k][0] - m[k - 1][0]) * (m[(k + 1) % len(m)][1] - m[k][1]) - (m[k][1] - m[k - 1][1]) * (m[(k + 1) % len(m)][0] - m[k][0]) < -1e-5 for k in range(len(m))):
                    continue
                T[i] = m
                del T[j], G[j]
                otra = True
                break
            if otra:
                break
    return T


def funde_cuadros(T, llano):
    """Une los trozos que son rectángulos (en el plano de la calca), comparten un lado entero y están en el mismo plano: las paredes vienen cortadas por los huecos."""
    R, otros = [], []
    for q in T:
        x, y = [p[0] for p in q], [p[1] for p in q]
        a, b_, c, d = min(x), max(x), min(y), max(y)
        if len(q) in (4, 5, 6) and abs(abs(_area2(q)) - (b_ - a) * (d - c)) < 2e-4:
            K = np.column_stack([x, y, np.ones(len(q))])
            g, *_ = np.linalg.lstsq(K, np.array([p[2] for p in q]), rcond=None)
            R.append([a, c, b_, d, g])
        else:
            otros.append(q)
    z = lambda r, x, y: r[4][0] * x + r[4][1] * y + r[4][2]  # noqa: E731
    otra = len(R) > 1
    while otra:
        otra = False
        for i in range(len(R)):
            for j in range(i + 1, len(R)):
                p, q = R[i], R[j]
                h = abs(p[1] - q[1]) < 3e-3 and abs(p[3] - q[3]) < 3e-3 and min(abs(p[2] - q[0]), abs(q[2] - p[0])) < 3e-3
                v = abs(p[0] - q[0]) < 3e-3 and abs(p[2] - q[2]) < 3e-3 and min(abs(p[3] - q[1]), abs(q[3] - p[1])) < 3e-3
                if not (h or v):
                    continue
                m = [min(p[0], q[0]), min(p[1], q[1]), max(p[2], q[2]), max(p[3], q[3])]
                if any(abs(z(p, x, y) - z(q, x, y)) > llano for x in (m[0], m[2]) for y in (m[1], m[3])):
                    continue
                R[i] = m + [(p[4] + q[4]) / 2]
                del R[j]
                otra = True
                break
            if otra:
                break
    return otros + [[(x, y, float(z(r, x, y))) for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3]))] for r in R]


class Pintor:
    def __init__(s, B, R):
        s.B, s.R = B, R
        s.capas = [[] for _ in range(5)]
        s.sitios = defaultdict(list)
        s.cuenta, s.tris, s.area = Counter(), Counter(), Counter()
        s.fuera, s.de, s.origen = 0, '', Counter()
        s.lista = []                      # (calca, punto, normal): para ir a mirarlas

    def libre(s, clase, p, d):
        """True (y lo apunta) si no hay otra calca de esa clase a menos de d metros: ninguna se repite a la vista."""
        if any(math.dist(p, q) < d for q in s.sitios[clase]):
            return False
        s.sitios[clase].append(tuple(map(float, p)))
        return True

    def pon(s, nombre, o, U, V, an, al, color=(1, 1, 1), alfa=1.0, capa=MANCHAS, N=None, voltea=False, gira=False, funde=(0, 0), funde_v=(0, 0), w=(-0.05, 0.07), coseno=0.86,
            cubre=0.4, admite=RECIBE, recorte=(0.0, 1.0), uv=None, alza=ALZA, llano=0.003):
        """Pega la calca centrada en `o`, con U a la derecha y V hacia arriba (V puede ir inclinada respecto a U: sigue la cuesta).
        funde: metros en que se desvanece por cada lado; funde_v: por abajo y por arriba. w: profundidades que alcanza. cubre: si toca menos
        de esa parte de su tamaño, no se pone. recorte: trozo de la calca a lo ancho (periódicas). gira: media vuelta. Devuelve triángulos."""
        o, U, V = np.asarray(o, float), np.asarray(U, float), np.asarray(V, float)
        n = np.cross(U, V)
        n /= np.linalg.norm(n)
        N = n if N is None else np.asarray(N, float)
        M = np.linalg.inv(np.stack([U, V, N], 1))
        e = np.abs(U) * an / 2 + np.abs(V) * al / 2 + 0.1
        k = s.R.cerca(o - e, o + e)
        if len(k):
            k = k[(s.R.N[k] @ n > coseno)]
        if not len(k):
            s.fuera += 1
            return 0
        L = np.einsum('ij,kvj->kvi', M, s.R.P[k] - o)
        a, h = an / 2, al / 2
        lo, hi = L.min(1), L.max(1)
        ok = (lo[:, 0] < a) & (hi[:, 0] > -a) & (lo[:, 1] < h) & (hi[:, 1] > -h) & (hi[:, 2] > w[0]) & (lo[:, 2] < w[1])
        k, L = k[ok], L[ok]
        if admite is not RECIBE:
            ok = np.array([s.R.mats[m] in admite for m in s.R.M[k]], bool)
            k, L = k[ok], L[ok]
        if not len(k):
            s.fuera += 1
            return 0
        Q = [[p for i, p in enumerate(q) if i == 0 or p != q[i - 1]] for q in L.tolist()]
        cu = sorted({-a, a} | ({-a + funde[0]} if funde[0] else set()) | ({a - funde[1]} if funde[1] else set()))
        cv = sorted({-h, h} | ({-h + funde_v[0]} if funde_v[0] else set()) | ({h - funde_v[1]} if funde_v[1] else set()))
        u0, v0, u1, v1 = uv or C.rect_uv(nombre)
        u0, u1 = u0 + (u1 - u0) * recorte[0], u0 + (u1 - u0) * recorte[1]
        if voltea:
            u0, u1 = u1, u0
        if gira:
            u0, u1, v0, v1 = u1, u0, v1, v0
        rgb = tuple(float(c) for c in color[:3])

        def alfa_en(x, y):
            f = 1.0
            if funde[0]:
                f *= min(1.0, max(0.0, (x + a) / funde[0]))
            if funde[1]:
                f *= min(1.0, max(0.0, (a - x) / funde[1]))
            if funde_v[0]:
                f *= min(1.0, max(0.0, (y + h) / funde_v[0]))
            if funde_v[1]:
                f *= min(1.0, max(0.0, (h - y) / funde_v[1]))
            return alfa * f

        todo, trozos = 0.0, []
        for i in range(len(cu) - 1):
            for j in range(len(cv) - 1):
                x0, x1, y0, y1 = cu[i], cu[i + 1], cv[j], cv[j + 1]
                T, S = [], 0.0
                for q in Q:
                    q = _recorta(q, 0, x0, 1)
                    if len(q) > 2:
                        q = _recorta(q, 0, x1, -1)
                    if len(q) > 2:
                        q = _recorta(q, 1, y0, 1)
                    if len(q) > 2:
                        q = _recorta(q, 1, y1, -1)
                    if len(q) < 3 or not all(w[0] <= p[2] <= w[1] for p in q):
                        continue
                    A = _area2(q)
                    if A < 0:
                        q, A = q[::-1], -A
                    if A < 1.5e-4:
                        continue
                    S += A
                    T.append(q)
                if not T:
                    continue
                r = (x1 - x0) * (y1 - y0)
                if S > 0.992 * r and S < 1.008 * r and len(T) > 1:      # si es todo un plano, basta un cuadro
                    p = np.array([c for q in T for c in q])
                    K = np.column_stack([p[:, :2], np.ones(len(p))])
                    g, *_ = np.linalg.lstsq(K, p[:, 2], rcond=None)
                    if np.abs(K @ g - p[:, 2]).max() < llano:
                        T = [[(x, y, float(g[0] * x + g[1] * y + g[2])) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]]
                elif len(T) > 1:
                    T = funde_cuadros(funde_convexos(T, llano), llano)
                todo += min(S, r)
                trozos += T
        if todo < cubre * an * al:
            s.fuera += 1
            return 0
        t = 0
        celda = geo.cell_of(o[0], o[2])
        for q in trozos:
            pts = [tuple((o + U * p[0] + V * p[1] + N * (p[2] + alza)).tolist()) for p in q]
            T = [(u0 + (u1 - u0) * (p[0] + a) / an, v0 + (v1 - v0) * (p[1] + h) / al) for p in q]
            s.capas[capa].append((celda, pts, T, [rgb + (alfa_en(p[0], p[1]),) for p in q]))
            t += len(q) - 2
        s.cuenta[nombre] += 1
        s.origen[s.de] += t
        s.tris[nombre] += t
        s.area[nombre] += todo
        s.lista.append((nombre, np.round(o, 2).tolist(), np.round(n, 2).tolist()))
        return t

    def manta(s, nombre, o, U, V, an, al, color, alfa, capa, y, voltea=False, funde=(0, 0), recorte=(0.0, 1.0), admite=b.SUELOS, sobra=0.006):
        """Calca de suelo en cuadros sueltos apoyados en las cotas medidas, sin seguir la malla: 2 triángulos donde proyectarla cuesta 15.
        U, V: direcciones en planta. None si el suelo no es ahí casi plano (escalones, bordillos): entonces hay que usar `pon`."""
        n = max(2, min(4, int(an / 0.45) + 1))
        X, K, H = [], [], []
        for i in range(n + 1):
            for j in (0, 1, 2):
                a, h = -an / 2 + an * i / n, -al / 2 + al * j / 2
                x, z = o[0] + U[0] * a + V[0] * h, o[2] + U[2] * a + V[2] * h
                q = s.R.suelo(x, z, y, 0.4)
                if not q or q[1] not in admite:
                    return None
                X.append((a, h, 1.0))
                H.append(q[0])
        X, H = np.array(X), np.array(H)
        g, *_ = np.linalg.lstsq(X, H, rcond=None)
        e = H - X @ g
        if e.max() - e.min() > 0.028:
            return None
        g[2] += max(0.0, e.max()) + sobra
        cu = [-an / 2] + ([-an / 2 + funde[0]] if funde[0] else []) + ([an / 2 - funde[1]] if funde[1] and an - funde[1] - funde[0] > 0.02 else []) + [an / 2]
        u0, v0, u1, v1 = C.rect_uv(nombre)
        u0, u1 = u0 + (u1 - u0) * recorte[0], u0 + (u1 - u0) * recorte[1]
        if voltea:
            u0, u1 = u1, u0
        rgb, celda, t = tuple(color[:3]), geo.cell_of(o[0], o[2]), 0
        for a0, a1 in zip(cu, cu[1:]):
            pts, T, col = [], [], []
            for a, h in ((a0, -al / 2), (a1, -al / 2), (a1, al / 2), (a0, al / 2)):
                pts.append((float(o[0] + U[0] * a + V[0] * h), float(g[0] * a + g[1] * h + g[2]), float(o[2] + U[2] * a + V[2] * h)))
                T.append((u0 + (u1 - u0) * (a / an + 0.5), v0 + (v1 - v0) * (h / al + 0.5)))
                k = min(1.0, (a + an / 2) / funde[0]) if funde[0] else 1.0
                k *= min(1.0, (an / 2 - a) / funde[1]) if funde[1] else 1.0
                col.append(rgb + (alfa * max(0.0, k),))
            s.capas[capa].append((celda, pts, T, col))
            t += 2
        s.cuenta[nombre] += 1
        s.origen[s.de] += t
        s.tris[nombre] += t
        s.area[nombre] += an * al
        s.lista.append((nombre, np.round(np.asarray(o, float), 2).tolist(), [0, 1, 0]))
        return t

    def emite(s):
        n = 0
        for capa in s.capas:
            for celda, pts, T, col in capa:
                k = s.B.bucket('alb_calcas', 'vc', celda)
                k.add_poly(pts, T, (1, 1, 1, 1))
                k.col[-4 * len(pts):] = [c for q in col for c in q]
                n += len(pts) - 2
        s.B.tri_count += n
        return n


# ------------------------------------------------------------------------------------------------ fachadas
class Pared:
    """Una fachada del plan, vista como la necesita la suciedad."""

    def __init__(s, casa, f):
        s.c, s.f, s.W = casa, f, f.W
        s.fr, _ = b.marco(f.arista.a, f.arista.b, 0.0)
        s.U, s.N = np.array(s.fr.U, float), np.array(s.fr.W, float)
        s.mat, s.tin = f.muro or casa.estilo.muro
        s.vieja = min(1.0, max(0.0, casa.estilo.vieja))
        s.umbria = max(0.0, -s.N[2])                                                 # cara norte
        s.sombra = min(1.0, 0.62 * s.umbria + 0.38 * max(0.0, 1 - (f.frente - 1.5) / 4.5))      # y calle estrecha
        s.zoc = None
        su = f.suelo
        if f.zocalo and f.detalle > 0 and max(v for _, v in f.tope) - min(v for _, v in su) > f.zocalo[2] + 0.8:
            zm, zt, za, nivel, remate, zv = f.zocalo
            top = max(v for _, v in su)
            nivel = nivel and top - min(v for _, v in su) + za < 2.25
            s.zoc = (zm, zt, [(0.0, top + za), (f.W, top + za)] if nivel else [(u, v + za) for u, v in su], zv)

    def p(s, u, v, w=0.0):
        return s.fr.p(u, v, w)

    def pie(s, u):
        """De dónde arranca la cal: del zócalo o del suelo."""
        return float(np.interp(u, *zip(*s.zoc[2]))) if s.zoc else s.f.suelo_en(u)

    def pendiente(s, g, u0, u1):
        return (g(u1) - g(u0)) / max(1e-6, u1 - u0)

    def hueco_en(s, u, v, m=0.0):
        return next((h for h in s.f.huecos if h.u0 - m < u < h.u1 + m and h.v0 - m < v < h.v1 + m), None)


def tinte(r, base=(1.0, 1.0, 1.0), var=0.10):
    k = r.uniform(1 - 2 * var, 1.0)
    return tuple(min(1.0, c * k * r.uniform(1 - var * 0.5, 1)) for c in base)


def corrida(P, pa, nombres, u0, u1, g, al, r, capa=TIRAS, color=(1, 1, 1), alfa=0.8, abajo=True, funde=0.5, escala=1.0, entera=None, w=(-0.05, 0.07), admite=RECIBE, d=0.0, cubre=0.25, alza=ALZA):
    """Calcas periódicas seguidas de u0 a u1, apoyadas en la línea g(u) (abajo=True: g es su canto de abajo; False: el de arriba)."""
    L = u1 - u0
    if L < 0.35:
        return 0
    an = C.TAM[nombres[0]][0] * escala
    fase = r.random()
    f0 = 0 if entera and u0 < 0.03 else min(funde, L * 0.45)          # en la esquina de la casa se corta en seco, sin desvanecerse
    f1 = 0 if entera and u1 > entera - 0.03 else min(funde, L * 0.45)
    u, t, i = u0, 0, 0
    tr = nombres[r.randrange(len(nombres))]
    while u < u1 - 0.02:
        e = min(u1, u + an * (1 - fase))
        if e - u < 0.18 and e < u1:                           # sobra una tira: se la salta
            fase = 0.0
            continue
        c = (u + e) / 2
        m = pa.pendiente(g, u, e)
        U = pa.U + np.array((0, m, 0))
        o = np.array(pa.p(c, (g(u) + g(e)) / 2 + (al / 2 if abajo else -al / 2), d))
        t += P.pon(tr, o, U, (0, 1, 0), e - u, al, color, alfa, capa, N=pa.N, funde=(f0 if i == 0 else 0, f1 if e > u1 - 0.02 else 0),
                   recorte=(fase, fase + (e - u) / an), w=w, admite=admite, cubre=cubre, alza=alza)
        u, fase, i = e, 0.0, i + 1
        tr = nombres[r.randrange(len(nombres))]
    return t


def fachada(P, pa, r):
    f, W, v = pa.f, pa.W, pa.vieja
    k = DENSIDAD
    cal = pa.mat in CAL
    lim = f.suelo_en(W / 2) + 9.0
    clases = 0
    # ---- 1. lo que escurre de la coronación: tejas y pretiles (028, 030, 032)
    alto = min(q[1] for q in f.tope) - max(q[1] for q in f.suelo)
    if cal and alto > 2.0:
        q = (0.30 + 0.45 * v) * k
        n = int(q * W / 8.0 + r.random())
        for _ in range(min(n, 2)):
            L = min(W, r.uniform(1.5, 4.2))
            c0 = BAJO.get(f.corona, 0.05)
            al = r.uniform(0.75, 1.15) * (1.0 + 0.45 * v)
            v0 = f.tope_en(W / 2) - c0 - al
            pisa = lambda u: sum(max(0.0, min(h.u1, u + L) - max(h.u0, u)) * max(0.0, h.v1 - v0) for h in f.huecos)  # noqa: E731
            u0 = min((0.0, W - L, r.uniform(0, W - L), r.uniform(0, W - L)), key=lambda u: pisa(u) + 0.15 * r.random())     # entre ventanas mejor que encima
            col = tinte(r, r.choice([(1.0, 0.93, 0.84), (0.93, 0.90, 0.86), (1.0, 0.88, 0.72), (0.80, 0.78, 0.76)]))
            clases += corrida(P, pa, ('churrete_alero_a', 'churrete_alero_b'), u0, u0 + L, lambda u: f.tope_en(u) - c0, min(al, alto - 0.6), r, TIRAS, col,
                              min(1.0, r.uniform(0.50, 0.85) + 0.25 * v), abajo=False, funde=0.7, escala=r.uniform(0.85, 1.15), admite=CAL, entera=W) > 0
    # ---- 2. bajo alféizares y losas de balcón
    for h in f.huecos:
        s0 = f.suelo_en(h.uc)
        if h.tipo in ('ventana', 'ventanuco') and h.v0 - s0 > 0.55 and h.v0 < lim and r.random() < (0.50 + 0.40 * v) * k:
            col, alfa = tinte(r), r.uniform(0.45, 0.80) + 0.15 * v
            an = h.u1 - h.u0 + 0.16
            al = min(C.TAM['alfeizar_a'][1] * r.uniform(0.85, 1.30), h.v0 - s0 - 0.08)
            t = r.random() < 0.5
            nom = r.choice(('alfeizar_a', 'alfeizar_b'))
            top = h.v0 - 0.055
            if an < 1.45:
                P.pon(nom, pa.p(h.uc, top - al / 2), pa.U, (0, 1, 0), an, al, col, alfa, TIRAS, voltea=t, w=(-0.03, 0.05))
            else:                                            # ventana ancha: media calca en cada extremo, donde escurre de verdad
                for e, c in ((0, h.u0 - 0.08), (1, h.u1 + 0.08)):
                    m = 0.55 * r.uniform(0.85, 1.15)
                    P.pon(nom, pa.p(c + (m / 2 if e == 0 else -m / 2), top - al / 2), pa.U, (0, 1, 0), m, al, col, alfa, TIRAS, voltea=t, w=(-0.03, 0.05),
                          recorte=(0.0, 0.5) if (e == 0) != t else (0.5, 1.0), funde=(0, 0.12) if e == 0 else (0.12, 0))
        if h.tipo == 'balcon' and h.v0 < lim and r.random() < (0.45 + 0.4 * v) * k:
            for lado in (h.u0 - 0.18, h.u1 + 0.18):
                if 0.2 < lado < W - 0.2 and r.random() < 0.6:
                    al = r.uniform(0.55, 1.0)
                    P.pon('churrete_bajante', pa.p(lado, h.v0 - 0.20 - al / 2), pa.U, (0, 1, 0), 0.42 * r.uniform(0.8, 1.2), al, tinte(r, (0.85, 0.84, 0.82)), r.uniform(0.35, 0.7), TIRAS,
                          voltea=r.random() < 0.5)
        # ---- 3. óxido de rejas y barandas: un hilo bajo cada empotre, no en todas
        rj = h.d.get('reja', 'ninguna')
        if h.tipo == 'ventana' and rj not in ('ninguna', None, 'dentro') and h.v0 < s0 + 4.6 and r.random() < (0.35 + 0.35 * v) * k:
            for u in (h.u0 - 0.06, h.u1 + 0.06):
                if r.random() < 0.65:
                    al = r.uniform(0.28, 0.62)
                    P.pon(r.choice(('oxido_b', 'oxido_c')), pa.p(u, h.v0 + r.choice((0.10, 0.04)) - al / 2), pa.U, (0, 1, 0), 0.10 * r.uniform(0.8, 1.2), al, tinte(r), r.uniform(0.45, 0.9),
                          HIERRO, voltea=r.random() < 0.5, w=(-0.03, 0.05))
        if h.tipo == 'balcon' and h.v0 < lim and r.random() < (0.30 + 0.3 * v) * k:
            u = r.choice((h.u0 - 0.24, h.u1 + 0.24))
            al = r.uniform(0.35, 0.7)
            P.pon('oxido_a', pa.p(u, h.v0 - 0.16 - al / 2), pa.U, (0, 1, 0), 0.26, al, tinte(r), r.uniform(0.6, 0.95), HIERRO, w=(-0.03, 0.05))
    # ---- 4. humedad que sube, sales y cal comida (025, 030, 041, 047)
    hum = 0.42 * v + 0.42 * pa.sombra + 0.34 * r.random() - 0.10
    if cal and hum * k > 0.40 and W > 0.8:
        L = min(W, r.uniform(1.8, 5.5) * (0.7 + hum))
        u0 = r.choice((0.0, W - L, r.uniform(0, W - L)))
        clases += 1
        if v > 0.5 and r.random() < 0.5 or r.random() < 0.12:
            corrida(P, pa, ('pie_comido',), u0, u0 + L, pa.pie, 0.55 * r.uniform(0.75, 1.15), r, MANCHAS, tinte(r, (1.0, 0.97, 0.93)), r.uniform(0.70, 0.95), funde=0.5, escala=r.uniform(0.88, 1.12), admite=CAL, entera=W)
        else:
            corrida(P, pa, ('humedad_a', 'humedad_b'), u0, u0 + L, pa.pie, 1.2 * r.uniform(0.60, 0.90) * (0.8 + 0.4 * v), r, TIRAS, tinte(r, (1.0, 0.98, 0.95)), r.uniform(0.35, 0.65) + 0.25 * v, funde=0.6,
                    escala=r.uniform(0.88, 1.12), admite=CAL, entera=W)
    # salpicadura y verdín donde pisa la calle
    if pa.sombra > 0.42 and r.random() < (0.12 + 0.50 * pa.sombra) * k and W > 0.8:
        L = min(W, r.uniform(1.2, 3.8))
        u0 = r.choice((0.0, W - L, r.uniform(0, W - L)))
        corrida(P, pa, ('verdin_muro',), u0, u0 + L, f.suelo_en, 0.8 * r.uniform(0.35, 0.80), r, TIRAS, tinte(r, (1.0, 1.0, 0.95)), r.uniform(0.40, 0.85), funde=0.6, escala=r.uniform(0.9, 1.15), entera=W)
    # ---- 5. bajantes, aires, contadores, gárgolas
    for e in f.extras:
        if e.v > lim:
            continue
        s0 = f.suelo_en(e.u)
        if e.tipo == 'bajante' and r.random() < 0.6 * k:
            al = r.uniform(0.7, 1.3)
            P.pon('churrete_bajante', pa.p(e.u + r.uniform(-0.08, 0.08), s0 + r.uniform(0.9, 2.0)), pa.U, (0, 1, 0), 0.5, al, tinte(r, (0.85, 0.85, 0.82)), r.uniform(0.35, 0.7), TIRAS, voltea=r.random() < 0.5,
                  funde_v=(0, 0.35))
            P.pon('verdin_muro', pa.p(e.u, s0 + 0.22), pa.U + np.array((0, pa.pendiente(f.suelo_en, e.u - 0.4, e.u + 0.4), 0)), (0, 1, 0), 0.95, 0.44, tinte(r), r.uniform(0.6, 0.95), TIRAS, N=pa.N,
                  recorte=(0.2, 0.8), funde=(0.3, 0.3))
        elif e.tipo == 'aire':
            al = min(r.uniform(0.7, 1.1), e.v - s0 - 0.4)
            if al > 0.3:
                P.pon('aire_chorro', pa.p(e.u + r.uniform(-0.15, 0.15), e.v - 0.30 - al / 2), pa.U, (0, 1, 0), 0.8, al, tinte(r), r.uniform(0.55, 0.9), TIRAS, voltea=r.random() < 0.5)
        elif e.tipo == 'gargola' and e.v - s0 > 1.0:
            al = min(2.1 * r.uniform(0.7, 1.0), e.v - s0 - 0.1)
            P.pon('churrete_gargola', pa.p(e.u, e.v - 0.05 - al / 2), pa.U, (0, 1, 0), 0.62, al, tinte(r), r.uniform(0.6, 0.95), TIRAS, voltea=r.random() < 0.5)
        elif e.tipo in ('contador', 'agua', 'caja') and r.random() < 0.55 * k:
            q = pa.p(e.u + r.uniform(-0.05, 0.05), e.v - 0.02)                 # la mano de cemento con que se recibió el armario
            if r.random() < 0.5:
                if P.libre('remiendo_b', q, 9):
                    P.pon('remiendo_b', q, pa.U, (0, 1, 0), 0.8 * r.uniform(0.8, 1.05), 0.8 * r.uniform(1.0, 1.2), tinte(r), r.uniform(0.75, 1.0), PARCHES, voltea=r.random() < 0.5, gira=r.random() < 0.5)
            else:
                P.pon('oxido_b', pa.p(e.u + r.choice((-0.10, 0.10)), e.v - 0.32 - 0.2), pa.U, (0, 1, 0), 0.10, 0.4, tinte(r), 0.7, HIERRO, w=(-0.03, 0.05))
        elif e.tipo == 'farol' and r.random() < 0.6 * k:
            P.pon('oxido_c', pa.p(e.u, e.v - 0.30), pa.U, (0, 1, 0), 0.10, 0.45, tinte(r), 0.75, HIERRO, w=(-0.03, 0.05))
    # ---- 6. desconchones: encima del zócalo, en las esquinas y junto a las puertas; los grandes, solo en casas viejas
    puertas = [h for h in f.huecos if h.tipo in ('puerta', 'garaje', 'escaparate', 'arco')]
    if cal:
        n = (r.randrange(1, 4) if v > 0.55 else int(r.random() < 0.16 + 0.5 * v)) * (k > 0)
        for _ in range(min(n, 1 + int(W / 2.5))):
            nom = r.choice(('desconchon_a', 'desconchon_b', 'desconchon_c', 'desconchon_c')) if v > 0.45 else r.choice(('desconchon_c', 'desconchon_c', 'desconchon_b'))
            A = C.TAM[nom][0] * r.uniform(0.8, 1.2)
            z = r.random()
            if z < 0.55:
                u = r.uniform(A / 2, max(A / 2, W - A / 2))
                vv = pa.pie(u) + A * r.uniform(0.28, 0.62)
            elif z < 0.8:
                u = r.choice((A * 0.35, W - A * 0.35))
                vv = pa.pie(u) + r.uniform(0.2, 1.4)
            elif puertas:
                h = r.choice(puertas)
                u = r.choice((h.u0 - A * 0.42, h.u1 + A * 0.42))
                vv = r.uniform(max(h.v0, pa.pie(min(max(u, 0), W))) + 0.2, h.v1)
            else:
                u, vv = r.uniform(0.3, max(0.3, W - 0.3)), f.tope_en(W / 2) - r.uniform(0.6, 1.1)
            if vv > lim or not 0 < u < W:
                continue
            q = pa.p(u, vv)
            if P.libre(nom, q, 13):
                P.pon(nom, q, pa.U, (0, 1, 0), A, A * r.uniform(0.9, 1.1), tinte(r, r.choice([(1, 0.96, 0.9), (0.92, 0.92, 0.92), (1, 0.9, 0.78)])), 1.0, MANCHAS, voltea=r.random() < 0.5, gira=r.random() < 0.5,
                      admite=CAL, cubre=0.3)
        if not pa.zoc and v > 0.5 and r.random() < 0.5 * k and W > 1.6:       # sin zócalo: el pie perdido, con la piedra a la vista
            u = r.uniform(0.6, W - 0.6)
            q = pa.p(u, f.suelo_en(u) + 0.46)
            if P.libre('desconchon_bajo', q, 15):
                P.pon('desconchon_bajo', q, pa.U + np.array((0, pa.pendiente(f.suelo_en, u - 0.5, u + 0.5), 0)), (0, 1, 0), r.uniform(0.9, 1.2), 0.95, tinte(r), 1.0, MANCHAS, N=pa.N, voltea=r.random() < 0.5)
    # ---- 7. remiendos de cemento, brochazos de otra cal y repinte del zócalo (032, 039)
    if r.random() < (0.16 + 0.35 * v) * k and W > 1.2:
        nom = r.choice(('remiendo_a', 'remiendo_b', 'remiendo_b'))
        A = C.TAM[nom][0] * r.uniform(0.75, 1.1)
        if puertas and r.random() < 0.6:
            h = r.choice(puertas)
            u, vv = r.choice((h.u0 - A * 0.30, h.u1 + A * 0.30)), h.v0 + r.uniform(0.2, 1.7)
        else:
            u = r.choice((A * 0.3, W - A * 0.3, r.uniform(0, W)))
            vv = f.suelo_en(min(max(u, 0), W)) + r.uniform(0.3, 1.6)
        u = min(max(u, 0.05), W - 0.05)
        q = pa.p(u, vv)
        if P.libre(nom, q, 12):
            P.pon(nom, q, pa.U, (0, 1, 0), A, A * r.uniform(0.85, 1.2), tinte(r, r.choice([(1, 1, 1), (1, 0.95, 0.86), (0.9, 0.92, 0.95)])), 1.0, PARCHES, voltea=r.random() < 0.5, gira=r.random() < 0.5, cubre=0.3)
    if cal and min(pa.tin[:3]) < 0.97 and r.random() < (0.20 + 0.30 * v) * k and W > 1.5:
        u, A = r.uniform(0.4, W - 0.4), r.uniform(0.8, 1.2)
        vv = pa.pie(u) + r.uniform(0.35, 1.6)
        q = pa.p(u, vv)
        if P.libre('remiendo_cal', q, 9):
            P.pon('remiendo_cal', q, pa.U, (0, 1, 0), A, A * r.uniform(0.9, 1.1), tinte(r, (1, 0.99, 0.97), 0.03), r.uniform(0.6, 0.9), MANCHAS, voltea=r.random() < 0.5, gira=r.random() < 0.5, admite=CAL)
    if pa.zoc and pa.zoc[0] in ('alb_zocalo', 'alb_cal') and r.random() < 0.30 * k and W > 1.5:
        u, A = r.uniform(0.4, W - 0.4), r.uniform(0.6, 0.95)                    # zócalo repintado a trozos, en su color pero más vivo
        base = b.hexa('#e3e0d8')[:3]
        med = (0.262, 0.260, 0.251) if pa.zoc[0] == 'alb_zocalo' else (0.73, 0.72, 0.69)
        g = r.uniform(1.15, 1.5)
        q = pa.p(u, f.suelo_en(u) + A * 0.42)
        if P.libre('remiendo_cal', q, 6):
            P.pon('remiendo_cal', q, pa.U, (0, 1, 0), A * 1.2, A, tuple(min(1, t * m * g / e) for t, m, e in zip(pa.zoc[1], med, base)), r.uniform(0.7, 0.95), PARCHES, voltea=r.random() < 0.5,
                  gira=r.random() < 0.5, admite={pa.zoc[0]}, cubre=0.25)
    # ---- 8. grietas: de la esquina de un hueco, en la medianera y cuarteado en la cal vieja
    if cal and r.random() < (0.16 + 0.35 * v) * k:
        hs = [h for h in f.huecos if h.v0 < lim]
        z = r.random()
        if hs and z < 0.6:
            h = r.choice(hs)
            A = 1.1 * r.uniform(0.7, 1.1)
            der, bajo = r.random() < 0.5, h.tipo in ('ventana', 'ventanuco') and r.random() < 0.45
            u, vv = (h.u1 if der else h.u0) + (1 if der else -1) * A * 0.47, h.v0 - A * 0.44 if bajo else h.v1 + A * 0.44
            q = pa.p(u, vv)
            if P.libre('grieta_a', q, 7):
                P.pon('grieta_a', q, pa.U, (0, 1, 0), A, A, tinte(r), r.uniform(0.6, 0.95), MANCHAS, voltea=(not der) if bajo else der, gira=not bajo, admite=CAL)
        elif z < 0.85:
            u = r.choice((0.12, W - 0.12))
            vv = pa.pie(u) + r.uniform(1.1, 2.4)
            q = pa.p(u, vv)
            if vv + 1.0 < f.tope_en(u) and P.libre('grieta_v', q, 9):
                P.pon('grieta_v', q, pa.U, (0, 1, 0), 0.6, 2.1 * r.uniform(0.8, 1.1), tinte(r), r.uniform(0.6, 0.95), MANCHAS, voltea=r.random() < 0.5, gira=r.random() < 0.5, admite=CAL, cubre=0.3)
        else:
            u = r.uniform(0.3, max(0.31, W - 0.3))
            q = pa.p(u, pa.pie(u) + r.uniform(0.5, 2.2))
            if P.libre('grieta_mapa', q, 10):
                P.pon('grieta_mapa', q, pa.U, (0, 1, 0), 0.95, 0.95, tinte(r), r.uniform(0.5, 0.85), MANCHAS, voltea=r.random() < 0.5, gira=r.random() < 0.5, admite=CAL)
    # ---- 9. tacos y la huella de un cable quitado
    if cal and W > 1.6 and r.random() < 0.28 * k:
        u = r.uniform(0.4, W - 0.4)
        q = pa.p(u, f.suelo_en(u) + r.uniform(1.3, 2.6))
        P.pon('tacos', q, pa.U, (0, 1, 0), 0.40, 0.20, (1, 1, 1), 0.95, HIERRO, voltea=r.random() < 0.5, admite=CAL, cubre=0.8, w=(-0.03, 0.04))
    if cal and W > 2.6 and r.random() < 0.10 * k:
        L = r.uniform(1.2, min(3.6, W - 0.4))
        u0 = r.uniform(0.2, W - 0.2 - L)
        y = f.suelo_en(u0) + r.uniform(2.3, 3.0)
        corrida(P, pa, ('cable_marca',), u0, u0 + L, lambda u: y, 0.15, r, HIERRO, tinte(r), 0.8, funde=0.2, admite=CAL)
    # ---- 10. en el suelo, a lo largo de la pared
    P.de = 'al pie'
    al_pie(P, pa, r)


def al_pie(P, pa, r):
    """Tierra, hojas, cal caída y mala hierba en la junta de la pared con la calle."""
    f, W, k = pa.f, pa.W, DENSIDAD
    if W < 0.9:
        return
    puertas = [h for h in f.huecos if h.tipo in ('puerta', 'garaje', 'arco', 'escaparate') and h.v0 - f.suelo_en(h.uc) < 0.6]

    def suelta(nombres, L0, L1, al, color, alfa, capa=TIRAS, escala=1.0, sep=0.0, esquiva=False):
        L = min(W, r.uniform(L0, L1))
        u0 = r.choice((0.0, W - L, r.uniform(0, W - L)))
        if esquiva and any(h.u0 < u0 + L and h.u1 > u0 for h in puertas):
            return
        an, u, i = C.TAM[nombres[0]][0] * escala, u0, 0
        fase = r.random()
        while u < u0 + L - 0.02:
            e = min(u0 + L, u + an * (1 - fase))
            if e - u < 0.18:
                u, fase = e, 0.0
                continue
            m = pa.pendiente(f.suelo_en, u, e)
            U = pa.U + np.array((0, m, 0))
            q = f.arista.punto(W - (u + e) / 2, al / 2 + sep + 0.03)
            y = P.R.suelo(q[0], q[1], f.suelo_en((u + e) / 2), 0.35)
            if y:
                V = -pa.N
                V = V - np.array((0, 1, 0)) * float(V @ y[2]) / y[2][1]                    # tumbada sobre el suelo
                fu, nom = (0 if u < 0.03 or i else min(0.5, L * 0.4), 0 if e > W - 0.03 or e < u0 + L - 0.02 else min(0.5, L * 0.4)), r.choice(nombres)
                x = P.manta(nom, (q[0], y[0], q[1]), pa.U, -pa.N, e - u, al, color, alfa, capa, y[0], funde=fu, recorte=(fase, fase + (e - u) / an))
                if x is None:
                    P.pon(nom, (q[0], y[0], q[1]), U, V, e - u, al, color, alfa, capa, N=(0, 1, 0), funde=fu,
                          recorte=(fase, fase + (e - u) / an), w=(-0.09, 0.09), coseno=0.80, admite=b.SUELOS, cubre=0.35, alza=0.007, llano=0.006)
            u, fase, i = e, 0.0, i + 1

    if r.random() < 0.55 * k:
        suelta(('tierra_rincon', 'tierra_rincon_b'), 1.2, 4.5, 0.40 * r.uniform(0.6, 1.0), tinte(r, (0.95, 0.90, 0.84)), r.uniform(0.5, 0.95), escala=r.uniform(0.9, 1.15))
    if pa.mat in CAL and not pa.zoc and r.random() < 0.5 * k or r.random() < 0.12 * k:
        suelta(('cal_borde', 'cal_borde_b'), 1.4, 4.0, 0.5 * r.uniform(0.7, 1.0), tinte(r, (1, 0.98, 0.95)), r.uniform(0.45, 0.85))
    if r.random() < (0.22 + 0.45 * pa.vieja * (1 - 0.5 * pa.sombra)) * k:
        suelta(('hierba_pie', 'hierba_pie_b'), 1.0, 3.6, 0.20 * r.uniform(0.9, 1.25), tinte(r, r.choice([(1, 1, 1), (1, 0.92, 0.72), (0.95, 0.95, 0.85)])), 1.0, MANCHAS, esquiva=True)
    if r.random() < 0.13 * k:
        suelta(('hojas_rincon',), 1.0, 2.2, 0.50 * r.uniform(0.8, 1.0), tinte(r, (1, 0.93, 0.82)), 0.95, MANCHAS, esquiva=True)
    if pa.sombra > 0.5 and r.random() < 0.35 * k:
        u = r.uniform(0.3, max(0.31, W - 0.3))
        en_suelo(P, f.arista.punto(W - u, r.uniform(0.25, 0.5)), 'musgo_junta', r, 0.5, alfa=0.95, y=f.suelo_en(u))
    for h in puertas:                                                              # la gente fuma y come pipas a la puerta
        if r.random() < 0.20 * k:
            q = f.arista.punto(W - h.uc + r.uniform(-1.1, 1.1), r.uniform(0.35, 1.1))
            en_suelo(P, q, r.choice(('colillas', 'colillas', 'chicles')), r, 0.45, y=f.suelo_en(h.uc), sep=2.5)


def en_suelo(P, q, nombre, r, an=None, al=None, color=None, alfa=1.0, y=None, sep=0.0, capa=MANCHAS, giro=None, admite=b.SUELOS, cubre=0.7, alza=ALZA):
    """Calca suelta en el suelo, girada al azar y tumbada con la pendiente."""
    s = P.R.suelo(q[0], q[1], y, 0.5)
    if not s or s[1] not in admite:
        return 0
    if sep and not P.libre(nombre, (q[0], s[0], q[1]), sep):
        return 0
    A, H = C.TAM[nombre]
    e = (an or A) / A if al is None else 1
    A, H = (an or A), (al or H * e)
    g = r.uniform(0, 2 * math.pi) if giro is None else giro
    n = np.asarray(s[2], float)
    U = np.array((math.cos(g), 0, -math.sin(g)))
    U -= n * float(U @ n)
    U /= np.linalg.norm(U)
    V = np.cross(n, U)
    color = color or tinte(r)
    t = P.manta(nombre, (q[0], s[0], q[1]), U, V, A, H, color, alfa, capa, s[0], admite=admite, sobra=max(alza, 0.0065))
    return t if t is not None else P.pon(nombre, (q[0], s[0], q[1]), U, V, A, H, color, alfa, capa, w=(-0.045, 0.06), coseno=0.90, admite=admite, cubre=cubre, alza=max(alza, 0.0065), llano=0.0055)


# ------------------------------------------------------------------------------------------------ tapias y contenciones
class _Lado:
    """Una cara de una tapia, con lo justo para `corrida`: marco, normal y largo."""

    def __init__(s, a, c, n):
        s.L = math.dist(a, c)
        s.a, s.U, s.N = a, np.array(((c[0] - a[0]) / s.L, 0, (c[1] - a[1]) / s.L)), np.array((n[0], 0, n[1]))

    def p(s, u, v, w=0.0):
        return (s.a[0] + s.U[0] * u + s.N[0] * w, v, s.a[1] + s.U[2] * u + s.N[2] * w)

    def pendiente(s, g, u0, u1):
        return (g(u1) - g(u0)) / max(1e-6, u1 - u0)


def tapias(P, S, wear):
    """S.muros: churretes de la albardilla, humedad y verdín al pie; y su desgaste, que terreno.py no lleva."""
    k = DENSIDAD
    x0, z0, x1, z1 = -106, -136, 106, 136
    for m in S.muros:
        E, r = [tuple(map(float, p[:2])) for p in m['eje']], b.azar('tapia', m['id'])
        n = len(E)
        if n < 2:
            continue
        for lado, d, pies in ((1, m['d1'], m['yb']), (-1, m['d0'], m['ya'])):
            for i in range(n - 1):
                a, c = E[i], E[i + 1]
                L = math.dist(a, c)
                if L < 0.7:
                    continue
                dentro = x0 < a[0] < x1 and z0 < a[1] < z1
                t = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
                q = (t[1], -t[0])                              # hacia la izquierda del eje en el mapa, como base.desplaza
                for h, (dd, sg) in enumerate(((max(m['d0'], m['d1']), 1), (min(m['d0'], m['d1']), -1))):
                    if (h == 0) != (lado == 1):
                        continue
                    nn = (q[0] * sg, q[1] * sg)
                    A = (a[0] + q[0] * dd, a[1] + q[1] * dd)
                    D = (c[0] + q[0] * dd, c[1] + q[1] * dd)
                    if sg > 0:                                 # de izquierda a derecha, visto desde fuera
                        A, D, i0, i1 = D, A, i + 1, i
                    else:
                        i0, i1 = i, i + 1
                    pa = _Lado(A, D, nn)
                    y0, y1 = pies[i0], pies[i1]
                    s0, s1 = P.R.suelo(A[0] + nn[0] * 0.25, A[1] + nn[1] * 0.25, None), P.R.suelo(D[0] + nn[0] * 0.25, D[1] + nn[1] * 0.25, None)
                    y0, y1 = s0[0] if s0 and s0[0] < m['top'][i0] - 0.2 else y0, s1[0] if s1 and s1[0] < m['top'][i1] - 0.2 else y1
                    t0, t1 = m['top'][i0] - 0.07, m['top'][i1] - 0.07
                    alto = min(t0 - y0, t1 - y1)
                    if alto < 0.35:
                        continue
                    pie, cima = (lambda u, y0=y0, y1=y1, L=L: y0 + (y1 - y0) * u / L), (lambda u, y0=t0, y1=t1, L=L: y0 + (y1 - y0) * u / L)
                    umb = max(0.0, -nn[1])
                    p0 = pa.p(0, y0)
                    X = dict(U=(float(pa.U[0]), float(pa.U[2])), W=nn, s=r.randrange(1 << 20))
                    wear.append(dict(X, t='splash', p0=p0, len=L, h=(0.12, 0.55), k=r.uniform(0.6, 0.9)))
                    if r.random() < 0.45 + 0.4 * umb:
                        wear.append(dict(X, t='damp', p0=p0, len=L, h=(0.3, min(1.3, alto * 0.7)), k=r.uniform(0.5, 0.95)))
                    for _ in range(int(L * 0.5 + r.random())):
                        u = r.uniform(0.1, L - 0.1)
                        wear.append(dict(X, t='drip', p=pa.p(u, cima(u) - 0.06), w=r.uniform(0.2, 0.8), L=min(alto, r.uniform(0.4, 1.4)), k=r.uniform(0.3, 0.7), s=r.randrange(1 << 20)))
                    if not dentro or k <= 0:
                        continue
                    k = DENSIDAD * min(L, 5.0)                 # lo de abajo va por metro de tapia
                    if alto > 0.7 and r.random() < 0.060 * k:
                        l = min(L, r.uniform(1.2, 3.5))
                        u0 = r.uniform(0, L - l)
                        corrida(P, pa, ('churrete_alero_a', 'churrete_alero_b'), u0, u0 + l, cima, min(alto * 0.8, r.uniform(0.6, 1.1)), r, TIRAS, tinte(r, (0.80, 0.79, 0.76)), r.uniform(0.45, 0.8), abajo=False, funde=0.5,
                                escala=r.uniform(0.7, 1.0))
                    if alto > 0.8 and r.random() < (0.030 + 0.05 * umb) * k:
                        l = min(L, r.uniform(1.5, 4))
                        u0 = r.uniform(0, L - l)
                        corrida(P, pa, r.choice((('pie_comido',), ('humedad_a', 'humedad_b'))), u0, u0 + l, pie, min(alto * 0.7, r.uniform(0.5, 0.9)), r, MANCHAS, tinte(r), r.uniform(0.6, 0.9), funde=0.5, admite=CAL)
                    if r.random() < (0.012 + 0.07 * umb) * k:
                        l = min(L, r.uniform(1.0, 3))
                        u0 = r.uniform(0, L - l)
                        corrida(P, pa, ('verdin_muro',), u0, u0 + l, pie, min(alto * 0.6, r.uniform(0.3, 0.6)), r, TIRAS, tinte(r), r.uniform(0.5, 0.9), funde=0.5)
                    if alto > 1.0 and r.random() < 0.022 * k:
                        nom = r.choice(('desconchon_b', 'desconchon_c', 'grieta_a', 'desconchon_a'))
                        u, e = r.uniform(0.3, L - 0.3), C.TAM[nom][0] * r.uniform(0.8, 1.15)
                        p = pa.p(u, pie(u) + r.uniform(0.3, max(0.31, alto - 0.4)))
                        if P.libre(nom, p, 12):
                            P.pon(nom, p, pa.U, (0, 1, 0), e, e, tinte(r), 1.0, MANCHAS, voltea=r.random() < 0.5, gira=r.random() < 0.5, admite=CAL)


# ------------------------------------------------------------------------------------------------ suelos
def suelos(P, ctx, r):
    """Lo que se ve al mirar abajo: tapas, remiendos, aceite, papeles."""
    D, S, k = ctx.datos, getattr(ctx, 'terreno', None), DENSIDAD
    # ---- tapas de registro: la de fundición dibujada tapa el relieve provisional de terreno.py, que se quita
    B = P.B
    fuera = []
    for q in getattr(S, 'tapas', ()):
        o = q['p']
        if q['tipo'] != 'redonda':
            continue
        nom = 'tapa_saneamiento' if q.get('dibujo') == 'aros' else 'tapa_agua'
        A = 2 * q['radio'] * C.TAM[nom][0] / 0.60                                  # el hierro mide 0,60 dentro de la calca
        t = en_suelo(P, (o[0], o[2]), nom, r, min(0.80, max(0.60, A)), y=o[1], capa=TAPAS, color=tinte(r, (1, 0.97, 0.94), 0.06), alfa=1.0, cubre=0.85, alza=0.012)
        if t:
            fuera.append((o, q['radio'] + 0.05))
            if r.random() < 0.55 * k:
                en_suelo(P, (o[0], o[2]), 'aro_mortero', r, 0.96 * r.uniform(1.0, 1.15), y=o[1], capa=PARCHES, alfa=r.uniform(0.6, 1.0), alza=0.010)
    quita(B, 'steel', fuera)
    # ---- bajo los coches y donde aparcan
    for p in ctx.props:
        i = p.get('id') or ''
        if not i.startswith(('car_', 'van_', 'scooter_')) or 'wreck' in i:
            continue
        x, y, z = p['pos']
        s, c = math.sin(p['yaw']), math.cos(p['yaw'])
        for _ in range(1 if i.startswith('scooter') else 2):
            d, l = r.uniform(0.6, 1.5) * r.choice((1, 1, -1)), r.uniform(-0.4, 0.4)
            en_suelo(P, (x + s * d + c * l, z + c * d - s * l), r.choice(('aceite_a', 'aceite_b')), r, y=y, alfa=r.uniform(0.6, 0.95), sep=0.5)
    # ---- por zonas
    F = dict(alb_adoquin_rojo=dict(parche_suelo=0.012, papeles=0.014, colillas=0.026, chicles=0.012, aceite_a=0.009, aceite_b=0.011, musgo_junta=0.012, cal_gotas=0.005, hojas_a=0.004),
             alb_adoquin_gris=dict(parche_suelo=0.01, papeles=0.02, colillas=0.05, chicles=0.05), alb_losa=dict(papeles=0.02, colillas=0.06, chicles=0.05, aceite_b=0.004),
             asphalt=dict(aceite_a=0.012, aceite_b=0.012, papeles=0.006, colillas=0.006), alb_hormigon=dict(aceite_a=0.012, papeles=0.01, colillas=0.015, cal_gotas=0.012, parche_suelo=0.006, chicles=0.01),
             alb_cemento=dict(verdin_suelo=0.010, cal_gotas=0.010, hojas_a=0.006), alb_canto=dict(papeles=0.02, colillas=0.03))
    SEP = dict(parche_suelo=9, papeles=8, colillas=5, chicles=2.5, aceite_a=4, aceite_b=4, musgo_junta=3, cal_gotas=7, hojas_a=9, verdin_suelo=6)
    x0, z0, x1, z1 = D.ZONA
    for z in sorted(D.zonas_suelo(), key=lambda z: z.id):
        q = F.get(z.material)
        if not q:
            continue
        A = np.array(z.anillos[0], float)
        lo, hi = np.maximum(A.min(0), (x0 - 6, z0 - 6)), np.minimum(A.max(0), (x1 + 6, z1 + 6))
        if (hi <= lo).any():
            continue
        caja = float(np.prod(hi - lo))
        rr = b.azar('suelo sucio', z.id)
        for nom, dens in q.items():
            if z.tipo == 'patio' and nom not in ('verdin_suelo', 'cal_gotas', 'hojas_a'):
                continue
            n = dens * k * caja
            n = int(n) + (rr.random() < n % 1)
            X = np.array([(rr.uniform(lo[0], hi[0]), rr.uniform(lo[1], hi[1])) for _ in range(n)]).reshape(-1, 2)
            if not len(X):
                continue
            for x, zz in X[b.dentro_anillos(z.anillos, X[:, 0], X[:, 1])].tolist():
                a = C.TAM[nom][0] * rr.uniform(0.8, 1.15)
                col = {'parche_suelo': (0.95, 0.93, 0.90), 'hojas_a': (1, 0.94, 0.84)}.get(nom, (1, 1, 1))
                en_suelo(P, (x, zz), nom, rr, a, y=float(D.altura_zona(z.id, x, zz)), color=tinte(rr, col), alfa=rr.uniform(0.45, 0.85) if nom.startswith(('aceite', 'verdin')) else rr.uniform(0.35, 0.65) if nom == 'cal_gotas' else 1.0, sep=SEP[nom],
                         capa=PARCHES if nom == 'parche_suelo' else MANCHAS)


def saca(q, fuera):
    """Quita del cubo `q` los polígonos marcados y los devuelve como [(puntos, uv, color, suave, normales o None, isla)]."""
    v = np.array(q.verts, float).reshape(-1, 3)
    polis, uv, col, su, nr, isl, i, sale = [], [], [], [], [], [], 0, []
    for j, p in enumerate(q.polys):
        e = i + len(p)
        if fuera[j]:
            sale.append((v[list(p)].tolist(), q.uv[2 * i:2 * e], q.col[4 * i:4 * e], q.smooth[j], q.nrm[3 * i:3 * e] if q.nrm is not None else None, q.isl[j] if q.isl is not None else 0))
        else:
            polis.append(p)
            uv += q.uv[2 * i:2 * e]
            col += q.col[4 * i:4 * e]
            su.append(q.smooth[j])
            if q.nrm is not None:
                nr += q.nrm[3 * i:3 * e]
            if q.isl is not None:
                isl.append(q.isl[j])
        i = e
    usa = np.zeros(len(v), bool)
    for p in polis:
        usa[list(p)] = True
    re = np.cumsum(usa) - 1
    q.verts = v[usa].ravel().tolist()
    q.polys = [tuple(int(re[a]) for a in p) for p in polis]
    q.uv, q.col, q.smooth, q.npoly = uv, col, su, len(polis)
    if q.nrm is not None:
        q.nrm = nr
    if q.isl is not None:
        q.isl = isl
    return sale


def repasa(B):
    """Blender tira al validar las caras repetidas, de dos puntos o con un vértice dos veces, y en las mallas con normales propias eso para la compilación
    («Number of custom normals is not number of loops»). Se quitan aquí y se dice de quién son."""
    for (m, modo, celda), q in B.buckets.items():
        if q.nrm is None or not q.npoly:
            continue
        vistas, mal = set(), []
        for p in q.polys:
            k = frozenset(p)
            mal.append(len(k) < max(3, len(p)) or k in vistas)
            vistas.add(k)
        if any(mal):
            s = saca(q, mal)
            B.tri_count -= sum(len(p[0]) - 2 for p in s)
            print(f'[suciedad] AVISO: {len(s)} caras repetidas o degeneradas en {m}.{modo}, quitadas; la primera, en', np.round(np.mean(s[0][0], 0), 2).tolist())


def quita(B, mat, donde):
    """Borra de los cubos de `mat` las caras metidas en alguno de los discos (centro, radio)."""
    if not donde:
        return
    O, R = np.array([o for o, _ in donde], float), np.array([q for _, q in donde], float)
    n = 0
    for (m, _, _), q in B.buckets.items():
        if m != mat or not q.npoly:
            continue
        v = np.array(q.verts, float).reshape(-1, 3)
        dentro = np.zeros(len(v), bool)
        for o, rad in zip(O, R):
            dentro |= (np.hypot(v[:, 0] - o[0], v[:, 2] - o[2]) < rad) & (np.abs(v[:, 1] - o[1]) < 0.12)
        if dentro.any():
            n += sum(len(p[0]) - 2 for p in saca(q, [all(dentro[a] for a in p) for p in q.polys]))
    B.tri_count -= n
    print(f'[suciedad] {n} triángulos de {mat} sustituidos por calca')


# ------------------------------------------------------------------------------------------------ materiales
# Materiales de la colección general que en este mapa solo visten unas pocas caras: cada uno son 48 MB de texturas a 2048 y su propia malla. Se pasan
# al de Albanchez que más se le parece, con el color corregido para que se vea igual de claro. (destino, escala de UV, corregir color)
# Los de suelo van a materiales de suelo y los de pared a pared: de eso depende por dónde se puede andar.
CAMBIA = {'metal_paint': ('alb_chapa', 1.0, False),            # salía casi negro: el tinte de quien dibuja es la pintura tal cual
          'plaster': ('alb_cal', 1.0, True), 'brick': ('alb_ladrillo', 1.0, True), 'curb': ('alb_hormigon', 1.0, True), 'terrace': ('alb_ladrillo', 1.0, True),
          'stone_smooth': ('alb_cal_vieja', 1.0, True), 'wood': ('alb_madera', 1.0, True),
          'concrete': ('alb_zocalo', 1.0, True),                   # el hormigón general llevaba los agujeros del encofrado y tiraba a verde
          'shutter_metal': ('louver', 0.6, True)}


def materiales(B):
    """Cambios de material sin tocar a quien dibuja: CAMBIA, y la gunita del gran muro, hecha con cal teñida de pardo → alb_gunita. Si algún día los
    demás módulos los piden ya por su nombre, esto no encuentra nada y no hace nada. Devuelve [(material nuevo, punto, normal)] para ir a mirarlos."""
    with open(os.path.join(os.path.dirname(C.__file__), '..', '..', 'public', 'assets', 'env', 'textures', 'materials.json')) as h:
        M = json.load(h)
    M = M.get('materials', M)
    n, donde = Counter(), []
    for clave in [k for k in B.buckets if k[0] in CAMBIA]:
        nuevo, esc, corrige = CAMBIA[clave[0]]
        if nuevo not in M:                                         # sin publicar todavía
            continue
        q = B.buckets.pop(clave)
        d = B.bucket(nuevo, *clave[1:])
        k = np.array(M[clave[0]]['avg']) / np.array(M[nuevo]['avg']) if corrige else np.ones(3)
        for pts, uv, col, su, nr, isl in saca(q, [True] * q.npoly):
            K = np.array(col).reshape(-1, 4)
            K[:, :3] = np.minimum(K[:, :3] * k, 1.0)
            _mete(d, pts, [a * esc for a in uv], K.ravel().tolist(), su, nr, isl)
            n[clave[0]] += 1
            p = np.array(pts)
            g = np.cross(p[1] - p[0], p[2] - p[0])
            if np.linalg.norm(g) > 0.15:
                donde.append((f'{clave[0]}→{nuevo}', p.mean(0).round(2).tolist(), (g / np.linalg.norm(g)).round(2).tolist()))
    g, caja = 0, []
    for clave in [k for k in B.buckets if k[0] == 'alb_cal' and k[1] == 'lm']:
        q = B.buckets[clave]
        if q.nrm is None or not q.npoly:
            continue
        i, fuera = 0, []
        for p in q.polys:                                          # malla fina, de triángulos, con normales propias y parda: solo el gran muro
            k = np.array(q.col[4 * i:4 * (i + len(p))]).reshape(-1, 4)
            x, z = q.verts[3 * p[0]], q.verts[3 * p[0] + 2]
            fuera.append(len(p) == 3 and MURO[0] < x < MURO[2] and MURO[1] < z < MURO[3] and bool((k[:, 0] > 1.35 * k[:, 2]).all()) and k[:, 2].max() < 0.55)
            i += len(p)
        if not any(fuera):
            continue
        d = B.bucket('alb_gunita', 'lm', clave[2])
        for pts, uv, col, su, nr, isl in saca(q, fuera):
            uv = [a / (.8, 1.1)[j % 2] for j, a in enumerate(uv)]           # las lenguas ya van en la textura: fuera el estirado
            K = np.array(col).reshape(-1, 4)
            K[:, :3] = np.clip(K[:, :3] / (.46, .35, .235) * 1.06, 0, 1) ** (1.0, 1.0, 1.05)
            _mete(d, pts, uv, K.ravel().tolist(), su, nr, isl)
            caja += pts
            g += 1
    print(f'[suciedad] caras que cambian de material: {dict(n)}; {g} de cal parda a alb_gunita', np.round([np.min(caja, 0), np.max(caja, 0)], 1).tolist() if caja else '')
    return donde


MURO = (-60.0, -75.0, 40.0, 60.0)


def _mete(d, pts, uv, col, suave, nr, isla):
    m = len(pts)
    d.add_poly([tuple(p) for p in pts], [tuple(uv[2 * i:2 * i + 2]) for i in range(m)], (1, 1, 1, 1), suave, [tuple(nr[3 * i:3 * i + 3]) for i in range(m)] if nr else None, isla)
    d.col[-4 * m:] = col


def faldones(P, casas, r):
    """Líquenes negros y musgo en los tejados: manchas de borde natural tumbadas sobre el faldón y estiradas hacia el alero."""
    R, k = P.R, DENSIDAD
    i = np.array([q in TEJA for q in R.mats], bool)[R.M]
    c = R.P.mean(1)
    x0, x1, z0, z1 = -105, 105, -135, 135
    ok = i & (R.A > 5.0) & (R.N[:, 1] > 0.6) & (R.N[:, 1] < 0.995) & (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 2] > z0) & (c[:, 2] < z1)
    for j in np.flatnonzero(ok).tolist():
        q, n = R.P[j], R.N[j]
        rr = b.azar('faldón', round(c[j, 0], 1), round(c[j, 2], 1))
        V = np.array((0, 1, 0)) - n * n[1]
        V /= np.linalg.norm(V)
        U = np.cross(V, n)
        s, t = (q - c[j]) @ U, (q - c[j]) @ V
        an, al = s.max() - s.min(), t.max() - t.min()
        for _ in range(min(2, int(an / 9.0 * k + rr.random()))):
            if rr.random() < 0.35:
                continue
            nom = rr.choice(('verdin_suelo', 'aceite_a', 'aceite_a', 'aceite_b'))
            a = rr.uniform(0.9, 2.0)
            h = min(al * 0.95, a * rr.uniform(1.0, 1.9))
            if a > an:
                continue
            o = c[j] + U * rr.uniform(s.min() + a / 2, s.max() - a / 2) + V * rr.uniform(t.min() + h / 2, t.max() - h / 2)
            P.pon(nom, o, U, V, a, h, tinte(rr, (0.75, 0.74, 0.66)) if nom == 'verdin_suelo' else tinte(rr, (1, 1, 0.94)), rr.uniform(0.45, 0.80), TIRAS, voltea=rr.random() < 0.5, gira=rr.random() < 0.5,
                  admite=TEJA, cubre=0.6, w=(-0.05, 0.08), alza=0.008)


# ------------------------------------------------------------------------------------------------
def construir(B, ctx):
    from . import casas
    S = getattr(ctx, 'terreno', None)
    if DENSIDAD <= 0 or ctx.datos is None:
        return
    donde = [] if ctx.solo_desgaste else materiales(B)
    R = Receptor(B)
    P = Pintor(B, R)
    P.lista += donde
    if ctx.solo_desgaste:
        P.pon = lambda *a, **k: 0
    if S is not None and getattr(S, 'muros', None):
        P.de = 'tapias'
        tapias(P, S, B.wear)
    r = b.azar('suciedad')
    for p in ctx.props:                                            # goteo de los coches: también en el mapa de desgaste
        i = p.get('id') or ''
        if i.startswith(('car_', 'van_')) and 'wreck' not in i:
            x, y, z = p['pos']
            B.wear.append(dict(t='dirt', p=(x, z), y=y, r=(1.9, 0.8), yaw=p['yaw'] + math.pi / 2, k=0.55, s=r.randrange(1 << 20)))
    if ctx.solo_desgaste:
        return
    try:
        C_ = casas.casas_del_pueblo(ctx)
    except Exception as e:                                         # sin plan de casas quedan tapias, tapas y suelos
        print('[suciedad] sin plan de casas:', e)
        C_ = {}
    for i in sorted(C_, key=str):
        c = C_[i]
        for f in c.fachadas:
            if f.detalle > 1 and f.arista.tipo == 'calle' and f.W > 0.5:
                P.de = 'fachadas'
                fachada(P, Pared(c, f), b.azar('suciedad', c.parte.id, f.i))
            elif f.detalle == 1 and f.W > 2.5 and f.arista.tipo != 'medianera':      # patios y bordes: solo lo que se ve de lejos
                P.de = 'patios'
                pa, rr = Pared(c, f), b.azar('suciedad', c.parte.id, f.i)
                alto = min(q[1] for q in f.tope) - max(q[1] for q in f.suelo)
                if pa.mat in CAL and alto > 2.2 and rr.random() < 0.14 * DENSIDAD:
                    L = min(f.W, rr.uniform(2.5, 5))
                    u0 = rr.uniform(0, f.W - L)
                    corrida(P, pa, ('churrete_alero_a', 'churrete_alero_b'), u0, u0 + L, lambda u: f.tope_en(u) - 0.05, rr.uniform(1.0, 1.7), rr, TIRAS, tinte(rr, (0.9, 0.85, 0.78)), rr.uniform(0.5, 0.85),
                            abajo=False, funde=0.7, admite=CAL)
    P.de = 'suelos'
    suelos(P, ctx, r)
    P.de = 'tejados'
    faldones(P, C_, r)
    n = P.emite()
    repasa(B)
    if os.environ.get('ALB_SUCIEDAD_LISTA'):
        with open(os.environ['ALB_SUCIEDAD_LISTA'], 'w') as h:
            json.dump(P.lista, h)
    print('[suciedad] triángulos por origen:', dict(P.origen))
    print(f'[suciedad] {sum(P.cuenta.values())} calcas, {n} triángulos, {sum(P.area.values()):.0f} m²; {P.fuera} sin sitio')
    for q, v in P.cuenta.most_common():
        print(f'[suciedad]   {q:18s} {v:5d}  {P.tris[q]:6d} tri  {P.area[q]:7.1f} m²')
