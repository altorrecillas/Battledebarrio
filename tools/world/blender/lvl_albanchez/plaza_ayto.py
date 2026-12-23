"""El ayuntamiento de Albanchez (Plaza de España, 1), medido sobre las fotos 006, 007, 041 y 042: arco de ladrillo con su paso a la calle
Alcalde Juan Franco, tres balcones con recercado de ladrillo visto, galería de ventanitas, imposta, alero de teja y la trasera encalada."""
import math

import numpy as np

from lvl import geo

from . import base as b
from . import casas_piezas as z
from . import casas_tejados as ct
from . import plaza_piezas as pp

PARTES = {'2672407WG7227S_part1', '2672407WG7227S_part2', '2672407WG7227S_part3'}
# planta: esquinas del bloque (oeste-este del frente, este y oeste de la trasera)
FO, FE = (-42.244, 72.485), (-32.589, 77.815)
TE, TO = (-29.089, 70.945), (-38.105, 65.654)
E1, E2 = (-30.048, 74.142), (-28.66, 71.246)
PO, PE = ((-38.679, 74.446), (-34.939, 67.507)), ((-36.114, 75.854), (-32.423, 68.985))      # paredes del paso: (boca de la plaza, boca de atrás)

BLANCO = (0.93, 0.925, 0.915, 1)                                          # alb_cal casi al natural: blanco de cal recién dada
ATRAS = (0.86, 0.845, 0.81, 1)
GRIS = (0.150, 0.155, 0.168, 1)
LADRILLO = (0.445, 0.106, 0.043, 1)                                        # ladrillo prensado naranja, liso (tinte sobre alb_cal)
JUNTA = (0.30, 0.185, 0.120, 1)
MADERA = (0.36, 0.185, 0.066, 1)                                          # carpintería barnizada
OSCURO = (0.018, 0.017, 0.016, 1)
PARDO = (0.062, 0.047, 0.040)
TEJA = (0.98, 0.62, 0.47, 1)
Y_IMP, Y_REP, Y_NICHO = 22.90, 23.28, 24.62                               # imposta, repisa de la galería y dintel de los nichos
Y_ALERO = 25.16
TECHO = 18.45                                                             # techo del paso
NICHOS = [1.05, 1.90, 2.75, 3.575, 4.38, 6.83, 7.69, 8.54, 9.40, 10.25]
NICHOS_T = [1.38, 2.20, 3.02, 3.83, 4.63, 5.42, 6.22, 7.03, 7.81, 8.63]
ARCO = (4.07, 7.00, 17.58, 0.64)                                          # u0, u1, arranque, flecha
ARCO_T = (3.87, 6.79, 17.05, 0.78)


def _suelo(ctx, fr, W, w=0.12, n=12):
    return [(W * i / n, float(ctx.suelo(fr.p(W * i / n, 0, w)[0], fr.p(W * i / n, 0, w)[2]))) for i in range(n + 1)]


def _derrame(B, mat, fr, cont, fondo, tinte, celda, w0=0.0, zoc=None, saltar=(0,)):
    """Intradós y jambas de un hueco de cualquier forma (contorno antihorario): del paño (w0) hacia dentro. saltar: aristas que no se cierran."""
    U, V = np.array(fr.U), np.array(fr.V)
    P, H, T, C = [], [], [], []
    n = len(cont)
    for i in range(n):
        a, c = cont[i], cont[(i + 1) % n]
        L = math.dist(a, c)
        if i not in saltar and L > 1e-4:
            tr = [(a, c, tinte)]
            if zoc and abs(a[0] - c[0]) < 1e-3:                            # jamba: por debajo del zócalo, su color
                k = (a[0], zoc[0])
                if min(a[1], c[1]) < zoc[0] < max(a[1], c[1]):
                    tr = [(a, k, zoc[1] if a[1] < k[1] else tinte), (k, c, zoc[1] if c[1] < k[1] else tinte)]
            for p, q, t in tr:
                P.append([fr.p(*p, w0), fr.p(*p, -fondo), fr.p(*q, -fondo), fr.p(*q, w0)])
                H.append(-(U * (c[1] - a[1]) - V * (c[0] - a[0])))
                T.append([(w0, p[1]), (-fondo, p[1]), (-fondo, p[1] + math.dist(p, q)), (w0, p[1] + math.dist(p, q))])
                C.append(t)
    z.quads(B, mat, P, T, H, np.array(C, float), 'vc', celda=celda)


def _rect(u0, v0, u1, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _tubo_paredes(B, fr, linea, radio, celda, color=z.NEGRO, seg=4, w=0.03):
    z.tubo(B, 'plastic', [fr.p(u, v, w) for u, v in linea], radio, seg, color, celda=celda)


# ------------------------------------------------------------------------------------------------ frente
def _recercado(B, fr, c, semi, media, pasos, y0, y1, r, celda, arco=None, chaflan=None):
    """Orla de ladrillo de un balcón: c centro, semi = medio hueco, media = medio ancho de la orla en cada paso [(hasta y, medio ancho)],
    arco = (v arranque, flecha, grueso) o chaflan = (ancho, y del dintel) para la de dintel recto."""
    def medio(v):
        for h, m in pasos:
            if v < h:
                return m
        return pasos[-1][1]
    ce, R, m = pp.segmento(c - semi, c + semi, arco[0], arco[1]) if arco else ((0, 0), 0, 0)

    def dentro(v):
        o = medio(v)
        i = semi
        if arco and v > arco[0]:
            q = R + arco[2]
            h = v - ce[1]
            i = h * math.tan(m) if h < q * math.cos(m) else math.sqrt(max(0.0, q * q - h * h))      # bajo el salmer, hasta el arranque de la rosca
        elif chaflan and v > chaflan[1]:
            i = semi + chaflan[0] * (v - chaflan[1]) / (y1 - chaflan[1])
        out = [(c - o, c - i), (c + i, c + o)]
        return [t for t in out if t[1] - t[0] > 0.03]
    # tendel: el mismo contorno, liso, 6 mm por debajo de la cara del ladrillo
    for s in (-1, 1):
        q = [(c + s * semi, y0)]
        prev = y0
        for h, k in pasos:
            q += [(c + s * k, prev), (c + s * k, min(h, y1))]
            prev = min(h, y1)
        if arco:
            n = 8
            t0 = math.acos(min(1.0, (y1 - ce[1]) / (R + arco[2]))) if y1 - ce[1] < R + arco[2] else 0.0
            q += [(ce[0] + s * (R + arco[2] - 0.01) * math.sin(t0 + (m - t0) * i / n), ce[1] + (R + arco[2] - 0.01) * math.cos(t0 + (m - t0) * i / n)) for i in range(n + 1)]
            q.append((c + s * semi, arco[0]))
        else:
            q += [(c + s * (semi + chaflan[0]), y1), (c + s * semi, chaflan[1])]
        pp.placa(B, 'alb_cal', fr, q, 0.0, 0.016, JUNTA, celda)
    pp.ladrillos(B, fr, dentro, (y0, y1), 0.022, LADRILLO, r, celda)
    if arco:
        pp.rosca(B, fr, ce, R, R + arco[2], math.pi / 2 - m, math.pi / 2 + m, 0.0, 0.030, LADRILLO, JUNTA, r, celda)


def _balcon(B, fr, c, semi, y, alto, ext, r, celda, cont, tinte, marco, peana, visillo):
    _derrame(B, 'alb_cal', fr, cont, 0.24, tinte, celda)
    o = b.Op('balcony', c - semi, y, c + semi, y + alto)
    if len(cont) > 4:                                                      # tímpano blanco sobre la carpintería
        pts, tris = b.triangula([[(c - semi, y + alto)] + [(c + semi, y + alto)] + [q for q in cont[2:]]])
        b.malla(B, 'alb_cal', [fr.p(u, v, -0.17) for u, v in pts], tris, [(fr.u0 + u, v) for u, v in pts], tinte, 'vc', celda=celda)
        z.quads(B, 'alb_cal', [[fr.p(o.u0, o.v1, -0.24), fr.p(o.u1, o.v1, -0.24), fr.p(o.u1, o.v1, -0.17), fr.p(o.u0, o.v1, -0.17)]], None, (0, -1, 0), tinte, 'vc', celda=celda)
    z.carpinteria(B, fr, o, 0.24, marco, 0.0, (0.5, 0.5, 0.5, 1), r, celda, 2, visillo, None, peana)
    # manilla y junquillos
    z.caja(B, 'iron', fr, c - 0.012, c + 0.012, y + 1.0, y + 1.14, -0.19, -0.15, (0.42, 0.36, 0.22, 1), 'frltb', celda=celda)
    # losa blanca de canto fino con dos ménsulas y baranda de fundición
    a, d, v, f = c - semi - ext, c + semi + ext, y - 0.02, 0.46
    pp.moldura(B, 'alb_cal', fr, [(0, v - 0.12), (f - 0.05, v - 0.12), (f - 0.03, v - 0.07), (f + 0.02, v - 0.05), (f + 0.02, v), (0, v)], a, d, tinte, celda, paso=0.7)
    for u in (a + 0.30, d - 0.30):
        q = [(0, v - 0.55), (0.05, v - 0.52), (0.07, v - 0.44), (0.10, v - 0.36), (0.19, v - 0.28), (0.30, v - 0.235), (0.35, v - 0.19), (0.36, v - 0.12), (0, v - 0.12)]
        pp.moldura(B, 'alb_cal', fr, q[:-1], u - 0.06, u + 0.06, tinte, celda, paso=1)
    z.baranda_balcon(B, fr, a + 0.04, d - 0.04, f - 0.03, v, 1.0, 'balaustres_fundidos', r, celda, (0.022, 0.022, 0.024, 1))
    pts = [fr.p(a, v, 0), fr.p(d, v, 0), fr.p(d, v, f), fr.p(a, v, f), fr.p(a, v + 1, f), fr.p(d, v + 1, f)]
    b.col_tris(B, pts, [(0, 3, 2), (0, 2, 1), (3, 4, 5), (3, 5, 2)], 'plaster')
    N, U = (fr.W[0], fr.W[2]), (fr.U[0], fr.U[2])
    B.wear.append(dict(t='drip', p=fr.p(c, v - 0.12, 0), U=U, W=N, w=d - a - 0.3, L=0.55, k=0.5, s=r.randrange(1 << 20)))
    return a, d, v, f


def _escudo(B, fr, c, celda, tinte):
    """Placa blanca en relieve con su cornisilla, un blasón partido liso y el remate en punta. Sin copiar el escudo."""
    y = 21.46
    pp.moldura(B, 'alb_cal', fr, [(0, y + 0.10), (0.04, y + 0.10), (0.07, y + 0.13), (0.07, y + 0.16), (0.02, y + 0.17)], c - 0.29, c + 0.29, tinte, celda, paso=1)
    z.caja(B, 'alb_cal', fr, c - 0.25, c + 0.25, y + 0.17, y + 0.84, 0, 0.035, tinte, 'frl', celda=celda)
    pp.moldura(B, 'alb_cal', fr, [(0, y + 0.80), (0.05, y + 0.80), (0.055, y + 0.86), (0.10, y + 0.89), (0.12, y + 0.95), (0.12, y + 0.99), (0, y + 1.0)], c - 0.37, c + 0.37, tinte, celda, paso=1)
    z.caja(B, 'alb_cal', fr, c - 0.20, c + 0.20, y + 0.98, y + 1.07, 0, 0.05, tinte, 'frlt', celda=celda)
    pp.placa(B, 'alb_cal', fr, [(c, y), (c + 0.05, y + 0.05), (c + 0.12, y + 0.07), (c + 0.24, y + 0.105), (c - 0.24, y + 0.105), (c - 0.12, y + 0.07), (c - 0.05, y + 0.05)], 0, 0.05, tinte, celda)
    esc = lambda k, dy: [(c + q * k, y + 0.45 + (h - 0.45) * k + dy) for q, h in ((0, 0.20), (0.09, 0.235), (0.16, 0.32), (0.165, 0.60), (-0.165, 0.60), (-0.16, 0.32), (-0.09, 0.235))]  # noqa: E731
    pp.placa(B, 'alb_cal', fr, esc(1.0, 0), 0.035, 0.062, tinte, celda)
    pp.placa(B, 'alb_cal', fr, [(c - 0.13, y + 0.45), (c - 0.008, y + 0.45), (c - 0.008, y + 0.57), (c - 0.13, y + 0.57)], 0.062, 0.074, tinte, celda)
    pp.placa(B, 'alb_cal', fr, [(c + 0.008, y + 0.45), (c + 0.13, y + 0.45), (c + 0.13, y + 0.57), (c + 0.008, y + 0.57)], 0.062, 0.070, tinte, celda)
    for k in range(4):                                                    # media punta: cuatro fajas
        h = y + 0.27 + 0.045 * k
        z.caja(B, 'alb_cal', fr, c - 0.055 - 0.018 * k, c + 0.055 + 0.018 * k, h, h + 0.026, 0.062, 0.072, tinte, 'frltb', celda=celda)
    for i, (u, h) in enumerate(((-0.13, 0.655), (-0.068, 0.69), (0.0, 0.71), (0.068, 0.69), (0.13, 0.655))):      # corona
        pp.placa(B, 'alb_cal', fr, [(c + u * 0.85 - 0.028, y + 0.615), (c + u * 0.85 + 0.028, y + 0.615), (c + u + 0.012, y + h), (c + u, y + h + 0.03), (c + u - 0.012, y + h)], 0.035, 0.066, tinte, celda)
    z.caja(B, 'alb_cal', fr, c - 0.14, c + 0.14, y + 0.605, y + 0.63, 0.035, 0.072, tinte, 'frltb', celda=celda)


def _galeria(B, fr, W, nichos, semi, tinte, marco, r, celda, persianas, puertas=(), ciego=None, repisa=Y_REP):
    """Fila de ventanitas metidas 28 cm detrás de pilares, con la repisa corrida de la imposta."""
    f = 0.28
    pas = max(2, int(W / 1.1))
    # repisa y dintel de los nichos (van corridos: los pilares los pisan)
    for y, h in ((repisa, 1), (Y_NICHO, -1)):
        z.quads(B, 'alb_cal', [[fr.p(W * i / pas, y, -f), fr.p(W * (i + 1) / pas, y, -f), fr.p(W * (i + 1) / pas, y, 0.0), fr.p(W * i / pas, y, 0.0)] for i in range(pas)],
                None, (0, h, 0), tinte, 'vc', celda=celda)
    x = 0.0
    bordes = [(c - semi, c + semi) for c in nichos] + ([ciego] if ciego else [])
    bordes.sort()
    for u0, u1 in bordes + [(W, W)]:
        if u0 - x > 0.02:
            caras = 'f' + ('l' if x > 0 else '') + ('r' if u0 < W else '')
            for k0, k1 in ((repisa, (repisa + Y_NICHO) / 2), ((repisa + Y_NICHO) / 2, Y_NICHO)):
                z.caja(B, 'alb_cal', fr, x, u0, k0, k1, -f, 0.0, tinte, caras, celda=celda)
        x = u1
    if ciego:
        z.quads(B, 'alb_cal', [[fr.p(ciego[0], repisa, -0.20), fr.p(ciego[1], repisa, -0.20), fr.p(ciego[1], Y_NICHO, -0.20), fr.p(ciego[0], Y_NICHO, -0.20)]],
                [[(fr.u0 + ciego[0], repisa), (fr.u0 + ciego[1], repisa), (fr.u0 + ciego[1], Y_NICHO), (fr.u0 + ciego[0], Y_NICHO)]], fr.W, tinte, 'lm', celda=celda)
    for i, c in enumerate(nichos):
        o = b.Op('window', c - semi, repisa, c + semi, Y_NICHO - 0.05)
        z.quads(B, 'alb_cal', [[fr.p(o.u0, o.v1, -f + 0.02), fr.p(o.u1, o.v1, -f + 0.02), fr.p(o.u1, Y_NICHO, -f + 0.02), fr.p(o.u0, Y_NICHO, -f + 0.02)]], None, fr.W, tinte, 'vc', celda=celda)
        if i in puertas:
            z.caja(B, 'alb_madera', fr, o.u0, o.u1, o.v0, o.v1, -f - 0.03, -f, (0.42, 0.34, 0.28, 1), 'f', celda=celda)
            z.quads(B, 'glass', [[fr.p(o.u0 + 0.10, o.v0 + 0.35, -f + 0.006), fr.p(o.u1 - 0.10, o.v0 + 0.35, -f + 0.006), fr.p(o.u1 - 0.10, o.v1 - 0.10, -f + 0.006), fr.p(o.u0 + 0.10, o.v1 - 0.10, -f + 0.006)]],
                    [[(0, 0), (1, 0), (1, 1), (0, 1)]], fr.W, (1, 1, 1, 0.3), 'nb', celda=celda)
        else:
            z.carpinteria(B, fr, o, f, marco, persianas[i] if persianas else 0.0, (0.50, 0.53, 0.38, 1), r, celda, 1)


def _cornisa(B, fr, W, tinte, celda):
    pp.moldura(B, 'alb_cal', fr, [(0.0, Y_NICHO), (0.0, 24.74), (0.045, 24.76), (0.05, 24.83), (0.10, 24.86), (0.115, 24.94), (0.17, 24.965), (0.17, 25.05), (0.21, 25.07), (0.21, 25.12)], 0.0, W, tinte, celda)


def _imposta(B, fr, W, tinte, celda):
    pp.moldura(B, 'alb_cal', fr, [(0.0, Y_IMP - 0.02), (0.045, Y_IMP - 0.02), (0.05, Y_IMP + 0.045), (0.095, Y_IMP + 0.075), (0.105, Y_IMP + 0.13), (0.155, Y_IMP + 0.16),
                                       (0.16, Y_REP - 0.015), (0.145, Y_REP), (0.0, Y_REP + 0.012)], 0.0, W, tinte, celda, paso=0.8)


def _oxido(B, fr, W, r, celda, k):
    """Churretes de óxido y mugre en la faja de la imposta, bajo los pilares y las bajadas (006)."""
    u = 0.3
    while u < W - 0.3:
        n = r.choice(('oxido_b', 'oxido_c', 'oxido_a'))
        a, h = r.uniform(0.05, 0.13), r.uniform(0.10, 0.20)
        t = r.uniform(0.25, 0.8) * k
        pp.calca(B, n, [fr.p(u - a, Y_REP - 0.005 - h, 0.1625), fr.p(u + a, Y_REP - 0.005 - h, 0.1625), fr.p(u + a, Y_REP - 0.004, 0.1625), fr.p(u - a, Y_REP - 0.004, 0.1625)], fr.W, (1, 0.92, 0.80, t), celda)
        u += r.uniform(0.15, 0.75)


def frente(B, ctx, celda):
    r = b.azar('ayuntamiento', 'frente')
    fr, W = b.marco(FE, FO, 0.0)
    suelo = _suelo(ctx, fr, W)
    pie = [(u, v - b.ENTERRADO) for u, v in suelo]
    sv = lambda u: float(np.interp(u, *zip(*suelo)))  # noqa: E731
    y = 18.77                                                             # solería de los balcones
    PI, PD = (1.55, sv(2.1) + 0.02, 2.70, 17.42), (8.62, sv(9.3) + 0.02, 9.92, 17.46)
    paso = pp.hueco_arco(ARCO[0], 14.0, ARCO[1], ARCO[2], ARCO[3])
    semi = 0.575
    bal = [(1.93, pp.hueco_arco(1.93 - semi, y, 1.93 + semi, 21.06, 0.30, 12)), (5.56, _rect(5.56 - semi, y, 5.56 + semi, 21.05)),
           (9.24, pp.hueco_arco(9.24 - semi, y, 9.24 + semi, 21.06, 0.30, 12))]
    huecos = [paso, _rect(*PI), _rect(*PD)] + [q for _, q in bal]
    b.muro(B, 'alb_cal', fr, W, pie, Y_IMP + 0.02, huecos, BLANCO, colision=None, celda=celda)
    # zócalo pintado a brocha: a nivel, con el borde algo torcido
    f2 = fr.sub(0, 0, 0.010)
    f2.u0 = fr.u0
    n = 40
    cor = [(W * i / n, 16.01 + r.uniform(-0.012, 0.012)) for i in range(n + 1)]
    b.muro(B, 'alb_cal', f2, W, pie, cor, [paso, _rect(*PI), _rect(*PD)], GRIS, colision=None, celda=celda)
    # colisión con el paso abierto
    A = pp.hueco_arco(ARCO[0], 13.6, ARCO[1], ARCO[2], ARCO[3], 4)
    cont = [(0, 13.6), A[0]] + A[2:][::-1] + [A[1], (W, 13.6), (W, Y_ALERO), (0, Y_ALERO)]
    pts, tris = b.triangula([cont])
    b.col_tris(B, [fr.p(*q) for q in pts], tris, 'plaster')
    # ---- arco
    c, R, m = pp.segmento(*ARCO)
    _derrame(B, 'alb_cal', fr, paso, 0.36, por_pared(), celda, zoc=(16.01, GRIS), saltar=(0,))
    pp.rosca(B, fr, c, R - 0.004, R + 0.225, math.pi / 2 - m, math.pi / 2 + m, -0.03, 0.028, LADRILLO, JUNTA, r, celda)
    # ---- balcones
    pasos = [(19.42, 1.39), (20.22, 1.265), (99, 1.13)]
    for i, (cu, q) in enumerate(bal):
        if i == 1:
            _recercado(B, fr, cu, semi, 1, [(19.42, 1.39), (20.22, 1.25), (21.06, 1.39), (99, 1.24)], 18.66, 21.41, r, celda, chaflan=(0.30, 21.06))
        else:
            _recercado(B, fr, cu, semi, 1, pasos, 18.66, 21.45, r, celda, arco=(21.06, 0.30, 0.27))
        a, d, v, f = _balcon(B, fr, cu, semi, y, 2.28 if i == 1 else 2.17, 0.425, r, celda, q, BLANCO, MADERA if i != 1 else por(MADERA, 0.62), 0.78,
                             ((0.45, 0.42, 0.40), (0.20, 0.19, 0.18), (0.50, 0.42, 0.40))[i])
        BANDERAS = {0: [(-0.70, 'parda')], 1: [(-0.80, 'es'), (0.78, 'pueblo')], 2: [(-0.80, 'an'), (0.80, 'al')]}[i]
        for du, cual in BANDERAS:
            u = cu + du * 1.18
            s = 1 if du > 0 else -1
            pp.bandera(B, fr.p(u, v + 0.12, f + 0.01), fr.p(u + s * r.uniform(0.02, 0.10), v + 3.02 + r.uniform(-0.08, 0.05), f + r.uniform(0.34, 0.46)), COLORES[cual], r, celda, fr.W, s)
            for h in (0.20, 0.96):                                        # abrazaderas a la baranda
                z.caja(B, 'iron', fr, u - 0.03, u + 0.03, v + h, v + h + 0.03, f - 0.04, f + 0.05, z.NEGRO, 'frltb', celda=celda)
    _escudo(B, fr, 5.50, celda, BLANCO)
    # ---- imposta, galería y cornisa
    _imposta(B, fr, W, BLANCO, celda)
    _galeria(B, fr, W, NICHOS, 0.285, BLANCO, (0.40, 0.20, 0.065, 1), r, celda, None, ciego=(4.93, 6.25))
    _cornisa(B, fr, W, BLANCO, celda)
    _oxido(B, fr, W, r, celda, 1.0)
    # ---- puertas de la calle, con su cortina de tiras
    for i, q in enumerate((PI, PD)):
        o = b.Op('door', *q)
        z.derrame(B, 'alb_cal', fr, o, 0.30, BLANCO, celda, abajo=False, corte=(16.01, 'alb_cal', GRIS, 0.010))
        z.quads(B, 'alb_madera', [[fr.p(o.u0, o.v0, -0.30), fr.p(o.u1, o.v0, -0.30), fr.p(o.u1, o.v1, -0.30), fr.p(o.u0, o.v1, -0.30)]], None, fr.W, (0.28, 0.24, 0.2, 1), 'vc', celda=celda)
        z.caja(B, 'paint', fr, o.u0, o.u1, o.v1 - 0.045, o.v1, -0.13, -0.05, (0.35, 0.34, 0.32, 1), 'fb', celda=celda)
        z.cortina(B, fr, o.u0 + 0.01, o.u1 - 0.01, o.v0 + 0.05, o.v1 - 0.045, -0.10, PARDO, celda, r, 0.040, 0.62)
        z.caja(B, 'paint', fr, o.u0 - (0.07 if i == 0 else 0), o.u1 + (0.07 if i == 0 else 0), o.v0 - 0.25, o.v0 + 0.012, -0.30, 0.09 if i == 0 else 0.015, z.MARMOL, 'frlt', celda=celda)
    # ---- rótulo de chapa, tablón, placas y buzones
    z.caja(B, 'paint', fr, 8.45, 9.95, 17.63, 17.92, 0, 0.045, (0.36, 0.36, 0.34, 1), 'frltb', celda=celda)
    z.caja(B, 'paint', fr, 8.47, 9.93, 17.65, 17.90, 0.045, 0.049, (0.52, 0.51, 0.48, 1), 'f', celda=celda)
    z.caja(B, 'paint', fr, 7.08, 8.58, 16.03, 17.05, 0, 0.05, (0.72, 0.72, 0.70, 1), 'frltb', celda=celda)                    # vitrina de los avisos
    if not pp.rotulo(B, fr, 'tablon', 7.83, 16.54, 0.052, 1.40, 0.92, celda=celda):
        z.caja(B, 'paint', fr, 7.13, 8.53, 16.08, 17.00, 0.05, 0.052, (0.50, 0.36, 0.20, 1), 'f', celda=celda)
    z.caja(B, 'paint', fr, 7.815, 7.845, 16.08, 17.00, 0.05, 0.066, (0.72, 0.72, 0.70, 1), 'frl', celda=celda)
    # el letrero va en una línea: las dos palabras de la placa del atlas, puestas seguidas sobre la chapa
    for corte, u0, u1 in (((0.330, 0.545, 0.672, 0.79), 8.545, 8.845), ((0.066, 0.235, 0.942, 0.470), 8.925, 9.855)):
        pp.rotulo(B, fr, 'placa_consistorial', (u0 + u1) / 2, 17.775, 0.051, u1 - u0, 0.135, (0.74, 0.73, 0.69, 1), celda, corte)
    z.caja(B, 'paint', fr, 7.72, 8.06, 17.24, 17.68, 0, 0.008, (0.62, 0.62, 0.60, 1), 'frltb', celda=celda)                     # aviso en su funda
    z.caja(B, 'paint', fr, 7.75, 8.03, 17.53, 17.65, 0.008, 0.0095, (0.10, 0.17, 0.30, 1), 'f', celda=celda)
    for i in range(5):
        z.caja(B, 'paint', fr, 7.755, 8.02 - 0.05 * (i % 2), 17.475 - 0.042 * i, 17.487 - 0.042 * i, 0.008, 0.0095, (0.16, 0.16, 0.16, 1), 'f', celda=celda)
    pp.rotulo(B, fr, 'num_1', 10.12, 17.36, 0.012, celda=celda)
    z.caja(B, 'paint', fr, 10.055, 10.185, 17.275, 17.445, 0, 0.010, (0.4, 0.3, 0.2, 1), 'rltb', celda=celda)
    z.buzon(B, fr, 10.38, 16.50, celda, _fijo((0.02, 0.02, 0.022, 1)))
    # buzón amarillo de esquinas romas
    z.caja(B, 'paint', fr, 3.03, 3.53, 16.42, 16.98, 0, 0.20, (0.62, 0.36, 0.015, 1), 'frltb', celda=celda)
    pp.rotulo(B, fr, 'buzon_amarillo', 3.28, 16.70, 0.2025, 0.46, 0.53, celda=celda)
    z.caja(B, 'paint', fr, 3.01, 3.55, 16.96, 17.01, 0, 0.22, (0.60, 0.35, 0.015, 1), 'frltb', celda=celda)
    pp.rotulo(B, fr, 'aviso_plaza', 3.24, 17.68, 0.012, 0.42, 0.44, celda=celda)
    # ---- instalaciones: mazo de cables que sube sobre el arco, cajas, canaletas y aparatos de aire
    base = [(0.0, 18.42), (0.9, 18.40), (2.2, 18.43), (3.4, 18.40), (4.2, 18.45), (4.9, 18.60), (5.5, 18.66), (6.2, 18.60), (6.9, 18.47), (7.6, 18.44), (8.7, 18.40), (9.8, 18.38), (10.72, 18.42)]
    for k, (d, rad) in enumerate(((0.0, 0.020), (0.032, 0.014), (-0.030, 0.012), (0.055, 0.008))):
        q = [(u, v + d + r.uniform(-0.012, 0.012)) for u, v in base]
        _tubo_paredes(B, fr, q, rad, celda, (0.028, 0.028, 0.030, 1) if k != 2 else (0.36, 0.35, 0.33, 1), 4, 0.034 + 0.012 * (k % 2))
    sube = [(10.72, 18.42), (10.78, 18.62), (10.80, 19.6), (10.79, 21.0), (10.82, 22.2), (10.80, 22.84)]
    for d, rad in ((0.0, 0.020), (0.034, 0.012)):
        _tubo_paredes(B, fr, [(u + d, v) for u, v in sube], rad, celda, w=0.03)
    for q, rad, col in (([(6.95, 18.45), (7.02, 18.15), (6.99, 17.95), (7.06, 17.78)], 0.012, (0.03, 0.03, 0.03, 1)), ([(7.05, 18.50), (7.25, 18.82), (7.42, 18.95), (7.55, 18.98)], 0.007, (0.5, 0.5, 0.48, 1)),
                        ([(7.6, 18.98), (7.62, 18.72), (7.75, 18.5)], 0.008, (0.45, 0.44, 0.42, 1)), ([(10.55, 18.40), (10.56, 18.1), (10.52, 17.95)], 0.006, (0.03, 0.03, 0.03, 1)),
                        ([(3.80, 18.40), (3.80, 17.6), (3.80, 16.62)], 0.012, (0.75, 0.74, 0.71, 1))):
        _tubo_paredes(B, fr, q, rad, celda, col, 4, 0.014)
    for u0, u1, v0, v1, g, col in ((7.42, 7.66, 18.93, 19.33, 0.11, (0.62, 0.60, 0.54, 1)), (10.42, 10.64, 18.62, 18.92, 0.08, (0.68, 0.68, 0.66, 1)),
                                   (10.66, 10.84, 22.36, 22.78, 0.14, (0.62, 0.62, 0.60, 1)), (4.23, 4.29, 16.74, 16.83, 0.02, (0.55, 0.40, 0.24, 1))):
        z.caja(B, 'plastic', fr, u0, u1, v0, v1, 0, g, col, 'frltb', celda=celda)
    yaw = math.atan2(fr.W[0], fr.W[2])
    B.kitprop('ac_unit_01', fr.p(3.45, 18.80, 0.02), yaw)
    B.kitprop('ac_unit_01', fr.p(10.30, Y_REP + 0.03, -0.20), yaw)
    # ---- desgaste
    b.desgaste(B, fr.sub(0, sv(5.5)), W, 'ayuntamiento frente')
    U, N = (fr.U[0], fr.U[2]), (fr.W[0], fr.W[2])
    for _ in range(9):
        u = r.uniform(0.4, W - 0.4)
        B.wear.append(dict(t='drip', p=fr.p(u, Y_IMP - 0.02, 0), U=U, W=N, w=r.uniform(0.2, 0.9), L=r.uniform(0.3, 1.3), k=r.uniform(0.2, 0.5), s=r.randrange(1 << 20)))
    return fr, W


def por(c, k):
    return pp.por(c, k)


def por_pared():
    return (0.90, 0.895, 0.88, 1)


class _fijo:
    """Hace de generador para las piezas que eligen el color al azar: siempre el mismo."""

    def __init__(self, c):
        self.c = c

    def choice(self, _):
        return self.c


COLORES = {                                                               # franjas a lo alto de la vaina, lisas y sin escudo
    'es': [(0.25, (0.42, 0.012, 0.012)), (0.50, (0.75, 0.40, 0.01)), (0.25, (0.42, 0.012, 0.012))],
    'an': [(0.34, (0.010, 0.115, 0.045)), (0.33, (0.72, 0.72, 0.68)), (0.33, (0.010, 0.115, 0.045))],
    'al': [(0.42, (0.70, 0.69, 0.66)), (0.20, (0.50, 0.012, 0.016)), (0.38, (0.70, 0.69, 0.66))],
    'pueblo': [(0.5, (0.50, 0.46, 0.33)), (0.5, (0.20, 0.17, 0.085))],
    'parda': [(1.0, (0.62, 0.60, 0.55))]}


# ------------------------------------------------------------------------------------------------ paso
def _farolillo(B, x, y, zz, celda):
    """Farolillo hexagonal negro colgado de una cadena corta."""
    z.tubo(B, 'iron', [(x, y, zz), (x, y - 0.25, zz)], 0.006, 4, z.NEGRO, celda=celda)
    pp.torno(B, 'iron', (x, y - 0.015, zz), [(0.045, 0.015), (0.04, 0.0), (0.012, -0.012)], 6, z.NEGRO, celda, suave=False)
    c = (x, y - 0.62, zz)
    pp.torno(B, 'iron', c, [(0.012, -0.035), (0.03, -0.015), (0.062, 0.0), (0.066, 0.015), (0.0, 0.016)], 6, z.NEGRO, celda, suave=False)
    pp.torno(B, 'iron', c, [(0.112, 0.262), (0.128, 0.270), (0.105, 0.300), (0.05, 0.335), (0.02, 0.345), (0.016, 0.372), (0.001, 0.38)], 6, z.NEGRO, celda, suave=False)
    a = [k * math.pi / 3 for k in range(6)]
    for q in a:
        z.tubo(B, 'iron', [(x + 0.062 * math.cos(q), c[1] + 0.01, zz - 0.062 * math.sin(q)), (x + 0.110 * math.cos(q), c[1] + 0.268, zz - 0.110 * math.sin(q))], 0.007, 3, z.NEGRO, celda=celda)
    P = []
    for p, q in zip(a, a[1:] + a[:1]):
        P.append([(x + 0.058 * math.cos(p), c[1] + 0.018, zz - 0.058 * math.sin(p)), (x + 0.058 * math.cos(q), c[1] + 0.018, zz - 0.058 * math.sin(q)),
                  (x + 0.106 * math.cos(q), c[1] + 0.264, zz - 0.106 * math.sin(q)), (x + 0.106 * math.cos(p), c[1] + 0.264, zz - 0.106 * math.sin(p))])
    H = [np.array(q[0]) + np.array(q[1]) - 2 * np.array((x, c[1] + 0.018, zz)) for q in P]
    z.quads(B, 'glass', P, [[(0, 0), (1, 0), (1, 1), (0, 1)]] * 6, H, (1, 1, 1, 0.9), 'nb', celda=celda)
    pp.torno(B, 'paint', c, [(0.02, 0.05), (0.032, 0.09), (0.028, 0.14), (0.001, 0.165)], 6, (0.66, 0.64, 0.56, 1), celda)


def paso(B, ctx, celda):
    """Interior del paso: paredes con zócalo gris que sigue la cuesta, techo plano blanco y las puertas del lado oeste."""
    r = b.azar('ayuntamiento', 'paso')
    F, WF = b.marco(FE, FO, 0.0)
    T, WT = b.marco(TO, TE, 0.0)
    f, ft = 0.36, 0.30
    blanco = por_pared()
    for lado, (d, t) in (('o', PO), ('e', PE)):
        fr, W = b.marco(t, d, 0.0) if lado == 'o' else b.marco(d, t, 0.0)
        n = 10
        en = lambda u: float(ctx.suelo(*(np.array(fr.p(u, 0, 0.35))[[0, 2]])))  # noqa: B023,E731
        s = [(W * i / n, en(min(W - 0.4, max(0.4, W * i / n)))) for i in range(n + 1)]
        a, c = (f, W - ft) if lado == 'o' else (ft, W - f)
        ops = []
        if lado == 'o':
            ops = [b.Op('door', 5.62, en(6.05) + 0.02, 6.44, en(6.05) + 2.22), b.Op('window', 2.46, 15.72, 3.30, 16.86)]
        pie = [(u, v - b.ENTERRADO) for u, v in s]
        b.muro(B, 'alb_cal', fr, W, pie, TECHO, ops, blanco, colision=None, u=(a, c), celda=celda)
        g = fr.sub(0, 0, 0.008)
        g.u0 = fr.u0
        cor = [(u, v + 1.02 + r.uniform(-0.01, 0.01)) for u, v in s]
        b.muro(B, 'alb_cal', g, W, pie, cor, [ops[0]] if ops else [], GRIS, colision=None, u=(a, c), celda=celda)
        pts, tris = b.triangula([[(0, 13.2), (W, 13.2), (W, TECHO), (0, TECHO)]])
        b.col_tris(B, [fr.p(*q) for q in pts], tris, 'plaster')
        # mochetas: las paredes no van a escuadra con las fachadas, así que cada esquina se cierra con una tira de la jamba a la pared
        for A, G, g_, uf in ((F, ARCO, f, a if lado == 'o' else c), (T, ARCO_T, ft, c if lado == 'o' else a)):
            uj = min(G[:2], key=lambda q: math.dist(np.array(A.p(q, 0, -g_))[[0, 2]], np.array(fr.p(uf, 0, 0))[[0, 2]]))  # noqa: B023
            J = np.array(A.p(uj, 0, -g_))
            zc = en(min(W - 0.4, max(0.4, uf))) + 1.03
            for v0, v1, w, col in ((zc - 1.6, zc, 0.008, GRIS), (zc, TECHO, 0.0, blanco)):
                P = np.array(fr.p(uf, 0, w))
                q = [(J[0], v0, J[2]), (P[0], v0, P[2]), (P[0], v1, P[2]), (J[0], v1, J[2])]
                n = np.cross(np.array(q[1]) - q[0], (0, 1.0, 0))
                z.quads(B, 'alb_cal', [q, q], None, [n, -n], col, 'vc', celda=celda)
        if lado == 'o':
            o = ops[0]
            z.derrame(B, 'alb_cal', fr, o, 0.16, blanco, celda, abajo=False, corte=(en(6.05) + 1.02, 'alb_cal', GRIS, 0.008))
            z.puerta(B, fr, o, 'madera', (0.42, 0.36, 0.30, 1), celda, r, 0.14, 'tablas')
            z.cortina(B, fr, o.u0 + 0.02, o.u1 - 0.30, o.v0 + 0.06, o.v1 - 0.03, -0.07, (0.16, 0.10, 0.055), celda, r, 0.045, 0.6)
            z.caja(B, 'paint', fr, o.u0 - 0.02, o.u1 + 0.02, o.v0 - 0.2, o.v0 + 0.01, -0.16, 0.05, z.MARMOL, 'frlt', celda=celda)
            o = ops[1]
            z.derrame(B, 'alb_cal', fr, o, 0.16, blanco, celda)
            z.carpinteria(B, fr, o, 0.16, (0.16, 0.10, 0.06, 1), 0.0, (0.5, 0.5, 0.5, 1), r, celda, 2, (0.30, 0.29, 0.27))
            for i in range(8):                                            # reja llana, negra, a haces del muro
                u = o.u0 + (o.w) * (i + 0.5) / 8
                z.tubo(B, 'iron', [fr.p(u, o.v0 - 0.02, 0.018), fr.p(u, o.v1 + 0.02, 0.018)], 0.008, 4, celda=celda)
            for v in (o.v0 + 0.12, (o.v0 + o.v1) / 2, o.v1 - 0.12):
                z.caja(B, 'iron', fr, o.u0 - 0.04, o.u1 + 0.04, v - 0.012, v + 0.012, 0.012, 0.024, z.NEGRO, 'frltb', celda=celda)
            z.caja(B, 'alb_madera', fr, 4.72, 5.18, 15.95, 16.55, 0, 0.03, (1, 0.98, 0.9, 1), 'frltb', celda=celda)                # placa de madera
            z.caja(B, 'paint', fr, 4.77, 5.13, 16.00, 16.50, 0.03, 0.034, (0.55, 0.42, 0.20, 1), 'f', celda=celda)
        else:
            z.contador(B, fr, 5.9, en(5.9) + 1.35, celda, r, True)
        B.wear.append(dict(t='splash', p0=fr.p(a, en(a), 0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), len=c - a, h=(0.1, 0.4), k=0.7, s=r.randrange(1 << 20)))
        B.wear.append(dict(t='foot', p0=fr.p(a, en(a), 0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), len=c - a, d=0.4, k=0.6, s=r.randrange(1 << 20)))
    # techo
    q = [PO[0], PO[1], PE[1], PE[0]]
    b.tapa(B, 'alb_cal', [q if b.area(q) > 0 else q[::-1]], TECHO, (0.88, 0.875, 0.86, 1), abajo=True, colision='plaster', celda=celda)
    # testeros por dentro, sobre cada arco
    for fr, A, g in ((F, ARCO, f), (T, ARCO_T, ft)):
        cont = pp.hueco_arco(A[0], 0, A[1], A[2], A[3])[2:]                # del lado derecho al izquierdo, por la clave
        pol = [(A[1], TECHO), (A[0], TECHO)] + cont[::-1]
        pol = pol if pp._area(pol) > 0 else pol[::-1]
        pts, tris = b.triangula([pol])
        b.malla(B, 'alb_cal', [fr.p(u, v, -g) for u, v in pts], [t[::-1] for t in tris], [(-u, v) for u, v in pts], blanco, 'vc', celda=celda)
    for k in (0.14, 0.86):
        p = [(PO[0][i] + PE[0][i]) / 2 * (1 - k) + (PO[1][i] + PE[1][i]) / 2 * k for i in (0, 1)]
        _farolillo(B, p[0], TECHO, p[1], celda)


# ------------------------------------------------------------------------------------------------ trasera
def trasera(B, ctx, celda):
    r = b.azar('ayuntamiento', 'trasera')
    fr, W = b.marco(TO, TE, 0.0)
    suelo = _suelo(ctx, fr, W)
    pie = [(u, v - b.ENTERRADO) for u, v in suelo]
    sv = lambda u: float(np.interp(u, *zip(*suelo)))  # noqa: E731
    paso_ = pp.hueco_arco(ARCO_T[0], 12.8, ARCO_T[1], ARCO_T[2], ARCO_T[3])
    ven = [b.Op('window', 1.68, 19.42, 2.78, 20.98), b.Op('window', 4.70, 19.42, 5.86, 20.98), b.Op('window', 8.40, 19.38, 9.60, 20.96)]
    b.muro(B, 'alb_cal', fr, W, pie, Y_IMP + 0.02, [paso_] + ven, ATRAS, colision=None, celda=celda)
    A = pp.hueco_arco(ARCO_T[0], 12.6, ARCO_T[1], ARCO_T[2], ARCO_T[3], 4)
    pts, tris = b.triangula([[(0, 12.6), A[0]] + A[2:][::-1] + [A[1], (W, 12.6), (W, 25.1), (0, 25.1)]])
    b.col_tris(B, [fr.p(*q) for q in pts], tris, 'plaster')
    zoc = sv(5.3) + 1.02 + 0.05
    _derrame(B, 'alb_cal', fr, paso_, 0.30, ATRAS, celda, zoc=(zoc, GRIS), saltar=(0,))
    for i, o in enumerate(ven):
        z.derrame(B, 'alb_cal', fr, o, 0.26, ATRAS, celda)
        z.carpinteria(B, fr, o, 0.26, (0.02, 0.10, 0.045, 1), (1.0, 1.0, 0.86)[i], (0.50, 0.52, 0.36, 1), r, celda, 2)
        z.caja(B, 'paint', fr, o.u0 - 0.05, o.u1 + 0.05, o.v0 - 0.035, o.v0, -0.26, 0.04, (0.55, 0.53, 0.48, 1), 'frltb', celda=celda)
        B.wear.append(dict(t='drip', p=fr.p(o.uc, o.v0 - 0.04, 0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), w=o.w + 0.2, L=1.4, k=0.6, s=r.randrange(1 << 20)))
    _imposta(B, fr, W, ATRAS, celda)
    _galeria(B, fr, W, NICHOS_T, 0.255, ATRAS, (0.42, 0.40, 0.34, 1), r, celda, [1.0, 1.0, 1.0, 0.9, 1.0, 1.0, 1.0, 0.92, 1.0, 1.0], puertas=(4, 9))
    _cornisa(B, fr, W, ATRAS, celda)
    _oxido(B, fr, W, r, celda, 0.9)
    yaw = math.atan2(fr.W[0], fr.W[2])
    for u, v in ((8.02, 20.32), (8.06, 19.57), (8.12, 18.83), (9.93, 23.52)):                                    # tres aparatos en columna y otro arriba
        B.kitprop('ac_unit_01', fr.p(u, v, 0.02), yaw)
    U, N = (fr.U[0], fr.U[2]), (fr.W[0], fr.W[2])
    for u, v, w, L, k in ((7.7, 20.2, 0.5, 2.6, 0.95), (8.3, 18.6, 1.0, 2.4, 0.8), (9.0, Y_IMP, 0.7, 1.2, 0.6), (0.5, Y_IMP, 0.7, 1.5, 0.6), (4.0, Y_IMP, 1.2, 0.9, 0.4)):
        B.wear.append(dict(t='drip', p=fr.p(u, v, 0), U=U, W=N, w=w, L=L, k=k, s=r.randrange(1 << 20)))
    for n, u, v, a, h, k in (('churrete_gargola', 7.62, 19.35, 0.30, 1.05, 0.55), ('humedad_a', 8.35, 18.0, 0.62, 0.45, 0.45), ('desconchon_bajo', 7.45, sv(7.4) + 0.42, 0.33, 0.40, 0.95),
                             ('remiendo_a', 8.85, 16.2, 0.55, 0.65, 0.45), ('grieta_a', 7.35, 18.05, 0.42, 0.42, 0.8)):
        pp.calca(B, n, [fr.p(u - a, v - h, 0.004), fr.p(u + a, v - h, 0.004), fr.p(u + a, v + h, 0.004), fr.p(u - a, v + h, 0.004)], fr.W, (0.95, 0.92, 0.86, k), celda)
    # cables a media altura, caja y bajante en el rincón con la casa de al lado
    _tubo_paredes(B, fr, [(0.0, 17.16), (1.2, 17.08), (2.6, 17.12), (3.75, 17.07)], 0.018, celda)
    _tubo_paredes(B, fr, [(0.0, 17.12), (1.4, 17.03), (2.7, 17.06), (3.80, 17.03), (3.84, 16.2)], 0.010, celda)
    _tubo_paredes(B, fr, [(3.52, 17.1), (3.53, 19.0), (3.52, 21.0), (3.53, 23.4)], 0.007, celda, (0.6, 0.58, 0.54, 1), 3, 0.01)
    z.caja(B, 'plastic', fr, 3.45, 3.62, 17.42, 17.68, 0, 0.09, (0.60, 0.59, 0.56, 1), 'frltb', celda=celda)
    z.bajante(B, fr, W - 0.12, sv(W) + 0.03, 24.9, (0.66, 0.65, 0.61, 1), celda)
    b.desgaste(B, fr.sub(0, sv(8)), W, 'ayuntamiento trasera')
    # la esquina que dobla hacia la casa del este
    f3, W3 = b.marco(TE, E2, 0.0)
    b.muro(B, 'alb_cal', f3, W3, 13.0, 25.12, (), ATRAS, celda=celda)
    return fr, W


# ------------------------------------------------------------------------------------------------ tejado y hastiales
def tejado(B, ctx, celda):
    r = b.azar('ayuntamiento', 'tejado')
    F, WF = b.marco(FE, FO, 0.0)
    T, WT = b.marco(TO, TE, 0.0)
    k = 0.30
    planos = []
    for fr in (F, T):
        n = np.array((fr.W[0], fr.W[2]))
        d = n @ np.array((fr.O[0], fr.O[2]))
        planos.append((-k * n[0], -k * n[1], Y_ALERO + k * d))
    en = lambda i, p: planos[i][0] * p[0] + planos[i][1] * p[1] + planos[i][2]  # noqa: E731
    alto = lambda p: min(en(0, p), en(1, p))  # noqa: E731
    planta = [FO, TO, TE, E2, E1, FE]
    if b.area(planta) < 0:
        planta = planta[::-1]
    esc = math.sqrt(1 + k * k)
    for i, (fr, W) in enumerate(((F, WF), (T, WT))):
        pol = ct._corta(planta, lambda p: en(i, p) - en(1 - i, p))  # noqa: B023
        U, N2 = np.array((fr.U[0], fr.U[2])), np.array((fr.W[0], fr.W[2]))
        O = np.array((fr.O[0], fr.O[2]))
        nt = int(W / z.T_TEJA)
        o = (W - nt * z.T_TEJA) / 2
        uv = lambda q: ((np.array(q) - O) @ U - o, -((np.array(q) - O) @ N2) * esc)  # noqa: B023,E731
        pts, tris = b.triangula([pol])
        P = [(x, en(i, (x, w)), w) for x, w in pts]
        b.malla(B, 'alb_teja', P, [t[::-1] for t in tris], [tuple(map(float, uv(p))) for p in pts], TEJA, 'lm', celda=celda)
        b.col_tris(B, P, [t[::-1] for t in tris], 'tile')
        # alero: el faldón sigue hasta la boca y ahí las tejas de bulto
        al = math.atan(k)
        D = np.array((fr.W[0] * math.cos(al), -math.sin(al), fr.W[2] * math.cos(al)))
        N = np.array((fr.W[0] * math.sin(al), math.cos(al), fr.W[2] * math.sin(al)))
        A, C, U3 = np.array(fr.p(0, Y_ALERO)), np.array(fr.p(W, Y_ALERO)), np.array(fr.U)
        vu = 0.36
        q = [A + D * (vu - 0.03), C + D * (vu - 0.03), C, A]
        z.quads(B, 'alb_teja', [q], [[(-o, -vu + 0.03), (W - o, -vu + 0.03), (W - o, 0), (-o, 0)]], N, TEJA, 'vc', celda=celda)
        z.quads(B, 'alb_teja', [[p - N * 0.012 for p in q]], None, -N, (0.5, 0.36, 0.28, 1), 'vc', celda=celda)
        z.hilera(B, A + U3 * o + D * vu, fr.U, D, N, nt, 0.46, r, celda, False, 4, tinte=TEJA)
    # cumbrera: donde se cruzan los dos faldones
    g = np.array((planos[0][0] - planos[1][0], planos[0][1] - planos[1][1]))
    kk = planos[0][2] - planos[1][2]
    cor = []
    for a, c in zip(planta, planta[1:] + planta[:1]):
        fa, fc = np.dot(g, a) + kk, np.dot(g, c) + kk
        if fa * fc < 0:
            t = fa / (fa - fc)
            cor.append((a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t))
    cor.sort()
    (A, C) = cor[0], cor[-1]
    z.media_cana(B, (A[0], alto(A) + 0.01, A[1]), (C[0], alto(C) + 0.01, C[1]), (0, 1, 0), r, celda, 0.115, False, TEJA, 3, 0.40)
    # hastiales: lo que asoma sobre las casas vecinas
    H = ct.techos()
    for (a, c), vec in ((((E2, E1)), '2672401WG7227S_part1'), ((E1, FE), '2672406WG7227S_part2'), ((FO, TO), '2672408WG7227S_part1')):
        fr, W = b.marco(a, c, 0.0)
        us = sorted({0.0, W, *(W * i / 16 for i in range(17))})
        p = [fr.p(u, 0, 0) for u in us]
        top = [(u, alto((q[0], q[2]))) for u, q in zip(us, p)]
        # la cumbrera cae dentro de un tramo: se añade su punto
        for q in cor:
            u = (q[0] - fr.O[0]) * fr.U[0] + (q[1] - fr.O[2]) * fr.U[2]
            w = (q[0] - fr.O[0]) * fr.W[0] + (q[1] - fr.O[2]) * fr.W[2]
            if 0.02 < u < W - 0.02 and abs(w) < 0.05:
                top.append((u, alto(q)))
        top.sort()
        top = [t for i, t in enumerate(top) if i in (0, len(top) - 1) or abs(t[1] - (top[i - 1][1] + (top[i + 1][1] - top[i - 1][1]) * (t[0] - top[i - 1][0]) / max(1e-6, top[i + 1][0] - top[i - 1][0]))) > 1e-3]
        v = H.get(vec)
        bajo = float(min(v.h(np.array([q[0] for q in p]), np.array([q[2] for q in p])).min(), 24.0)) - 1.6 if v is not None else 14.0
        b.muro(B, 'alb_cal', fr, W, bajo, [(u, y - 0.012) for u, y in top], (), (0.88, 0.87, 0.84, 1), celda=celda)
        for (u0, y0), (u1, y1) in zip(top, top[1:]):
            z.media_cana(B, fr.p(u0, y0 + 0.012, -0.03), fr.p(u1, y1 + 0.012, -0.03), (0, 1, 0), r, celda, 0.10, False, TEJA, 3, 0.40)
        for _ in range(3):
            u = r.uniform(0.4, W - 0.4)
            B.wear.append(dict(t='drip', p=fr.p(u, float(np.interp(u, *zip(*top))) - 0.05, 0), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), w=r.uniform(0.3, 1.1), L=r.uniform(0.6, 2.0), k=0.5, s=r.randrange(1 << 20)))


def construye(B, ctx):
    celda = geo.cell_of(-35.6, 71.9)
    n = B.tri_count
    frente(B, ctx, celda)
    n1 = B.tri_count
    paso(B, ctx, celda)
    n2 = B.tri_count
    trasera(B, ctx, celda)
    n3 = B.tri_count
    tejado(B, ctx, celda)
    print(f'[plaza] ayuntamiento: frente {n1 - n}, paso {n2 - n1}, trasera {n3 - n2}, tejado {B.tri_count - n3} triángulos')
