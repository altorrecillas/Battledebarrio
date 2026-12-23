"""Plaza de España, 2: la casa pegada al ayuntamiento, con zaguán chapado de mármol, verja verde de volutas y dos balcones corridos de
frente curvo con balaustrada de mármol rosado (fotos 051 y 007). El resto de sus fachadas y la azotea las dibujan las piezas de casas.py."""
import math

import numpy as np

from lvl import geo

from . import base as b
from . import casas_piezas as z
from . import plaza_piezas as pp

PARTE = '2672408WG7227S_part1'
A, C = (-42.244, 72.485), (-47.119, 69.693)                               # frente: extremo este y extremo oeste
CAL = (0.93, 0.925, 0.91, 1)
MARMOL = (0.52, 0.32, 0.275, 1)                                           # mármol rojizo, sobre alb_losa
ROSA = (0.60, 0.385, 0.305, 1)                                            # balaustres, albardillas y marcos: mármol rosado, sobre alb_cal
VERDE = (0.010, 0.125, 0.036, 1)
PERSIANA = (0.60, 0.60, 0.47, 1)


def _marmol(B, fr, poli, w0, w1, r, celda, k=1.0, cantos=True):
    """Losa de mármol recortada de una pieza entera de la textura, con la veta en vertical."""
    u0, v0 = min(p[0] for p in poli), min(p[1] for p in poli)
    L, W = max(p[1] for p in poli) - v0, max(p[0] for p in poli) - u0
    a, c = pp.losa_uv(r, min(L, 0.6), min(W, 0.28))
    pp.placa(B, 'alb_losa', fr, poli, w0, w1, pp.por(MARMOL, k * r.uniform(0.82, 1.08)), celda, cantos=cantos, uv=lambda u, v: (a + (v - v0) * min(1, 0.6 / max(L, 1e-3)), c + (u - u0) * min(1, 0.28 / max(W, 1e-3))))


def _chapa(B, P, hacia, r, celda, k=1.0):
    """Cara chapada: cuadrilátero (abajo izq., abajo der., arriba der., arriba izq.) partido en losas de unos 60 cm de alto."""
    P = np.asarray(P, float)
    alto = float(np.linalg.norm(P[3] - P[0]))
    n = max(1, int(alto / 0.6 + 0.5))
    Q, T, H, K = [], [], [], []
    ancho = float(np.linalg.norm(P[1] - P[0]))
    m = max(1, int(ancho / 0.55 + 0.5))
    for j in range(n):
        for i in range(m):
            e = lambda s, t: (P[0] * (1 - s) + P[1] * s) * (1 - t) + (P[3] * (1 - s) + P[2] * s) * t  # noqa: E731
            Q.append([e(i / m, j / n), e((i + 1) / m, j / n), e((i + 1) / m, (j + 1) / n), e(i / m, (j + 1) / n)])
            h, w = alto / n, ancho / m
            a, c = pp.losa_uv(r, min(h, 0.6), min(w, 0.28))
            h, w = min(h, 0.6), min(w, 0.28)
            T.append([(a, c), (a, c + w), (a + h, c + w), (a + h, c)])
            K.append(pp.por(MARMOL, k * r.uniform(0.80, 1.08)))
            H.append(hacia)
    z.quads(B, 'alb_losa', Q, T, H, np.array(K), 'vc', celda=celda)


def _hueco(B, fr, o, fondo, r, celda, abajo=False):
    """Mocheta de mármol y su marco de 3,5 cm alrededor del hueco."""
    U = np.array(fr.U)
    d = -fondo
    _chapa(B, [fr.p(o.u0, o.v0, 0.01), fr.p(o.u0, o.v0, d), fr.p(o.u0, o.v1, d), fr.p(o.u0, o.v1, 0.01)], U, r, celda)
    _chapa(B, [fr.p(o.u1, o.v0, d), fr.p(o.u1, o.v0, 0.01), fr.p(o.u1, o.v1, 0.01), fr.p(o.u1, o.v1, d)], -U, r, celda)
    _chapa(B, [fr.p(o.u0, o.v1, d), fr.p(o.u1, o.v1, d), fr.p(o.u1, o.v1, 0.01), fr.p(o.u0, o.v1, 0.01)], (0, -1, 0), r, celda, 0.9)
    if abajo:
        _chapa(B, [fr.p(o.u0, o.v0, 0.01), fr.p(o.u1, o.v0, 0.01), fr.p(o.u1, o.v0, d), fr.p(o.u0, o.v0, d)], (0, 1, 0), r, celda)
    g = 0.038
    for a, c, e, f, k in ((o.u0 - g, o.u0, o.v0, o.v1 + g, 'fl'), (o.u1, o.u1 + g, o.v0, o.v1 + g, 'fr'), (o.u0, o.u1, o.v1, o.v1 + g, 'ft')) + (((o.u0 - g, o.u1 + g, o.v0 - g, o.v0, 'fltbr'),) if abajo else ()):
        z.caja(B, 'alb_cal', fr, a, c, e, f, 0, 0.012, ROSA, k, celda=celda)


def _verja(B, fr, u0, u1, y, r, celda, w):
    """Verja de dos hojas con volutas y remate en pico, verde."""
    c = (u0 + u1) / 2
    f = fr.sub(0, 0, 0)
    f.u0 = fr.u0
    for k, (a, d) in enumerate(((u0, c - 0.012), (c + 0.012, u1))):
        s = 1 if k == 0 else -1                                           # la hoja sube hacia el centro
        ha, hd = (1.83, 2.12) if k == 0 else (2.12, 1.83)
        en = lambda u: y + ha + (hd - ha) * (u - a) / (d - a)  # noqa: B023,E731
        for u in (a + 0.015, d - 0.015):
            z.caja(B, 'iron', fr, u - 0.017, u + 0.017, y + 0.02, en(u) + 0.04, w - 0.017, w + 0.017, VERDE, 'frlkt', celda=celda)
        for v in (y + 0.05, y + 0.33):
            z.caja(B, 'iron', fr, a, d, v, v + 0.03, w - 0.012, w + 0.012, VERDE, 'fktb', celda=celda)
        z._barra(B, fr, a, en(a), d, en(d), w + 0.01, 0.034, VERDE, celda)
        n = 4
        for i in range(n):
            u = a + (d - a) * (i + 0.5) / n
            z._barra(B, fr, u, y + 0.05, u, en(u) + 0.10, w + 0.006, 0.017, VERDE, celda)
            pp.torno(B, 'iron', fr.p(u, en(u) + 0.10, w), [(0.006, 0), (0.022, 0.03), (0.014, 0.06), (0.001, 0.12)], 5, VERDE, celda)          # punta de lanza
        L = (d - a) / n
        for i in range(n - 1):                                            # volutas en ese entre barrotes, a tres alturas, y roleos en la faja baja
            u = a + L * (i + 1)
            for v, h in ((y + 0.72, 0.58), (y + 1.32, 0.52)):
                z.cinta_plana(B, fr, z.ese(u, v, h, 0.075, s if i % 2 else -s), 0.014, w + 0.006, VERDE, celda)
            top = en(u) - 0.20
            for q in (-1, 1):
                z.cinta_plana(B, fr, z.voluta(u + q * 0.045, top, 0.055, 1.1, 0 if q < 0 else math.pi, q, 9), 0.012, w + 0.006, VERDE, celda)
        for i in range(n):
            u = a + L * (i + 0.5)
            for q in (-1, 1):
                z.cinta_plana(B, fr, z.voluta(u + q * 0.042, y + 0.20, 0.045, 1.05, 0 if q > 0 else math.pi, q, 8), 0.012, w + 0.004, VERDE, celda)
    z.caja(B, 'iron', fr, c - 0.05, c + 0.05, y + 0.98, y + 1.10, w - 0.02, w + 0.028, VERDE, 'frltbk', celda=celda)


def _reja_volutas(B, fr, o, celda):
    """Reja verde metida en el hueco: barrotes cada 10 cm con nudo doble y dos frisos de volutas."""
    w = -0.045
    u0, u1, v0, v1 = o.u0 + 0.012, o.u1 - 0.012, o.v0 + 0.015, o.v1 - 0.012
    f = 0.15 if o.h > 0.9 else 0.10
    for v in (v0, v0 + f, v1 - f, v1 - 0.02):
        z.caja(B, 'iron', fr, u0, u1, v, v + 0.02, w - 0.008, w + 0.012, VERDE, 'fktb', celda=celda)
    for u in (u0, u1 - 0.02):
        z.caja(B, 'iron', fr, u, u + 0.02, v0, v1, w - 0.008, w + 0.012, VERDE, 'frlk', celda=celda)
    n = int((u1 - u0) / 0.10 + 0.5)
    for i in range(1, n):
        u = u0 + (u1 - u0) * i / n
        z._barra(B, fr, u, v0 + f, u, v1 - f, w, 0.013, VERDE, celda)
        for m in ((0.32, 0.68) if o.h > 0.9 else (0.5,)):
            v = v0 + f + (v1 - v0 - 2 * f) * m
            z._barra(B, fr, u, v - 0.03, u, v + 0.03, w + 0.004, 0.026, VERDE, celda)
    m = max(2, int((u1 - u0) / (f * 1.9) + 0.5))
    for k in range(m):
        c = u0 + (u1 - u0) * (k + 0.5) / m
        for v in (v0 + 0.02 + (f - 0.02) / 2, v1 - 0.01 - (f - 0.02) / 2):
            for q in (-1, 1):
                z.cinta_plana(B, fr, z.voluta(c + q * f * 0.36, v, f * 0.36, 1.05, 0 if q < 0 else math.pi, q, 8), 0.010, w + 0.004, VERDE, celda)


def _balcon(B, fr, u0, u1, y, r, celda, pilar=True):
    """Balcón corrido de planta curva: losa blanca en gola, zócalo, balaustres y albardilla de mármol rosado."""
    a0, s = 0.30, 0.46                                                    # vuelo en los costados y flecha del frente
    n = 14
    c, h = (u0 + u1) / 2, (u1 - u0) / 2
    curva = [(c + h * t, a0 + s * (1 - t * t)) for t in (-1 + 2 * i / n for i in range(n + 1))]
    borde = lambda d: [(u0 + d, 0.0)] + [(c + (h - d) * (u - c) / h, w - d) for u, w in curva] + [(u1 - d, 0.0)]  # noqa: E731
    W, V = np.array(fr.W), np.array(fr.V)

    def banda(d0, v0, d1, v1, mat, col, modo='vc'):
        p, q = borde(d0), borde(d1)
        P, H = [], []
        for i in range(len(p) - 1):
            P.append([fr.p(p[i][0], v0, p[i][1]), fr.p(p[i + 1][0], v0, p[i + 1][1]), fr.p(q[i + 1][0], v1, q[i + 1][1]), fr.p(q[i][0], v1, q[i][1])])
            t = (p[i + 1][0] - p[i][0], p[i + 1][1] - p[i][1])
            L = math.hypot(*t) or 1
            e = np.array(fr.U) * (-t[1] / L) + W * (t[0] / L)
            H.append(e * (v1 - v0) - V * (d0 - d1) if abs(v1 - v0) > 1e-4 else V * (1 if d1 > d0 else -1))
        z.quads(B, mat, P, None, H, col, modo, celda=celda)

    def plano(d, v, arriba, mat, col):
        q = borde(d)
        pts, tris = b.triangula([q if pp._area(q) > 0 else q[::-1]])
        # en ejes (u, w) la cara de arriba mira hacia +v cuando el giro es horario
        t = [k[::-1] for k in tris] if arriba else tris
        P = [fr.p(u, v, w) for u, w in pts]
        n_ = np.cross(np.array(P[t[0][1]]) - np.array(P[t[0][0]]), np.array(P[t[0][2]]) - np.array(P[t[0][0]]))
        if (n_[1] > 0) != arriba:
            t = [k[::-1] for k in t]
        b.malla(B, mat, P, t, [(fr.u0 + u, w) for u, w in pts], col, 'vc', celda=celda)
        return P, t
    # losa: gola blanca que se recoge hacia el muro y canto de mármol
    banda(0.24, y - 0.30, 0.10, y - 0.24, 'alb_cal', CAL)
    banda(0.10, y - 0.24, 0.05, y - 0.13, 'alb_cal', CAL)
    banda(0.05, y - 0.13, 0.035, y - 0.045, 'alb_cal', CAL)
    plano(0.24, y - 0.30, False, 'alb_cal', CAL)
    banda(-0.005, y - 0.045, -0.02, y - 0.03, 'alb_cal', ROSA)
    banda(-0.02, y - 0.03, -0.02, y, 'alb_cal', ROSA)
    banda(0.035, y - 0.045, -0.005, y - 0.045, 'alb_cal', ROSA)
    P, t = plano(-0.02, y, True, 'terrace', (0.72, 0.70, 0.72, 1))
    # basa y albardilla corridas
    for v0, v1, d0, d1 in ((y, y + 0.075, 0.02, 0.15), (y + 0.80, y + 0.875, -0.01, 0.18)):
        banda(d0, v0, d0, v1, 'alb_cal', ROSA)
        banda(d0, v1, d1, v1, 'alb_cal', pp.por(ROSA, 1.06))
        q = [(-1, d1)]
        p = borde(d1)
        Q, H = [], []
        for i in range(len(p) - 1):
            Q.append([fr.p(p[i][0], v0, p[i][1]), fr.p(p[i + 1][0], v0, p[i + 1][1]), fr.p(p[i + 1][0], v1, p[i + 1][1]), fr.p(p[i][0], v1, p[i][1])])
            t_ = (p[i + 1][0] - p[i][0], p[i + 1][1] - p[i][1])
            H.append(np.array(fr.U) * t_[1] - W * t_[0])
        z.quads(B, 'alb_losa', Q, None, H, pp.por(ROSA, 0.85), 'vc', celda=celda)
        if d1 - d0 > 0.15:                                                # la albardilla se ve por debajo desde la calle
            banda(d1, v0, d0, v0, 'alb_cal', pp.por(ROSA, 0.8))
    # balaustres
    eje = borde(0.085)
    s_ = np.concatenate(([0], np.cumsum([math.dist(p, q) for p, q in zip(eje, eje[1:])])))
    n = int((s_[-1] - 0.24) / 0.215)
    perfil = [(0.052, 0.0), (0.052, 0.035), (0.036, 0.085), (0.040, 0.17), (0.054, 0.26), (0.048, 0.36), (0.029, 0.585), (0.046, 0.63), (0.054, 0.67), (0.054, 0.725)]
    # del suelo a la cornisa hay 72,5 cm; el fuste y la panza se leen con ocho caras en el balcón de abajo y con seis en el de arriba
    caras = 8 if y < 20 else 6
    for i in range(n + 1):
        s0 = 0.12 + (s_[-1] - 0.24) * i / n
        u, w = float(np.interp(s0, s_, [p[0] for p in eje])), float(np.interp(s0, s_, [p[1] for p in eje]))
        if pilar and i == n // 2:
            z.caja(B, 'alb_cal', fr, u - 0.075, u + 0.075, y + 0.07, y + 0.80, w - 0.06, w + 0.055, pp.por(ROSA, 0.92), 'frlk', celda=celda)
            continue
        if w < 0.06:
            continue
        pp.torno(B, 'alb_cal', fr.p(u, y + 0.075, w), perfil, caras, pp.por(ROSA, r.uniform(0.62, 1.12)), celda, giro=r.random())
    # colisión: suelo y antepecho
    q = borde(0.0)
    b.col_tris(B, P, t, 'tile')
    pts, tr = [], []
    for u, w in q[::3] + ([q[-1]] if (len(q) - 1) % 3 else []):
        pts += [fr.p(u, y - 0.1, w), fr.p(u, y + 0.87, w)]
    for i in range(0, len(pts) - 2, 2):
        tr += [(i, i + 2, i + 3), (i, i + 3, i + 1)]
    b.col_tris(B, pts, tr, 'tile')


def frente(B, ctx, celda):
    r = b.azar('casa 2')
    fr, W = b.marco(A, C, 0.0)
    n = 6
    suelo = [(W * i / n, float(ctx.suelo(*np.array(fr.p(W * i / n, 0, 0.12))[[0, 2]]))) for i in range(n + 1)]
    g = max(v for _, v in suelo)
    pie = [(u, v - b.ENTERRADO) for u, v in suelo]
    y1, y2 = 18.70, 21.95
    zag = b.Op('door', 0.74, g + 0.02, 2.20, 18.30)
    ven, alto, pue = b.Op('window', 2.56, 16.86, 3.80, 18.10), b.Op('window', 3.96, 17.46, 5.06, 18.10), b.Op('door', 4.10, g + 0.02, 5.02, 17.26)
    bajo = b.Op('window', 2.80, g + 0.14, 3.66, g + 0.52)
    pisos = [b.Op('balcony', u0, y + 0.02, u1, y + 2.14) for y in (y1, y2) for u0, u1 in ((0.95, 1.82), (2.16, 3.60), (3.98, 4.88))]
    todos = [zag, ven, alto, pue, bajo] + pisos
    b.muro(B, 'alb_cal', fr, W, pie, 24.78, todos, CAL, celda=celda)
    # zócalo de losas de mármol en vertical
    x = 0.0
    cortes = [(zag.u0 - 0.04, zag.u1 + 0.04), (pue.u0 - 0.04, pue.u1 + 0.04), (W, W)]
    for c0, c1 in cortes:
        m = max(1, int((c0 - x) / 0.55 + 0.5))
        for i in range(m):
            p, q = x + (c0 - x) * i / m + 0.0015, x + (c0 - x) * (i + 1) / m - 0.0015
            if q - p < 0.05:
                continue
            if q > bajo.u0 and p < bajo.u1:                               # las que pasan por encima y por debajo del ventanuco
                for v0, v1 in ((g - 0.3, bajo.v0), (bajo.v1, 16.05)):
                    _marmol(B, fr, [(p, v0), (q, v0), (q, v1), (p, v1)], 0, 0.018, r, celda, cantos=False)
                if p < bajo.u0:
                    _marmol(B, fr, [(p, bajo.v0), (bajo.u0, bajo.v0), (bajo.u0, bajo.v1), (p, bajo.v1)], 0, 0.018, r, celda, cantos=False)
                if q > bajo.u1:
                    _marmol(B, fr, [(bajo.u1, bajo.v0), (q, bajo.v0), (q, bajo.v1), (bajo.u1, bajo.v1)], 0, 0.018, r, celda, cantos=False)
            else:
                _marmol(B, fr, [(p, g - 0.3), (q, g - 0.3), (q, 16.05), (p, 16.05)], 0, 0.018, r, celda, cantos=False)
        if c0 - x > 0.05:
            z.caja(B, 'alb_cal', fr, x, c0, 16.05, 16.075, 0, 0.026, ROSA, 'fltbr', celda=celda)
        x = c1
    # ---- zaguán: caja chapada con la puerta al fondo
    f = 1.55
    for u, s in ((zag.u0, 1), (zag.u1, -1)):
        q = [(0.0, -f), (-f, 0.0)][0 if s > 0 else 1]
        _chapa(B, [fr.p(u, zag.v0, q[0]), fr.p(u, zag.v0, q[1]), fr.p(u, zag.v1, q[1]), fr.p(u, zag.v1, q[0])], np.array(fr.U) * s, r, celda, 0.9)
    _chapa(B, [fr.p(zag.u0, zag.v0, 0.05), fr.p(zag.u1, zag.v0, 0.05), fr.p(zag.u1, zag.v0, -f), fr.p(zag.u0, zag.v0, -f)], (0, 1, 0), r, celda)
    z.caja(B, 'alb_losa', fr, zag.u0 - 0.04, zag.u1 + 0.04, g - 0.3, zag.v0, 0, 0.05, MARMOL, 'frl', celda=celda)
    z.quads(B, 'alb_cal', [[fr.p(zag.u0, zag.v1, -f), fr.p(zag.u1, zag.v1, -f), fr.p(zag.u1, zag.v1, 0), fr.p(zag.u0, zag.v1, 0)]], None, (0, -1, 0), CAL, 'vc', celda=celda)
    z.quads(B, 'alb_cal', [[fr.p(zag.u0, zag.v0, -f), fr.p(zag.u1, zag.v0, -f), fr.p(zag.u1, zag.v1, -f), fr.p(zag.u0, zag.v1, -f)]], None, fr.W, CAL, 'vc', celda=celda)
    fz = fr.sub(0, 0, -f + 0.14)
    fz.u0 = fr.u0
    z.puerta(B, fz, b.Op('door', 0.98, zag.v0 + 0.02, 1.92, zag.v0 + 2.15), 'madera', (0.62, 0.40, 0.26, 1), celda, r, 0.12, 'cuarterones')
    for a, c, e, d in ((0.90, 0.98, zag.v0, zag.v0 + 2.23), (1.92, 2.00, zag.v0, zag.v0 + 2.23), (0.98, 1.92, zag.v0 + 2.15, zag.v0 + 2.23)):
        z.caja(B, 'alb_cal', fr, a, c, e, d, -f, -f + 0.05, ROSA, 'frltb', celda=celda)
    _verja(B, fr, zag.u0 + 0.01, zag.u1 - 0.01, zag.v0, r, celda, -0.10)
    b.col_tris(B, [fr.p(zag.u0, g, -0.1), fr.p(zag.u1, g, -0.1), fr.p(zag.u1, zag.v1, -0.1), fr.p(zag.u0, zag.v1, -0.1)], [(0, 1, 2), (0, 2, 3)], 'metal')
    B.kitprop('pot_geraniums_01', fr.p(2.0, zag.v0, -1.25), 0.4)
    # ---- resto de la planta baja
    for o, fo, ab in ((ven, 0.24, True), (alto, 0.24, True), (pue, 0.62, False), (bajo, 0.40, True)):
        _hueco(B, fr, o, fo, r, celda, ab)
    z.carpinteria(B, fr, ven, 0.24, VERDE, 1.0, PERSIANA, r, celda, 2)
    z.carpinteria(B, fr, alto, 0.24, VERDE, 0.0, PERSIANA, r, celda, 2, (0.35, 0.40, 0.42))
    for o in (ven, alto):
        _reja_volutas(B, fr, o, celda)
    z.puerta(B, fr, pue, 'chapa', VERDE, celda, r, 0.62, hojas=2)
    z.quads(B, 'paint', [[fr.p(bajo.u0, bajo.v0, -0.38), fr.p(bajo.u1, bajo.v0, -0.38), fr.p(bajo.u1, bajo.v1, -0.38), fr.p(bajo.u0, bajo.v1, -0.38)]], None, fr.W, (0.004, 0.030, 0.010, 1), 'vc', celda=celda)
    z.caja(B, 'alb_losa', fr, pue.u0 - 0.04, pue.u1 + 0.04, g - 0.3, pue.v0, -0.62, 0.05, MARMOL, 'frlt', celda=celda)
    # relieve de piedra con dos blasones lisos y su cornisilla
    a, c, v0, v1 = 2.76, 3.68, 16.32, 16.78
    z.caja(B, 'alb_cal', fr, a, c, v0, v1, 0, 0.05, (0.30, 0.185, 0.135, 1), 'frltb', celda=celda)
    pp.moldura(B, 'alb_cal', fr, [(0.0, v1 - 0.01), (0.06, v1 - 0.01), (0.085, v1 + 0.02), (0.085, v1 + 0.04), (0.0, v1 + 0.05)], a - 0.02, c + 0.02, (0.34, 0.21, 0.155, 1), celda, paso=1)
    for m in (0.28, 0.72):
        u = a + (c - a) * m
        esc = lambda k: [(u + q * k, v0 + 0.22 + h * k) for q, h in ((0, -0.18), (0.09, -0.13), (0.14, -0.03), (0.14, 0.15), (-0.14, 0.15), (-0.14, -0.03), (-0.09, -0.13))]  # noqa: B023,E731
        pp.placa(B, 'alb_cal', fr, esc(1.0), 0.05, 0.072, (0.38, 0.24, 0.18, 1), celda)
        pp.placa(B, 'alb_cal', fr, esc(0.62), 0.072, 0.085, (0.33, 0.205, 0.15, 1), celda)
    pp.rotulo(B, fr, 'num_2', 2.39, 17.42, 0.010, celda=celda)
    # ---- pisos
    pers = (0.92, 0.80, 1.0, 1.0, 1.0, 0.45)
    for o, p in zip(pisos, pers):
        _hueco(B, fr, o, 0.26, r, celda)
        z.carpinteria(B, fr, o, 0.26, VERDE, p, PERSIANA, r, celda, 2 if o.w > 1 else 1, (0.30, 0.30, 0.28))
    for y in (y1, y2):
        _balcon(B, fr, 1.02, 4.92, y, r, celda)
        B.wear.append(dict(t='drip', p=fr.p(2.97, y - 0.3, 0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), w=3.0, L=0.8, k=0.35, s=r.randrange(1 << 20)))
    # ---- cornisa, tejadillo de teja parda y antepecho de la azotea
    pp.moldura(B, 'alb_cal', fr, [(0, 24.76), (0.05, 24.76), (0.07, 24.80), (0.36, 24.83), (0.40, 24.85), (0.40, 24.97), (0.0, 24.99)], -0.0, W, CAL, celda)
    al = 0.57                                                             # en la 007 el faldón sube 95 cm en 1,45 m
    W3, V3 = np.array(fr.W), np.array((0, 1.0, 0))
    D = W3 * math.cos(al) - V3 * math.sin(al)
    N = W3 * math.sin(al) + V3 * math.cos(al)
    teja = (0.62, 0.50, 0.46, 1)
    boca = np.array(fr.p(0, 25.03, 0.45))
    L = 1.62
    U3 = np.array(fr.U)
    q = [boca - D * 0.03, boca - D * 0.03 + U3 * W, boca - D * L + U3 * W, boca - D * L]
    nt = int(W / z.T_TEJA)
    o_ = (W - nt * z.T_TEJA) / 2
    z.quads(B, 'alb_teja', [q], [[(-o_, 0.03), (W - o_, 0.03), (W - o_, L), (-o_, L)]], N, teja, 'lm', celda=celda)
    z.hilera(B, boca + U3 * o_, fr.U, D, N, nt, 0.46, r, celda, False, 3, tinte=teja, relleno=False)
    yt = float((boca - D * L)[1])
    wt = 0.45 - L * math.cos(al)
    fp = fr.sub(0, 0, wt)
    fp.u0 = fr.u0
    b.muro(B, 'alb_cal', fp, W, 24.9, yt + 0.22, (), CAL, celda=celda)
    z.caja(B, 'alb_cal', fr, 0, W, yt + 0.22, yt + 0.28, wt - 0.22, wt + 0.03, CAL, 'fktb', celda=celda)
    z.quads(B, 'alb_cal', [[fr.p(W, 24.9, wt - 0.18), fr.p(0, 24.9, wt - 0.18), fr.p(0, yt + 0.22, wt - 0.18), fr.p(W, yt + 0.22, wt - 0.18)]], None, -W3, CAL, 'vc', celda=celda)
    for u, s in ((0.0, -1), (W, 1)):                                      # hastiales blancos del tejadillo
        p = [(0.44, 24.86), (0.44, 25.06), (wt, yt + 0.10), (wt, 24.86)]
        P = [fr.p(u + s * 0.0, v, w) for w, v in p]
        z.quads(B, 'alb_cal', [P], None, U3 * s, CAL, 'vc', celda=celda)
        z.media_cana(B, fr.p(u - s * 0.05, 25.05, 0.42), fr.p(u - s * 0.05, yt + 0.09, wt), (0, 1, 0), r, celda, 0.09, True, teja, 2)
    b.col_tris(B, [tuple(map(float, k)) for k in q], [(0, 1, 2), (0, 2, 3)], 'tile')
    # cuerpo de la escalera, con antena y placas
    y = 24.93
    c = fr.sub(0.78, 0, -2.6)
    z.caja(B, 'alb_cal', c, 0, 2.45, y - 0.1, y + 2.5, -2.6, 0, CAL, 'frlk', celda=celda)
    z.caja(B, 'alb_cal', c, -0.07, 2.52, y + 2.5, y + 2.62, -2.67, 0.07, CAL, 'frlktb', celda=celda)
    b.col_tris(B, [c.p(u, v, w) for v in (y, y + 2.6) for u, w in ((0, 0), (2.45, 0), (2.45, -2.6), (0, -2.6))], [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7)], 'plaster')
    z.caja(B, 'paint', c, 0.9, 1.7, y, y + 2.0, 0.0, 0.02, (0.30, 0.31, 0.30, 1), 'frlt', celda=celda)
    B.kitprop('solar_heater_01', c.p(1.5, y + 2.62, -1.2), 0.0)
    B.kitprop('satellite_dish_01', c.p(-0.02, y + 1.5, -0.5), math.atan2(-fr.U[0], -fr.U[2]))
    z.tubo(B, 'paint', [fr.p(0.16, 24.6, -0.9), fr.p(0.16, 26.7, -0.9)], 0.10, 8, (0.62, 0.62, 0.62, 1), celda=celda)
    pp.torno(B, 'paint', fr.p(0.16, 26.72, -0.9), [(0.05, 0), (0.17, 0.02), (0.17, 0.10), (0.02, 0.17), (0.001, 0.17)], 10, (0.55, 0.55, 0.55, 1), celda)
    # cables de lado a lado bajo el primer balcón y la canaleta que baja junto al ayuntamiento
    for d, rad in ((0.0, 0.019), (0.034, 0.012), (-0.03, 0.009)):
        ln = [(u, v + d + r.uniform(-0.012, 0.012)) for u, v in ((0.0, 18.36), (1.0, 18.40), (2.3, 18.38), (3.6, 18.40), (4.7, 18.39), (W, 18.42))]
        z.tubo(B, 'plastic', [fr.p(u, v, 0.03) for u, v in ln], rad, 4, (0.028, 0.028, 0.030, 1), celda=celda)
    pp.farol_pared(B, fr, 5.33, 18.86, celda)
    b.desgaste(B, fr.sub(0, g), W, 'casa 2')
    return fr, W


def resto(B, ctx):
    """Traseras, patio, medianeras y azotea con las piezas de casas.py. Si cambian y fallan, muros lisos."""
    from . import casas as cs
    from . import casas_plan as cp
    from . import casas_tejados as ct
    p = ctx.datos.parte(PARTE)
    celda = geo.cell_of(*p.centro)
    try:
        casa = cp.plan(ctx.datos, lambda i: i != PARTE)[PARTE]
        vec = cs._Vecinas(p)
        casa.estilo.antepecho, casa.estilo.remate_pretil = 'ciego', 'obra'
        for i in list(casa.techo.pretil):                                 # antepecho macizo y sin barandilla detrás de la visera (fotos 041 y 042)
            casa.techo.pretil[i] = 0.66
        for f in casa.fachadas:
            f.tope = [(u, p.alero + 0.66) for u, _v in f.tope]
        casa.estilo.muro = ('alb_cal', CAL)
        ct.dibuja(B, casa.techo, casa.estilo, celda)
        for f in casa.fachadas:
            if f.i != 1:
                cs.dibuja_fachada(B, ctx, casa, f, vec, celda)
        cs._medianeras(B, casa, vec, ct.techos(), ctx.reservada, celda)
        _visera(B, p, casa.techo, celda)
    except Exception as e:  # noqa: BLE001  (si casas.py cambia por dentro, la casa no puede quedar abierta)
        print(f'[plaza] casa 2: las piezas de casas.py han fallado ({e!r}); van muros lisos')
        for i, a in enumerate(p.aristas):
            if i != 1:
                fr, W = b.marco(a.a, a.b, 0.0)
                b.muro(B, 'alb_cal', fr, W, min(q[1] for q in a.suelo) - 0.35, 25.7, (), CAL, celda=celda)
        b.tapa(B, 'concrete', [list(p.anillos[0])], 24.925, (0.62, 0.55, 0.55, 1), colision='tile', celda=celda)


def _visera(B, p, techo, celda):
    """Tejadillo de teja parda que rodea las fachadas de atrás, con el sofito blanco, y la esquinera de piedra (fotos 041 y 042)."""
    r = b.azar('casa 2', 'visera')
    lados = [8, 9, 10, 11]
    y, vu, sube = p.alero - 0.02, 0.46, 0.24
    eje_ = [tuple(p.aristas[i].a[:2]) for i in lados] + [tuple(p.aristas[lados[-1]].b[:2])]
    fuera, dentro = b.desplaza(eje_, vu), b.desplaza(eje_, 0.0)
    teja = (0.62, 0.52, 0.48, 1)
    for k in range(len(lados)):
        A, C_, D, E = fuera[k], fuera[k + 1], dentro[k + 1], dentro[k]
        n = p.aristas[lados[k]].normal
        t = np.array((A[0] - C_[0], 0.0, A[1] - C_[1]))
        L = float(np.linalg.norm(t))
        U = t / L                                                         # de izquierda a derecha visto desde fuera
        N = np.array((n[0], 0.0, n[1]))
        O_ = np.array((C_[0], y + 0.03, C_[1]))
        uv = lambda q: (float((np.array((q[0], 0, q[1])) - O_ * (1, 0, 1)) @ U), float(-(np.array((q[0], 0, q[1])) - O_ * (1, 0, 1)) @ N) * 1.13)  # noqa: B023,E731
        q = [C_, A, E, D]
        z.quads(B, 'alb_teja', [[(C_[0], y + 0.03, C_[1]), (A[0], y + 0.03, A[1]), (E[0], y + 0.03 + sube, E[1]), (D[0], y + 0.03 + sube, D[1])]], [[uv(k_) for k_ in q]], (0, 1, 0), teja, 'lm', celda=celda)
        z.quads(B, 'alb_cal', [[(C_[0], y - 0.02, C_[1]), (A[0], y - 0.02, A[1]), (E[0], y - 0.16, E[1]), (D[0], y - 0.16, D[1])]], None, (0, -1, 0), CAL, 'lm', celda=celda)
        z.quads(B, 'alb_cal', [[(C_[0], y - 0.02, C_[1]), (A[0], y - 0.02, A[1]), (A[0], y + 0.03, A[1]), (C_[0], y + 0.03, C_[1])]], None, N, CAL, 'vc', celda=celda)
        nt = int(L / z.T_TEJA)
        al = math.atan2(sube, vu)
        z.hilera(B, O_ + U * (L - nt * z.T_TEJA) / 2 + np.array((0, 0.012, 0)) + N * 0.03, U, N * math.cos(al) - np.array((0, math.sin(al), 0)), N * math.sin(al) + np.array((0, math.cos(al), 0)), nt, 0.40, r, celda, False, 3,
                 tinte=teja, relleno=False)
    for k in (1, 2, 3):                                                   # limas
        z.media_cana(B, (fuera[k][0], y + 0.07, fuera[k][1]), (dentro[k][0], y + 0.07 + sube, dentro[k][1]), (0, 1, 0), r, celda, 0.085, False, teja, 2)
    # esquinera: sillarejos pardos a dientes, uno largo y uno corto
    c = p.aristas[11].a[:2]
    n0, n1 = p.aristas[10].normal, p.aristas[11].normal
    y0 = min(q[1] for q in p.aristas[11].suelo) - 0.1
    a, k = y0, 0
    P, H, K, T = [], [], [], []
    while a < y - 0.18:
        h = r.uniform(0.105, 0.135)
        largo = r.uniform(0.27, 0.32) if k % 2 else r.uniform(0.115, 0.14)
        f = r.uniform(0.62, 1.1)
        kk = (min(1, 1.0 * f), 0.60 * f * r.uniform(0.92, 1.08), 0.46 * f * r.uniform(0.92, 1.08), 1)
        s = r.uniform(0.022, 0.036)
        for n, g in ((n0, n1), (n1, n0)):                                 # g: hacia dónde queda la otra cara
            d = np.array((-g[0], 0.0, -g[1]))
            t = np.array((n[1], 0.0, -n[0]))
            t = t if t @ d > 0 else -t
            m = np.array((n[0], 0.0, n[1]))
            O_ = np.array((c[0], 0.0, c[1])) - t * s * 1.05
            e = lambda x, v, w: tuple(O_ + t * x + m * w + np.array((0, v, 0)))  # noqa: B023,E731
            j = lambda: r.uniform(-0.006, 0.006)  # noqa: E731
            L = largo + s
            q = [e(0, a, s), e(L + j(), a + 0.004, s + j()), e(L + j(), a + h - 0.004, s + j()), e(0, a + h, s)]
            P += [q, [q[1], e(L, a + 0.004, 0), e(L, a + h - 0.004, 0), q[2]], [q[3], q[2], e(L, a + h, 0), e(0, a + h, 0)], [q[0], q[1], e(L, a, 0), e(0, a, 0)]]
            H += [m, t, (0, 1, 0), (0, -1, 0)]
            K += [kk] * 4
            u0, v0 = r.uniform(0, 3), r.uniform(0, 3)
            T += [[(u0, v0), (u0 + L, v0), (u0 + L, v0 + h), (u0, v0 + h)]] + [[(u0, v0), (u0 + 0.05, v0), (u0 + 0.05, v0 + h), (u0, v0 + h)]] + [[(u0, v0), (u0 + L, v0), (u0 + L, v0 + 0.05), (u0, v0 + 0.05)]] * 2
        a += h + r.uniform(0.006, 0.012)
        k += 1
    z.quads(B, 'alb_esquisto', P, T, H, np.array(K), 'vc', celda=celda)


def construye(B, ctx):
    n = B.tri_count
    frente(B, ctx, geo.cell_of(-43.5, 68.0))
    m = B.tri_count
    resto(B, ctx)
    print(f'[plaza] casa 2: frente {m - n}, resto {B.tri_count - m} triángulos')
