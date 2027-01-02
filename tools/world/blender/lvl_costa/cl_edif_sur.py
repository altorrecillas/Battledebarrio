"""Los tres bloques altos de la punta, que cierran la vista desde la arena: el lineal del testero tostado (7323809), la media luna de barandillas azules (7323810) y la esquina curva de los toldos naranja (7323801)."""
import math

from . import base as b
from . import cl_edif_comun as E
from .cl_edif_comun import t, flat, caja, quad, quad_h


def declara(O):
    _lineal(O)
    _luna(O)
    _curva(O)


def _caras(c, minimo=2.5):
    """Aristas de más de `minimo` metros: (índice, ancho, normal)."""
    n = len(c.ring)
    for i in range(n):
        p, q = c.ring[i], c.ring[(i + 1) % n]
        W = math.dist(p, q)
        if W >= minimo:
            yield i, W, ((q[1] - p[1]) / W, -(q[0] - p[0]) / W)


def _lineal(O):
    bl, to, tu = '#f0ece2', '#c9a27a', '#4aa3a6'
    c = O.cuerpo('7323809_lineal', [(-71.1, 207.7), (-63.0, 200.9), (-37.3, 233.4), (-46.2, 239.5)], det=2, y=18.6, alto=16.7, n=6, pb=3.0, piso=2.74, peto=.9, color=to, caras='', sucio=0, carp='#e9e6dc', persiana='#e9e2d0', choca=False)
    i = O.cerca(c, (-50.1, 217.1))[0]
    E.viviendas(O, c, i, 4.7, (0, 1, 2, 3, 4, 5), 2.4, 1.1)
    j = O.cerca(c, (-67.0, 204.3))[0]
    O.hueco(c, j, [2.6, 7.6], 'v', 1.2, pisos=(1, 2, 3, 4, 5))

    def viste(O):
        E.galeria(O, c, i, [(0, 0)], (1, 2, 3, 4, 5), 1.9, 'vidrio', 1.0, '#8fc9c9', canto=bl, losa=.24, separa=4.7, sep_col=bl, toldos=.5, toldo_col=tu, vida=.45, det=2, lados='lrx')
        E.alero(O, c, [i], 2.1, .22, bl, c.alero + .1)
        fr, W = O.pano(c, j)
        caja(O.B, 'mp_enfoscado', fr, W / 2 - .5, W / 2 + .5, c.y, c.cima + .6, 0, .25, t('mp_enfoscado', bl), 'frlt')
        for x, z in ((-62.0, 210.5), (-53.0, 221.0), (-44.5, 231.5)):
            E.caseton(O, c, x, z, 4.0, 3.5, 2.6, -.88, bl)
        E.trastos(O, c, 4, 2, 2)
    O.luego(viste, _ref='7323809')


def _luna(O):
    ho, az = '#cfc8ba', '#27406b'
    R = [(-2.6, 226.4), (-4.8, 233.5), (-5.2, 236.0), (-6.2, 240.8), (-7.6, 248.1), (-8.0, 258.1), (-18.7, 254.1), (-16.4, 244.3), (-14.9, 238.9), (-14.2, 232.0), (-13.5, 221.7)]
    c = O.cuerpo('7323810_luna', R, det=2, y=17.6, alto=18.6, n=7, pb=2.9, piso=2.62, peto=.8, color=ho, caras='', sucio=0, carp='#dfe1df', persiana='#e6e2d6', choca=False)
    for i, W, n in _caras(c, 4.0):
        if n[0] > .2 or n[1] < -.5:
            k = max(1, int(W / 4.0))
            O.hueco(c, i, [W * (q + .4) / k for q in range(k)], 'b', 2.1, pisos=tuple(range(0, 7)))
            O.hueco(c, i, [W * (q + .86) / k for q in range(k)], 'v', .7, pisos=tuple(range(0, 7)))

    def viste(O):
        B = O.B
        for i, W, n in _caras(c, 4.0):
            if n[0] > .2 or n[1] < -.5:
                E.galeria(O, c, i, [(.02, -.02)], tuple(range(1, 7)), 1.5, 'barrotes', 1.0, az, canto='#ded8cb', losa=.26, separa=4.2, sep_col='#ded8cb', toldos=.3, toldo_col='#3f66a0', rayas='#e9e6dc', vida=.4, det=2)
        # escalera en zigzag por el testero del norte
        i = O.cerca(c, (-8.0, 224.0))[0]
        fr, W = O.pano(c, i)
        a, e = W * .30, W * .70
        for pl in range(0, 7):
            y = O.piso(c, pl)
            caja(B, 'mp_hormigon', fr, a - .9, e + .9, y - .16, y, 1.5, 3.1, t('mp_hormigon', '#b9b2a4'), 'flrtbk', 'vc')
            if pl < 6:
                h = O.piso(c, pl + 1) - y
                s0, s1 = (a, e) if pl % 2 == 0 else (e, a)
                P = [(s0, y), (s1, y + h)]
                for w in (3.05, 1.55):
                    Q = [fr.p(P[0][0], P[0][1] - .25, w), fr.p(P[1][0], P[1][1] - .25, w), fr.p(P[1][0], P[1][1] + .9, w), fr.p(P[0][0], P[0][1] + .9, w)]
                    for q in (Q, Q[::-1]):
                        B.quad_uv('mp_enfoscado', q, [(0, 0), (4, 0), (4, 1), (0, 1)], t('mp_enfoscado', '#ded8cb'), 'vc')
                Q = [fr.p(P[0][0], P[0][1], 3.05), fr.p(P[1][0], P[1][1], 3.05), fr.p(P[1][0], P[1][1], 1.55), fr.p(P[0][0], P[0][1], 1.55)]
                for q in (Q, Q[::-1]):
                    B.quad_uv('mp_hormigon', q, [(0, 0), (4, 0), (4, 1.5), (0, 1.5)], t('mp_hormigon', '#a9a294'), 'vc')
        for u in (a - .8, e + .8):
            caja(B, 'mp_hormigon', fr, u - .12, u + .12, c.y - 1, c.cima, 2.9, 3.1, t('mp_hormigon', '#b9b2a4'), 'frlk')
        E.caseton(O, c, -11.0, 240.0, 4.0, 5.0, 2.8)
        E.trastos(O, c, 4, 2, 2)
    O.luego(viste, _ref='7323810')


def _curva(O):
    to, cr, na = '#cfae82', '#f0e6cf', '#d98436'
    R = [(39.2, 261.5), (23.7, 262.7), (17.9, 261.4), (13.0, 259.6), (9.8, 256.6), (8.1, 251.0), (9.0, 246.5), (14.4, 231.8), (31.7, 235.3), (35.5, 237.5), (37.8, 240.6), (38.6, 243.1), (41.9, 260.8)]
    c = O.cuerpo('7323801_curva', R, det=2, y=17.0, alto=17.4, n=6, pb=3.4, piso=2.8, peto=.9, color=to, caras='', sucio=0, carp='#efe9da', persiana='#e9dfc8', choca=False)
    cs = [(i, W) for i, W, n in _caras(c, 2.2) if n[0] > .25 or n[1] < -.2 or (n[0] < -.3 and n[1] < .5)]
    for i, W in cs:
        k = max(1, int(W / 4.4))
        O.hueco(c, i, [W * (q + .5) / k for q in range(k)], 'b', min(2.2, W - .8), pisos=(1, 2, 3, 4, 5))
        O.hueco(c, i, [W * (q + .5) / k for q in range(k)], 'h', min(3.2, W - .5), 2.7, (0,), 0, fondo=1.8, dentro='#8f8574')      # soportal

    def viste(O):
        for i, W in cs:
            E.galeria(O, c, i, [(0, 0)], (1, 2, 3, 4, 5), 1.35, 'balaustre', .95, cr, canto=cr, losa=.24, separa=4.4 if W > 6 else 0, sep_col=cr, toldos=.5, toldo_col=na, vida=.4, det=2, lados='')
        for z, x in ((249.0, 20.0), (253.0, 33.0)):
            E.caseton(O, c, x, z, 5.0, 4.0, 2.7, 0, cr)
        E.trastos(O, c, 4, 2, 2)
    O.luego(viste, _ref='7323801')
