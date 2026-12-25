"""Lo que se le cae a la calle: hojas, pinocha, papeles, grasa, chicles, confeti de la verbena y goma de neumático.

Todo son calcas del atlas mp_calcas (tools/world/signs_mp_calcas.py) amoldadas al suelo ya hecho: por eso este módulo va el último. Cada
cosa sale donde tiene motivo: hojas y pinocha bajo su árbol y arrimadas al bordillo a sotavento, grasa donde paran los motores, papeles
junto a papeleras y puestos, chicles donde la gente espera de pie.
"""
import math

import numpy as np

from . import base as b
from . import carpinteria as K
from . import datos as D

PASO = .34                                                 # m: malla de cada calca; el suelo del corte tiene vértices cada 0,75 m


def pega(B, ctx, nombre, x, z, giro=0.0, esc=1.0, fuerza=1.0, parte=(0, 0, 1, 1), tinte=(1, 1, 1), w=.0045, tipos=None, espejo=False, largo=1.0):
    """Calca tumbada sobre el suelo del mapa. tipos: solo si cae entera en capas de ese tipo. Devuelve si la ha puesto."""
    W, H = K.SG.CALCAS.medida(nombre)
    W, H = W * esc * (parte[2] - parte[0]) * largo, H * esc * (parte[3] - parte[1])
    n, m = max(1, int(math.ceil(W / PASO))), max(1, int(math.ceil(H / PASO)))
    s, t = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1))
    c, d = math.cos(giro), math.sin(giro)
    u, v = (s - .5) * W, (t - .5) * H
    X, Z = x + u * c - v * d, z - u * d - v * c
    if any(D._dentro(h['anillo'], X.ravel(), Z.ravel()).any() for h in ctx.zonas_suelo):
        return False
    k = D.capa_en(X.ravel(), Z.ravel())
    if (k < 0).any():
        return False
    capas = D.trazado()['capas']
    q = {capas[i]['tipo'] for i in np.unique(k)}
    if tipos and not q <= set(tipos):
        return False
    if len(q & {'calzada'}) and len(q) > 1:                # a caballo de un bordillo no se pega nada
        return False
    Y = np.asarray(ctx.cota(X.ravel(), Z.ravel())).reshape(X.shape)
    if np.ptp(Y - np.median(Y)) > .16 or (Y.shape[0] > 1 and np.abs(np.diff(Y, axis=0)).max() > .07) or (Y.shape[1] > 1 and np.abs(np.diff(Y, axis=1)).max() > .07):
        return False
    u0, v0, u1, v1 = K.SG.CALCAS.uv(nombre, *parte)
    if espejo:
        u0, u1 = u1, u0
    for i in range(m):
        for j in range(n):
            e = ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))
            B.quad_uv('mp_calcas', [(float(X[q]), float(Y[q]) + w, float(Z[q])) for q in e], [(u0 + (u1 - u0) * s[q], v0 + (v1 - v0) * t[q]) for q in e], (*tinte, fuerza), 'vc')
    return True


def _bordillo(ang, dentro):
    """Punto de la rigola y giro que pone el eje largo de la calca a lo largo del bordillo exterior del anillo."""
    a = math.radians(ang)
    x, z = D.polar(ang, D.ANILLO[3] - dentro)
    return x, z, math.atan2(-math.sin(a), math.cos(a))


def construir(B, ctx):
    if D.trazado() is None or ctx.solo_desgaste:
        return
    r = b.azar('suciedad')
    n = {}

    def echa(nombre, *a, **k):
        ok = pega(B, ctx, nombre, *a, **k)
        n[nombre] = n.get(nombre, 0) + ok
        return ok
    T = D.trazado()
    ACERA, FIRME, ISLA = ('acera', 'parcela'), ('calzada',), ('isla', 'paseo', 'arriate')
    x0, z0, x1, z1 = ctx.ficha.caja
    cerca = lambda x, z, m=3.0: x0 - m < x < x1 + m and z0 - m < z < z1 + m  # noqa: E731
    giro = lambda: r.uniform(0, 2 * math.pi)  # noqa: E731

    # --- bajo los árboles: más junto al tronco, y lo que el garbí arrima al bordillo
    for a in T['alcorques']:
        x, z = a['p']
        if not cerca(x, z, 8):
            continue
        pino = a['arbol'][0].startswith('mp_pino')
        nom = 'agulles' if pino else 'fulles'
        for i in range(24 if pino else 18):
            q, R = giro(), a['lado'] * .55 + (4.6 if pino else 3.0) * r.random() ** 1.25
            echa(nom, x + R * math.cos(q), z + R * math.sin(q), giro(), r.uniform(.75, 1.15), r.uniform(.55, 1.0) * (1 - .06 * R), espejo=r.random() < .5)
        if pino:
            for _ in range(4):                             # resina y cagadas: el suelo se ve más oscuro
                q, R = giro(), r.uniform(1.0, 3.2)
                echa('taca', x + R * math.cos(q), z + R * math.sin(q), giro(), r.uniform(.5, .9), r.uniform(.25, .5))
    for k in range(64):                                    # rigola del anillo: tiras largas y estrechas
        ang = -51 + 43 * k / 63 + r.uniform(-.3, .3)
        x, z, g = _bordillo(ang, r.uniform(.24, .40))
        pinos = min(math.dist((x, z), q['p']) for q in T['alcorques'] if q['arbol'][0].startswith('mp_pino'))
        pla = min(math.dist((x, z), q['p']) for q in T['alcorques'] if not q['arbol'][0].startswith('mp_pino'))
        k_ = max(0.0, 1 - min(pinos, pla) / 9)
        if r.random() < .25 + .75 * k_:
            y0 = r.choice((.25, .40, .52))
            echa('agulles' if pinos < pla else 'fulles', x, z, g + r.choice((0, math.pi)), r.uniform(.85, 1.1), r.uniform(.65, 1.0), parte=(.04, y0, .96, y0 + .26), tipos=FIRME)
    for _ in range(70):                                    # hojas perdidas por toda la acera y la plaza
        x, z = r.uniform(x0, x1), r.uniform(z0, z1)
        echa(r.choice(('fulles', 'agulles')), x, z, giro(), r.uniform(.8, 1.1), r.uniform(.35, .8), parte=r.choice(((0, 0, .5, .5), (.5, 0, 1, .5), (0, .5, .5, 1), (.5, .5, 1, 1), (0, 0, 1, 1))))

    # --- motores: grasa en los huecos de aparcar y en el centro de cada carril de la batería
    for ang in (-44.7, -38.2, -31.7, -25.2, -18.7):
        for _ in range(3):
            x, z = D.polar(ang + r.uniform(-1.6, 1.6), 44.35 + r.uniform(-.35, .35))
            echa('greix_a' if r.random() < .7 else 'greix_b', x, z, giro(), r.uniform(.9, 1.9), r.uniform(.55, .95), tipos=FIRME)
        x, z = D.polar(ang + r.uniform(-1, 1), 44.3)
        echa('taca', x, z, giro(), r.uniform(.7, 1.0), r.uniform(.45, .7), tipos=FIRME)
    for i in range(20):
        s = -28 + 2.95 * i
        for lado in (1, -1):
            x, z = D.eje(s + (1.9 if lado > 0 else 1.7) + r.uniform(-.4, .4), (4.9 if lado > 0 else -3.2) + r.uniform(-.6, .6))
            if cerca(x, z, 14):
                echa('greix_a', x, z, giro(), r.uniform(1.0, 2.2), r.uniform(.5, .9), tipos=FIRME)
    for ang, R, L, g in ((-9.5, 41.6, 1.3, .06), (-10.1, 40.2, 1.2, .02), (-27.0, 37.8, 1.5, -.05), (-27.4, 36.4, 1.4, -.03), (3.5, 42.0, 1.2, .1), (3.1, 43.4, 1.2, .08)):      # frenazos antes de los pasos
        x, z, t = _bordillo(ang, D.ANILLO[3] - R)
        echa('rodada', x, z, t + g + math.pi, 1.0, .8, largo=L, tipos=FIRME)

    # --- gente: chicles, colillas y papeles
    donde = [(-12.4, -99.3), (8.6, -84.6), (12.0, -84.0), (-7.0, -103.6), (3.0, -109.6), (-1.0, -106.0)]
    for x, z in donde:                                     # papeleras, y los sitios donde se queda
        for _ in range(7):
            q, R = giro(), r.uniform(.35, 1.9)
            echa(r.choice(('papers', 'burilles', 'xiclets')), x + R * math.cos(q), z + R * math.sin(q), giro(), r.uniform(.8, 1.05), r.uniform(.6, 1.0))
        echa('taca', x + r.uniform(-.4, .4), z + r.uniform(-.4, .4), giro(), r.uniform(.5, .8), r.uniform(.5, .8))
    for _ in range(210):
        x, z = r.uniform(x0, x1), r.uniform(z0, z1)
        echa('xiclets', x, z, giro(), r.uniform(.8, 1.2), r.uniform(.4, .8), tipos=('acera', 'paseo'))
    for _ in range(110):
        x, z = r.uniform(x0, x1), r.uniform(z0, z1)
        echa(r.choice(('greix_b', 'taca', 'greix_a', 'burilles')), x, z, giro(), r.uniform(.6, 1.1), r.uniform(.3, .6), tipos=('acera', 'paseo'))
    for x, z in ((13.5, -124.4), (13.4, -126.0)):          # contenedores: lo que chorrea hacia la calle
        echa('regalim', x, z, math.pi / 2, 1.2, .9)
        echa('papers', x + r.uniform(-.3, .5), z + r.uniform(-.6, .6), giro(), 1.0, .9)
        echa('taca', x - .2, z, giro(), .9, .8)

    # --- la verbena
    for i in range(46):
        s, t = r.uniform(-30.8, -7.6), r.uniform(11.0, 15.1)
        x, z = D.eje(s, t)
        echa('confeti', x, z, giro(), r.uniform(.8, 1.15), r.uniform(.6, 1.0), espejo=r.random() < .5, parte=(0, 0, 1, 1) if r.random() < .6 else (0, 0, .55, .6))
    for s, t in ((-23.4, 13.0), (-22.3, 12.7), (-19.4, 13.0), (-18.6, 12.6), (-26.0, 13.0), (-29.0, 11.9)):
        x, z = D.eje(s + r.uniform(-.3, .3), t + r.uniform(-.2, .2))
        echa(r.choice(('papers', 'papers', 'burilles')), x, z, giro(), 1.0, .95)
        echa(r.choice(('greix_a', 'taca', 'gelat_caigut')), x + r.uniform(-.7, .7), z + r.uniform(-.5, .5), giro(), r.uniform(.6, 1.0), r.uniform(.5, .8))
    print('[suciedad] ' + ', '.join(f'{k} {v}' for k, v in sorted(n.items())))
