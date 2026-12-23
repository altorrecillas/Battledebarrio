"""Lo que se ve y no se pisa: casas de alrededor, laderas, arbolado y la sierra de verdad hasta el horizonte.

  * casas a menos de 22 m de la zona: las mismas piezas de casas.py con la carpintería sencilla; más lejos, huecos pintados en el paño;
  * casas de fuera de AMBITO (Catastro): volumen, tejado y cuatro huecos;
  * terreno natural desde la caja de terreno.py (±112, ±142) hasta AMBITO, con los bordes exactos de datos.zonas_suelo(campo=True);
  * de AMBITO a 10 km, anillos cada vez más gruesos sobre el MDT05 y el MDT25, sin lo que las propias lomas esconden desde el pueblo;
  * copas del LiDAR: árbol del kit junto a las calles, tarjetas de follaje en lo demás.

Horizonte: ctx.fondo con alb_sierra_cerca (hasta ~600 m) y alb_sierra_lejos. Su UV0 va en metros desde la esquina noroeste de cada
imagen: MARCOS dice qué cuadro de terreno cubre cada una (el del MDT05 y el del MDT25), salvo que el material traiga `origen`.
"""
import json
import math
import os

import numpy as np

import matlib
from lvl import geo

from . import base as b
from . import casas as C
from . import casas_piezas as z
from . import casas_plan as cp
from . import casas_tejados as ct

CAJA = (-112.0, -142.0, 112.0, 142.0)                    # dentro, el campo es de terreno.py
BORDE = (-160.0, -185.0, 150.0, 185.0)                   # y hasta aquí llegan sus calles, patios y barranco
MARCOS = {'alb_sierra_cerca': (-605.46, -599.05, 1205.0), 'alb_sierra_lejos': (-10010.46, -9999.05, 20025.0)}      # x, z, lado
CERCANAS = 9.0
ZONA = (-100.0, -130.0, 100.0, 130.0)


class _Sencillo:
    """El Builder, pero todo lo que iría a lightmap pasa a luz por vértice y sin manchas: aquí nadie se acerca."""

    def __init__(self, B, desgaste=False):
        object.__setattr__(self, '_B', B)
        object.__setattr__(self, 'wear', B.wear if desgaste else [])

    def __getattr__(self, k):
        return getattr(self._B, k)

    def __setattr__(self, k, v):
        setattr(self._B, k, v)

    def bucket(self, mat, modo, celda):
        return self._B.bucket(mat, 'vc' if modo == 'lm' else modo, celda)


def _fuera_de(caja, x, zz):
    return np.maximum(np.maximum(caja[0] - x, x - caja[2]), np.maximum(caja[1] - zz, zz - caja[3]))


def _celda(x, zz):
    """Celdas más grandes que las del pueblo (144 m alrededor, 432 m más allá): lejos importan menos los recortes que las llamadas de dibujo."""
    n = 3 if max(abs(x), abs(zz)) < 280 else 9
    i, j = geo.cell_of(x, zz)
    return i // n * n + n // 2, j // n * n + n // 2


def _ruido(x, zz, escala, semilla=0):
    from .terreno import ruido
    return ruido(x, zz, escala, semilla)


# ------------------------------------------------------------------------------------------------ casas
def _casa_pintada(B, casa, celda):
    """Muros con los huecos dibujados encima: persiana, puerta o cristal con su sombra de dintel."""
    st = casa.estilo
    for f in casa.fachadas:
        a = f.arista
        if a.largo < 0.3:
            continue
        fr, W = b.marco(a.a, a.b, 0.0)
        pie = [(u, v - 0.6) for u, v in f.suelo]
        mat, tin = f.muro or st.muro
        C._pano(B, mat, tin, fr, [pie[0], pie[-1]], f.tope, (), 'vc', celda)
        if f.zocalo and a.tipo == 'calle':
            zm, zt, za = f.zocalo[:3]
            q = [f.suelo[0], f.suelo[-1]]
            C._pano(B, zm, zt, fr.sub(0, 0, 0.015), [(u, v - 0.5) for u, v in q], [(u, v + za) for u, v in q], (), 'vc', celda)
        for h in f.huecos:
            r = b.azar('pintado', casa.parte.id, f.i, round(h.u0, 2))
            q = lambda u0, u1, v0, v1, w: [fr.p(u0, v0, w), fr.p(u1, v0, w), fr.p(u1, v1, w), fr.p(u0, v1, w)]  # noqa: E731
            som = 0.18                                                       # franja de sombra del dintel y de la jamba
            z.quads(B, 'flat', [q(h.u0, h.u1, h.v0, h.v1, 0.018)], None, fr.W, (0.16, 0.15, 0.14, 0.9), 'vc', celda=celda)
            if h.tipo in ('puerta', 'garaje'):
                c = h.d.get('color', st.puerta[1])
                c = tuple(k * 0.35 for k in c[:3]) if h.tipo == 'puerta' and h.d.get('clase') == 'madera' else c[:3]
                z.quads(B, 'flat', [q(h.u0 + 0.05, h.u1, h.v0, h.v1 - som, 0.024)], None, fr.W, (*c, 0.6), 'vc', celda=celda)
            elif (h.d.get('persiana') or 0) > 0.5 or r.random() < 0.4:
                c = h.d.get('color_persiana', st.persiana)
                z.quads(B, 'flat', [q(h.u0 + 0.05, h.u1, h.v0, h.v1 - som, 0.024)], None, fr.W, (*(k * 0.6 for k in c[:3]), 0.6), 'vc', celda=celda)
            else:
                z.quads(B, 'flat', [q(h.u0 + 0.05, h.u1, h.v0 + 0.05, h.v1 - som, 0.024)], None, fr.W, (0.035, 0.042, 0.05, 0.12), 'vc', celda=celda)
            if h.tipo == 'balcon' and h.d.get('baranda') != 'antepecho' and float(_fuera_de(ZONA, *casa.parte.centro)) < 45:
                z.caja(B, 'paint', fr, h.u0 - 0.25, h.u1 + 0.25, h.v0 - 0.13, h.v0 - 0.02, 0.0, 0.5, (0.62, 0.61, 0.58, 1), 'frltb', celda=celda)
                for k in range(8):
                    u = h.u0 - 0.23 + (h.u1 - h.u0 + 0.46) * k / 7
                    z._barra(B, fr, u, h.v0, u, h.v0 + 0.95, 0.49, 0.02, z.NEGRO, celda)
                z.caja(B, 'iron', fr, h.u0 - 0.25, h.u1 + 0.25, h.v0 + 0.93, h.v0 + 0.97, 0.47, 0.5, z.NEGRO, 'ft', celda=celda)


def _alero_simple(B, casa, celda):
    """Vuelo del tejado en las casas pintadas: una losa inclinada de 25 cm con el canto claro."""
    t, st = casa.techo, casa.estilo
    if t.tipo == 'azotea':
        return
    mat, tin = st.teja if t.tipo == 'teja' else st.chapa
    for f in casa.fachadas:
        a, W = f.arista, f.W
        m = a.punto(W / 2)
        k = min(t.planos, key=lambda q: q[0] * m[0] + q[1] * m[1] + q[2])
        c = k[3][0] * a.normal[0] + k[3][1] * a.normal[1]
        if W < 0.6 or c < 0.62:
            continue
        fr, _ = b.marco(a.a, a.b, 0.0)
        g = math.hypot(k[0], k[1]) * c
        l0, l1 = f.tope_en(0.0), f.tope_en(W)
        P = [fr.p(-0.05, l0 - 0.25 * g, 0.25), fr.p(W + 0.05, l1 - 0.25 * g, 0.25), fr.p(W + 0.05, l1, 0.0), fr.p(-0.05, l0, 0.0)]
        U = [(0, 0), (W, 0), (W, 0.26), (0, 0.26)]
        z.quads(B, mat, [P], [U], (0, 1, 0), tin, 'vc', celda=celda)
        Q = [(p[0], p[1] - 0.09, p[2]) for p in P]
        z.quads(B, 'paint', [Q], None, (0, -1, 0), (0.42, 0.39, 0.35, 1), 'vc', celda=celda)
        z.quads(B, 'paint', [[Q[0], Q[1], P[1], P[0]]], None, fr.W, (0.50, 0.42, 0.34, 1), 'vc', celda=celda)


def casas_de_fuera(B, ctx):
    T = ct.techos()
    casas = cp.plan(ctx.datos, ctx.reservada, zona=False)
    S = _Sencillo(B)
    n = 0
    for c in casas.values():
        p = c.parte
        celda = _celda(*p.centro)
        d = float(_fuera_de(ctx.datos.ZONA, *p.centro))
        vec = C._Vecinas(p)
        ct.dibuja(S, c.techo, c.estilo, celda, 'vc', 1 if d < CERCANAS else 0)
        if d < CERCANAS:
            n += 1
            for f in c.fachadas:
                C.dibuja_fachada(S, ctx, c, f, vec, celda)
        else:
            _casa_pintada(S, c, celda)
            _alero_simple(S, c, celda)
        C._medianeras(S, c, vec, T, ctx.reservada, celda)
        if d < 60:
            C._encima(S, ctx, c, celda)
    return len(casas), n


def casas_lejanas(B, ctx):
    """Cortijos y barrios de más allá de AMBITO: planta del Catastro, plantas × 2,8 m, tejado a un agua o azotea."""
    D = ctx.datos
    A = D.AMBITO
    F = json.load(open(os.path.join(b.DERIVADOS, 'catastro_partes.geojson'), encoding='utf-8'))['features']
    n = 0
    for f in F:
        g = f['geometry']
        for pol in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            r = [tuple(map(float, D.a_juego(*c[:2]))) for c in pol[0]]
            r = r[:-1] if r[0] == r[-1] else r
            r = _simple(r, 0.4)
            if len(r) < 3:
                continue
            if b.area(r) < 0:
                r = r[::-1]
            ar = b.area(r)
            c = np.array(r).mean(0)
            d = float(_fuera_de(A, *c))
            if ar < 14 or any(float(_fuera_de(A, *q)) < 0 for q in r) or d > 700:
                continue
            rnd = b.azar('lejana', f['properties']['id'])
            X = np.array(r)
            y = D.altura_horizonte(X[:, 0], X[:, 1])
            y0, y1 = float(y.min()) - 1.0, float(np.mean(y)) + 2.8 * max(1, int(f['properties'].get('plantas') or 1)) + 0.4
            celda = _celda(*c)
            blanco = rnd.random() < 0.8
            col = (*(k * rnd.uniform(0.85, 1.0) for k in ((0.72, 0.71, 0.68) if blanco else (0.55, 0.46, 0.34))), 0.92)
            teja = rnd.random() < 0.45 and ar < 260
            suelo = cp.pesa(rnd, cp.AZOTEAS)
            k = max(range(len(r)), key=lambda i: math.dist(r[i], r[i - 1]))
            e = (r[k][0] - r[k - 1][0], r[k][1] - r[k - 1][1])
            L = math.hypot(*e)
            nx, nz = e[1] / L, -e[0] / L
            h0 = max(q[0] * nx + q[1] * nz for q in r)
            alto = (lambda q: y1 + 0.28 * (h0 - q[0] * nx - q[1] * nz)) if teja else (lambda q: y1)
            P, H = [], []
            for a, q in zip(r, r[1:] + r[:1]):
                P.append([(q[0], y0, q[1]), (a[0], y0, a[1]), (a[0], alto(a), a[1]), (q[0], alto(q), q[1])])
                H.append((q[1] - a[1], 0, a[0] - q[0]))
            z.quads(B, 'flat', P, None, H, col, 'nb', celda=celda)
            pts, tris = b.triangula([r])
            b.malla(B, 'alb_teja' if teja else suelo[0], [(x, alto((x, w)), w) for x, w in pts], [t[::-1] for t in tris],
                    [(x * nz - w * nx, -(x * nx + w * nz)) for x, w in pts], (0.9, 0.85, 0.8, 1) if teja else suelo[1], 'nb', celda=celda)
            for a, q in zip(r, r[1:] + r[:1]):                              # huecos oscuros
                L = math.dist(a, q)
                if L < 4:
                    continue
                fr, _ = b.marco(a, q, 0.0)
                m = int(L / 3.4)
                for i in range(m):
                    if rnd.random() < 0.55:
                        u, v = L * (i + 0.5) / m, y1 - 1.9
                        z.quads(B, 'flat', [[fr.p(u - 0.5, v, 0.04), fr.p(u + 0.5, v, 0.04), fr.p(u + 0.5, v + 1.1, 0.04), fr.p(u - 0.5, v + 1.1, 0.04)]], None, fr.W,
                                rnd.choice([(0.05, 0.055, 0.06, 0.3), (0.14, 0.09, 0.05, 0.7), (0.4, 0.39, 0.36, 0.7)]), 'nb', celda=celda)
            n += 1
    return n


def _simple(r, tol):
    """quita los vértices casi alineados de un anillo."""
    r = list(r)
    k = 0
    while k < len(r) and len(r) > 3:
        a, p, c = np.array(r[k - 1]), np.array(r[k]), np.array(r[(k + 1) % len(r)])
        L = np.linalg.norm(c - a)
        d = abs((c[0] - a[0]) * (p[1] - a[1]) - (c[1] - a[1]) * (p[0] - a[0])) / L if L > 1e-6 else 0.0
        if d < tol:
            r.pop(k)
            k = max(0, k - 1)
        else:
            k += 1
    return r


# ------------------------------------------------------------------------------------------------ terreno
def _material(n):
    return n if n in matlib.MATERIALS else 'alb_tierra'


def _marco_uv(n):
    q = matlib.MATERIALS.get(n, {})
    o = q.get('origen')
    return (o[0], o[1]) if o else MARCOS[n][:2]


def _color(x, zz, y, pend, tipo=None):
    """Tinte de monte mediterráneo sobre alb_tierra: pasto seco, tierra parda en lo pendiente y matorral por manchas (fotos 017 y 018). Los
    tonos salen de comparar la mediana de cada parcela en la ortofoto con la de los tejados de teja. Junto a la caja de terreno.py usa
    su misma fórmula, para que no se vea la raya. Solo se usa mientras no existan las imágenes de la sierra."""
    from .terreno import ruido
    a, c, d, e = _ruido(x, zz, 7.0, 3), _ruido(x, zz, 38.0, 5), _ruido(x, zz, 260.0, 9), _ruido(x, zz, 900.0, 11)
    claro, pardo, verde = np.array((1.0, 0.90, 0.76)), np.array((0.56, 0.51, 0.45)), np.array((0.30, 0.37, 0.27))
    k = np.clip(0.55 + 0.7 * (a - 0.5) + 0.6 * (c - 0.5), 0.1, 1.0)[:, None]
    q = claro * k + pardo * (1 - k)
    v = np.clip((a * 0.35 + c * 0.55 + d * 0.6 + e * 0.4 - 0.80) * 3.0, 0, 0.80)[:, None]
    q = q * (1 - v) + verde * v
    p = np.clip((pend - 0.55) * 1.6, 0, 0.6)[:, None]
    q = q * (1 - p) + pardo * p
    f = np.asarray(_fuera_de(CAJA, x, zz), float)
    if (f < 60).any():
        n1, n2, n3 = ruido(x, zz, 5.5, 1), ruido(x, zz, 1.7, 2), ruido(x, zz, 14.0, 3)
        s = (n3 * 0.5 + n2 * 0.5)[:, None]
        t = (0.74 + 0.26 * n1)[:, None] * (np.array([1.0, 0.90, 0.78]) * (1 - s) + np.array([0.92, 0.95, 0.74]) * s)
        w = np.clip(1.15 - f / 32.0, 0, 1)[:, None]
        q = q * (1 - w) + t * w
    return q


def _funde_borde(V, tinte):
    """Con la imagen de la sierra puesta, el tinte por vértice lleva el color de la ortofoto al del campo de terreno.py (alb_tierra con su
    ruido) según se acerca a CAJA, para que en la línea no haya raya. Lejos vale 1."""
    K = np.ones((len(V), 3))
    f = np.asarray(_fuera_de(CAJA, V[:, 0], V[:, 2]), float)
    c = np.flatnonzero(f < 45.0)
    q = matlib.MATERIALS.get('alb_sierra_cerca')
    ruta = os.path.join(b.DERIVADOS, '..', '..', '..', '..', 'public', 'assets', 'env', 'textures', 'alb_sierra_cerca', 'albedo.webp')
    if not q or not len(c) or not os.path.exists(ruta):
        return K
    import bpy
    J = json.load(open(os.path.join(os.path.dirname(ruta), '..', 'materials.json'), encoding='utf-8'))
    tierra = J.get('materials', J)['alb_tierra']['avg']
    im = bpy.data.images.load(ruta)
    try:
        n = 480                                                              # 5 m por píxel: el tono del sitio, sin matas
        im.scale(n, n)
        A = np.empty(n * n * 4, np.float32)
        im.pixels.foreach_get(A)
    finally:
        bpy.data.images.remove(im)
    A = A.reshape(n, n, 4)[::-1, :, :3].astype(float)
    A = np.where(A <= 0.04045, A / 12.92, ((A + 0.055) / 1.055) ** 2.4)
    ox, oz = q['origen']
    i = np.clip(((V[c, 0] - ox) / q['tile'] * n).astype(int), 0, n - 1)
    j = np.clip(((V[c, 2] - oz) / q['tile'] * n).astype(int), 0, n - 1)
    w = np.clip(1.08 - f[c] / 40.0, 0, 1)[:, None]
    meta = tinte[c] * np.array(tierra)
    K[c] = np.clip(1 + (meta / np.maximum(A[j, i], 0.02) - 1) * w, 0.2, 1.0)
    return K


def _emite(B, ctx, nombre, V, T, N, tinte):
    """Malla de terreno por celdas, con normales propias y tinte por vértice."""
    mat = _material(nombre)
    ox, oz = _marco_uv(nombre)
    blanco = mat == nombre                                                  # la imagen ya trae el color
    if blanco:
        tinte = _funde_borde(np.asarray(V, float), tinte)
    V, T = np.asarray(V, float), np.asarray(T, int)
    c = V[T].mean(1)
    lado = geo.CELL * (4 if nombre == 'alb_sierra_cerca' else 200)
    clave = np.floor(c[:, 0] / lado).astype(int) * 100003 + np.floor(c[:, 2] / lado).astype(int)
    for k in np.unique(clave):
        t = T[clave == k]
        m = c[clave == k].mean(0)
        P = V[t]
        q = B.bucket(mat, 'nb', geo.cell_of(m[0], m[2]))
        if q.nrm is None:
            q.nrm = []
            for poly in q.polys:
                q.nrm.extend(geo.poly_normal([tuple(q.verts[i * 3:i * 3 + 3]) for i in poly]) * len(poly))
        b0 = len(q.verts) // 3
        n = len(t)
        q.verts.extend(P.ravel().tolist())
        q.polys.extend([(b0 + i, b0 + i + 1, b0 + i + 2) for i in range(0, 3 * n, 3)])
        q.uv.extend(np.stack([P[..., 0] - ox, 1.0 - (P[..., 2] - oz)], -1).ravel().tolist())
        K = np.ones((n, 3, 4))
        K[..., :3] = tinte[t]
        q.col.extend(K.ravel().tolist())
        q.nrm.extend(N[t].ravel().tolist())
        q.smooth.extend([True] * n)
        q.npoly += n
        B.tri_count += n


def _normal(D, x, zz, e):
    h = lambda a, c: D.altura_horizonte(a, c)  # noqa: E731
    gx = (h(x + e, zz) - h(x - e, zz)) / (2 * e)
    gz = (h(x, zz + e) - h(x, zz - e)) / (2 * e)
    n = np.stack([-gx, np.ones_like(gx), -gz], 1)
    return n / np.linalg.norm(n, axis=1, keepdims=True), np.hypot(gx, gz)


def laderas(B, ctx, borde):
    """Terreno natural entre la caja de terreno.py y AMBITO. borde: puntos del primer anillo de la sierra, sobre el límite de AMBITO."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    D = ctx.datos
    A = D.AMBITO
    Z = [q for q in D.zonas_suelo(campo=True) if q.tipo != 'muro']
    pts, seg = [], []

    def linea(r, cierra=True):
        k = len(pts)
        pts.extend((float(p[0]), float(p[1])) for p in r)
        seg.extend((k + i, k + i + 1) for i in range(len(r) - 1))
        if cierra:
            seg.append((k + len(r) - 1, k))
    zonas = []
    for q in Z:
        r = np.array([p[:2] for p in q.anillos[0]])
        caja = CAJA if q.tipo == 'campo' else BORDE
        if (np.asarray(_fuera_de(caja, r[:, 0], r[:, 1])) > 0.01).any():
            zonas.append((q, caja, (*r.min(0), *r.max(0))))
            for an in q.anillos:
                linea([p[:2] for p in an])

    def rect(c, m):
        e = [(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])]
        out = []
        for a, q in zip(e, e[1:] + e[:1]):
            k = max(1, int(round(math.dist(a, q) / m)))
            out += [(a[0] + (q[0] - a[0]) * i / k, a[1] + (q[1] - a[1]) * i / k) for i in range(k)]
        return out
    linea(rect(CAJA, 2.0))
    linea(rect(BORDE, 4.0))
    linea(borde)
    lim = np.array([(*pts[a], *pts[c]) for a, c in seg])
    from .terreno import dist_segmentos
    for paso, d0, d1 in ((3.4, 0.0, 14.0), (6.0, 14.0, 60.0), (12.0, 60.0, 400.0)):
        X, Y = np.meshgrid(np.arange(A[0] + 1, A[2], paso), np.arange(A[1] + 1, A[3], paso * 0.87))
        X = X + (np.arange(X.shape[0]) % 2)[:, None] * paso / 2
        X, Y = X.ravel(), Y.ravel()
        f = _fuera_de(CAJA, X, Y)
        k = (f > d0) & (f <= d1) & (X < A[2] - 1)
        X, Y = X[k], Y[k]
        k = dist_segmentos(X, Y, lim) > paso * 0.4
        pts.extend(zip(X[k].tolist(), Y[k].tolist()))
    vs, _, fs, ov, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], seg, [], 0, 1e-4, True)
    P = np.array([pts[o[0]] if o else (v.x, v.y) for v, o in zip(vs, ov)])
    F = np.array([tuple(f) for f in fs], int)
    e1, e2 = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]
    ar = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    F = F[np.abs(ar) > 1e-6]
    ar = ar[np.abs(ar) > 1e-6]
    F[ar > 0] = F[ar > 0][:, ::-1]                                          # hacia arriba
    c = P[F].mean(1)
    V, T, N, K = [], [], [], []
    o = 0
    for q, caja, bb in zonas:
        k = (c[:, 0] > bb[0]) & (c[:, 0] < bb[2]) & (c[:, 1] > bb[1]) & (c[:, 1] < bb[3]) & (_fuera_de(caja, c[:, 0], c[:, 1]) > 0)
        i = np.flatnonzero(k)
        if not len(i):
            continue
        i = i[b.dentro_anillos(q.anillos, c[i, 0], c[i, 1])]
        if not len(i):
            continue
        u, inv = np.unique(F[i], return_inverse=True)
        X = P[u]
        y, nat = D.altura_zona(q.id, X[:, 0], X[:, 1]), D.altura_horizonte(X[:, 0], X[:, 1])
        # altura_zona() se dispara lejos de la rejilla fina: allí, y en el límite de AMBITO, manda el relieve
        lej = _fuera_de(A, X[:, 0], X[:, 1])
        y = np.where((lej > -0.01) | (np.abs(y - nat) > 3.0) | (_fuera_de(D.REJILLA, X[:, 0], X[:, 1]) > 0), nat, y)
        n, pe = _normal(D, X[:, 0], X[:, 1], 1.5)
        t = _color(X[:, 0], X[:, 1], y, pe)
        s = {'adoquin_rojo': (0.42, 0.26, 0.20), 'asfalto': (0.20, 0.21, 0.23), 'barranco': (0.50, 0.50, 0.42), 'hormigon': (0.55, 0.54, 0.52)}.get(q.tipo)
        if s:
            t = t * 0.25 + np.array(s) * 0.75
        V.append(np.stack([X[:, 0], y, X[:, 1]], 1))
        N.append(n)
        K.append(t)
        T.append(inv.reshape(-1, 3) + o)
        o += len(u)
    V, T, N, K = np.concatenate(V), np.concatenate(T), np.concatenate(N), np.concatenate(K)
    _emite(B, ctx, 'alb_sierra_cerca', V, T, N, K)
    # faldón de 70 cm en el borde de la caja: tapa cualquier rendija con la malla de terreno.py
    r = np.array(rect(CAJA, 2.0))
    y = D.altura(r[:, 0], r[:, 1])
    m = len(r)
    V = np.concatenate([np.stack([r[:, 0], y - 0.02, r[:, 1]], 1), np.stack([r[:, 0], y - 0.7, r[:, 1]], 1)])
    T = [t for i in range(m) for t in ((i, (i + 1) % m, m + i), ((i + 1) % m, m + (i + 1) % m, m + i))]
    T = np.array(T + [t[::-1] for t in T])
    n, pe = _normal(D, V[:, 0], V[:, 2], 1.5)
    _emite(B, ctx, 'alb_sierra_cerca', V, T, n, _color(V[:, 0], V[:, 2], V[:, 1], pe))
    return len(F)


NA, NR = 240, 35                                          # rumbos y anillos de la sierra


def anillo_cero(A):
    """Puntos del límite de AMBITO vistos desde el centro a rumbos iguales, con las cuatro esquinas."""
    t = np.arange(NA) * 2 * math.pi / NA
    d = np.stack([np.sin(t), -np.cos(t)], 1)
    k = np.minimum(np.where(d[:, 0] > 0, A[2], -A[0]) / np.maximum(np.abs(d[:, 0]), 1e-9), np.where(d[:, 1] > 0, A[3], -A[1]) / np.maximum(np.abs(d[:, 1]), 1e-9))
    q = d * k[:, None]
    for x in (A[0], A[2]):
        for w in (A[1], A[3]):
            i = int(np.argmin(np.hypot(q[:, 0] - x, q[:, 1] - w)))
            q[i] = (x, w)
    return q


def sierra(B, ctx, cero):
    """De AMBITO a 9,8 km: rejilla polar que se pega a las crestas, sin los triángulos que no se ven desde ningún punto del pueblo."""
    D = ctx.datos
    R0 = np.hypot(cero[:, 0], cero[:, 1])
    dr = cero / R0[:, None]
    R1 = 9800.0
    f = np.linspace(0, 1, NR + 1)
    # radio de cada anillo: progresión geométrica desde el borde (rectangular) hasta el círculo de fuera
    g = lambda k: R0 * (R1 / R0) ** k  # noqa: E731
    P = np.zeros((NR + 1, NA, 3))
    for i, k in enumerate(f):
        r = g(k)
        if 0 < i < NR:                                                       # entre los puntos de su intervalo, la cresta
            K = np.linspace(k - 0.42 / NR, k + 0.42 / NR, 9)
            S = np.stack([g(q) for q in K])
            Y = D.altura_horizonte((S * dr[:, 0]).ravel(), (S * dr[:, 1]).ravel()).reshape(S.shape)
            e = (Y - 12.0) / S
            j = np.argmax(e, 0)
            ok = (j > 0) & (j < len(K) - 1)
            r = np.where(ok, S[j, np.arange(NA)], r)
        P[i, :, 0], P[i, :, 2] = r * dr[:, 0], r * dr[:, 1]
        P[i, :, 1] = D.altura_horizonte(P[i, :, 0], P[i, :, 2])
    # ¿se ve? desde azoteas y miradores repartidos por el pueblo
    vis = np.zeros((NR + 1, NA), bool)
    vis[:3] = True
    ojos = [(-95, -100), (0, -120), (90, -90), (-95, 20), (0, 0), (95, 20), (-60, 125), (20, 120), (90, 110)]
    s = np.linspace(0.03, 0.985, 34) ** 1.6
    for ox, oz in ojos:
        oy = float(D.altura(ox, oz)) + 11.0
        for i in range(3, NR + 1):
            Q = P[i]
            v = ~vis[i]
            if not v.any():
                continue
            q = Q[v]
            X = ox + (q[:, None, 0] - ox) * s
            Zz = oz + (q[:, None, 2] - oz) * s
            Y = oy + (q[:, None, 1] - oy) * s
            H = D.altura_horizonte(X.ravel(), Zz.ravel()).reshape(X.shape)
            L = np.hypot(q[:, 0] - ox, q[:, 2] - oz)[:, None]
            tapa = (H - Y > 2.0 + 0.004 * L * np.minimum(1, 4 * (1 - s))).any(1)
            vis[i, np.flatnonzero(v)[~tapa]] = True
    v = vis.copy()
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            w = np.roll(vis, dj, 1)
            if di:
                w = np.roll(w, di, 0)
                w[0 if di > 0 else -1] = False
            v |= w
    V = P.reshape(-1, 3)
    n, pe = _normal(D, V[:, 0], V[:, 2], np.maximum(3.0, np.hypot(V[:, 0], V[:, 2]) * 0.012))
    col = _color(V[:, 0], V[:, 2], V[:, 1], pe)
    ix = np.arange((NR + 1) * NA).reshape(NR + 1, NA)
    x0, z0, lado = MARCOS['alb_sierra_cerca']
    en = ((V[:, 0] > x0 + 4) & (V[:, 0] < x0 + lado - 4) & (V[:, 2] > z0 + 4) & (V[:, 2] < z0 + lado - 4)).reshape(NR + 1, NA)
    cerca, lejos = [], []
    for i in range(NR):
        c = np.roll(ix, -1, 1)
        a0, a1, b0, b1 = ix[i], c[i], ix[i + 1], c[i + 1]
        ok = v[i] | np.roll(v, -1, 1)[i] | v[i + 1] | np.roll(v, -1, 1)[i + 1]
        dentro = (en[i] & np.roll(en, -1, 1)[i] & en[i + 1] & np.roll(en, -1, 1)[i + 1]).all()
        # diagonal por el lado que menos dobla
        q = np.abs(V[a0, 1] - V[b1, 1]) < np.abs(V[a1, 1] - V[b0, 1])
        t = np.where(q[:, None], np.stack([a0, a1, b1, a0, b1, b0], 1), np.stack([a0, a1, b0, a1, b1, b0], 1)).reshape(-1, 2, 3)
        (cerca if dentro else lejos).append(t[ok].reshape(-1, 3)[:, ::-1])
    out = 0
    for nombre, t in (('alb_sierra_cerca', cerca), ('alb_sierra_lejos', lejos)):
        t = np.concatenate(t)
        w = V[t]
        up = np.cross(w[:, 1] - w[:, 0], w[:, 2] - w[:, 0])[:, 1]
        t[up < 0] = t[up < 0][:, ::-1]
        _emite(B, ctx, nombre, V, t, n, col)
        out += len(t)
    # faldón bajo el primer anillo
    m = NA
    q = np.concatenate([P[0], P[0] - (0, 1.5, 0)])
    T = [t for i in range(m) for t in ((i, (i + 1) % m, m + i), ((i + 1) % m, m + (i + 1) % m, m + i))]
    _emite(B, ctx, 'alb_sierra_cerca', q, np.array(T + [t[::-1] for t in T]), np.concatenate([n[:m], n[:m]]), np.concatenate([col[:m], col[:m]]))
    return out, float(vis.mean())


# ------------------------------------------------------------------------------------------------ arbolado
KIT = [('olive_tree_01', 4.55), ('olive_tree_02', 4.08), ('almond_tree_01', 4.47), ('almond_tree_02', 4.09), ('fig_tree_01', 4.42)]
ALTOS = [('pine_tree_01', 10.4), ('pine_tree_02', 7.6)]
MATAS = [((2, 0), (0.95, 0.95, 0.72)), ((3, 0), (0.92, 0.95, 0.70)), ((2, 1), (0.88, 0.95, 0.66)), ((3, 1), (0.98, 1.0, 0.70)), ((0, 2), (0.95, 0.9, 0.6)),
         ((1, 2), (0.80, 0.78, 0.55)), ((1, 3), (0.95, 0.9, 0.62))]


ADELFAS = [(69.3, 97.6, 2.3), (70.4, 98.6, 2.7), (71.6, 100.1, 2.5), (72.6, 101.9, 2.8), (73.6, 103.6, 2.4), (74.5, 105.6, 2.1), (72.9, 99.6, 2.6)]      # el ribazo de la rampa (016)


def _tarjetas(B, x, y, zz, alto, radio, r, n, tono=None, tronco=True, mata=None):
    """Copa con el atlas de follaje. Hasta 4: cartas cruzadas del alto del árbol; más: racimo de cartas pequeñas sobre un elipsoide."""
    (cx, cy), t = mata or r.choice(MATAS)
    k = r.uniform(0.75, 1.1)
    t = tono or t
    c = (min(1, t[0] * k), min(1, t[1] * k), min(1, t[2] * k), 1.0)
    u0, u1, v0, v1 = cx / 4 + 0.012, (cx + 1) / 4 - 0.012, 1 - (cy + 1) / 4 + 0.012, 1 - cy / 4 - 0.012
    base = y + (alto * 0.14 if alto > 3 and n > 4 else -0.08 * alto)
    g = r.uniform(0, math.pi)
    P, T, N, K = [], [], [], []
    for i in range(n):
        a = g + (math.pi * i / n + r.uniform(-0.15, 0.15) if n < 5 else 2.4 * i)
        e = np.array((math.cos(a), 0.0, math.sin(a)))
        if n < 5:
            O = np.array((x + r.uniform(-0.2, 0.2) * radio, 0.0, zz + r.uniform(-0.2, 0.2) * radio))
            s, y0, y1 = radio * r.uniform(1.05, 1.3), base - 0.1, y + alto * r.uniform(1.0, 1.12)
            up = np.array((0.0, 1.0, 0.0))
        else:                                                                # reparto en espiral por el elipsoide
            f = 1 - 2 * (i + 0.5) / n
            m = math.sqrt(1 - f * f) * (0.5 if n <= 10 else r.uniform(0.30, 0.66))
            O = np.array((x - e[2] * radio * m, 0.0, zz + e[0] * radio * m))
            s = min(2.4, max(radio * 0.72, alto * 0.17)) * r.uniform(0.85, 1.15) * (8.0 / max(8, n)) ** 0.36
            cy_ = base + (alto * 1.02 - (base - y)) * (0.5 + 0.42 * f)
            y0, y1 = cy_ - s, cy_ + s
            up = np.array((e[2] * 0.35 * f, 1.0, -e[0] * 0.35 * f))          # las de arriba se tumban un poco
            if n > 10:                                                       # y giradas en su plano: que no se vea la misma mata de pie en todas
                # unas van arrimadas a la copa y otras la cruzan, y ninguna del mismo tamaño: todas de cara parecían palas de chumbera
                w = r.uniform(-.9, .9)
                e = np.array((e[0] * math.cos(w) - e[2] * math.sin(w), 0.0, e[0] * math.sin(w) + e[2] * math.cos(w)))
                s *= r.uniform(.82, 1.2)
                w = r.uniform(-1.2, 1.2)
                e, up = e * math.cos(w) + up * math.sin(w), up * math.cos(w) - e * math.sin(w)
                P.append([O + (0, cy_, 0) - e * s - up * s, O + (0, cy_, 0) + e * s - up * s, O + (0, cy_, 0) + e * s + up * s, O + (0, cy_, 0) - e * s + up * s])
                T.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)] if r.random() < 0.5 else [(u1, v0), (u0, v0), (u0, v1), (u1, v1)])
                # normal y sombra por esquina, según dónde cae en la copa entera: la luz pasa de una carta a otra sin que se dibuje cada una
                cc = np.array((x, base + (alto * 1.02 - (base - y)) * 0.5, zz))
                q = (np.array(P[-1]) - cc) / np.array((max(.1, radio), max(.1, alto * .46), max(.1, radio)))
                N.append(q + (0, .30, 0))
                m = np.linalg.norm(q, axis=1)
                K.append(np.clip(.34 + .34 * m + .30 * q[:, 1], .30, 1.0) * r.uniform(.86, 1.08))
                continue
        A, C_, H = O - e * s, O + e * s, up * (y1 - y0)
        A[1], C_[1] = y0, y0
        P.append([A, C_, C_ + H, A + H])
        T.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)] if r.random() < 0.5 else [(u1, v0), (u0, v0), (u0, v1), (u1, v1)])
        q = lambda w, k_: np.array((w[0], k_, w[2]))  # noqa: E731
        o = (O - (x, 0, zz)) / max(0.1, radio)
        k0, k1 = (0.15, 0.3) if n == 2 and alto > 1.5 else (1.1, 1.9) if n < 5 else (0.6, 1.4)
        N.append([q(-e * 0.6 + o, k0), q(e * 0.6 + o, k0), q(e * 0.4 + o, k1), q(-e * 0.4 + o, k1)])
    N = np.array(N)
    N /= np.maximum(1e-6, np.linalg.norm(N, axis=2, keepdims=True))
    if K:
        c = np.concatenate([np.minimum(1, np.array(K)[..., None] * 1.42 * np.array(c[:3])), np.ones((len(K), 4, 1))], 2)
    P, T = np.array(P), np.array(T)
    F = np.cross(P[:, 1] - P[:, 0], P[:, 3] - P[:, 0])
    if n > 2 or alto < 1.5:
        # el follaje es de dos caras y por detrás el motor da la vuelta a la normal: la copa quedaría iluminada desde abajo, negra. Van dos
        # cartas opuestas a 3 cm, las dos con la normal buena; desde cada lado se ve la suya
        f = 0.015 * F / np.linalg.norm(F, axis=1, keepdims=True)
        P = np.concatenate([P + f[:, None], (P - f[:, None])[:, ::-1]])
        T, N, F = np.concatenate([T, T[:, ::-1]]), np.concatenate([N, N[:, ::-1]]), np.concatenate([F, -F])
        if K:
            c = np.concatenate([c, c[:, ::-1]])
    z.quads(B, 'foliage', P, T, F, c, 'nb', N, _celda(x, zz))
    if tronco and alto > 2.6 and n > 4:
        z.tubo(B, 'flat', [(x, y - 0.2, zz), (x + r.uniform(-0.1, 0.1), y + alto * 0.5, zz)], 0.05 + 0.016 * alto, 5, (0.09, 0.07, 0.05, 0.95), 'nb', _celda(x, zz))


def arbolado(B, ctx):
    D = ctx.datos
    A = D.arboles()
    ajenas = [q['anillo'] for q in ctx.zonas_suelo if q.get('modulo') not in ('terreno', 'entorno')]
    calles = np.array([(p[0], p[1]) for t in D.tramos().values() for p in t.eje])
    partes = [(p, np.array(p.anillos[0])) for p in D.partes()]
    caj = np.array([(*q.min(0), *q.max(0)) for _, q in partes])
    n = kit = 0
    # los del kit (con tronco y hojas de verdad) se gastan en los que quedan más cerca de la calle
    A = sorted(A, key=lambda a: float(np.hypot(calles[:, 0] - a['x'], calles[:, 1] - a['z']).min()))
    for a in A:
        x, zz, y, h, R = a['x'], a['z'], a['y'], a['alto'], a['radio']
        d = float(_fuera_de(D.ZONA, x, zz))
        k = np.flatnonzero((caj[:, 0] - 0.6 < x) & (x < caj[:, 2] + 0.6) & (caj[:, 1] - 0.6 < zz) & (zz < caj[:, 3] + 0.6))
        if any(b.dentro_anillos(partes[i][0].anillos, x, zz) for i in k) or any(b.dentro_anillos([q], x, zz) for q in ajenas):
            continue
        cerca = float(np.hypot(calles[:, 0] - x, calles[:, 1] - zz).min())
        if cerca < 4.2 and d < 14 and h > 3:                                  # la copa no puede quedar a la altura de los ojos de quien pasa: se aparta
            c_ = calles[int(np.hypot(calles[:, 0] - x, calles[:, 1] - zz).argmin())]
            g_ = 4.2 / max(cerca, 0.3)
            q = (float(c_[0] + (x - c_[0]) * g_), float(c_[1] + (zz - c_[1]) * g_))
            if cerca < 0.3 or any(_seg(w, *q) < 1.8 or b.dentro_anillos(p.anillos, *q) for p, w in partes if min(math.dist(q, v) for v in w) < 14):
                continue
            (x, zz), cerca = q, 4.2
        if cerca < 1.6 and d < 40:                                           # en medio de la calle: un toldo, un cable o un coche
            continue
        r = b.azar('arbol', round(x, 1), round(zz, 1))
        R = max(R, 0.28 * h)
        if d < 14 and cerca < 24 and h > 1.8 and kit < 80 and min((_seg(partes[i][1], x, zz) for i in k), default=9) > (1.3 if h < 5 else 2.0):
            pid, H = r.choice(ALTOS) if h > 7.5 and cerca > 5 else r.choice(KIT)
            if ctx.prop(pid, x, zz, r.uniform(0, 6.28), escala=min(1.35, max(0.55, h / H))) is not False:
                kit += 1
                continue
        y = float(D.altura(x, zz))
        _tarjetas(B, x, y, zz, h, R, r, (44 if h > 9 and cerca < 40 else 26 if h > 3 else 16) if d < 12 else 14 if d < 30 else 3 if d < 50 else 2)
        n += 1
    return n, kit


def adelfas(B, ctx):
    for x, zz, h in ADELFAS:
        r = b.azar('adelfa', x)
        for k in range(2):                       # dos matas que se cruzan: sale de varios pies
            _tarjetas(B, x + r.uniform(-.35, .35), float(ctx.suelo(x, zz)), zz + r.uniform(-.35, .35), h * r.uniform(.85, 1.05), h * .46, r, 12, mata=((2, 2), (1.0, 1.0, 1.0)), tronco=False)


def matorral(B, ctx):
    """Esparto, bolinas y matas bajas en las laderas de alrededor, por manchas (el LiDAR solo trae copas de más de 2 m)."""
    D = ctx.datos
    Z = [q for q in D.zonas_suelo(campo=True) if q.tipo in ('campo', 'talud')]
    B0 = (-165.0, -195.0, 165.0, 195.0)
    n = 0
    for q in Z:
        r = np.array([p[:2] for p in q.anillos[0]])
        x0, z0, x1, z1 = max(r[:, 0].min(), B0[0]), max(r[:, 1].min(), B0[1]), min(r[:, 0].max(), B0[2]), min(r[:, 1].max(), B0[3])
        if x1 <= x0 or z1 <= z0:
            continue
        rnd = np.random.default_rng(b.azar('matorral', q.id).randrange(1 << 30))
        k = int((x1 - x0) * (z1 - z0) / 27.0)
        X, Y = rnd.uniform(x0, x1, k), rnd.uniform(z0, z1, k)
        m = b.dentro_anillos(q.anillos, X, Y) if k else np.zeros(0, bool)
        X, Y = X[m], Y[m]
        if not len(X):
            continue
        d = _fuera_de(D.ZONA, X, Y)
        p = np.clip((_ruido(X, Y, 14.0, 21) * 0.6 + _ruido(X, Y, 45.0, 22) * 0.6 - 0.36) * 1.9, 0, 1) * np.clip(1.15 - d / 75.0, 0.12, 1)
        s = np.array([(*a[:2], *c[:2]) for an in q.anillos for a, c in zip(an, an[1:] + an[:1])])
        from .terreno import dist_segmentos
        m = (rnd.random(len(X)) < p) & (dist_segmentos(X, Y, s) > 0.8)
        X, Y = X[m], Y[m]
        y = D.altura(X, Y)
        for x, h, zz in zip(X.tolist(), y.tolist(), Y.tolist()):
            t = b.azar('mata', round(x, 1), round(zz, 1))
            seco = t.random() < 0.55
            _tarjetas(B, x, h - 0.12, zz, t.uniform(0.45, 1.1), t.uniform(0.35, 0.8), t, 2, (1.0, 0.82, 0.42) if seco else (0.72, 0.75, 0.52), False)
            n += 1
    return n


def _seg(q, x, zz):
    return min(C._dist((x, zz), a, c) for a, c in zip(q, np.roll(q, -1, 0)))


def construir(B, ctx):
    D = ctx.datos
    t0 = B.tri_count
    n, c = casas_de_fuera(B, ctx)
    if getattr(ctx, 'solo_desgaste', False):         # make_wear.py: ni laderas ni sierra llevan desgaste, y piden Blender
        return
    t1 = B.tri_count
    m = casas_lejanas(B, ctx)
    t2 = B.tri_count
    cero = anillo_cero(D.AMBITO)
    laderas(B, ctx, cero)
    t3 = B.tri_count
    _, ve = sierra(B, ctx, cero)
    t4 = B.tri_count
    a, k = arbolado(B, ctx)
    ma = matorral(B, ctx)
    adelfas(B, ctx)
    print(f'[albanchez] entorno: {n} partes de fuera ({c} con detalle) {t1 - t0} tri; {m} casas lejanas {t2 - t1}; laderas {t3 - t2}; '
          f'sierra {t4 - t3} ({ve:.0%} a la vista); {a} copas y {ma} matas {B.tri_count - t4} y {k} árboles del kit')
