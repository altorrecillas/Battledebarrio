"""Las casas y los bloques de la avenida del Mar vestidos por encima de pz_edif_avenida.py: tiendas con su fondo detrás de la luna, cornisas, recercos, bajantes,
balcones con vida, y lo que se cuelga y se pega en las tapias que dan a las aceras. Lo llama pz_v_avenida.py.

Nada de aquí choca ni añade coberturas: lo que queda a menos de 2,2 m del suelo no sale más de 25 cm de la pared.
El gasto va por donde se juega: primero la esquina de Tortosa (casa de la esquina y bloque), luego los dos bloques de la bajada y por último las casas.
"""
import math

import numpy as np

import fotometria as F

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_paleta as P
from . import pz_tapias as T
from . import pz_v_oeste as TI
from . import pz_viste as V

CREMA, VERDE, ROJO, AZUL = '#efe6d2', '#4b6a5e', '#8a4438', '#4a6a85'
COLOR_GELAT = ('#e8c9a0', '#6a4632', '#e7a3a8', '#cfe0b8', '#f0e6c8', '#c96a6a', '#b7d3dc')


def hueco(O, c, punto, tipos='y'):
    o = V.pano(O, c, punto)
    return o, min((h for h in o.H if h.tipo in tipos), key=lambda h: abs((h.u0 + h.u1) / 2 - o.u))


# ------------------------------------------------------------------------------------------------ tiendas
def t_gelats(O, fr, h):
    """Heladería: vitrina con cubetas, carta en la pared del fondo y lámparas de globo."""
    B = O.B
    f, a, alto = TI.cuarto(O, fr, h, 2.3, '#dfeae4', (1, .97, .92, 1), lumenes=1500, K_=3300)
    m, c = P.azulejo('#7fb0a6')
    K.lamina(B, m, f, -a, a, .0, 1.15, -2.28, c, None, 'vc', 1.4)
    TI.mostra(B, f, -a + .15, a - .15, -1.15, -.45, .92, 'mp_chapa', P.chapa('#e9e4d6')[1], '#f2efe6')
    r = b.azar('gelats 607')
    n = max(3, int((2 * a - .5) / .42))
    for i in range(n):                                         # cubetas: un montón de color por sabor
        u0, u1 = -a + .22 + (2 * a - .44) * i / n, -a + .22 + (2 * a - .44) * (i + 1) / n
        col = K.liso(COLOR_GELAT[i % 7], .55)
        for w0, w1 in ((-1.10, -.80), (-.78, -.50)):
            v = 1.02 + r.uniform(0, .05)
            K.caja(B, f, u0 + .02, u1 - .02, .96, v, w0, w1, col, 'ft')
    K.vidrio(B, f, -a + .15, a - .15, .96, 1.30, -.44, .10)
    TI.flat(B, f, -a + .15, a - .15, 1.30, 1.325, -1.15, -.43, TI.CROMO, 'ftb', 1.6)
    K.rotulo(B, 'gelats', f, a * .45, 1.85, -2.26, .70, .98, dorso=False)
    for u in (-a * .55, a * .05):
        K.genero(B, 'postals', f, u, 1.80, -2.26, .8, .6)
    TI.hoja(B, fr, h, 0)


def t_platja(O, fr, h):
    """La otra luna de la esquina: toallas colgadas y flotadores."""
    B = O.B
    f, a, alto = TI.cuarto(O, fr, h, 1.9, '#efe2c4', lumenes=1100, K_=3300)
    n = max(3, int(2 * a / .78))
    for i in range(n):
        u = -a + 2 * a * (i + .5) / n
        K.genero(B, f'tovallola_{i % 6}', f, u, 1.35, -.55 - .5 * (i % 2), .70, 1.35, .9, (.92, .92, .92))
    K.genero(B, 'palla', f, -a * .5, .42, -.50, 1.0, .7)
    K.genero(B, 'vimet', f, a * .45, .42, -.50, 1.1, .7)


def tiendas(O):
    B, ctx = O.B, O.ctx
    c = V.cuerpo(O, '6920607CF2462S_part1')
    o, h = hueco(O, c, (31.35, 54.0))
    t_gelats(O, o.fr, h)
    V.toldo(B, o.fr, h.u0 - .15, h.u1 + .08, h.v1 + .16, 'gelats', (ROJO, '#e6dcc2'), 1.15, luz=.03)
    v = min((k for k in o.H if k.u0 > h.u1), key=lambda k: k.u0, default=None)                      # el rótulo, centrado en el paño que queda hasta el hueco de al lado
    u = (h.u1 + .10 + (v.u0 if v else h.u1 + 1.5)) / 2
    an = min(1.30, (v.u0 if v else h.u1 + 1.5) - h.u1 - .22)
    K.cajon_rotulo(B, 'congelador', o.fr, u, h.v1 - .30, .12, .25, ancho=an, alto=an * .495)
    if ctx.noche:
        F.rotulo(ctx, o.fr.p(u, h.v1 - .30, .2), o.fr.W, an, an * .5, col=(1.0, .72, .74), luminancia=130)
    if v:                                                      # el local de al lado, vacío
        K.rotulo(B, 'lloguer', o.fr, (v.u0 + v.u1) / 2 - .45, (v.v0 + v.v1) / 2 + .25, -.155, .95, .66, dorso=False)
        K.genero(B, 'carto', o.fr, (v.u0 + v.u1) / 2 + .75, v.v0 + .85, -.160, .9, 1.1, .9, (.55, .5, .45))
    o, h = hueco(O, c, (35.6, 46.95))
    t_platja(O, o.fr, h)
    V.toldo(B, o.fr, h.u0 - .2, h.u1 + .2, h.v1 + .16, 'gelats2', (ROJO, '#e6dcc2'), 1.0, luz=.03)
    c = V.cuerpo(O, '6919208CF2461N_part5')
    o, h = hueco(O, c, (-3.0, 50.1))
    TI.t_fruiteria(O, o.fr, h)
    C.cartel(B, o.fr, 'f_sindria', (h.u0 + h.u1) / 2, h.v1 + .40, 3.2, .45)
    V.toldo(B, o.fr, h.u0 - .2, h.u1 + .2, h.v1 + .12, 'fruita', (VERDE, '#e6dcc2'), 1.2, luz=.03)
    c = V.cuerpo(O, '6919208CF2461N_part1')
    o, h = hueco(O, c, (3.8, 53.0))
    TI.t_finques(O, o.fr, h)
    C.cartel(B, o.fr, 'f_salobre', (h.u0 + h.u1) / 2, h.v1 + .36, 2.5, .40)
    c = V.cuerpo(O, '6920606CF2462S_part2')
    o, h = hueco(O, c, (31.7, 90.0))
    TI.t_forn(O, o.fr, h)
    C.cartel(B, o.fr, 'f_forn', (h.u0 + h.u1) / 2, h.v1 + .40, 3.2, .45)


# ------------------------------------------------------------------------------------------------ fachadas
def caras(O, c, rumbos):
    """Un punto de cada cara que mira a esos rumbos (n, s, e, o), para el solo= de V.fachada."""
    return [(o.fr.p(o.W / 2, 0, 0)[0], o.fr.p(o.W / 2, 0, 0)[2]) for o in V.panos(O, c) if o.tr and o.W > .5 and O.rumbo(o.fr) in rumbos]


BARATO = dict(contador=False, puertas=False, tendederos=0, macetas=0, aires=0, toldos=0, cable=False)


def viste(O, pid, delante, detras='', **k):
    """La cara que da a la avenida, entera; las demás que se ven, solo con su cornisa, sus bajantes y sus churretes."""
    c = V.cuerpo(O, pid)
    k.setdefault('clave', pid[4:7])
    p = caras(O, c, delante)
    if p:
        V.fachada(O, c, solo=p, **{**BARATO, **k})
    p = caras(O, c, detras)
    if p:
        V.fachada(O, c, solo=p, **{**BARATO, **{q: v for q, v in k.items() if q in ('cornisa', 'cornisa_col', 'bajante_col', 'clave', 'reja', 'canalon')}, 'manchas': .6, 'bajantes': .4})


def fachadas(O):
    k = '6920607CF2462S'                                       # casa de la esquina: crema con recercos blancos y persiana verde
    com = dict(cornisa_col='#f3efe4', reja='#2f4a40', bajante_col='#c9b79a')
    viste(O, k + '_part1', 'on', 's', cornisa=1, contador=True, cable=True, **com)
    viste(O, k + '_part3', 'on', 'es', cornisa=2, imposta='#a5604a', recerco='#f3efe4', toldos=.35, toldo_col=(VERDE, VERDE), aires=.10, macetas=.3, **com)
    viste(O, k + '_part5', 'os', cornisa=1, recerco='#f3efe4', **com)
    k = '6919208CF2461N'                                       # bloque de Tortosa: ocre con impostas claras
    com = dict(cornisa_col='#efe4cc', reja='#3a2c26', bajante_col='#b9a58a')
    viste(O, k + '_part1', 'nes', cornisa=2, imposta='#efe4cc', recerco='#efe4cc', toldos=.30, toldo_col=(ROJO, '#e6dcc2'), tendederos=.10, macetas=.2, aires=.08, cable=True, **com)
    viste(O, k + '_part5', 'n', 's', cornisa=2, puertas=True, puerta_col='#6b4a34', contador=True, cable=True, **com)
    viste(O, k + '_part4', 'n', 's', cornisa=1, **com)
    viste(O, '6919201CF2461N_part1', 'en', 's', cornisa=1, cornisa_col='#a9c6cb', imposta='#a9c6cb', bajantes=.5, aires=.05, toldos=.18, toldo_col=(AZUL, '#e6dcc2'))      # los dos bloques de la bajada
    viste(O, '6920606CF2462S_part2', 'on', 's', cornisa=1, cornisa_col='#f1ead9', imposta='#f1ead9', bajantes=.5, aires=.05, toldos=.18, toldo_col=('#a98a55', '#a98a55'))
    viste(O, '6919207CF2461N_part2', 'es', 'n', cornisa=1, cornisa_col='#f0e8d0', imposta='#f0e8d0', bajantes=.4)
    viste(O, '6818505CF2461N_part3', 'es', '', cornisa=1, cornisa_col='#f3e2d6', recerco='#f3e2d6', reja='#2a2a2c')
    casa = dict(cornisa=1, reja='#2a2a2c', bajantes=.6)
    viste(O, '6920608CF2462S_part2', 'on', '', recerco='#f6ecdc', canalon='#a5604a', puertas=True, puerta_col='#6b3f34', **casa)
    viste(O, '6920605CF2472S_part2', 'on', '', recerco='#f0efe2', cornisa_col='#f0efe2', toldos=.2, toldo_col=(VERDE, VERDE), **casa)
    viste(O, '6919202CF2461N_part1', 'e', '', recerco='#f6ecdc', **casa)
    viste(O, '6919203CF2461N_part2', 'e', 'n', cornisa_col='#f2e2d2', recerco='#f2e2d2', **casa)
    viste(O, '6919206CF2461N_part1', 'e', 'n', cornisa_col='#f2f4f2', recerco='#f2f4f2', **casa)
    viste(O, '6919204CF2461N_part1', 'e', '', recerco='#a98a70', canalon='#a5604a', **casa)


def portales(O):
    """Puertas de vidrio de las escaleras: detrás se ve el rellano, no un rectángulo liso. Y luz en los patios de los dos lados."""
    B, ctx = O.B, O.ctx
    if ctx.noche:
        o, h = hueco(O, V.cuerpo(O, '6919208CF2461N_part5'), (-7.0, 50.0), 'p')
        m = (h.u0 + h.u1) / 2
        P.ventana(B, o.fr, h.u0 + .09, h.v0 + .12, h.u1 - .09, h.v1 - .09, -.14, 14, .12, 'portal tortosa', hojas=[(h.u0 + .09, m - .03), (m + .03, h.u1 - .09)])
        V.aplique(O, o.fr, h.u1 + .30, h.v1 - .25, 0, 420, 2700, 'tortuga')
    for pid, punto in (('6919208CF2461N_part5', (-9.5, 61.0)), ('6919208CF2461N_part5', (-2.5, 61.0)), ('6919201CF2461N_part1', (-14.0, 69.55))):
        o = V.pano(O, V.cuerpo(O, pid), punto)
        u = min(max(o.u + .9, .4), o.W - .4)
        if all(u + .2 < k.u0 or u - .2 > k.u1 for k in o.H):
            V.aplique(O, o.fr, u, o.suelo(u) + 2.35, 0, 520, 2700, 'tortuga')


def barcelona(O):
    """Las tres casas de la avenida de Barcelona: el fondo de las tiendas (se ven de lejos: una habitación del atlas tras el vidrio), su rótulo y la fachada."""
    B, ctx = O.B, O.ctx
    for pid, punto, celda, rot in (('6720205CF2462S_part2', (-66.6, -105.9), 13, 'f_ones'), ('6720207CF2462S_part5', (-88.0, -111.1), 4, None),
                                   ('6720207CF2462S_part5', (-85.1, -110.4), 13, 'f_salobre'), ('6720208CF2462S_part1', (-99.6, -114.0), 8, 'f_roda')):
        o, h = hueco(O, V.cuerpo(O, pid), punto, 'e')
        if ctx.noche:
            m = max(1, int((h.u1 - h.u0) / 1.5 + .5))
            q = [(h.u0 + (h.u1 - h.u0) * j / m + .04, h.u0 + (h.u1 - h.u0) * (j + 1) / m - .04) for j in range(m)]
            P.ventana(B, o.fr, h.u0 + .04, h.v0 + .06, h.u1 - .04, h.v1 - .06, -.155, celda, .15, (pid, punto[0]), hojas=q)
            F.escaparate(ctx, o.fr.p((h.u0 + h.u1) / 2, (h.v0 + h.v1) / 2, .05), o.fr.W, h.u1 - h.u0, h.v1 - h.v0, 3300, 90)
        if rot:
            C.cartel(B, o.fr, rot, (h.u0 + h.u1) / 2, h.v1 + .42, min(3.2, h.u1 - h.u0 + .3), .45)
    for pid, p, k in (('6720205CF2462S_part2', [(-66.6, -105.9), (-71.8, -108.6)], dict(cornisa=2, cornisa_col='#f3e9e2', imposta='#d98f8a', recerco='#f3e9e2', aires=.1)),
                      ('6720207CF2462S_part5', [(-88.0, -111.1), (-85.1, -110.4)], dict(cornisa=2, cornisa_col='#f3e4d8', recerco='#f3e4d8')),
                      ('6720208CF2462S_part1', [(-99.6, -114.0), (-108.2, -116.1)], dict(cornisa=1, cornisa_col='#f6f1e4', recerco='#f6f1e4'))):
        V.fachada(O, V.cuerpo(O, pid), solo=p, **{**BARATO, 'reja': '#2a2a2c', 'bajantes': .8, 'cable': True, 'clave': pid[4:7], **k})


def cocheras(O):
    """La fila de cocheras: aplique sobre un portón, una pintada y el remate de la cubierta."""
    B, ctx = O.B, O.ctx
    c = V.cuerpo(O, '6920614CF2462S_part1')
    V.fachada(O, c, cornisa=1, cornisa_col='#a5604a', solo=caras(O, c, 'on'), **{**BARATO, 'cable': True}, bajantes=.5, clave='614')
    o = V.pano(O, c, (42.2, 73.3))
    for j, h in enumerate(h for h in o.H if h.tipo == 'g'):
        if j % 2 == 0:
            V.aplique(O, o.fr, (h.u0 + h.u1) / 2, h.v1 + .20, 0, 420, 2900, 'farol', .6)
        if j in (1, 3):
            K.calca(B, 'pintada_b' if j == 1 else 'pintada_a', o.fr, (h.u0 + h.u1) / 2, h.v0 + 1.1, -.150, 2.0, 1.0, .85, trozo=0)
        else:
            K.calca(B, 'humitat', o.fr, (h.u0 + h.u1) / 2, h.v0 + .26, -.150, 2.4, .5, .9, trozo=0)


def balcones(O):
    """Balcones que se ven desde la avenida: ropa, plantas, toldos, una silla."""
    B = O.B
    for pid, punto, trozos, pisos, vuelo, lonas in (
            ('6919208CF2461N_part5', (-6.0, 50.04), [(.5, 6.6), (7.6, -.5)], (1, 2, 3), 1.0, (ROJO, '#e6dcc2')),
            ('6920606CF2462S_part2', (31.7, 91.9), [(.3, -.3)], (1, 2, 3, 4), 1.35, ('#a98a55', '#a98a55')),
            ('6919201CF2461N_part1', (3.8, 72.0), [(.25, -.25)], (1, 2, 3, 4), 1.15, (AZUL, '#e6dcc2')),
            ('6919201CF2461N_part1', (2.8, 74.25), [(.25, -.25)], (1, 2, 3, 4), 1.15, (AZUL, '#e6dcc2'))):
        c = V.cuerpo(O, pid)
        o = V.pano(O, c, punto)
        for pl in pisos:
            y = c.y + c.pb + (pl - 1) * c.piso
            for k, (u0, u1) in enumerate(trozos):
                u1 = o.W + u1 if u1 < 0 else u1
                if u1 - u0 > 1.2:
                    V.balcon(O, o.fr, u0 + .06, u1 - .06, y, vuelo, 1.0, (pid[4:7], punto[0], pl, k), c.piso, None, False, .8, .55, lonas)


# ------------------------------------------------------------------------------------------------ las tapias que dan a la avenida
def tapias(O):
    """Lo que le pasa a una tapia en la calle: churretes bajo la albardilla, humedad al pie, desconchones, carteles de la verbena y alguna pintada."""
    B, ctx = O.B, O.ctx
    papeles = ('revetlla', 'havaneres', 'correfoc', 'revetlla_rota')
    np_ = 0
    for a, e, alto, calle in T.TRAMOS:
        x, z = (a[0] + e[0]) / 2, (a[1] + e[1]) / 2
        if not calle or not (3.0 < x < 34 and 3.0 < z < 121 or 9 < x < 45 and 34 < z < 50):
            continue
        fr, W = b.marco(a, e)
        if W < 1.1:
            continue
        fr = fr.sub(0, 0, T.GROSOR / 2 + .004)
        N = T.CIMAS.get((a, e)) or [O.suelo(*a) + alto, O.suelo(*e) + alto]
        cima = lambda u, N=N, W=W: float(np.interp(1 - u / W, np.linspace(0, 1, len(N)), N))  # noqa: E731
        suelo = lambda u, f=fr: O.suelo(*[f.p(u, 0, .12)[j] for j in (0, 2)])  # noqa: E731
        r = b.azar('tapia calle', round(x, 1), round(z, 1))
        n = max(1, int(W / 3.6 + .5))
        for i in range(n):
            u, L = W * (i + .5) / n, W / n
            g0, g1 = suelo(u - L * .45), suelo(u + L * .45)
            if abs(g1 - g0) > .35:
                continue
            g, giro = (g0 + g1) / 2, math.atan2(g1 - g0, L * .9)
            c, cg = cima(u), math.atan2(cima(u + L * .45) - cima(u - L * .45), L * .9)
            if alto > 1.6:
                K.calca(B, r.choice(('xorro_a', 'xorro_b')), fr, u, c - .47, 0, min(3.4, L), .95, r.uniform(.55, .95), trozo=0, giro=cg, espejo=r.random() < .5)
                t = r.random()
                if t < .34:
                    q = u - .42 * (L > 2.4)
                    for j in range(3 if L > 2.4 else 1):
                        K.calca(B, papeles[np_ % 4], fr, q + .62 * j, g + 1.28 + r.uniform(-.06, .06), .003, trozo=0, giro=r.uniform(-.05, .05))
                        np_ += 1
                elif t < .55:
                    K.calca(B, r.choice(('pintada_a', 'pintada_b')), fr, u + r.uniform(-.3, .3), g + 1.05, .003, 2.0, .95, .85, trozo=0, giro=giro)
                elif t < .80:
                    K.calca(B, r.choice(('esquerda_a', 'escrostonat')), fr, u + r.uniform(-.5, .5), g + r.uniform(.8, 1.3), .003, trozo=0, espejo=r.random() < .5)
            else:
                K.calca(B, 'xorro_ampit', fr, u, c - .17, 0, min(2.6, L), .40, r.uniform(.6, 1.0), trozo=0, giro=cg, parte=(0, .0, 1, .85), espejo=r.random() < .5)
            if alto < 1.6 and L > 1.4 and r.random() < .30:
                K.calca(B, r.choice(('esquerda_a', 'full_a', 'full_b', 'adhesius')), fr, u + r.uniform(-.4, .4), c - .45, .003, trozo=0, giro=r.uniform(-.05, .05))
            if r.random() < .75:
                K.calca(B, 'humitat', fr, u + r.uniform(-.3, .3), g + .27, .024, min(2.3, L), .55, r.uniform(.5, .9), trozo=0, giro=giro, espejo=r.random() < .5)


def asoma(O):
    """Adelfas detrás de las tapias altas: la flor asoma por encima de la albardilla, sin salir a la acera."""
    ctx, cuerpos = O.ctx, [c for c in O.cuerpos if c.bb[2] > 0 and c.bb[0] < 40 and c.bb[3] > 0 and c.bb[1] < 125]
    for a, e, alto, calle in T.TRAMOS:
        x, z = (a[0] + e[0]) / 2, (a[1] + e[1]) / 2
        if not calle or not (4 < x < 33 and 3 < z < 121):
            continue
        fr, W = b.marco(a, e)
        r = b.azar('asoma', round(x, 1), round(z, 1))
        u = r.uniform(.8, 2.6)
        while u < W - .6:
            k = r.uniform(1.10, 1.28) if alto > 1.6 else r.uniform(.50, .66)          # la mata mide 2,7 m de ancho a escala 1: que no atraviese la tapia
            q = fr.p(u, 0, -(1.30 * k + .12))
            aire = lambda x, z: not any(b.dentro((x, z), c.ring) for c in cuerpos)  # noqa: E731
            if r.random() < .62 and all(aire(q[0] + k * .9 * math.cos(g), q[2] + k * .9 * math.sin(g)) for g in (0, 1.57, 3.14, 4.71)):
                ctx.prop('mp_adelfa', q[0], q[2], r.uniform(0, 6.28), escala=k)
            u += r.uniform(2.4, 4.6)


def patios(O):
    """Lo que queda detrás: las terrazas corridas de Tortosa, con su remate, su ropa y sus plantas, y las tapias que separan los patios."""
    B = O.B
    c = V.cuerpo(O, '6919208CF2461N_part2')
    fr, W = b.marco(c.ring[1], c.ring[2])
    g = min(O.suelo(*[fr.p(u, 0, .2)[j] for j in (0, 2)]) for u in (.2, W - .2))
    B.box_frame('mp_revoco', fr, 0, W, g - .1, g + .42, 0, .014, K.enf('#a0604a'), 'lm', 'ft')
    B.box_frame('mp_ladrillo', fr, -.03, W + .03, c.y + 1.0, c.y + 1.05, -.13, .035, (1.35, 1.12, 1.0, 1), 'vc', 'lrbtfk')
    for pl in range(3):
        y = c.y + (c.pb + (pl - 1) * c.piso if pl else 0)
        if pl:
            B.box_frame('mp_revoco', fr, 0, W, y - .20, y + .02, 0, .02, K.enf('#a0604a'), 'lm', 'ftb')
            K.calca(B, 'xorro_ampit', fr, W * .3, y + .82, .004, 3.4, .40, .8, trozo=0, parte=(0, .0, 1, .85))
            K.calca(B, 'xorro_ampit', fr, W * .74, y + .82, .004, 3.0, .40, .6, trozo=0, parte=(0, .0, 1, .85), espejo=True)
        for k, (u0, u1) in enumerate(((.2, W * .5 - .1), (W * .5 + .1, W - .2))):
            V.balcon(O, fr.sub(0, 0, -1.10), u0, u1, y, 1.12, 1.05 if pl == 0 else 1.0, ('terrassa', pl, k), c.piso, None, False, .95, .6 if pl else 0, ('#8a4438', '#e6dcc2'))
    for a, e, alto, calle in T.TRAMOS:
        x, z = (a[0] + e[0]) / 2, (a[1] + e[1]) / 2
        if calle or alto < 1.6 or not (-24 < x < 66 and 1 < z < 125):
            continue
        f0, W = b.marco(a, e)
        if W < 1.6:
            continue
        N = T.CIMAS.get((a, e)) or [O.suelo(*a) + alto, O.suelo(*e) + alto]
        for lado in (0, 1):
            fr = (f0 if lado == 0 else C.reves(f0, W)).sub(0, 0, T.GROSOR / 2 + .004)
            cima = lambda u, N=N, W=W, lado=lado: float(np.interp(1 - u / W if lado == 0 else u / W, np.linspace(0, 1, len(N)), N))  # noqa: E731
            suelo = lambda u, f=fr: O.suelo(*[f.p(u, 0, .12)[j] for j in (0, 2)])  # noqa: E731
            r = b.azar('tapia patio', round(x, 1), round(z, 1), lado)
            n = max(1, int(W / 5.4 + .5))
            for i in range(n):
                u, L = W * (i + .5) / n, W / n
                g0, g1 = suelo(u - L * .45), suelo(u + L * .45)
                if abs(g1 - g0) > .35:
                    continue
                g, giro, cg = (g0 + g1) / 2, math.atan2(g1 - g0, L * .9), math.atan2(cima(u + L * .45) - cima(u - L * .45), L * .9)
                K.calca(B, r.choice(('xorro_a', 'xorro_b')), fr, u, cima(u) - .47, 0, min(4.0, L), .95, r.uniform(.6, 1.0), trozo=0, giro=cg, espejo=r.random() < .5)
                t = r.random()
                if t < .30:
                    K.calca(B, r.choice(('esquerda_a', 'escrostonat')), fr, u + r.uniform(-.8, .8), g + r.uniform(.8, 1.3), .003, trozo=0, espejo=r.random() < .5)
                elif t < .42:
                    K.calca(B, r.choice(('pintada_a', 'pintada_b')), fr, u + r.uniform(-.3, .3), g + 1.05, .003, 2.0, .95, .85, trozo=0, giro=giro)
                if r.random() < .6:
                    K.calca(B, 'humitat', fr, u + r.uniform(-.3, .3), g + .27, .024, min(2.6, L), .55, r.uniform(.6, .95), trozo=0, giro=giro, espejo=r.random() < .5)


def construir(O):
    for f in (tiendas, fachadas, portales, barcelona, cocheras, balcones, patios, tapias, asoma):
        n = O.B.tri_count
        f(O)
        print(f'[casas] {f.__name__} {O.B.tri_count - n} triángulos', flush=True)
