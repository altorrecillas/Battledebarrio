"""La torre blanca en obras (7525203): el hito del mapa. Planta baja de obra en la que se entra y siete plantas con la pintura picada y parcheada, ribete rojo en los balcones, andamio colgado y red.

Hueco exacto del trazado: interior (−66…−56, 51…66) a 18,10 con 2,70 de alto; muros de medio metro en x = −66 (51…56,5 y 60…66), z = 51 (−66…−61), x = −56 (57…66) y x = −61 (59…63). Lo demás, abierto.
"""
import math

import numpy as np

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_viste as V
from . import cl_edif_comun as E
from .cl_edif_comun import t, flat, caja, quad, quad_h

REFS = ('7525203CF2472S',)
Y, TECHO = 18.10, 2.70
X0, X1, Z0, Z1 = -66.25, -55.75, 50.75, 66.20                     # caras de fuera
XT, ZT0, ZT1 = -53.5, 55.8, 60.4                                  # la torre de la escalera, que baja maciza hasta el suelo (en el trazado y en el Catastro llega a x −53,5)
F1 = Y + 3.05                                                     # suelo de la primera planta
PISO, N = 2.90, 6
CIMA = F1 + PISO * N
BLANCO, SUCIO, ROJO, CEM = '#e9e5db', '#dcd6c9', '#a5382c', '#b5afa2'
HORM = t('mp_hormigon', '#a39d90')
AMARILLO, NARANJA, OXIDO = '#c9a227', '#c0561f', '#7d4a30'


REMIENDO = ('#cfc9bc', '#d6cfc0', '#c6bfb1', '#ddd6c8')      # mortero seco: un punto más oscuro que la pared, no gris de cemento fresco


def declara(O):
    r = [(X0, Z0), (X1, Z0), (X1, ZT0), (XT, ZT0), (XT, ZT1), (X1, ZT1), (X1, Z1), (X0, Z1), (X0, 60.3), (-63.7, 60.3), (-63.7, 55.7), (X0, 55.7)]
    c = O.cuerpo('7525203_torre', r, det=0, base=F1, y=F1, alto=PISO * N, n=N, pb=PISO, piso=PISO, peto=.95, color=BLANCO, sucio=0, zoc=None, caras='', carp='#e8e6df', persiana='#e6e1d4', tinte_cub=(1.3, 1.25, 1.15, 1), choca=False)
    c.cara = {}
    for i in range(len(c.ring)):
        fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        c.cara[(round(fr.W[0]), round(fr.W[2]), round(fr.p(W / 2, 0)[0]), round(fr.p(W / 2, 0)[2]))] = (i, fr, W)
    cara = lambda nx, nz, x, z: min((v for k, v in c.cara.items() if k[:2] == (nx, nz)), key=lambda v: abs(v[1].p(v[2] / 2, 0)[0] - x) + abs(v[1].p(v[2] / 2, 0)[2] - z))  # noqa: E731
    sur, ne, se, tor, no, so = cara(0, 1, -61, Z1), cara(1, 0, X1, 53), cara(1, 0, X1, 63), cara(1, 0, XT, 58), cara(-1, 0, X0, 53), cara(-1, 0, X0, 63)
    nor, rec = cara(0, -1, -61, Z0), cara(-1, 0, -63.7, 58)
    c.caras_ = dict(sur=sur, ne=ne, se=se, torre=tor, no=no, so=so, norte=nor, rec=rec)
    H = []
    for pl in range(N):
        y = pl * PISO
        r = b.azar('torre', pl)
        # pisos a medio cambiar: unos con carpintería, otros con el hueco pelado o con plástico
        est = lambda: r.choice(('ok', 'ok', 'ok', 'pelado', 'plastico'))  # noqa: E731, B023
        for u in (2.6, 7.9):
            H.append((sur[0], u, *_h('b', 2.5, y + .03, 2.2, est())))
        H.append((se[0], 2.9, *_h('b', 2.2, y + .03, 2.2, est())))
        H.append((ne[0], 2.5, *_h('b', 2.2, y + .03, 2.2, est())))
        H.append((tor[0], 1.15, *_h('v', .62, y + 1.15, .95, 'ok')))
        H.append((tor[0], 3.45, *_h('v', .62, y + 1.15, .95, 'ok')))
        for q in (no, so):
            H += [(q[0], 1.35, *_h('v', 1.25, y + 1.0, 1.25, est())), (q[0], q[2] - 1.35, *_h('v', 1.25, y + 1.0, 1.25, est()))]
        H.append((rec[0], 2.3, *_h('v', .7, y + 1.2, .9, 'ok')))
        for u in (2.2, 5.2, 8.3):
            H.append((nor[0], u, *_h('v', 1.25 if u != 5.2 else .7, y + 1.0, 1.25, est())))
    c.extra = H
    O.luego(alzado, c, _ref='7525203')
    O.luego(bajo, c, _ref='7525203')
    O.luego(obra, c, _ref='7525203')
    return c


def _h(tipo, an, v0, alto, est):
    if est == 'pelado':
        return 'h', an, v0, alto, dict(fondo=.9, dentro='#77716a')
    if est == 'plastico':
        return 'h', an, v0, alto, dict(fondo=.10, dentro='#aebfc4')
    return tipo, an, v0, alto, {}


# ------------------------------------------------------------------------------------------------ de la primera planta para arriba
def alzado(O, c):
    B, Q = O.B, c.caras_
    _, sur, Ws = Q['sur']
    _, se, We = Q['se']
    _, ne, Wn = Q['ne']
    _, tor, Wt = Q['torre']
    bl, su = t('mp_enfoscado', BLANCO), t('mp_enfoscado', SUCIO)
    vu = 1.35
    for pl in range(N + 1):
        y = F1 + pl * PISO
        arriba = pl == N
        g = .24
        # losas corridas: la del sur da la vuelta a la esquina sureste; la del norte muere en la suya, con su pretil doblado
        for fr, a, e, k in ((sur, 0, Ws + vu, 'flr'), (se, -0, We, 'flr'), (ne, 0, Wn, 'flr')):
            caja(B, 'mp_enfoscado', fr, a, e, y - g, y + (.10 if arriba else 0), 0, vu, bl if pl % 2 else su, k)
            quad_h(B, 'mp_enfoscado', fr, a, e, y - g, 0, vu, t('mp_enfoscado', '#cfc9bb'), False)
            if pl < 2:
                quad_h(B, 'mp_hormigon', fr, a, e, y, 0, vu, HORM, True)
            caja(B, 'flat', fr, a, e, y - g - .002, y - g + .055, vu, vu + .012, flat(ROJO, .7), 'ftb', 'vc')      # ribete rojo del canto
        if arriba:
            continue
        for nombre, fr, a, e, lados in (('sur', sur, 0, Ws + vu, 'l'), ('se', se, -vu + .0, We, 'r'), ('ne', ne, 0, Wn, 'r')):
            r = b.azar('pretil', nombre, pl)
            if nombre == 'sur' and pl in (1, 4) or nombre == 'ne' and pl == 3:      # antepecho demolido: barandilla de obra de tablones
                _tablones(B, fr, a, e, y, vu, r)
                continue
            E.antepecho(B, fr, a, e, y, vu - .01, 'macizo', .98, BLANCO if r.random() < .6 else SUCIO, 0, ROJO, lados, vu - .02)
            for k in range(r.choice((0, 0, 1))):                                  # catas y remiendos del propio pretil
                u = r.uniform(a + .7, e - .7)
                E.parche(B, fr, u, y + .48, r.uniform(.5, 1.3), r.uniform(.35, .7), r.choice(REMIENDO), ('p', nombre, pl, k), vu - .005)
        # separación entre los dos pisos de la cara sur
        caja(B, 'mp_enfoscado', sur, Ws / 2 - .06, Ws / 2 + .06, y, y + PISO - g, 0, vu - .14, su, 'frl')
    # cuerpo de la escalera: impostas y dos franjas de ventanas con su hundido
    for pl in range(1, N + 1):
        y = F1 + pl * PISO
        caja(B, 'mp_enfoscado', tor, 0, Wt, y - .12, y, 0, .03, su, 'ftb', 'vc')
    caja(B, 'mp_enfoscado', tor, Wt / 2 - .28, Wt / 2 + .28, F1 + .2, CIMA + 2.6, 0, .07, bl, 'frlt')
    # casetón y cuarto del ascensor: lo más alto del mapa por este lado
    x0, x1, z0, z1 = -60.6, XT, ZT0, ZT1
    B.obox('mp_enfoscado', ((x0 + x1) / 2, CIMA, (z0 + z1) / 2), (x1 - x0, 3.1, z1 - z0), 0, bl, 'lm', 'frlkt')
    B.obox('mp_enfoscado', ((x0 + x1) / 2, CIMA + 3.1, (z0 + z1) / 2), (x1 - x0 + .5, .18, z1 - z0 + .5), 0, su, 'vc', 'frlktb')
    B.obox('flat', ((x0 + x1) / 2, CIMA + 3.1, (z0 + z1) / 2), (x1 - x0 + .53, .06, z1 - z0 + .53), 0, flat(ROJO, .7), 'vc', 'frlk')
    V.antena(B, -58.5, CIMA + 3.2, 57.0, 3.4, 'torre')
    O.ctx.prop('mp_andamio_4m', -57.6, 54.85, .02, y=CIMA + .01)                      # en la azotea, contra el casetón: se recorta desde la arena
    V.antena(B, -56.3, CIMA + 3.2, 59.6, 2.4, 'torre2')
    _pie_escalera(O)
    # pintura picada: remiendos, grietas y desconchones, más arriba donde pega la sal
    for nombre, n in (('sur', 5), ('se', 3), ('ne', 3), ('torre', 6), ('no', 5), ('so', 5), ('norte', 9), ('rec', 2)):
        _, fr, W = Q[nombre]
        r = b.azar('picado', nombre)
        for k in range(n):
            a, h = r.uniform(.6, 2.2), r.uniform(.5, 1.7)
            a = min(a, W * .7)
            u, v = r.uniform(a / 2 + .05, W - a / 2 - .05), F1 + .6 + (CIMA - F1 - 1.4) * (k + r.random()) / n
            hs = [q for q in c.extra if q[0] == Q[nombre][0]]
            if any(abs(u - q[1]) < q[3] / 2 + a / 2 + .03 and abs(v - F1 - q[4] - q[5] / 2) < q[5] / 2 + h / 2 + .03 for q in hs):
                h = min(h, .55)
                v = F1 + PISO * round((v - F1) / PISO) + (.35 if k % 2 else -.1)
                if v > CIMA - .3 or v < F1 + .3 or any(abs(u - q[1]) < q[3] / 2 + a / 2 and abs(v - F1 - q[4] - q[5] / 2) < q[5] / 2 + h / 2 for q in hs):
                    continue
            E.parche(B, fr, u, v, a, h, r.choice(REMIENDO), (nombre, k), .005)
        for k in range(max(2, n // 3)):
            K.calca(B, r.choice(('esquerda_a', 'escrostonat', 'xorro_a')), fr, r.uniform(.8, W - .8), r.uniform(F1 + 1, CIMA - 1), .009, 1.3, 1.0, r.uniform(.7, 1), trozo=0, espejo=r.random() < .5)


def _pie_escalera(O):
    """El arranque de la torre de la escalera: tres paños hasta el suelo, con el portal condenado, el cartel de la obra y los contadores de luz de obra."""
    B = O.B
    bl, zo = t('mp_enfoscado', BLANCO), t('mp_enfoscado', '#b9ad98')
    for k, (p, q) in enumerate((((X1, ZT0), (XT, ZT0)), ((XT, ZT0), (XT, ZT1)), ((XT, ZT1), (X1, ZT1)))):
        fr, W = b.marco(p, q)
        if fr.W[0] * ((p[0] + q[0]) / 2 - X1) + fr.W[2] * ((p[1] + q[1]) / 2 - (ZT0 + ZT1) / 2) < 0:
            fr, W = b.marco(q, p)
        S = [O.suelo(*[fr.p(u, 0, .25)[i] for i in (0, 2)]) for u in (0, W)]
        P = [(0, S[0] - .5), (W, S[1] - .5), (W, F1), (0, F1)]
        B.quad_uv('mp_enfoscado', [fr.p(*v, 0) for v in P], [(fr.u0 + v[0], v[1]) for v in P], bl, 'lm')
        C.col_quad(B, [fr.p(*v, 0) for v in P], 'plaster')
        v = [(0, S[0] - .5), (W, S[1] - .5), (W, S[1] + .55), (0, S[0] + .55)]       # zócalo de mortero
        B.quad_uv('mp_enfoscado', [fr.p(*c, .014) for c in v], [(fr.u0 + c[0], c[1]) for c in v], zo, 'lm')
        B.quad_uv('mp_enfoscado', [fr.p(0, S[0] + .55, .014), fr.p(W, S[1] + .55, .014), fr.p(W, S[1] + .55, 0), fr.p(0, S[0] + .55, 0)], [(0, 0), (W, 0), (W, .02), (0, .02)], zo, 'vc')
        K.calca(B, 'humitat', fr, W * .5, S[0] + .62, .018, min(W * .9, 2.4), .6, .7, trozo=0)
        if k != 1:
            E.parche(B, fr, W * .45, S[0] + 1.75, 1.1, .75, '#c2bcae', ('pie', k), .005)
            K.calca(B, 'xorro_a', fr, W * .6, F1 - .62, .009, 1.2, 1.1, .8, trozo=0)
            continue
        y = min(S) + .06
        caja(B, 'mp_hormigon', fr, .36, 1.62, y - .5, y + .02, 0, .32, HORM, 'frlt', 'vc')     # escalón y puerta de la escalera, de chapa, con su candado
        K.puerta_chapa(B, fr.sub(.50, y + .02, .10), .98, 2.10, '#7f8a86', clave='torre')
        caja(B, 'mp_enfoscado', fr, .34, 1.64, y + 2.16, y + 2.28, 0, .30, bl, 'frltb', 'vc')
        for v, g in ((.55, .07), (1.62, -.05)):                                       # dos tablas cruzadas: por aquí no se entra
            Q = [fr.p(.42, y + v - .07 - g, .125), fr.p(1.56, y + v - .07 + g, .125), fr.p(1.56, y + v + .07 + g, .125), fr.p(.42, y + v + .07 - g, .125)]
            B.quad_uv('mp_tabla', Q, [(0, 0), (1.14, 0), (1.14, .14), (0, .14)], t('mp_tabla', '#b08f5f'), 'vc')
            B.quad_uv('mp_tabla', [Q[3], Q[2], fr.p(1.56, y + v + .07 + g, .10), fr.p(.42, y + v + .07 - g, .10)], [(0, 0), (1.14, 0), (1.14, .03), (0, .03)], t('mp_tabla', '#8f7145'), 'vc')
            B.quad_uv('mp_tabla', [fr.p(.42, y + v - .07 - g, .10), fr.p(1.56, y + v - .07 + g, .10), Q[1], Q[0]], [(0, 0), (1.14, 0), (1.14, .03), (0, .03)], t('mp_tabla', '#6d5636'), 'vc')
        V.aplique(O, fr, .99, y + 2.52)
        f = fr.sub(1.92, y + 1.0, 0)
        K.bloque(B, 'flat', f, 0, 1.30, .05, .95, 0, .02, .004, flat('#e6e2d6', .5), 'v', 1, True, 1)
        V.letras(B, 'OBRES', f.sub(.17, .60, .022), .22, 0, '#a32a26', ancho=.96, res=2)
        V.letras(B, 'PROHIBIT EL PAS', f.sub(.11, .38, .022), .10, 0, '#2a2a2c', ancho=1.08, res=1)
        V.letras(B, 'A TOTA PERSONA ALIENA', f.sub(.11, .20, .022), .075, 0, '#2a2a2c', ancho=1.08, res=1)
        V.contadores(B, fr, 3.62, y + .85, 1, ('torre', 'obra'), .9)


def _tablones(B, fr, a, e, y, w, r):
    """Barandilla de obra: puntales de mordaza, pasamanos, intermedio y rodapié de tabla, con su malla naranja."""
    am, tb = flat(AMARILLO, .6), t('mp_tabla', '#a8875c')
    n = max(2, int((e - a) / 2.1 + .5))
    for i in range(n + 1):
        u = a + .06 + (e - a - .12) * i / n
        B.box_frame('flat', fr, u - .02, u + .02, y - .3, y + 1.08, w - .05, w - .01, am, 'vc', 'frlk')
    for v, h in ((1.0, .15), (.50, .12), (.02, .18)):
        m = max(1, int((e - a) / 2.9 + .5))
        for i in range(m):
            x0, x1 = a + (e - a) * i / m - .08, a + (e - a) * (i + 1) / m + .08
            z = w - .08 - .028 * (i % 2)
            d = r.uniform(-.02, .02)
            Q = [(x0, v - h / 2 + d), (x1, v - h / 2 - d), (x1, v + h / 2 - d), (x0, v + h / 2 + d)]
            for s, zz in ((1, z + .013), (-1, z - .013)):
                B.quad_uv('mp_tabla', [fr.p(p[0], y + p[1], zz) for p in Q][::s], [(p[0], p[1]) for p in Q][::s], t('mp_tabla', '#a8875c', r.uniform(.85, 1.1)), 'vc')
            B.quad_uv('mp_tabla', [fr.p(x0, y + Q[3][1], z + .013), fr.p(x1, y + Q[2][1], z + .013), fr.p(x1, y + Q[2][1], z - .013), fr.p(x0, y + Q[3][1], z - .013)], [(x0, 0), (x1, 0), (x1, .03), (x0, .03)], tb, 'vc')


# ------------------------------------------------------------------------------------------------ andamio colgado, red y bajante de escombro
def red(B, fr, u0, u1, v0, v1, w, col='#6f9c8a', clave=0, alfa=.3):
    """Malla de protección con bolsas de aire, cosida por arriba y suelta por abajo."""
    r = b.azar('red', clave)
    nu, nv = max(3, int((u1 - u0) / .9)), max(3, int((v1 - v0) / 1.45))
    f = [r.uniform(0, 6) for _ in range(4)]
    P, T = [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            s, q = i / nu, j / nv
            z = w + .22 * (1 - .7 * q) * math.sin(s * 9 + f[0]) + .10 * math.sin(q * 11 + s * 3 + f[1]) * math.sin(math.pi * s) + .05 * math.sin(s * 23 + f[2])
            P.append(fr.p(u0 + (u1 - u0) * s + .04 * math.sin(q * 7 + f[3]), v0 + (v1 - v0) * q - (.12 * math.sin(s * math.pi * 3) if j == 0 else 0), max(w - .12, z)))
            T.append((u0 + (u1 - u0) * s, v0 + (v1 - v0) * q))
    tris = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    b.malla(B, 'netting', P, tris, T, t('flat', col, 1, alfa), 'vc', True)


def obra(O, c):
    B, Q = O.B, c.caras_
    _, sur, Ws = Q['sur']
    _, ne, Wn = Q['ne']
    _, nor, Wo = Q['norte']
    vu = 1.35
    hi, am, ve = flat('#8d9092', .4), flat(AMARILLO, .55), flat('#4c6b57', .55)
    # la red: cuelga del pretil por la cara del mar (esquina noreste) y da la vuelta al norte
    red(B, ne, -.05, Wn + vu + .15, F1 + 2.2, CIMA + 1.0, vu + .16, clave='ne')
    red(B, nor, .2 - vu, 4.9, F1 + 3.2, CIMA + 1.0, .25, clave='n')
    B.tube('flat', [ne.p(-.1, CIMA + 1.0, vu + .14), ne.p(Wn + vu + .2, CIMA + 1.0, vu + .14)], .025, seg=5, color=hi)
    # andamio colgado en la cara sur: dos plataformas a distinta altura, con sus cables y los pescantes de la azotea
    for a, e, y in ((.35, 5.0, F1 + PISO * 3 + .35), (Ws - 4.5, Ws + .1, F1 + PISO * 1 + .9)):
        f = sur.sub(0, y, vu + .28)
        B.box_frame('mp_chapa', f, a, e, 0, .05, 0, .62, t('mp_chapa', '#a9adae'), 'vc', 'ftbk')
        for z in (.0, .62):
            for v in (.18, .55, 1.02):
                if z == 0 and v > .6:
                    continue
                B.box_frame('flat', f, a, e, v - .02, v + .02, z - .02, z + .02, am, 'vc', 'fktb')
            B.box_frame('flat', f, a, e, .05, .18, z - .008, z + .008, am, 'vc', 'fk')
            for i in range(5):
                u = a + .03 + (e - a - .06) * i / 4
                B.box_frame('flat', f, u - .018, u + .018, .05, 1.04 if z else .57, z - .018, z + .018, am, 'vc', 'frlk')
        for u in (a + .04, e - .04):                                               # estribos, motores y cables
            B.box_frame('flat', f, u - .025, u + .025, 0, 1.9, .27, .33, hi, 'vc', 'frlk')
            B.box_frame('flat', f, u - .11, u + .11, .72, 1.12, .33, .55, flat('#b5462c', .5), 'vc', 'frltbk')
            for z in (.26, .34):
                B.box_frame('flat', sur, u - .008, u + .008, y + 1.9, CIMA + 1.55, vu + .28 + z - .008, vu + .28 + z + .008, flat('#4a4c4e', .5), 'vc', 'frlk')
            g = sur.sub(u, CIMA + 1.5)
            B.box_frame('flat', g, -.05, .05, 0, .14, -3.4, vu + .75, flat(NARANJA, .6), 'vc', 'frltbk')
            B.box_frame('flat', g, -.04, .04, -1.5, 0, -1.0, -.92, flat(NARANJA, .6), 'vc', 'frlk')
            B.box_frame('mp_hormigon', g, -.3, .3, -1.45, -.95, -3.4, -2.8, HORM, 'vc', 'frltk')
        for k in range(3):                                                         # cubos y sacos en la plataforma
            u = a + .8 + k * 1.3
            B.cylinder('flat', f.p(u, .05, .3), .13, .28, 8, flat(('#2e2f31', '#b9b5aa', '#2f5f86')[k], .6), 'vc', (False, True), radius_top=.16)
    # bajante de escombro por el norte: tolvas encajadas, atadas, con la última recogida sobre la primera planta
    u = Wo - 1.9
    y = F1 + PISO * 4 + .6
    k = 0
    while y > F1 - 1.0:
        B.cylinder('flat', nor.p(u, y - 1.02, .42 + .03 * math.sin(k * 1.9)), .17, 1.02, 9, flat('#c77f22' if k % 4 else '#2b2c2e', .6), 'vc', (False, False), radius_top=.27, inner=k == 0)
        y -= .88
        k += 1
    for s in (-.24, .24):
        B.tube('flat', [nor.p(u + s, F1 + PISO * 4 + .8, .42), nor.p(u + s, F1 - .9, .42)], .008, seg=3, color=hi)


# ------------------------------------------------------------------------------------------------ planta baja de obra
MUROS = (((-66.0, 66.0), (-66.0, 60.0)), ((-66.0, 56.5), (-66.0, 51.0)), ((-66.25, 51.0), (-61.0, 51.0)), ((-56.0, 57.0), (-56.0, 66.0)), ((-61.0, 59.0), (-61.0, 63.0)),
         ((-61.0, 51.0), (-55.75, 51.0)), ((-56.0, 51.0), (-56.0, 57.0)))           # estas dos, cerradas: en las partidas de prueba del trazado solo se pasa por el oeste y por el sur
BOCAS = (((-65.75, 66.0), (-56.25, 66.0)), ((-66.0, 56.5), (-66.0, 60.0)))


def _rampas(O):
    """Zahorra compactada por dentro de las dos bocas: de la cota del patio a la solera en 2,6 m."""
    B = O.B
    xs, zs = np.arange(-66.0, -55.99, .5), np.arange(51.0, 66.01, .5)
    Z, X = np.meshgrid(zs, xs, indexing='ij')
    H = np.full(X.shape, -1.0)
    for (ax, az), (cx, cz) in BOCAS:
        d = np.array([cx - ax, cz - az])
        L2 = d @ d
        q = np.clip(((X - ax) * d[0] + (Z - az) * d[1]) / L2, 0, 1)
        px, pz = ax + q * d[0], az + q * d[1]
        D = np.hypot(X - px, Z - pz)
        n = np.array([(-61.0 if abs(d[0]) < .01 else (ax + cx) / 2) - (ax + cx) / 2, (58.5 if abs(d[1]) < .01 else (az + cz) / 2) - (az + cz) / 2])
        n = n / np.hypot(*n)
        fuera = np.array([[O.suelo(float(x) - n[0] * .45, float(z) - n[1] * .45) for x, z in zip(rx, rz)] for rx, rz in zip(px, pz)])
        s = np.clip(1 - D / 2.6, 0, 1)
        H = np.maximum(H, np.where(s > 0, Y + (fuera - Y) * s, -1))
    r = b.azar('zahorra')
    pts, idx = [], {}
    nz, nx = X.shape
    T = []

    def v(j, i):
        if (j, i) not in idx:
            borde = H[j, i] < 0 or H[j, i] < Y + .02
            idx[(j, i)] = len(pts)
            pts.append((float(X[j, i]), Y - .03 if borde else float(H[j, i]) + (r.uniform(-.015, .02) if 0 < j < nz - 1 and 0 < i < nx - 1 else .004), float(Z[j, i])))
        return idx[(j, i)]
    for j in range(nz - 1):
        for i in range(nx - 1):
            if H[j:j + 2, i:i + 2].max() > Y + .02:
                a, e, g, h = v(j, i), v(j, i + 1), v(j + 1, i + 1), v(j + 1, i)
                T += [(a, h, g), (a, g, e)]
    b.malla(B, 'mp_tierra', pts, T, [(p[0], -p[2]) for p in pts], t('mp_tierra', '#b7a283'), 'lm', True)


def bajo(O, c):
    B, ctx = O.B, O.ctx
    r = b.azar('torre', 'bajo')
    # solera fratasada a medias, con sus manchas, y el techo de forjado visto
    b.tapa(B, 'mp_hormigon', [[(-66, 51), (-56, 51), (-56, 66), (-66, 66)]], Y, HORM, 'lm', colision='concrete')
    b.tapa(B, 'mp_hormigon', [[(X0, Z0), (X1, Z0), (X1, Z1), (X0, Z1)]], Y + TECHO, t('mp_hormigon', '#8f8a7f'), 'lm', abajo=True, colision='concrete')
    _rampas(O)
    for p, q in (((X0, Z0), (X1, Z0)), ((X1, Z0), (X1, Z1)), ((X1, Z1), (X0, Z1)), ((X0, Z1), (X0, Z0))):       # canto del forjado, a la vista sobre las bocas
        fr, W = b.marco(p, q)
        quad(B, 'mp_hormigon', fr, 0, Y + TECHO, W, F1, -.01, t('mp_hormigon', '#a8a295'))      # 1 cm por dentro del canto enfoscado del forjado
        C.col_quad(B, [fr.p(0, Y + TECHO, 0), fr.p(W, Y + TECHO, 0), fr.p(W, F1 + 3, 0), fr.p(0, F1 + 3, 0)], 'concrete')
    # viguetas y bovedillas: nervios cada 70 cm de este a oeste
    for k, z in enumerate(np.arange(51.9, 65.6, .70)):
        for x0, x1 in ((-65.75, -61.2), (-60.8, -56.25)):
            B.box_frame('mp_hormigon', _mx(x0, z), 0, x1 - x0, Y + TECHO - .035, Y + TECHO, -.06, .06, t('mp_hormigon', '#9a9488', r.uniform(.9, 1.08)), 'vc', 'fkb')
    # jácenas: por fuera de los huecos cuelgan 0; el techo limpio es de 2,70, así que van embebidas y solo se marca el encofrado
    for x in (-61.0,):
        B.box_frame('mp_hormigon', _mz(x, 51.25), 0, 14.7, Y + TECHO - .05, Y + TECHO, -.28, .28, t('mp_hormigon', '#a39d91'), 'lm', 'fkb')
    # muros: bloque a medio enfoscar, con rozas, pilares vistos y cantos de verdad
    for k, (p, q) in enumerate(MUROS):
        _muro_obra(O, p, q, k)
    _encofrado(O, r)
    _ferralla(O, r)
    _instalacion(O, r)
    _acopios(O, r)
    ctx.audio['indoor'].append(dict(min=[-66.0, Y - .1, 51.0], max=[-56.0, Y + TECHO, 66.0]))
    for z in (55.0, 62.0):                                                         # regletas de obra: de día apenas cuentan, pero dan el interior
        K.tubo_techo(B, C.marco_xz((-63.4, z), (0, 1), Y + TECHO - .16), 1.24, .35, tubos=1)
        ctx.luz(-63.4, Y + TECHO - .3, z, (.95, .97, 1.0), 5.0, 7.0, solo_noche=False)


def _mx(x, z):
    return C.marco_xz((x, z), (1, 0))


def _mz(x, z):
    return C.marco_xz((x, z), (0, 1))


def _pilar(O, x, z, a, r, h=TECHO):
    """Pilar de hormigón con las marcas del encofrado y los cantos matados."""
    B = O.B
    f = C.marco_xz((x, z), (1, 0), Y)
    col = t('mp_hormigon', '#aaa498', r.uniform(.94, 1.05))
    K.bloque(B, 'mp_hormigon', f, -a / 2, a / 2, -.1, h, -a / 2, a / 2, .018, col, 'v', 1, False, 9)
    for v in (.62, 1.24, 1.86, 2.48):
        for k in range(4):
            g = [C.marco_xz((x, z), d, Y) for d in ((1, 0), (0, 1), (-1, 0), (0, -1))][k]
            B.box_frame('mp_hormigon', g, -a / 2 + .02, a / 2 - .02, v - .006, v + .006, a / 2, a / 2 + .003, E.osc(col, .8), 'vc', 'f')
    B.collider_obox([x, Y - .1, z], [a, h + .1, a], 0.0, 'concrete')


def _muro_obra(O, p, q, k):
    """Muro de medio metro: dos hojas. Por dentro, bloque de hormigón con la junta vista hasta media altura y el resto enfoscado a maestra; por fuera, la fachada picada."""
    B = O.B
    r = b.azar('muro_obra', k)
    L = math.dist(p, q)
    fr = C.marco_xz(p, (q[0] - p[0], q[1] - p[1]), Y)
    fr.u0 = r.uniform(0, 3)
    g, h = .25, TECHO
    for s in (0, 1):
        f = fr.sub(0, 0, g) if s == 0 else C.reves(fr, L, -g)
        W = f.W
        fuera = k != 4 and ((p[0] + q[0]) / 2 + W[0] * 2 - (-61)) * W[0] > 4.5 or k != 4 and ((p[1] + q[1]) / 2 + W[2] * 2 - 58.5) * W[2] > 7.0
        base = t('mp_enfoscado', SUCIO if fuera else '#b7b1a3')
        n = max(1, int(L / 3))
        b.muro(B, 'mp_enfoscado', f, L, -.45 if fuera else -.05, h, (), base, 'lm', None)
        C.col_muro(B, f, L, [(0, -.5), (L, -.5), (L, h), (0, h)], sup='concrete')
        if fuera:
            for i in range(n + 1):
                E.parche(B, f, r.uniform(.6, L - .6), r.uniform(.5, 2.1), r.uniform(.7, 1.9), r.uniform(.5, 1.2), r.choice(REMIENDO), ('mf', k, i), .006)
            E.K.calca(B, 'humitat', f, L / 2, .9, .012, min(L - .2, 2.2), .6, .7, trozo=0)
            continue
        # paño de bloque a la vista: hiladas de 20 con la junta hundida, en escalera al final de lo enfoscado
        a = 0.25
        hil = 12 if k != 4 else 8
        s = b.azar('hiladas', k, r.uniform(0, 1))
        medio = L * s.uniform(.45, .75)
        for j in range(hil):
            medio += s.choice((-.2, -.2, 0, .2, .2))                              # lo enfoscado avanza o se retira un bloque o medio por hilada
            x1 = min(L - .1, a + .2 * round(max(.8, medio - a + s.choice((0, 0, .2))) / .2) if k != 4 else L - .1)
            x = a
            while x + .2 < x1:
                e = min(x1, x + (.20 if j % 2 and x == a else .40))                 # en las hiladas pares empieza medio bloque
                B.box_frame('mp_hormigon', f, x + .006, e - .006, j * .205 + .006, (j + 1) * .205 - .006, 0, .012, t('mp_hormigon', '#a9a395', r.uniform(.95, 1.05)), 'vc', 'ftrl' if e - x > .3 else 'f')
                x = e
        for i in range(max(1, int(L / 2.2))):                                      # rozas con su tubo corrugado y la caja
            u = r.uniform(.5, L - .5)
            v = r.uniform(1.1, 1.5)
            B.box_frame('flat', f, u - .035, u + .035, v, h, .013, .015, flat('#6d675d', .95), 'vc', 'f')
            B.tube('flat', [f.p(u, v, .02), f.p(u + .008, v + .6, .022), f.p(u - .006, h, .02)], .012, seg=5, color=flat(r.choice(('#2f4b6b', '#2b2c2e', '#8a8f45')), .6))
            B.box_frame('flat', f, u - .06, u + .06, v - .12, v, .012, .03, flat('#c3bfb4', .6), 'vc', 'frltb')
            K.calca(B, 'esquitx', f, u, .14, .016, 1.2, .28, .8, trozo=0)
    for s, x in ((0, 0.0), (1, L)):                                                # cantos: pilar visto de 50 × 30
        P = [fr.p(x, -.45, -g), fr.p(x, -.45, g), fr.p(x, h, g), fr.p(x, h, -g)]
        B.quad_uv('mp_hormigon', P if s == 0 else P[::-1], [(0, 0), (.5, 0), (.5, h), (0, h)], t('mp_hormigon', '#aaa498'), 'lm')
        C.col_quad(B, P, 'concrete')
        for z, d in ((g, 1), (-g, -1)):
            x0, x1 = (0, .505) if s == 0 else (L - .505, L)                      # tapa entero el testero de 50 del muro que llega de lado, que está en este mismo plano
            B.box_frame('mp_hormigon', fr, x0, x1, -.05, h, z - .012 if d > 0 else z - .005, z + .005 if d > 0 else z + .012, t('mp_hormigon', '#aaa498'), 'lm', ('f' if d > 0 else 'k') + 'lr')   # 5 mm por fuera del enfoscado: en el mismo plano parpadean


def _encofrado(O, r):
    """Por fuera, contra los dos tabiques que cierran las bocas de la calle: paneles de encofrar apoyados, cada uno con su canto amarillo."""
    B = O.B
    for (x, z, d), us in (((-55.74, 51.3, (0, 1)), (.9, 1.45, 2.02, 2.56)), ((-61.0, 50.74, (1, 0)), (.7, 1.28))):
        for k, u in enumerate(us):
            px, pz = x + d[0] * u, z + d[1] * u
            n = (d[1], -d[0])
            y = float(O.suelo(px + n[0] * .3, pz + n[1] * .3)) - .02
            a, h, sale = .5, r.uniform(2.1, 2.35), r.uniform(.22, .32)
            # tabla de tres capas con su canto amarillo, apoyada con algo de caída
            q = lambda s_, v, w: (px + d[0] * s_ + n[0] * (.03 + sale * (1 - v / h) + w), y + v, pz + d[1] * s_ + n[1] * (.03 + sale * (1 - v / h) + w))  # noqa: E731, B023
            col = t('mp_tabla', '#c99a3e', r.uniform(.8, 1.1))
            P = [q(0, 0, .027), q(a, 0, .027), q(a, h, .027), q(0, h, .027)]
            B.quad_uv('mp_tabla', P[::-1], [(h, 0), (h, a), (0, a), (0, 0)], col, 'vc')
            for s0, s1 in ((0, 0), (a, a)):
                P = [q(s0, 0, 0), q(s0, 0, .027), q(s0, h, .027), q(s0, h, 0)]
                B.quad_uv('mp_tabla', P, [(0, 0), (.03, 0), (.03, h), (0, h)], col, 'vc')
                B.quad_uv('mp_tabla', P[::-1], [(0, h), (.03, h), (.03, 0), (0, 0)], col, 'vc')
            P = [q(0, h, 0), q(a, h, 0), q(a, h, .027), q(0, h, .027)]
            B.quad_uv('mp_tabla', P, [(0, 0), (a, 0), (a, .03), (0, .03)], col, 'vc')
            B.quad_uv('mp_tabla', P[::-1], [(0, .03), (a, .03), (a, 0), (0, 0)], col, 'vc')


def _ferralla(O, r):
    """Esperas de los pilares, mazos de redondos en el suelo junto a los muros y un mallazo apoyado."""
    B = O.B
    ox = flat(OXIDO, .8)
    for n, (x, z, d, L) in enumerate(((-65.35, 61.0, (0, 1), 4.4), (-61.42, 59.6, (0, 1), 3.0))):
        f = C.marco_xz((x, z), d, Y)
        for k in range(9):
            w, v = (k % 4) * .034 - .05 + r.uniform(-.008, .008), .014 + (k // 4) * .026
            u0 = r.uniform(-.12, .12)
            B.tube('flat', [f.p(u0, v, w), f.p(u0 + L / 2, v + .002, w + r.uniform(-.015, .015)), f.p(u0 + L, v, w)], .010, seg=4, color=ox)
        for u in (.5, L - .6):
            B.box_frame('flat', f, u, u + .012, 0, .09, -.075, .075, flat('#3a3a3c', .6), 'vc', 'frltk')
    # mallazo de 15 × 15 apoyado en el muro norte
    f = C.marco_xz((-65.4, 51.42), (1, 0), Y)
    f = E.Frame(f.O, f.U, (0, math.cos(.10), -math.sin(.10)), (0, math.sin(.10), math.cos(.10)))
    for u in np.arange(0, 2.01, .15):
        B.box_frame('flat', f, u - .003, u + .003, 0, 2.3, 0, .006, ox, 'vc', 'fkrl'[:2])
    for v in np.arange(.05, 2.3, .15):
        B.box_frame('flat', f, 0, 2.0, v - .003, v + .003, .006, .012, ox, 'vc', 'fk')


def _puntal(O, x, z, r, h=TECHO, col='#a5402b'):
    """Puntal telescópico con su placa, la rosca y el pasador. Delgado y pegado a muros y pilares: no corta el paso."""
    B = O.B
    c, hi = flat(col, .6, r.uniform(.8, 1.1)), flat('#8f9294', .45)
    for v in (0, h - .008):
        B.obox('flat', (x, Y + v, z), (.13, .008, .13), r.uniform(0, 1.5), hi, 'vc', 'frlktb')
    m = r.uniform(1.45, 1.7)
    B.cylinder('flat', (x, Y, z), .030, m, 8, c, 'vc', (False, True))
    B.cylinder('flat', (x, Y + m - .12, z), .040, .13, 8, hi, 'vc', (True, True))
    B.cylinder('flat', (x, Y + m, z), .022, h - m, 7, hi, 'vc', (False, False))
    a = r.uniform(0, 3)
    B.tube('flat', [(x - .07 * math.cos(a), Y + m + .05, z - .07 * math.sin(a)), (x + .07 * math.cos(a), Y + m + .05, z + .07 * math.sin(a))], .007, seg=4, color=hi)


def _instalacion(O, r):
    """Puntales bajo la jácena, sopandas, cables colgando, cuadro de obra y bajante nueva."""
    B = O.B
    for x, z in ((-61.38, 59.2), (-60.62, 59.3), (-61.38, 62.8), (-60.62, 62.7), (-65.55, 65.6), (-56.45, 65.5), (-56.45, 57.3), (-65.55, 56.2), (-61.3, 51.45), (-56.4, 61.5), (-65.55, 53.6)):
        _puntal(O, x, z, r)
    for z0, z1, x in ((58.6, 63.4, -61.38), (58.6, 63.4, -60.62)):
        B.box_frame('mp_tabla', _mz(x, z0), 0, z1 - z0, Y + TECHO - .12, Y + TECHO - .05, -.05, .05, t('mp_tabla', '#b58f45'), 'vc', 'frlkb')
    ne = flat('#232426', .6)
    for k, (a, e) in enumerate((((-65.6, 52.0), (-61.3, 55.6)), ((-61.3, 55.6), (-56.5, 58.2)), ((-60.7, 63.5), (-56.6, 64.6)), ((-65.5, 64.8), (-61.2, 63.1)))):
        P = []
        for i in range(7):
            s = i / 6
            P.append((a[0] + (e[0] - a[0]) * s, Y + TECHO - .06 - .20 * math.sin(math.pi * s) * (1 + .4 * (k % 2)), a[1] + (e[1] - a[1]) * s))
        B.tube('flat', P, .011, seg=5, color=ne if k % 2 else flat('#b06a1f', .6))
    for x, z, L in ((-64.2, 57.0, .55), (-58.2, 54.2, .7), (-58.9, 62.3, .5)):       # bombillas de obra con su casquillo
        y = Y + TECHO
        B.tube('flat', [(x, y, z), (x + .01, y - L * .5, z), (x, y - L, z)], .004, seg=3, color=ne)
        B.cylinder('flat', (x, y - L - .06, z), .018, .06, 6, ne, 'vc', (True, True))
        B.cylinder('emit', (x, y - L - .15, z), .016, .09, 14, (1.0, .82, .55, .05), 'nb', (True, False), radius_top=.03)
    # cuadro provisional en el muro de dentro
    q = E.Frame((-60.735, Y, 61.9), (0, 0, -1), (0, 1, 0), (1, 0, 0))
    K.bloque(B, 'flat', q, 0, .62, 1.0, 1.75, 0, .20, .012, flat('#c9b23a', .5), 'v', 1, True, 2)
    B.box_frame('flat', q, .05, .57, 1.06, 1.69, .20, .206, flat('#3b3f42', .35), 'vc', 'frltb')
    for i in range(4):
        B.cylinder('flat', q.p(.12 + .125 * i, 1.16, .206), .036, .035, 8, flat(('#a32f2a', '#2f5f9a', '#2f5f9a', '#a32f2a')[i], .5), 'vc', (False, True), axis=q.W)
    K.rotulo(B, 'risc', q, .31, 1.50, .209, .16, .145, trozo=9, dorso=False)
    B.tube('flat', [q.p(.3, 1.0, .08), q.p(.32, .5, .10), q.p(.5, .03, .16), q.p(1.2, .012, .22)], .014, seg=5, color=ne)
    V.bajante(B, E.Frame((-56.27, 0, 63.2), (0, 0, 1), (0, 1, 0), (-1, 0, 0)), 0, Y, Y + TECHO, '#8a8f92', .07, .055, mancha=False)


def _acopios(O, r):
    """Pegado a los muros: sacos, palé, hormigonera, carretilla, tablones, cubos. Nada que corte el paso ni sirva de cobertura nueva (menos de 60 cm del muro)."""
    B, ctx = O.B, O.ctx
    for pid, x, z, yaw, esc in (('cement_sacks_01', -65.15, 54.8, 1.571, .85), ('cable_reel_01', -56.72, 64.9, .3, .55), ('toolbox_01', -60.5, 60.9, 1.2, 1.0), ('extinguisher_01', -56.42, 58.0, -1.571, 1.0), ('ladder_wood_01', -61.55, 51.5, 0.0, 1.0)):
        ctx.prop(pid, x, z, yaw, y=Y, escala=esc)
    f = C.marco_xz((-65.6, 61.2), (0, 1), Y)
    for k in range(6):                                                             # tablones de encofrar apilados contra el muro
        a = r.uniform(-.05, .08)
        B.box_frame('mp_tabla', f, a, a + 3.4 + r.uniform(-.2, .2), .10 + .03 * k, .127 + .03 * k, -.14 + r.uniform(-.01, .01), .09, t('mp_tabla', '#c0933f', r.uniform(.75, 1.1)), 'vc', 'frltk')
    for x, z, col, h in ((-60.3, 62.6, '#2c2d2f', .30), (-60.35, 62.15, '#2f5f86', .26), (-64.9, 52.0, '#c9c5ba', .34), (-64.5, 51.75, '#2c2d2f', .28)):
        B.cylinder('flat', (x, Y, z), .12, h, 10, flat(col, .6), 'vc', (False, False), radius_top=.15, inner=True)
        B.cylinder('mp_hormigon', (x, Y + h * .7, z), .138, .004, 10, HORM, 'vc', (False, True))
    for k in range(9):                                                             # cascotes y polvo de yeso en los rincones
        x, z = r.choice(((-65.3, 59.0), (-56.9, 60.5), (-61.5, 64.0), (-64.8, 51.7)))
        x, z, s = x + r.uniform(-.35, .35), z + r.uniform(-.5, .5), r.uniform(.04, .11)
        B.obox('mp_hormigon', (x, Y - .01, z), (s * 1.6, s, s * 1.2), r.uniform(0, 3), t('mp_hormigon', r.choice(('#b9b3a5', '#a9623f', '#8f897c'))), 'vc', 'frlkt')
    for x, z, n, a in ((-64.0, 58.5, 'taca', 1.6), (-58.3, 59.5, 'esquitx', 2.0), (-63.0, 54.0, 'taca', 2.0), (-59.0, 64.2, 'papers', 1.6)):
        K.calca_suelo(B, n, x, Y + .003, z, r.uniform(0, 6), ancho=a, alto=a * .8, fuerza=.8)
