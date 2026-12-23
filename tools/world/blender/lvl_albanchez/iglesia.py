"""Iglesia de la Encarnación, por fuera: fachada y torre, nave, crucero con linterna, brazo norte, cabecera, sacristía y el
jardincillo del rincón de la torre.

Medidas de las fotos 001, 002, 004, 005, 049, 050 y 065 con las cámaras afinadas de `_gen/albanchez_relevo/camaras/iglesia.json`
(error de 1-2 píxeles); la planta es la del Catastro. h = metros sobre el pie de la esquina NO (cota 15,49); s = metros desde esa
esquina a lo largo de la fachada. Lo que no se ve en ninguna foto (cabecera este y sacristía) sigue la misma fábrica.
"""
import math

import numpy as np

import signs_albanchez as rotulos
from lvl import geo

from . import base as b
from . import casas_piezas as z
from . import iglesia_jardin as j
from . import iglesia_piezas as p
from .iglesia_piezas import A, H, HIL, P, P3, Faldon, Muro, rect

RESERVA = {'2672501WG7227S_part1', '2672501WG7227S_part2'}

# vértices del Catastro
TE, IG, IE, AN, EC, E2 = (-45.53, 103.98), (-40.80, 93.38), (-32.23, 96.81), (-31.93, 95.59), (-17.48, 102.34), (-17.48, 103.45)
E3, E4, E5, E6 = (-13.81, 104.93), (-15.42, 108.84), (-14.37, 109.31), (-14.85, 112.47)
S0, S1, S2, S4, S5 = (-15.70, 114.45), (-16.99, 117.47), (-28.11, 112.85), (-35.07, 109.32), (-42.18, 105.70)
# el rincón de la cabecera es más hondo que en el Catastro (fotos 003 y 065: hornacina de 1 m más un machón de ladrillo de 0,9)
RQ, RE = (-17.48, 104.33), (-14.122, 105.688)
ZONAS_SUELO = [dict(id='rincon_cabecera', anillo=[E2, E3, RE, RQ])]

_l = math.dist(IG, TE)
T0 = (IG[0] + (TE[0] - IG[0]) * 7.9 / _l, IG[1] + (TE[1] - IG[1]) * 7.9 / _l)        # esquina NO de la torre
T1, T2 = TE, S5
T3 = (T0[0] + S5[0] - TE[0], T0[1] + S5[1] - TE[1])

UMBRAL = A(0.17)                                            # medido 0,30 sobre la calle real, que ahí va 0,15 más alta que el MDT
GRIS = (0.36, 0.36, 0.34, 1.0)                               # canalones y bajantes de chapa
MARMOL = (0.40, 0.39, 0.365, 1.0)
NOGAL = (0.25, 0.195, 0.165, 1.0)                              # tinte de alb_madera
CHAPA = (0.040, 0.021, 0.014, 1.0)
FORJA = (0.028, 0.029, 0.032, 1.0)


def _vn(u):
    """v del muro norte (anexo y brazo) según el Catastro."""
    (u0, v0), (u1, v1) = p.loc(*AN), p.loc(*EC)
    return v0 + (v1 - v0) * (u - u0) / (u1 - u0)


BO, BE = P(15.3, _vn(15.3)), EC                              # brazo norte: esquinas O y E


def suelo_en(ctx, M, w=0.02, n=None):
    """Perfil del suelo a lo largo de un muro: [(u, y)]."""
    n = n or max(2, int(M.W / 0.9))
    q = [M.p(M.W * i / n, 0, w) for i in range(n + 1)]
    return [(M.W * i / n, float(ctx.suelo(k[0], k[2]))) for i, k in enumerate(q)]


def bajo(s, d=b.ENTERRADO):
    return [(u, y - d) for u, y in s]


def ladrillo(q, y, *pares, tinte=p.LAD):
    """Perfil de hiladas voladas: pares (vuelo, hiladas)."""
    out = [(0.0, y, 'alb_ladrillo', tinte)]
    for w, n in pares:
        out += [(w, y, 'alb_ladrillo', tinte), (w, y + HIL * n, 'alb_ladrillo', tinte)]
        y += HIL * n
    return out + [(q, y + 0.015, 'alb_ladrillo', tinte)]


def alero_brazo(y):
    """Cornisa del brazo y la cabecera (foto 065): dos hiladas, rasillón en gola y otra hilada bajo la teja."""
    L, R = ('alb_ladrillo', p.LAD), ('alb_ladrillo', p.LAD_R)
    return [(0.0, y, *L), (0.035, y, *L), (0.035, y + .07, *L), (0.075, y + .07, *L), (0.075, y + .14, *L), (0.10, y + .14, *R), (0.13, y + .17, *R), (0.27, y + .255, *R),
            (0.27, y + .28, *L), (0.31, y + .28, *L), (0.31, y + .35, *L), (-0.05, y + .43, *L)]


def dientes(lado, y0, y1, corto, largo, paso, rnd, W=0.0):
    """Borde en adaraja de una esquina de ladrillo: polígono pegado al extremo u = 0 (lado 1) o u = W (lado −1)."""
    q, y, k = [], y0, rnd.randrange(2)
    while y < y1 - 1e-6:
        e = min(y1, y + HIL * round(paso * rnd.uniform(0.85, 1.15) / HIL))
        if y1 - e < 0.3:
            e = y1
        w = (largo if k % 2 else corto) + rnd.uniform(-0.05, 0.05)
        q += [(w, y), (w, e)]
        y, k = e, k + 1
    q = [(0.0, y0)] + q + [(0.0, y1)]
    return q if lado > 0 else [(W - u, y) for u, y in q][::-1]


# ------------------------------------------------------------------------------------------------ fachada
def fachada(B, ctx):
    M = Muro(B, T0, IG)
    r = b.azar('iglesia fachada')
    su = suelo_en(ctx, M)
    R = lambda s0, s1, h0, h1: rect(s0, s1, H(h0), H(h1))  # noqa: E731
    Q = lambda *k: [(s, H(h)) for s, h in k]  # noqa: E731
    puerta = [(3.40, su[0][1] - 0.5), (5.55, su[0][1] - 0.5), (5.55, A(3.50)), (3.40, A(3.50))]
    arco = [(4.45 + 2.61 * math.cos(t), A(3.60 + 2.61 * math.sin(t))) for t in np.linspace(math.radians(165.6), math.radians(123.8), 12)]
    izq = Q((1.15, 1.47), (3.40, 1.47)) + [(3.40, A(3.50)), (3.32, A(3.50)), (3.18, A(4.05)), (1.95, A(4.05))] + arco + Q(
        (3.0, 5.72), (1.02, 5.72), (1.02, 5.23), (1.23, 5.23), (1.23, 4.52), (0.93, 4.52), (0.93, 3.63), (1.18, 3.63), (1.18, 2.80), (0.97, 2.80), (0.97, 1.65), (1.15, 1.65))
    der = [(5.55, H(1.47)), (7.62, H(1.47))] + Q((7.62, 1.85), (7.75, 1.85), (7.75, 2.93), (7.60, 2.93), (7.60, 3.72), (7.84, 3.72), (7.84, 4.65), (7.68, 4.65),
                                                 (7.68, 5.45), (7.86, 5.45), (7.86, 5.72), (5.90, 5.72)) + [(8.9 - u, y) for u, y in arco[::-1]] + [
        (6.95, A(4.05)), (5.72, A(4.05)), (5.58, A(3.50)), (5.55, A(3.50))]
    vent = R(3.77, 4.85, 7.11, 8.62)
    M.hueco(puerta)
    M.pano(izq)
    M.pano(der)
    M.pano(R(1.02, 7.71, 5.79, 6.70))
    M.pano(Q((1.25, 6.90), (7.75, 6.90), (7.75, 7.77), (4.85, 7.77), (4.85, 7.11), (3.77, 7.11), (3.77, 7.73), (1.25, 7.73)))
    M.pano(R(1.05, 3.02, 7.90, 8.80))
    M.pano(R(5.55, 7.61, 7.97, 8.88))
    M.pano(Q((1.12, 9.03), (3.36, 9.03), (3.36, 9.15), (5.19, 9.15), (5.19, 9.10), (7.75, 9.10), (7.75, 9.92), (1.12, 9.92)))
    M.hueco(vent)
    # dinteles de dovelas
    M.rejunta([(3.72, H(8.62)), (4.90, H(8.62)), (5.16, H(9.10)), (3.40, H(9.10))])
    M.abanico(4.31, H(8.62), H(9.10), 0.585, 0.87, 21, 'ventana')
    M.rejunta([(3.33, A(3.50)), (5.57, A(3.50)), (5.70, A(4.05)), (5.02, A(4.05)), (5.02, A(4.24)), (3.93, A(4.24)), (3.93, A(4.05)), (3.20, A(4.05))])
    M.abanico(4.455, A(3.50), A(4.05), 1.11, 1.25, 33, 'puerta', p.var(p.LAD, .98), techo=lambda u: A(4.22) if abs(u - 4.475) < 0.52 else A(4.05))
    M.cierra(bajo(su), A(10.02))
    # zócalo enlucido, tres centímetros por delante, con su hilada de remate
    f2 = M.fr.sub(0.0, 0.0, 0.03)
    f2.u0 = M.fr.u0
    for u0, u1 in ((-0.03, 3.40), (5.55, 7.9)):
        b.muro(B, 'alb_cal', f2, M.W, bajo(su), H(1.40), (), p.ZOCALO, 'lm', None, (u0, u1), M.C)
    # portada: pilastrillas con capitel de hiladas voladas
    for i, (s0, s1) in enumerate(((2.06, 2.33), (2.77, 3.04), (5.95, 6.22), (6.67, 6.94))):
        M.hiladas(s0, s1, H(1.47), H(3.36), 0.085, ('pil', i), p.LAD_P, mortero=p.MORTERO_P)
        for k, (v, d) in enumerate(((0.105, 0.02), (0.135, 0.05), (0.110, 0.025))):
            M.caja(s0 - d, s1 + d, H(3.36) + HIL * k + .004, H(3.36) + HIL * (k + 1) - .004, 0.0, v, 'alb_ladrillo', p.var(p.LAD_P, r.uniform(.9, 1.0)))
        M.hiladas(s0, s1, H(3.36) + 3 * HIL, H(4.03), 0.085, ('pil2', i), p.LAD_P, mortero=p.MORTERO_P)
    # cornisa quebrada: cinco hiladas, cada una más salida; en el centro sube 17 cm
    for k in range(5):
        w, e, t = 0.045 + 0.024 * k, 0.052, 0.052 * k
        y, sx, co = A(4.02) + t, 0.064 * k, p.var(p.LAD_P, r.uniform(.86, 1.02))
        a0, a1, c0, c1 = 1.93 - 0.7 * w, 7.02 + 0.7 * w, 3.97 - sx, 4.98 + sx
        M.caja(a0, c0, y, y + e, 0, w, color=co, caras='ftbl')
        M.caja(c1, a1, y, y + e, 0, w, color=co, caras='ftbr')
        M.caja(c0 - .064, c0, y + e, y + .17 + e, 0, w, color=co, caras='flr')
        M.caja(c1, c1 + .064, y + e, y + .17 + e, 0, w, color=co, caras='flr')
        M.caja(c0, c1, y + .17, y + .17 + e, 0, w, color=co, caras='ftb')
    M.caja(1.9, 7.05, A(4.28), A(4.285), 0, 0.03, 'alb_cal', p.MORTERO, 't')
    _porton(B, ctx, M, su)
    _ventana_alta(B, M, vent)
    # tres focos pequeños apoyados en el zócalo
    for i in range(3):
        M.caja(1.56 + .215 * i, 1.755 + .215 * i, A(1.155), A(1.375), 0.03, 0.135, 'plastic', (0.02, 0.02, 0.022, 1), 'frltb')
        M.caja(1.575 + .215 * i, 1.74 + .215 * i, A(1.175), A(1.355), 0.135, 0.138, 'plastic', (0.055, 0.058, 0.062, 1), 'f')
    # suciedad con causa: agua que escurre del alero, rincones y pie
    M.calca_corrida(('churrete_alero_a', 'churrete_alero_b'), 0.1, 7.8, A(8.98), A(9.98), 2.7, (.75, .70, .62, .5), 0.016, 1)
    M.calca_corrida(('humedad_a', 'humedad_b'), 0.0, 3.36, lambda u: _en(su, u) - .02, lambda u: _en(su, u) + .75, 2.3, (.80, .76, .70, .75), 0.034, 2)
    M.calca_corrida(('humedad_a', 'humedad_b'), 5.6, 7.9, lambda u: _en(su, u) - .02, lambda u: _en(su, u) + .7, 2.3, (.80, .76, .70, .75), 0.034, 3)
    M.calca('alfeizar_a', 3.72, 4.9, A(6.30), A(7.10), (.8, .75, .68, .7), .003)
    M.calca('grieta_a', 6.4, 7.3, A(5.0), A(5.65), (.8, .78, .74, .5), -.0155)
    B.wear.append(dict(t='splash', p0=M.p(0, su[0][1]), U=(M.fr.U[0], M.fr.U[2]), W=M.n, len=M.W, h=(0.12, 0.4), k=0.75, s=71))
    B.wear.append(dict(t='foot', p0=M.p(0, su[0][1]), U=(M.fr.U[0], M.fr.U[2]), W=M.n, len=M.W, d=0.45, k=0.6, s=72))
    # choque: paño, derrames de la puerta y umbral
    y0, y1 = min(y for _, y in su) - 0.3, A(10.4)
    C = lambda u, w=0.0: M.p(u, 0, w)[::2]  # noqa: E731
    p.colision(B, C(7.9), C(5.55), y0, y1)
    p.colision(B, C(3.40), C(0.0), y0, y1)
    p.colision(B, C(5.55), C(5.47, -.52), y0, A(3.5), 'plaster')
    p.colision(B, C(3.48, -.52), C(3.40), y0, A(3.5), 'plaster')
    p.colision(B, C(5.47, -.52), C(3.48, -.52), y0, A(3.5), 'wood')
    p.colision(B, C(5.55), C(3.40), A(3.5), y1)
    q = [M.p(3.38, UMBRAL, .10), M.p(5.57, UMBRAL, .10), M.p(5.57, UMBRAL, -.55), M.p(3.38, UMBRAL, -.55), M.p(3.38, y0, .10), M.p(5.57, y0, .10)]
    b.col_tris(B, q, [(0, 1, 2), (0, 2, 3), (4, 5, 1), (4, 1, 0)], 'tile')


def _en(s, u):
    return float(np.interp(u, *zip(*s)))


def _porton(B, ctx, M, su):
    """Puerta de dos hojas claveteada (fotos 064 y L2-001), con postigo en la derecha, derrames enlucidos y umbral de mármol."""
    W, U = np.array(M.fr.W), np.array(M.fr.U)
    f, r = -0.50, b.azar('porton')
    yb, yt = UMBRAL, A(3.50)
    a, c, a2, c2 = 3.40, 5.55, 3.48, 5.47
    z.quads(B, 'alb_cal', [[M.p(a, yb - .3, .03), M.p(a2, yb - .3, f), M.p(a2, H(1.4), f), M.p(a, H(1.4), .03)], [M.p(a, H(1.4), 0), M.p(a2, H(1.4), f), M.p(a2, yt - .04, f), M.p(a, yt, 0)],
                           [M.p(c, yb - .3, .03), M.p(c2, yb - .3, f), M.p(c2, H(1.4), f), M.p(c, H(1.4), .03)], [M.p(c, H(1.4), 0), M.p(c2, H(1.4), f), M.p(c2, yt - .04, f), M.p(c, yt, 0)]],
            [[(0, 0), (.5, 0), (.5, 1.4), (0, 1.4)], [(0, 1.4), (.5, 1.4), (.5, 3.5), (0, 3.5)]] * 2, [U, U, -U, -U], [p.ZOCALO, p.PANO, p.ZOCALO, p.PANO], 'vc', celda=M.C)
    z.quads(B, 'alb_cal', [[M.p(a, yt, 0), M.p(c, yt, 0), M.p(c2, yt - .04, f), M.p(a2, yt - .04, f)]], None, (0, -1, 0), p.PANO, 'vc', celda=M.C)
    M.caja(a - .03, c + .03, yb - .5, yb, f - .1, 0.11, 'paint', MARMOL, 'ft')
    for u, k in ((a - .03, 'l'), (c + .03, 'r')):               # cantos: solo lo que asoma del muro (si no, su trozo del mapa de luz sale negro)
        M.caja(u, u, yb - .20, yb, .036, 0.11, 'paint', MARMOL, k)
    M.caja(a - .03, c + .03, yb - .004, yb + .0005, .098, .112, 'paint', p.var(MARMOL, .72), 'ft')
    # cerco y hojas
    for u0, u1 in ((a2 - .02, a2 + .07), (c2 - .07, c2 + .02)):
        M.caja(u0, u1, yb, yt, f - .05, f + .035, 'alb_madera', p.var(NOGAL, .7), 'frl')
    M.caja(a2, c2, A(3.40), yt, f - .05, f + .035, 'alb_madera', p.var(NOGAL, .7), 'fb')
    m = (a2 + c2) / 2
    y1 = A(3.40)
    Q, N, K = [], [], []

    def clavo(u, y, d, w, giro=0.0):
        """Chapa recortada en rombo con su clavo y cuatro tachuelas."""
        d *= r.uniform(.92, 1.06)
        g = giro + r.uniform(-.12, .12)
        e = [(u + d * math.cos(g + k * math.pi / 2), y + d * math.sin(g + k * math.pi / 2)) for k in range(4)]
        col = p.var(FORJA, r.uniform(.8, 1.5))
        for k in range(4):                                      # chapa: canto y cara
            q0, q1 = e[k], e[(k + 1) % 4]
            Q.append([M.p(*q0, w), M.p(*q1, w), M.p(*q1, w + .005), M.p(*q0, w + .005)]); K.append(col)
            N.append(U * ((q0[0] + q1[0]) / 2 - u) + np.array((0, (q0[1] + q1[1]) / 2 - y, 0)))
        Q.append([M.p(*k, w + .005) for k in e]); N.append(W); K.append(col)
        for (cu, cy), q, h in [((u, y), .017, .018)] + [((u + (x[0] - u) * .55, y + (x[1] - y) * .55), .008, .007) for x in e]:
            for k in range(2):                                  # cabeza: pirámide de cuatro caras en dos cuadros
                s = 1 if k else -1
                Q.append([M.p(cu - q, cy, w + .005), M.p(cu, cy - s * -q, w + .005), M.p(cu + q, cy, w + .005), M.p(cu, cy, w + .005 + h)]); N.append(W + np.array((0, s * .8, 0))); K.append(p.var(col, 1.25))

    for h, (u0, u1) in enumerate(((a2 + .07, m), (m, c2 - .07))):
        L, w = u1 - u0, f + .012 - .004 * h
        n = 5
        x = [u0 + L * i / n + (r.uniform(-.02, .02) if 0 < i < n else 0) for i in range(n + 1)]
        for i in range(n):                                      # tablones con la junta abierta
            M.caja(x[i] + .002, x[i + 1] - .002, yb + .012, y1 - .004, w - .05, w + r.uniform(-.003, .003), 'alb_madera', p.var(NOGAL, r.uniform(.85, 1.1)), 'frl')
        M.caja(u0, u1, yb + .01, y1, w - .055, w - .04, 'paint', (0.008, 0.006, 0.005, 1), 'f')
        M.caja(u0 + .004, u1 - .004, yb + .012, yb + .44, w, w + .006, 'paint', CHAPA, 'ft')
        for i in range(9):
            for yy in (yb + .035, yb + .42):
                M.caja(u0 + .03 + (L - .06) * i / 8 - .004, u0 + .03 + (L - .06) * i / 8 + .004, yy - .004, yy + .004, w + .006, w + .009, 'paint', p.var(CHAPA, 1.5), 'f')
        nc, nf = 8, 17
        cu = [u0 + .062 + (L - .124) * i / (nc - 1) for i in range(nc)]
        cy = [yb + .53 + (y1 - yb - .53 - .10) * j / (nf - 1) for j in range(nf)]
        post = (cu[1] - .055, cu[-2] + .055, cy[9] + .075)      # hueco del postigo
        for j, y in enumerate(cy):
            for i, u in enumerate(cu):
                llena = j in (0, 4, 7, 10, 13, 16)
                if llena or i in (0, nc - 1) or (h == 1 and j < 10 and i in (1, nc - 2)):
                    clavo(u, y, .046, w, math.pi / 4 if (h == 1 and j == 9) else 0.0)
        if h == 1:                                              # postigo: rendija y cerradura
            o = (0.006, 0.005, 0.004, 1)
            q0, q1, q2 = post
            cur = [(q0, yb + .01), (q0, q2 - .10), (q0 + .03, q2 - .03), (q0 + .10, q2), (q1 - .10, q2), (q1 - .03, q2 - .03), (q1, q2 - .10), (q1, yb + .01)]
            z.cinta_plana(B, M.fr, cur[1:7], .009, w + .0065, o, M.C)
            for u in (q0, q1):
                z._barra(B, M.fr, u, yb + .01, u, q2 - .10, w + .0068, .009, o, M.C)
            clavo(cu[2], (cy[5] + cy[6]) / 2 + .01, .062, w)
            M.caja(cu[2] - .006, cu[2] + .006, (cy[5] + cy[6]) / 2 - .02, (cy[5] + cy[6]) / 2 + .025, w + .023, w + .025, 'paint', o, 'f')
        else:
            z.tubo(B, 'iron', [M.p(u1 - .16, cy[6] + .02, w + .02), M.p(u1 - .16, cy[6] - .03, w + .045), M.p(u1 - .13, cy[6] - .10, w + .05), M.p(u1 - .19, cy[6] - .10, w + .05), M.p(u1 - .16, cy[6] - .03, w + .045)], .008, 5, celda=M.C)
    M.caja(m - .035, m + .035, yb + .012, y1, f + .008, f + .028, 'alb_madera', p.var(NOGAL, .8), 'frl')
    z.quads(B, 'iron', Q, None, N, np.array(K), 'vc', celda=M.C)


def _derrame(B, M, h, d, fondo, tinte=p.PANO, w0=0.0, mat='alb_cal'):
    """Derrames abocinados de un hueco rectangular: h (u0, u1, y0, y1) por fuera, d lo mismo en el fondo; w0, el plano del paño que lo rodea."""
    (a, c, y0, y1), (a2, c2, z0, z1) = h, d
    U, V = np.array(M.fr.U), np.array((0, 1.0, 0))
    f = -fondo
    z.quads(B, mat, [[M.p(a, y0, w0), M.p(a2, z0, f), M.p(a2, z1, f), M.p(a, y1, w0)], [M.p(c, y0, w0), M.p(c2, z0, f), M.p(c2, z1, f), M.p(c, y1, w0)],
                     [M.p(a, y1, w0), M.p(c, y1, w0), M.p(c2, z1, f), M.p(a2, z1, f)], [M.p(a, y0, w0), M.p(c, y0, w0), M.p(c2, z0, f), M.p(a2, z0, f)]],
            [[(0, y0), (fondo, z0), (fondo, z1), (0, y1)]] * 2 + [[(a, 0), (c, 0), (c2, fondo), (a2, fondo)]] * 2, [U, -U, -V, V], tinte, 'vc', celda=M.C)


def _ventana_alta(B, M, vent):
    y0, y1 = vent[0][1], vent[2][1]
    a, c, a2, c2, f = 3.77, 4.85, 3.85, 4.77, -.40
    _derrame(B, M, (a, c, y0, y1), (a2, c2, y0 + .05, y1 - .02), .40)
    y0, y1 = y0 + .05, y1 - .02
    bl = (0.62, 0.61, 0.57, 1)
    for u0, u1 in ((a2, a2 + .06), (c2 - .06, c2), (4.27, 4.35)):
        M.caja(u0, u1, y0, y1, f - .03, f + .03, 'paint', bl, 'frl')
    for v0, v1 in ((y0, y0 + .07), (y1 - .06, y1), ((y0 + y1) / 2 + .22, (y0 + y1) / 2 + .26)):
        M.caja(a2, c2, v0, v1, f - .03, f + .028, 'paint', bl, 'ftb')
    z.quads(B, 'glass', [[M.p(a2, y0, f), M.p(c2, y0, f), M.p(c2, y1, f), M.p(a2, y1, f)]], [[(0, 0), (1, 0), (1, 1.6), (0, 1.6)]], M.fr.W, (1, 1, 1, .55), 'nb', celda=M.C)
    for i in range(6):                                          # reja de cuadros, metida en el hueco
        u = 3.80 + (4.82 - 3.80) * i / 5
        z._barra(B, M.fr, u, y0 - .05, u, y1 + .02, -.20, .014, FORJA, M.C)
    for i in range(9):
        y = y0 + .02 + (y1 - y0 - .04) * i / 8
        z._barra(B, M.fr, 3.77, y, 4.85, y, -.193, .014, FORJA, M.C)


# ------------------------------------------------------------------------------------------------ torre
def torre(B, ctx):
    an = [T0, T1, T2, T3]                                       # horario visto en el mapa: O (T1→T0), N, E, S
    an = an if b.area(an) > 0 else an[::-1]
    r = b.azar('iglesia torre')
    caras = [('O', T1, T0), ('N', T0, T3), ('E', T3, T2), ('S', T2, T1)]
    i1, i2, i3, hb = H(11.53), H(14.61), H(15.24), H(17.97)

    # cuerpo bajo -----------------------------------------------------------------------
    M = Muro(B, T1, T0)
    S = lambda s0, s1, h0, h1: rect(s0 - 7.9, s1 - 7.9, H(h0), H(h1))  # noqa: E731
    su = suelo_en(ctx, M)
    M.hueco(S(8.87, 11.47, -1.0, 2.80))
    M.pano(S(8.87, 11.47, -1.0, 2.80), 'alb_esquisto', p.PIEDRA_T, 0.012)
    M.pano(S(8.87, 11.40, 3.05, 3.88), huecos=[S(9.73, 10.50, 3.65, 4.53)])
    M.pano(S(8.87, 11.40, 4.03, 4.93), huecos=[S(9.73, 10.50, 3.65, 4.53)])
    M.hueco(S(9.73, 10.50, 3.65, 4.53))
    M.pano(S(8.87, 11.40, 5.10, 5.97))
    oc = p.circulo(10.13 - 7.9, A(6.70), .235, 24)
    M.pano(S(9.40, 11.40, 6.17, 7.12), huecos=[oc], tinte=p.hexa_('#d8c3a6'))
    M.pano(S(8.78, 10.60, 7.36, 8.07))
    M.pano(S(9.20, 11.02, 8.29, 9.16))
    M.mancha(.80, 2.62, H(9.36), H(10.10), 1)
    M.mancha(1.30, 3.05, H(10.24), H(11.30), 2)
    M.cierra(bajo(su), i1)
    M.caja(8.02 - 7.9, 11.56 - 7.9, H(7.12), H(7.12) + 2 * HIL, 0, .05, color=p.LAD_P)
    M.verdugada(8.9 - 7.9, 11.45 - 7.9, H(1.12), r)
    f2 = M.fr.sub(0.0, 0.0, 0.03)
    f2.u0 = M.fr.u0
    b.muro(B, 'alb_cal', f2, M.W, bajo(su), H(1.40), (), p.ZOCALO, 'lm', None, (0.0, 0.97), M.C)
    M.caja(.95, .972, su[0][1] - .1, H(1.40), 0, .03, 'alb_cal', p.ZOCALO, 'r')
    # óculo y ventanuco
    y0, y1 = H(3.65), H(4.53)
    _derrame(B, M, (1.83, 2.60, y0, y1), (1.86, 2.32, y0 + .03, y1 - .05), .42, w0=-.018)
    M.caja(1.86, 2.32, y0, y1, -.50, -.43, 'paint', (0.012, 0.012, 0.014, 1), 'f')
    for i in range(3):
        z._barra(B, M.fr, 1.94 + .15 * i, y0 + .03, 1.94 + .15 * i, y1 - .05, -.30, .016, FORJA, M.C)
    for y in (y0 + .3, y0 + .58):
        z._barra(B, M.fr, 1.86, y, 2.36, y, -.295, .012, FORJA, M.C)
    _tubo_hueco(B, M, 10.13 - 7.9, A(6.70), .235, .45, p.hexa_('#d8c3a6'), w0=-.018)
    for k in (-1, 0, 1):
        M.calca('churrete_bajante', 10.13 - 7.9 + .33 * k - .16, 10.13 - 7.9 + .33 * k + .16, A(6.18), A(7.05 if k else 6.5), (.55, .42, .30, .9), -.014)
    # caras que asoman por encima de la nave y del vecino
    for k, a, c in caras[1:]:
        M = Muro(B, a, c)
        if k == 'N':
            s = lambda s0, s1, h0, h1: rect(M.W - s0, M.W - s1, H(h0), H(h1))  # noqa: E731
            M.mancha(M.W - 2.7, M.W - .95, H(10.85), H(11.3), 'n')
        elif k == 'E':
            M.mancha(1.0, 2.7, H(11.0), H(11.4), 'e')
        M.cierra(A(9.4) if k != 'S' else A(7.9), i1)
    for a, c, d, h0 in ((T1, T0, T3, 1.47), (T2, T1, T0, 9.0)):
        p.esquina(B, a, c, d, H(h0), i1, ('torre baja', h0))
    p.esquina(B, T0, T3, T2, H(9.9), i1, 'torre ne')
    p.esquina(B, T3, T2, T1, H(9.6), i1, 'torre se')
    red = p.LAD_P
    p.moldura(B, an, ladrillo(0.0, i1, (.045, 1), (.080, 1), (.110, 1), tinte=red), True)

    # cuerpo del reloj --------------------------------------------------------------------
    y0 = i1 + 3 * HIL
    for k, a, c in caras:
        M = Muro(B, a, c)
        W = M.W
        s = (lambda s0, s1, h0, h1: rect(s0, s1, H(h0), H(h1))) if k in 'OS' else (lambda s0, s1, h0, h1: rect(W - s0, W - s1, H(h0), H(h1)))  # noqa: E731
        esq = lambda q: M.mancha(q[0][0], q[1][0], q[0][1], q[2][1], k)  # noqa: E731
        if k == 'O':
            esq(s(.82, 1.36, 12.95, 14.50))
            esq(s(2.42, 2.95, 13.72, 14.50))
            esq(s(1.42, 3.10, 11.95, 12.55))
            esq(s(2.45, 3.05, 12.70, 13.30))
        elif k == 'N':
            esq(s(.85, 1.55, 12.40, 14.55))
            esq(s(2.55, 3.05, 13.60, 14.55))
            esq(s(1.55, 2.15, 12.05, 12.80))
            M.pano(s(2.25, 3.05, 12.75, 13.45), fondo=.05)
            M.hueco(s(2.41, 2.49, 14.27, 14.60))
            M.caja(W - 2.41, W - 2.49, H(14.27), H(14.60), -.3, -.02, 'paint', (0.012, 0.012, 0.012, 1), 'f')
        else:
            esq(s(.85, 1.5, 12.2, 14.4))
            esq(s(2.2, 2.95, 12.9, 14.5))
        M.cierra(y0, i2)
        for u in (.42, W - .42):                                # mechinales de los andamios
            y = H(12.4) + HIL * r.randint(0, 5)
            M.caja(u - .035, u + .035, y + .012, y + .075, -.004, .003, 'paint', (0.012, 0.010, 0.009, 1), 'f')
        if k == 'O':
            _reloj(B, M, 9.72 - 7.9, A(13.17))
    p.moldura(B, an, [(0, i2, 'alb_ladrillo', red), (.05, i2, 'alb_ladrillo', red), (.05, i2 + HIL, 'alb_ladrillo', p.LAD), (.085, i2 + HIL, 'alb_ladrillo', p.LAD), (.085, i2 + 2 * HIL, 'alb_ladrillo', p.LAD), (0, i2 + 2 * HIL + .02, 'alb_ladrillo', p.LAD)], True)
    # faja con los dinteles ciegos
    y1 = i2 + 2 * HIL
    for k, a, c in caras:
        M = Muro(B, a, c)
        for j, u in enumerate((1.0, M.W - 1.0)):
            M.rejunta([(u - .32, y1 + .01), (u + .32, y1 + .01), (u + .48, i3 - .01), (u - .48, i3 - .01)])
            M.abanico(u, y1 + .01, i3 - .01, .31, .47, 11, ('faja', k, j))
        M.cierra(y1, i3)
    p.moldura(B, an, [(0, i3, 'alb_ladrillo', red), (.05, i3, 'alb_ladrillo', red), (.05, i3 + HIL, 'alb_ladrillo', red), (.085, i3 + HIL, 'alb_cal', p.GOLA), (.085, i3 + 2 * HIL, 'alb_cal', p.GOLA), (-.17, i3 + 2 * HIL + .045, 'alb_cal', p.GOLA)], True)
    for a, c, d, n in ((T1, T0, T3, 'no'), (T0, T3, T2, 'ne'), (T3, T2, T1, 'se'), (T2, T1, T0, 'so')):
        p.esquina(B, a, c, d, y0, i2, ('reloj', n))
        p.esquina(B, a, c, d, y1, i3, ('faja', n))
    _campanario(B, ctx, an, i3 + 2 * HIL, hb, red)
    for a, c in ((T1, T0), (T0, T3), (T3, T2), (T2, T1)):
        p.colision(B, a, c, min(y for _, y in su) - .3 if (a, c) == (T1, T0) else A(8.0), A(18.6))


def _tubo_hueco(B, M, u, y, R, fondo, tinte, n=24, mat='alb_cal', tapa=(0.015, 0.014, 0.014, 1), w0=0.0):
    """Interior de un hueco redondo y su fondo oscuro."""
    a = np.linspace(0, 2 * math.pi, n + 1)
    e = lambda t, w: M.p(u + R * math.cos(t), y + R * math.sin(t), w)  # noqa: E731
    U = np.array(M.fr.U)
    Q = [[e(t0, w0), e(t1, w0), e(t1, -fondo), e(t0, -fondo)] for t0, t1 in zip(a, a[1:])]
    N = [-(U * math.cos((t0 + t1) / 2) + np.array((0, math.sin((t0 + t1) / 2), 0))) for t0, t1 in zip(a, a[1:])]
    NN = [[-(U * math.cos(t) + np.array((0, math.sin(t), 0))) for t in (t0, t1, t1, t0)] for t0, t1 in zip(a, a[1:])]
    z.quads(B, mat, Q, [[(t0 * R, 0), (t1 * R, 0), (t1 * R, fondo), (t0 * R, fondo)] for t0, t1 in zip(a, a[1:])], N, tinte, 'vc', NN, M.C)
    if tapa:
        q = [e(t, -fondo) for t in a[:-1]]
        b.malla(B, 'paint', q, [tuple(range(n))], [(0, 0)] * n, tapa, 'vc', celda=M.C)


def _reloj(B, M, u, y):
    """Reloj de caja negra, un palmo por delante del muro (fotos 001, 002 y 004)."""
    R, w, n = .56, .235, 40
    a = np.linspace(0, 2 * math.pi, n + 1)
    e = lambda t, q, ww: M.p(u + q * math.cos(t), y + q * math.sin(t), ww)  # noqa: E731
    U, W = np.array(M.fr.U), np.array(M.fr.W)
    ra = lambda t: U * math.cos(t) + np.array((0, math.sin(t), 0))  # noqa: E731
    neg = (0.014, 0.014, 0.016, 1)
    Q, N, NN = [], [], []
    for t0, t1 in zip(a, a[1:]):
        for (q0, w0), (q1, w1), nn in (((R, 0.0), (R, w), None), ((R, w), (R - .018, w + .014), None), ((R - .018, w + .014), (.505, w + .014), W), ((.505, w + .014), (.495, w + .002), None)):
            Q.append([e(t0, q0, w0), e(t1, q0, w0), e(t1, q1, w1), e(t0, q1, w1)])
            k = [ra(t) if nn is None else W for t in (t0, t1, t1, t0)]
            if q0 == .505:
                k = [-v for v in k]
            NN.append(k); N.append(k[0] + k[1])
    z.quads(B, 'paint', Q, None, N, neg, 'vc', NN, M.C)
    P_, T = rotulos.contorno('reloj', n)
    f = 0.500 / max(abs(q[0]) for q in P_)
    b.malla(B, 'alb_rotulos', [M.p(u + q[0] * f, y + q[1] * f, w + .003) for q in P_], [tuple(range(len(P_)))], T, (.70, .70, .68, 1), 'vc', celda=M.C)
    M.caja(u - .02, u + .02, y - R - .25, y - R + .02, 0, .03, 'paint', neg, 'frl')
    for s in (-.28, .28):
        M.calca('oxido_b', u + s - .05, u + s + .05, y - 1.15, y - .50, (.9, .85, .8, .7), .004)


def _campanario(B, ctx, an, y0, y1, red):
    r = b.azar('campanario')
    ex, hu = b.desplaza(an, -.16, True), b.desplaza(an, -.62, True)
    sil, arr, cla = H(15.52), A(17.12), A(17.57)
    n = len(an)
    for i in range(n):
        a, c = ex[i], ex[(i + 1) % n]
        M = Muro(B, a, c)
        k = {T1: 'O', T0: 'N', T3: 'E', T2: 'S'}[an[i]]
        cu = 1.60 if k == 'O' else (M.W - (1.76 - .16)) if k == 'N' else M.W / 2
        m = .45
        arc = b.arco(cu - m, sil, cu + m, arr, cla - arr, 14)
        M.hueco(arc)
        for u in (cu - 1.05, cu + .75):
            if u > .2 and u + .3 < M.W - .1:
                M.mancha(u, u + .36, H(16.05), H(16.75), k, quiebro=.05)
        M.cierra(y0 - .02, y1)
        M.rosca(cu, arr, m + .015, m + .27, 0.0, math.pi, 25, ('campana', k))
        for s in (-1, 1):                                       # impostas del arco
            M.caja(cu + s * (m - .035), cu + s * (m + .20), arr - .13, arr - .005, -.25, .045, color=p.var(p.LAD, .95))
        M.caja(cu - m - .02, cu + m + .02, sil - .055, sil, -.44, .03, 'alb_cal', p.MORTERO, 'ftb')
        # grueso del arco y cara de dentro
        q = arc
        U = np.array(M.fr.U)
        Q, N, T = [], [], []
        for (u0, v0), (u1, v1) in zip(q, q[1:] + q[:1]):
            L = math.hypot(u1 - u0, v1 - v0)
            if L < 1e-4 or v0 < sil + .01 and v1 < sil + .01:
                continue
            Q.append([M.p(u0, v0, 0), M.p(u1, v1, 0), M.p(u1, v1, -.46), M.p(u0, v0, -.46)])
            N.append(U * -(v1 - v0) / L + np.array((0, (u1 - u0) / L, 0)))
            if abs(v1 - v0) > .5:
                T.append([(0, v0), (0, v1), (.46, v1), (.46, v0)])
            else:
                T.append([(v0, 0), (v0 + L, 0), (v0 + L, .46), (v0, .46)])
        z.quads(B, 'alb_ladrillo', Q, T, N, p.var(p.LAD, .9), 'vc', celda=M.C)
        D = Muro(B, hu[(i + 1) % n], hu[i], tinte=p.var(p.LAD, .8))      # por dentro
        o = M.p(cu, 0, 0)
        uu = (o[0] - D.fr.O[0]) * D.fr.U[0] + (o[2] - D.fr.O[2]) * D.fr.U[2]
        D.hueco(b.arco(uu - m, sil, uu + m, arr, cla - arr, 14))
        D.cierra(sil, y1 - .15)
        if k in 'ON':
            _campana(B, M, cu, sil, arr, r, k)
        if k == 'N':
            _bocina(B, M, cu - .12, sil)
        M.calca('mancha_goteo', cu - .5, cu + .5, sil - .5, sil - .05, (.6, .55, .5, .7), .004)
    C = geo.cell_of(*an[0])
    b.malla(B, 'alb_ladrillo', [(x, sil - .01, v) for x, v in hu], [(3, 2, 1, 0)], [(x, v) for x, v in hu], p.var(p.LAD, .7), 'lm', celda=C)
    b.malla(B, 'alb_madera', [(x, y1 - .15, v) for x, v in hu], [(0, 1, 2, 3)], [(x, v) for x, v in hu], (.6, .55, .5, 1), 'vc', celda=C)
    for i in range(n):
        p.esquina(B, ex[i - 1], ex[i], ex[(i + 1) % n], y0, y1, ('camp', i))
    L = p.LAD
    pf = [(0, y1, red), (.04, y1, red), (.04, y1 + .07, L), (.02, y1 + .07, L), (.02, y1 + .35, red), (.06, y1 + .35, red), (.06, y1 + .42, L), (.10, y1 + .42, L), (.10, y1 + .49, L), (.15, y1 + .49, L),
          (.15, y1 + .56, L), (.21, y1 + .56, L), (.21, y1 + .63, p.LAD_R), (.29, y1 + .63, p.LAD_R), (.29, y1 + .70, L), (-.05, y1 + .74, L)]
    p.moldura(B, ex, [(w, y, 'alb_ladrillo', t) for w, y, t in pf], True)
    # tejado de cuatro aguas y remate
    bo = b.desplaza(ex, .42, True)
    ye, c = y1 + .73, tuple(sum(q[i] for q in an) / 4 for i in (0, 1))
    ya = A(20.72)
    for i in range(n):
        q1, q0 = bo[i], bo[(i + 1) % n]                         # izquierda vista desde fuera = extremo c
        d = abs((c[0] - q0[0]) * (q1[1] - q0[1]) - (c[1] - q0[1]) * (q1[0] - q0[0])) / math.dist(q0, q1)
        F = Faldon(q0, q1, ye, (ya - ye) / d)
        F.tejas(B, r, 3, tinte=p.TEJA_C)
        F.agua(B, [q1, q0, c], p.TEJA_C, modo='vc')
        p.lima(B, (bo[i][0], ye + .05, bo[i][1]), (c[0], ya + .06, c[1]), r, .11, p.TEJA_C)
    osc = (0.045, 0.042, 0.043, 1)
    p.torno(B, 'alb_cal', c, [(.30, ya - .22), (.24, ya + .02), (.10, ya + .14), (.045, ya + .16)], 12, p.hexa_('#b9a58c'))
    p.torno(B, 'iron', c, [(.028, ya + .1), (.028, A(22.0))], 8, osc)
    for h, R in ((21.17, .34), (21.65, .33)):
        p.torno(B, 'iron', c, [(.03, A(h - .07)), (.10, A(h - .055)), (R * .8, A(h - .035)), (R, A(h)), (R * .8, A(h + .035)), (.10, A(h + .055)), (.03, A(h + .07))], 20, osc)
    p.torno(B, 'iron', c, [(.02, A(21.98)), (.09, A(22.03)), (.125, A(22.12)), (.09, A(22.22)), (.02, A(22.27))], 14, osc)
    z.tubo(B, 'iron', [(c[0], A(22.2), c[1]), (c[0], A(23.27), c[1])], .013, 5, osc)
    # veleta: gallardete con cola y flecha, girado con el poniente; encima, la cruz
    t = math.radians(24)
    d = np.array((math.cos(t), 0, math.sin(t)))
    o = np.array((c[0], A(22.55), c[1]))
    y_ = np.array((0, 1.0, 0))
    lado = np.array((-d[2], 0, d[0]))
    z.tubo(B, 'iron', [tuple(o - d * .42), tuple(o + d * .34)], .009, 4, osc)
    pl = [o + d * .12 + y_ * .01, o + d * .42 + y_ * .02, o + d * .36 + y_ * .10, o + d * .44 + y_ * .19, o + d * .12 + y_ * .15]
    fl = [o - d * .56, o - d * .40 - y_ * .06, o - d * .40 + y_ * .06]
    for q in (pl, fl):
        for s in (1, -1):
            z_ = [tuple(k + lado * .003 * s) for k in (q if s > 0 else q[::-1])]
            b.malla(B, 'iron', z_, [tuple(range(len(z_)))], [(0, 0)] * len(z_), osc, 'vc')
    y = A(23.02)
    z.tubo(B, 'iron', [(c[0] - .15 * d[0], y, c[1] - .15 * d[2]), (c[0] + .15 * d[0], y, c[1] + .15 * d[2])], .012, 4, osc)
    B.probes.append((c[0], A(16.6), c[1]))


def _campana(B, M, u, sil, arr, r, k):
    """Campana de bronce con su yugo de madera y herrajes, a eje del arco."""
    c = M.p(u, 0, -.24)
    c = (c[0], c[2])
    R, y = (.295, arr - .70) if k == 'O' else (.25, arr - .62)
    br = (0.085, 0.095, 0.075, 1)
    q = [(1.0, 0), (1.01, .05), (.93, .13), (.80, .30), (.70, .55), (.655, .85), (.65, 1.15), (.60, 1.34), (.45, 1.47), (.20, 1.52), (.02, 1.53)]
    p.torno(B, 'iron', c, [(a * R, y + h * R) for a, h in q], 20, br)
    p.torno(B, 'iron', c, [(.95 * R, y + .002), (1.0 * R, y)], 20, p.var(br, .8))
    p.torno(B, 'iron', c, [(.02, y + 1.25 * R), (.5 * R, y + 1.1 * R), (.58 * R, y + .6 * R), (.93 * R, y + .01)][::-1], 16, (0.02, 0.022, 0.02, 1))
    z.tubo(B, 'iron', [(c[0], y + R, c[1]), (c[0], y - .06, c[1])], .017, 5, FORJA)
    for h in (.35, 1.0):
        p.torno(B, 'iron', c, [((.80 if h < .5 else .66) * R, y + (h - .03) * R), ((.83 if h < .5 else .69) * R, y + h * R), ((.79 if h < .5 else .65) * R, y + (h + .03) * R)], 20, p.var(br, 1.3))
    ma = (.27, .215, .14, 1)                                     # yugo de chapa pintada de crema, con óxido
    yy = y + 1.5 * R
    f = M.fr.sub(u, yy, -.24)
    for s0, s1, h0, h1, t in ((-.36, .36, 0, .12, .075), (-.21, .21, .12, .25, .07), (-.13, .13, .25, .36, .06)):
        z.caja(B, 'paint', f, s0, s1, h0, h1, -t, t, ma, 'frltbk', celda=M.C)
    for s in (-.17, .17):
        z.caja(B, 'iron', f, s - .018, s + .018, -.05, .27, -.082, .082, FORJA, 'frlk', celda=M.C)
    z.tubo(B, 'iron', [f.p(-.47, .05, 0), f.p(.47, .05, 0)], .02, 6, FORJA)


def _bocina(B, M, u, sil):
    """Altavoz de bocina apoyado en el alféizar."""
    n = np.array(M.fr.W)
    o = np.array(M.p(u, sil + .19, -.02))
    d = n * .97 - np.array((0, .2, 0))
    d /= np.linalg.norm(d)
    e1 = np.array(M.fr.U)
    e2 = np.cross(d, e1)
    pf, ns = [(.045, -.30), (.06, -.12), (.10, 0.0), (.17, .12), (.185, .125)], 16
    t = np.linspace(0, 2 * math.pi, ns + 1)
    g = (0.42, 0.42, 0.40, 1)
    for dentro in (0, 1):
        Q, N = [], []
        for (r0, x0), (r1, x1) in zip(pf[(1 if dentro else 0):], pf[(2 if dentro else 1):]):
            for a, c in zip(t, t[1:]):
                w = lambda k, q, x: tuple(o + d * x + (e1 * math.cos(k) + e2 * math.sin(k)) * q)  # noqa: E731
                Q.append([w(a, r0, x0), w(c, r0, x0), w(c, r1, x1), w(a, r1, x1)])
                m = e1 * math.cos((a + c) / 2) + e2 * math.sin((a + c) / 2) - d * .6
                N.append(-m if dentro else m)
        z.quads(B, 'plastic', Q, None, N, p.var(g, .5 if dentro else 1), 'vc', celda=M.C)
    z.tubo(B, 'iron', [tuple(o - d * .3), tuple(o - d * .1)], .07, 8, g, celda=M.C)
    M.caja(u - .02, u + .02, sil, sil + .12, -.10, -.06, 'iron', FORJA, 'frl')


# ------------------------------------------------------------------------------------------------ nave
APICE = (3.5, 4.35, 13.25)


def nave(B, ctx):
    BOx = P(15.3, 0.0)
    M = Muro(B, IG, BOx)
    r = b.azar('iglesia nave')
    W = M.W
    e = lambda s: W - s  # noqa: E731
    R = lambda s0, s1, h0, h1: rect(e(s0), e(s1), H(h0), H(h1))  # noqa: E731
    su = suelo_en(ctx, M)
    sg = lambda s: _en(su, e(s))  # noqa: E731
    for h0, h1, kk in ((8.93, 9.84, ((1.08, 4.55), (5.20, 7.95), (8.85, 11.25), (11.95, 14.30))), (7.82, 8.76, ((.81, 4.25), (5.02, 7.75), (8.95, 11.05), (12.05, 14.20))),
                       (6.80, 7.68, ((1.10, 4.55), (5.22, 8.00), (8.85, 11.25), (11.95, 14.30))), (5.76, 6.63, ((.92, 4.42), (5.05, 7.80)))):
        for s0, s1 in kk:
            M.pano(R(s0, s1, h0, h1))
    hp = (5.55, 7.30, -1.2, 3.45)                               # puerta lateral
    tes = [R(4.12, 4.42, 1.55, 3.40), R(5.10, 5.32, 1.30, 3.45), R(7.57, 7.80, 1.30, 3.35)]
    pu = R(*hp)
    q = [(1.15, 1.47), (4.1, 1.47), (4.1, -1.2), (9.21, -1.2), (9.21, 5.69), (.95, 5.69), (.95, 5.20), (1.18, 5.20), (1.18, 4.50), (.92, 4.50), (.92, 3.63), (1.18, 3.63), (1.18, 2.77), (.95, 2.77), (.95, 1.70), (1.15, 1.70)]
    M.pano([(e(s), H(h)) for s, h in q], huecos=[pu] + tes, tinte=p.PANO)
    for t in tes:
        M.pano(t, 'alb_ladrillo', p.LAD, .026)
    M.hueco(pu)
    M.cierra([(0, A(5.6)), (e(9.3), A(5.6)), (e(9.25), min(y for _, y in su) - .4), (W, min(y for _, y in su) - .4)], A(10.02))
    f2 = M.fr.sub(0.0, 0.0, 0.03)
    f2.u0 = M.fr.u0
    b.muro(B, 'alb_cal', f2, W, bajo(su), H(1.40), (), p.ZOCALO, 'lm', None, (e(4.1), W + .03), M.C)
    M.caja(e(4.1) - .001, e(4.1) + .02, sg(4.1) - .1, H(1.40), 0, .03, 'alb_cal', p.ZOCALO, 'l')
    # remate del zócalo: de la puerta mayor a la vuelta de la esquina, y de la puerta a la torre
    pf = ladrillo(0.0, H(1.40), (.055, 1), tinte=p.LAD_P)
    fu = lambda s: (IG[0] + (TE[0] - IG[0]) * s / _l, IG[1] + (TE[1] - IG[1]) * s / _l)  # noqa: E731
    p.moldura(B, [fu(3.40), IG, P(4.1, 0)], pf, tapas=(True, True))
    p.moldura(B, [fu(8.87), fu(5.55)], pf, tapas=(True, True))
    p.esquina(B, T0, IG, BOx, H(1.47), H(9.99), 'IG', largos=(.14, .29))
    _puerta_lateral(B, M, e, sg)
    # cornisa: tres hiladas, gola ocre en la fachada y de ladrillo al norte
    y = H(9.99)
    L, G, K = ('alb_ladrillo', p.LAD), ('alb_cal', p.GOLA), ('alb_cal', p.hexa_('#c2a077'))
    for solo, g in (((0,), G), ((1,), K)):
        p.moldura(B, [T0, IG, BOx], [(0, y, *L), (.035, y, *L), (.035, y + .07, *L), (.075, y + .07, *L), (.075, y + .14, *L), (.115, y + .14, *L), (.115, y + .21, *g), (.135, y + .235, *g), (.20, y + .26, *g),
                                     (.265, y + .32, *g), (.29, y + .40, *g), (.33, y + .40, *g), (.33, y + .46, *g), (-.05, y + .56, *g)], solo=solo, tapas=(solo == (0,), False))
    # tejado a tres aguas
    q1, cm, q0 = b.desplaza([T0, IG, BOx], .42)
    ye = A(10.50)
    ap = P(*APICE[:2])
    dist = lambda a, c, o: abs((c[0] - a[0]) * (o[1] - a[1]) - (c[1] - a[1]) * (o[0] - a[0])) / math.dist(a, c)  # noqa: E731
    FO = Faldon(cm, q1, ye, (A(APICE[2]) - ye) / dist(cm, q1, ap))
    FN = Faldon(q0, cm, ye, (A(APICE[2]) - ye) / dist(cm, q0, ap))
    FO.tejas(B, r, 3, t1=.10)
    W_ = np.array((FO.n[0], 0, FO.n[2]))                          # testa del alero contra la torre
    e = np.array((T0[0], 0, T0[1]))
    z.quads(B, 'alb_cal', [[tuple(e + (0, ye - .06, 0)), tuple(e + W_ * .41 + (0, ye - .06, 0)), tuple(e + W_ * .41 + (0, ye + .05, 0)), tuple(e + (0, ye + .05 + FO.cae * .41, 0))]],
            None, (TE[0] - IG[0], 0, TE[1] - IG[1]), p.GOLA, 'vc')
    FN.tejas(B, r, 3)
    FO.agua(B, [cm, ap, P(.6, 9.0), q1])
    FN.agua(B, [cm, P(15.5, -.42), P(16.5, 4.35), ap])
    ds = .41
    FS = Faldon(P(0, 12.3), P(16.4, 12.3), A(APICE[2] - ds * (12.3 - 4.35)), ds)
    FS.agua(B, [ap, P(16.5, 4.35), P(16.5, 12.9), P(15.62, 12.98), P(15.26, 13.15), P(3.2, 12.12), P(1.0, 8.4)])
    p.lima(B, (cm[0], ye + .06, cm[1]), P3(*APICE[:2], APICE[2] + .05), r, tinte=p.TEJA)
    p.lima(B, P3(*APICE[:2], APICE[2] + .05), P3(16.3, 4.35, APICE[2] + .05), r, tinte=p.TEJA)
    p.lima(B, P3(*APICE[:2], APICE[2] + .05), P3(1.9, 6.2, 12.17), r, tinte=p.TEJA)
    d = np.array((ap[0] - cm[0], 0, ap[1] - cm[1]))                # la primera teja de la lima, vuelta hacia arriba sobre su pella de mortero
    d /= np.linalg.norm(d)
    l = np.array((-d[2], 0, d[0]))
    o = np.array((cm[0], ye + .075, cm[1])) - d * .05
    p.lima(B, tuple(o), tuple(o + d * .42 + (0, .20, 0)), r, .112, p.TEJA, 6, .5)
    se = [l * .098 * math.cos(t) + (0, .100 * math.sin(t), 0) for t in np.linspace(0, math.pi, 8)] + [l * -.098 + (0, -.13, 0), l * .098 + (0, -.13, 0)]
    mo = p.hexa_('#8d7c63')
    b.malla(B, 'alb_cal', [tuple(o + d * .035 + k) for k in se], [tuple(range(10))], [(k * .03, 0) for k in range(10)], mo, 'vc')
    f = [tuple(o + d * .035 + k) for k in se]
    g = [tuple(o + d * .45 + k + (0, .20, 0)) for k in se]
    z.quads(B, 'alb_cal', [[f[k], f[(k + 1) % 10], g[(k + 1) % 10], g[k]] for k in range(10)], None, [np.array(se[k]) + se[(k + 1) % 10] for k in range(10)], mo, 'vc')
    # muro sur, al patio y sobre el vecino
    q = lambda a: FS.y(*a) - .10  # noqa: E731
    M2 = Muro(B, S4, S5, 'alb_cal', p.BLANCA)
    s2 = suelo_en(ctx, M2)
    M2.cierra([(u, min(y, A(.6)) - .35) for u, y in s2], [(0, q(S5)), (M2.W, q(S4))])
    b.desgaste(B, M2.fr.sub(0, s2[0][1]), M2.W, 'iglesia patio')
    p.colision(B, S4, S5, A(-.2), A(10))
    s3 = P(15.3, 13.04)
    Muro(B, s3, S4, 'alb_cal', p.BLANCA).cierra(A(7.9), [(0, q(S4)), (math.dist(s3, S4), q(s3))])
    o = b.desplaza([s3, S4, S5], .28)
    F2 = Faldon(o[2], o[0], (FS.y(*o[2]) - .02, FS.y(*o[0]) - .02), ds)
    F2.tejas(B, r, 3, canales=False)
    p.colision(B, BOx, IG, A(-.6), A(10.4))


def _puerta_lateral(B, M, e, sg):
    """Puerta claveteada pequeña, con derrame enlucido y un peldaño (foto 001)."""
    r = b.azar('puerta lateral')
    a, c, a2, c2, f = e(7.30), e(5.55), e(7.12), e(5.72), -.42
    yb = sg(6.4) + .13
    y1 = H(3.45)
    _derrame(B, M, (a, c, yb - .3, y1), (a2, c2, yb - .3, y1 - .06), .42, w0=-.018)
    M.caja(a, c, yb - .5, yb, f - .1, .05, 'paint', p.var(MARMOL, .72), 'ft')
    M.caja(a2, c2, yb, y1, f - .08, f - .06, 'paint', (0.01, 0.008, 0.007, 1), 'f')
    M.caja(a2, c2, y1 - .22, y1 - .04, f - .06, f + .05, 'alb_madera', p.var(NOGAL, .6), 'fb')
    for u in (a2, c2):                                          # cerco
        M.caja(u - .035, u + .035, yb - .02, y1 - .04, f - .08, f + .022, 'alb_madera', p.var(NOGAL, .6), 'frl')
    n, L = 6, c2 - a2
    for i in range(n):
        M.caja(a2 + L * i / n + .002, a2 + L * (i + 1) / n - .002, yb + .01, y1 - .2, f - .05, f + r.uniform(-.003, .003), 'alb_madera', p.var(NOGAL, r.uniform(.72, .95)), 'frl')
    for y in (yb + .35, yb + 1.0, yb + 1.62, yb + 2.3, y1 - .45):
        M.caja(a2 + .03, c2 - .03, y - .03, y + .03, f, f + .008, 'iron', FORJA, 'ftb')
        for i in range(11):
            u = a2 + .07 + (L - .14) * i / 10
            M.caja(u - .012, u + .012, y - .012, y + .012, f + .008, f + .020, 'iron', p.var(FORJA, 1.3), 'frltb')
    M.caja(a2 + .10, a2 + .20, yb + 1.12, yb + 1.30, f, f + .010, 'iron', FORJA, 'frltb')


# ------------------------------------------------------------------------------------------------ crucero y brazos
CR = dict(u0=15.6, u1=24.9, v0=.2, v1=9.75, vs=13.40, cen=(20.25, 4.95), ap=15.55, boca=12.92)


def _coping(B, M, u0, y0, u1, y1, rnd, discos=True, alto=.36):
    """Remate inclinado de un testero: faja enlucida, teja encima y las cabezas de los tirantes de barro debajo (fotos 001 y 003)."""
    q = [(u0, y0 - alto), (u1, y1 - alto), (u1, y1), (u0, y0)]
    M.pano(q, 'alb_cal', p.hexa_('#e3d6c2'), -.035)
    a, c = M.p(u0, y0 + .015, .0), M.p(u1, y1 + .015, .0)
    p.lima(B, a, c, rnd, .115, p.TEJA, 4, .42)
    if discos:
        L = math.hypot(u1 - u0, y1 - y0)
        n = max(1, int(L / .85))
        for i in range(n):
            t = (i + .5) / n
            _disco(B, M, u0 + (u1 - u0) * t, y0 + (y1 - y0) * t - alto - .14 - rnd.uniform(0, .05), .065)


def _disco(B, M, u, y, R):
    n = 8
    W = np.array(M.fr.W)
    o = M.p(u, y, .055)
    q = [M.p(u + R * math.cos(2 * math.pi * i / n), y + R * math.sin(2 * math.pi * i / n), .03) for i in range(n)]
    k = [M.p(u + R * math.cos(2 * math.pi * i / n), y + R * math.sin(2 * math.pi * i / n), 0) for i in range(n)]
    P_ = q + [o]
    b.malla(B, 'alb_ladrillo', P_, [(i, (i + 1) % n, n) for i in range(n)], [(.1 + a * .001, .035) for a in range(n + 1)], (.9, .42, .26, 1), 'vc', True, celda=M.C)
    z.quads(B, 'alb_ladrillo', [[k[i], k[(i + 1) % n], q[(i + 1) % n], q[i]] for i in range(n)], [[(.1, .03), (.12, .03), (.12, .04), (.1, .04)]] * n,
            [np.array(q[i]) + np.array(q[(i + 1) % n]) - np.array(o) * 2 + W * .05 for i in range(n)], (.85, .40, .25, 1), 'vc', celda=M.C)


def crucero(B, ctx):
    r = b.azar('iglesia crucero')
    c = CR
    u0, u1, v0, v1, vs = (c[k] for k in ('u0', 'u1', 'v0', 'v1', 'vs'))
    yc = H(12.47)
    ye, ya = A(c['boca']), A(c['ap'])
    cu, cv = c['cen']
    cae = (ya - ye) / (cv - v0 + .38)
    ps = lambda v: ya - cae * (v - cv)  # noqa: E731
    vb = 2 * cv - v0 + .38                                       # donde el faldón sur pasa por la cota de la boca
    esq = ('alb_esquisto', p.PIEDRA)
    # oeste (sobre la nave), norte y este (sobre el brazo y la cabecera)
    M = Muro(B, P(u0, vs - .3), P(u0, v0), *esq)
    W = M.W
    hv = lambda v: v - v0  # noqa: E731
    top = [(0, yc + .05), (hv(vb - .38), yc + .05), (hv(vb - .3), ps(vb) - .02), (W, ps(vs - .3) - .02)]
    M.pano(dientes(1, H(9.9), yc, .92, 1.25, .6, r), 'alb_ladrillo', p.LAD, -.012)
    M.pano(rect(1.75, 2.85, H(11.75), H(12.33)), 'alb_cal', p.PANO, .012)
    for h in (11.1, 12.2):
        fin = min(W, hv(cv + (ya - H(h) - .55) / cae))          # hasta el remate inclinado, que baja con el faldón
        M.verdugada(1.3, 1.7 if h > 12 else 4.4, H(h), r)
        M.verdugada(5.0 if h < 12 else 2.9, fin, H(h), r)
    _coping(B, M, hv(vb + .05), ps(vb + .05) + .06, W + .62, ps(vs + .32) + .06, r)
    M.pano([(W, H(10.55)), (W + .62, H(10.55)), (W + .62, ps(vs + .32) - .1), (W, ps(vs - .3) - .02)], 'alb_cal', p.hexa_('#e3d6c2'), -.03)     # cierra el testero hasta la boca del alero
    M.cierra(A(9.3), top)
    Muro(B, P(u0, v0), P(u1, v0)).cierra(A(10.9), yc + .05)
    M = Muro(B, P(u1, v0), P(u1, vs), *esq)
    W = M.W
    M.pano(dientes(1, H(8.0), H(10.62), .9, 1.2, .6, r), 'alb_ladrillo', p.LAD, -.012)
    for h in (9.0, 10.1):
        M.verdugada(1.15, 3.3, H(h), r)
    _coping(B, M, 0, ps(vs) + .06, W - hv(vb + .05), ps(vb + .05) + .06, r)
    M.pano(dientes(-1, H(11.7), yc, .5, .8, .5, r, W), 'alb_ladrillo', p.LAD, -.012)
    M.cierra([(0, A(6.9)), (3.4, A(6.9)), (3.5, A(10.5)), (W, A(10.5))], [(0, ps(vs) - .02), (W - hv(vb - .3), ps(vb) - .02), (W - hv(vb - .38), yc + .05), (W, yc + .05)])
    p.esquina(B, P(u0, v1), P(u0, v0), P(u1, v0), H(10.3), yc, 'crucero no')
    p.esquina(B, P(u0, v0), P(u1, v0), P(u1, v1), H(11.5), yc, 'crucero ne')
    p.moldura(B, [P(u0, vb - .33), P(u0, v0), P(u1, v0), P(u1, vb - .33)], alero_brazo(yc), tapas=(True, True))
    # cubierta piramidal; el agua del sur sigue hasta el callejón
    no, ne, so, se = P(u0 - .38, v0 - .38), P(u1 + .38, v0 - .38), P(u0 - .38, vb), P(u1 + .38, vb)
    ap = P(cu, cv)
    d = lambda a, q: abs((q[0] - a[0]) * (ap[1] - a[1]) - (q[1] - a[1]) * (ap[0] - a[0])) / math.dist(a, q)  # noqa: E731
    for q0, q1 in ((ne, no), (no, so), (se, ne)):
        F = Faldon(q0, q1, ye, (ya - ye) / d(q0, q1))
        F.tejas(B, r, 3, tinte=p.TEJA_C)
        F.agua(B, [q1, q0, ap], p.TEJA_C)
    s0, s1 = P(u0 + .02, vs + .40), P(u1 + .30, vs + .40)
    F = Faldon(s0, s1, ps(vs + .40), cae)
    F.tejas(B, r, 3, tinte=p.TEJA_C)
    F.agua(B, [ap, se, P(u1 + .10, vb), P(u1 + .10, vs + .40), P(u0 - .10, vs + .40), P(u0 - .10, vb), so][::1], p.TEJA_C)
    for q in (no, ne, so, se):
        p.lima(B, (q[0], ye + .06, q[1]), (ap[0], ya + .05, ap[1]), r, tinte=p.TEJA_C)
    _linterna(B, ap, r)
    # muro sur alto, al callejón y sobre el vecino
    yt = H(10.55)
    M = Muro(B, P(u1, vs), S2, *esq)
    su = suelo_en(ctx, M)
    W = M.W
    M.pano(dientes(1, H(1.05), yt, .95, 1.25, .7, r), 'alb_ladrillo', p.LAD, -.012)
    M.pano(dientes(-1, H(1.05), yt, .5, .8, .7, r, W), 'alb_ladrillo', p.LAD, -.012)
    va = (2.35, 3.55, H(6.4), H(8.0))
    M.hueco(rect(*va))
    for i, h in enumerate((2.17, 3.57, 4.97, 6.37, 7.77, 9.17)):
        if va[2] - .1 < H(h) < va[3]:
            M.verdugada(1.2, va[0], H(h), r)
            M.verdugada(va[1], W - .7, H(h), r)
        else:
            M.verdugada(1.2, W - .7, H(h), r)
    M.cierra(bajo(su), yt + .05)
    _ventana_reja(B, M, va, .36)
    _zocalo(B, ctx, M, su, H(.98))
    M2 = Muro(B, S2, P(u0, vs - .3), *esq)
    M2.cierra(A(8.0), yt + .05)
    for h in (9.17, 10.0):
        M2.verdugada(.1, M2.W - .1, H(h), r)
    p.moldura(B, [P(u1, vs), S2, P(u0, vs - .3)], alero_brazo(yt), tapas=(True, True))
    p.colision(B, P(u1, vs), S2, A(-1.5), A(11))
    p.colision(B, P(u0, vs - .3), P(u0, v0), A(9.3), A(12.6))
    p.colision(B, P(u0, v0), P(u1, v0), A(9.3), A(12.6))
    p.colision(B, P(u1, v0), P(u1, vs), A(6.9), A(12.6))


def _linterna(B, c, r):
    """Tambor encalado con ocho saeteras, alero de bocas de teja, cupulín y cruz con veleta (fotos 049 y 050)."""
    bl = p.hexa_('#e4dccd')
    p.torno(B, 'alb_cal', c, [(.95, A(14.95)), (.90, A(15.30)), (.80, A(15.36)), (.70, A(15.38))], 24, p.hexa_('#c9b79d'))
    p.torno(B, 'alb_cal', c, [(.68, A(15.3)), (.68, A(16.32))], 24, bl)
    p.torno(B, 'alb_cal', c, [(.68, A(16.30)), (.74, A(16.31)), (.74, A(16.36)), (.82, A(16.37)), (.82, A(16.43)), (.90, A(16.44)), (.90, A(16.50)), (.5, A(16.55))], 24, p.hexa_('#cdb99e'))
    C = geo.cell_of(*c)
    for i in range(8):
        a = 2 * math.pi * (i + .5) / 8
        W = (math.cos(a), 0.0, math.sin(a))
        fr = geo.Frame((c[0] + W[0] * .655, 0, c[1] + W[2] * .655), (W[2], 0, -W[0]), (0, 1, 0), W)
        z.caja(B, 'paint', fr, -.06, .06, A(15.46), A(16.20), 0, .028, (0.02, 0.018, 0.018, 1), 'f', celda=C)
        for u in (-.085, .085):
            z.caja(B, 'alb_cal', fr, u - .025, u + .025, A(15.44), A(16.24), 0, .045, bl, 'frlt', celda=C)
        z.caja(B, 'alb_cal', fr, -.11, .11, A(16.20), A(16.25), 0, .045, bl, 'fbt', celda=C)
    p.torno(B, 'alb_teja', c, [(1.02, A(16.56)), (.22, A(17.05)), (.20, A(17.06))], 24, p.TEJA_C)
    n = 20
    for i in range(n):
        a = 2 * math.pi * i / n
        d = (math.cos(a), math.sin(a))
        z.media_cana(B, (c[0] + d[0] * 1.06, A(16.555), c[1] + d[1] * 1.06), (c[0] + d[0] * .24, A(17.07), c[1] + d[1] * .24), (0, 1, 0), r, C, .115, False, p.var(p.TEJA_C, r.uniform(.85, 1.1)), 3, .32)
    p.torno(B, 'alb_cal', c, [(.30, A(17.02)), (.29, A(17.10)), (.22, A(17.22)), (.10, A(17.29)), (.02, A(17.31))], 16, p.hexa_('#b9a58c'))
    os_ = (0.045, 0.042, 0.043, 1)
    p.torno(B, 'iron', c, [(.02, A(17.34)), (.08, A(17.40)), (.02, A(17.48))], 10, os_)
    z.tubo(B, 'iron', [(c[0], A(17.25), c[1]), (c[0], A(18.42), c[1])], .013, 5, os_, celda=C)
    e = p._E
    z.tubo(B, 'iron', [(c[0] - .2 * e[0], A(18.14), c[1] - .2 * e[1]), (c[0] + .2 * e[0], A(18.14), c[1] + .2 * e[1])], .013, 5, os_, celda=C)
    z.tubo(B, 'iron', [(c[0] - .24, A(17.76), c[1] + .1), (c[0] + .2, A(17.76), c[1] - .08)], .009, 4, os_, celda=C)


def _ventana_reja(B, M, v, fondo, reja=True, tinte=p.PANO):
    a, c, y0, y1 = v
    e = .09
    _derrame(B, M, v, (a + e, c - e, y0 + .10, y1 - .04), fondo, tinte)
    a, c, y0, y1, f = a + e, c - e, y0 + .10, y1 - .04, -fondo
    ma = p.var(NOGAL, .8)
    for u0, u1 in ((a, a + .06), (c - .06, c), ((a + c) / 2 - .035, (a + c) / 2 + .035)):
        M.caja(u0, u1, y0, y1, f - .02, f + .03, 'alb_madera', ma, 'frl')
    for v0, v1 in ((y0, y0 + .07), (y1 - .06, y1)):
        M.caja(a, c, v0, v1, f - .02, f + .028, 'alb_madera', ma, 'ftb')
    z.quads(B, 'glass', [[M.p(a, y0, f), M.p(c, y0, f), M.p(c, y1, f), M.p(a, y1, f)]], [[(0, 0), (1, 0), (1, 1.4), (0, 1.4)]], M.fr.W, (1, 1, 1, .8), 'nb', celda=M.C)
    if reja:
        n = max(3, int((v[1] - v[0]) / .125))
        for i in range(n + 1):
            u = v[0] + .02 + (v[1] - v[0] - .04) * i / n
            z._barra(B, M.fr, u, v[2], u, v[3], -.06, .015, FORJA, M.C)
        for t in (.12, .5, .88):
            y = v[2] + (v[3] - v[2]) * t
            z._barra(B, M.fr, v[0], y, v[1], y, -.054, .02, FORJA, M.C)


def _zocalo(B, ctx, M, su, y1, u=(0.0, None), tinte=p.ZOCALO, humedad=True, w=.022):
    f2 = M.fr.sub(0.0, 0.0, w)
    f2.u0 = M.fr.u0
    b.muro(B, 'alb_cal', f2, M.W, bajo(su), y1, (), tinte, 'lm', None, u, M.C)
    a, c = u[0], M.W if u[1] is None else u[1]
    if humedad:
        M.calca_corrida(('humedad_a', 'humedad_b'), a, c, lambda q: _en(su, q) - .02, lambda q: _en(su, q) + .95, 2.4, (.60, .56, .49, .80), w + .004, ('hz', a, c), .8)
        M.calca_corrida(('verdin_muro',), a, c, lambda q: _en(su, q) - .02, lambda q: _en(su, q) + .5, 1.6, (.5, .5, .45, .6), w + .006, ('vz', a, c))


NIV = (2.17, 3.57, 4.97, 6.37, 7.77, 9.17)                    # verdugadas del brazo norte y la cabecera
pN = lambda d: 11.05 + .58 * d                                 # noqa: E731  tejado del brazo: h a distancia d de la línea de bocas
pE = lambda u: 11.05 + .285 * (29.75 - u)                      # noqa: E731  tejado de la cabecera


def brazo(B, ctx):
    r = b.azar('iglesia brazo norte')
    esq = ('alb_esquisto', p.PIEDRA)
    y1, yz = H(10.69), H(.91)
    M = Muro(B, BO, BE, *esq)
    W = M.W
    su = suelo_en(ctx, M, n=14)
    # esquinas de ladrillo en adaraja
    M.pano(dientes(1, H(1.05), y1, 1.02, 1.42, .70, r), 'alb_ladrillo', p.LAD, -.012)
    M.pano(dientes(-1, H(1.05), y1, .95, 1.30, .70, r, W), 'alb_ladrillo', p.LAD, -.012)
    nic = b.arco(4.20, H(2.38), 5.85, A(4.95), .78, 14)
    M.pano(nic, tinte=p.PANO, fondo=.07, canto=('alb_cal', p.PANO))
    va = (4.42, 6.72, H(8.85), H(10.62))
    M.hueco(rect(*va))
    for i, h in enumerate(NIV):
        y = H(h)
        t = [(1.0, W - .9)]
        if 2.3 < h < 5.7:
            t = [(1.0, 4.17), (5.88, W - .9)]
        elif h > 8.8:
            t = [(1.0, va[0] - .02), (va[1] + .02, W - .9)]
        for a, c in t:
            M.verdugada(a, c, y, r, 2 if i % 2 else 3)
    M.cierra(bajo(su), y1 + .05)
    # ventana alta: derrame muy abocinado, encalado
    d = (5.10, 6.05, va[2] + .62, va[3] - .22)
    _derrame(B, M, va, d, .62, p.BLANCA)
    M.caja(d[0], d[1], d[2], d[3], -.70, -.63, 'paint', (0.03, 0.03, 0.032, 1), 'f')
    z.quads(B, 'glass', [[M.p(d[0], d[2], -.61), M.p(d[1], d[2], -.61), M.p(d[1], d[3], -.61), M.p(d[0], d[3], -.61)]], [[(0, 0), (1, 0), (1, 1), (0, 1)]], M.fr.W, (1, 1, 1, .3), 'nb', celda=M.C)
    for i in range(5):
        u = d[0] + (d[1] - d[0]) * i / 4
        z._barra(B, M.fr, u, d[2], u, d[3], -.57, .014, FORJA, M.C)
    M.caja(va[0] - .03, va[1] + .03, va[2] - .035, va[2] + .005, -.02, .02, 'alb_cal', p.BLANCA, 'ftb')
    # zócalo blanco con humedades, sillares de la esquina y peana
    _zocalo(B, ctx, M, su, yz, (0.0, W))
    fil = ((-2.05, -1.32, .56), (-1.27, -.57, .78), (-.53, -.02, .46), (.02, .44, .80), (.48, .90, .34))
    C = Muro(B, EC, RQ, *esq)                                  # paño corto, el de la hornacina
    sc = suelo_en(ctx, C, n=3)
    for i, (h0, h1, a) in enumerate(fil):
        M.sillar(-.035, a, A(h0), A(h1), .04, r)
        c = 1.34 - a + r.uniform(-.05, .05)
        C.sillar(C.W - c, C.W + .035, A(h0), A(h1), .04, r)
        if i % 2:
            C.sillar(C.W - c - .62, C.W - c - .03, A(h0) + .05, A(h1) - .02, .02, r)
    ni2 = b.arco(.13, H(1.68), 1.09, A(4.32), .46, 12)
    C.pano(ni2, tinte=p.PANO, fondo=.05, canto=('alb_cal', p.PANO))
    C.pano([(1.12, H(1.05)), (C.W, H(1.05)), (C.W, y1), (.95, y1), (.95, H(7.7)), (1.25, H(7.7)), (1.25, H(6.3)), (.95, H(6.3)), (.95, H(5.6)), (.02, H(5.6)), (.02, H(4.3)), (.10, A(4.3))]
           + [(.61 + .51 * math.cos(t), A(4.32 + .49 * math.sin(t))) for t in np.linspace(math.pi * .97, 0, 9)] + [(1.12, H(1.68))], 'alb_ladrillo', p.LAD, -.012)
    C.rosca(.61, A(4.32), .50, .78, .05, math.pi * .97, 21, 'hornacina', base=.012)
    for k in range(3):                                          # ménsula de tres hiladas
        C.caja(.13 + .06 * (2 - k), 1.09 - .05 * (2 - k), H(1.68) - HIL * (3 - k), H(1.68) - HIL * (2 - k), 0, .05 + .04 * k, color=p.var(p.LAD_P, .95))
    C.caja(.10, 1.12, H(1.68) - .012, H(1.68) + .02, -.05, .15, 'alb_cal', p.PANO)
    for h in NIV[3:]:
        C.verdugada(.02, .95, H(h), r)
    C.cierra(bajo(sc, .5), [(0, A(12.25)), (C.W, A(11.25))])
    # muro norte de la cabecera
    N = Muro(B, RQ, RE, *esq)
    sn = suelo_en(ctx, N, n=5)
    ue = lambda u: 29.34 - u  # noqa: E731
    N.pano(dientes(1, H(1.05), H(10.6), 1.05, 1.45, .70, r), 'alb_ladrillo', p.LAD, -.012)
    N.pano(dientes(-1, H(1.05), H(11.8), .22, .42, .56, r, N.W), 'alb_ladrillo', p.LAD, -.012)
    for i, h in enumerate(NIV + (10.6,)):
        N.verdugada(1.05, N.W - .24, H(h), r, 2 if i % 2 else 3)
    for h in (-.4, -1.5):
        N.verdugada(.3, N.W, H(h), r)
    N.cierra(bajo(sn, .5), [(0, A(pE(ue(0)) - .02)), (N.W, A(pE(ue(N.W)) - .02))])
    for i, (h0, h1, a) in enumerate(((-2.3, -1.75, .62), (-1.70, -1.2, .42), (-1.15, -.6, .7), (-.55, -.1, .45), (-.05, .4, .66), (.45, .9, .4))):
        N.sillar(-.035, a, A(h0), A(h1), .04, r)
    _coping(B, N, -.05, A(pE(ue(0)) + .06), N.W, A(pE(ue(N.W)) + .06), r)
    lo = math.dist(BE, RQ)
    yq, yn = A(pE(ue(N.W)) + .06), A(pN(.40) + .06)
    _coping(B, C, 0, yq, lo + .05, yn, r)
    # testero oeste del brazo, sobre el anexo
    O = Muro(B, P(15.3, .2), BO, *esq)
    yo = [A(pN(.40)), A(pN(.40 + O.W))]
    O.pano(dientes(1, H(6.5), H(10.55), .5, .72, .6, r), 'alb_ladrillo', p.LAD, -.012)
    for h in NIV[4:]:
        O.verdugada(.62, O.W, H(h), r)
    O.cierra(A(5.8), [(0, yo[0] - .02), (O.W, yo[1] - .02)])
    _coping(B, O, -.05, yo[0] + .06, O.W + .3, yo[1] + .06 + .3 * .58, r)
    # muro este de la cabecera, hasta la sacristía
    X = P(29.30, 10.23)
    E = Muro(B, RE, X, *esq)
    se = suelo_en(ctx, E, n=8)
    lv = math.dist(RE, E4)
    E.pano(dientes(-1, H(1.05), y1, 1.02, 1.42, .70, r, E.W), 'alb_ladrillo', p.LAD, -.012)
    E.pano(dientes(1, H(6.6), y1, .85, 1.15, .70, r), 'alb_ladrillo', p.LAD, -.012)
    for i, h in enumerate(NIV):
        u0 = .9 if h > 7.2 else E.W - lv if h < 3 else .05
        for q0, q1 in ((u0, E.W - 5.23), (E.W - 3.67, E.W - 1.05)) if 4.1 < h < 7.9 else ((u0, E.W - 1.05),):
            E.verdugada(q0, q1, H(h), r, 2 if i % 2 else 3)
    ni3 = b.arco(E.W - 5.2, H(4.2), E.W - 3.7, A(7.3), .7, 12)
    E.pano(ni3, tinte=p.PANO, fondo=.07, canto=('alb_cal', p.PANO))
    E.cierra([(0, A(1.2)), (E.W - lv - .3, A(1.2)), (E.W - lv - .29, A(-3.2)), (E.W, A(-3.4))], y1 + .05)
    _zocalo(B, ctx, E, se, yz, (E.W - lv - .05, E.W - .0))
    p.moldura(B, [P(12.65, _vn(12.65)), BE, RQ, RE, E4], [(0, yz - .005, 'alb_ladrillo', p.LAD_P), (.045, yz - .005, 'alb_ladrillo', p.LAD_P), (.045, yz + .065, 'alb_ladrillo', p.LAD_P), (.075, yz + .065, 'alb_ladrillo', p.LAD_P),
                                                         (.075, yz + .135, 'alb_ladrillo', p.LAD_P), (0, yz + .16, 'alb_ladrillo', p.LAD_P)], tapas=(True, True))
    # peana baja con remate de ladrillo
    pe = b.desplaza([P(22.95, _vn(22.95)), BE, RQ, RE], .12)
    yp = A(-2.05)
    p.moldura(B, [P(22.95, _vn(22.95)), BE, RQ, RE], [(.12, A(-3.3), 'alb_cal', p.ZOCALO), (.12, yp, 'alb_ladrillo', p.LAD_P), (.14, yp, 'alb_ladrillo', p.LAD_P), (.14, yp + .055, 'alb_ladrillo', p.LAD_P), (0, yp + .075, 'alb_ladrillo', p.LAD_P)], tapas=(True, True))
    # aristas de ladrillo con bulto
    p.esquina(B, BO, BE, RQ, H(1.05), y1, 'brazo e', largos=(.14, .29))
    p.esquina(B, RQ, RE, E4, H(1.05), y1, 'cabecera ne', largos=(.14, .29))
    p.esquina(B, P(15.3, .2), BO, BE, H(6.4), y1, 'brazo o')
    # aleros
    r2 = b.azar('tejas brazo')
    p.moldura(B, [BO, BE], alero_brazo(y1), tapas=(True, True))
    p.moldura(B, [RE, X], alero_brazo(y1), tapas=(True, True))
    ye = A(11.05)
    o = b.desplaza([BO, BE], .40)
    m = 29.75
    u_ = lambda q, k: (q[0] + p._E[0] * k, q[1] + p._E[1] * k)  # noqa: E731
    F = Faldon(u_(o[1], .06), u_(o[0], -.06), ye, .58)
    F.tejas(B, r2, 3)
    F.agua(B, [u_(o[0], -.06), u_(o[1], .06), RQ, P(24.8, p.loc(*RQ)[1]), P(24.8, .25), P(15.24, .25)])
    q0, q1 = P(m, 10.28), P(m, 1.44)
    F = Faldon(q0, q1, ye, .285)
    F.tejas(B, r2, 3)
    F.agua(B, [q1, q0, P(24.95, 10.28), P(24.95, 1.44)])
    M3 = Muro(B, X, P(24.9, 10.23), *esq)                       # testero sur, sobre la sacristía
    M3.verdugada(.1, M3.W, H(9.17), r)
    M3.cierra(A(6.9), [(0, A(pE(24.9) - .02)), (M3.W, A(pE(29.3) - .02))])
    _coping(B, M3, 0, A(pE(24.9) + .06), M3.W + .05, A(pE(29.3) + .06), r)
    p.esquina(B, RE, X, P(24.9, 10.23), H(7.4), y1, 'cabecera se')
    # farol y su tubo
    B.kitprop('wall_lantern_forja_01', M.p(7.72, A(3.05), .0), math.atan2(M.fr.W[0], M.fr.W[2]), 1.0)
    z.tubo(B, 'plastic', [M.p(7.55, A(3.9), .03), M.p(7.55, A(2.6), .03), M.p(7.62, A(2.4), .035), M.p(7.62, _en(su, 7.62) + .02, .045)], .016, 5, (0.33, 0.33, 0.32, 1), celda=M.C)
    M.caja(7.44, 7.60, A(3.55), A(3.75), .0, .09, 'plastic', (0.45, 0.45, 0.43, 1))
    for q, sf in ((M, 'brick'), (C, 'brick'), (N, 'brick'), (E, 'brick')):
        p.colision(B, q.a, q.c, A(-3.4), A(11.2), sf)
    p.colision(B, X, P(24.9, 10.23), A(6.9), A(12))
    q = [(*k, ) for k in pe]
    for a, c in zip(q, q[1:]):
        p.colision(B, a, c, A(-3.3), yp + .07)
    pts = [(x, yp + .07, v) for x, v in (pe[1], BE, RQ, pe[2], RE, pe[3])]
    b.col_tris(B, pts, [(0, 1, 2), (0, 2, 3), (3, 2, 4), (3, 4, 5)], 'brick')
    B.wear.append(dict(t='damp', p0=M.p(0, su[0][1]), U=(M.fr.U[0], M.fr.U[2]), W=M.n, len=W, h=(.5, 1.1), k=.9, s=73))


def anexo(B, ctx):
    """Cuerpo bajo y blanco del lado norte: óculo de vidriera, respiradero y alero de teja (fotos 001 y 065)."""
    r = b.azar('iglesia anexo')
    cal = ('alb_cal', p.BLANCA)
    pa = lambda v: 6.92 + .463 * v  # noqa: E731
    O = Muro(B, IE, AN, *cal)
    so = suelo_en(ctx, O, n=2)
    va = p.loc(*AN)[1]
    ho = p.circulo(.60, A(3.45), .335, 32)
    O.hueco(ho)
    re = p.circulo(.44, A(5.55), .105, 16)
    O.hueco(re)
    O.cierra(bajo(so), [(0, A(pa(va))), (O.W, A(pa(0)))])
    _tubo_hueco(B, O, .44, A(5.55), .105, .3, p.BLANCA, 16)
    _tubo_hueco(B, O, .60, A(3.45), .335, .16, (.55, .22, .14, 1), 32, 'alb_cal', None)
    _vidriera(B, O, .60, A(3.45), .335, -.13)
    p.lima(B, O.p(-.32, A(pa(va - .32) + .03), .02), O.p(O.W, A(pa(0) + .03), .02), r, .10, p.TEJA, 4, .40)
    O.calca_corrida(('churrete_alero_a',), .0, O.W, A(5.0), A(6.5), 2.8, (.75, .68, .58, .8), .004, 'aoc', .4)
    O.calca_corrida(('humedad_a',), 0, O.W, lambda u: _en(so, u) - .02, lambda u: _en(so, u) + .7, 2.3, (.8, .75, .68, .8), .004, 'ao', .3)
    N = Muro(B, AN, BO, *cal)
    sn = suelo_en(ctx, N)
    N.pano(rect(.02, 2.28, H(1.12), H(2.10)), 'alb_esquisto', p.PIEDRA, .012, canto=('alb_cal', p.BLANCA))
    N.pano(rect(2.05, 2.55, H(2.17), H(4.95)), 'alb_ladrillo', p.LAD, .012, canto=('alb_cal', p.BLANCA))
    N.cierra(bajo(sn), A(pa(va)) - .05)
    N.verdugada(.02, 2.3, H(2.10), r, 1)
    N.calca_corrida(('humedad_a', 'humedad_b'), 0, N.W, lambda u: _en(sn, u) - .02, lambda u: _en(sn, u) + .9, 2.4, (.62, .56, .48, .95), .005, 'an')
    N.calca_corrida(('churrete_alero_a', 'churrete_alero_b'), .1, N.W, A(4.2), A(5.8), 2.8, (.75, .7, .62, .6), .004, 'an2')
    y = A(5.72)
    p.moldura(B, [AN, BO], [(0, y, *cal), (.05, y + .02, *cal), (.05, y + .07, *cal), (.16, y + .16, *cal), (.16, y + .20, *cal), (.21, y + .20, *cal), (.21, y + .27, *cal), (0, y + .33, *cal)], tapas=(True, False))
    o = b.desplaza([AN, BO], .32)
    F = Faldon(P(15.28, p.loc(*o[1])[1]), o[0], A(pa(va - .32)) - .02, .463)
    F.tejas(B, r)
    F.agua(B, [o[0], P(15.28, p.loc(*o[1])[1]), P(15.28, .03), IE])
    # el callejón, de metro y medio y a la sombra todo el día: un farol y, solo para el horno, la claridad que baja de las fachadas al sol
    B.kitprop('wall_lantern_forja_01', N.p(N.W * .52, A(3.0), .0), math.atan2(N.fr.W[0], N.fr.W[2]), 1.0)
    for k, h, i in ((-.05, 2.7, 1.1), (.30, 2.5, 1.4), (.72, 2.5, 1.4), (1.15, 2.7, 1.1)):
        ctx.lights.append(dict(p=[float(q) for q in N.p(N.W * k, _en(sn, max(0, min(N.W, N.W * k))) + h, .80)], color=[1.0, .975, .93], intensity=i, distance=.01, rebote=True))
    p.colision(B, IE, AN, A(-.6), A(7))
    p.colision(B, AN, BO, A(-1.6), A(6))
    # canalón de la nave y sus dos bajantes
    M = Muro(B, IG, P(15.3, 0))
    e = lambda s: M.W - s  # noqa: E731
    g = lambda s: A(10.44 - .004 * s)  # noqa: E731
    cn = [M.p(e(1.35 + (15.2 - 1.35) * i / 8), g(1.35 + 1.7 * i), .505) for i in range(9)]
    _canalon(B, cn, np.array(M.fr.W))
    for s in range(2, 15):
        M.caja(e(s) - .012, e(s) + .012, g(s) - .085, g(s) + .02, .30, .59, 'paint', p.var(GRIS, .8), 'frb')
    gr = GRIS
    z.tubo(B, 'paint', [M.p(e(8.72), g(8.7) - .05, .50), M.p(e(8.72), g(8.7) - .22, .46), M.p(e(8.72), A(9.80), .14), M.p(e(8.72), A(9.6), .075), M.p(e(8.72), A(7.15), .075), M.p(e(8.80), A(7.02), .08), M.p(e(9.02), A(6.90), .09),
                        M.p(e(9.08), A(6.75), .09), M.p(e(9.08), so[0][1] + .12, .09), M.p(e(9.08), so[0][1] + .05, .16)], .045, 8, gr, celda=M.C)
    for y in (9.2, 8.0, 7.25):
        M.caja(e(8.72) - .055, e(8.72) + .055, A(y), A(y) + .03, 0, .125, 'paint', p.var(gr, .8), 'ftblr')
    for y in (5.9, 4.4, 2.9, 1.4):
        M.caja(e(9.08) - .055, e(9.08) + .055, A(y), A(y) + .03, 0, .14, 'paint', p.var(gr, .8), 'ftblr')
    z.tubo(B, 'paint', [M.p(e(15.1), g(15) - .05, .50), M.p(e(15.1), g(15) - .22, .46), M.p(e(14.75), A(9.75), .10), M.p(e(14.7), A(9.55), .075), M.p(e(14.7), A(7.1), .075), M.p(e(14.7), A(6.98), .2)], .042, 8, gr, celda=M.C)
    s2 = sn                                                     # bajante del brazo, en la junta con el anexo
    q = lambda y, w, d=.17: N.p(d, y, w)  # noqa: E731
    z.tubo(B, 'paint', [q(A(6.35), .30), q(A(6.15), .28), q(A(5.62), .12), q(A(5.5), .085), q(_en(s2, .17) + .75, .085)], .042, 8, gr, celda=N.C)
    z.tubo(B, 'iron', [q(_en(s2, .17) + .78, .09), q(_en(s2, .17) + .10, .09), q(_en(s2, .17) + .05, .17)], .052, 8, (0.06, 0.065, 0.068, 1), celda=N.C)
    for y in (5.0, 3.6, 2.3, 1.2):
        N.caja(.17 - .055, .17 + .055, A(y), A(y) + .03, 0, .135, 'paint', p.var(gr, .8), 'ftblr')


def _canalon(B, linea, W, R=.078):
    """Canalón de media caña, abierto por arriba, con su reborde."""
    L = np.array(linea)
    a = np.linspace(math.pi, 2 * math.pi, 7)
    up = np.array((0, 1.0, 0))
    D = [W * math.cos(t) + up * math.sin(t) for t in a]
    for i in range(len(L) - 1):
        Q, N, T = [], [], []
        for d0, d1 in zip(D, D[1:]):
            q = [L[i] + d0 * R, L[i + 1] + d0 * R, L[i + 1] + d1 * R, L[i] + d1 * R]
            Q += [q, q[::-1]]
            N += [d0 + d1, -(d0 + d1)]
        z.quads(B, 'paint', Q, None, N, GRIS, 'vc')
    z.tubo(B, 'paint', [tuple(k + W * R) for k in L], .011, 5, GRIS)


def _vidriera(B, M, u, y, R, w):
    """Vidrio de colores apagados con emplomado de lazos, visto a contraluz desde fuera (foto 001)."""
    n = 32
    q = [M.p(u + R * math.cos(2 * math.pi * i / n), y + R * math.sin(2 * math.pi * i / n), w) for i in range(n)]
    b.malla(B, 'flat', q, [tuple(range(n))], [((k[0] - q[0][0]), k[1] - y) for k in q], (.085, .052, .026, .22), 'nb', celda=M.C)
    pb = (0.05, 0.048, 0.045, 1)
    for i in range(4):
        a = math.pi / 2 * i + .3
        for s in (1, -1):
            t = np.linspace(-1.9, 1.9, 9)
            c = (u + .55 * R * math.cos(a), y + .55 * R * math.sin(a))
            z.cinta_plana(B, M.fr, [(c[0] + s * .42 * R * math.cos(a + k), c[1] + .42 * R * math.sin(a + k)) for k in t], .009, w + .006, pb, M.C)
    z.cinta_plana(B, M.fr, [(u + .30 * R * math.cos(k), y + .30 * R * math.sin(k)) for k in np.linspace(0, 2 * math.pi, 15)], .009, w + .006, pb, M.C)
    z.cinta_plana(B, M.fr, [(u + .975 * R * math.cos(k), y + .975 * R * math.sin(k)) for k in np.linspace(0, 2 * math.pi, 25)], .022, w + .008, (.30, .10, .06, 1), M.C)


# ------------------------------------------------------------------------------------------------ sacristía
def sacristia(B, ctx):
    r = b.azar('iglesia sacristia')
    cal = ('alb_cal', p.BLANCA)
    X, Y = P(29.30, 10.23), P(CR['u1'], CR['vs'])
    ps = lambda v: 7.05 + .36 * (13.86 - v)  # noqa: E731
    yt = A(6.72)
    # sur, al callejón
    M = Muro(B, S1, Y, *cal)
    su = suelo_en(ctx, M)
    va = [(1.2, 2.15, H(1.75), H(3.0)), (3.9, 4.85, H(1.75), H(3.0)), (1.25, 2.1, H(4.65), H(5.75)), (3.95, 4.8, H(4.65), H(5.75))]
    for v in va:
        M.hueco(rect(*v))
    M.cierra(bajo(su), yt + .05)
    for i, v in enumerate(va):
        _ventana_reja(B, M, v, .30, tinte=p.BLANCA)
        M.caja(v[0] - .05, v[1] + .05, v[2] - .05, v[2] + .012, -.02, .05, 'alb_ladrillo', p.LAD_R, 'frltb')
        M.calca('alfeizar_a' if i % 2 else 'alfeizar_b', v[0] - .1, v[1] + .1, v[2] - .85, v[2] - .05, (.8, .75, .68, .8), .004)
    _zocalo(B, ctx, M, su, A(.55), tinte=p.BLANCA)
    # este, a la cuesta
    E = Muro(B, S0, S1, *cal)
    se = suelo_en(ctx, E)
    v = (1.15, 2.05, H(2.3), H(3.5))
    E.hueco(rect(*v))
    v0, v1 = p.loc(*S1)[1], p.loc(*S0)[1]
    E.cierra(bajo(se, .5), [(0, A(ps(v0) - .02)), (E.W, A(ps(v1) - .02))])
    _ventana_reja(B, E, v, .30, tinte=p.BLANCA)
    E.calca('alfeizar_b', v[0] - .1, v[1] + .1, v[2] - .85, v[2] - .05, (.8, .75, .68, .8), .004)
    _zocalo(B, ctx, E, se, A(.55), tinte=p.BLANCA)
    _coping(B, E, -.35, A(ps(v0 + .35) + .06), E.W + .05, A(ps(v1) + .06), r, discos=False, alto=.22)
    Muro(B, X, S0, *cal).cierra(A(1.2), A(ps(10.2) - .02))        # cierre norte, sobre el cuerpo bajo
    # tejado, con su remate contra la cabecera
    p.moldura(B, [S1, Y], [(0, yt, *cal), (.06, yt + .02, *cal), (.06, yt + .08, *cal), (.18, yt + .17, *cal), (.18, yt + .21, *cal), (.27, yt + .21, *cal), (.27, yt + .28, *cal), (0, yt + .35, *cal)], tapas=(True, False))
    q0, q1 = P(24.95, 13.86), P(31.12, 13.90)
    F = Faldon(q0, q1, A(7.05), .36)
    F.tejas(B, r)
    F.agua(B, [q1, q0, P(24.95, 10.2), P(31.18, 10.2)])
    p.lima(B, P3(29.3, 10.2, ps(10.2) + .06), P3(31.2, 10.2, ps(10.2) + .06), r)
    for a, c in ((S1, Y), (S0, S1)):
        p.colision(B, a, c, A(-3), A(7.2), 'plaster')
    p.colision(B, X, S0, A(1), A(8.2), 'plaster')
    # cuerpo bajo al este
    pb = lambda u: 2.10 + .33 * (31.5 - u)  # noqa: E731
    alt = lambda q, d=0.0: A(pb(p.loc(*q)[0]) - .02)  # noqa: E731
    an = [E4, E5, E6, S0]
    for i, (a, c) in enumerate(zip(an, an[1:])):
        M = Muro(B, a, c, *cal)
        sm = suelo_en(ctx, M, n=3)
        if i == 1:
            w = (M.W / 2 - .42, M.W / 2 + .42, H(-.35), H(.75))
            M.hueco(rect(*w))
        M.cierra(bajo(sm, .5), [(0, min(alt(c), A(2.05) if i else 99)), (M.W, min(alt(a), A(2.05) if i else 99))])
        if i == 1:
            _ventana_reja(B, M, w, .26, tinte=p.BLANCA)
            M.calca('alfeizar_a', w[0] - .1, w[1] + .1, w[2] - .8, w[2] - .03, (.8, .75, .68, .85), .004)
        _zocalo(B, ctx, M, sm, A(-.62), tinte=p.BLANCA)
        p.colision(B, a, c, A(-3.4), A(2.3), 'plaster')
        if i == 0:
            _coping(B, M, -.1, A(pb(31.0) + .05), M.W, A(pb(29.3) + .05), r, discos=False, alto=.16)
    for a, c in ((E5, E6), (E6, S0)):
        o = b.desplaza([a, c], .26)
        F = Faldon(o[1], o[0], A(2.08), .33)
        F.tejas(B, r)
    p.moldura(B, [E5, E6, S0], [(0, A(1.86), *cal), (.10, A(1.93), *cal), (.10, A(1.98), *cal), (.18, A(1.98), *cal), (.18, A(2.05), *cal), (0, A(2.1), *cal)], tapas=(True, False))
    o = b.desplaza([E5, E6, S0], .24)
    F = Faldon(o[1], o[0], A(2.08), .31)
    F.agua(B, [E4, o[0], o[1], X], modo='vc')
    F = Faldon(o[2], o[1], A(2.08), .33)
    F.agua(B, [o[1], o[2], X], modo='vc')
    p.lima(B, (o[1][0], A(2.14), o[1][1]), (X[0], A(2.85), X[1]), r)


# ------------------------------------------------------------------------------------------------ rincón de la cabecera
def rincon(B, ctx):
    an = ZONAS_SUELO[0]['anillo']
    if b.area(an) < 0:
        an = an[::-1]
    b.tapa(B, 'alb_adoquin_rojo', [an], ctx.suelo, paso=.8, normales=None)


def construir(B, ctx):
    fachada(B, ctx)
    torre(B, ctx)
    nave(B, ctx)
    n = {k: len(q.col) for k, q in B.buckets.items() if k[0] == 'alb_ladrillo'}
    crucero(B, ctx)
    brazo(B, ctx)
    for k, q in B.buckets.items():                              # la cabecera y el crucero van con la junta más blanca que la fachada (065)
        if k[0] == 'alb_ladrillo':
            c = np.array(q.col[n.get(k, 0):], float).reshape(-1, 4)
            q.col[n.get(k, 0):] = np.minimum(1.0, c * (1.0, 1.08, 1.17, 1.0)).ravel().tolist()
    anexo(B, ctx)
    sacristia(B, ctx)
    rincon(B, ctx)
    j.jardin(B, ctx)
    j.cables(B, ctx)
