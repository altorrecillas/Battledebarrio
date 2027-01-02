#!/usr/bin/env python3
"""Hoja de follaje del barrio, `mp_barrio_hojas_*` (2048 × 1024): pitósporo de seto después de un temporal.

    bash gpu.sh blender -P costa_bar/hojas_bar.py -- hojas [celdas…]    celdas modeladas hoja a hoja y fotografiadas de frente (Cycles)
    python3 -m costa_bar.hojas_bar atlas                                las junta y mide la cobertura de cada mipmap

El seto de antes usaba la mata menuda de la costa: de cerca se leía como un arbusto de alambre y de lejos como moqueta. El pitósporo tiene hoja ancha, de 5 a 9 cm, en
rosetas de diez o doce en la punta de cada ramita: cada roseta es un bulto con su luz y su sombra, y se sigue viendo a veinte metros.
Dos celdas son opacas: `espeso` (hoja contra hoja, mirada de frente) y `enredo` (el ramaje de dentro). Con ellas se forra el núcleo, así los huecos enseñan hojas y madera a
la sombra, no un agujero negro. Entorno: MP_OBRA_BARRIO (celdas intermedias), MP_SALIDA (donde va la hoja). Todo es de creación propia.
"""
import json
import math
import os
import sys
from contextlib import contextmanager

import numpy as np

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)
import costa_pinos as P  # noqa: E402

OBRA = os.environ.get('MP_OBRA_BARRIO', os.path.join(P.CORTE, '..', 'barrio', 'O', 'hojas'))
NOMBRE, ANCHO, ALTO = 'mp_barrio_hojas', 2048, 1024
CELDA = {                                                       # x, y, ancho y alto en píxeles, y los metros que mide de ancho
    'pito_1': (0, 0, 512, 512, .36), 'pito_2': (512, 0, 512, 512, .36), 'pito_3': (1024, 0, 512, 512, .36), 'espeso': (1536, 0, 512, 512, .46),
    'roseta_1': (0, 512, 256, 256, .175), 'roseta_2': (0, 768, 256, 256, .175), 'vara': (256, 512, 256, 512, .30), 'seca': (512, 512, 512, 512, .44),
    'enredo': (1024, 512, 512, 512, .46), 'suelo': (1536, 512, 512, 512, .62),
}
OPACAS = ('espeso', 'enredo')
HAZ = np.array(((.040, .088, .026), (.050, .104, .030), (.032, .072, .024), (.060, .112, .030)))
ENVES = np.array((.155, .205, .100))
NERVIO = np.array((.190, .250, .095))
BROTE = np.array(((.135, .205, .050), (.165, .225, .062), (.110, .180, .046)))
AMARILLA = np.array(((.42, .33, .065), (.36, .30, .08)))
PARDA = np.array(((.16, .088, .040), (.22, .125, .058), (.115, .062, .032)))
TALLO = (.145, .120, .085)


def uv_celda(nombre, s, t, margen=3):
    x, y, w, h, _ = CELDA[nombre]
    return np.stack([(x + margen + np.asarray(s) * (w - 2 * margen)) / ANCHO, (y + margen + (1 - np.asarray(t)) * (h - 2 * margen)) / ALTO], -1)


@contextmanager
def puesta():
    """Los generadores de costa_pinos.py, con esta hoja en vez de la de la costa."""
    antes = {k: getattr(P, k) for k in ('CELDA', 'uv_celda', 'HOJAS', 'cob_media')}
    P.CELDA, P.uv_celda, P.HOJAS = CELDA, uv_celda, NOMBRE
    P.cob_media = lambda q: np.mean([json.load(open(os.path.join(OBRA, 'cobertura.json')))[k][:2] for k in q], 0).round(4).tolist()
    try:
        yield
    finally:
        for k, v in antes.items():
            setattr(P, k, v)


# ------------------------------------------------------------------------------------------------------------------- hojas
def f_pito(t):
    """obovada: estrecha en el arranque, lo más ancho a dos tercios y la punta redonda."""
    t = np.asarray(t, float)
    return np.maximum(np.where(t < .66, np.sin(np.pi / 2 * np.clip(t / .66, 0, 1) ** 1.25), np.sqrt(np.clip(1 - ((t - .66) / .345) ** 2, 0, 1))), .05)


def lamina(m, p, d, up, L, c, nt=13, ns=3, curva=None, envejece=0.0, rug=None):
    """una hoja de cuero: el canto vuelto hacia abajo, el nervio claro y hundido."""
    r = m.rng
    c = np.asarray(c, float)
    m.hoja(p, d, up, L, L * r.uniform(.36, .45), f_pito, c * (1 - envejece) + PARDA[0] * envejece, ENVES * r.uniform(.85, 1.1) if envejece < .5 else c * 1.15, pliegue=r.uniform(-.28, -.05), curva=r.uniform(.02, .24) if curva is None else curva,
           nervio=np.minimum(NERVIO, c * 2.6 + .03) if envejece < .5 else c * 1.3, nervios=7, abre=.6, nt=nt, ns=ns, rug=r.uniform(.30, .44) if rug is None else rug, onda=r.uniform(0, .035), mancha=.09)


def roseta(m, p, eje, n=11, L=.066, joven=0.0, limite=None, abre=(98, 26), amarillas=.02):
    """n hojas en espiral en la punta de una ramita: las de fuera, grandes y tumbadas; las de dentro, cortas, tiesas y más claras."""
    r = m.rng
    eje = P.unit(np.asarray(eje, float))
    a = P.unit(np.cross(eje, (0, 0, 1.0) if abs(eje[2]) < .9 else (0, 1.0, 0)))
    b = np.cross(eje, a)
    a0 = r.uniform(0, 6.28)
    for i in range(n):
        f = i / max(1, n - 1)
        az = a0 + i * 2.399963 + r.normal(0, .16)
        al = math.radians(abre[0] + (abre[1] - abre[0]) * f ** .9 + r.normal(0, 7))
        d = math.cos(al) * eje + math.sin(al) * (math.cos(az) * a + math.sin(az) * b)
        l_ = L * (1.06 - .52 * f ** 1.6) * r.uniform(.84, 1.14)
        o = np.asarray(p) - eje * (1 - f) * .014
        fin = o + d * l_
        if limite and not (limite[0] < fin[0] < limite[1] and limite[2] < fin[1] < limite[3]):
            continue
        k = np.clip(f * 1.15 - .15 + joven, 0, 1) ** 1.7
        c = HAZ[r.integers(0, 4)] * r.uniform(.80, 1.22)
        c = c * (1 - k) + BROTE[r.integers(0, 3)] * r.uniform(.85, 1.1) * k
        if r.random() < amarillas * (1.6 - f):
            c = AMARILLA[r.integers(0, 2)] * r.uniform(.8, 1.1)
        lamina(m, o, d, eje * .8 + np.array((0, 0, .35)) + r.normal(0, .10, 3), l_, c)


def capsulas(m, p, n=4):
    """frutos secos del pitósporo: bolitas pardas de 8 mm, abiertas."""
    r = m.rng
    for _ in range(n):
        c = np.asarray(p) + r.normal(0, .009, 3) + (0, .006, .010)
        R = r.uniform(.0034, .0044)
        u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 9), np.linspace(.05, np.pi - .05, 6))
        X = np.stack([np.cos(u) * np.sin(v), np.cos(v) * 1.15, np.sin(u) * np.sin(v)], -1) * R * (1 + .10 * np.cos(u * 3))[..., None] + c
        q = np.arange(54).reshape(6, 9)
        A, B, C, D = q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]
        m.pon(X, np.concatenate([np.stack([A, B, C], -1).reshape(-1, 3), np.stack([A, C, D], -1).reshape(-1, 3)]), np.array((.17, .135, .062)) * r.uniform(.7, 1.2), r=.6)
        m.rama(np.array([p, (np.asarray(p) + c) / 2, c]), .0011, .0009, (.16, .15, .07), 4)


def ramita(m, p, ang, L, lim, r0=.0036, n=9, sube=.5, z=0.0, hoja=.066, sueltas=5, **k):
    """ramita leñosa con unas hojas sueltas por el camino y su roseta en la punta."""
    r = m.rng
    q = P.curva(r, p, ang, L, n, sube, z, .18)
    m.rama(q, r0, r0 * .55, TALLO, 6)
    for j in range(sueltas):
        i = int(r.uniform(.35, .9) * (len(q) - 1))
        t = P.unit(q[min(i + 1, len(q) - 1)] - q[i - 1])
        az, al = r.uniform(0, 6.28), math.radians(r.uniform(50, 85))
        a = P.unit(np.cross(t, (0, 0, 1.0)))
        b = np.cross(t, a)
        d = math.cos(al) * t + math.sin(al) * (math.cos(az) * a + math.sin(az) * b)
        f = q[i] + d * hoja
        if lim[0] < f[0] < lim[1] and lim[2] < f[1] < lim[3]:
            lamina(m, q[i], d, t + (0, 0, .5), hoja * r.uniform(.8, 1.1), HAZ[r.integers(0, 4)] * r.uniform(.8, 1.15))
    t = P.unit(q[-1] - q[-3])
    roseta(m, q[-1], t, L=hoja, limite=lim, **k)
    return q


# ------------------------------------------------------------------------------------------------------------------- celdas
def celda_pito(m, W, H, var):
    """un puñado de ramitas con sus rosetas, mirando un poco hacia la cámara: lo que tapa."""
    r, lim = m.rng, (-W / 2 + .004, W / 2 - .004, -.002, H - .004)
    tr = P.curva(r, (0, -.012, -.012), (.0, .10, -.08)[var], H * .58, 12, .5, .02, .1)
    m.rama(tr, .0058, .0034, TALLO, 7)
    sitios = [[(.0, .62, .06), (.22, -.78, .17), (.30, .80, .17), (.48, -.52, .17), (.60, .48, .15), (.95, .06, .10), (.70, -.16, .13)],
              [(.12, .86, .18), (.24, -.60, .19), (.45, .48, .18), (.55, -.84, .17), (.80, -.28, .14), (.96, .32, .10)],
              [(.05, -.68, .16), (.28, .70, .19), (.42, -.44, .19), (.62, .62, .16), (.82, -.74, .13), (.96, .02, .12)]][var]
    for i, (f, g, L) in enumerate(sitios):
        p = tr[int(f * (len(tr) - 1))]
        ramita(m, p, g + r.normal(0, .05), L * r.uniform(.92, 1.06), lim, z=r.uniform(.05, .45), hoja=.070 * r.uniform(.92, 1.10), joven=(.0, .0, .30)[var] * (i % 2) + .05, amarillas=(.02, .03, .05)[var])
    for _ in range((5, 6, 5)[var]):                              # rosetas que miran de frente: el centro del ramillete
        p = np.array((r.uniform(-.30, .30) * W, r.uniform(.22, .74) * H, r.uniform(-.010, .024)))
        roseta(m, p, (r.normal(0, .35), r.uniform(.05, .6), 1.0), 11, .066, joven=.06, limite=lim, amarillas=.03)
    if var == 2:
        for p in ((-.06, .17, .02), (.05, .23, .02)):
            capsulas(m, p, 4)


def celda_roseta(m, W, H, var):
    """una sola roseta mirada de punta."""
    lim = (-W / 2 + .003, W / 2 - .003, .003, H - .003)
    c = np.array((0, H / 2, 0.0))
    m.rama(np.linspace(c - (.01, .03, .06), c, 5), .003, .0026, TALLO)
    roseta(m, c, (.10 - .2 * var, .16, 1.0), 14 + var, .074, joven=(.05, .35)[var], limite=lim, abre=(90, 20), amarillas=.0)


def celda_vara(m, W, H, var):
    """el brote que se escapa por arriba: una vara larga, clara, con hojas sueltas y la roseta en la punta."""
    r, lim = m.rng, (-W / 2 + .003, W / 2 - .003, -.002, H - .003)
    q = P.curva(r, (-.01, -.01, 0), .05, H * .84, 20, .2, .03, .10)
    m.rama(q, .0046, .0022, (.155, .165, .070), 7)
    n = 26
    for j in range(n):
        f = .10 + .86 * j / n
        i = f * (len(q) - 1)
        o = q[int(i)] + (q[min(int(i) + 1, len(q) - 1)] - q[int(i)]) * (i % 1)
        t = P.unit(q[min(int(i) + 1, len(q) - 1)] - q[max(0, int(i) - 1)])
        az, al = j * 2.399963 + r.normal(0, .2), math.radians(r.uniform(48, 82) - 18 * f)
        a = P.unit(np.cross(t, (0, 0, 1.0)))
        b = np.cross(t, a)
        d = math.cos(al) * t + math.sin(al) * (math.cos(az) * a + math.sin(az) * b)
        k = np.clip(f * 1.1 - .2, 0, 1)
        lamina(m, o, d, t + (0, 0, .4), .062 * r.uniform(.85, 1.15) * (1.05 - .25 * f), HAZ[r.integers(0, 4)] * (1 - k) + BROTE[r.integers(0, 3)] * k)
    for g, f in ((.75, .30), (-.8, .46)):
        ramita(m, q[int(f * 19)], g, .11, lim, r0=.0028, hoja=.058, sueltas=2, n=8, joven=.35)
    roseta(m, q[-1], P.unit(q[-1] - q[-3]) + (0, 0, .35), 12, .056, joven=.55, limite=lim)


def celda_seca(m, W, H, var):
    """rama tronchada: la madera a la vista, hojas pardas que aún cuelgan y alguna verde."""
    r, lim = m.rng, (-W / 2 + .004, W / 2 - .004, -.002, H - .004)
    tr = P.curva(r, (0, -.012, 0), .05, H * .88, 16, .25, 0, .22)
    m.rama(tr, .0068, .0022, (.185, .150, .110), 7)
    for i, (f, g, L) in enumerate(((.10, .8, .15), (.18, -.9, .17), (.32, .55, .19), (.42, -.62, .20), (.52, 1.0, .14), (.60, -.95, .14), (.70, .5, .14), (.80, -.5, .11), (.9, .6, .08))):
        q = P.curva(r, tr[int(f * 15)], g, L * r.uniform(.85, 1.15), 10, .2, r.uniform(-.3, .3), .3)
        m.rama(q, .0034, .0011, (.175, .140, .100), 5)
        for h in range(3):
            q2 = P.curva(r, q[int(r.uniform(.3, .8) * 9)], g + r.choice((-1, 1)) * r.uniform(.4, .8), L * .42, 6, .1, r.uniform(-.3, .3), .3)
            m.rama(q2, .0019, .0008, (.17, .135, .095), 4)
            if r.random() < .55:
                lamina(m, q2[-1], P.unit(q2[-1] - q2[-2]) + (0, -.5, r.normal(0, .4)), (r.normal(0, .6), .2, 1), .050 * r.uniform(.7, 1.1), PARDA[r.integers(0, 3)], curva=r.uniform(.2, .6), envejece=1.0, rug=.62)
        for h in range(3):
            o = q[int(r.uniform(.3, .98) * 9)]
            verde = r.random() < .30
            f_ = o + np.array((0, -.05, 0))
            if lim[0] + .03 < f_[0] < lim[1] - .03:
                lamina(m, o, (r.normal(0, .5), -1 if not verde else .6, r.normal(0, .5)), (r.normal(0, .5), .2, 1), .056 * r.uniform(.7, 1.1), HAZ[0] if verde else PARDA[r.integers(0, 3)], curva=r.uniform(.15, .6), envejece=0 if verde else 1.0, rug=.4 if verde else .62)


def celda_espeso(m, W, H, var):
    """la piel del seto de frente, tapada del todo: rosetas a varias profundidades, hoja contra hoja."""
    r = m.rng
    for z, n, k in ((-.085, 60, .55), (-.050, 52, .74), (-.018, 46, .92), (.012, 30, 1.0)):
        g = math.ceil(math.sqrt(n))
        for i in range(g * g):
            p = np.array((((i % g) + .5 + r.uniform(-.42, .42)) / g * (W + .10) - W / 2 - .05, ((i // g) + .5 + r.uniform(-.42, .42)) / g * (H + .10) - .05, z + r.normal(0, .007)))
            antes = len(m.C)
            roseta(m, p, (r.normal(0, .45), r.uniform(-.1, .7), 1.0), 11, .068 * r.uniform(.9, 1.1), joven=.02, amarillas=.02)
            for q in range(antes, len(m.C)):                    # las del fondo no ven el cielo
                m.C[q], m.D[q] = m.C[q] * k, m.D[q] * k
    x, y = W / 2 + .1, H + .1
    m.pon([(-x, -.1, -.14), (x, -.1, -.14), (x, y, -.14), (-x, y, -.14)], [(0, 1, 2), (0, 2, 3)], (.012, .022, .009))


def celda_enredo(m, W, H, var):
    """el interior de una mata: varas grises cruzadas, ramillas sin hoja y unas pocas hojas; al fondo, más hoja en penumbra."""
    r = m.rng
    for z, n in ((-.16, 46), (-.13, 30)):
        g = math.ceil(math.sqrt(n))
        for i in range(g * g):
            p = np.array((((i % g) + .5 + r.uniform(-.45, .45)) / g * (W + .1) - W / 2 - .05, ((i // g) + .5 + r.uniform(-.45, .45)) / g * (H + .1) - .05, z))
            antes = len(m.C)
            roseta(m, p, (r.normal(0, .6), r.uniform(-.2, .8), 1.0), 9, .070, joven=0, amarillas=.05)
            for q in range(antes, len(m.C)):
                m.C[q], m.D[q] = m.C[q] * .55, m.D[q] * .55
    for i in range(15):                                         # varas que suben
        x0 = -W / 2 + W * (i + r.uniform(.1, .9)) / 15
        q = P.curva(r, (x0, -.03, r.uniform(-.10, .0)), r.normal(0, .22), H * 1.15, 18, .1, r.uniform(-.05, .05), .18)
        g = r.uniform(.0028, .0085)
        m.rama(q, g, g * .7, np.array((.205, .180, .145)) * r.uniform(.65, 1.15), 7)
        for h in range(5):
            o = q[int(r.uniform(.05, .95) * 17)]
            q2 = P.curva(r, o, r.choice((-1, 1)) * r.uniform(.5, 1.3), r.uniform(.07, .20), 9, .2, r.uniform(-.4, .4), .35)
            m.rama(q2, g * .42, .0009, np.array((.185, .155, .115)) * r.uniform(.7, 1.15), 5)
            for _ in range(2):
                q3 = P.curva(r, q2[int(r.uniform(.3, .9) * 8)], r.uniform(-1.6, 1.6), r.uniform(.03, .08), 5, .1, r.uniform(-.4, .4), .4)
                m.rama(q3, .0013, .0006, (.17, .135, .095), 4)
    for _ in range(26):
        p = (r.uniform(-.5, .5) * W, r.uniform(0, 1) * H, r.uniform(-.06, .01))
        s = r.random() < .6
        lamina(m, p, r.normal(0, 1, 3) * (1, 1, .4), (r.normal(0, .5), .2, 1), .055 * r.uniform(.7, 1.15), (PARDA[r.integers(0, 3)] if s else HAZ[r.integers(0, 4)] * .8), envejece=1.0 if s else 0, rug=.6 if s else .4)
    x, y = W / 2 + .1, H + .1
    m.pon([(-x, -.1, -.20), (x, -.1, -.20), (x, y, -.20), (-x, y, -.20)], [(0, 1, 2), (0, 2, 3)], (.010, .016, .008))


def celda_suelo(m, W, H, var):
    """lo que el viento ha arrancado, caído al pie: hojas verdes, amarillas y pardas, palitos y una roseta entera."""
    r = m.rng
    n = 0
    while n < 92:
        x, y = r.normal(0, .17) * W * 1.1, H / 2 + r.normal(0, .17) * H * 1.1
        if abs(x) > W / 2 - .05 or not .05 < y < H - .05:
            continue
        q = r.random()
        c = HAZ[r.integers(0, 4)] * r.uniform(.85, 1.3) if q < .46 else AMARILLA[r.integers(0, 2)] * r.uniform(.7, 1.05) if q < .66 else PARDA[r.integers(0, 3)] * r.uniform(.8, 1.3)
        a = r.uniform(0, 6.28)
        boca = 1 if r.random() < .62 else -1
        lamina(m, (x, y, .004 + n * .00012), (math.cos(a), math.sin(a), r.uniform(-.05, .10)), (r.normal(0, .12), r.normal(0, .12), boca), .064 * r.uniform(.72, 1.12), c, curva=r.uniform(-.05, .10), envejece=0 if q < .66 else 1.0, rug=.36 if q < .66 else .55)
        n += 1
    for _ in range(17):
        x, y, a, L = r.normal(0, .15) * W, H / 2 + r.normal(0, .15) * H, r.uniform(0, 6.28), r.uniform(.04, .13)
        q = np.array([(x + math.cos(a + .25 * math.sin(s * 3)) * L * s, y + math.sin(a + .25 * math.sin(s * 3)) * L * s, .010) for s in np.linspace(0, 1, 6)])
        if np.abs(q[:, 0]).max() < W / 2 - .02 and q[:, 1].min() > .02 and q[:, 1].max() < H - .02:
            m.rama(q, r.uniform(.0014, .0034), .0010, np.array((.17, .135, .095)) * r.uniform(.8, 1.3), 5)
    for x, y in ((-.09, .22), (.11, .40)):
        roseta(m, (x, y, .03), (r.normal(0, .5), r.normal(0, .5), 1), 9, .060, joven=.1)


HACE = {'pito_1': (celda_pito, 0), 'pito_2': (celda_pito, 1), 'pito_3': (celda_pito, 2), 'espeso': (celda_espeso, 0), 'roseta_1': (celda_roseta, 0), 'roseta_2': (celda_roseta, 1),
        'vara': (celda_vara, 0), 'seca': (celda_seca, 0), 'enredo': (celda_enredo, 0), 'suelo': (celda_suelo, 0)}
CLARO = {'pito': 1.30, 'roseta': 1.30, 'vara': 1.28, 'seca': 1.20, 'espeso': 1.25, 'enredo': 1.15, 'suelo': 1.25}


def celdas(nombres):
    P.HACE, P.CELDA, P.OBRA = HACE, CELDA, OBRA
    P.AO_D.update(suelo=.03, espeso=.085, enredo=.10, pito_1=.070, pito_2=.070, pito_3=.070)
    P.hojas_blender(nombres)


def atlas():
    import impostores as imp
    C, N, O = np.zeros((ALTO, ANCHO, 4), np.float32), np.zeros((ALTO, ANCHO, 3), np.float32), np.zeros((ALTO, ANCHO, 3), np.float32)
    N[...], O[...] = (.5, .5, 1), (1, .7, 0)
    for nom, (x, y, w, h, _) in CELDA.items():
        d = np.load(os.path.join(OBRA, 'celdas', nom + '.npz'))
        c, n, o = (d[k].astype(np.float32) for k in ('color', 'normal', 'aux'))
        a = np.clip(c[..., 3], 0, 1)
        lim = lambda p: imp.rellena(np.where(a[..., None] > 1e-3, p / np.maximum(a, 1e-3)[..., None], 0), np.where(a > .04, a, 0))  # noqa: B023,E731
        col, nor, aux = lim(c[..., :3]), lim(n[..., :3]), lim(o[..., :3])
        ao = np.clip(aux[..., 0], 0, 1)
        col = np.clip(col * CLARO[nom.split('_')[0]], 0, .92) * (.36 + .64 * ao)[..., None]
        nor = P.unit(nor * 2 - 1)
        s = np.s_[y:y + h, x:x + w]
        C[s] = np.concatenate([col, (np.ones_like(a) if nom in OPACAS else np.clip(a * 1.12 - .02, 0, 1))[..., None]], -1)
        N[s] = nor * .5 + .5
        O[s] = np.stack([.30 + .70 * ao, np.clip(aux[..., 1], 0, 1), np.zeros_like(ao)], -1)
        if nom not in OPACAS:
            q = C[y:y + h, x:x + w, 3]
            q[:2] = q[-2:] = 0
            q[:, :2] = q[:, -2:] = 0
            if nom != 'suelo' and not nom.startswith('roseta'):
                q[-2:] = a[-2:]                                 # el tallo llega hasta el borde de abajo
        print('[atlas]', nom, 'color medio', np.round((col * a[..., None]).sum((0, 1)) / a.sum(), 3))
    srgb = np.where(C[..., :3] <= .0031308, C[..., :3] * 12.92, 1.055 * np.maximum(C[..., :3], 1e-8) ** (1 / 2.4) - .055)
    P.guarda(NOMBRE + '_color', np.concatenate([srgb, C[..., 3:]], -1), quality=86, alpha_quality=82)
    red = lambda q: q.reshape(ALTO // 2, 2, ANCHO // 2, 2, 3).mean((1, 3))  # noqa: E731
    P.guarda(NOMBRE + '_normal', P.unit(red(N) * 2 - 1) * .5 + .5, quality=86, use_sharp_yuv=True)
    P.guarda(NOMBRE + '_orm', red(O), quality=80)
    cob = {}
    for nom, (x, y, w, h, _) in CELDA.items():
        f = imp.cobertura(C[y:y + h, x:x + w, 3], 7 if min(w, h) >= 512 else 6)
        k = np.arange(1, min(6, len(f)))
        cob[nom] = [round(float(v), 4) for v in np.linalg.lstsq(np.stack([k, k ** 2], 1).astype(float), np.array(f)[k] - 1, rcond=None)[0]] + [round(v, 2) for v in f]
        print('[atlas] cobertura', nom, cob[nom])
    json.dump(cob, open(os.path.join(OBRA, 'cobertura.json'), 'w'))


if __name__ == '__main__':
    orden, resto = P.args()
    if orden == 'hojas':
        celdas(resto or list(HACE))
    elif orden == 'atlas':
        atlas()
