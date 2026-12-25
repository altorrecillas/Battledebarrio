"""Plaza de España: la plataforma de travertino con sus muretes ocres y barandillas, alcorques, farolas y calzada de alrededor; el
ayuntamiento con su arco de paso (plaza_ayto.py), la casa n.º 2 (plaza_casa2.py) y la fuente de ladrillo de la trasera (plaza_h12.py).

Planta medida con las fotos 007, 049 y 050 ajustadas a la vez (reproyección de 1 a 5 px) y contrastada con la ortofoto. Ejes de la plaza:
P = O + s·S + t·T, con s a lo largo (del campanario de la iglesia hacia el ESE) y t a lo ancho (hacia el SSO); s y t son x y z girados, así
que un contorno positivo en (s, t) lo es también en (x, z). El polígono de datos.py ('plaza_plataforma') está corrido metro y medio al SSO y
da 25 cm de más: aquí mandan `plano` y `cota`, y ctx.suelo queda corregido dentro de la zona para los módulos que vengan detrás.
"""
import math

import numpy as np

from lvl import geo

from . import base as b
from . import casas_piezas as z
from . import plaza_ayto as ay
from . import plaza_casa2 as c2
from . import plaza_h12 as h12
from . import plaza_piezas as pp

RESERVA = ay.PARTES | {c2.PARTE}
O, S, T = (-68.0, 66.0), (0.87047, 0.49222), (-0.49222, 0.87047)
EJE_T = T
RN, RS = 3.0, 3.45                                                        # radios de las esquinas del este y del oeste
TN, TS = -2.25, 6.70                                                      # ejes de los muretes del norte y del sur
GROSOR, ALTO, TAPA = 0.40, 0.45, 0.05
NEGRO = (0.022, 0.022, 0.024, 1)
# travertino ocre: con el doble de saturación, y la veta de pie, los muretes parecían de tablas de pino
OCRES = [(0.96, 0.78, 0.55), (0.90, 0.70, 0.47), (1.0, 0.86, 0.68), (0.80, 0.61, 0.42), (1.0, 0.92, 0.78), (0.70, 0.55, 0.40), (0.95, 0.79, 0.58), (0.86, 0.66, 0.45)]


def xz(s, t):
    return O[0] + s * S[0] + t * T[0], O[1] + s * S[1] + t * T[1]


def st(x, z_):
    dx, dz = np.asarray(x, float) - O[0], np.asarray(z_, float) - O[1]
    return dx * S[0] + dz * S[1], dx * T[0] + dz * T[1]


def plano(s, t):
    """Cota de la losa: sube 4,5 mm por metro hacia el este y 7 hacia el sur."""
    return 15.20 + 0.0045 * (s - 3) + 0.007 * (t - 2.2)


# ------------------------------------------------------------------------------------------------ contorno
# se recorre N (oeste a este), E, S (este a oeste) y O; φ = 0 en el lado largo y 90° en el corto
_TRAMOS = [('N', 20.0), ('NE', RN * math.pi / 2), ('E', 2.95), ('SE', RN * math.pi / 2), ('S', 20.0), ('SO', RS * math.pi / 2), ('O', 2.05), ('NO', RS * math.pi / 2)]
_INI = {k: sum(v for _, v in _TRAMOS[:i]) for i, (k, _) in enumerate(_TRAMOS)}
LARGO = sum(v for _, v in _TRAMOS)


def L_(lado, q):
    """Distancia recorrida hasta un punto dado por su lado y su s, su t o su φ en grados."""
    return _INI[lado] + {'N': lambda: q - 6.9, 'NE': lambda: RN * math.radians(q), 'E': lambda: q - 0.75, 'SE': lambda: RN * math.radians(90 - q),
                         'S': lambda: 26.9 - q, 'SO': lambda: RS * math.radians(q), 'O': lambda: 3.25 - q, 'NO': lambda: RS * math.radians(90 - q)}[lado]()


def eje(L, d=0.0):
    """Punto (s, t) del eje de los muretes a la distancia L, separado d hacia fuera, y la normal hacia fuera."""
    L %= LARGO
    for k, v in _TRAMOS:
        if L <= v + 1e-9:
            break
        L -= v
    if k == 'N':
        p, n = (6.9 + L, TN), (0, -1)
    elif k == 'E':
        p, n = (29.9, 0.75 + L), (1, 0)
    elif k == 'S':
        p, n = (26.9 - L, TS), (0, 1)
    elif k == 'O':
        p, n = (3.45, 3.25 - L), (-1, 0)
    else:
        a = L / (RN if k in ('NE', 'SE') else RS)
        c, r, n = {'NE': ((26.9, 0.75), RN, (math.sin(a), -math.cos(a))), 'SE': ((26.9, 3.70), RN, (math.cos(a), math.sin(a))),
                   'SO': ((6.9, 3.25), RS, (-math.sin(a), math.cos(a))), 'NO': ((6.9, 1.20), RS, (-math.cos(a), -math.sin(a)))}[k]
        p = (c[0] + r * n[0], c[1] + r * n[1])
    return (p[0] + d * n[0], p[1] + d * n[1]), n


def _paso(L0, L1, paso):
    """Cortes de L0 a L1 pasando por los empalmes de recta y curva."""
    L1 = L1 if L1 > L0 else L1 + LARGO
    k = sorted({L0, L1} | {v + n * LARGO for v in _INI.values() for n in (0, 1) if L0 + 0.02 < v + n * LARGO < L1 - 0.02})
    out = []
    for a, c in zip(k, k[1:]):
        m = max(1, int((c - a) / paso + 0.5))
        out += [a + (c - a) * i / m for i in range(m)]
    return out + [L1]


# muretes: (desde, hasta, lo que hay en cada extremo: 'paso' abierto o 'arbol')
MUROS = [(L_('NO', 82), L_('NO', 46), 'paso', 'arbol'), (L_('NO', 24), L_('N', 14.22), 'arbol', 'paso'), (L_('N', 17.18), L_('N', 21.70), 'arbol', 'arbol'),
         (L_('N', 23.18), L_('NE', 12), 'arbol', 'arbol'), (L_('NE', 38), L_('E', 1.40), 'arbol', 'paso'), (L_('E', 3.55), L_('SE', 5), 'paso', 'arbol'),
         (L_('S', 25.76), L_('S', 20.79), 'arbol', 'arbol'), (L_('S', 19.26), L_('S', 16.50), 'arbol', 'paso'), (L_('S', 13.41), L_('SO', 16), 'arbol', 'arbol'),
         (L_('SO', 38), L_('SO', 88), 'arbol', 'paso')]
PASOS = [(L_('N', 14.22), L_('N', 15.70)), (L_('E', 1.40), L_('E', 3.55)), (L_('S', 16.50), L_('S', 14.82)), (L_('SO', 88), L_('NO', 82))]
# alcorques: (centro del cajón a lo largo, medio largo, árbol, dónde sale el tronco (s, t), escala, giro)
ARBOLES = [(L_('NO', 35), 0.68, 'plaza_tree_01', (4.75, -1.62), 1.03, 0.6), (L_('N', 16.44), 0.71, 'plaza_tree_01', (16.45, -2.28), 1.16, 2.3),
           (L_('N', 22.44), 0.71, 'plaza_tree_01', (22.5, -2.25), 1.10, 4.0), (L_('NE', 25), 0.68, 'plaza_tree_01', (28.18, -1.98), 1.08, 5.1),
           (L_('S', 26.42), 0.64, 'plaza_tree_02', (26.45, 6.62), 0.93, 0.9), (L_('S', 20.02), 0.74, 'plaza_tree_02', (20.1, 6.66), 1.02, 2.7),
           (L_('S', 14.13), 0.70, 'plaza_tree_02', (14.2, 6.66), 1.06, 3.9), (L_('SO', 27), 0.66, 'plaza_tree_02', (5.32, 6.22), 1.10, 5.6)]
FAROLAS = [(8.8, -1.70), (8.6, 6.15), (24.9, -1.70), (25.35, 6.15)]
PAPELERAS = [(17.55, -1.62, 0.0), (18.95, 6.12, math.pi)]
_OSM = [(4.62, 0.26), (6.62, -0.88), (26.86, -0.83), (28.52, -0.74), (30.17, 0.16), (31.43, 1.98), (31.76, 3.97), (31.36, 5.92), (30.15, 7.63), (28.77, 8.65), (26.79, 9.19),
        (6.83, 9.23), (5.15, 8.91), (3.8, 7.73), (2.82, 6.21), (2.31, 4.09), (2.67, 2.28), (3.76, 0.97)]


def _casco(P):
    P = sorted(set(P))
    def media(Q):  # noqa: E306
        h = []
        for p in Q:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return media(P) + media(P[::-1])


def _anillo():
    """Suelo que pone este módulo: la plataforma con 55 cm de calzada y, dentro de él, todo el polígono corrido de datos.py."""
    c = (17.0, 4.2)
    pts = [eje(L, 0.75)[0] for L in _paso(0, LARGO, 1.2)]
    for s, t in _OSM:
        d = math.hypot(s - c[0], t - c[1])
        pts.append((s + (s - c[0]) / d * 0.35, t + (t - c[1]) / d * 0.35 + (0.3 if t > 5 else 0.0)))
    q = _casco([(round(s, 2), round(t, 2)) for s, t in pts])
    r = [q[0]]                                                            # sin lados de menos de 70 cm
    for p in q[1:]:
        if math.dist(p, r[-1]) > 0.7:
            r.append(p)
    return [tuple(round(v, 3) for v in xz(*p)) for p in r]


ANILLO = _anillo()
ZONAS_SUELO = [dict(id='plaza_espana', anillo=ANILLO)]
BORDE = [eje(L, GROSOR / 2 - 0.005)[0] for L in _paso(0, LARGO, 0.31)[:-1]]                   # canto de la losa, bajo la cara de fuera del murete
RAMPA = [(30.095, 1.22), (31.22, 1.22), (31.22, 3.73), (30.095, 3.73)]


def _dist_pasos(s, t):
    """Distancia al canto de los pasos del sur y del oeste, donde la calzada sube hasta enrasar con la losa."""
    d = np.full(np.shape(s), 99.0)
    for k in (2, 3):
        P = [eje(L, GROSOR / 2)[0] for L in _paso(*PASOS[k], 0.5)]
        for (a0, a1), (c0, c1) in zip(P, P[1:]):
            e = (c0 - a0, c1 - a1)
            w = np.clip(((s - a0) * e[0] + (t - a1) * e[1]) / (e[0] ** 2 + e[1] ** 2), 0, 1)
            d = np.minimum(d, np.hypot(s - a0 - w * e[0], t - a1 - w * e[1]))
    return d


class _Cota:
    """Cota real dentro de la zona: calzada, losa y rampa del este."""

    def __init__(self, D):
        self.D = D

    def calle(self, x, z_):
        x, z_ = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z_, float))
        y = np.asarray(self.D.altura_zona('plaza', x, z_), float)
        s, t = st(x, z_)
        w = np.clip(1 - _dist_pasos(s, t) / 0.85, 0, 1)
        w = w * w * (3 - 2 * w)
        e = self.borde(x, z_)
        w = w * np.clip(e / 0.25, 0, 1)                                   # en el límite de la zona manda la cota común
        return y * (1 - w) + np.maximum(y, plano(s, t) - 0.008) * w

    def borde(self, x, z_):
        from .terreno import dist_segmentos
        return dist_segmentos(np.asarray(x, float), np.asarray(z_, float), np.array([(*a, *c) for a, c in zip(ANILLO, ANILLO[1:] + ANILLO[:1])]))

    def __call__(self, x, z_):
        x, z_ = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z_, float))
        s, t = st(x, z_)
        y = self.calle(x, z_)
        r = (s > RAMPA[0][0]) & (s < RAMPA[1][0]) & (t > RAMPA[0][1]) & (t < RAMPA[2][1])
        k = np.clip((s - RAMPA[0][0]) / (RAMPA[1][0] - RAMPA[0][0]), 0, 1)
        y = np.where(r, plano(s, t) * (1 - k) + (y + 0.004) * k, y)
        return np.where(b.dentro_anillos([BORDE], s, t), plano(s, t), y)


def corrige_suelo(ctx):
    """ctx.suelo pasa a dar la cota real dentro de la zona. Vale para puntos sueltos y para arrays."""
    cota, antes = _Cota(ctx.datos), ctx.suelo

    def suelo(x, z_):
        y = antes(x, z_)
        X, Z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z_, float))
        X, Z = np.broadcast_arrays(X, Z)
        m = b.dentro_anillos([ANILLO], X, Z)
        if not m.any():
            return y
        out = np.array(np.broadcast_to(np.asarray(y, float), X.shape), float)
        out[m] = cota(X[m], Z[m])
        return float(out[0]) if np.ndim(x) == 0 and np.ndim(z_) == 0 else out
    ctx.suelo = suelo
    return cota


# ------------------------------------------------------------------------------------------------ suelos
TONOS = [(1.0, 0.90, 0.79), (0.93, 0.80, 0.69), (1.0, 0.94, 0.86), (0.84, 0.69, 0.57), (0.97, 0.85, 0.71), (0.92, 0.82, 0.76), (0.88, 0.75, 0.62), (1.0, 0.88, 0.74)]


def losa(B):
    """El travertino, losa a losa: cada una coincide con una pieza de la textura (hiladas de 30 cm, a matajunta) y lleva su tono."""
    from .terreno import emite
    r = b.azar('losa plaza')
    P, T, UV, C = [], [], [], []
    t0 = -2.05                                                            # arranque de una hilada: la cara de dentro del murete norte
    s0, s1 = min(p[0] for p in BORDE), max(p[0] for p in BORDE)
    t1 = max(p[1] for p in BORDE)
    k = math.floor((min(p[1] for p in BORDE) - t0) / 0.3)
    while t0 + k * 0.3 < t1:
        a, c = t0 + k * 0.3, t0 + (k + 1) * 0.3
        fila = pp._LLAGAS[(-k - 1) % 13]                                  # v = −(t − t0): la hilada k cae en la −k−1 de la textura
        n = math.floor(s0 / 3.9) - 1
        cortes = [n * 3.9 + q for n in range(n, int(s1 / 3.9) + 2) for q in fila]
        for x0, x1 in zip(cortes, cortes[1:]):
            # a tope: la junta es la de la textura. Con rendija de verdad, el lecho sale negro del horno y a un metro parece rotulador
            q = _recorta([(x0, a), (x1, a), (x1, c), (x0, c)], BORDE)
            if len(q) < 3 or abs(pp._area(q)) < 4e-4:
                continue
            base, f = r.choice(TONOS), r.uniform(0.90, 1.0)
            h = len(P)
            for s, t in q:
                P.append((s, t))
                C.append([v * f for v in base])
                UV.append((s, -(t - t0)))
            T += [(h, h + i + 1, h + i) for i in range(1, len(q) - 1)]
        k += 1
    A, C = np.array(P), np.array(C)
    X, Z = xz(A[:, 0], A[:, 1])
    m = 0.93 + 0.10 * _ruido(X, Z, 6.0, 5) + 0.06 * (_ruido(X, Z, 2.1, 6) - 0.5)
    E = np.array(BORDE)
    orilla = np.clip(1 - np.min(np.hypot(A[:, None, 0] - E[None, :, 0], A[:, None, 1] - E[None, :, 1]), axis=1) / 1.1, 0, 1)
    C = C * (m * (1 - 0.16 * orilla))[:, None]
    N = np.array([0.0, 1.0, 0.0]) - 0.0045 * np.array([S[0], 0, S[1]]) - 0.007 * np.array([EJE_T[0], 0, EJE_T[1]])
    emite(B, 'alb_losa', 'lm', np.stack([X, plano(A[:, 0], A[:, 1]), Z], 1), np.array(T), np.array(UV), C, np.tile(N, (len(A), 1)), False)
    # lecho, 3 mm por debajo: tapa las rendijas de la triangulación
    pts, tris = b.triangula([BORDE])
    b.malla(B, 'alb_cal', [(xz(*p)[0], plano(*p) - 0.003, xz(*p)[1]) for p in pts], [q[::-1] for q in tris], pts, (0.30, 0.22, 0.15, 1), 'vc')


def _recorta(q, borde):
    """Polígono q recortado con un contorno convexo de área positiva."""
    x0, x1, y0, y1 = q[0][0], q[2][0], q[0][1], q[2][1]
    for (ax, ay), (bx, by) in zip(borde, borde[1:] + borde[:1]):
        ex, ey = bx - ax, by - ay
        d = lambda p: ex * (p[1] - ay) - ey * (p[0] - ax)  # noqa: B023,E731
        if min(d((x0, y0)), d((x1, y0)), d((x1, y1)), d((x0, y1))) >= 0:
            continue
        out = []
        for i, p in enumerate(q):
            o = q[i - 1]
            dp, do = d(p), d(o)
            if (dp >= 0) != (do >= 0):
                w = do / (do - dp)
                out.append((o[0] + (p[0] - o[0]) * w, o[1] + (p[1] - o[1]) * w))
            if dp >= 0:
                out.append(p)
        q = out
        if len(q) < 3:
            return []
    return q


def _ruido(x, z_, e, i):
    from .terreno import ruido
    return ruido(x, z_, e, i)


def calzada(B, ctx, cota):
    """El adoquín del perímetro, con la trama, el tono y las cotas de la zona vecina de terreno.py."""
    from .terreno import dist_segmentos, emite, parte_arista
    D = ctx.datos
    fuera = []
    for a, c in zip(ANILLO, ANILLO[1:] + ANILLO[:1]):
        fuera += parte_arista(a, c)
    dentro = [xz(*eje(L, GROSOR / 2 - 0.02)[0]) for L in _paso(0, LARGO, 0.62)[:-1]]
    g = 0.62
    q = np.array(fuera)
    X, Z = np.meshgrid(np.arange(q[:, 0].min(), q[:, 0].max(), g), np.arange(q[:, 1].min(), q[:, 1].max(), g))
    X, Z = X.ravel(), Z.ravel()
    m = b.dentro_anillos([fuera], X, Z) & ~b.dentro_anillos([dentro], X, Z)
    X, Z = X[m], Z[m]
    seg = np.array([(*a, *c) for r in (fuera, dentro) for a, c in zip(r, r[1:] + r[:1])])
    m = dist_segmentos(X, Z, seg) > 0.26
    P, t = b.triangula([fuera, dentro], list(zip(X[m].tolist(), Z[m].tolist())))
    A, t = np.array(P), np.array(t)[:, ::-1]
    f = lambda x, z_: cota.calle(x, z_)  # noqa: E731
    y = f(A[:, 0], A[:, 1])
    en_borde = cota.borde(A[:, 0], A[:, 1]) < 1e-3
    y[en_borde] = np.asarray(D.altura_zona('plaza', A[en_borde, 0], A[en_borde, 1]), float)
    d = 0.35
    h = lambda x, z_: np.asarray(D.altura_zona('plaza', x, z_), float)  # noqa: E731
    N = np.stack([h(A[:, 0] - d, A[:, 1]) - h(A[:, 0] + d, A[:, 1]), np.full(len(A), 2 * d), h(A[:, 0], A[:, 1] - d) - h(A[:, 0], A[:, 1] + d)], 1)
    N /= np.linalg.norm(N, axis=1)[:, None]
    e = np.asarray(D.tramos()['plaza_n'].eje, float)[:, :2]
    o, w = e[len(e) // 2], e[-1] - e[0]
    w = w / np.hypot(*w)
    dx, dz = A[:, 0] - o[0], A[:, 1] - o[1]
    uv = np.stack([-(dx * w[1] - dz * w[0]), dx * w[0] + dz * w[1]], 1)
    n1, n2 = _ruido(A[:, 0], A[:, 1], 5.5, 1), _ruido(A[:, 0], A[:, 1], 1.7, 2)
    C = (0.80 + 0.13 * n1 + 0.10 * (n2 - 0.5))[:, None] * np.array([1.12, 0.90, 0.78])
    pie = np.clip(1 - dist_segmentos(A[:, 0], A[:, 1], np.array([(*a, *c) for a, c in zip(dentro, dentro[1:] + dentro[:1])])) / 0.45, 0, 1) * np.clip(n1 * 1.5 - 0.1, 0, 1)
    C = C * (1 - pie[:, None] * np.array([0.30, 0.26, 0.30]))
    emite(B, 'alb_adoquin_rojo', 'lm', np.stack([A[:, 0], y, A[:, 1]], 1), t, uv, C, N, True)


def cantos(B, cota, celda):
    """Canto de la losa en los pasos (el del norte hace de escalón) y la rampa del este."""
    r = b.azar('cantos plaza')
    P, U, H, K = [], [], [], []
    for a, c in PASOS:
        Ls = _paso(a - 0.05, c + 0.05, 0.60)
        for L0, L1 in zip(Ls, Ls[1:]):
            (p, n), (q, _n) = eje(L0, GROSOR / 2 - 0.004), eje(L1, GROSOR / 2 - 0.004)
            A, C = xz(*p), xz(*q)
            ya, yc = plano(*p), plano(*q)
            lo = [float(v) - 0.08 for v in cota.calle(*zip(A, C))]
            P.append([(C[0], lo[1], C[1]), (A[0], lo[0], A[1]), (A[0], ya, A[1]), (C[0], yc, C[1])])
            u, v = pp.losa_uv(r, 0.6, 0.25)
            U.append([(u, v), (u + 0.6, v), (u + 0.6, v + 0.25), (u, v + 0.25)])
            H.append((n[0] * S[0] + n[1] * T[0], 0, n[0] * S[1] + n[1] * T[1]))
            K.append(pp.por((0.90, 0.80, 0.66), r.uniform(0.8, 1)))
    z.quads(B, 'alb_losa', P, U, H, np.array(K), 'vc', celda=celda)
    # rampa: losas al través, y sus dos costados
    s0, s1, t0, t1 = RAMPA[0][0], RAMPA[1][0], RAMPA[0][1], RAMPA[2][1]
    n = 9
    P, U, K = [], [], []
    arr = lambda t: plano(s0, t)  # noqa: E731
    aba = lambda t: float(cota.calle(*xz(s1, t))[0]) + 0.004  # noqa: E731
    pt = lambda s, t, y: (xz(s, t)[0], y, xz(s, t)[1])  # noqa: E731
    for i in range(n):
        a, c = t0 + (t1 - t0) * i / n, t0 + (t1 - t0) * (i + 1) / n
        for j in range(2):
            f0, f1 = j / 2, (j + 1) / 2
            en = lambda f, t: pt(s0 + (s1 - s0) * f, t, arr(t) * (1 - f) + aba(t) * f)  # noqa: E731
            P.append([en(f0, a), en(f1, a), en(f1, c), en(f0, c)])
            u, v = pp.losa_uv(r, 0.55, c - a)
            U.append([(u, v), (u + 0.55, v), (u + 0.55, v + c - a), (u, v + c - a)])
            K.append(pp.por((0.98, 0.93, 0.86), r.uniform(0.82, 1)))
    z.quads(B, 'alb_losa', P, U, (0, 1, 0), np.array(K), 'vc', celda=celda)
    for t, g in ((t0, -1), (t1, 1)):
        z.quads(B, 'alb_losa', [[pt(s0, t, arr(t) - 0.3), pt(s1, t, aba(t) - 0.12), pt(s1, t, aba(t)), pt(s0, t, arr(t))]], None, (T[0] * g, 0, T[1] * g), (0.80, 0.66, 0.50, 1), 'vc', celda=celda)


# ------------------------------------------------------------------------------------------------ muretes y barandillas
def _v(p, y):
    x, z_ = xz(*p)
    return (x, y, z_)


def _n3(n, y=0.0):
    return (n[0] * S[0] + n[1] * T[0], y, n[0] * S[1] + n[1] * T[1])


def murete(B, cota, i, L0, L1, e0, e1, celda):
    r = b.azar('murete', i)
    Ls = _paso(L0, L1, 0.305)
    g = GROSOR / 2
    P, U, H, K = [], [], [], []
    F, FH = [], []                                                        # fondo de las juntas

    def losa_(a, c, ya, yc, y0a, y0c, h):
        """placa vertical de a a c (en planta), con la veta de pie y una junta de 3 mm."""
        A, C = np.array(xz(*a)), np.array(xz(*c))
        ancho = float(np.hypot(*(C - A)))
        d = (C - A) / ancho
        A2, C2 = A + d * 0.0016, C - d * 0.0016
        k = r.uniform(-0.0012, 0.0014)
        q = lambda M, y: (M[0] + h[0] * k, y, M[1] + h[2] * k)  # noqa: E731
        P.append([q(A2, y0a), q(C2, y0c), q(C2, yc), q(A2, ya)])
        alto = max(ya - y0a, yc - y0c)
        q_ = max(pp.LOSAS, key=lambda k_: k_[2] - (0.2 * r.random() if k_[2] > alto + 0.05 else 0))       # una sola piedra por placa: si es más corta que la placa, se estira
        alto = min(alto, q_[2] - 0.04)
        u, v = q_[0] + 0.015 + r.random() * max(0.0, q_[2] - alto - 0.04), q_[1] + 0.008 + r.random() * max(0.0, 0.284 - min(0.275, ancho))
        w = min(0.275, ancho)
        U.append([(u, v), (u, v + w), (u + alto, v + w), (u + alto, v)])
        H.append(h)
        t = r.choice(OCRES)
        f = r.uniform(0.80, 1.0)
        K.append((t[0] * f, t[1] * f, t[2] * f, 1))
        F.append([(A[0] - h[0] * 0.004, y0a, A[1] - h[2] * 0.004), (C[0] - h[0] * 0.004, y0c, C[1] - h[2] * 0.004), (C[0] - h[0] * 0.004, yc, C[1] - h[2] * 0.004), (A[0] - h[0] * 0.004, ya, A[1] - h[2] * 0.004)])
        FH.append(h)

    for a, c in zip(Ls, Ls[1:]):
        for d in (g, -g):
            (p, n), (q, m) = eje(a, d), eje(c, d)
            h = _n3(((n[0] + m[0]) * math.copysign(0.5, d), (n[1] + m[1]) * math.copysign(0.5, d)))
            if d > 0:
                y0 = [float(v) - 0.12 for v in cota.calle(*zip(xz(*p), xz(*q)))]
            else:
                y0 = [plano(*p) - 0.02, plano(*q) - 0.02]
            losa_(p, q, plano(*p) + ALTO + 0.03, plano(*q) + ALTO + 0.03, y0[0], y0[1], h)      # hasta dentro de la albardilla: a ras quedaba una rendija
    for L, s in ((L0, -1), (L1, 1)):                                      # testas
        (p, n), (q, _) = eje(L, g), eje(L, -g)
        t = _n3((-n[1] * s, n[0] * s))
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        for a, c in ((p, m), (m, q)):
            losa_(a, c, plano(*a) + ALTO + 0.03, plano(*c) + ALTO + 0.03, plano(*a) - 0.25, plano(*c) - 0.25, t)
    z.quads(B, 'alb_losa', P, U, H, np.array(K), 'vc', celda=celda)
    z.quads(B, 'alb_cal', F, None, FH, (0.27, 0.19, 0.12, 1), 'vc', celda=celda)
    # albardilla: piezas de 60 cm, cantos matados
    Lt = _paso(L0 - 0.025, L1 + 0.025, 0.60)
    P, U, H, K = [], [], [], []
    e, ch = g + 0.03, 0.007
    for a, c in zip(Lt, Lt[1:]):
        a, c = a + 0.0015, c - 0.0015
        f = r.uniform(0.86, 1.0)
        t = r.choice(OCRES[2:5:2] + [(1, 0.92, 0.80), (0.97, 0.87, 0.71)])
        kk = (t[0] * f, t[1] * f, t[2] * f, 1)
        u, v = pp.losa_uv(r, min(c - a, 0.6), 0.28)
        n0, n1 = eje(a)[1], eje(c)[1]
        nm = ((n0[0] + n1[0]) / 2, (n0[1] + n1[1]) / 2)
        en = lambda L, d, h_: _v(eje(L, d)[0], plano(*eje(L)[0]) + ALTO + h_)  # noqa: E731
        W = 0.285 / (2 * e)
        for d0, h0, d1, h1, hh in ((-e, 0.0, -e, TAPA - ch, _n3((-nm[0], -nm[1]))), (-e, TAPA - ch, -e + ch, TAPA, _n3((-nm[0], -nm[1]), 1)), (-e + ch, TAPA, e - ch, TAPA, (0, 1, 0)),
                                   (e - ch, TAPA, e, TAPA - ch, _n3(nm, 1)), (e, TAPA - ch, e, 0.0, _n3(nm)), (e, 0.0, g - 0.01, 0.0, (0, -1, 0)), (-g + 0.01, 0.0, -e, 0.0, (0, -1, 0))):
            P.append([en(a, d0, h0), en(c, d0, h0), en(c, d1, h1), en(a, d1, h1)])
            v0, v1 = v + (d0 + e) * W + h0 * 0.2, v + (d1 + e) * W + h1 * 0.2
            l_ = min(c - a, 0.6)
            U.append([(u, v0), (u + l_, v0), (u + l_, v1), (u, v1)])
            H.append(hh)
            K.append(kk if hh[1] > -0.5 else tuple(x * 0.6 for x in kk[:3]) + (1,))
        for L, s in ((a, -1), (c, 1)):
            if min(abs(L - Lt[0]), abs(L - Lt[-1])) < 0.01:
                n = eje(L)[1]
                P.append([en(L, -e, 0), en(L, e, 0), en(L, e, TAPA - ch / 2), en(L, -e, TAPA - ch / 2)])
                U.append([(u, v), (u + 0.4, v), (u + 0.4, v + 0.05), (u, v + 0.05)])
                H.append(_n3((-n[1] * s, n[0] * s)))
                K.append(kk)
    z.quads(B, 'alb_losa', P, U, H, np.array(K), 'vc', celda=celda)
    # alb_losa es material de suelo: colisiona solo y no da sombra. La sombra la da un núcleo enfoscado bajo la albardilla
    for a, c in zip(Lt, Lt[1:]):
        z.quads(B, 'alb_cal', [[en(a, -g + 0.01, -0.004), en(c, -g + 0.01, -0.004), en(c, g - 0.01, -0.004), en(a, g - 0.01, -0.004)]], None, (0, 1, 0), (0.27, 0.19, 0.12, 1), 'vc', celda=celda)
    _barandilla(B, r, L0 + (0.12 if e0 == 'paso' else 0.35), L1 - (0.12 if e1 == 'paso' else 0.35), celda)


def _barandilla(B, r, L0, L1, celda):
    """Pletinas negras: pasamanos de 5 × 2 cm y tres corridas, postes cada metro y medio y testero doble."""
    d = 0.07
    en = lambda L, h, w=0.0: np.array(_v(eje(L, d + w)[0], plano(*eje(L)[0]) + ALTO + TAPA + h))  # noqa: E731
    Ls = _paso(L0, L1, 0.45)
    Ls = [Ls[0]] + [L for i, L in enumerate(Ls[1:-1]) if _curvo(L) or i % 4 == 3 or any(abs(L % LARGO - v) < 0.01 for v in _INI.values())] + [Ls[-1]]
    P, H = [], []
    col = NEGRO

    def pletina(h, ancho, alto, caras):
        a, k = ancho / 2, alto / 2
        for L, M in zip(Ls, Ls[1:]):
            n0, n1 = eje(L)[1], eje(M)[1]
            n = ((n0[0] + n1[0]) / 2, (n0[1] + n1[1]) / 2)
            for c, (w0, h0, w1, h1, hh) in dict(t=(-a, k, a, k, (0, 1, 0)), b=(-a, -k, a, -k, (0, -1, 0)), f=(a, -k, a, k, _n3(n)), k=(-a, -k, -a, k, _n3((-n[0], -n[1])))).items():
                if c in caras:
                    P.append([en(L, h + h0, w0), en(M, h + h0, w0), en(M, h + h1, w1), en(L, h + h1, w1)])
                    H.append(hh)
    pletina(0.51, 0.05, 0.02, 'tbfk')
    for h in (0.09, 0.23, 0.37):
        pletina(h, 0.010, 0.034, 'tbfk')

    def poste(L, h1, ancho=0.036, grueso=0.012):
        n = eje(L)[1]
        t = (-n[1], n[0])
        for s, w, hh in ((1, 0, t), (-1, 0, (-t[0], -t[1]))):
            q = en(L + s * grueso / 2, 0), en(L + s * grueso / 2, h1)
            o = np.array(_n3(n)) * ancho / 2
            P.append([q[0] - o, q[0] + o, q[1] + o, q[1] - o])
            H.append(_n3(hh))
        for s in (1, -1):
            o = np.array(_n3(n)) * ancho / 2 * s
            P.append([en(L - grueso / 2, 0) + o, en(L + grueso / 2, 0) + o, en(L + grueso / 2, h1) + o, en(L - grueso / 2, h1) + o])
            H.append(_n3((n[0] * s, n[1] * s)))
        # placa de anclaje
        a = 0.032
        o = np.array(_n3(n)) * a
        P.append([en(L - a, 0.006) - o, en(L + a, 0.006) - o, en(L + a, 0.006) + o, en(L - a, 0.006) + o])
        H.append((0, 1, 0))
    n = max(1, int((L1 - L0 - 0.2) / 1.5 + 0.5))
    for i in range(n + 1):
        poste(L0 + 0.10 + (L1 - L0 - 0.2) * i / n, 0.50)
    for L in (L0, L1):
        poste(L, 0.52, 0.05, 0.02)
    z.quads(B, 'iron', P, None, H, col, 'vc', celda=celda)
    # colisión: una hoja
    Lc = _paso(L0, L1, 1.2)
    V = [tuple(en(L, h)) for L in Lc for h in (0.0, 0.52)]
    b.col_tris(B, V, [t for i in range(0, len(V) - 2, 2) for t in ((i, i + 2, i + 3), (i, i + 3, i + 1))], 'metal')


def _curvo(L):
    n = eje(L)[1]
    return min(abs(n[0]), abs(n[1])) > 1e-6


# ------------------------------------------------------------------------------------------------ alcorques, farolas y papeleras
def alcorque(B, ctx, cota, i, L, a, arbol, tronco, escala, giro, celda):
    """Cajón de travertino a ras del murete, con su árido ocre apisonado y el tronco."""
    r = b.azar('alcorque', i)
    (c, n) = eje(L)
    t = (-n[1], n[0])
    en = lambda u, w: (c[0] + t[0] * u + n[0] * w, c[1] + t[1] * u + n[1] * w)  # noqa: E731
    w0, w1 = -0.80, 0.27                                                  # hacia la plaza y hacia la calle
    g, h = 0.14, 0.13
    y = lambda u, w, k=0.0: plano(*en(u, w)) + k  # noqa: E731
    P, U, H, K = [], [], [], []
    ext, int_ = [(-a, w0), (a, w0), (a, w1), (-a, w1)], [(-a + g, w0 + g), (a - g, w0 + g), (a - g, w1 - g), (-a + g, w1 - g)]
    for k in range(4):
        p, q, pi_, qi = ext[k], ext[(k + 1) % 4], int_[k], int_[(k + 1) % 4]
        m = 2
        d = (q[0] - p[0], q[1] - p[1])
        fuera = (d[1], -d[0])
        s = math.hypot(*d)
        hh = _n3(((t[0] * fuera[0] + n[0] * fuera[1]) / s, (t[1] * fuera[0] + n[1] * fuera[1]) / s))
        for j in range(m):
            e = lambda A, C, f: (A[0] + (C[0] - A[0]) * f, A[1] + (C[1] - A[1]) * f)  # noqa: E731
            f0, f1 = j / m + 0.002, (j + 1) / m - 0.002
            A, C, Ai, Ci = e(p, q, f0), e(p, q, f1), e(pi_, qi, f0), e(pi_, qi, f1)
            tt, ff = r.choice(OCRES), r.uniform(0.85, 1.0)
            kk = (tt[0] * ff, tt[1] * ff, tt[2] * ff, 1)
            ll = min(0.6, math.dist(A, C))
            u, v = pp.losa_uv(r, ll, 0.27)
            V = lambda q_, dy: _v(en(*q_), y(*q_, dy))  # noqa: E731
            P += [[V(A, h - 0.006), V(C, h - 0.006), V(Ci, h), V(Ai, h)], [V(A, -0.32), V(C, -0.32), V(C, h - 0.006), V(A, h - 0.006)], [V(Ai, 0.02), V(Ci, 0.02), V(Ci, h), V(Ai, h)]]
            U += [[(u, v), (u + ll, v), (u + ll, v + g), (u, v + g)], [(u, v), (u + ll, v), (u + ll, v + 0.26), (u, v + 0.26)], [(u, v), (u + ll, v), (u + ll, v + 0.11), (u, v + 0.11)]]
            H += [(0, 1, 0), hh, tuple(-x for x in hh)]
            K += [kk, kk, tuple(x * 0.75 for x in kk[:3]) + (1,)]
    z.quads(B, 'alb_losa', P, U, H, np.array(K), 'vc', celda=celda)
    # árido: montículo hacia el tronco
    q = st(*xz(*tronco))
    u0, v0 = (q[0] - c[0]) * t[0] + (q[1] - c[1]) * t[1], (q[0] - c[0]) * n[0] + (q[1] - c[1]) * n[1]
    m = 4
    G = [[(int_[0][0] + (int_[1][0] - int_[0][0]) * x / m, int_[0][1] + (int_[2][1] - int_[0][1]) * k / m) for x in range(m + 1)] for k in range(m + 1)]
    alt = lambda p: 0.075 + 0.05 * math.exp(-((p[0] - u0) ** 2 + (p[1] - v0) ** 2) / 0.05) + r.uniform(-0.008, 0.008) if abs(p[0]) < a - g - 0.01 else 0.07  # noqa: E731
    V = [_v(en(*p), y(*p, alt(p))) for f in G for p in f]
    F = [(k * (m + 1) + x, k * (m + 1) + x + 1, (k + 1) * (m + 1) + x + 1, (k + 1) * (m + 1) + x) for k in range(m) for x in range(m)]
    b.malla(B, 'alb_cal', V, [f[::-1] if _abajo(V, f) else f for f in F], [(v_[0], -v_[2]) for v_ in V], (0.33, 0.205, 0.105, 1), 'vc', True, celda=celda)
    for _ in range(3):                                                    # hojas caídas y alguna mata al pie
        u, w = r.uniform(-a + 0.42, a - 0.42), r.uniform(w0 + 0.42, w1 - 0.42)
        q, l_ = r.uniform(0, 6.28), 0.26
        Q = [(u + (p_ * math.cos(q) - v_ * math.sin(q)) * l_, w + (p_ * math.sin(q) + v_ * math.cos(q)) * l_) for p_, v_ in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        pp.calca(B, 'hojas_a', [_v(en(*k), y(*k, 0.090)) for k in Q], (0, 1, 0), (0.9, 0.66, 0.44, 1), celda)
    for _ in range(2):
        u, w = r.choice((-1, 1)) * (a - 0.22), r.uniform(w0 + 0.22, w1 - 0.22)
        x, z_ = xz(*en(u, w))
        B.kitprop('grass_tuft_01', (x, float(y(u, w, 0.075)), z_), r.uniform(0, 6.28), round(r.uniform(0.6, 0.95), 3))
    X, Z = xz(*tronco)
    ctx.prop(arbol, X, Z, giro, y=plano(*tronco) + 0.07, escala=escala)
    if arbol == 'plaza_tree_01':                                          # los ficus del lado norte son una bola cerrada: dos copas en la misma cepa
        ctx.prop(arbol, X, Z, giro + 2.1, y=plano(*tronco) + 0.02, escala=escala * 0.96)


def _abajo(V, f):
    p, q, s = (np.array(V[k]) for k in f[:3])
    return np.cross(q - p, s - p)[1] < 0


def farola(B, s, t, i, celda):
    """Fernandina de fundición: basa octogonal, balaustre, fuste acanalado y farol con su galería de palmetas y corona (3,5 m)."""
    x, z_ = xz(s, t)
    y = plano(s, t)
    g = 0.35 + i * 0.7
    tor = lambda perfil, seg, **k: pp.torno(B, k.pop('mat', 'iron'), (x, y, z_), perfil, seg, k.pop('color', NEGRO), celda, **k)  # noqa: E731
    B.obox('iron', (x, y, z_), (0.46, 0.012, 0.46), g, NEGRO, 'vc', 'frlkt')
    tor([(0.205, 0.012), (0.205, 0.07), (0.185, 0.085), (0.172, 0.10), (0.172, 0.13), (0.155, 0.16), (0.142, 0.42), (0.150, 0.44), (0.150, 0.47), (0.128, 0.50), (0.118, 0.56)], 8, giro=g + math.pi / 8, suave=False)
    tor([(0.10, 0.555), (0.116, 0.60), (0.120, 0.66), (0.112, 0.76), (0.088, 0.90), (0.074, 0.97), (0.074, 0.995), (0.104, 1.01), (0.104, 1.045), (0.078, 1.06), (0.078, 1.085), (0.096, 1.10), (0.096, 1.13), (0.066, 1.16)], 11)
    tor([(0.057, 1.16), (0.053, 1.45), (0.040, 2.50), (0.038, 2.55)], 16, estrias=0.13, giro=g)
    tor([(0.046, 2.54), (0.058, 2.555), (0.058, 2.575), (0.044, 2.59), (0.044, 2.61), (0.060, 2.64), (0.066, 2.68), (0.052, 2.70), (0.030, 2.72), (0.030, 2.78)], 8)
    pp.linterna(B, (x, y + 2.74, z_), g, celda)
    # colisión: prisma de cuatro caras hasta 2,7 m
    d3 = lambda a, r_, h: (x + r_ * math.cos(a), y + h, z_ - r_ * math.sin(a))  # noqa: E731
    for r_, h0, h1 in ((0.17, 0.0, 0.55), (0.09, 0.55, 2.7)):
        q = [d3(g + k * math.pi / 2, r_, h) for k in range(4) for h in (h0, h1)]
        b.col_tris(B, q, [v for k in range(4) for v in ((2 * k, 2 * ((k + 1) % 4), 2 * ((k + 1) % 4) + 1), (2 * k, 2 * ((k + 1) % 4) + 1, 2 * k + 1))], 'metal')


def papelera(B, s, t, giro, i, celda):
    """Cilindro de chapa gris basculante entre dos pletinas con pie."""
    x, z_ = xz(s, t)
    y = plano(s, t)
    a = math.atan2(-S[1], S[0]) + giro
    U = np.array((math.cos(a), 0, -math.sin(a)))
    W = np.array((-U[2], 0, U[0]))
    gris = (0.115, 0.125, 0.125, 1)
    o = np.array((x, y, z_))
    pp.torno(B, 'paint', o, [(0.150, 0.36), (0.168, 0.365), (0.170, 0.38), (0.170, 0.60), (0.174, 0.60), (0.174, 0.625), (0.170, 0.625), (0.170, 0.84), (0.176, 0.845), (0.176, 0.865), (0.162, 0.865), (0.160, 0.55)], 18, gris, celda)
    pp.torno(B, 'paint', o, [(0.160, 0.55), (0.001, 0.54)], 12, (0.02, 0.02, 0.02, 1), celda)
    P, H = [], []
    p = lambda u, v, w: tuple(o + U * u + np.array((0, v, 0)) + W * w)  # noqa: E731
    for k in (-1, 1):
        for u0, u1, v0, v1, w0, w1 in ((0.186, 0.198, 0.0, 0.88, -0.02, 0.02), (0.150, 0.235, 0.0, 0.008, -0.05, 0.05)):
            c = [(k * u0, k * u1)[::1], (v0, v1), (w0, w1)]
            (a0, a1), (b0, b1), (c0, c1) = c
            P += [[p(a0, b0, c1), p(a1, b0, c1), p(a1, b1, c1), p(a0, b1, c1)], [p(a0, b0, c0), p(a1, b0, c0), p(a1, b1, c0), p(a0, b1, c0)], [p(a1, b0, c0), p(a1, b0, c1), p(a1, b1, c1), p(a1, b1, c0)],
                  [p(a0, b0, c0), p(a0, b0, c1), p(a0, b1, c1), p(a0, b1, c0)], [p(a0, b1, c0), p(a1, b1, c0), p(a1, b1, c1), p(a0, b1, c1)]]
            H += [W, -W, U * k, -U * k, (0, 1, 0)]
    z.quads(B, 'paint', P, None, H, gris, 'vc', celda=celda)
    q = [p(u, h, w) for u, w in ((-0.2, -0.17), (0.2, -0.17), (0.2, 0.17), (-0.2, 0.17)) for h in (0.0, 0.87)]
    b.col_tris(B, q, [v for k in range(4) for v in ((2 * k, 2 * ((k + 1) % 4), 2 * ((k + 1) % 4) + 1), (2 * k, 2 * ((k + 1) % 4) + 1, 2 * k + 1))] + [(1, 3, 5), (1, 5, 7)], 'metal')


def hojarasca(B, celda):
    """Hojas secas arrimadas a los muretes, sobre todo bajo los ficus, y alguna suelta."""
    r = b.azar('hojas plaza')
    y = lambda s, t: plano(s, t) + 0.004  # noqa: E731

    def cuadro(nombre, s, t, a, l, h, k):
        c, q = math.cos(a), math.sin(a)
        P = [(s + (u * c - v * q), t + (u * q + v * c)) for u, v in ((-l / 2, h / 2), (l / 2, h / 2), (l / 2, -h / 2), (-l / 2, -h / 2))]
        if all(b.dentro_anillos([BORDE], np.array([p[0]]), np.array([p[1]]))[0] for p in P):
            pp.calca(B, nombre, [_v(p, y(*p)) for p in P], (0, 1, 0), (k, k * 0.74, k * 0.50, 1), celda)
    for s0, t0, n, d in ((5.6, -0.6, 7, 1.2), (16.5, -0.6, 8, 1.6), (22.4, -0.7, 7, 1.5), (27.6, -0.3, 6, 1.2), (14.2, 5.2, 4, 1.2), (20.0, 5.2, 4, 1.2), (6.2, 5.2, 4, 1.0), (26.2, 5.1, 3, 1.0)):
        for _ in range(int(n * 1.6)):
            cuadro('hojas_a', s0 + r.gauss(0, d), t0 + r.gauss(0, d * 0.45), r.uniform(0, 6.28), r.uniform(0.55, 0.8), r.uniform(0.55, 0.8), r.uniform(0.75, 1))
    for L0, L1, *_ in MUROS:                                              # al pie, en el rincón
        L1 = L1 if L1 > L0 else L1 + LARGO
        L = L0 + 0.3
        while L < L1 - 1.0:
            if r.random() < 0.55:
                l_ = r.uniform(0.7, 1.1)
                P = [eje(L + l_, -GROSOR / 2 - 0.005)[0], eje(L, -GROSOR / 2 - 0.005)[0], eje(L, -GROSOR / 2 - 0.36)[0], eje(L + l_, -GROSOR / 2 - 0.36)[0]]
                pp.calca(B, 'hojas_rincon', [_v(P[k], y(*P[k])) for k in (3, 2, 1, 0)], (0, 1, 0), (0.9, 0.70, 0.48, 1), celda)
            L += r.uniform(1.0, 2.0)


# ------------------------------------------------------------------------------------------------ montaje
YAW = math.atan2(S[0], S[1])                                              # coches a lo largo de la plaza
# (modelo, s, t, giro, color lineal): los que se repiten en las fotos 006, 007, 049 y 050
COCHES = [('car_hatch_01', 10.4, -3.62, YAW + math.pi, (0.62, 0.62, 0.60)), ('car_hatch_01', 19.6, -3.62, YAW + math.pi, (0.020, 0.020, 0.022)), ('car_hatch_01', 10.75, 8.05, YAW, (0.40, 0.43, 0.46)),
          ('car_sedan_01', 5.40, 8.35, YAW - 0.05, (0.085, 0.10, 0.125)), ('car_hatch_01', 22.3, 8.10, YAW, (0.012, 0.012, 0.014)), ('car_hatch_01', 34.90, 3.05, YAW + math.pi / 2 + 0.04, (0.66, 0.66, 0.65)),
          ('car_hatch_01', 35.10, 7.75, YAW + math.pi / 2 - 0.03, (0.62, 0.33, 0.012)), ('car_sedan_01', 35.25, -3.25, YAW + math.pi / 2 + 0.03, (0.34, 0.285, 0.215))]


def coches(B, ctx):
    for pid, s, t, yaw, color in COCHES:
        x, z_ = xz(s, t)
        ctx.prop(pid, x, z_, yaw, apoyo=(3.1, 1.6) if pid.startswith('van') else (2.5, 1.45), color=list(color))
        # sitios donde cubrirse a los dos lados
        dx, dz = math.sin(yaw), math.cos(yaw)
        for k in (1, -1):
            for f in (-1.1, 1.1):
                ctx.cobertura(x + dx * f + dz * k * 1.45, z_ + dz * f - dx * k * 1.45, dz * k, -dx * k, 1.5)


def jardinera(B, ctx, s, t, giro, i):
    """Jardinera de piedra artificial de un metro, con sus patas y dos matas de geranio. giro 0: a lo largo de la plaza."""
    r = b.azar('jardinera plaza', i)
    x, z_ = xz(s, t)
    y = plano(s, t)
    yaw = math.atan2(EJE_T[0], EJE_T[1]) + giro
    c_ = geo.cell_of(x, z_)
    U, W = (math.cos(yaw), -math.sin(yaw)), (math.sin(yaw), math.cos(yaw))
    fr = geo.Frame((x, 0.0, z_), (U[0], 0.0, U[1]), (0.0, 1.0, 0.0), (W[0], 0.0, W[1]))
    col = lambda k: (0.66 * k, 0.60 * k, 0.51 * k, 1)  # noqa: E731
    for u in (-0.34, 0.34):
        z.caja(B, 'alb_cemento', fr, u - 0.07, u + 0.07, y - 0.02, y + 0.06, -0.15, 0.15, col(0.8), 'frlk', celda=c_)
    z.caja(B, 'alb_cemento', fr, -0.48, 0.48, y + 0.055, y + 0.37, -0.175, 0.175, col(1.0), 'frlkb', celda=c_)
    z.caja(B, 'alb_cemento', fr, -0.51, 0.51, y + 0.37, y + 0.425, -0.205, 0.205, col(1.12), 'frlktb', celda=c_)
    z.caja(B, 'flat', fr, -0.455, 0.455, y + 0.40, y + 0.428, -0.15, 0.15, (0.055, 0.038, 0.026, 0.95), 't', celda=c_)
    for u in (-0.24, 0.24):
        p = fr.p(u + r.uniform(-0.03, 0.03), y + 0.40, r.uniform(-0.02, 0.02))
        B.kitprop('shrub_pot_045', p, r.uniform(0, 6.28), round(r.uniform(0.74, 0.90), 3))
    B.collider_obox((x, y, z_), (1.0, 0.75, 0.40), yaw, 'concrete')


# (s, t): mesas de la terraza con su sombrilla o sin ella, bancos y jardineras. Entre la terraza y los muretes queda paso por los dos lados
MESAS = [((10.55, 4.45), True, (0.3, 1.9, 3.6, 5.2)), ((12.75, 4.05), False, (0.9, 2.7, 4.6)), ((11.55, 2.45), True, (0.1, 1.5, 3.0, 4.7)), ((20.6, 0.35), False, (0.6, 2.2, 4.4))]
BANCOS = [(11.6, -1.66, 0.0), (19.55, -1.66, 0.0), (23.3, 6.08, math.pi), (29.12, 4.75, -math.pi / 2)]
JARDINERAS = [(13.45, -1.70, 0.0), (17.35, 6.12, 0.0), (24.05, -1.70, 0.0), (11.2, 6.12, 0.0), (29.28, 0.45, math.pi / 2)]


def mobiliario(B, ctx):
    """Terraza del bar, bancos y jardineras: lo que hace que la plaza parezca habitada."""
    g0 = math.atan2(EJE_T[0], EJE_T[1])                                    # mirando hacia +t (de norte a sur de la plaza)
    pon = lambda pid, s, t, yaw, **k: ctx.prop(pid, *xz(s, t), yaw, y=plano(s, t), **k)  # noqa: E731
    for i, ((s, t), sombra, sillas) in enumerate(MESAS):
        r = b.azar('mesa plaza', i)
        pon('terrace_table_01', s, t, r.uniform(0, 1.5))
        for a in sillas:
            d = r.uniform(0.60, 0.74)
            cs, ct = s + d * math.cos(a), t + d * math.sin(a)
            (x0, z0), (x1, z1) = xz(cs, ct), xz(s, t)
            pon('terrace_chair_01', cs, ct, math.atan2(x1 - x0, z1 - z0) + r.uniform(-0.35, 0.35), nocol=True)
        if sombra:
            pon('parasol_01', s + 0.78 * math.cos(sillas[0] - 0.8), t + 0.78 * math.sin(sillas[0] - 0.8), r.uniform(0, 1.5))
    for s, t, g in BANCOS:
        pon('bench_park_01', s, t, g0 + g)
    for i, q in enumerate(JARDINERAS):
        jardinera(B, ctx, *q, i)


def coberturas(ctx):
    for L0, L1, *_ in MUROS:
        L1 = L1 if L1 > L0 else L1 + LARGO
        m = max(1, int((L1 - L0) / 2.2))
        for i in range(m):
            L = L0 + (L1 - L0) * (i + 0.5) / m
            for d, k in ((0.62, 1), (-0.62, -1)):
                p, n = eje(L, d)
                if any(math.dist(p, f) < 0.6 for f in FAROLAS):
                    continue
                ctx.cobertura(*xz(*p), _n3(n)[0] * k, _n3(n)[2] * k, ALTO + TAPA)


def construir(B, ctx):
    cota = corrige_suelo(ctx)
    n0 = B.tri_count
    losa(B)
    calzada(B, ctx, cota)
    c = lambda s, t: geo.cell_of(*xz(s, t))  # noqa: E731
    cantos(B, cota, c(17, 2))
    for i, (L0, L1, e0, e1) in enumerate(MUROS):
        murete(B, cota, i, L0, L1, e0, e1, c(*eje((L0 + (L1 if L1 > L0 else L1 + LARGO)) / 2)[0]))
    n1 = B.tri_count
    for i, q in enumerate(ARBOLES):
        alcorque(B, ctx, cota, i, *q, c(*eje(q[0])[0]))
    for i, (s, t) in enumerate(FAROLAS):
        farola(B, s, t, i, c(s, t))
    for i, (s, t, g) in enumerate(PAPELERAS):
        papelera(B, s, t, g, i, c(s, t))
    hojarasca(B, c(17, 2))
    # el cable trenzado que cruza la plaza, con su trozo de cinta colgando (049 y 050)
    A, C = _v((4.9, -7.0), 21.75), _v((14.6, 11.9), 21.55)
    z.cable_aereo(B, A, C, 0.78, 0.019, c(10, 2))
    z.cable_aereo(B, A, C, 0.74, 0.007, c(10, 2))
    n2 = B.tri_count
    print(f'[plaza] plataforma y muretes {n1 - n0}, alcorques, farolas y menudo {n2 - n1} triángulos')
    coches(B, ctx)
    mobiliario(B, ctx)
    coberturas(ctx)
    ay.construye(B, ctx)
    c2.construye(B, ctx)
    h12.construye(B, ctx)
