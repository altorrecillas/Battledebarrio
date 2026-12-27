"""Edificio comercial del oeste de la plaza: dos plantas de 1977 con soportal, podio de peldaños corridos, tiendas y oficinas en banda.

Plano (catastro: 6720203CF2462S_part3) y cotas medidos en el LiDAR; el resto es dibujo propio. El bazar de playa (u 33-42, y su entrada
por el ala norte) lo hace bazar.py, que usa los marcos y cotas de aquí.

Marcos: FR (paño central: u = 0 en la esquina sur y 44,03 en la norte), FN (ala norte: u = 0 en la esquina, crece hacia el norte) y
FS (ala sur: u = LS en la esquina). v es la cota de verdad (metros sobre el mar) y w sale hacia la plaza; w = 0 es la cara de los pilares.
altura(x, z) da la cota del suelo que pone este módulo, o None fuera de HUELLA.
"""
import math

import numpy as np

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import datos as D

try:
    import fotometria as FO
except ImportError:                                      # todavía no está: sin luces horneadas, pero el edificio sale
    FO = None

PI = math.pi
# ------------------------------------------------------------------------------------------------ medidas
N1, CN, CS, S1 = (7.0, -146.0), (8.1, -126.3), (-28.0, -101.1), (-40.2, -104.9)
LINEA = [N1, CN, CS, S1]                                 # fachada de norte a sur; hacia fuera, a la izquierda
FONDO = [(-7.5, -146.0), (-6.9, -134.3), (-31.0, -118.3), (-35.2, -119.1)]
FR, LC = b.marco(CN, CS)
FN, LN = b.marco(N1, CN)
FS, LS = b.marco(CS, S1)
VANO, PILAR = 5.5, 0.44
FONDO_S = 3.20                                           # del pilar al escaparate
Y_POD, Y_SOP, Y_TECHO, Y_DINTEL = 24.04, 24.20, 27.30, 27.05
Y_OFI, Y_ALF, Y_CAP, Y_OFT, Y_CUB, Y_PETO = 27.62, 28.55, 30.25, 30.55, 31.08, 31.75
W_CANTO, W_POD, HUELLA_P, TABICA, NP = 0.35, 4.60, 0.33, 0.16, 5     # canto del soportal, borde del podio, huella, tabica, peldaños
W_ACERA = 6.75                                           # hasta aquí llega mi solera; más allá, la acera de terreno.py
U_FIN = 36.5                                             # donde el podio se funde con la acera
RAMPA = (22.6, 29.4, 30.8, 4.60, 6.00)                   # pie, cabeza, fin del rellano, w interior, w exterior
CREMA, GRIS_B, OSCURO = '#d8cdbb', '#b9b0a0', '#a89d8c'
SONDEO = 0.02                                            # de día, un letrero encendido casi no se nota (15.000 lux fuera)

_tan = lambda n0, n1: math.tan(math.acos(max(-1.0, min(1.0, n0.W[0] * n1.W[0] + n0.W[2] * n1.W[2]))) / 2)  # noqa: E731
T_S, T_N = _tan(FR, FS), _tan(FR, FN)                    # cuánto se alarga cada paño por metro de vuelo, en las dos esquinas


def off(d):
    """La línea de fachada desplazada d metros hacia fuera, con sus ingletes: [norte, esquina norte, esquina sur, sur]."""
    return b.desplaza(LINEA, d)


def uw(x, z):
    """(u, w) del paño central."""
    dx, dz = x - FR.O[0], z - FR.O[2]
    return dx * FR.U[0] + dz * FR.U[2], dx * FR.W[0] + dz * FR.W[2]


def xz(u, w, fr=FR):
    p = fr.p(u, 0.0, w)
    return p[0], p[2]


CORTES_N = (0, 5, 7, 9, 12, 15)                         # llano hasta pasar la entrada lateral del bazar


def _suelo_n(v):
    """El suelo del soportal del ala norte sube con la calle."""
    return float(np.interp(v, CORTES_N + (19.8,), (24.20, 24.20, 24.25, 24.32, 24.41, 24.52, 24.68)))


def _borde():
    """Contorno de la solera por el lado de la plaza, de sur a norte: (u o v, d, marco)."""
    P = [xz(0.0, W_ACERA, FS), off(W_ACERA)[2]]
    P += [xz(u, W_ACERA) for u in (U_FIN, 41.5)] + [xz(43.1, 5.2), off(W_CANTO)[1]]
    return P


def _densa(P, paso=1.0):
    out = [P[0]]
    for a, c in zip(P, P[1:]):
        n = max(1, int(round(math.dist(a, c) / paso)))
        out += [(a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return out


BORDE = _densa(_borde())
HUELLA = BORDE + [off(W_CANTO)[0], N1] + FONDO + [S1]
if b.area(HUELLA) < 0:
    HUELLA = HUELLA[::-1]
RESERVA = {'6720203CF2462S_part3'}
ZONAS_SUELO = [dict(id='podio', anillo=HUELLA)]
PLANTA = [N1, CN, CS, S1] + FONDO[::-1]


_acera = {}


def _cota_acera(u, fr=FR):
    """Cota de la acera de fuera al pie de la solera, suavizada; se guarda porque datos.altura no es gratis."""
    k = (round(u, 2), fr is FS)
    if k not in _acera:
        _acera[k] = float(D.altura(*xz(u, W_ACERA, fr)))
    return _acera[k]


def solera(u, d, fr=FR):
    """Cota de la solera que rodea el podio (losa, con 1,5 % hacia la calle)."""
    return min(Y_POD, _cota_acera(u, fr) + 0.015 * (W_ACERA - d))


def _al_borde(x, z):
    d = 9.0
    for a, c in zip(BORDE, BORDE[1:]):
        k = max(0.0, min(1.0, ((x - a[0]) * (c[0] - a[0]) + (z - a[1]) * (c[1] - a[1])) / ((c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2)))
        d = min(d, math.hypot(x - a[0] - k * (c[0] - a[0]), z - a[1] - k * (c[1] - a[1])))
    return d


def _norte(u, w):
    """Trozo sin peldaños del extremo norte: del soportal baja en rampa suave hasta la acera."""
    t = max(0.0, min(1.0, (u - U_FIN) / 4.0))
    t = t * t * (3 - 2 * t)
    sur = Y_POD if w <= W_POD else solera(u, w)
    s = max(0.0, min(1.0, (w - W_CANTO) / (W_ACERA - W_CANTO)))
    x, z = xz(u, w)
    fin = float(D.altura(*xz(min(u, 43.2), W_ACERA if u < 41.6 else 5.4)))
    nor = Y_SOP - 0.012 + (fin - Y_SOP + 0.012) * s if u < 41.6 else None
    if nor is None:                                      # esquina: se acerca al suelo de la calle según se arrima al borde
        q = max(0.0, 1.0 - _al_borde(x, z) / 2.4)
        q = q * q * (3 - 2 * q)
        nor = (Y_SOP - 0.012) * (1 - q) + float(D.altura(x, z)) * q
    return sur + (nor - sur) * t


def rampa(u):
    return solera(RAMPA[0], 5.3) + 0.004 + (Y_POD - solera(RAMPA[0], 5.3) - 0.004) * max(0.0, min(1.0, (u - RAMPA[0]) / (RAMPA[1] - RAMPA[0])))


def altura(x, z):
    """Cota del suelo de este módulo (soportal, podio, peldaños, rampa, solera, bazar) o None si (x, z) cae fuera."""
    if not bool(b.dentro_anillos([HUELLA], x, z)):
        return None
    d = [(x - f.O[0]) * f.W[0] + (z - f.O[2]) * f.W[2] for f in (FR, FN, FS)]
    if d[1] > max(d[0], d[2]):
        if d[1] <= W_CANTO:
            return _suelo_n((x - FN.O[0]) * FN.U[0] + (z - FN.O[2]) * FN.U[2])
    fr, w = (FR, d[0]) if d[0] >= d[2] else (FS, d[2])
    u = (x - fr.O[0]) * fr.U[0] + (z - fr.O[2]) * fr.U[2]
    if w <= W_CANTO:
        return Y_SOP
    if fr is FR and u >= U_FIN:
        return _norte(u, w)
    if w <= W_POD:
        return Y_POD
    if fr is FR and RAMPA[0] <= u <= RAMPA[2] and w <= RAMPA[4]:
        return rampa(u)
    base = solera(u, w, fr)
    if fr is FR and RAMPA[0] - 1.7 <= u <= RAMPA[2]:
        return base
    return max(base, Y_POD - TABICA * math.ceil((w - W_POD) / HUELLA_P))


# ------------------------------------------------------------------------------------------------ tiras: peldaños y cantos
def _tira(B, mat, fr, cols, perfil, tinte, dy=None, uv0=0.0, modo='vc'):
    """Rejilla a lo largo de un paño. perfil = [(d, y)…] de abajo-fuera a arriba-dentro; cols(d) → posiciones u (tantas para cada d)."""
    L = [0.0]
    for a, c in zip(perfil, perfil[1:]):
        L.append(L[-1] + math.dist(a, c))
    P, n = [], len(cols(perfil[0][0]))
    U = []
    for j, (d, y) in enumerate(perfil):
        us = cols(d)
        U.append(us)
        P += [fr.p(u, y + (dy(i, j)[0] if dy else 0.0), d + (dy(i, j)[1] if dy else 0.0)) for i, u in enumerate(us)]
    T = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(perfil) - 1) for i in range(n - 1)]
    UV = [(U[j][i], uv0 + L[-1] - L[j]) for j in range(len(perfil)) for i in range(n)]
    b.malla(B, mat, P, T, UV, tinte, modo, True)


def _columnas(ua, uc, paso, clave, saltos=0.0):
    """Cortes a lo largo de un canto, más juntos donde hay un desportillado. Devuelve (us, {índice: hondo})."""
    r = b.azar('canto', clave)
    n = max(1, int(round((uc - ua) / paso)))
    us, malos = [ua + (uc - ua) * i / n for i in range(n + 1)], {}
    k = int((uc - ua) * saltos)
    extra = []
    for _ in range(k):
        c, a = r.uniform(ua + 0.2, uc - 0.2), r.uniform(0.03, 0.09)
        extra += [(c - a, 0.0), (c - a * 0.3, r.uniform(0.5, 1)), (c + a * 0.35, r.uniform(0.6, 1)), (c + a, 0.0)]
    todo = sorted([(u, None) for u in us] + extra)
    for i, (_, h) in enumerate(todo):
        if h:
            malos[i] = h
    return [u for u, _ in todo], malos


def _peldano(B, fr, tramo, d0, d1, y, alto, clave, tinte, paso=0.42, saltos=0.35, r=0.016, mat='mp_terrazo', esquina_=None, v0=0.03):
    """Un peldaño (o canto): huella de d0 a d1 a la cota y, arista redondeada y gastada y tabica. tramo = (ua, uc) en u.
    esquina_ = 'ini' | 'fin': ese extremo va a inglete con el paño de al lado."""
    us, malos = _columnas(tramo[0], tramo[1], paso, clave, saltos)
    q = b.azar('gasto', clave)
    f1, f2 = q.uniform(0, 6), q.uniform(0, 6)
    gasto = [0.0035 * (0.6 + 0.4 * math.sin(u * 1.9 + f1)) + 0.002 * math.sin(u * 5.3 + f2) for u in us]
    t_ = T_S

    def cols(d):
        c = list(us)
        if esquina_ == 'ini':
            c = [max(u, -d * t_ + 0.0) if i else -d * t_ for i, u in enumerate(c)]
        elif esquina_ == 'fin':
            c = [min(u, LS + d * t_) if i < len(c) - 1 else LS + d * t_ for i, u in enumerate(c)]
        return c
    perfil = [(d1, y - alto), (d1, y - r), (d1 - r * 0.30, y - r * 0.30), (d1 - r, y), (d1 - 0.055, y), (d0, y)]
    if d1 - d0 < 0.06:
        perfil = perfil[:4] + [(d0, y)]

    def dy(i, j):
        if j not in (1, 2, 3):
            return (0.0, 0.0)
        g = gasto[i]
        m = malos.get(i, 0.0)
        return (-g * (0.3, 1.0, 0.8)[j - 1] - m * (0.014, 0.012, 0.004)[j - 1], -g * (0.8, 1.0, 0.3)[j - 1] - m * (0.004, 0.010, 0.014)[j - 1])
    _tira(B, mat, fr, cols, perfil, tinte, dy, v0)


# ------------------------------------------------------------------------------------------------ podio, soportal y solera
def _polvo(B, antes):
    """Polvo y arena que trae el viento: COLOR_0.a del terrazo (1 limpio, 0 tapado). Se junta contra las tiendas y al pie de los
    peldaños, en corros; el paso de la gente deja limpio el centro del soportal."""
    for b_ in B.buckets.values():
        if b_.key[0] != 'mp_terrazo':
            continue
        n0 = antes.get(b_.key, 0)
        k = sum(len(p) for p in b_.polys[:n0])
        for p in b_.polys[n0:]:
            for i in p:
                x, y, z = b_.verts[3 * i:3 * i + 3]
                u, w = uw(x, z)
                corro = 0.5 + 0.25 * math.sin(0.83 * u + 1.7 * math.sin(0.41 * w)) + 0.25 * math.sin(1.31 * w - 0.57 * u + 2.0)
                if y > Y_SOP - 0.03:
                    pared = max(0.0, 1.0 - abs(w + FONDO_S) / 0.3)
                    s = 0.05 + 0.10 * corro + 0.22 * pared * corro
                elif y > Y_POD - 0.03:
                    s = 0.10 + 0.10 * corro + 0.24 * corro * max(0.0, 1.0 - abs(w - W_CANTO) / 0.3)
                else:                                                                # peldaños: solo al pie de cada tabica
                    t = (w - W_POD) / HUELLA_P
                    pie = t - math.floor(t) < 0.12 and abs((Y_POD - y) / TABICA - round((Y_POD - y) / TABICA)) < 0.02
                    s = 0.10 + (0.20 * corro if pie else 0.0)
                b_.col[4 * k + 3] = 1.0 - s
                k += 1


def _suelos(B, ctx):
    antes = {c: len(v.polys) for c, v in B.buckets.items()}
    _suelos_malla(B, ctx)
    _polvo(B, antes)


def _suelos_malla(B, ctx):
    terr, terr2 = b.rgba((1.0, 1.0, 1.0)), b.rgba((0.93, 0.92, 0.90))
    uvc = lambda x, z: uw(x, z)  # noqa: E731
    uvs = lambda x, z: ((x - FS.O[0]) * FS.U[0] + (z - FS.O[2]) * FS.U[2], (x - FS.O[0]) * FS.W[0] + (z - FS.O[2]) * FS.W[2])  # noqa: E731
    uvn = lambda x, z: ((x - FN.O[0]) * FN.U[0] + (z - FN.O[2]) * FN.U[2], (x - FN.O[0]) * FN.W[0] + (z - FN.O[2]) * FN.W[2])  # noqa: E731
    ex, in_ = off(W_CANTO - 0.055), off(-FONDO_S)
    # soportal
    b.tapa(B, 'mp_terrazo', [[ex[1], ex[2], in_[2], in_[1]]], Y_SOP, terr, uv=uvc, paso=1.5)
    b.tapa(B, 'mp_terrazo', [[ex[2], ex[3], in_[3], in_[2]]], Y_SOP, terr, uv=uvs, paso=1.5)
    vs = CORTES_N
    a, c = [xz(v, W_CANTO - 0.055, FN) for v in vs[1:]], [xz(v, -FONDO_S, FN) for v in vs[1:]]
    cota_n = lambda x, z: np.array([_suelo_n(max(0.0, uvn(p, q)[0])) for p, q in zip(np.atleast_1d(x), np.atleast_1d(z))])  # noqa: E731
    b.tapa(B, 'mp_terrazo', [[ex[1]] + a + [ex[0], in_[0]] + c[::-1] + [in_[1]]], cota_n, terr, uv=uvn, paso=1.5)
    # canto del soportal: baja al podio; en el ala norte, a la calle
    _peldano(B, FR, (0.0, U_FIN), W_CANTO - 0.055, W_CANTO, Y_SOP, 0.18, 'sop', terr2, 0.45, 0.30, esquina_='ini')
    _peldano(B, FS, (0.0, LS), W_CANTO - 0.055, W_CANTO, Y_SOP, 0.18, 'sops', terr2, 1.2, 0.1, esquina_='fin')
    _peldano(B, FR, (U_FIN, LC + W_CANTO * T_N), W_CANTO - 0.055, W_CANTO, Y_SOP, 0.18, 'sopn', terr2, 0.45, 0.15)
    for v0, v1 in zip((-W_CANTO * T_N, 0, 2.5) + vs[1:], (0, 2.5) + vs[1:] + (LN,)):
        y0, y1 = _suelo_n(v0), _suelo_n(v1)
        f = Frame(FN.p(v0, y0, 0), (FN.U[0], (y1 - y0) / (v1 - v0), FN.U[2]), (0, 1, 0), FN.W)
        L = math.hypot(v1 - v0, y1 - y0)
        q = [(W_CANTO, -0.45), (W_CANTO, -0.016), (W_CANTO - 0.005, -0.005), (W_CANTO - 0.016, 0.0), (W_CANTO - 0.055, 0.0)]
        b.malla(B, 'mp_terrazo', [f.p(u, y, d) for d, y in q for u in (0.0, L)], [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(4)], [(v0 + u, 0.4 - y) for d, y in q for u in (0.0, L)], terr2, 'vc', True)
    # terraza del podio
    te, ti = off(W_POD - 0.055), off(W_CANTO)
    fin = [xz(U_FIN, W_CANTO), xz(U_FIN, W_POD - 0.055)]
    b.tapa(B, 'mp_terrazo', [[ti[2], fin[0], fin[1], te[2]]], Y_POD, terr, uv=uvc, paso=1.2)
    b.tapa(B, 'mp_terrazo', [[ti[2], te[2], te[3], ti[3]]], Y_POD, terr, uv=uvs, paso=1.2)
    # peldaños
    r0, r1, r2, w0, w1 = RAMPA
    tramos = [(0.0, r0 - 1.7), (r2 + 0.2, U_FIN)]
    for k in range(NP + 1):
        d1 = W_POD + HUELLA_P * k
        d0 = d1 - 0.055 if k == 0 else d1 - HUELLA_P
        y = Y_POD - TABICA * k
        t = b.azar('tono', k).uniform(0.90, 1.0)
        tin = b.rgba((t, t * 0.99, t * 0.97))
        for i, (a, c) in enumerate(tramos):
            if y < min(solera(u, d1) for u in (a, (a + c) / 2, c)) - 0.02:
                continue
            _peldano(B, FR, (a, c), d0, d1, y, TABICA, ('p', k, i), tin, 0.40, 0.5, esquina_='ini' if i == 0 else None)
        _peldano(B, FS, (0.0, LS), d0, d1, y, TABICA, ('ps', k), tin, 0.9, 0.15, esquina_='fin')
    # la rampa y su rellano
    ys = solera(r0, 5.3)
    us = [r0 + (r1 - r0) * i / 6 for i in range(7)] + [r2]
    ros = b.rgba((0.86, 0.84, 0.80))
    # luz por vértice: en el mapa de luz compartía sitio con la solera que tiene debajo, casi en el mismo plano
    ur = [r0 + (r1 - r0) * i / 9 for i in range(10)] + [r2]
    wr = [w1 - 0.004, w1 - 0.30, (w0 + w1) / 2, w0 + 0.30, w0 + 0.004]
    b.malla(B, 'mp_losa', [FR.p(u, rampa(u), w) for w in wr for u in ur],
            [(j * len(ur) + i, j * len(ur) + i + 1, (j + 1) * len(ur) + i + 1, (j + 1) * len(ur) + i) for j in range(len(wr) - 1) for i in range(len(ur) - 1)],
            [(u, w) for w in wr for u in ur], ros, 'vc', False)
    _peldano(B, FR, (r0 - 1.7, r2 + 0.2), W_POD - 0.055, W_POD, Y_POD, 0.75, 'cabeza', terr2, 0.45, 0.4)
    for w, ancho, clave in ((w1, 0.14, 'bord'),):                         # bordillo de la rampa
        for i in range(7):
            a, c = us[i], us[i + 1]
            y0, y1 = rampa(a), rampa(c)
            f = Frame(FR.p(a, y0, 0), (FR.U[0], (y1 - y0) / (c - a), FR.U[2]), (0, 1, 0), FR.W)
            K.barra(B, 'mp_hormigon', f, 'u', 0.0, math.hypot(c - a, y1 - y0) + 0.002, K.redondeado(-0.55, 0.11, w, w + ancho, 0.02, 2, 'ab'), K.b.rgba((1.9, 1.85, 1.75)), True, i in (0, 6), 9)
        P = [FR.p(a, rampa(a), 0) for a in (r0, r2)]
        del P
        b.col_tris(B, [FR.p(r0, ys - 0.3, w + ancho), FR.p(r2, ys - 0.3, w + ancho), FR.p(r2, Y_POD + 0.11, w + ancho), FR.p(r1, Y_POD + 0.11, w + ancho), FR.p(r0, ys + 0.11, w + ancho)], [(0, 1, 2), (0, 2, 3), (0, 3, 4)], 'concrete')
    K.barandilla(B, [FR.p(u, rampa(u) + 0.10, w1 + 0.07) for u in (r0 + 0.10, r1, r2 - 0.08)], 'tubo', 0.92, '#7c8388')
    K.barandilla(B, [FR.p(u, Y_POD, W_POD - 0.07) for u in (r0 - 0.1, r1 - 0.15)], 'tubo', 0.98, '#7c8388')
    # costado del rellano y zancas que cierran los peldaños
    tz = K.b.rgba((1.75, 1.7, 1.6))
    K.barra(B, 'mp_hormigon', FR, 'u', r2, r2 + 0.20, [(23.2, 4.45), (23.2, w1 + 0.14), (Y_POD + 0.05, w1 + 0.14), (Y_POD + 0.10, w1 + 0.09), (Y_POD + 0.10, 4.45)], tz, False)
    K.barra(B, 'mp_hormigon', FR, 'u', r0 - 1.72, r0 - 1.50, [(23.2, 4.45), (23.2, 6.05), (solera(r0 - 1.6, 6) + 0.12, 6.05), (solera(r0 - 1.6, 6) + 0.17, 5.98), (Y_POD + 0.10, 4.95), (Y_POD + 0.10, 4.45)], tz, False)
    K.barra(B, 'mp_hormigon', FS, 'u', -0.22, 0.02, [(22.9, 0.0), (22.9, W_ACERA), (23.4, W_ACERA), (Y_POD + 0.12, 5.0), (Y_POD + 0.12, 0.0)], tz, False)
    for u, wa, wb, y in ((r2 + 0.10, 4.5, w1 + 0.14, Y_POD + 0.1), (r0 - 1.61, 4.5, 5.6, Y_POD + 0.05)):
        o = FR.p(u, 23.2, (wa + wb) / 2)
        B.collider_obox(o, (0.21, y - 23.2, wb - wa), math.atan2(FR.W[0], FR.W[2]), 'concrete')
    # solera alrededor
    los = b.rgba((1.0, 1.0, 1.0))
    r = b.azar('solera')
    for (fr, us_) in ((FS, None), (FR, None)):
        # los mismos cortes que BORDE: el canto de la solera y el encintado tienen que ir a la vez
        if fr is FS:
            m = max(1, int(round(LS + W_ACERA * T_S)))
            cu = lambda d, m=m: [(LS + d * T_S) * i / m for i in range(m + 1)]  # noqa: E731
        else:
            m = max(1, int(round(U_FIN + W_ACERA * T_S)))
            cu = lambda d, m=m: [-d * T_S + (U_FIN + d * T_S) * i / m for i in range(m + 1)]  # noqa: E731
        ds = (W_ACERA, 5.7, W_POD - 0.02)
        P = [fr.p(u, solera(cu(W_ACERA)[i], d, fr), d) for d in ds for i, u in enumerate(cu(d))]
        n = len(cu(1.0))
        b.malla(B, 'mp_losa', P, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(2) for i in range(n - 1)], [(u, d) for d in ds for u in cu(d)], los, 'lm', True)
    contorno = [xz(U_FIN, W_CANTO), xz(U_FIN, W_POD), xz(U_FIN, W_ACERA)] + [p for p in BORDE if uw(*p)[0] > U_FIN + 0.05 and uw(*p)[1] > 0.4] + [off(W_CANTO)[1]] + [xz(u, W_CANTO) for u in (43.0, 41.5, 40.0, 38.5, 37.5)]
    P = [xz(u, w) for u in (37.5, 38.5, 39.5, 40.5, 41.5) for w in (1.5, 3.0, 4.6, 5.7)] + [xz(u, w) for u in (42.6,) for w in (1.4, 2.8, 4.2)] + [xz(43.6, 1.6)]
    b.tapa(B, 'mp_losa', [contorno], lambda x, z: np.array([_norte(*uw(p, q)) for p, q in zip(np.atleast_1d(x), np.atleast_1d(z))]), los, uv=uvc, puntos=P)
    # encintado: tapa la junta con la acera de fuera
    for i, (p, q) in enumerate(zip(BORDE, BORDE[1:])):
        L = math.dist(p, q)
        yp, yq = float(D.altura(*p)), float(D.altura(*q))
        f = Frame((p[0], yp, p[1]), ((q[0] - p[0]) / L, (yq - yp) / L, (q[1] - p[1]) / L), (0, 1, 0))
        t = r.uniform(1.25, 1.55)
        K.barra(B, 'mp_hormigon', f, 'u', 0.004, L - 0.004, K.redondeado(-0.10, 0.007, -0.06, 0.07, 0.006, 1, 'ab'), (t, t * 0.97, t * 0.92, 1.0) if t <= 1 else b.rgba((min(1, t), min(1, t * .97), min(1, t * .92))), False, False, 9)


# ------------------------------------------------------------------------------------------------ soportal: pilares, techo y dintel
def _pilar(B, fr, u, y0, clave, col=True):
    r = b.azar('pilar', clave)
    p = PILAR
    f = fr.sub(u - p / 2, 0, -p)
    t = r.uniform(0.95, 1.02)
    K.barra(B, 'mp_enfoscado', f, 'v', y0 + 0.40, Y_DINTEL + 0.02, K.redondeado(0, p, 0, p, 0.018, 2), K.enf(CREMA, t), True, False, 0.75, uv0=r.uniform(0, 3))
    K.barra(B, 'mp_terrazo', f, 'v', y0 - 0.05, y0 + 0.40, K.redondeado(-0.014, p + 0.014, -0.014, p + 0.014, 0.012, 1), b.rgba((0.78, 0.76, 0.74)), True, False, 0.6)
    e0, e1 = K.redondeado(-0.014, p + 0.014, -0.014, p + 0.014, 0.012, 1), K.redondeado(-0.001, p + 0.001, -0.001, p + 0.001, 0.017, 1)
    P = [[f.p(q[1], v, q[0]) for q in e + e[:1]] for e, v in ((e0, y0 + 0.40), (e1, y0 + 0.409))]
    K.rejilla(B, 'mp_terrazo', P, [[(0.86, 0.84, 0.81, 1.0)] * len(P[0])] * 2, lambda j, i: (0.055 * i, 0.012 * j))
    B.tri_count += 2 * (len(P[0]) - 1)
    for k, (x, w) in enumerate(((0, p), (p, p))):                              # cantoneras: chapa blanca abollada
        if r.random() < 0.7:
            s = -1 if x == 0 else 1
            K.barra(B, 'flat', f, 'v', y0 + 0.42, y0 + 1.62, [(w - 0.045, x + s * 0.0035), (w + 0.0035, x + s * 0.0035), (w + 0.0035, x - s * 0.045), (w + 0.001, x - s * 0.045), (w + 0.001, x + s * 0.001), (w - 0.045, x + s * 0.001)], K.liso(r.choice(('#a7aaa8', '#b9b4a6', '#9c9f9e')), 0.45), False, True, 0.5)
    fa = f.sub(0, 0, p)
    if r.random() < 0.8:
        K.calca(B, 'fregat', fa, p / 2, y0 + 0.72 + r.uniform(-0.1, 0.3), 0.004, 0.42, 0.13, r.uniform(0.35, 0.8), espejo=r.random() < 0.5)
    if r.random() < 0.6:
        K.calca(B, 'xorro_ampit', fa, p / 2, Y_DINTEL - 0.12, 0.004, 0.42, 0.25, r.uniform(0.35, 0.7))
    if col:
        o = f.p(p / 2, y0 - 0.1, p / 2)
        B.collider_obox(o, (p + 0.02, Y_TECHO - y0 + 0.1, p + 0.02), math.atan2(fr.W[0], fr.W[2]), 'plaster')
    return f


def _soportal(B, ctx):
    ex, in_ = off(-0.30), off(-FONDO_S)
    techo = K.yeso('#dcd6c9')
    for i, fr in ((0, FN), (1, FR), (2, FS)):
        g = fr
        b.tapa(B, 'plaster', [[ex[i], ex[i + 1], in_[i + 1], in_[i]]], Y_TECHO, techo, abajo=True,
               uv=lambda x, z, g=g: ((x - g.O[0]) * g.U[0] + (z - g.O[2]) * g.U[2], (x - g.O[0]) * g.W[0] + (z - g.O[2]) * g.W[2]))
    # dintel: cara de abajo con goterón (por vanos, de pilar a pilar: un vértice metido en un pilar saldría negro del horno) y cara de dentro
    d = K.enf('#d2c8b7')
    m = PILAR / 2
    for fr, L, us, ini, fin in ((FN, LN, (5.4, 10.6, 15.8, LN - 0.3), PILAR, 0.0), (FR, LC, [VANO * k for k in range(1, 8)], PILAR, PILAR),
                                (FS, LS, (0.25, LS - 6.4), 0.0, PILAR)):
        bordes = [ini] + [x for u in us for x in (u - m, u + m)] + [L - fin]
        for a, c in zip(bordes[::2], bordes[1::2]):
            if c - a < 0.1:
                continue
            n = max(1, int(round((c - a - 0.8) / 1.5)))
            cu = [a - 0.005] + [a + 0.4 + (c - a - 0.8) * i / n for i in range(n + 1)] + [c + 0.005] if c - a > 1.2 else [a - 0.005, c + 0.005]
            cu[0], cu[-1] = a + 0.004, c - 0.004
            for (w0, y0), (w1, y1) in (((-0.30, 0.0), (-0.06, 0.0)), ((-0.06, 0.0), (-0.06, 0.014)), ((-0.06, 0.014), (-0.045, 0.014)),
                                       ((-0.045, 0.014), (-0.045, 0.0)), ((-0.045, 0.0), (0.0, 0.0))):
                P = [[fr.p(u, Y_DINTEL + y, w) for u in cu] for w, y in ((w0, y0), (w1, y1))]
                K.rejilla(B, 'mp_enfoscado', P, [[d] * len(cu)] * 2, lambda j, i, w0=w0, w1=w1, cu=cu: (cu[i], (w0, w1)[j]))
                B.tri_count += 2 * (len(cu) - 1)
    o3 = off(-0.30)
    for i in range(3):
        p, q = o3[i], o3[i + 1]
        b.cinta(B, 'mp_enfoscado', [(p[0], Y_DINTEL, p[1]), (q[0], Y_DINTEL, q[1])], [(p[0], Y_TECHO, p[1]), (q[0], Y_TECHO, q[1])], d, 'lm')
    # vigas entre pilar y tienda
    for fr, us in ((FR, [VANO * k for k in range(1, 8)]), (FN, [5.4, 10.6, 15.8]), (FS, [LS - 6.4])):
        for u in us:
            K.caja(B, fr, u - 0.15, u + 0.15, Y_TECHO - 0.20, Y_TECHO, -FONDO_S, -0.30, K.yeso('#d8d1c3'), 'lrb', 'plaster', trozo=0.9)
    # pilares
    for k in range(1, 8):
        _pilar(B, FR, VANO * k, Y_SOP, k)
        p = FR.p(VANO * k, Y_SOP, -PILAR - 0.35)
        for (du, dw, nu, nw) in ((0, 0.62 + PILAR, 0, 1), (0, -0.25, 0, -1)):
            q = FR.p(VANO * k + du, Y_SOP, -PILAR + dw - 0.35)
            n = (FR.W[0] * nw * -1, FR.W[2] * nw * -1)
            ctx.cover.append(dict(p=[round(q[0], 2), Y_SOP, round(q[2], 2)], n=[round(n[0], 3), 0.0, round(n[1], 3)], h=2.6))
        del p
    # testeros: los muros que cierran el soportal por los dos extremos, vistos desde dentro (el de fuera tiene una sola cara)
    for i, (p, q, y0) in enumerate(((FONDO[3], S1, Y_SOP), (N1, FONDO[0], _suelo_n(LN)))):
        g, W = b.marco(p, q)
        g, W = b.marco(q, p) if g.W[2] < 0 else (g, W)                             # el soportal queda hacia +z en los dos
        u = (S1, N1)[i]
        u = (u[0] - g.O[0]) * g.U[0] + (u[1] - g.O[2]) * g.U[2]                     # u del canto de la fachada: 0 o W
        a = 0.03 if u < W / 2 else W - FONDO_S - 0.15
        f, L = g.sub(a, 0, 0.20), FONDO_S + 0.12
        b.muro(B, 'plaster', f, L, y0 - 0.03, Y_TECHO, [], K.yeso('#cdc3b1'), 'lm', 'plaster')
        K.barra(B, 'mp_terrazo', f, 'u', 0.0, L, [(y0 - 0.01, -0.005), (y0 - 0.01, 0.014), (y0 + 0.116, 0.014), (y0 + 0.12, 0.010), (y0 + 0.12, -0.005)], b.rgba((0.78, 0.76, 0.74)), False, True, 1.4)
        K.calca(B, 'ovell_linia', f, L / 2, y0 + 0.24, 0.004, L * 0.96, 0.22, 0.8)
        if i:
            K.calca(B, 'pintada_a', f, L * 0.52, y0 + 1.35, 0.005, 1.9, fuerza=0.9)
        else:
            K.calca(B, 'revetlla_rota', f, L * 0.58, y0 + 1.60, 0.005, fuerza=0.95)
        K.calca(B, ('restes', 'full_b')[i], f, L * (0.24, 0.80)[i], y0 + 1.62, 0.006, fuerza=0.9)
        h, v0, v1 = (FS, 0.0, 0.21) if i == 0 else (FN, LN - 0.21, LN)              # canto del muro en la fachada
        for ya, yb in zip((y0 - 0.02, y0 + 1.0, y0 + 2.0), (y0 + 1.0, y0 + 2.0, Y_DINTEL)):
            B.poly('mp_enfoscado', [h.p(v0, ya, 0), h.p(v1, ya, 0), h.p(v1, yb, 0), h.p(v0, yb, 0)], K.enf(CREMA, 0.97), 'vc', frame=h)
    for v in (5.4, 10.6, 15.8, LN - 0.3):
        _pilar(B, FN, v, _suelo_n(v), ('n', v))
    for v in (LS - 6.4, 0.25):
        _pilar(B, FS, v, Y_SOP, ('s', v))
    for c, a, g, sa, sg in ((CS, FR, FS, 1, -1), (CN, FN, FR, 1, -1)):          # pilares de esquina: cinco caras
        p = PILAR
        A = [(c[0] + a.U[0] * p * sa, c[1] + a.U[2] * p * sa), (c[0], c[1]), (c[0] + g.U[0] * p * sg, c[1] + g.U[2] * p * sg)]
        i = [(A[2][0] - g.W[0] * p, A[2][1] - g.W[2] * p), (A[0][0] - a.W[0] * p, A[0][1] - a.W[2] * p)]
        P = A + i
        q = b.desplaza(P if b.area(P) > 0 else P[::-1], 0.014, True)
        B.prism('mp_enfoscado', P, Y_SOP + 0.40, Y_DINTEL, K.enf(CREMA), 'vc', top=False)
        B.prism('mp_terrazo', q, Y_SOP - 0.05, Y_SOP + 0.40, b.rgba((0.78, 0.76, 0.74)), 'vc', top=True)
        B.collider_tris([[(P[m][0], y0, P[m][1]), (P[(m + 1) % 5][0], y0, P[(m + 1) % 5][1]), (P[(m + 1) % 5][0], y1, P[(m + 1) % 5][1])] for m in range(5) for y0, y1 in ((Y_SOP, 27.0),)]
                        + [[(P[m][0], Y_SOP, P[m][1]), (P[(m + 1) % 5][0], 27.0, P[(m + 1) % 5][1]), (P[m][0], 27.0, P[m][1])] for m in range(5)], surface='plaster')


# ------------------------------------------------------------------------------------------------ planta alta
def _corrida(B, mat, perfil, col, paso=1.4, trozo=1.4):
    """Moldura que recorre las tres fachadas con sus ingletes. perfil = [(cota, vuelo)…] de abajo a arriba por fuera; una junta cada vano."""
    L = [0.0]
    for a, c in zip(perfil, perfil[1:]):
        L.append(L[-1] + math.dist(a, c))
    m = len(perfil)
    lin = [off(w) for _, w in perfil]
    for i, (fr, ejes) in enumerate(((FN, (5.4, 10.6, 15.8)), (FR, [VANO * k for k in range(1, 8)]), (FS, (LS - 6.4,)))):
        ext = [[(lin[j][q][0] - fr.O[0]) * fr.U[0] + (lin[j][q][1] - fr.O[2]) * fr.U[2] for j in range(m)] for q in (i + 1, i)]      # u de cada punto del perfil en los dos extremos
        cor = [ext[0]] + [[e] * m for e in ejes] + [ext[1]]
        for k, (a, c) in enumerate(zip(cor, cor[1:])):
            j0, j1 = 0.004 if k else 0.0, 0.004 if k < len(cor) - 2 else 0.0
            n = max(1, int(round((c[0] - a[0]) / trozo)))
            P = [fr.p(a[j] + j0 + (c[j] - j1 - a[j] - j0) * t / n, perfil[j][0], perfil[j][1]) for j in range(m) for t in range(n + 1)]
            T = [(j * (n + 1) + t, j * (n + 1) + t + 1, (j + 1) * (n + 1) + t + 1, (j + 1) * (n + 1) + t) for j in range(m - 1) for t in range(n)]
            b.malla(B, mat, P, T, [(a[j] + (c[j] - a[j]) * t / n, L[j]) for j in range(m) for t in range(n + 1)], col, 'vc', False)


def _alta(B, ctx):
    r = b.azar('alta')
    h = b.rgba((1.9, 1.84, 1.74))                       # vierteaguas corrido, alero sobre las ventanas y albardilla, con su goterón
    _corrida(B, 'mp_hormigon', [(Y_ALF - 0.085, -0.02), (Y_ALF - 0.085, 0.060), (Y_ALF - 0.075, 0.066), (Y_ALF - 0.085, 0.072), (Y_ALF - 0.085, 0.088), (Y_ALF - 0.030, 0.095), (Y_ALF - 0.022, 0.088), (Y_ALF + 0.006, -0.12)], h)
    _corrida(B, 'mp_hormigon', [(Y_CAP + 0.02, -0.01), (Y_CAP + 0.02, 0.345), (Y_CAP + 0.034, 0.355), (Y_CAP + 0.02, 0.365), (Y_CAP + 0.02, 0.385), (Y_CAP + 0.032, 0.400), (Y_CAP + 0.115, 0.400), (Y_CAP + 0.130, 0.385), (Y_CAP + 0.150, -0.01)], h)
    _corrida(B, 'mp_hormigon', [(Y_PETO - 0.005, 0.0), (Y_PETO - 0.005, 0.030), (Y_PETO + 0.008, 0.038), (Y_PETO - 0.005, 0.046), (Y_PETO - 0.005, 0.060), (Y_PETO + 0.010, 0.066), (Y_PETO + 0.045, 0.066), (Y_PETO + 0.056, 0.055), (Y_PETO + 0.070, -0.10), (Y_PETO + 0.056, -0.24), (Y_PETO - 0.01, -0.24)], h)
    for tramo, (fr, u0, u1, ejes) in enumerate(((FR, 0.0, LC, [VANO * k for k in range(8)] + [LC]), (FN, 0.0, LN, [0.0, 5.4, 10.6, 15.8, LN]), (FS, 0.0, LS, [0.0, LS - 6.4, LS]))):
        cen = tramo == 0
        ve = []
        for a, c in zip(ejes, ejes[1:]):
            c = min(c, u1)
            ve.append((a + 0.25, c - 0.25))
        for k, ((a, c), (h0, h1)) in enumerate(zip(zip(ejes, ejes[1:]), ve)):      # paño por vano, con su junta de dilatación
            c = min(c, u1)
            t = r.uniform(0.975, 1.01)
            j0, j1 = 0.006 if k else 0.0, 0.006 if c < u1 - 0.01 else 0.0
            f = fr.sub(a + j0)
            W = c - a - j0 - j1
            b.muro(B, 'mp_enfoscado', f, W, Y_DINTEL, 30.62, [(h0 - a - j0, Y_ALF, h1 - a - j0, Y_CAP)], K.enf(CREMA, t), 'lm', None)
            b.muro(B, 'mp_enfoscado', f.sub(0, 0, 0.018), W, 30.60, Y_PETO, [], K.enf(GRIS_B, t), 'lm', None)
            K.caja(B, fr, a + j0, c - j1, 30.60, 30.60, 0.0, 0.018, K.enf(GRIS_B, 0.9), 'b', 'mp_enfoscado')
            if j1:
                K.caja(B, fr, c - 0.06, c + 0.06, Y_DINTEL + 0.002, Y_PETO, -0.02, -0.012, K.liso('#3a352e', 0.95), 'f', trozo=1.6)
            # derrames del hueco
            for x, s in ((h0, 1), (h1, -1)):
                q = [fr.p(x, Y_ALF, 0), fr.p(x, Y_ALF, -0.13), fr.p(x, Y_CAP, -0.13), fr.p(x, Y_CAP, 0)]
                B.poly('mp_enfoscado', q if s > 0 else q[::-1], K.enf(CREMA, 0.95), 'vc', frame=fr)
            B.poly('mp_enfoscado', [fr.p(h0, Y_CAP, -0.13), fr.p(h1, Y_CAP, -0.13), fr.p(h1, Y_CAP, 0), fr.p(h0, Y_CAP, 0)], K.enf(CREMA, 0.95), 'vc', frame=fr)
        # chorretones
        n = int((u1 - u0) / 2.75)
        for i in range(n):
            u = u0 + (u1 - u0) * (i + 0.5) / n
            w = min((u1 - u0) / n * 1.04, 2 * min(u - u0, u1 - u) / 1.08 - 0.02)     # sin salirse por las esquinas del edificio
            if cen or i % 2 == 0:
                K.calca(B, r.choice(('xorro_a', 'xorro_b')), fr, u, Y_ALF - 0.09 - 0.40, 0.004, w * 1.08, 0.80, r.uniform(0.45, 0.95), espejo=r.random() < 0.5, trozo=1.4)
                K.calca(B, r.choice(('xorro_a', 'xorro_b')), fr, u, Y_PETO - 0.01 - 0.42, 0.022, w * 1.08, 0.84, r.uniform(0.45, 1.0), espejo=r.random() < 0.5, trozo=1.4)
        # carpintería granate
        for k, (h0, h1) in enumerate(ve):
            f = fr.sub(h0, Y_ALF, -0.06)
            m = 2 if h1 - h0 > 3 else 1
            for q in range(m):
                a = (h1 - h0) / m
                if cen:
                    K.ventana_corredera(B, f.sub(a * q), a, Y_CAP - Y_ALF, 2, K.GRANATE, 0.35, 0.55 if (k, q) in ((2, 1), (6, 0)) else 0.0, ('v', k, q))
                else:
                    g = f.sub(a * q)
                    K.cerco(B, g, 0, a, 0, Y_CAP - Y_ALF, -0.075, 0.0, 0.05, K.pint(K.GRANATE), junta=False)
                    K.caja(B, g, a / 2 - 0.045, a / 2 + 0.045, 0.05, Y_CAP - Y_ALF - 0.05, -0.05, -0.012, K.pint(K.GRANATE), 'frl', 'mp_metal_pintado')
                    for s in (0, 1):
                        x0 = 0.05 + s * (a / 2 - 0.005)
                        K.lamina(B, 'glass', g, x0, x0 + a / 2 - 0.095, 0.05, Y_CAP - Y_ALF - 0.05, -0.034, (1, 1, 1, r.random()))


# ------------------------------------------------------------------------------------------------ oficinas
def _mesa_ofi(B, f, r, luz, mat='#b59a72'):
    """Mesa de despacho con pantalla, teclado, papeles y silla; el puesto mira hacia la ventana (+w) o de espaldas."""
    y = 0.73
    K.bloque(B, 'flat', f, -0.80, 0.80, y - 0.028, y, -0.38, 0.38, 0.004, K.liso(mat, 0.45), 'u', 1, cuales='ab')
    for u in (-0.76, 0.74):
        K.caja(B, f, u, u + 0.025, 0, y - 0.028, -0.36, 0.36, K.liso('#c9c9c5', 0.5), 'frlk')
    K.caja(B, f, 0.34, 0.74, 0.10, 0.66, -0.30, 0.34, K.liso('#d0cfca', 0.5), 'fk')
    u = r.uniform(-0.25, 0.10)
    K.caja(B, f, u - 0.27, u + 0.27, y + 0.12, y + 0.44, 0.02, 0.05, K.liso('#1d1e20', 0.4), 'frltbk')
    K.caja(B, f, u - 0.03, u + 0.03, y, y + 0.14, 0.05, 0.07, K.liso('#1d1e20', 0.4), 'frlk')
    K.caja(B, f, u - 0.11, u + 0.11, y, y + 0.012, 0.0, 0.17, K.liso('#1d1e20', 0.4), 'frltk')
    g = Frame(f.p(0, 0, 0.019), tuple(-x for x in f.U), f.V, tuple(-x for x in f.W))
    K.rotulo(B, r.choice(('pantalla_a', 'pantalla_b')), g, -u, y + 0.28, 0.0, 0.50, 0.28, luz, dorso=False, trozo=0)
    K.caja(B, f, u - 0.22, u + 0.22, y, y + 0.018, -0.24, -0.10, K.liso('#2a2b2e', 0.6), 'frltk')
    for _ in range(4):
        q = K.sub(f, r.uniform(-0.7, 0.7), y + 0.001, r.uniform(-0.25, 0.25), yaw=r.uniform(-0.6, 0.6))
        h = r.choice((0.004, 0.010, 0.045))
        K.caja(B, q, -0.105, 0.105, 0, h, -0.148, 0.148, K.liso(r.choice(('#ece9df', '#e6e2d4', '#d9c58a', '#8fa7b8')), 0.8), 'frltk')
    s = K.sub(f, u, 0, -0.70, yaw=r.uniform(-0.6, 0.6))                          # silla con ruedas
    c = K.liso(r.choice(('#26323d', '#3a2326', '#2a2a2c')), 0.85)
    K.bloque(B, 'flat', s, -0.23, 0.23, 0.43, 0.50, -0.22, 0.22, 0.03, c, 'u', 1)
    K.bloque(B, 'flat', K.sub(s, 0, 0.60, -0.24, cab=-0.12), -0.21, 0.21, 0.0, 0.44, -0.03, 0.02, 0.02, c, 'u', 1)
    K.cil(B, s, 0, 0.08, 0, 0.028, 0.36, K.liso('#2a2a2c', 0.4), 8)
    for i in range(5):
        a = i * 2 * PI / 5
        K.tubo(B, s, [(0, 0.10, 0), (0.27 * math.cos(a), 0.05, 0.27 * math.sin(a))], 0.018, K.liso('#2a2a2c', 0.4), 4)


def _archivador(B, f, W, H, r, F_=0.38):
    """Estantería con archivadores, contra la pared del fondo."""
    c = K.liso('#c3c1b8', 0.5)
    for u in (0, W - 0.02):
        K.caja(B, f, u, u + 0.02, 0, H, 0, F_, c, 'frl')
    n = int(H / 0.37)
    for i in range(n + 1):
        v = H * i / n
        K.caja(B, f, 0.02, W - 0.02, v - 0.02 * (i > 0), v + 0.002 * (i == 0), 0, F_, c, 'ftb')
        if i < n:
            u = 0.03
            while u < W - 0.10:
                if r.random() < 0.16:
                    u += r.uniform(0.08, 0.3)
                    continue
                m = r.randint(2, 7)
                a = 0.075
                m = min(m, int((W - 0.04 - u) / a))
                if m < 1:
                    break
                col = r.choice(('#2c4a6e', '#7a2a2c', '#2f5a45', '#3a3a3c', '#c9a23a', '#e2dfd4'))
                K.caja(B, f, u, u + m * a, v, v + 0.315, 0.05, F_ - 0.05 - r.uniform(0, 0.04), K.liso(col, 0.6, r.uniform(0.8, 1.1)), 'frlt', trozo=9)
                for j in range(0, m, 2):                                          # lomos: etiqueta sí, etiqueta no
                    K.caja(B, f, u + j * a + 0.018, u + j * a + 0.056, v + 0.17, v + 0.26, F_ - 0.045, F_ - 0.0445, K.liso('#eeebe2', 0.7), 'f')
                u += m * a + r.uniform(0.0, 0.05)


def _planta_ofi(B, f, h, r):
    """Planta de interior en su maceta: hojas largas arqueadas."""
    K.cil(B, f, 0, 0, 0, 0.14, 0.28, K.liso('#d8d4c8', 0.5), 12, rt=0.18, tapas=(False, True))
    for i in range(13):
        a, L, cae = r.uniform(0, 6.28), h * r.uniform(0.6, 1.0), r.uniform(0.2, 0.9)
        d = (math.cos(a), math.sin(a))
        P, C = [], []
        for j in range(6):
            t = j / 5
            q = 0.05 + L * 0.42 * t * (0.4 + cae * t)
            y = 0.28 + L * (t - 0.55 * cae * t * t)
            w = 0.030 * math.sin(PI * min(1, t * 0.92 + 0.10))
            P.append([f.p(d[0] * q - d[1] * w, y, d[1] * q + d[0] * w), f.p(d[0] * q + d[1] * w, y, d[1] * q - d[0] * w)])
            k = 0.6 + 0.5 * t
            C.append([(0.035 * k, 0.10 * k, 0.018 * k, 0.5), (0.05 * k, 0.14 * k, 0.025 * k, 0.5)])
        K.rejilla(B, 'flat', P, C, lambda a_, b_: (b_, a_))
        K.rejilla(B, 'flat', [q[::-1] for q in P], [q[::-1] for q in C], lambda a_, b_: (b_, a_))
        B.tri_count += 20


def _oficinas(B, ctx):
    """Ocho locales de un vano. Se ven desde la plaza a través de la banda de ventanas: fondo de 3,4 m, muebles contra el fondo y junto al cristal."""
    noche = ctx.noche
    # tipo, luz de noche, luz de día, cortina
    casos = [('gestoria', 0, 0, 'lamas'), ('gestoria', 0, 0, 'vene'), ('seguros', 1, 1, 'vene'), ('vacia', 0, 0, None), ('arqui', 0, 0, 'estor'), ('arqui', 0, 1, 'estor'), ('estudi', 1, 0, 'estor'), ('viatges', 0, 0, 'lamas')]
    z1, z0 = -0.14, -3.50
    for k, (tipo, ln, ld, cort) in enumerate(casos):
        r = b.azar('ofi', k)
        a, c = VANO * k + 0.06, min(VANO * (k + 1), LC) - 0.06
        lit = ln if noche else ld
        W = c - a
        pared = K.yeso(('#e4dfd2', '#dfe0dc', '#e2d6bf', '#d6cfc0', '#e8e6e0', '#e8e6e0', '#c9d4d2', '#e5d9c2')[k])
        f = FR.sub(a, Y_OFI, 0)
        B.poly('plaster', [f.p(0, 0, z0), f.p(W, 0, z0), f.p(W, 2.93, z0), f.p(0, 2.93, z0)], pared, 'lm', frame=f)
        B.poly('plaster', [f.p(0, 0, z1), f.p(0, 0, z0), f.p(0, 2.93, z0), f.p(0, 2.93, z1)], pared, 'lm', frame=f)
        B.poly('plaster', [f.p(W, 0, z0), f.p(W, 0, z1), f.p(W, 2.93, z1), f.p(W, 2.93, z0)], pared, 'lm', frame=f)
        B.poly('flat', [f.p(0, 0, z1), f.p(W, 0, z1), f.p(W, 0, z0), f.p(0, 0, z0)], K.liso('#8a8274', 0.6), 'vc')
        B.poly('plaster', [f.p(0, 2.93, z0), f.p(W, 2.93, z0), f.p(W, 2.93, z1), f.p(0, 2.93, z1)], K.yeso('#dedbd2'), 'lm', frame=f)
        B.poly('plaster', [f.p(W, 0, z1), f.p(0, 0, z1), f.p(0, 0.93, z1), f.p(W, 0.93, z1)], pared, 'vc', frame=f)
        # techo de placas: retícula y pantallas empotradas
        for i in range(1, 9):
            K.caja(B, f, 0.6 * i - 0.012, 0.6 * i + 0.012, 2.915, 2.93, z0, z1, K.liso('#efeee9', 0.5), 'b', trozo=9)
        for i in range(1, 6):
            K.caja(B, f, 0, W, 2.915, 2.93, z1 - 0.6 * i - 0.012, z1 - 0.6 * i + 0.012, K.liso('#efeee9', 0.5), 'fb', trozo=9)
        for u in (1.5, 3.9):
            on = lit and not (k == 2 and u > 3)
            q = [f.p(u - .28, 2.905, -1.63 - .28), f.p(u + .28, 2.905, -1.63 - .28), f.p(u + .28, 2.905, -1.63 + .28), f.p(u - .28, 2.905, -1.63 + .28)]
            B.quad_uv('emit' if on else 'flat', q, [(0, 0), (1, 0), (1, 1), (0, 1)], (1.0, 0.95, 0.86, 0.14 if noche else 0.03) if on else K.liso('#cfd0cc', 0.3), 'vc')
            if on and FO:
                _panel(ctx, f.p(u, 2.88, -1.63), 0.56, 2600, 4000, 'oficina')
        if lit and noche and FO:
            FO.ventana(ctx, f.p(W / 2, 1.8, 0.05), FR.W, W - 0.5, 1.5, 3800, 40.0)
        pl = lit * (0.10 if noche else 0.004)
        if tipo != 'vacia':
            _mesa_ofi(B, K.sub(f, 1.25, 0, -1.25, yaw=PI if k % 2 else 0.0), r, pl)
            if tipo != 'viatges':
                _mesa_ofi(B, K.sub(f, 3.95, 0, -1.40 - 0.2 * (k % 3), yaw=0.0 if k % 2 else PI), r, pl)
            _archivador(B, f.sub(0.25, 0, z0 + 0.005), 2.0, 2.05, r)
            _planta_ofi(B, f.sub(W - 0.45 if k % 2 else 0.42, 0, -0.62), r.uniform(1.2, 1.7), r)
        if tipo in ('gestoria', 'seguros'):
            _archivador(B, f.sub(2.6, 0, z0 + 0.005), 1.8, 2.05, r)
            K.rotulo(B, 'calendari', f, 4.8, 1.55, z0 + 0.012, dorso=False)
        elif tipo == 'arqui':
            for i, (u, w_, h_) in enumerate(((2.9, 0.9, 0.62), (3.95, 0.62, 0.9), (4.8, 0.55, 0.42))):      # planos en la pared
                K.caja(B, f, u - w_ / 2, u + w_ / 2, 1.55 - h_ / 2, 1.55 + h_ / 2, z0, z0 + 0.012, K.liso('#eeece4', 0.7), 'frlt')
                for j in range(7):
                    q = (r.uniform(-w_, w_) * 0.4, r.uniform(-h_, h_) * 0.4)
                    K.caja(B, f, u + min(q), u + max(q) + 0.05, 1.55 + r.uniform(-h_, h_) * 0.4, 1.55 + r.uniform(-h_, h_) * 0.4 + 0.004, z0 + 0.0125, z0 + 0.013, K.liso('#3a5f8a', 0.7), 'f')
            m = K.sub(f, 2.9, 0.92, -0.70, cab=0.9)                                  # tablero de dibujo
            K.bloque(B, 'flat', m, -0.6, 0.6, -0.40, 0.40, -0.02, 0.0, 0.004, K.liso('#e8e4d6', 0.5), 'u', 1)
            K.tubo(B, f, [(2.9, 0.0, -0.75), (2.9, 0.9, -0.75)], 0.03, K.liso('#3a3a3c', 0.4), 8)
        elif tipo == 'estudi':
            K.cuerpo(B, [f.p(4.0, 1.75, -0.9), f.p(3.78, 1.78, -0.75), f.p(3.55, 1.80, -0.60)], [0.06, 0.16, 0.30], 10, (0.02, 0.02, 0.022), 0.5)     # paraguas de flash
            K.tubo(B, f, [(4.0, 0.0, -0.9), (4.0, 1.75, -0.9)], 0.012, K.liso('#1d1e20', 0.4), 6)
            K.rotulo(B, 'mapa_costa', f, 3.6, 1.7, z0 + 0.02, 1.4)
        elif tipo == 'viatges':
            K.rotulo(B, 'mapa_costa', f, 3.7, 1.6, z0 + 0.02, 1.7)
            K.rotulo(B, 'platja_avis', f, 5.0, 1.6, z0 + 0.02)
        else:                                                                       # vacía: cables, un cubo de pintura y el cartel en el cristal
            for i in range(5):
                u = r.uniform(0.6, W - 0.6)
                K.tubo(B, f, [(u, 2.92, -1.8), (u + 0.05, 2.6, -1.78), (u - 0.03, 2.35, -1.83)], 0.004, K.liso('#d8d4c8', 0.5), 4)
            K.cil(B, f, 3.4, 0, -0.75, 0.14, 0.32, K.liso('#e6e2d6', 0.4), 14, rt=0.16)
            K.caja(B, K.sub(f, 1.9, 0, -0.8, yaw=0.5), -0.3, 0.3, 0, 0.42, -0.2, 0.2, K.liso('#a88555', 0.9), 'frltk')
            K.rotulo(B, 'lloguer', FR, VANO * k + 1.55, 29.45, -0.115, 0.95)
        # cortinas, cada hoja a su altura
        for q in range(2):
            g = FR.sub(VANO * k + 0.32 + q * 2.5, Y_ALF + 0.03, -0.22)
            if cort == 'vene':
                K.veneciana(B, g, 2.36, 1.64, (0.95, 0.42, 0.62, 0.28)[(2 * k + q) % 4], (0.9, 0.35, 0.5)[(k + q) % 3], '#cfccc2', ('vn', k, q))
            elif cort == 'estor':
                K.estor(B, g, 2.36, 1.64, (0.30, 0.85, 0.12, 0.55)[(2 * k + q) % 4], ('#e2dccb', '#cdb98f', '#d9d7d0')[k % 3], ('es', k, q), 0.10 if lit and noche else 0.0)
            elif cort == 'lamas':
                K.lamas_verticales(B, g, 2.40, 1.66, (0.0, 0.45, 0.25)[(k + q) % 3], (0.35, 1.0)[q], '#d8d0ba', ('la', k, q))


def _panel(ctx, p, lado, lumenes, K_, n='plafon', grupo='noche', alto=None, dir_=(0.0, -1.0, 0.0), escala=1.0):
    """Luminaria plana horneada (rectángulo que mira hacia abajo). Solo si hay fotometria.py."""
    if not FO:
        return None
    d = dict(n=n, p=[round(float(x), 3) for x in p], color=FO.color(K_), intensity=round(lumenes / PI / FO.LUX * escala, 4), distance=12, forma='rect', dir=[round(float(x), 4) for x in dir_],
             eje=[round(x, 4) for x in FR.U], largo=round(lado, 3), alto=round(alto or lado, 3), grupo=grupo, horno=True, rebote=True)
    ctx.lights.append(d)
    return d


# ------------------------------------------------------------------------------------------------ cubierta
def _cubierta(B, ctx):
    r = b.azar('cubierta')
    b.tapa(B, 'mp_hormigon', [PLANTA], Y_CUB, b.rgba((1.0, 0.62, 0.46)), 'lm', giro=math.atan2(FR.U[2], FR.U[0]))
    d = off(-0.22)
    for i in range(3):                                                             # cara de dentro del peto
        p, q = d[i], d[i + 1]
        b.cinta(B, 'mp_enfoscado', [(p[0], Y_CUB - 0.02, p[1]), (q[0], Y_CUB - 0.02, q[1])], [(p[0], Y_PETO, p[1]), (q[0], Y_PETO, q[1])], K.enf(GRIS_B, 0.95), 'lm')
    P = [S1] + FONDO[::-1] + [N1]                                                 # traseras: paño liso hasta el suelo
    for p, q in zip(P, P[1:]):
        fr, W = b.marco(p, q)
        y = min(float(D.altura(*p)), float(D.altura(*q))) - 0.35
        b.muro(B, 'mp_enfoscado', fr, W, y, Y_PETO, [], K.enf(CREMA, 0.92), 'lm', None)
        i = fr.sub(0, 0, -0.22)
        b.cinta(B, 'mp_enfoscado', [i.p(W, Y_CUB, 0), i.p(0, Y_CUB, 0)], [i.p(W, Y_PETO, 0), i.p(0, Y_PETO, 0)], K.enf(GRIS_B, 0.95), 'lm')
        b.tapa(B, 'mp_hormigon', [[xz(0, 0.05, fr), xz(W, 0.05, fr), xz(W, -0.24, fr), xz(0, -0.24, fr)]], Y_PETO + 0.06, b.rgba((1.9, 1.84, 1.74)), 'vc')
    # claraboya grande (en la ortofoto, un rectángulo blanco de 4 × 6 m) y otra menor
    for u, w, a, c in ((26.6, -9.0, 3.0, 2.1), (13.4, -8.2, 1.2, 1.2)):
        f = FR.sub(u, Y_CUB, w)
        K.caja(B, f, -a, a, 0, 0.32, -c, c, K.enf('#d9d3c5'), 'frlk', 'mp_enfoscado')
        for s, wa, wb in ((1, c, 0.0), (-1, 0.0, -c)):
            ya, yb = (0.34, 1.0) if s > 0 else (1.0, 0.34)
            n = int(a / 0.5)
            for i in range(n):
                x0, x1 = -a + 2 * a * i / n, -a + 2 * a * (i + 1) / n
                B.quad_uv('flat', [f.p(x0, ya, wa), f.p(x1, ya, wa), f.p(x1, yb, wb), f.p(x0, yb, wb)], [(0, 0), (1, 0), (1, 1), (0, 1)], K.liso('#dfe3dd', 0.25, r.uniform(0.85, 1.02)), 'vc')
                K.tubo(B, f, [(x0, ya, wa), (x0, yb + 0.01, wb)], 0.018, K.liso('#a9acad', 0.4), 4)
        for s in (-1, 1):
            q = [f.p(s * a, 0.32, c), f.p(s * a, 0.32, -c), f.p(s * a, 1.0, 0.0)]
            B.poly('flat', q if s > 0 else q[::-1], K.liso('#cdd1cb', 0.3), 'vc')
    # máquinas de aire sobre sus bancadas, chimeneas y antena
    for g, (u, w) in enumerate(((5.0, -7.4), (15.4, -10.4), (31.5, -10.0), (39.6, -6.2))):
        f = K.sub(FR, u, Y_CUB, w, yaw=(0.0, PI, 0.0, -0.05)[g])
        for i in range(3 - g % 2):
            x = i * 1.18 - 0.9
            for s in (-0.3, 0.3):
                K.caja(B, f, x + s - 0.04, x + s + 0.04, 0, 0.22, -0.1, 0.5, K.liso('#8d9092', 0.6), 'frlkt')
            K.aire(B, f.sub(x, 0.22, 0), 0.95, r.choice((0.72, 0.92, 1.28)), 0.34, ('cub', g, i), False, '#d9d6cb', False)
        K.tubo(B, f, [(-1.3, 0.12, -0.25), (2.0, 0.12, -0.25), (2.4, 0.10, -1.2)], 0.05, K.liso('#c7c0ae', 0.85), 6)
    for u, w, h, q in ((9.4, -5.2, 1.0, 0.20), (10.2, -5.6, 0.8, 0.13), (21.2, -4.6, 0.7, 0.12), (34.8, -5.0, 1.15, 0.22), (41.6, -9.5, 0.9, 0.16)):
        p = FR.p(u, Y_CUB, w)
        K.extractor(B, p[0], p[1], p[2], q, h, clave=u)
    f = FR.sub(19.6, Y_CUB, -6.0)
    K.tubo(B, f, [(0, 0, 0), (0, 3.4, 0)], 0.022, K.liso('#b4b7b9', 0.4), 6)
    K.tubo(B, f, [(-0.55, 3.2, 0.1), (0.75, 3.2, -0.1)], 0.012, K.liso('#b4b7b9', 0.4), 5)
    for i in range(11):
        x = -0.5 + i * 0.12
        h = 0.36 - 0.018 * i
        K.tubo(B, f, [(x, 3.2 - h, 0.1 - 0.018 * i), (x, 3.2 + h, 0.1 - 0.018 * i)], 0.004, K.liso('#b4b7b9', 0.4), 3)
    for a in (0.4, 2.5, 4.6):
        K.tubo(B, f, [(0, 2.6, 0), (2.0 * math.cos(a), 0.02, 2.0 * math.sin(a))], 0.0025, K.liso('#77797b', 0.4), 3)


# ------------------------------------------------------------------------------------------------ planta baja: piezas comunes
F_T = FR.sub(0, 0, -FONDO_S)                                                       # plano de las tiendas del paño central
U_T0, U_T1 = FONDO_S * T_S, LC - FONDO_S * T_N                                     # donde empieza y acaba ese plano


def _cierra(B, u0, u1, sup='glass', fr=F_T, y0=Y_SOP - 0.1):
    """Colisión de una tienda cerrada: el plano del escaparate entero."""
    q = [fr.p(u0, y0, 0), fr.p(u1, y0, 0), fr.p(u1, Y_TECHO, 0), fr.p(u0, Y_TECHO, 0)]
    b.col_tris(B, q, [(0, 1, 2), (0, 2, 3)], sup)


def _local(B, ctx, u0, u1, fondo, suelo='#8a8274', pared='#ddd6c6', techo='#e6e3da', alto=2.95, mat_s='flat', fr=F_T, bies=0.0):
    """Caja de un local visto desde fuera: suelo, fondo, costados y techo. Devuelve el marco (u desde u0, v desde el suelo, w = 0 en el escaparate)."""
    f, W, z = fr.sub(u0, Y_SOP, 0), u1 - u0, -fondo
    s = bies * fondo                                                               # bies: lo que se cierra el costado izquierdo por metro de fondo (local de esquina)
    m = 'plaster'
    B.poly(m, [f.p(s, 0, z), f.p(W, 0, z), f.p(W, alto, z), f.p(s, alto, z)], K.yeso(pared), 'lm', frame=f)
    B.poly(m, [f.p(0, 0, 0), f.p(s, 0, z), f.p(s, alto, z), f.p(0, alto, 0)], K.yeso(pared), 'lm', frame=f)
    B.poly(m, [f.p(W, 0, z), f.p(W, 0, 0), f.p(W, alto, 0), f.p(W, alto, z)], K.yeso(pared), 'lm', frame=f)
    B.poly(m, [f.p(s, alto, z), f.p(W, alto, z), f.p(W, alto, 0), f.p(0, alto, 0)], K.yeso(techo), 'lm', frame=f)
    n = max(1, int(W / 1.2))
    if mat_s == 'flat':
        for i in range(n):
            for j in range(3):
                x = lambda i, j: s * j / 3 + (W - s * j / 3) * i / n  # noqa: E731
                B.poly('flat', [f.p(x(i, j), 0.004, z * j / 3), f.p(x(i + 1, j), 0.004, z * j / 3), f.p(x(i + 1, j + 1), 0.004, z * (j + 1) / 3), f.p(x(i, j + 1), 0.004, z * (j + 1) / 3)], K.liso(suelo, 0.4), 'vc')
    else:
        B.poly(mat_s, [f.p(0, 0.004, 0), f.p(W, 0.004, 0), f.p(W, 0.004, z), f.p(0, 0.004, z)], suelo, 'lm', frame=f)
    return f, W


def _muro_t(B, u0, u1, huecos, tinte=CREMA, mat='plaster', fr=F_T, y0=None):
    """Paño ciego del plano de tiendas (entre escaparates, antepechos y frentes de letrero)."""
    y0 = Y_SOP if y0 is None else y0
    f = fr.sub(u0)
    b.muro(B, mat, f, u1 - u0, y0 - 0.02, Y_TECHO, [(a - u0, c, d - u0, e) for a, c, d, e in huecos], K.yeso(tinte) if mat == 'plaster' else tinte, 'lm', None)
    for a, c, d, e in huecos:                                                       # derrames de 14 cm
        for (p, q) in (((a, c), (a, e)), ((d, e), (d, c)), ((a, e), (d, e)), ((d, c), (a, c))):
            if p[1] == q[1] == y0 or p[1] == q[1] and p[1] <= y0 + 0.02:
                continue
            P = [fr.p(*p, 0), fr.p(*q, 0), fr.p(*q, -0.14), fr.p(*p, -0.14)]
            B.poly(mat, P[::-1], K.yeso(tinte, 0.95) if mat == 'plaster' else tinte, 'vc', frame=fr)


def _rodapie(B, u0, u1, fr=F_T, alto=0.12):
    K.barra(B, 'mp_terrazo', fr, 'u', u0, u1, [(Y_SOP - 0.01, -0.005), (Y_SOP - 0.01, 0.014), (Y_SOP + alto - 0.004, 0.014), (Y_SOP + alto, 0.010), (Y_SOP + alto, -0.005)], b.rgba((0.78, 0.76, 0.74)), False, True, 1.4)


def luna(B, fr, u0, u1, v0, v1, color=K.ALUMINIO, partes=1, sucio=0.25, g=0.045, w=-0.05):
    """Escaparate de luna grande con su cerco; partes: lunas a tope."""
    f = fr.sub(u0, v0, w)
    W, H = u1 - u0, v1 - v0
    K.cerco(B, f, 0, W, 0, H, -0.06, 0.02, g, K.pint(color))
    for i in range(partes):
        a = (W - 2 * g) / partes
        K.vidrio(B, f, g + a * i, g + a * (i + 1), g, H - g, -0.02, sucio)
        if i:
            K.caja(B, f, g + a * i - 0.003, g + a * i + 0.003, g, H - g, -0.024, -0.017, K.GOMA, 'f')


# ------------------------------------------------------------------------------------------------ banco
def _banco(B, ctx):
    n = ctx.noche
    y = Y_SOP
    e = 1.0 if n else SONDEO
    # hace esquina: el tabique entre el local central y el escaparate sur entra BIES m hacia la derecha por metro de fondo; visto desde el sur, `corte`
    BIES, HONDO = 0.20, 0.62
    corte = math.tan(2 * math.atan(T_S) - math.atan(BIES))
    # paño central: u de 1,8 (esquina) a 5,3. Puerta con el cajero dentro del vestíbulo y luna
    u0, u1 = U_T0, 5.38
    az = K.pint('#17427f')
    _muro_t(B, u0, 5.5, [(u0 + 0.12, y, u0 + 1.12, y + 2.45), (u0 + 1.22, y, u1 - 0.95, y + 2.45), (u1 - 0.86, y + 0.62, u1 - 0.12, y + 1.86)], '#d3d6d8')
    f, W = _local(B, ctx, u0, 5.44, 3.6, pared='#dfe2e2', suelo='#9a9890', bies=BIES)
    K.puerta_vidrio(B, F_T.sub(u0 + 0.13, y, -0.02), 0.98, 2.43, 0.0, 'i', '#8f9498', 0.2, 'empenyeu')
    luna(B, F_T, u0 + 1.22, u1 - 0.95, y, y + 2.45, '#8f9498', 1, 0.2)
    # cajero empotrado en la fachada
    g = F_T.sub(u1 - 0.49, y + 1.24, 0)
    K.bloque(B, 'mp_metal_pintado', g, -0.42, 0.42, -0.67, 0.67, -0.02, 0.035, 0.012, az, 'v', 2)
    K.lamina(B, 'mp_rotulos', g, -0.36, 0.36, -0.60, 0.605, 0.036, (1, 1, 1, e * 0.9), K.SG.ROTULOS.uv('caixer_frontal'), 'vc', 0.4)
    K.caja(B, g, -0.40, 0.40, -0.655, -0.60, 0.035, 0.13, K.liso('#6d7378', 0.4), 'frltb')
    for s in (-1, 1):
        K.caja(B, g, s * 0.40 - 0.008, s * 0.40 + 0.008, -0.62, 0.62, 0.035, 0.16, K.liso('#5d6469', 0.35), 'frlkt')
    K.cajon_rotulo(B, 'caixer', F_T, u1 - 0.49, y + 2.13, 0.10, e)
    K.cajon_rotulo(B, 'banc', F_T, (u0 + 5.44) / 2, y + 2.80, 0.13, e, ancho=3.5, alto=0.45)
    # interior
    K.rotulo(B, 'cartell_oficina_a', f, W - 0.9, 1.45, -3.58, 0.9, 1.25, 0.5 * e, dorso=False)
    K.rotulo(B, 'cartell_oficina_b', f, 2.0, 1.30, -0.34, 0.6, 0.83, 0.5 * e)
    K.caja(B, f, 1.9, 3.4, 0, 1.05, -2.9, -2.3, K.liso('#d9dcde', 0.4), 'frlt')
    K.caja(B, f, 1.85, 3.45, 1.05, 1.09, -2.95, -2.2, K.liso('#17427f', 0.35), 'frltb')
    K.caja(B, f, 1.9, 3.4, 0.05, 0.12, -2.3, -2.295, K.liso('#17427f', 0.35), 'f')
    for u in (0.95, 1.47):
        q = f.sub(u, 0, -2.6)
        K.bloque(B, 'flat', q, -0.22, 0.22, 0.38, 0.44, -0.2, 0.22, 0.015, K.liso('#2c5a94', 0.7), 'u', 1)
        K.bloque(B, 'flat', q, -0.22, 0.22, 0.52, 0.84, -0.24, -0.20, 0.015, K.liso('#2c5a94', 0.7), 'u', 1)
        K.tubo(B, q, [(-0.18, 0, 0.18), (-0.18, 0.4, 0.18), (-0.18, 0.55, -0.22)], 0.012, K.ACERO, 6)
        K.tubo(B, q, [(0.18, 0, 0.18), (0.18, 0.4, 0.18), (0.18, 0.55, -0.22)], 0.012, K.ACERO, 6)
    for u in (1.0, 2.9):
        K.plafon(B, f.sub(u, 2.95, -1.4), 0.56, 1.0, (0.93, 0.97, 1.0), luz_max=0.18 if n else 0.02)
        if n:
            _panel(ctx, f.p(u, 2.85, -1.4), 0.5, 1500, 4300, 'banc')
    # ala sur: tres lunas con vinilo a media altura
    fs = FS.sub(0, 0, -FONDO_S)
    v1 = LS - FONDO_S * T_S
    _muro_t(B, 5.4, v1, [(5.7, y + 0.02, 8.2, y + 2.45), (8.35, y + 0.02, v1 - 0.12, y + 2.45)], '#d3d6d8', fr=fs)
    for a, c in ((5.7, 8.2), (8.35, v1 - 0.12)):
        f2 = fs.sub(a, y + 0.02, -0.05)
        K.cerco(B, f2, 0, c - a, 0, 2.43, -0.06, 0.02, 0.045, K.pint('#8f9498'))
        K.vidrio(B, f2, 0.045, c - a - 0.045, 0.045, 2.385, -0.02, 0.2)
        K.lamas_verticales(B, f2.sub(0.06, 0.02, -0.22), c - a - (0.12 if a < 6 else 0.36), 2.34, 0.0, 0.25 if a < 6 else 0.12, '#dfe2e0', ('bs', a))
        q = f2.sub(0, 0, -HONDO)
        z = HONDO + 0.05
        x = min(c - a + 0.10, v1 - z * corte - a - 0.05)                         # sin tocar el tabique del local central
        e = x + z * corte if a > 6 else x
        gris = K.liso('#8d9192', 0.8)
        K.lamina(B, 'flat', q, -0.05, x, 0.0, 2.5, 0.0, gris, trozo=0.6)
        for v, col, P in ((2.5, '#c9cccb', [(-0.05, 0), (x, 0), (e, z), (-0.05, z)]), (0.0, '#8a8c88', [(-0.05, z), (e, z), (x, 0), (-0.05, 0)])):
            B.poly('flat', [q.p(m, v, t) for m, t in P], K.liso(col, 0.8), 'vc')     # techo y suelo del escaparate
        if a < 6:
            K.lamina(B, 'flat', Frame(q.p(-0.05, 0, z), tuple(-k for k in q.W), q.V, q.U), 0.0, z, 0.0, 2.5, 0.0, gris, trozo=0.6)
        else:                                                                       # tabique al bies
            L = math.hypot(e - x, z)
            k, m = (e - x) / L, z / L
            K.lamina(B, 'flat', Frame(q.p(x, 0, 0), tuple(k * i + m * j for i, j in zip(q.U, q.W)), q.V, tuple(k * j - m * i for i, j in zip(q.U, q.W))), 0.0, L, 0.0, 2.5, 0.0, gris, trozo=0.6)
        K.caja(B, f2, 0.05, c - a - 0.05, 0.75, 1.55, -0.019, -0.0185, K.liso('#dfe6ec', 0.6), 'f')
    K.cajon_rotulo(B, 'banc', fs, 8.4, y + 2.80, 0.13, e, ancho=4.2)
    _cierra(B, u0, 5.5)
    _cierra(B, 0.0, v1, fr=fs)
    if n and FO:
        FO.rotulo(ctx, F_T.p((u0 + 5.44) / 2, y + 2.80, 0.14), FR.W, 3.5, 0.45, (0.16, 0.30, 0.62), luminancia=110.0)
        FO.escaparate(ctx, F_T.p(3.3, y + 1.3, 0.02), FR.W, 1.6, 2.2, 4500, 90.0)
        FO.rotulo(ctx, F_T.p(u1 - 0.49, y + 1.4, 0.05), FR.W, 0.7, 1.0, (0.35, 0.55, 0.9), luminancia=60.0)
    # resto del ala sur: persianas echadas
    _muro_t(B, 0.0, 5.4, [(0.4, y, 2.7, y + 2.5), (3.0, y, 5.2, y + 2.5)], CREMA, fr=fs)
    for i, (a, w_, c) in enumerate(((0.4, 2.3, '#8a8f92'), (3.0, 2.2, '#6d7f74'))):
        K.persiana_enrollable(B, fs.sub(a, y, -0.06), w_, 2.5, 1.0, 'lamas', c, paso=0.12, golpe=(1.3, 0.7, 0.03) if i else None, clave=('sur', i))
        K.calca(B, 'pintada_b', fs, a + 1.1, y + 1.35, -0.045, fuerza=0.95) if i else None
    for v in (LS - 2.6, LS - 7.0):
        K.plafon(B, FS.sub(v, Y_TECHO, -1.6), 0.30, 1.0 if n else 0.0)
        if n:
            _panel(ctx, FS.p(v, Y_TECHO - 0.1, -1.6), 0.26, 900, 3000, 'soportal')


# ------------------------------------------------------------------------------------------------ restaurante cerrado
def _restaurante(B, ctx):
    n, y = ctx.noche, Y_SOP
    u0, u1 = 5.5, 16.36
    ver = '#23504a'
    huec = [(5.80, y, 6.86, y + 2.35), (7.0, y + 0.55, 10.7, y + 2.35), (11.3, y, 16.0, y + 2.35)]
    _muro_t(B, u0, u1 + 0.14, huec, '#cfc6b2')
    f, W = _local(B, ctx, u0 + 0.06, u1, 5.2, pared='#d9c9a6', techo='#d6d0c2', mat_s='mp_azulejo', suelo=b.rgba((0.62, 0.36, 0.26)))
    # zócalo de azulejo del interior
    B.poly('mp_azulejo', [f.p(0, 0, -5.19), f.p(W, 0, -5.19), f.p(W, 1.2, -5.19), f.p(0, 1.2, -5.19)], b.rgba((0.55, 0.72, 0.74)), 'lm', frame=f)
    K.puerta_vidrio(B, F_T.sub(6.85, y, -0.03), 1.04, 2.33, 0.0, 'd', ver, 0.35, 'estireu')
    luna(B, F_T, 7.0, 10.7, y + 0.55, y + 2.35, ver, 2, 0.4)
    K.caja(B, F_T, 6.95, 10.75, y + 0.51, y + 0.55, -0.10, 0.05, K.b.rgba((0.95, 0.92, 0.88)), 'frltb', 'mp_terrazo')
    for i in range(4):                                                              # plegable de cuatro hojas
        a = 4.7 / 4
        g = F_T.sub(11.3 + a * i, y, -0.05)
        K.cerco(B, g, 0.004, a - 0.004, 0.01, 2.34, -0.045, 0.0, 0.06, K.pint(ver))
        K.vidrio(B, g, 0.064, a - 0.064, 0.07, 2.28, -0.02, 0.4)
    K.rotulo(B, 'gavina', F_T, 8.35, y + 2.74, 0.055, 4.5)
    K.caja(B, F_T, 6.10, 10.60, y + 2.47, y + 3.01, 0.0, 0.052, K.liso('#16302d', 0.6), 'lrtb')
    for u in (6.9, 8.35, 9.8):                                                      # apliques de cuello de cisne
        K.tubo(B, F_T, [(u, y + 3.05, 0.0), (u, y + 3.07, 0.16), (u, y + 3.05, 0.34), (u, y + 2.98, 0.40)], 0.010, K.liso('#1c1c1e', 0.4), 6)
        K.cil(B, K.sub(F_T, u, y + 2.99, 0.40, cab=0.5), 0, -0.10, 0, 0.085, 0.10, K.liso('#23504a', 0.4), 12, 'v', rt=0.02, tapas=(False, False), dentro=True)
    K.rotulo(B, 'menu', F_T, 11.02, y + 1.55, 0.025, 0.42, 0.60)
    K.caja(B, F_T, 10.79, 11.25, y + 1.23, y + 1.87, 0.0, 0.023, K.liso('#3b2a1c', 0.5), 'lrtb')
    K.rotulo(B, 'tancat', F_T, 6.33, y + 1.55, -0.030, dorso=True)
    # dentro: barra, estantería, nevera con luz, mesas con las sillas del revés
    K.caja(B, f, 0.4, 5.6, 0, 1.08, -4.2, -3.6, K.b.rgba((0.55, 0.72, 0.74)), 'frl', 'mp_azulejo')
    K.bloque(B, 'mp_madera', f, 0.35, 5.65, 1.08, 1.13, -4.25, -3.5, 0.012, b.rgba((1.2, 1.1, 1.0)), 'u', 2)
    r = b.azar('bar')
    for v in (1.45, 1.80, 2.15):
        K.caja(B, f, 0.6, 4.3, v - 0.02, v, -5.18, -4.95, K.b.rgba((1.1, 1.0, 0.9)), 'ftb', 'mp_madera')
        u = 0.7
        while u < 4.2:
            c = r.choice(((0.05, 0.10, 0.04), (0.16, 0.07, 0.02), (0.30, 0.34, 0.33), (0.40, 0.22, 0.05), (0.03, 0.05, 0.03)))
            K.cuerpo(B, [f.p(u, v + h, -5.06) for h in (0, 0.19, 0.23, 0.29)], [0.036, 0.036, 0.013, 0.012], 6, c, 0.12, umbra=0.7)
            u += r.uniform(0.085, 0.16)
    g = f.sub(4.9, 0, -5.15)                                                       # vitrina de bebidas
    K.caja(B, g, -0.32, 0.32, 0, 1.95, 0, 0.55, K.liso('#e6e8e8', 0.35), 'lrt')
    e = 1.0 if n else SONDEO
    K.rotulo(B, 'nevera_capcal', g, 0, 1.84, 0.556, 0.62, 0.18, e, dorso=False)
    K.caja(B, g, -0.29, 0.29, 0.10, 1.70, 0.05, 0.06, (0.90, 0.97, 1.0, 0.07 if n else 0.006), 'f', 'emit')
    for v in (0.35, 0.72, 1.09, 1.43):
        K.caja(B, g, -0.29, 0.29, v - 0.02, v - 0.01, 0.06, 0.50, K.liso('#c9ccce', 0.4), 'ft')
        for i in range(8):
            K.genero(B, 'llaunes' if i % 2 else 'ampolles', g, -0.245 + i * 0.07, v + 0.105, 0.46, 0.062, 0.23, 0.25, parte=((i % 8) / 8, 0, (i % 8 + 1) / 8, 1))
    K.vidrio(B, g, -0.29, 0.29, 0.08, 1.72, 0.55, 0.1)
    mesas = ((1.6, -1.2, 0.05), (3.0, -2.2, -0.08), (6.6, -1.3, 0.1), (8.2, -1.2, -0.05), (9.7, -1.35, 0.03), (7.4, -2.9, 0.12), (9.1, -3.0, -0.1))
    for i, (u, w, a) in enumerate(mesas):
        q = K.sub(f, u, 0, w, yaw=a)
        K.mesa(B, q, 0.75, '#8a6a45')
        for s in ((-1, 1) if i < 5 else (1,)):                                      # del revés: el asiento se apoya en el tablero
            m = Frame(q.p(0.17 * s, 0.73 + 0.455, 0.02 * s), tuple(-x for x in q.U), tuple(-x for x in q.V), tuple(x * s for x in q.W))
            m = Frame(m.O, tuple(x * s for x in (tuple(-y_ for y_ in q.U))), tuple(-x for x in q.V), tuple(x * s for x in q.W))
            if K.v_dot(K.v_cross(m.U, m.V), m.W) < 0:
                m = Frame(m.O, tuple(-x for x in m.U), m.V, m.W)
            K.silla(B, m, '#a77a48', patas='#3a2c20', basta=True)
    if n:
        FO and FO.interior(ctx, g.p(0, 1.2, 0.75), 'bar', 260, 6500)
        for u in (2.6, 7.6):                                                       # las lámparas del comedor: están recogiendo
            FO and FO.interior(ctx, f.p(u, 2.35, -2.1), 'bar', 900, 2700)
    # toldos: abierto, a medias
    for u, W_, est in ((5.95, 4.6, 'medio'), (11.42, 4.65, 'abierto')):
        K.toldo(B, FR.sub(u, 26.92, -0.02), W_, 2.55, 0.62, est, ('#a3262a', '#8c1f24'), 0.29, 0.22, 0.45, True, ('gav', u), luz=0.0)
    _cierra(B, u0, u1 + 0.14)


# ------------------------------------------------------------------------------------------------ portal de las oficinas
def _portal(B, ctx):
    n, y = ctx.noche, Y_SOP
    u0, u1 = 16.5, 19.2
    _muro_t(B, u0, u1, [(16.95, y, 18.85, y + 2.55)], '#d9d0bf')
    f, W = _local(B, ctx, 16.6, 19.1, 4.4, pared='#d8d0bf', mat_s='mp_terrazo', suelo=b.rgba((0.9, 0.88, 0.86)))
    g = F_T.sub(16.95, y, -0.06)
    c = K.pint(K.GRANATE)
    K.cerco(B, g, 0, 1.90, 0, 2.55, -0.06, 0.02, 0.05, c, junta=False, lados='lrt')
    K.caja(B, g, 0.05, 1.85, 2.10, 2.15, -0.05, 0.01, c, 'ftb', 'mp_metal_pintado')
    K.vidrio(B, g, 0.05, 1.85, 2.15, 2.50, -0.02, 0.3)
    K.puerta_vidrio(B, g.sub(0.05, 0, 0), 0.98, 2.10, 0.0, 'i', K.GRANATE, 0.25, 'empenyeu')
    K.cerco(B, g, 1.04, 1.85, 0.0, 2.10, -0.04, 0.0, 0.05, c)
    K.vidrio(B, g, 1.09, 1.80, 0.05, 2.05, -0.02, 0.3)
    K.bloque(B, 'flat', F_T, 16.62, 16.78, y + 1.28, y + 1.60, 0.0, 0.028, 0.008, K.liso('#77797b', 0.4), 'v', 2)
    K.rotulo(B, 'interfon', F_T, 16.70, y + 1.44, 0.0285, dorso=False, luz=0.5 if n else 0.0)
    K.rotulo(B, 'directori', F_T, 19.02, y + 1.52, 0.012, 0.30, 0.40)
    # dentro: escalera, buzones, luz
    for i in range(12):
        K.caja(B, f, 0.9, W, 0.172 * i, 0.172 * (i + 1), -4.4, -1.55 - 0.27 * i, b.rgba((0.95, 0.93, 0.9)), 'ft', 'mp_terrazo')
        K.caja(B, f, 0.86, 0.90, 0, 0.172 * (i + 1) + 0.04, -1.55 - 0.27 * (i + 1), -1.55 - 0.27 * i, b.rgba((0.85, 0.83, 0.8)), 'lft', 'mp_terrazo')
    P = [f.p(0.88, 0.172 * i + 0.17, -1.6 - 0.27 * i) for i in (0, 10)]
    K.barandilla(B, P, 'barrotes', 0.90, '#2a2a2c', colision=False)
    b_ = Frame(f.p(0.0, 1.35, -1.9), tuple(-x for x in f.W), f.V, f.U)
    K.caja(B, b_, -0.60, 0.60, -0.43, 0.43, 0.0, 0.16, K.liso('#7a1f28', 0.4), 'lrtb')
    K.rotulo(B, 'bustia', b_, 0, 0, 0.161, 1.2, 0.86, dorso=False)
    K.plafon(B, f.sub(1.0, 2.95, -1.2), 0.32, 1.0, (1.0, 0.86, 0.66), True, luz_max=0.20 if n else 0.02)
    if n:
        _panel(ctx, f.p(1.0, 2.8, -1.2), 0.3, 1100, 2900, 'portal')
        FO and FO.escaparate(ctx, F_T.p(17.9, y + 1.2, 0.0), FR.W, 1.6, 2.2, 2900, 55.0)
    _cierra(B, u0, u1)


# ------------------------------------------------------------------------------------------------ L'Hora Blava
def _hora(B, ctx):
    n, y = ctx.noche, Y_SOP
    u0, u1 = 19.2, 24.6
    neg = '#191715'
    _muro_t(B, u0, u1, [(19.55, y + 0.42, 22.7, y + 2.35), (22.95, y, 24.2, y + 2.35)], K.liso(neg, 0.38), 'flat')
    f, W = _local(B, ctx, 19.3, 24.5, 2.6, pared='#23282f', techo='#1d1d1f', suelo='#2e2a26')
    luna(B, F_T, 19.55, 22.7, y + 0.42, y + 2.35, '#2a2826', 1, 0.2, w=-0.10)
    K.puerta_vidrio(B, F_T.sub(24.20, y, -0.12), 1.25, 2.33, 0.0, 'd', '#2a2826', 0.2)
    K.persiana_enrollable(B, F_T.sub(19.55, y + 0.42, -0.035), 3.15, 1.93, 1.0, 'reja', '#8a8d90', clave='hb1')
    K.persiana_enrollable(B, F_T.sub(22.95, y, -0.035), 1.25, 2.35, 1.0, 'reja', '#8a8d90', clave='hb2')
    a = K.letras(B, 'L’HORA BLAVA', F_T.sub(20.25, y + 2.68, 0), 0.215, 0.028, '#c9a04a', 'romana', 0.018, rug=0.28)
    K.rotulo(B, 'hora_sub', F_T, 20.25 + a / 2, y + 2.52, 0.006, 1.6, 0.15, dorso=False)
    # expositor: gradas de terciopelo con bustos y relojes
    r = b.azar('hora')
    for i, (w0, w1, h) in enumerate(((-0.55, -0.14, 0.50), (-0.95, -0.55, 0.74), (-1.35, -0.95, 1.0))):
        K.caja(B, f, 0.28, 3.40, 0, h, w0, w1, K.liso('#1c2c46', 0.95), 'ft')
        u = 0.45
        while u < 3.25:
            if r.random() < 0.55:                                                   # busto con collar
                q = f.sub(u, h, (w0 + w1) / 2)
                K.cuerpo(B, [q.p(0, v, 0) for v in (0, 0.01, 0.05, 0.12, 0.17, 0.20)], [0.0, 0.045, 0.062, 0.040, 0.022, 0.0], 8, (0.05, 0.055, 0.07), 0.9, ex=1.0, ey=0.6, umbra=0.8)
                B.tube('steel', [q.p(0.040 * math.sin(t), 0.135 - 0.055 * (1 - math.cos(t)) / 2 - 0.02 * math.sin(t / 2), 0.036 + 0.004 * math.cos(t)) for t in np.linspace(-PI, PI, 11)], 0.0022, 3, (0.85, 0.66, 0.30, 0.2) if r.random() < 0.6 else (0.8, 0.8, 0.8, 0.2))
                u += r.uniform(0.17, 0.26)
            else:                                                                   # reloj en su almohadilla
                q = K.sub(f, u, h, (w0 + w1) / 2, cab=-0.6)
                K.caja(B, q, -0.035, 0.035, 0.0, 0.05, -0.03, 0.02, K.liso('#d8d2c2', 0.8), 'frlt')
                K.cil(B, q, 0, 0.028, 0.02, 0.019, 0.007, (0.62, 0.63, 0.65, 0.2), 9, 'w', 'steel')
                K.cil(B, q, 0, 0.028, 0.0272, 0.0155, 0.0006, K.liso(r.choice(('#f2f0e8', '#14233c', '#1a1a1a')), 0.2), 12, 'w')
                K.caja(B, q, -0.011, 0.011, -0.01, 0.06, 0.019, 0.022, K.liso(r.choice(('#3a2418', '#1b1b1d', '#7a3a22')), 0.7), 'f')
                u += r.uniform(0.10, 0.17)
    K.rotulo(B, 'orari', F_T, 24.40, y + 1.45, 0.006, 0.20, 0.27, dorso=False)
    if n:
        for u in (1.0, 2.6):
            K.cil(B, f, u, 2.90, -0.45, 0.035, 0.05, K.liso('#101010', 0.4), 10, 'v')
            K.cil(B, f, u, 2.898, -0.45, 0.026, 0.002, (1.0, 0.85, 0.62, 0.30), 10, 'v', 'emit', tapas=(True, False))
            FO and FO.foco(ctx, f.p(u, 2.85, -0.45), (0, -1, -0.1), 260, 3000, 60)
        FO and FO.escaparate(ctx, F_T.p(21.1, y + 1.4, 0.0), FR.W, 2.9, 1.7, 3000, 22.0)
    _cierra(B, u0, u1, 'metal')


# ------------------------------------------------------------------------------------------------ boutique
LINO = (0.60, 0.53, 0.42)
v_n = K.v_norm


def maniqui(B, f, pose=0, vestido='#2f5f73', clave=0):
    """Maniquí de tela de lino sin rostro (1,78 m con su peana), vestido. Marco en el suelo, mira a +w.
    pose 0: vestido largo; 1: camisa y bermudas, una mano en la cintura; 2: vestido corto con cinturón."""
    r = b.azar('maniqui', clave)

    def C(P, R, ex=1.0, ey=1.0, seg=12, rug=0.0):
        K.cuerpo(B, [f.p(*p) for p in P], R, seg, tuple(min(1, c / 0.70) for c in LINO), rug, ex, ey, arriba=f.W, umbra=0.82, mat='mp_lona')
    lad = (0.03, -0.03, 0.0)[pose % 3]
    K.cil(B, f, 0, 0, 0, 0.17, 0.018, (0.45, 0.45, 0.46, 0.25), 20, 'v', 'steel')
    K.tubo(B, f, [(lad * 0.4, 0.015, -0.02), (lad, 0.92, -0.02)], 0.011, K.ACERO, 8, 'steel')
    # tronco (debajo de la ropa solo hace falta de los hombros para arriba), cuello y cabeza lisa
    C([(0, 1.30, 0.012), (0, 1.36, 0.008), (0, 1.405, 0.0), (0, 1.435, -0.002), (0, 1.455, -0.002), (0, 1.475, 0.0), (0, 1.535, 0.006), (0, 1.55, 0.008)], [0.150, 0.163, 0.150, 0.115, 0.075, 0.052, 0.046, 0.046], 1.0, 0.62, 14)
    C([(0, 1.525, 0.008), (0, 1.545, 0.014), (0, 1.585, 0.022), (0, 1.635, 0.024), (0, 1.685, 0.018), (0, 1.73, 0.008), (0, 1.757, 0.0), (0, 1.768, -0.002)], [0.0, 0.040, 0.062, 0.074, 0.076, 0.062, 0.034, 0.0], 0.92, 1.12, 12)
    sube = pose == 1
    for s in (-1, 1):                                                                # piernas (desde donde acaba la ropa) y brazos
        dw = 0.05 * s * (1 if pose % 2 else -1)
        alto = {0: 0.42, 1: 0.62, 2: 0.70}[pose]
        T = [(0.70, 0.078, 0.0), (0.62, 0.068, 0.006), (0.50, 0.054, 0.012), (0.42, 0.050, 0.004), (0.33, 0.053, -0.006), (0.20, 0.040, -0.010), (0.10, 0.030, -0.008), (0.065, 0.031, -0.004)]
        T = [q for q in T if q[0] <= alto + 0.001]
        C([(s * (0.078 + 0.008 * q[0]), q[0], q[2] + dw * (1 - 0.5 * q[0])) for q in T], [q[1] for q in T], seg=10)
        C([(s * 0.078, 0.055, -0.045 + dw), (s * 0.079, 0.045, -0.02 + dw), (s * 0.083, 0.036, 0.06 + dw), (s * 0.087, 0.028, 0.12 + dw), (s * 0.089, 0.026, 0.155 + dw), (s * 0.089, 0.026, 0.168 + dw)], [0.020, 0.032, 0.036, 0.034, 0.022, 0.0], 1.0, 0.72, 10)
        dobla = pose == 1 and s > 0 or pose == 2 and s < 0
        hombro = [(s * 0.105, 1.402, 0.0), (s * 0.135, 1.398, 0.0), (s * 0.165, 1.383, 0.0), (s * 0.188, 1.350, 0.0), (s * 0.200, 1.30, 0.0), (s * 0.212, 1.22, -0.004)]
        if dobla:
            R_ = hombro + [(s * 0.262, 1.125, -0.028), (s * 0.268, 1.10, -0.018), (s * 0.245, 1.075, 0.010), (s * 0.20, 1.045, 0.055), (s * 0.155, 1.015, 0.095)]
            d = v_n((-s * 0.75, -0.35, 0.50))
        else:
            R_ = hombro + [(s * 0.238, 1.13, -0.010), (s * 0.246, 1.09, -0.006), (s * 0.254, 1.03, 0.008), (s * 0.266, 0.94, 0.032), (s * 0.276, 0.865, 0.052)]
            d = v_n((s * 0.10, -0.97, 0.22))
        C(R_, [0.020, 0.044, 0.053, 0.052, 0.047, 0.041, 0.034, 0.034, 0.034, 0.029, 0.021], 1.0, 1.0, 8)
        m = R_[-1]
        C([tuple(m[q] + d[q] * t for q in range(3)) for t in (-0.01, 0.03, 0.07, 0.105, 0.14, 0.165, 0.175)], [0.021, 0.027, 0.036, 0.034, 0.029, 0.020, 0.0], 0.42 if not dobla else 1.0, 1.0 if not dobla else 0.42, 8)
        g = tuple(m[q] + d[q] * 0.03 for q in range(3))
        C([g, (g[0] - s * 0.006, g[1] - 0.030, g[2] + 0.028), (g[0] - s * 0.008, g[1] - 0.062, g[2] + 0.036), (g[0] - s * 0.008, g[1] - 0.078, g[2] + 0.034)], [0.013, 0.013, 0.010, 0.0], 1.0, 1.0, 6)       # pulgar
    fr0, fr1 = r.uniform(0, 6), r.uniform(0, 6)

    def ropa(ys, rs, col, pl, n=36, hondo=0.012, plano=0.70, vuelta=0.0, luzz=0.0):
        """Tela de revolución aplastada, con sus pliegues hacia el bajo y el dobladillo remetido."""
        P, Q = [], []
        filas = list(zip(ys, rs)) + [(ys[-1] + 0.012, rs[-1] - 0.008)]
        for j, (yy, rr) in enumerate(filas):
            t = min(1.0, j / (len(ys) - 1))
            fila, c = [], []
            for i in range(n + 1):
                a = 2 * PI * i / n
                o = hondo * t * t * (math.sin(pl * a + fr0) + 0.45 * math.sin((pl * 2 + 1) * a + fr1)) + 0.0035 * math.sin(3 * a + yy * 21 + fr1) * (1 - abs(2 * t - 1))
                fila.append(f.p(lad * min(1.0, max(0.0, (1.36 - yy) * 3)) * (1 - 0.6 * t) + (rr + o) * math.sin(a), yy + 0.005 * t * math.sin(2 * a + fr1), (rr * plano + o) * math.cos(a)))
                k = (0.80 + 0.20 * math.sin(pl * a + fr0 + 0.4) if t > 0.4 else 0.94) * (0.85 if j == len(filas) - 1 else 1.0)
                c.append(tuple(min(1, x * k) for x in K.tela(col)[:3]) + (luzz,))
            P.append(fila)
            Q.append(c)
        K.rejilla(B, 'mp_lona', P[::-1], Q[::-1], lambda j, i: (i * 0.05, j * 0.2))
        B.tri_count += 2 * n * (len(filas) - 1)

    def tirantes(col):
        for a in (-1, 1):
            C_ = [(a * 0.082, 1.335, 0.112), (a * 0.086, 1.385, 0.098), (a * 0.088, 1.425, 0.058), (a * 0.090, 1.441, 0.0), (a * 0.088, 1.425, -0.058), (a * 0.086, 1.385, -0.092), (a * 0.082, 1.335, -0.104)]
            K.tubo(B, f, C_, 0.0065, K.tela(col, 0.92), 5, 'mp_lona')
    if pose == 0:
        ropa((1.372, 1.345, 1.27, 1.17, 1.08, 1.00, 0.90, 0.72, 0.50, 0.30, 0.22), (0.166, 0.176, 0.180, 0.158, 0.142, 0.160, 0.196, 0.222, 0.248, 0.270, 0.280), vestido, 9)
        tirantes(vestido)
    elif pose == 1:                                                                  # camisa sin mangas por fuera y bermudas
        ropa((1.452, 1.43, 1.395, 1.33, 1.20, 1.05, 0.93, 0.86), (0.068, 0.108, 0.158, 0.186, 0.180, 0.184, 0.198, 0.204), vestido, 7, 36, 0.009)
        ropa((0.95, 0.88, 0.76, 0.62, 0.52), (0.170, 0.186, 0.196, 0.200, 0.204), '#cfc3a4', 5, 30, 0.006, 0.66)
        z = lambda yy: 0.70 * float(np.interp(yy, (0.86, 0.93, 1.05, 1.20, 1.33, 1.395), (0.204, 0.198, 0.184, 0.180, 0.186, 0.158))) + 0.004  # noqa: E731
        ys = np.linspace(0.875, 1.39, 8)
        K.rejilla(B, 'mp_lona', [[f.p(u + lad * min(1.0, max(0.0, (1.36 - yy) * 3)) * 0.5, yy, z(yy) + (0.0 if abs(u) > 0.015 else 0.002)) for u in (-0.018, 0.0, 0.018)] for yy in ys], [[K.tela(vestido, 0.86)] * 3] * 8, lambda j, i: (i * 0.018, j * 0.07))
        B.tri_count += 28
        for yy in np.linspace(0.92, 1.34, 5):
            K.cil(B, f, lad * min(1.0, max(0.0, (1.36 - yy) * 3)) * 0.5, yy, z(yy) + 0.003, 0.0058, 0.002, K.liso('#efe9da', 0.3), 8, 'w')
        for s in (-1, 1):                                                            # picos del cuello
            q = [(s * 0.004, 1.418, 0.070), (s * 0.062, 1.452, 0.030), (s * 0.075, 1.392, 0.094), (s * 0.030, 1.372, 0.110)]
            q = [f.p(*x) for x in q]
            B.poly('mp_lona', q[::-1] if s > 0 else q, K.tela(vestido, 1.06), 'vc')
    else:
        ropa((1.372, 1.345, 1.27, 1.17, 1.075, 1.045, 0.94, 0.80, 0.66, 0.60), (0.166, 0.176, 0.180, 0.156, 0.136, 0.138, 0.192, 0.234, 0.262, 0.270), vestido, 8)
        tirantes(vestido)
        K.rejilla(B, 'flat', [[f.p(lad * 0.8 + 0.146 * math.sin(2 * PI * i / 24), yy, 0.146 * 0.72 * math.cos(2 * PI * i / 24)) for i in range(25)] for yy in (1.048, 1.076)], [[K.liso('#6a4526', 0.5)] * 25] * 2, lambda j, i: (i, j))
        B.tri_count += 48
        K.bloque(B, 'steel', f, lad * 0.8 - 0.016, lad * 0.8 + 0.016, 1.044, 1.080, 0.100, 0.109, 0.003, (0.75, 0.62, 0.30, 0.25), 'u', 1)


def prenda(B, f, col, W=0.42, H=0.72, clave=0, pantalon=False):
    """Prenda colgada de una percha: marco en el gancho, u a lo ancho de la prenda."""
    r = b.azar('prenda', clave)
    K.tubo(B, f, [(0, 0, 0), (0.012, 0.02, 0), (0, 0.035, 0), (-0.012, 0.02, 0)], 0.0022, K.ACERO, 4)
    K.tubo(B, f, [(-W * 0.45, -0.11, 0), (0, -0.02, 0), (W * 0.45, -0.11, 0)], 0.007, K.liso('#a98452', 0.6), 5)
    c = K.tela(col)
    g = r.uniform(0, 6)
    ys = (-0.02, -0.10, -0.14, -H * 0.45, -H * 0.72, -H)
    an = (0.10, 0.36, 0.50, 0.40, 0.44, 0.50)
    P, Q, m = [], [], 5
    for s in (1, -1):
        for j, (v, a) in enumerate(zip(ys, an)):
            fila, k = [], []
            for i in range(m + 1):
                t = (i / m * 2 - 1) * s
                o = 0.028 * math.cos(t * PI / 2) + 0.010 * math.sin(t * 9 + g + j) * (j / 5)
                fila.append(f.p(t * W * a, v, s * o + 0.012 * math.sin(j + g)))
                k.append(K.oscuro(c, 0.84 + 0.16 * math.sin(t * 9 + g + j)))
            P.append(fila)
            Q.append(k)
        K.rejilla(B, 'mp_lona', P[::-1], Q[::-1], lambda j, i: (i * 0.06, j * 0.13))
        B.tri_count += 2 * m * 5
        P, Q = [], []


def _boutique(B, ctx):
    n, y = ctx.noche, Y_SOP
    u0, u1 = 24.6, 33.0
    bl = '#e6e1d6'
    _muro_t(B, u0, u1, [(24.95, y + 0.30, 28.6, y + 2.45), (28.85, y, 30.0, y + 2.45), (30.25, y + 0.30, 32.7, y + 2.45)], bl)
    f, W = _local(B, ctx, 24.7, 32.9, 4.6, pared='#e9e5db', techo='#ecebe6', mat_s='mp_madera', suelo=b.rgba((1.5, 1.45, 1.35)))
    luna(B, F_T, 24.95, 28.6, y + 0.30, y + 2.45, '#2e2e30', 1, 0.15, 0.03)
    luna(B, F_T, 30.25, 32.7, y + 0.30, y + 2.45, '#2e2e30', 1, 0.15, 0.03)
    K.puerta_vidrio(B, F_T.sub(28.85, y, -0.05), 1.15, 2.43, 0.0, 'i', '#2e2e30', 0.15, 'empenyeu')
    K.letras(B, 'salabror', F_T.sub(26.05, y + 2.62, 0), 0.30, 0.035, '#3a3a3c', 'fina', 0.022, ancho=2.6, rug=0.45)
    K.calca(B, 'vinil_horari', F_T, 29.42, y + 1.45, -0.060, 0.34, 0.43)
    K.calca(B, 'vinil_salabror', F_T, 31.5, y + 2.15, -0.066, 0.9)
    K.rotulo(B, 'tancat', F_T, 29.42, y + 1.86, -0.064)
    # tarima, maniquíes y burro
    K.caja(B, f, 0.10, 4.05, 0.0, 0.28, -1.35, -0.16, K.liso('#d8d2c4', 0.6), 'frlt')
    K.caja(B, f, 5.4, 8.1, 0.0, 0.28, -1.35, -0.16, K.liso('#d8d2c4', 0.6), 'frlt')
    for u, w, a, pose, col in ((0.95, -0.72, 0.25, 0, '#d9dcd2'), (2.05, -0.85, -0.12, 1, '#3f7a86'), (3.15, -0.70, -0.35, 2, '#c4553a'), (6.7, -0.75, 0.1, 0, '#2f3f5c')):
        maniqui(B, K.sub(f, u, 0.28, w, yaw=a), pose, col, u)
    g = f.sub(5.75, 0.28, -0.75)                                                    # sandalias y bolso en un cubo
    K.caja(B, g, -0.2, 0.2, 0, 0.42, -0.2, 0.2, K.liso('#efece3', 0.6), 'frltk')
    K.cuerpo(B, [g.p(0, 0.42 + v, 0) for v in (0, 0.01, 0.13, 0.24, 0.25)], [0.0, 0.13, 0.17, 0.15, 0.0], 14, (0.62, 0.45, 0.22), 0.85, 1.0, 0.45, arriba=g.W, umbra=0.7)
    B.tube('flat', [g.p(0.10 * math.cos(t), 0.66 + 0.17 * math.sin(t), 0) for t in np.linspace(0, PI, 12)], 0.007, 6, K.liso('#7a4a26', 0.6))
    r = b.azar('burro')
    for (u, w, a) in ((2.2, -2.9, 0.0), (6.3, -3.0, 0.1)):
        q = K.sub(f, u, 0, w, yaw=a)
        for s in (-1, 1):
            K.tubo(B, q, [(s * 0.75, 0.02, -0.25), (s * 0.75, 0.02, 0.25)], 0.014, K.ACERO, 6, 'steel')
            K.tubo(B, q, [(s * 0.75, 0.02, 0), (s * 0.75, 1.50, 0)], 0.014, K.ACERO, 6, 'steel')
        K.tubo(B, q, [(-0.78, 1.50, 0), (0.78, 1.50, 0)], 0.014, K.ACERO, 6, 'steel')
        x = -0.68
        while x < 0.68:
            prenda(B, K.sub(q, x, 1.515, 0, yaw=PI / 2 + r.uniform(-0.2, 0.2)), r.choice(('#e6e0d0', '#c9b48c', '#3f7a86', '#b9694a', '#2f3f5c', '#8a9a7a', '#dcd8cc')), 0.42, r.uniform(0.68, 1.05), (u, x))
            x += r.uniform(0.075, 0.15)
    K.caja(B, f, 3.3, 4.8, 0, 0.95, -4.2, -3.7, K.liso('#e9e5da', 0.5), 'frlt')
    K.caja(B, f, 3.25, 4.85, 0.95, 0.99, -4.25, -3.65, K.b.rgba((1.2, 1.1, 1.0)), 'frltb', 'mp_madera')
    for i, u in enumerate((0.95, 2.05, 3.15, 6.7, 4.4)):                            # focos de carril
        K.cil(B, K.sub(f, u, 2.86, -1.35 if u != 4.4 else -2.6, cab=0.5), 0, -0.10, 0, 0.035, 0.10, K.liso('#e4e3de', 0.4), 10, 'v', tapas=(False, True))
        enc = n and i != 2
        K.cil(B, K.sub(f, u, 2.86, -1.35 if u != 4.4 else -2.6, cab=0.5), 0, -0.101, 0, 0.028, 0.002, (1.0, 0.86, 0.62, 0.35) if enc else K.liso('#c9c7bf', 0.2), 10, 'v', 'emit' if enc else 'flat', tapas=(True, False))
        if enc and FO:
            FO.foco(ctx, f.p(u, 2.74, -1.28 if u != 4.4 else -2.6), K.v_norm(tuple(-f.V[m] + f.W[m] * 0.42 for m in range(3))), 420, 3000, 55)
    K.caja(B, f, 0.4, W - 0.4, 2.87, 2.89, -1.36, -1.33, K.liso('#e4e3de', 0.4), 'frlb')
    if n and FO:
        FO.escaparate(ctx, F_T.p(26.8, y + 1.4, 0.0), FR.W, 3.4, 2.0, 3000, 60.0)
        FO.escaparate(ctx, F_T.p(31.5, y + 1.4, 0.0), FR.W, 2.2, 2.0, 3000, 40.0)
    K.toldo(B, FR.sub(22.35, 26.92, -0.02), 4.9, 2.5, 0.62, 'recogido', ('#cbb78f', '#bfa97f'), 0.29, 0.22, 0.45, True, 'recog')
    _cierra(B, u0, u1)


# ------------------------------------------------------------------------------------------------ ala norte
def _ala_norte(B, ctx):
    """Más allá del bazar: dos locales con la persiana echada y su suciedad. El primer vano (v < 5,4) es la entrada lateral del bazar."""
    y = Y_SOP
    fn = FN.sub(0, 0, -FONDO_S)
    L = [(5.7, 4.6, '#8f9396', 'lloguer', None), (10.9, 2.3, '#7f8a7c', None, 'pintada_a'), (13.4, 2.1, '#7f8a7c', None, None), (16.1, 3.2, '#9a8f80', 'traspas', None)]
    P = [(a, _suelo_n(a + w), a + w, y + 2.62) for a, w, *_ in L]
    f = fn.sub(5.4)
    b.muro(B, 'plaster', f, LN - 5.4, [(0.0, y - 0.02), (LN - 5.4, _suelo_n(LN) - 0.05)], Y_TECHO, [(p[0] - 5.4, p[1], p[2] - 5.4, p[3]) for p in P], K.yeso('#cdc3b1'), 'lm', None)
    for i, (a, w, c, cart, pint) in enumerate(L):
        yy = _suelo_n(a + w)
        g = fn.sub(a, yy, -0.07)
        K.persiana_enrollable(B, g, w, y + 2.62 - yy, 1.0, 'lamas', c, paso=0.078 if i == 0 else 0.13, tirador=i == 0, golpe=((1.0, 0.8, 0.035), None, (1.4, 0.5, 0.025), None)[i], clave=('norte', i))
        for x, s in ((0.0, 1), (w, -1)):
            q = [fn.p(a + x, yy, 0), fn.p(a + x, yy, -0.14), fn.p(a + x, y + 2.62, -0.14), fn.p(a + x, y + 2.62, 0)]
            B.poly('plaster', q if s > 0 else q[::-1], K.yeso('#c4baa8'), 'vc', frame=fn)
        B.poly('plaster', [fn.p(a, y + 2.62, -0.14), fn.p(a + w, y + 2.62, -0.14), fn.p(a + w, y + 2.62, 0), fn.p(a, y + 2.62, 0)], K.yeso('#c4baa8'), 'vc', frame=fn)
        if cart:
            K.rotulo(B, cart, fn, a + w * 0.55, yy + 1.62, -0.054, 0.9)
        if pint:
            K.calca(B, pint, fn, a + w / 2, yy + 1.15, -0.054, 1.7, fuerza=0.92)
        K.calca(B, 'ovell_linia', fn, a + w / 2, y + 2.54, -0.056, w * 0.95, 0.16, 0.8)
    b.col_tris(B, [fn.p(5.4, y - 0.2, 0), fn.p(LN, y - 0.2, 0), fn.p(LN, Y_TECHO, 0), fn.p(5.4, Y_TECHO, 0)], [(0, 1, 2), (0, 2, 3)], 'metal')
    for i, v in enumerate((2.6, 7.9, 13.1, 17.6)):
        on = ctx.noche and i != 2
        K.plafon(B, FN.sub(v, Y_TECHO, -1.6), 0.30, 1.0 if on else 0.0)
        if on:
            _panel(ctx, FN.p(v, Y_TECHO - 0.1, -1.6), 0.26, 900, 3000, 'soportal')


# ------------------------------------------------------------------------------------------------ vida del soportal y del podio
def _sobremesa(B, q, r):
    """Lo que queda en la mesa: vasos, botellas, servilletero, cenicero y la carta."""
    y = 0.739
    en = lambda: (r.uniform(-0.24, 0.24), r.uniform(-0.24, 0.24))  # noqa: E731
    u, w = en()
    K.caja(B, q, u - 0.055, u + 0.055, y, y + 0.085, w - 0.030, w + 0.030, K.liso('#b9bcbe', 0.25), 'frltk')
    K.caja(B, q, u - 0.050, u + 0.050, y + 0.085, y + 0.098, w - 0.022, w + 0.022, K.liso('#f3f1ea', 0.9), 'frltk')
    for _ in range(r.choice((1, 2, 2, 3))):
        u, w = en()
        if r.random() < 0.55:
            c = r.choice(((0.05, 0.12, 0.05), (0.17, 0.075, 0.02), (0.60, 0.66, 0.66)))
            K.cuerpo(B, [q.p(u, y + h, w) for h in (0, 0.150, 0.190, 0.235)], [0.031, 0.031, 0.012, 0.012], 9, c, 0.12, umbra=0.7)
        else:
            K.cil(B, q, u, y, w, 0.026, 0.115, (0.62, 0.66, 0.66, 0.12), 10, 'v', rt=0.033, tapas=(True, False), dentro=True)
            K.cil(B, q, u, y + 0.004, w, 0.024, r.uniform(0.02, 0.07), (0.50, 0.26, 0.05, 0.15), 10, 'v', rt=0.028)
    u, w = en()
    K.cil(B, q, u, y, w, 0.044, 0.028, (0.20, 0.21, 0.22, 0.4), 12, 'v', rt=0.052, tapas=(False, False), dentro=True)
    if r.random() < 0.6:
        u, w = en()
        K.caja(B, K.sub(q, u, 0, w, yaw=r.uniform(0, 3)), -0.075, 0.075, y, y + 0.006, -0.105, 0.105, K.liso('#23504a', 0.5), 'frltk')


def _detalles(B, ctx):
    n, y = ctx.noche, Y_SOP
    r = b.azar('detalles')
    # techo: dos plafones por vano; alguno fundido, uno sin tapa con el tubo al aire
    e = 0
    for k in range(8):
        for q in (0.28, 0.72):
            u = VANO * (k + q)
            if u > LC - 1.2:
                continue
            on = n and e not in (3, 8, 13)
            if e == 6:
                K.tubo_techo(B, FR.sub(u, Y_TECHO, -1.55), 0.62, 1.0 if n else 0.0, (0.85, 0.95, 1.0), 1, caido=0.06)
            else:
                K.plafon(B, FR.sub(u, Y_TECHO, -1.55), 0.30, 1.0 if on else 0.0, (1.0, 0.83, 0.60) if e % 5 else (0.90, 0.96, 1.0))
            if on or n and e == 6:
                _panel(ctx, FR.p(u, Y_TECHO - 0.10, -1.55), 0.26, 1000, 3000 if e % 5 else 5000, 'soportal')
            K.calca(B, 'greix_b', Frame(FR.p(u, Y_TECHO, -1.55), FR.U, FR.W, (0.0, -1.0, 0.0)), 0, 0, 0.004, 0.9, 0.8, 0.22, trozo=0)
            e += 1
    # tubo y cajas por el techo, junto al dintel
    K.tubo_electrico(B, FR, [(0.6, Y_TECHO - 0.014, -0.38), (43.0, Y_TECHO - 0.014, -0.38)], 0.012, '#cfcabd', 1.1)
    for k in range(8):
        for q in (0.28, 0.72):
            u = VANO * (k + q)
            if u < LC - 1.2:
                K.tubo_electrico(B, FR, [(u, Y_TECHO - 0.014, -0.38), (u, Y_TECHO - 0.014, -1.38)], 0.010, '#cfcabd', 0.6)
    for u in (11.35, 27.2, 33.2):
        K.caja_registro(B, FR, u, Y_DINTEL + 0.12, 0.10, -0.345)
    K.camara(B, F_T.sub(16.62, y + 2.62, 0))
    K.camara(B, F_T.sub(5.60, y + 2.55, 0))
    K.rotulo(B, 'camera', F_T, 24.42, y + 1.90, 0.006)
    K.emergencia(B, F_T.sub(18.0, y + 2.80, 0), 0.05 if n else 0.0)
    # placas, papeles y pegatinas
    P = [('revetlla', 24.78, 1.55, 0.0, 1.0), ('revetlla', 10.99, 0.95, 0.03, 0.0), ('havaneres', 19.38, 1.35, -0.02, 1.0), ('correfoc', 24.78, 0.95, 0.02, 1.0), ('restes', 16.24, 1.25, 0.0, 1.0), ('full_a', 16.72, 1.02, -0.03, 1.0),
         ('full_b', 18.98, 1.10, 0.04, 1.0)]
    for nom, u, v, g, f in P:
        if f:
            a = {'restes': 0.30, 'revetlla': 0.30, 'havaneres': 0.28, 'correfoc': 0.28}.get(nom)
            K.calca(B, nom, F_T, u, y + v, 0.004, a, a * 1.42 if a and nom != 'restes' else (0.42 if a else None), giro=g, trozo=0)
    for k, nom, u, v in ((1, 'adhesius', 0.0, 1.45), (2, 'revetlla', 0.0, 1.55), (3, 'revetlla_rota', 0.0, 1.50), (4, 'full_a', 0.05, 1.60), (5, 'havaneres', 0.0, 1.5), (6, 'revetlla', 0.01, 1.52), (7, 'restes', 0.0, 1.4)):
        a = min(0.40, K.SG.CALCAS.medida(nom)[0])
        K.calca(B, nom, FR, VANO * k + u, y + v, 0.004, a, giro=r.uniform(-0.03, 0.03), trozo=0)
        if k in (2, 5):
            fl = Frame(FR.p(VANO * k + PILAR / 2, 0, -PILAR / 2), tuple(-x for x in FR.W), FR.V, FR.U)
            K.calca(B, 'revetlla' if k == 5 else 'correfoc', fl, 0, y + 1.5, 0.004, 0.38, giro=0.02, trozo=0)
    # suciedad de las paredes: arranques, desconchones y grietas en la planta alta
    for u, w in ((17.9, 2.2), (29.6, 2.5)):
        K.calca(B, 'esquitx', F_T, u, y + 0.055, 0.016, w, 0.11, 0.6)
    for u, v, g in ((12.4, 27.75, 0.1), (31.2, 27.85, -0.2), (40.3, 30.95, 0.05)):
        K.calca(B, 'esquerda_a', FR, u, v, 0.005 if v < 30 else 0.023, giro=g, fuerza=0.9)
    for u, v, a in ((22.1, 27.32, 0.55), (5.4, 28.10, 0.42), (37.9, 27.55, 0.38)):
        K.calca(B, 'escrostonat', FR, u, v, 0.004, a)
    for u, v in ((8.2, 27.70), (26.1, 27.95), (35.4, 27.62)):
        K.calca(B, 'ovell_a', FR, u, v, 0.004)
    # bajantes por fuera de los pilares 2, 4 y 6
    for k in (2, 6):
        K.bajante(B, FR, VANO * k + 0.33, y, 31.35, 0.055, 0.045, '#cbbfa9', 1.3, 0.25, k)
        K.calca(B, 'xorro_baixant', FR, VANO * k + 0.36, 28.0, 0.004, fuerza=0.8)
    # aparatos de aire colgados bajo el alero y en el techo del soportal
    K.aire(B, FR.sub(19.25, 27.42, 0.0), 0.80, 0.56, 0.29, 'fach1')
    alto = 0.875                                                                    # la calca se corta en el canto del dintel
    k = (27.40 + alto / 2 - Y_DINTEL - 0.012) / alto
    K.calca(B, 'aire_negre', FR, 19.25, 27.40 + alto / 2 * (1 - k), 0.004, None, alto * k, fuerza=0.9, parte=(0, 1 - k, 1, 1))
    K.aire(B, FR.sub(35.6, 27.42, 0.0), 0.86, 0.60, 0.30, 'fach2', color='#cfccc0')
    K.calca(B, 'aire_negre', FR, 35.6, 27.40 + alto / 2 * (1 - k), 0.004, None, alto * k, fuerza=0.8, espejo=True, parte=(0, 1 - k, 1, 1))
    # suelo: chicles, manchas, colillas, pinaza y la banda gastada de los peldaños
    ang = math.atan2(-FR.U[2], FR.U[0])
    for i in range(46):
        u, w = r.uniform(1.5, 43.0), r.choice((r.uniform(-3.0, 0.2), r.uniform(0.6, 4.3)))
        if w > 0.35 and u > U_FIN - 0.6:
            continue
        x, z = xz(u, w)
        nom = r.choice(('xiclets', 'xiclets', 'greix_a', 'greix_b', 'burilles', 'xiclets', 'greix_a'))
        K.calca_suelo(B, nom, x, (Y_SOP if w < 0.35 else Y_POD) + 0.002, z, ang + r.uniform(0, 6.28), 0.002, r.uniform(0.35, 0.85), trozo=0)
    for u, w, g in ((20.8, 0.62, 0.0), (9.2, 0.62, 0.0), (33.4, 0.62, 0.0), (14.0, -3.03, 0.0)):
        x, z = xz(u, w)
        K.calca_suelo(B, 'pinassa', x, (Y_SOP if w < 0.35 else Y_POD) + 0.002, z, ang + PI * (w > 0) * 0, 0.002, 0.9, trozo=0)
    x, z = xz(35.2, 1.6)
    K.calca_suelo(B, 'gelat_caigut', x, Y_POD + 0.002, z, 0.4, 0.002, trozo=0)
    for i in range(16):
        u = 0.6 + i * 1.32
        if u < RAMPA[0] - 2.3:
            x, z = xz(u + 0.6, W_POD - 0.045)
            K.calca_suelo(B, 'cinta_groga', x, Y_POD, z, ang, 0.0025, r.uniform(0.3, 1.0), trozo=0)
    # terraza del restaurante: mesas del kit si ya están; si no, las de carpinteria.py
    ang_w = math.atan2(FR.W[0], FR.W[2])
    for i, (u, w, a, h) in enumerate(((6.7, 1.85, 0.1, 3), (8.6, 3.25, -0.2, 4), (10.3, 1.75, 0.25, 0), (12.2, 3.2, 0.05, 3), (13.7, 1.7, -0.12, 4), (15.6, 3.15, 0.3, 3), (17.0, 1.75, -0.1, 2), (18.9, 3.1, 0.15, 4))):
        x, z = xz(u, w)
        q = K.sub(FR, u, Y_POD, w, yaw=a)
        suelta = ctx.prop('mp_mesa_terraza', x, z, ang_w + a, y=Y_POD)
        if not suelta:
            K.mesa(B, q, 0.70)
        suelta = suelta and ctx.ficha.trazado                                        # en la plaza la mesa vuela: ni caja de choque del mapa ni vasos en el aire
        if not suelta:
            B.collider_obox(q.p(0, 0, 0), (0.70, 0.74, 0.70), ang_w + a, 'metal')
        if h:                                                                        # con sillas puestas; las otras, recogidas
            if not suelta:
                _sobremesa(B, q, r)
            for s in range(h):
                g = a + PI / 2 * s + r.uniform(-0.25, 0.25)
                d = r.uniform(0.58, 0.72)
                xx, zz = x + math.sin(ang_w + g) * d, z + math.cos(ang_w + g) * d
                if not ctx.prop('mp_silla_terraza', xx, zz, ang_w + g + PI, y=Y_POD):
                    K.silla(B, Frame((xx, Y_POD, zz), (math.cos(ang_w + g + PI), 0, -math.sin(ang_w + g + PI)), (0, 1, 0), (math.sin(ang_w + g + PI), 0, math.cos(ang_w + g + PI))), '#ded9cc')
    for (u, w) in ((7.65, 2.55), (12.95, 2.45), (17.9, 2.45)):
        x, z = xz(u, w)
        ctx.prop('mp_sombrilla', x, z, ang_w, y=Y_POD)
    for u, w, m in ((6.25, -0.62, 4), (10.35, -0.70, 3)):                           # pilas de sillas con su cadena
        q = K.sub(FR, u, y, w, yaw=0.1 * m - 0.5)
        for i in range(m):
            K.silla(B, q.sub(0, 0.085 * i, 0.012 * i), '#ded9cc', basta=i < m - 1)
        K.tubo(B, q, [(-0.24, 0.55, 0.22), (0.0, 0.50, 0.26), (0.24, 0.55, 0.22), (0.26, 0.62, -0.18), (0.0, 0.60, -0.30), (-0.25, 0.62, -0.18), (-0.24, 0.55, 0.22)], 0.007, K.GALVA, 4, 'steel')
        B.collider_obox(q.p(0, 0, 0), (0.50, 1.25, 0.58), ang_w + 0.1 * m - 0.5, 'plastic')
    q = K.sub(FR, 11.75, Y_POD, 0.95, yaw=0.35)                                      # pizarra de tijera
    for s in (1, -1):
        g = K.sub(q, 0, 0, 0.17 * s, yaw=0.0 if s > 0 else PI, cab=-0.20)
        K.rotulo(B, 'pissarra', g, 0, 0.44, 0.0, 0.56, 0.80)
    B.collider_obox(q.p(0, 0, 0), (0.56, 0.86, 0.36), ang_w + 0.35, 'wood')
    # desgaste horneado
    s = lambda: r.randrange(1 << 20)  # noqa: E731
    U, N = (FR.U[0], FR.U[2]), (FR.W[0], FR.W[2])
    B.wear.append(dict(t='foot', p0=F_T.p(U_T0, y, 0), U=U, W=N, len=U_T1 - U_T0, d=0.6, k=0.8, s=s()))
    B.wear.append(dict(t='splash', p0=F_T.p(U_T0, y, 0), U=U, W=N, len=U_T1 - U_T0, h=(0.10, 0.30), k=0.5, s=s()))
    B.wear.append(dict(t='foot', p0=FR.p(0, Y_POD, W_CANTO), U=U, W=N, len=U_FIN, d=0.35, k=0.6, s=s()))


def construir(B, ctx):
    _suelos(B, ctx)
    _soportal(B, ctx)
    _alta(B, ctx)
    _oficinas(B, ctx)
    _cubierta(B, ctx)
    _banco(B, ctx)
    _restaurante(B, ctx)
    _portal(B, ctx)
    _hora(B, ctx)
    _boutique(B, ctx)
    _ala_norte(B, ctx)
    _detalles(B, ctx)
    # suelo del que cae detrás de los escaparates y de las persianas: que la rejilla de luz sepa dónde hay locales
    for u in (2.75, 8.25, 13.75, 19.25, 24.75, 30.25, 36.0, 41.5):
        for w in (-1.6, 2.4):
            p = FR.p(u, Y_SOP + 1.55, w)
            B.probes.append((round(p[0], 2), round(p[1], 2), round(p[2], 2)))
