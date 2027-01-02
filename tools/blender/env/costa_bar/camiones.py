"""Camión de lona (8,0 y 6,0 m) y grúa de auxilio. La cabina es la del camión de la plaza (tools/world/miami_platja/vehiculos/furgones.py)."""
import os
import sys

import numpy as np

from costa_veh import piezas as Z
from costa_veh import solidos as S
from costa_veh.malla import Malla, mr, mt

from . import plan as A
from .formas import Col, E, F, L, azar, caja, de_coches, hojas, lamina, rejilla, torno, tubo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'world', 'miami_platja', 'vehiculos'))
import furgones as V                                                                # noqa: E402

pi = np.pi
FRENTE = -4.0


def cabina(nivel, frente=FRENTE):
    """(malla, y de la trasera de la cabina)."""
    s, M, _ = V.mezcla(nivel)
    M = V.recorta(M, V.CORTE, fuera=('escape', 'bisagra', 'piloto_int'))
    M.tr = [t for t in M.tr if t['et'] != 'placa']
    k, dy = V.CAB, frente + 2.12 * V.CAB
    M.mueve(np.diag([k, k, k, 1.0])).mueve(mt(0, dy, 0))
    y0 = V.CORTE * k + dy
    an = np.radians(np.linspace(-62, 242, (40, 22, 14)[nivel]))
    O = np.stack([np.cos(an) * 2.2, np.full(len(an), V.CORTE), .95 + np.sin(an) * 2.2], 1)
    D = np.stack([-np.cos(an), np.zeros(len(an)), -np.sin(an)], 1)
    Q, ok = s.rayo(O, D)
    Q = Q[ok] * k + [0, dy, 0]
    M.suma(S.lamina(Q, V.u_suelta, normal=(0, 1, 0), mat='paint', et='trasera'))
    M.suma(S.lamina(Q - [0, .03, 0], 'negro', normal=(0, -1, 0), et='forro'))
    return de_coches(M), y0, s


def eje_atras(nivel, ye, s, x1=1.055, R=.385):
    M = Malla()
    for sg in (1, -1):
        for x, nv in ((x1, min(2, nivel + 1)), (x1 - .28, 2)):
            q = de_coches(Z.rueda(R, .225, .235, s.llanta, nv)).mueve(mr('x', 35 + 60 * sg))
            for t in q.tr:
                t['P'][:, 2] = np.maximum(t['P'][:, 2], -R + .004)
            if sg < 0:
                q.mueve(mr('z', 180))
            M.suma(q.mueve(mt(sg * x, ye, R - .004)))
        t_ = np.radians(np.linspace(12, 168, (11, 7, 4)[nivel]))
        r = R + .085
        X = lambda x, r_=r: np.stack([np.full(len(t_), x), ye + r_ * np.cos(t_), R + r_ * np.sin(t_)], 1)            # noqa: E731
        M.suma(S.cinta(X(sg * .62), X(sg * 1.215), L('plast_osc'), normal=lambda P: P - [0, ye, R], et='paso'))
        M.suma(S.cinta(X(sg * .62, r - .012), X(sg * 1.215, r - .012), L('negro'), normal=lambda P: [0, ye, R] - P, et='paso'))
        M.suma(S.cinta(X(sg * 1.215, r), X(sg * 1.215, r - .045), L('plast_osc'), normal=(sg, 0, 0), et='paso'))
        M.suma(caja((.56, .012, .40), (sg * .92, ye + r * np.cos(t_[0]) + .01, .44), L('goma'), r=0, et='faldilla'))
    M.suma(tubo([(-.8, ye, R), (.8, ye, R)], .07, (8, 6, 4)[nivel], L('plast_osc'), et='bastidor'))
    return M.suma(caja((.32, .36, .34), (0, ye, R), L('plast_osc'), r=.06, nivel=nivel, et='bastidor'))


def bastidor(nivel, y0, y1, K):
    M = Malla()
    for sg in (-1, 1):
        M.suma(K((.08, y1 - y0 + .5, .19), (sg * .42, (y0 + y1 - .5) / 2, .74), L('plast_osc'), et='bastidor'))
    for y in np.linspace(y0 + .2, y1 - .1, 5 if nivel < 2 else 2):
        M.suma(K((.84, .07, .12), (0, y, .74), L('plast_osc'), et='bastidor'))
    return M


def pilotos(nivel, y, z, K):
    M = Malla()
    M.suma(K((2.36, .10, .13), (0, y - .05, z - .24), L('plast_osc'), .015, 'defensa'))
    for sg in (-1, 1):
        M.suma(K((.06, .06, .34), (sg * .5, y - .09, z - .06), L('plast_osc')))
        M.suma(K((.40, .05, .15), (sg * .98, y - .035, z), L('negro'), et='luz'))
        for x, q, w in ((1.105, 'rojo', .11), (.985, 'ambar', .10), (.868, 'blanco', .09)):
            M.suma(K((w, .02, .105), (sg * x, y - .007, z), L(q), et='luz'))
        M.suma(K((.17, .008, .045), (sg * .92, y + .003, z - .24), L('rojo'), et='luz'))
    return M


def _K(nivel):
    return lambda d, c, q, r=.008, et='', mat='comun', sin=(): caja(d, c, q, mat=mat, r=r, nivel=nivel if r > .004 else 1, et=et, sin=sin)


# ------------------------------------------------------------------------------------------------ camión de lona
def camion(nivel, largo=8.0):
    K = _K(nivel)
    fr = -largo / 2
    M, y0, s = cabina(nivel, fr)
    y1, z0, z1 = largo / 2 - .06, 1.00, 3.20
    a = y0 + .10
    W = 1.235
    ye = y1 - (1.55 if largo > 7 else 1.05)
    n0 = nivel == 0
    galv = lambda e: F('galva', largo=e)                                                                              # noqa: E731
    # piso, techo y pared de delante
    M.suma(K((2 * W - .03, y1 - a, .15), (0, (a + y1) / 2, z0 + .03), galv(1), .010, 'piso'))
    M.suma(K((2 * W - .02, y1 - a, .05), (0, (a + y1) / 2, z1 - .025), F('chapa', largo=1, v0=.35, v1=.95), .022, 'techo', 'chapa'))
    M.suma(K((2 * W - .05, .05, z1 - z0 - .1), (0, a + .025, (z0 + z1) / 2), F('chapa', v0=.3, v1=.99, alto=(z0, z1)), .012, 'testero', 'chapa'))
    for sg in (-1, 1):                                                                            # largueros, pilares y guía de la cortina
        M.suma(K((.05, y1 - a, .11), (sg * (W - .03), (a + y1) / 2, z1 - .07), galv(1), .010, 'marco'))
        for y in (a + .05, y1 - .05):
            M.suma(K((.10, .10, z1 - z0), (sg * (W - .05), y, (z0 + z1) / 2), galv(2), .014, 'marco'))
    # cortinas: lona tensada entre cinchas, que se hunde entre una y otra y ondea abajo
    nc = int(round((y1 - a) / .62))
    ys = np.linspace(a + .12, y1 - .12, nc + 1)
    r_ = azar('cortina', int(largo))
    for sg in (-1, 1):
        fase = r_.uniform(0, 6, nc)
        suelta = 1 if sg > 0 else -1                                                              # una esquina de atrás, desatada y doblada

        def f(u, v, sg=sg, fase=fase):
            y = ys[0] + (ys[-1] - ys[0]) * u
            t = u * nc
            i = np.minimum(t.astype(int), nc - 1)
            g = t - i
            hondo = np.sin(g * pi)
            x = W + .004 - .020 * hondo * (.5 + .5 * np.sin(v * pi)) + .012 * np.sin(g * 4 * pi + fase[i]) * (1 - v) ** 2 * hondo
            z = z0 - .06 + (z1 - .06 - z0 + .06) * v
            if suelta == sg:
                q = np.clip((u - .84) / .16, 0, 1) * np.clip(1 - v / .34, 0, 1)
                x, z = x + .20 * q * (1.4 - q), z + .30 * q ** 1.4
            return np.stack([sg * x, y, z], 1)
        nu, nv = ((nc * 8, 8), (nc * 3, 3), (nc, 1))[nivel]
        M.suma(rejilla(f, nu, nv, lambda u, v, P, sg=sg: np.stack([P[:, 1] / 4 * 1.0 + .31 * sg, 1 - (.02 + .97 * v)], 1), mat='chapa', et='cortina', fuera=(sg, 0, 0)))
        if sg == suelta:
            M.suma(rejilla(f, nu // 2, nv, lambda u, v, P: A.muestra('plast_claro', len(P)), et='cortina', fuera=(-sg, 0, 0)))
        if nivel < 2:
            for i, y in enumerate(ys[:-1] if sg == suelta else ys):                              # cinchas con su tensor
                M.suma(K((.006, .046, z1 - z0 - .10), (sg * (W + .007), y, (z0 + z1) / 2 - .05), L('negro'), 0, 'cincha'))
                M.suma(K((.024, .060, .13), (sg * (W + .014), y, z0 + .10), L('acero'), .006 if n0 else 0, 'cincha'))
                if n0:
                    M.suma(K((.012, .040, .10), (sg * (W + .030), y, z0 + .13), L('plast_osc'), 0, 'menudo').mueve(mt(0, 0, 0)))
                    M.suma(tubo([(sg * (W + .008), y, z0 + .05), (sg * (W + .004), y + .01, z0 - .05), (sg * (W - .03), y + .02, z0 - .07)], .005, 4, L('acero'), et='menudo', arriba=(0, 1, 0)))
            for y in np.linspace(a + .3, y1 - .3, 4 if largo > 7 else 3):
                M.suma(K((.012, .10, .038), (sg * (W - .002), y, z0 - .005), L('ambar'), 0, 'luz'))
    # puertas de atrás con sus barras
    M.suma(K((2 * W - .04, .05, z1 - z0 - .06), (0, y1 - .01, (z0 + z1) / 2), F('chapa', alto=(z0, z1)), .012, 'puertas', 'chapa'))
    yb = y1 + .016
    M.suma(lamina([(-.008, yb, z0 + .05), (.008, yb, z0 + .05), (.008, yb, z1 - .05), (-.008, yb, z1 - .05)], L('goma'), (0, 1, 0), et='junta'))
    if nivel < 2:
        for x in (-.85, -.22, .22, .85):
            M.suma(tubo([(x, yb + .020, z0 + .02), (x, yb + .020, z1 - .03)], .0135, 6 if n0 else 4, L('acero'), et='barra', arriba=(1, 0, 0)))
            for z in (z0 + .14, 1.80, 2.45, z1 - .14) if n0 else ():
                M.suma(K((.075, .034, .045), (x, yb + .010, z), L('acero'), .006, 'menudo'))
            M.suma(K((.30, .020, .030), (x + (.15 if x < 0 and x > -.5 or x > .5 else -.15), yb + .036, 1.62), L('acero'), .006, 'barra'))
        for sg in (-1, 1):
            for z in np.linspace(z0 + .3, z1 - .28, 4):
                M.suma(K((.16, .022, .060), (sg * 1.155, yb + .002, z), L('acero'), .005, 'menudo'))
        M.suma(rejilla(lambda u, v: np.stack([-1.13 + 2.26 * u, np.full(len(u), yb + .004), z0 + .04 + v * .10], 1), 8, 1, lambda u, v, P: A.uv('rojiblanco', np.abs((u * 8) % 2 - 1), v), fuera=(0, 1, 0), et='cinta'))
    M.suma(bastidor(nivel, y0, y1, K)).suma(eje_atras(nivel, ye, s)).suma(pilotos(nivel, y1 + .05, .78, K))
    b = ye - .55
    f0 = y0 + .25
    if b - f0 > .5:
        for sg in (-1, 1):                                                                        # defensas laterales, depósito y cajón
            for z in (.48, .76):
                M.suma(K((.035, b - f0, .095), (sg * 1.16, (b + f0) / 2, z), galv(1), .010, 'defensa'))
            for y in (f0 + .15, b - .15):
                M.suma(K((.05, .05, .50), (sg * 1.12, y, .70), L('plast_osc'), .008, 'defensa'))
        M.suma(K((.42, min(.82, b - f0 - .2), .40), (.80, f0 + .52, .64), L('acero'), .05, 'deposito'))
        M.suma(K((.42, .55, .40), (-.80, f0 + .42, .64), L('plast_gris'), .012, 'deposito'))
    if nivel < 2:
        def sitio(r):
            q = r.random()
            if q < .6:
                return (r.uniform(-1.1, 1.1), r.uniform(a, y1), z1 + .001), (0, 0, 1)
            if q < .8:
                sg = r.choice((-1, 1))
                return (sg * (W + .006), r.uniform(a + .2, y1 - 1.2), r.uniform(1.0, 2.8)), (sg, 0, 0)
            return (r.uniform(-1.1, 1.1), yb + .002, r.uniform(1.1, 2.8)), (0, 1, 0)
        M.suma(hojas(80 if n0 else 24, sitio, f'camion{largo}'))
    return M


def col_cabina(C, fr, y0):
    C.perfil([(fr + .04, .34), (fr + .02, .78), (fr + .10, 1.20), (y0, 1.20), (y0, .34)], -1.10, 1.10)
    C.perfil([(fr + .10, 1.20), (fr + .34, 1.34), (fr + .98, 2.02), (fr + 1.35, 2.20), (y0, 2.20), (y0, 1.20)], -.99, .99)
    return C


def col_camion(largo=8.0):
    fr = -largo / 2
    y0 = V.CORTE * V.CAB + fr + 2.12 * V.CAB
    y1 = largo / 2 - .06
    C = col_cabina(Col(), fr, y0)
    C.caja((-1.235, y0 + .10, .94), (1.235, y1 + .02, 3.20))
    C.caja((-.5, y0, .62), (.5, y1, .94))
    ye = y1 - (1.55 if largo > 7 else 1.05)
    if ye - .55 - y0 > .8:
        C.caja((-1.17, y0 + .28, .42), (1.17, ye - .6, .94))
    for sg in (-1, 1):
        for y, x in ((ye, .66), (fr + 2.12 * V.CAB - 1.42 * V.CAB + .0, .78)):
            p, q = sorted((sg * x, sg * 1.18))
            C.caja((p, y - .36, 0), (q, y + .36, .94 if y == ye else .40))
    C.caja((-1.18, y1 - .05, .47), (1.18, y1 + .05, .86))
    return C


# ------------------------------------------------------------------------------------------------ grúa de auxilio
def grua(nivel):
    K = _K(nivel)
    fr, largo = -3.85, 7.7
    M, y0, s = cabina(nivel, fr)
    n0 = nivel == 0
    galv = lambda e: F('galva', largo=e)                                                                              # noqa: E731
    y1, ye, W = 3.30, 1.95, 1.235
    c0, c1, z0, z1 = y0 + .95, y1, 1.02, 2.02                                                    # taquillas de los costados, detrás de la pluma
    M.suma(K((2 * W - .02, y1 - y0 - .12, .12), (0, (y0 + y1) / 2 + .06, .96), F('damero', largo=1), .010, 'piso'))
    for sg in (-1, 1):
        xc = sg * (W - .29)
        M.suma(K((.58, c1 - c0, z1 - z0), (xc, (c0 + c1) / 2, (z0 + z1) / 2), F('chapa', v0=.25, v1=.98, alto=(z0, z1)), .020, 'taquilla', 'chapa'))
        M.suma(K((.60, c1 - c0 + .02, .035), (xc, (c0 + c1) / 2, z1 + .01), F('damero', largo=1), .008, 'taquilla'))
        bajo = [(c0, .58), (ye - .56, .58), (ye - .46, .80), (ye - .30, .99), (ye + .30, .99), (ye + .46, .80), (ye + .56, .58), (c1, .58), (c1, z0 + .01), (c0, z0 + .01)]       # faldón
        M.suma(lamina([(sg * W, y, z) for y, z in bajo], F('chapa', v0=.02, v1=.30, alto=(.58, 1.03)), (sg, 0, 0), mat='chapa', et='faldon'))
        pu = [(c0 + .08, c0 + 1.02), (c0 + 1.12, c0 + 2.02), (c0 + 2.12, c1 - .08)]
        for a, b in pu:                                                                          # persianas de aluminio
            M.suma(K((.02, b - a + .06, z1 - z0 - .10), (sg * (W + .002), (a + b) / 2, (z0 + z1) / 2), L('plast_osc'), 0, 'persiana'))
            nl = (15, 7, 0)[nivel]
            h = (z1 - z0 - .16) / max(nl, 1)
            for i in range(nl):
                M.suma(K((.022, b - a, h * .86), (sg * (W + .010), (a + b) / 2, z0 + .08 + (i + .5) * h), galv(1), .007 if n0 else 0, 'persiana'))
            if nl == 0:
                M.suma(K((.03, b - a, z1 - z0 - .16), (sg * (W + .005), (a + b) / 2, (z0 + z1) / 2), galv(1), 0, 'persiana'))
            M.suma(K((.03, .30, .028), (sg * (W + .028), (a + b) / 2, z0 + .17), L('plast_osc'), .008 if n0 else 0, 'menudo'))
        M.suma(rejilla(lambda u, v, sg=sg: np.stack([np.full(len(u), sg * (W + .004)), c0 + (c1 - c0) * u, .88 + .11 * v], 1), 12 if nivel < 2 else 6, 1, lambda u, v, P: A.uv('avispa', np.abs((u * 12) % 2 - 1), v) if nivel < 2 else A.muestra('amarillo', len(P)), fuera=(sg, 0, 0), et='cinta'))
        if nivel < 2:                                                                            # pasamanos y foco de trabajo
            M.suma(tubo([(sg * 1.16, c0 + .1, z1), (sg * 1.16, c0 + .1, z1 + .26), (sg * 1.16, c1 - .1, z1 + .26), (sg * 1.16, c1 - .1, z1)], .017, 7 if n0 else 4, L('acero'), et='barra', arriba=(1, 0, 0)))
            M.suma(K((.16, .09, .12), (sg * 1.02, c1 - .1, z1 + .36), L('negro'), .02, 'foco'))
            M.suma(lamina([(sg * 1.02 + x, c1 - .053, z1 + .36 + z) for x, z in ((-.06, -.045), (.06, -.045), (.06, .045), (-.06, .045))], L('cromo'), (0, 1, 0), et='foco'))
    # cama central hundida con la rueda de repuesto, cadenas y cabrestante
    M.suma(K((.62, .52, .40), (0, c0 + .4, 1.24), L('plast_osc'), .03, 'cabrestante'))
    M.suma(torno([(.20, -.26), (.20, -.23), (.11, -.22), (.11, .22), (.20, .23), (.20, .26), (.001, .26)] if nivel < 2 else [(.17, -.25), (.17, .25)], (16, 10, 6)[nivel], L('acero'), et='cabrestante').mueve(mt(0, c0 + .42, 1.62) @ mr('y', 90)))
    if n0:
        for i in range(9):
            a = np.linspace(0, 2 * pi, 11)[:-1]
            M.suma(tubo(np.stack([np.full(10, -.19 + i * .047), c0 + .42 + .128 * np.cos(a), 1.62 + .128 * np.sin(a)], 1), .020, 4, L('plast_gris'), cierra=True, arriba=(1, 0, 0), et='cabrestante'))
    # pluma: columna detrás de la cabina y dos brazos plegados hacia atrás por encima de las taquillas
    yc = y0 + .46
    pint = F('chapa', largo=1, v0=.35, v1=.9)
    M.suma(K((.95, .62, .34), (0, yc, 1.19), L('plast_osc'), .03, 'pluma'))
    M.suma(torno([(.235, 1.34), (.235, 1.50), None, (.20, 1.50), (.17, 2.34), None, (.17, 2.34), (.001, 2.35)], (22, 12, 7)[nivel], L('plast_gris'), et='pluma').mueve(mt(0, yc, 0)))
    M.suma(K((.46, .46, .44), (0, yc, 2.52), F('chapa', v0=.4, v1=.8), .05, 'pluma', 'chapa'))
    p0, p1, p2 = np.array([0, yc - .02, 2.66]), np.array([0, c1 - .10, 2.96]), np.array([0, yc + .55, 2.44])

    def brazo(p, q, w, h, e=.0):
        d = q - p
        l_ = np.linalg.norm(d)
        an = np.degrees(np.arctan2(d[2], d[1]))
        m = mt(*((p + q) / 2)) @ mr('x', an)
        return K((w, l_, h), (e, 0, 0), pint, .022, 'pluma', 'chapa').mueve(m)
    M.suma(brazo(p0, p1, .20, .30))
    M.suma(brazo(p1 - [0, .0, .20], p2, .16, .22))
    M.suma(K((.26, .34, .50), (0, c1 - .05, 2.86), L('plast_osc'), .05, 'pluma'))
    for p, q, r in (((.0, yc + .16, 2.30), (.0, yc + 1.55, 2.60), .062), ((.155, c1 - .15, 2.98), (.155, c1 - 1.55, 2.80), .050)):       # cilindros
        p, q = np.array(p), np.array(q)
        m = p + (q - p) * .58
        M.suma(tubo([p, m], r, (12, 8, 5)[nivel], L('plast_gris'), et='pluma', tapa=True))
        M.suma(tubo([m, q], r * .55, (10, 6, 4)[nivel], L('cromo'), et='pluma'))
    if nivel < 2:                                                                                # latiguillos, gancho y patas
        for i in range(4 if n0 else 2):
            x = -.15 - .018 * i
            M.suma(tubo([(x, yc + .1, 2.2 + .03 * i), (x - .02, yc + .30, 2.72), (x, yc + 1.2, 2.84), (x, c1 - .7, 3.02), (x + .02, c1 + .06, 3.00 - .02 * i), (x, c1 - .5, 2.66), (x, yc + 1.6, 2.52)], .010, 5 if n0 else 3, L('goma'), et='menudo'))
        M.suma(tubo([(0, yc + .62, 2.34), (0, yc + .62, 2.12)], .030, 8 if n0 else 5, L('amarillo'), tapa=True, et='gancho'))
        M.suma(tubo([(0, yc + .62, 2.12), (0, yc + .64, 2.06), (0, yc + .69, 2.00), (0, yc + .65, 1.93), (0, yc + .58, 1.95), (0, yc + .565, 1.99)], [.014, .017, .020, .020, .015, .008], 7 if n0 else 4, L('acero'), et='gancho', arriba=(1, 0, 0), tapa=True))
    for sg in (-1, 1):                                                                            # patas estabilizadoras recogidas
        M.suma(K((.13, .15, .74), (sg * 1.12, yc, 1.00), F('chapa', largo=2, v0=.3, v1=.6), .012, 'pata', 'chapa'))
        M.suma(tubo([(sg * 1.12, yc, .64), (sg * 1.12, yc, .47)], .036, (10, 6, 4)[nivel], L('cromo'), et='pata'))
        M.suma(torno([(.105, .43), (.105, .46), (.05, .475)], (14, 8, 6)[nivel], L('plast_osc'), et='pata').mueve(mt(sg * 1.12, yc, 0)))
        if nivel < 2:
            M.suma(rejilla(lambda u, v, sg=sg: np.stack([np.full(len(u), sg * 1.1875), yc - .06 + .12 * u, .70 + .60 * v], 1), 1, 2, lambda u, v, P: A.uv('avispa', u * .5, np.abs((v * 2) % 2 - 1)), fuera=(sg, 0, 0), et='cinta'))
    # puente de luces sobre la cabina
    zc = 2.245
    yl = y0 - .42
    M.suma(K((1.42, .24, .05), (0, yl, zc), L('plast_osc'), .012, 'luces'))
    for x in (-.55, -.28, .28, .55):
        M.suma(K((.25, .20, .105), (x, yl, zc + .075), L('ambar_luz' if abs(x) > .4 else 'ambar'), .030, 'luces'))
    M.suma(K((.26, .16, .08), (0, yl, zc + .06), L('blanco'), .020, 'luces'))
    # cola: cruz de arrastre recogida, tablero a franjas y ganchos
    yb = y1 + .02
    M.suma(K((2.40, .05, .42), (0, y1 + .005, 1.20), L('plast_osc'), .010, 'cola'))
    M.suma(rejilla(lambda u, v: np.stack([-1.17 + 2.34 * u, np.full(len(u), y1 + .034), 1.02 + .36 * v], 1), 7, 1, lambda u, v, P: A.uv('avispa', np.abs((u * 7) % 2 - 1), v), fuera=(0, 1, 0), et='cinta'))
    M.suma(K((.24, .95, .20), (0, yb + .22, .52), L('plast_osc'), .02, 'cruz').mueve(mt(0, 0, 0)))
    M.suma(K((1.70, .16, .15), (0, yb + .60, .40), F('chapa', largo=0, v0=.05, v1=.3), .018, 'cruz', 'chapa'))
    for sg in (-1, 1):
        M.suma(K((.34, .46, .05), (sg * .70, yb + .36, .31), L('acero'), .010, 'cruz'))
        M.suma(K((.05, .30, .16), (sg * .86, yb + .42, .40), L('acero'), .010, 'cruz'))
        if n0:                                                                                    # cadena colgando
            for i in range(11):
                t = i / 10
                x, z = sg * (.95 - .25 * t), .98 - .34 * np.sin(t * pi) - .25 * t
                a = np.linspace(0, 2 * pi, 7)[:-1]
                o = np.stack([.018 * np.cos(a), 0 * a, .028 * np.sin(a)], 1) @ mr('z', 90 * (i % 2) + 10)[:3, :3].T
                M.suma(tubo(o + [x, y1 + .06, z], .0055, 4, L('acero'), cierra=True, arriba=(.3, 1, .2), et='menudo'))
    M.suma(bastidor(nivel, y0, y1, K)).suma(eje_atras(nivel, ye, s)).suma(pilotos(nivel, y1 + .07, .80, K))
    M.suma(K((.44, .78, .40), (.78, y0 + 1.30, .70), L('acero'), .05, 'deposito'))
    if nivel < 2:                                                                                # conos sobre una taquilla
        for i in range(3):
            M.suma(torno([(.13, 0), (.13, .02), (.095, .03), (.03, .42), (.022, .43)] if i == 2 else [(.13, 0), (.13, .02), (.10, .03), (.09, .08)], (16, 8, 6)[nivel], L('naranja'), et='cono').mueve(mt(-.95, c0 + .35, z1 + .03 + .055 * i)))
        M.suma(torno([(.072, .18), (.050, .30)], (16, 8, 6)[nivel], L('blanco'), et='cono').mueve(mt(-.95, c0 + .35, z1 + .143)))

        def sitio(r):
            sg = r.choice((-1, 1))
            if r.random() < .6:
                return (sg * r.uniform(.72, 1.2), r.uniform(c0, c1), z1 + .029), (0, 0, 1)
            return (sg * (W + .026), r.uniform(c0 + .1, c1 - .1), r.uniform(1.1, 1.9)), (sg, 0, .1)
        M.suma(hojas(50 if n0 else 16, sitio, 'grua'))
    return M


def col_grua():
    fr = -3.85
    y0 = V.CORTE * V.CAB + fr + 2.12 * V.CAB
    y1, yc, c0 = 3.30, y0 + .46, y0 + .95
    C = col_cabina(Col(), fr, y0)
    for sg in (-1, 1):
        p, q = sorted((sg * .655, sg * 1.25))
        C.caja((p, c0, .58), (q, y1, 2.04))
        p, q = sorted((sg * .66, sg * 1.18))
        C.caja((p, 1.95 - .36, 0), (q, 1.95 + .36, .60))
        C.caja((p + .12 * (sg > 0), -2.72, 0), (q - .12 * (sg < 0), -2.0, .40))
        C.caja((sg * 1.12 - .07, yc - .08, .44), (sg * 1.12 + .07, yc + .08, 1.38))
    C.caja((-.66, y0 + .05, .90), (.66, y1 + .03, 1.06)).caja((-1.23, y0 + .05, .90), (1.23, c0, 1.03))
    C.caja((-.48, yc - .31, 1.03), (.48, yc + .31, 1.36)).caja((-.23, yc - .23, 1.36), (.23, yc + .23, 2.75))
    C.caja((-.31, c0 + .14, 1.05), (.31, c0 + .66, 1.82))
    C.perfil([(yc + .2, 2.30), (y1 + .1, 2.62), (y1 + .1, 3.12), (yc, 2.83)], -.13, .13)
    C.caja((-.71, y0 - .54, 2.2), (.71, y0 - .30, 2.38)).caja((-1.2, y1 - .05, .50), (1.2, y1 + .10, 1.42))
    C.caja((-.86, y1 + .12, .28), (.86, y1 + .70, .50))
    return C
