"""Cubiertas de Albanchez: faldones de teja y chapa sobre cualquier planta, azoteas con pretil y lo que hay encima.

`techos(D)` calcula una sola vez la forma de todas las cubiertas (datos: cubiertas.json a través de Parte.techo). Un techo es el
mínimo de uno o varios planos, así que cumbreras y limas salen solas, y cualquiera puede preguntar la cota de la cubierta en un
punto: la usan los muros para coronarse, las medianeras para saber qué asoma sobre el vecino y entorno.py para las casas lejanas.
"""
import functools
import json
import math
import os

import numpy as np

from . import base as b
from . import casas_piezas as z

PENDIENTE = 0.30                    # 30 % (17°), la de la teja árabe del pueblo


class Techo:
    """planos = [(gx, gz, c, (dx, dz)), …]: h = gx·x + gz·z + c; (dx, dz) es hacia dónde baja."""

    def __init__(self, parte, tipo, planos):
        self.parte, self.tipo, self.planos = parte, tipo, planos
        self.pretil = {}                                                  # índice de arista → alto del antepecho

    def h(self, x, zz):
        x, zz = np.asarray(x, float), np.asarray(zz, float)
        r = None
        for gx, gz, c, _ in self.planos:
            v = gx * x + gz * zz + c
            r = v if r is None else np.minimum(r, v)
        return r

    def en(self, p):
        return float(self.h(p[0], p[1]))

    def baja(self, p):
        """dirección (x, z) en que cae el agua en ese punto, o None si es llano."""
        k = min(self.planos, key=lambda q: q[0] * p[0] + q[1] * p[1] + q[2])
        return None if k[3] is None else k[3]


def _rumbo(r):
    return math.sin(math.radians(r)), -math.cos(math.radians(r))


def _dirige(p, r):
    """Pega el rumbo de caída a la normal de la fachada libre que más se le parezca, para que su alero salga a nivel."""
    d = _rumbo(r)
    m = None
    for a in p.aristas:
        if a.anillo or a.tipo == 'medianera' or a.largo < 1.2:
            continue
        c = a.normal[0] * d[0] + a.normal[1] * d[1]
        if c > math.cos(math.radians(32)):
            q = c * min(a.largo, 8.0) * (1.6 if a.tipo == 'calle' else 1.0)
            if m is None or q > m[0]:
                m = q, a
    if m:
        a = m[1]
        return a.normal, a.a[0] * a.normal[0] + a.a[1] * a.normal[1]
    return d, None


@functools.lru_cache(None)
def _aleros_vistos():
    """{id de parte: [((ax, az), (bx, bz)), …]}: fachadas que en las fotos rematan en alero, para que el faldón vierta hacia ellas."""
    f = os.path.join(b.DERIVADOS, 'fachadas_reales.json')
    out = {}
    if os.path.exists(f):
        try:
            for q in json.load(open(f, encoding='utf-8')).get('fachadas', []):
                if q.get('coronacion') in ('alero_teja', 'cornisa', 'rasilla') and q.get('a') and q.get('b'):
                    out.setdefault(q.get('parte'), []).append((tuple(q['a']), tuple(q['b'])))
        except (ValueError, AttributeError, TypeError):
            pass
    return out


def _por_fotos(p, pend):
    """Planos que vierten a cada alero visto en las fotos (dos fachadas en esquina → lima), o None."""
    N = []
    for a, c in _aleros_vistos().get(p.id, ()):
        for e in p.aristas:
            if e.tipo != 'medianera' and min(math.dist(e.a, a) + math.dist(e.b, c), math.dist(e.a, c) + math.dist(e.b, a)) < 1.6:
                if all(e.normal[0] * o.normal[0] + e.normal[1] * o.normal[1] < 0.8 for o in N):
                    N.append(e)
    if not N:
        return None
    V, out = np.array(p.anillos[0]), []
    for a in N:
        s = V @ np.array(a.normal)
        e = a.a[0] * a.normal[0] + a.a[1] * a.normal[1]
        k = min(pend, 2.4 / max(0.5, e - float(s.min())))
        out.append((-k * a.normal[0], -k * a.normal[1], p.alero + k * e, a.normal))
    return out


def _uno(p):
    """planos de la cubierta de una parte."""
    llano = [(0.0, 0.0, p.alero, None)]
    if p.cubierta not in ('teja', 'chapa'):
        return 'azotea', llano
    t = p.techo or {}
    V = np.array(p.anillos[0])
    pend = PENDIENTE if p.cubierta == 'teja' else 0.16
    aguas = int(t.get('aguas') or 1)
    vistos = _por_fotos(p, pend)
    if vistos and (aguas == 1 or len(vistos) > 1):
        return p.cubierta, vistos
    caidas = [float(c) for c in (t.get('caidas') or [])]
    if not caidas:                                                          # sin dato: hacia la fachada más larga a la calle
        fs = sorted((a for a in p.aristas if a.tipo != 'medianera' and not a.anillo), key=lambda a: -a.largo * (2 if a.tipo == 'calle' else 1))
        if not fs:
            return 'azotea', llano
        n = fs[0].normal
        caidas = [math.degrees(math.atan2(n[0], -n[1])) % 360]
    n, e = _dirige(p, caidas[0])
    s = V @ np.array(n)
    e = float(s.max()) if e is None else e
    if aguas == 1:
        fondo = max(0.5, e - float(s.min()))
        k = min(pend, 2.4 / fondo)
        return p.cubierta, [(-k * n[0], -k * n[1], p.alero + k * e, n)]
    if t.get('linea_cumbrera'):
        L = np.array(t['linea_cumbrera'], float).mean(0)
        c = float(L @ np.array(n))
    else:
        c = float(s.min() + s.max()) / 2
    lo = float(s.min())
    c = min(max(c, lo + 0.22 * (e - lo)), e - 0.22 * (e - lo))
    k = min(pend, 2.4 / max(0.5, e - c))
    y = p.alero + k * (e - c)
    k2 = min(0.42, max(0.16, (y - p.alero) / max(0.5, c - lo)))
    pl = [(-k * n[0], -k * n[1], y + k * c, n), (k2 * n[0], k2 * n[1], y - k2 * c, (-n[0], -n[1]))]
    if aguas >= 3:
        m = (-n[1], n[0])
        q = V @ np.array(m)
        for sg in (1, -1)[:aguas - 2]:
            d = (m[0] * sg, m[1] * sg)
            pl.append((-pend * d[0], -pend * d[1], p.alero + pend * float((q * sg).max()), d))
    return p.cubierta, pl


# Aleros medidos en las fotos (derived/fachadas_reales.json > aleros) que se apartan de los de datos.py. Aparte, tres que se vieron en 044 y L2-004:
# {parte: (umbral, alero)}; el Catastro cuenta las plantas desde la calle de abajo y datos.py las apilaba desde la de arriba.
ALEROS_FOTO = {'2773804WG7227S_part1': (-10.4, -2.1), '2673505WG7227S_part1': (1.0, 7.0), '2673507WG7227S_part1': (None, 12.7)}
ALEROS_NO = {'2672407WG7227S_part1', '2672407WG7227S_part2', '2672407WG7227S_part3'}      # el ayuntamiento lleva sus medidas en plaza_ayto.py


@functools.lru_cache(None)
def corrige():
    from . import datos as D
    try:
        with open(os.path.join(b.DERIVADOS, 'fachadas_reales.json'), encoding='utf-8') as f:
            medidos = json.load(f).get('aleros', {}).get('partes', {})
    except (OSError, ValueError):
        medidos = {}
    M = {}
    for i, li in medidos.items():
        li = [q for q in li if q.get('confianza') in ('alta', 'media') and q.get('medido') is not None]
        if li and i not in ALEROS_NO:
            M[i] = (None, sum(q['medido'] for q in li) / len(li))
    M.update(ALEROS_FOTO)
    for i, (pb, y) in M.items():
        p = D.parte(i)
        if p is None:
            continue
        if pb is not None:
            p.cota_pb = pb
        if y - p.cota_pb < 2.2:                      # la puerta de datos.py está en la calle de arriba y la casa se mide desde la de abajo
            p.cota_pb = max(p.suelo_min + 0.12, y - 2.75 * max(1, p.plantas))
        p.alero = round(y, 3)
    return len(M)


TORRE, TORRE_ANEXA = '2772118WG7227S_part1', '2772117WG7227S_part4'


def _torre(T):
    """Casa grande de la Punta de la Era (fotos 025 y 026): en la esquina se juntan dos faldones con su limatesa, el de la calle, seguido con el de la
    parte de al lado, y el que cae sobre la casa n.º 1. El Catastro la parte por la mitad y las reglas solo le daban uno."""
    t, o = T.get(TORRE), T.get(TORRE_ANEXA)
    if not t or not o or t.tipo != 'teja' or len(t.planos) != 1:
        return
    k, s = t.planos[0], o.planos[0]
    x, w = t.parte.aristas[4].b                                            # la esquina de la calle: los dos aleros, a la misma cota
    y = s[0] * x + s[1] * w + s[2]
    t.planos = [(k[0], k[1], y - k[0] * x - k[1] * w, k[3]), s]


@functools.lru_cache(None)
def techos():
    """{id de parte: Techo} de todo el ámbito. Las partes de una misma casa con la misma caída y casi la misma altura comparten planos."""
    from . import datos as D
    corrige()
    out = {}
    for ed in D.edificios():
        ps = sorted(ed.partes, key=lambda p: -p.area)
        hechos = []
        for p in ps:
            tipo, pl = _uno(p)
            if tipo != 'azotea':
                for q, tq, pq in hechos:
                    if tq != tipo or len(pq) != len(pl) or abs(q.alero - p.alero) > 0.45:
                        continue
                    if pl[0][3][0] * pq[0][3][0] + pl[0][3][1] * pq[0][3][1] < 0.93 or not any(a.vecino == q.id and a.largo > 1.5 for a in p.aristas):
                        continue
                    T = Techo(p, tipo, pq)
                    li = [a for a in p.aristas if a.tipo != 'medianera'] or p.aristas
                    hs = [T.en(k) for a in li for k in (a.a, a.b)]
                    if min(hs) > p.alero - 0.7 and min(hs) < p.alero + 0.8:
                        pl = pq
                        break
                hechos.append((p, tipo, pl))
            out[p.id] = Techo(p, tipo, pl)
    _torre(out)
    _pretiles(D, out)
    return out


def _pretiles(D, T):
    """qué aristas de cada azotea llevan antepecho y de qué alto."""
    for t in T.values():
        p = t.parte
        if t.tipo != 'azotea':
            continue
        for i, a in enumerate(p.aristas):
            h = p.pretil or 0.9
            if a.tipo == 'medianera' and a.vecino in T:
                v = T[a.vecino]
                m = a.punto(a.largo / 2)
                d = min(v.en(q) for q in (a.punto(a.largo * 0.06), m, a.punto(a.largo * 0.94))) - p.alero      # con el tejado de al lado en cuesta, basta una punta más baja para que haga falta
                if d > 0.75:
                    continue                                               # el muro del vecino hace de cierre
                if a.interna and d > -0.5:
                    continue                                               # misma casa, misma terraza
                if v.tipo == 'azotea' and abs(d) < 0.75 and (v.parte.alero, a.vecino) > (p.alero, p.id):
                    continue                                               # lo pone el de al lado
                if a.interna:
                    h = min(h, 0.45)
                else:
                    h = min(h, 0.55 if v.tipo != 'azotea' else h)
            elif a.tipo != 'medianera' and max(q[1] for q in a.suelo) > p.alero - 0.3:
                h = 0.3
            t.pretil[i] = h


# ------------------------------------------------------------------------------------------------ dibujo
def _corta(poly, f):
    """trozo del polígono convexo donde f(p) <= 0 (f lineal)."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        a, c = f(p), f(q)
        if a <= 1e-9:
            out.append(p)
        if (a < -1e-9 and c > 1e-9) or (a > 1e-9 and c < -1e-9):
            t = a / (a - c)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def faldones(t):
    """[(plano, [polígonos convexos en planta])]: triangula la planta y la reparte entre los planos."""
    pts, tris = b.triangula(t.parte.anillos)
    out = []
    for i, k in enumerate(t.planos):
        ps = []
        for tr in tris:
            q = [pts[j] for j in tr]
            for j, o in enumerate(t.planos):
                if j != i and len(q) >= 3:
                    s = 1e-7 if j < i else -1e-7
                    q = _corta(q, lambda p: (k[0] - o[0]) * p[0] + (k[1] - o[1]) * p[1] + k[2] - o[2] + s)  # noqa: B023
            if len(q) >= 3 and abs(b.area(q)) > 1e-4:
                ps.append(q)
        if ps:
            out.append((k, ps))
    return out


def marco_faldon(k):
    """(origen de u, eje u, eje v en planta, escala de v) de la textura de un faldón: v sube desde el alero, u a lo largo."""
    d = k[3]
    g = math.hypot(k[0], k[1])
    return (-d[1], d[0]), (-d[0], -d[1]), math.sqrt(1 + g * g)


def cumbreras(t):
    """segmentos 3D donde se juntan dos planos dentro de la planta: [(A, C, es_cumbrera)]."""
    out = []
    n = len(t.planos)
    if n < 2:
        return out
    R = [np.array(r) for r in t.parte.anillos]
    for i in range(n):
        for j in range(i + 1, n):
            a, c = t.planos[i], t.planos[j]
            gx, gz, k = a[0] - c[0], a[1] - c[1], a[2] - c[2]
            g = math.hypot(gx, gz)
            if g < 1e-6:
                continue
            p0 = np.array((-gx * k, -gz * k)) / (g * g)
            e = np.array((-gz, gx)) / g
            # cortes con el contorno
            s = []
            for r in R:
                f = r @ np.array((gx, gz)) + k
                for m in range(len(r)):
                    q = (m + 1) % len(r)
                    if (f[m] <= 0) != (f[q] <= 0):
                        w = f[m] / (f[m] - f[q])
                        s.append(float((r[m] + (r[q] - r[m]) * w - p0) @ e))
            s.sort()
            for s0, s1 in zip(s[::2], s[1::2]):
                xs = np.linspace(s0, s1, 25)
                P = p0 + xs[:, None] * e
                y = a[0] * P[:, 0] + a[1] * P[:, 1] + a[2]
                ok = y <= t.h(P[:, 0], P[:, 1]) + 1e-3
                if ok.sum() < 3:
                    continue
                q = np.flatnonzero(ok)
                A, C = P[q[0]], P[q[-1]]
                if math.dist(A, C) > 0.4:
                    out.append(((A[0], t.en(A), A[1]), (C[0], t.en(C), C[1]), abs(y[q[0]] - y[q[-1]]) < 0.15))
    return out


def dibuja(B, t, est, celda, modo='lm', detalle=2):
    """Superficie de la cubierta (sin aleros: van con cada fachada) y sus cumbreras."""
    p = t.parte
    r = b.azar('cubierta', p.id)
    if t.tipo == 'azotea':
        y = p.alero
        mat, tin = est.azotea
        pts, tris = b.triangula(p.anillos)
        g = math.atan2(p.aristas[0].normal[0], p.aristas[0].normal[1])
        c, s = math.cos(g), math.sin(g)
        b.malla(B, mat, [(x, y, w) for x, w in pts], [q[::-1] for q in tris], [(x * c - w * s, -x * s - w * c) for x, w in pts], tin, modo, celda=celda)
        b.col_tris(B, [(x, y, w) for x, w in pts], [q[::-1] for q in tris], 'tile')
        return
    mat, tin = est.teja if t.tipo == 'teja' else est.chapa
    for k, ps in faldones(t):
        U, V, e = marco_faldon(k)
        ue, ve = fase(t, k)
        pts, tris, uv, idx = [], [], [], {}
        for q in ps:
            f = []
            for x, w in q:
                c = (round(x, 4), round(w, 4))
                if c not in idx:
                    idx[c] = len(pts)
                    pts.append((x, k[0] * x + k[1] * w + k[2], w))
                    uv.append((x * U[0] + w * U[1] - ue, (x * V[0] + w * V[1] - ve) * e))
                f.append(idx[c])
            f = [i for n_, i in enumerate(f) if i != f[n_ - 1]]
            if len(f) >= 3:
                tris.append(tuple(f[::-1]))
        b.malla(B, mat, pts, tris, uv, tin, modo, celda=celda)
        T3 = [(f[0], f[i], f[i + 1]) for f in tris for i in range(1, len(f) - 1)]
        b.col_tris(B, pts, T3, 'tile' if t.tipo == 'teja' else 'metal')
    if detalle >= 1 and t.tipo == 'teja':
        for A, C, _ in cumbreras(t):
            z.media_cana(B, A, C, (0, 1, 0), r, celda, 0.11, est.cumbrera_blanca, tin, seg=3 if detalle > 1 else 2, paso=0.47 if detalle > 1 else 1.5)


def fase(t, k):
    """(u, v) en planta que son el origen de la textura del faldón: el extremo izquierdo de su alero, para que las cobijas de la
    textura caigan en las del alero. En la textura las cobijas están en (c + 1/2)·23,5 cm y los pies de hilada en f·35 cm."""
    U, V, _ = marco_faldon(k)
    m = None
    for a in t.parte.aristas:
        if a.tipo != 'medianera' and not a.anillo:
            c = a.normal[0] * k[3][0] + a.normal[1] * k[3][1]
            q = c * a.largo
            if c > 0.9 and (m is None or q > m[0]):
                m = q, a
    if m:
        x, w = m[1].b                                                      # el extremo izquierdo visto desde fuera
        n = int((m[1].largo) / z.T_TEJA)
        o = (m[1].largo - n * z.T_TEJA) / 2                               # igual que alero_teja
        return x * U[0] + w * U[1] + o, x * V[0] + w * V[1]
    x, w = t.parte.anillos[0][0]
    return x * U[0] + w * U[1], x * V[0] + w * V[1]


def _color(c, k):
    return tuple(min(1.0, v * k) for v in c[:3]) + (1.0,)


def chimenea(B, x, y0, zz, est, r, celda):
    """Chimenea de tubo (025, 039) o de obra encalada con su tejadillo (044)."""
    if r.random() < 0.6:
        h, q = r.uniform(0.9, 1.7), r.uniform(0.07, 0.10)
        c = r.choice([(0.42, 0.43, 0.44, 1), (0.30, 0.30, 0.31, 1), (0.12, 0.11, 0.10, 1)])
        z.tubo(B, 'paint', [(x, y0 - 0.3, zz), (x, y0 + h + 0.10, zz)], q, 6, c, celda=celda)
        B.cylinder('paint', (x, y0 + h + 0.10, zz), q * 1.75, 0.13, 6, c, 'vc', (True, True), q * 0.5, cellpt=(x, 0, zz))
        return
    h, a = r.uniform(0.7, 1.2), r.uniform(0.38, 0.55)
    g = r.uniform(0, 1.5)
    B.obox(est.muro[0], (x, y0 - 0.45, zz), (a, h + 0.45, a * 0.85), g, est.muro[1], 'vc', 'frlk', (x, 0, zz))
    B.obox('alb_ladrillo', (x, y0 + h, zz), (a * 0.55, 0.14, a * 0.5), g, (0.5, 0.4, 0.35, 1), 'vc', 'frlk', (x, 0, zz))
    B.obox('paint', (x, y0 + h + 0.13, zz), (a + 0.12, 0.05, a * 0.85 + 0.12), g, (0.36, 0.17, 0.10, 1), 'vc', 'all', (x, 0, zz))
