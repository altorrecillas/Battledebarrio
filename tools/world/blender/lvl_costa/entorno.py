"""Lo que rodea a la zona que se juega, hasta donde el cielo pintado toma el relevo.

Tres anillos: casas con huecos, cubiertas y tapias (a menos de 75 m), volúmenes con ventanas planas (hasta el final del Catastro cargado) y
bloques sueltos por clases de la ortofoto (hasta 600 m). Plantas y alturas salen del Catastro y del LiDAR; fachadas, colores y huecos son
inventados. Lo que dibuja otro módulo (ctx.reservada) se salta. De noche, una parte de las ventanas queda encendida.
"""
import math

import numpy as np

from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import datos as D
from . import ficha

# paredes: color sRGB buscado; el enfoscado tiene media (.87 .87 .87) aprox. en lineal .72
PAREDES = ('#ece8df', '#efe9da', '#ece8df', '#e6dcc6', '#e9dfd0', '#dcc9a4', '#e3cfa6', '#d9d6cf', '#e6cdb4', '#d7ad84', '#dfc2a0', '#cfd4d2')
CARPINTERIAS = ((.62, .62, .60, 1), (.10, .055, .03, 1), (.60, .59, .55, 1), (.045, .10, .07, 1), (.20, .20, .20, 1))
CERCA, MEDIO = 75.0, 125.0
if ficha().id == 'mp_plaza':                               # en el mapa entero la caja ya llega casi hasta el horizonte: el detalle, solo en la primera línea
    CERCA, MEDIO = 9.0, 45.0


def _lejos(ctx, x, z):
    x0, z0, x1, z1 = ctx.ficha.caja
    return max(x0 - x, x - x1, z0 - z, z - z1, 0.0)


def _tinte(s, media=(.72, .71, .69)):
    return b.hexa(s, media)


def _q(B, mat, fr, u0, v0, u1, v1, w, col=b.BLANCO, modo='vc', uv=None):
    B.quad_uv(mat, [fr.p(u0, v0, w), fr.p(u1, v0, w), fr.p(u1, v1, w), fr.p(u0, v1, w)],
              uv or [(fr.u0 + u0, fr.O[1] + v0), (fr.u0 + u1, fr.O[1] + v0), (fr.u0 + u1, fr.O[1] + v1), (fr.u0 + u0, fr.O[1] + v1)], col, modo)


VIDRIOS = (.45, .5, .6, .65, .72, .3, .1, .2)      # qué se adivina detrás del cristal


def _vidrio(B, fr, u0, v0, u1, v1, w, dentro):
    B.quad_uv('glass', [fr.p(u0, v0, w), fr.p(u1, v0, w), fr.p(u1, v1, w), fr.p(u0, v1, w)], [(0, 0), (1, 0), (1, 1), (0, 1)],
              (1, 1, 1, dentro), 'nb')


def _luz_casa(r):
    return r.choice(((1.0, .62, .30, .034), (1.0, .70, .38, .045), (1.0, .58, .26, .022), (.86, .90, 1.0, .040), (1.0, .66, .34, .055)))


# ------------------------------------------------------------------------------------------------ huecos
def _ventana(B, ctx, fr, u0, v0, u1, v1, pared, carp, r, encendida, persiana):
    """Hueco con jambas, cerco, dos hojas, vierteaguas y persiana a media altura."""
    p, f = .15, .055
    jm = tuple(c * .92 for c in pared[:3]) + (1.0,)
    P = fr.p
    for a, c in (((u0, v0), (u0, v1)), ((u0, v1), (u1, v1)), ((u1, v1), (u1, v0))):
        B.quad_uv('mp_enfoscado', [P(*a, 0), P(*a, -p), P(*c, -p), P(*c, 0)], [(0, a[1]), (p, a[1]), (p, c[1] + .01), (0, c[1] + .01)], jm, 'vc')
    B.box_frame('mp_hormigon', fr, u0 - .05, u1 + .05, v0 - .05, v0 + .004, -p, .045, (.95, .93, .90, 1), 'vc', 'ftlr')
    m = (u0 + u1) / 2
    for x0, y0, x1, y1 in ((u0, v0, u0 + f, v1), (u1 - f, v0, u1, v1), (u0 + f, v0, u1 - f, v0 + f), (u0 + f, v1 - f, u1 - f, v1), (m - f / 2, v0 + f, m + f / 2, v1 - f)):
        _q(B, 'flat', fr, x0, y0, x1, y1, -p + .035, carp)
    cae = (v1 - v0) * persiana
    if persiana > .02:
        _q(B, 'louver', fr, u0 + .01, v1 - cae, u1 - .01, v1, -p + .075, tuple(c * .9 for c in carp[:3]) + (1.0,))
    if persiana < .97:
        for x0, x1 in ((u0 + f, m - f / 2), (m + f / 2, u1 - f)):
            dentro = r.choice(VIDRIOS)                     # se sortea siempre: de día y de noche, la misma casa
            if encendida:
                _q(B, 'emit', fr, x0, v0 + f, x1, v1 - f, -p + .012, encendida, 'nb')
            else:
                _vidrio(B, fr, x0, v0 + f, x1, v1 - f, -p + .012, dentro)
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _plana(B, fr, u0, v0, u1, v1, r, carp, encendida):
    """Ventana de lejos: cerco claro y vidrio oscuro, sin hueco."""
    _q(B, 'flat', fr, u0 - .06, v0 - .06, u1 + .06, v1 + .06, .02, carp)
    dentro = r.choice(VIDRIOS)
    _q(B, 'emit', fr, u0, v0, u1, v1, .035, encendida, 'nb') if encendida else _vidrio(B, fr, u0, v0, u1, v1, .035, dentro)


FRANJAS = ('f_roda', 'f_forn', 'f_sindria', 'f_farmacia', 'f_ones', 'f_salobre')      # rótulos inventados (tools/world/signs_mp.py), uno por tienda
GENERO = dict(f_forn=('vimet', 'capsa_2', 'bosses'), f_sindria=('vimet', 'ampolles', 'llaunes', 'carto'), f_farmacia=('cremes', 'capsa_0', 'capsa_1'), f_ones=('cremes', 'ampolles'),
              f_roda=('capsa_3', 'carto'), f_salobre=('postals', 'carto'))
TOLDOS = (('#2f5f73', '#e9e2cf'), ('#8f3b2e', '#e9dcc0'), ('#4f6b4a', '#ece4cf'), ('#b98a3a', '#efe6d0'))


def _toldo_lejos(B, fr, W, r, estado, luz):
    """El toldo de una tienda que solo se ve desde el otro lado de la calle: franjas planas y faldón de ondas."""
    S = dict(abierto=1.25, medio=.70, recogido=.16)[estado]
    A, C = (b.hexa(c) for c in r.choice(TOLDOS))
    n = max(3, 2 * int(W / .60) + 1)
    for i in range(n):
        a, c = W * i / n, W * (i + 1) / n
        col = (*(C if i % 2 else A)[:3], luz)
        B.quad_uv('mp_lona', [fr.p(a, -.42 * S, S), fr.p(c, -.42 * S, S), fr.p(c, 0, 0), fr.p(a, 0, 0)], [(a, 0), (c, 0), (c, S * 1.08), (a, S * 1.08)], col, 'vc')
        B.poly('mp_lona', [fr.p(a, -.42 * S - .16, S), fr.p((a + c) / 2, -.42 * S - .21, S), fr.p(c, -.42 * S - .16, S), fr.p(c, -.42 * S, S), fr.p(a, -.42 * S, S)], col, 'vc', frame=fr)
    K.caja(B, fr, -.03, W + .03, -.07, .07, 0.0, .11, K.liso('#d9d6cc', .5), 'flrt', trozo=9)


def _calle(B, ctx, fr, u0, u1, suelo, r, encendido, cerrado, luz, nombre, lejos):
    """Tienda de barrio: puerta y luna sobre murete, dentro una estancia de verdad de 2,4 m de fondo con su género, rótulo y toldo."""
    v0, v1, p = suelo + .04, suelo + 2.50, .26
    W, H = u1 - u0, v1 - v0
    P = fr.p
    for a, c in (((u0, v0), (u0, v1)), ((u0, v1), (u1, v1)), ((u1, v1), (u1, v0)), ((u1, v0), (u0, v0))):
        B.quad_uv('mp_enfoscado', [P(*a, 0), P(*a, -p), P(*c, -p), P(*c, 0)], [(0, a[1]), (p, a[1]), (p, c[1] + .01), (0, c[1] + .01)], (.86, .84, .80, 1), 'vc')
    f = fr.sub(u0, v0, -p)
    marco = K.pint(r.choice(('#8d9193', '#5b3a26', '#2d3b38', '#e4e1d8')))
    if cerrado:
        K.lamina(B, 'shutter_metal', f, 0, W, 0, H, .06, (*K.pint(r.choice(('#9a9d9e', '#b9b6ab', '#6f8a86')))[:3], 1), None, 'vc', 1.2)
        if r.random() < .7:
            K.calca(B, r.choice(('pintada_a', 'pintada_b')), f, W * r.uniform(.35, .6), 1.15, .125, trozo=0)
        K.calca(B, 'esquitx', f, W / 2, .07, .125, min(W, 1.9), .13, .7, trozo=0)
    else:
        lado = r.random() < .5                               # la puerta, a un lado
        a, c = (0.0, .98) if lado else (W - .98, W)
        K.puerta_vidrio(B, f.sub(0.0 if lado else W, 0, .02), .98, 2.28, 0.0, 'i' if lado else 'd', '#8d9193', .35)
        K.cerco(B, f, a, a + .98, 2.28, H, -.05, .05, .045, marco)
        K.vidrio(B, f, a + .045, a + .935, 2.32, H - .045, 0.0, .4)
        a, c = (.98, W) if lado else (0.0, W - .98)
        K.caja(B, f, a, c, 0, .42, -.10, .09, (.92, .88, .82, 1), 'ft', 'mp_terrazo')
        n = max(1, int((c - a) / 1.7 + .5))
        K.cerco(B, f, a, c, .42, H, -.05, .05, .05, marco)
        for i in range(n):
            x0, x1 = a + .05 + (c - a - .1) * i / n, a + .05 + (c - a - .1) * (i + 1) / n
            K.vidrio(B, f, x0 + (.02 if i else 0), x1, .47, H - .05, 0.0, .30)
            if i:
                K.caja(B, f, x0 - .02, x0 + .02, .47, H - .05, -.04, .04, marco, 'frl')
        # estancia
        F_, alto = 2.4, 2.75
        q = f.sub(0, 0, -.06)
        cara = lambda g, w, h, mat, col: K.lamina(B, mat, g, 0, w, 0, h, 0, col, None, 'vc', .95)  # noqa: E731
        muro = _tinte(r.choice(('#e8e2d2', '#dfe6e4', '#efe0c4', '#d7dfd2')))
        cara(q.sub(0, 0, -F_), W, alto, 'mp_enfoscado', muro)
        cara(Frame(q.p(0, 0, 0), tuple(-v for v in q.W), q.V, q.U), F_, alto, 'mp_enfoscado', muro)
        cara(Frame(q.p(W, 0, -F_), q.W, q.V, tuple(-v for v in q.U)), F_, alto, 'mp_enfoscado', muro)
        cara(Frame(q.p(0, .004, 0), q.U, tuple(-v for v in q.W), q.V), W, F_, 'flat', K.liso(r.choice(('#8f8577', '#a08a6c', '#77787a')), .45))
        cara(Frame(q.p(0, alto, -F_), q.U, q.W, tuple(-v for v in q.V)), W, F_, 'flat', K.liso('#e2dfd6', .8))
        k = encendido[3] / .022 if encendido else 0.0
        for i in range(2):
            u = W * (.27 + .46 * i)
            K.caja(B, q, u - .60, u + .60, alto - .05, alto - .01, -1.35, -1.23, (1.0, .95, .86, .34 * k) if encendido else (.80, .82, .84, .012), 'frlb', 'emit')
        gen = GENERO.get(nombre, ('carto', 'capsa_0', 'ampolles'))
        for j in range(4):                                   # estantería del fondo
            v = .45 + .46 * j
            K.caja(B, q, .12, W - .12, v - .025, v, -F_ + .01, -F_ + .34, (1.45, 1.25, 1.05, 1.0), 'ftb', 'mp_madera')
            u = .2
            while u < W - .5:
                g = r.choice(gen)
                w_, h_ = K.SG.BAZAR.medida(g)
                e = min(1.0, .38 / h_, (W - .25 - u) / w_)
                if r.random() < .86:
                    K.genero(B, g, q, u + w_ * e / 2, v + h_ * e / 2 + .002, -F_ + .24, w_ * e, h_ * e)
                u += w_ * e + r.uniform(.02, .12)
        a, c = (W * .52, W - .25) if lado else (.25, W * .48)          # mostrador
        K.caja(B, q, a, c, 0, .96, -1.55, -1.05, _tinte(r.choice(('#7a5a3c', '#3f5d62', '#d9d3c4')), (.72, .71, .69)), 'frlt', 'mp_metal_pintado')
        K.caja(B, q, a - .03, c + .03, .96, 1.0, -1.58, -1.02, (1.6, 1.4, 1.2, 1), 'frlt', 'mp_madera')
        for i in range(3):                                   # género junto a la luna
            g = r.choice(gen)
            w_, h_ = K.SG.BAZAR.medida(g)
            e = min(1.0, .55 / h_)
            u = (W * .30 if not lado else W * .58) + (i - 1) * .62
            if .1 < u - w_ * e / 2 and u + w_ * e / 2 < W - .1:
                K.genero(B, g, q, u, .46 + h_ * e / 2, -.22, w_ * e, h_ * e)
                K.caja(B, q, u - .28, u + .28, 0, .455, -.52, -.14, (1.3, 1.15, 1.0, 1), 'ftrl', 'mp_madera')
        if encendido:
            import fotometria as F
            F.interior(ctx, q.p(W / 2, 2.35, -1.0), 'local', 3300 * k, 3300 if encendido[0] >= 1 else 4300)
    um = (u0 + u1) / 2
    if nombre:
        a = min(W + .16, 3.2)
        B.box_frame('mp_metal_pintado', fr, um - a / 2 - .03, um + a / 2 + .03, v1 + .27, v1 + .77, .0, .075, (.32, .32, .31, 1), 'vc', 'ftblr')
        K.rotulo(B, nombre, fr, um, v1 + .52, .078, a, a * .147, (.55 if encendido else 0.0), dorso=False)
    if not cerrado and r.random() < .75:
        estado = r.choice(('abierto', 'medio', 'recogido', 'abierto'))
        if lejos < 14:
            K.toldo(B, fr.sub(u0 - .10, v1 + .20, .02), W + .2, 1.25, .45, estado, r.choice(TOLDOS), .30, .20, .55, False, ('calle', round(um, 1), nombre or ''), luz=.10 if encendido else 0.0, onda=False)
        else:
            _toldo_lejos(B, fr.sub(u0 - .10, v1 + .20, .02), W + .2, r, estado, .10 if encendido else 0.0)
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _balcon(B, fr, u0, u1, v, r, pared, carp):
    """Losa de balcón con antepecho macizo o de barrotes."""
    s = .95
    B.box_frame('mp_hormigon', fr, u0, u1, v - .16, v, 0.0, s, (1.5, 1.46, 1.38, 1), 'vc', 'ftlrb')
    if r.random() < .5:
        for a in ((u0, u1, s - .11, s, 'ftk'), (u0, u0 + .11, 0.0, s - .11, 'ltr'), (u1 - .11, u1, 0.0, s - .11, 'ltr')):
            B.box_frame('mp_enfoscado', fr, a[0], a[1], v, v + .95, a[2], a[3], pared, 'vc', a[4])
        B.box_frame('mp_hormigon', fr, u0 - .02, u1 + .02, v + .95, v + .99, s - .13, s + .02, (1.5, 1.45, 1.36, 1), 'vc', 'ftkb')
    else:
        for h in (.08, .95):
            K.caja(B, fr, u0, u1, v + h, v + h + .035, s - .05, s - .015, carp, 'ftbk', trozo=9)
            for u in (u0, u1 - .035):
                K.caja(B, fr, u, u + .035, v + h, v + h + .035, 0.0, s - .05, carp, 'ltrb', trozo=9)
        n = max(3, int((u1 - u0) / .14))
        for i in range(n + 1):
            u = u0 + (u1 - u0 - .016) * i / n
            _q(B, 'flat', fr, u, v + .1, u + .016, v + .95, s - .03, carp)
            _q(B, 'flat', Frame(fr.p(0, 0, 0), tuple(-c for c in fr.U), fr.V, tuple(-c for c in fr.W)), -u - .016, v + .1, -u, v + .95, -s + .031, carp)


# ------------------------------------------------------------------------------------------------ cubiertas
def _obb(r):
    """Rectángulo de área mínima apoyado en una arista: centro, eje largo, medio largo, medio ancho."""
    P = np.array(r, float)
    mejor = None
    for a, c in zip(P, np.roll(P, -1, 0)):
        L = np.hypot(*(c - a))
        if L < .8:
            continue
        d = (c - a) / L
        n = np.array([-d[1], d[0]])
        s, t = P @ d, P @ n
        A = np.ptp(s) * np.ptp(t)
        if mejor is None or A < mejor[0]:
            mejor = (A, d * (s.max() + s.min()) / 2 + n * (t.max() + t.min()) / 2, d, np.ptp(s) / 2, np.ptp(t) / 2)
    A, c, d, a, h = mejor
    return (c, d, a, h, A) if a >= h else (c, np.array([-d[1], d[0]]), h, a, A)


def _tejado(B, c, d, a, h, y, r, cuatro, tinte):
    """Teja a cuatro aguas o a dos, con alero, frente y vientre."""
    v = .42
    n = np.array([-d[1], d[0]])
    a, h = a + v, h + v
    alto = h * .36
    q = max(.05, a - h) if cuatro else a
    en = lambda s, t, yy: (c[0] + d[0] * s + n[0] * t, yy, c[1] + d[1] * s + n[1] * t)  # noqa: E731
    f = math.hypot(h, alto)
    for k in (1, -1):
        B.quad_uv('roof_tiles', [en(-a * k, h * k, y), en(a * k, h * k, y), en(q * k, 0, y + alto), en(-q * k, 0, y + alto)][::1 if _arriba(en, a, h, q, k, y, alto) else -1],
                  [(0, 0), (2 * a, 0), (a + q, f), (a - q, f)][::1 if _arriba(en, a, h, q, k, y, alto) else -1], tinte, 'lm')
        p = [en(a * k, h * k, y), en(a * k, -h * k, y), en(q * k, 0, y + alto)]
        if cuatro:
            g = math.hypot(a - q, alto)
            _cara(B, 'roof_tiles', p, [(0, 0), (2 * h, 0), (h, g)], tinte, 'lm', arriba=True)
        else:
            _cara(B, 'mp_enfoscado', [en((a - v) * k, (h - v) * k, y), en((a - v) * k, -(h - v) * k, y), en((a - v) * k, 0, y + alto * .95)], [(0, 0), (2 * h, 0), (h, alto)], (.9, .88, .84, 1), 'lm', hacia=(d[0] * k, d[1] * k))
    e = [en(-a, -h, y), en(a, -h, y), en(a, h, y), en(-a, h, y)]
    for i in range(4):
        p, s = e[i], e[(i + 1) % 4]
        L = math.dist(p, s)
        m = ((p[0] + s[0]) / 2 - c[0], (p[2] + s[2]) / 2 - c[1])
        _cara(B, 'mp_hormigon', [(p[0], y - .13, p[2]), (s[0], y - .13, s[2]), (s[0], y + .01, s[2]), (p[0], y + .01, p[2])], [(0, 0), (L, 0), (L, .14), (0, .14)], (.9, .86, .80, 1), 'vc', hacia=m)
    _cara(B, 'mp_enfoscado', [(p[0], y - .13, p[2]) for p in e], [(p[0], p[2]) for p in e], (.8, .78, .74, 1), 'vc', arriba=False)


def _arriba(en, a, h, q, k, y, alto):
    p = [en(-a * k, h * k, y), en(a * k, h * k, y), en(q * k, 0, y + alto)]
    u, v = np.subtract(p[1], p[0]), np.subtract(p[2], p[0])
    return np.cross(u, v)[1] > 0


def _cara(B, mat, p, uv, col, modo, arriba=None, hacia=None):
    nn = np.cross(np.subtract(p[1], p[0]), np.subtract(p[2], p[0]))
    bien = (nn[1] > 0) == arriba if arriba is not None else nn[0] * hacia[0] + nn[2] * hacia[1] > 0
    B.quad_uv(mat, p if bien else p[::-1], uv if bien else uv[::-1], col, modo)


def _azotea(B, ring, y, peto, tinte, cerca):
    """Cubierta plana con su peto: cara interior, albardilla y suelo."""
    den = b.desplaza(ring, -.20, True)
    if b.area(den) <= 1 or not cerca:
        b.tapa(B, 'terrace', [ring], y + (peto if not cerca else 0), tinte, 'lm')
        return
    ab = lambda R, h: [(p[0], h, p[1]) for p in list(R) + [R[0]]]  # noqa: E731
    b.cinta(B, 'mp_enfoscado', ab(den, y), ab(den, y + peto), (.80, .78, .73, 1), 'vc')
    b.cinta(B, 'mp_hormigon', ab(b.desplaza(ring, .03, True), y + peto)[::-1], ab(b.desplaza(ring, -.23, True), y + peto)[::-1], (.95, .92, .88, 1), 'vc')
    b.tapa(B, 'terrace', [den], y, tinte, 'lm')


# ------------------------------------------------------------------------------------------------ un edificio
COMERCIO = {'6721501CF2462S_part1', '6721501CF2462S_part2', '6921104CF2462S_part1', '6820101CF2462S_part1'}
CHAPA = {'6820101CF2462S_part1', '6820101CF2462S_part2'}


NOMBRES = []


def _edificio(B, ctx, p, todos):
    r, luz = b.azar('edificio', p['id']), b.azar('luz', p['id'])      # luz: solo lo que cambia de noche
    ring = b.limpia([tuple(q) for q in p['anillos'][0]], .12)
    if len(ring) < 3 or not p['alto']:
        return
    if b.area(ring) < 0:
        ring = ring[::-1]
    A = b.area(ring)
    if A < 9:
        return
    cx, cz = (sum(q[k] for q in ring) / len(ring) for k in (0, 1))
    lejos = min(_lejos(ctx, *q) for q in ring)
    cerca, medio = lejos < CERCA, lejos < MEDIO
    n = max(1, p['plantas'])
    h20, h50, h85 = p['alto']
    alto = h50 if h50 < 3.7 * n + 1.8 else 3.05 * n + .5       # copas encima de la casa: se deduce de las plantas
    if alto < 2.0:
        return
    if n == 1 and alto > 5.8 and p['id'] not in CHAPA:
        n = 2
    X, Z = np.array(ring).T
    y0 = float(np.min(ctx.suelo(X, Z)))
    pared = _tinte(r.choice(PAREDES))
    if p['id'] in COMERCIO:
        pared = _tinte('#efe8d8')
    carp = r.choice(CARPINTERIAS)
    if p['id'] in CHAPA:
        pared = _tinte('#cfd2d2')
    c, d, la, lh, caja = _obb(ring)
    teja = p['id'] not in COMERCIO | CHAPA and n <= 2 and A / caja > .80 and lh > 1.6 and A < 330 and (h85 - h20 > .75 or r.random() < .45)
    alero = max(2.5 * n, alto - (lh * .18 if teja else 0))
    peto = 0.0 if teja else (.45 if A > 40 else .25)
    cima = alero + peto
    vecinos = [q for q in todos if q is not p and q['alto'] and math.hypot(q['c'][0] - cx, q['c'][1] - cz) < 60]
    comercio = p['id'] in COMERCIO
    for i in range(len(ring)):
        a, e = ring[i], ring[(i + 1) % len(ring)]
        L = math.dist(a, e)
        if L < .25:
            continue
        fr, W = b.marco(a, e, y0)
        nx, nz = fr.W[0], fr.W[2]
        # medianera: solo se ve lo que asoma por encima del vecino
        m = ((a[0] + e[0]) / 2 + nx * .18, (a[1] + e[1]) / 2 + nz * .18)
        tapa_ = max([q['alto'][1] for q in vecinos if q['dentro'](m)] or [0.0])
        if tapa_ >= cima - .15:
            continue
        s = [float(ctx.suelo(q[0], q[1])) - y0 for q in (e, a)]
        abajo = [(0.0, (tapa_ - .1) if tapa_ else s[0] - b.ENTERRADO), (W, (tapa_ - .1) if tapa_ else s[1] - b.ENTERRADO)]
        fuera = D.capa_en(m[0] + nx * 3.2, m[1] + nz * 3.2)[0]
        T = D.trazado()
        publico = fuera >= 0 and T['capas'][fuera]['tipo'] in ('acera', 'calzada', 'parcela') and comercio or fuera >= 0 and T['capas'][fuera]['tipo'] in ('acera', 'calzada')
        mira = (ANILLO_ := D.ANILLO) and (ANILLO_[0] - m[0]) * nx + (ANILLO_[1] - m[1]) * nz > 0
        huecos = []
        bal, calle_ = b.azar('balcon', p['id'], i), publico
        if not tapa_ and W > 1.9 and medio | (r.random() < .7):
            if comercio and publico and mira and cerca:
                k = max(1, int(W / 4.6))
                paso = W / k
                col = _tinte(r.choice(('#3f638f', '#94493f', '#cfc8b8', '#55776a', '#b0925a')), (.60, .60, .60))
                for j in range(k):
                    if paso < 2.2:
                        break
                    cerrado = r.random() < .22
                    enc = ctx.noche and not cerrado and luz.random() < .55 and luz.choice(((1.0, .80, .55, .020), (.88, .94, 1.0, .022)))
                    g = max(s) if W < 9 else float(np.interp((j + .5) * paso, (0, W), s))
                    if r.random() < .25:
                        col = _tinte(r.choice(('#3f638f', '#94493f', '#cfc8b8', '#55776a', '#b0925a')), (.60, .60, .60))
                    nombre = NOMBRES.pop(0) if NOMBRES and not cerrado else None
                    huecos.append(_calle(B, ctx, fr, j * paso + .45, (j + 1) * paso - .45, g, b.azar('tienda', p['id'], i, j), enc, cerrado, luz, nombre, lejos))
            elif p['id'] in CHAPA:
                if W > 12:
                    for j in range(int(W / 6)):
                        u = (j + .5) * W / int(W / 6)
                        huecos.append(_ventana(B, ctx, fr, u - 1.0, 3.0, u + 1.0, 3.9, pared, (.05, .14, .42, 1), r, None, 0.0)) if cerca else None
            else:
                k = int((W - .4) / r.uniform(2.3, 3.1))
                for pl in range(n):
                    base_v = pl * (alero / n)
                    if base_v + 2.35 > cima - .1 and pl:
                        continue
                    for j in range(k):
                        if r.random() < .14:
                            continue
                        an = r.choice((.55, .6, .6, .75, .8))
                        u = (j + .5) * W / k
                        v0 = max(s) * (pl == 0) + base_v + (1.0 if an > .5 else 1.3)
                        v1 = min(v0 + r.choice((1.15, 1.15, 1.3)), cima - .25)
                        if pl == 0 and publico and j == k // 2:
                            v0 = base_v + max(s) + .05
                            v1, an = v0 + 2.1, .55
                        baja = r.choice((0, 0, .25, .4, .6, 1.0, 1.0)) if cerca else 0.0
                        enc = ctx.noche and baja < .9 and luz.random() < (.32 if cerca else .24) and _luz_casa(luz)
                        if cerca:
                            if pl and lejos < 60 and calle_ and bal.random() < .5:
                                _balcon(B, fr, u - an - .55, u + an + .55, pl * (alero / n) + .02, bal, pared, carp)
                            huecos.append(_ventana(B, ctx, fr, u - an, v0, u + an, v1, pared, carp, r, enc, baja))
                            if enc and lejos < 45 and mira:
                                import fotometria as F
                                F.ventana(ctx, fr.p(u, (v0 + v1) / 2, .01), (nx, 0, nz), 2 * an, v1 - v0)
                        else:
                            _plana(B, fr, u - an, v0, u + an, v1, r, carp, enc)
        if not cerca and medio and n >= 3 and (W > 7 and calle_ and bal.random() < .7 or ctx.ficha.id == 'mp_plaza' and W > 5 and b.azar('terraza', p['id'], i).random() < .72):          # terrazas corridas de los bloques
            for pl in range(1, n):
                v = pl * (alero / n) + .02
                B.box_frame('mp_enfoscado', fr, .5, W - .5, v - .16, v, 0.0, 1.15, (.92, .90, .86, 1), 'vc', 'fblr')
                B.box_frame('mp_enfoscado', fr, .5, W - .5, v, v + .95, 1.05, 1.15, pared, 'vc', 'ftlr')
        b.muro(B, 'corrugated' if p['id'] in CHAPA else 'mp_enfoscado', fr, W, abajo, cima, huecos if cerca else (), pared, colision='plaster' if lejos < 12 else None)
        if cerca and lejos < 55 and not tapa_ and W > 1.5:       # el agua que baja del peto y la que salpica del suelo
            g = b.azar('churretes', p['id'], i)
            for k in range(int(W / 1.7)):
                u = (k + .5) * 1.7 + g.uniform(-.5, .5)
                if g.random() < .62 and .65 < u < W - .65:
                    nom, a, h = g.choice((('xorro_ampit', 1.2, .71), ('xorro_a', 3.4 * .36, 1.0), ('xorro_b', 3.4 * .36, 1.0)))
                    u_ = g.uniform(0, .6)
                    K.calca(B, nom, fr, u, cima - .04 - h / 2, .006, a, h, g.uniform(.25, .65), espejo=g.random() < .5, parte=(0, 0, 1, 1) if nom == 'xorro_ampit' else (u_, 0, u_ + .36, 1), trozo=0)
                if g.random() < .5 and .95 < u < W - .95 and not any(h_[0][0] - 1 < u < h_[1][0] + 1 for h_ in huecos if h_[0][1] < 1.0 + max(s)):
                    K.calca(B, g.choice(('esquitx', 'humitat')), fr, u, float(np.interp(u, (0, W), s)) + .30, .034, 1.9, .5, g.uniform(.3, .6), trozo=0)
        if cerca and not tapa_ and W > 1.2 and not (comercio and publico and mira):
            b.zocalo(B, 'mp_hormigon' if p['id'] in CHAPA else 'mp_enfoscado', fr, W, [(0, s[0]), (W, s[1])], .55, huecos, .025, tuple(c_ * .62 for c_ in pared[:3]) + (1.0,))
    if teja:
        _tejado(B, c, d, la, lh, y0 + alero, r, r.random() < .55, r.choice(((.86, .84, .84, 1), (.78, .76, .76, 1), (.92, .86, .82, 1))))
        if A / caja < .985:
            b.tapa(B, 'terrace', [ring], y0 + alero - .02, (.8, .76, .7, 1), 'lm')
    else:
        _azotea(B, ring, y0 + alero, peto, (.95, .94, .92, 1) if p['id'] in COMERCIO | CHAPA else r.choice(((.86, .66, .55, 1), (.90, .88, .84, 1), (.88, .74, .64, 1))), cerca)
        if lejos < 60 and A > 60:                             # máquinas de aire y antena, apartadas del borde
            g = b.azar('azotea', p['id'])
            for _ in range(min(3, 1 + int(A / 150))):
                q = (cx + g.uniform(-la * .45, la * .45) * d[0], cz + g.uniform(-la * .45, la * .45) * d[1])
                if b.dentro(q, b.desplaza(ring, -1.0, True)):
                    ctx.prop('ac_unit_01', q[0], q[1], g.choice((0, 1.57, 3.14)) + math.atan2(d[0], d[1]), y=y0 + alero)
    if p['id'] == '6721501CF2462S_part1':                    # alero de teja corrido hacia la plaza
        for i in range(len(ring)):
            a, e = ring[i], ring[(i + 1) % len(ring)]
            fr, W = b.marco(a, e, y0)
            if W > .3 and (D.ANILLO[0] - a[0]) * fr.W[0] + (D.ANILLO[1] - a[1]) * fr.W[2] > 0 and fr.W[2] > .2:
                P = fr.p
                B.quad_uv('roof_tiles', [P(0, cima - .42, .85), P(W, cima - .42, .85), P(W, cima - .08, 0), P(0, cima - .08, 0)], [(fr.u0, 0), (fr.u0 + W, 0), (fr.u0 + W, .92), (fr.u0, .92)], (1, .95, .9, 1), 'lm')
                _q(B, 'mp_hormigon', fr, 0, cima - .52, W, cima - .41, .85, (.9, .86, .8, 1))
                B.quad_uv('mp_enfoscado', [P(W, cima - .52, .85), P(0, cima - .52, .85), P(0, cima - .52, 0), P(W, cima - .52, 0)], [(0, 0), (W, 0), (W, .85), (0, .85)], (.85, .83, .79, 1), 'vc')


# ------------------------------------------------------------------------------------------------ cierres de parcela
def _tapias(B, ctx, partes):
    """Muretes y tapias en el borde de las parcelas que da a la calle, y una tapia sencilla entre vecinas."""
    plaza = ctx.ficha.id == 'mp_plaza'                       # dentro de la caja las pone pz_tapias.py
    hasta = 26 if plaza else 62
    T, C = D.trazado(), D.catastro()
    vistos = set()
    tipo_en = lambda x, z: (lambda k: T['capas'][k]['tipo'] if k >= 0 else '')(D.capa_en(x, z)[0])  # noqa: E731
    solar = (75.0, -92.0)
    for an in C['parcelas']:
        ring = b.limpia([tuple(q) for q in an[0]], .1)
        if len(ring) < 3 or plaza and any(b.dentro(p, ring) for p in ((0, 172), (36, 180))):      # las dos parcelas del paseo las cierra pz_v_avenida
            continue
        if b.area(ring) < 0:
            ring = ring[::-1]
        c = (sum(q[0] for q in ring) / len(ring), sum(q[1] for q in ring) / len(ring))
        if math.dist(c, D.ANILLO[:2]) < 26 or b.dentro((-15, -124), ring) or b.dentro((44, -125), ring) or b.dentro(solar, ring):
            continue
        r = b.azar('tapia', round(c[0]), round(c[1]))
        estilo = r.choice(('tapia', 'murete', 'murete', 'seto'))
        if b.dentro((-45, -45), ring):
            estilo = 'murete'
        tin = _tinte(r.choice(PAREDES))
        for i in range(len(ring)):
            a, e = ring[i], ring[(i + 1) % len(ring)]
            L = math.dist(a, e)
            m = ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2)
            if L < 1.0 or min(_lejos(ctx, *a), _lejos(ctx, *e), _lejos(ctx, *m)) > hasta or plaza and (len(ring) > 400 or L > 90 or max(_lejos(ctx, *a), _lejos(ctx, *e)) < 1 or ctx.en_caja(*m)):
                continue
            k = tuple(sorted((tuple(int(v * 2) for v in a), tuple(int(v * 2) for v in e))))
            if k in vistos:
                continue
            vistos.add(k)
            n = ((e[1] - a[1]) / L, -(e[0] - a[0]) / L)
            if any(b.dentro((m[0] + n[0] * s, m[1] + n[1] * s), q['anillos'][0]) for q in partes for s in (.3, -.3) if math.hypot(q['c'][0] - m[0], q['c'][1] - m[1]) < 40):
                continue
            calle = tipo_en(m[0] + n[0] * .7, m[1] + n[1] * .7) in ('acera', 'calzada')
            if not calle and tipo_en(m[0] + n[0] * .7, m[1] + n[1] * .7) != 'parcela':
                continue
            d = ((e[0] - a[0]) / L, (e[1] - a[1]) / L)
            tramos = [(0.0, L)]
            if calle and L > 9:                                # portón
                g = r.uniform(.25, .7) * L
                tramos = [(0.0, g - 1.6), (g + 1.6, L)]
                P = [(a[0] + d[0] * s - n[0] * .05, a[1] + d[1] * s - n[1] * .05) for s in (g - 1.6, g + 1.6)]
                fr, W = b.marco(*P, float(ctx.suelo(*P[0])))
                _q(B, 'corrugated', fr, .03, .06, W - .03, 1.85, 0.0, r.choice(((.42, .58, .50, 1), (.78, .76, .72, 1), (.62, .40, .30, 1)) if plaza else ((.10, .16, .13, 1), (.35, .34, .32, 1), (.20, .10, .07, 1))), 'lm')
                _q(B, 'corrugated', Frame(fr.p(W, 0, 0), tuple(-v for v in fr.U)), .03, .06, W - .03, 1.85, 0.0, (.60, .58, .55, 1) if plaza else (.25, .24, .23, 1), 'lm')
            dentro = -.12
            for s0, s1 in tramos:
                if s1 - s0 < .4:
                    continue
                q = [(a[0] + d[0] * s + n[0] * dentro, a[1] + d[1] * s + n[1] * dentro) for s in (s0, s1)]
                alto = dict(tapia=1.95, murete=.95, seto=.55)[estilo] if calle else 1.7
                b.murete(B, q, ctx.suelo, alto, .18, 'mp_enfoscado', vuelo=.025, canto=.05, tinte=tin if calle else (.85, .82, .77, 1), colision=None, paso=5.0)
                if calle and estilo in ('murete', 'seto'):     # adelfas por encima del murete
                    for j in range(int((s1 - s0) / 2.1)):
                        s = s0 + (j + .5) * 2.1 + r.uniform(-.3, .3)
                        if r.random() < .8:
                            ctx.prop('mp_adelfa', a[0] + d[0] * s - n[0] * 1.15, a[1] + d[1] * s - n[1] * 1.15, r.uniform(0, 6.28), escala=r.uniform(.72, 1.05))


# ------------------------------------------------------------------------------------------------ árboles
def _arboles(ctx, partes):
    """Un árbol por copa del LiDAR: máximos de altura fuera de los edificios. Pino si pasa de siete metros; si no, hoja ancha."""
    region = D.REGIONES[ctx.ficha.region]['datos']
    X, Z = np.meshgrid(np.arange(region[0] + 2, region[2] - 2, 1.0), np.arange(region[1] + 2, region[3] - 2, 1.0))
    H = D.superficie(X, Z) - D.terreno(X, Z)
    for q in partes:
        R = np.array(q['anillos'][0])
        x0, z0, x1, z1 = *(R.min(0) - 1), *(R.max(0) + 1)
        k = (X > x0) & (X < x1) & (Z > z0) & (Z < z1)
        k[k] = D._dentro(b.desplaza(q['anillos'][0], 1.0 if b.area(q['anillos'][0]) > 0 else -1.0, True), X[k], Z[k])
        H[k] = 0
    H = np.where(H > 24, 0, H)
    G = D._difumina(H, 1.1)
    puestos = [a['p'] for a in D.trazado()['alcorques']] + list(MIOS)
    out = []
    for i in np.argsort(-G.ravel())[:12000]:
        h, x, z = float(H.flat[i]), float(X.flat[i]), float(Z.flat[i])
        if G.flat[i] < 2.4:
            break
        sep = 2.2 + .28 * h
        if any(abs(x - p[0]) < sep and abs(z - p[1]) < sep for p in puestos):
            continue
        puestos.append((x, z))
        out.append((x, z, max(h, float(G.flat[i]))))
    x0, z0, x1, z1 = ctx.ficha.caja
    n, plaza, libres = 0, ctx.ficha.id == 'mp_plaza', []
    if plaza:
        from . import pz_edificios, pz_tapias
        libres = [q[:3] for q in pz_tapias.PASOS] + [(q[1][0], q[1][2], q[2] + 1.0) for q in pz_edificios.PASOS] + [(x, z, 1.0) for q in pz_tapias.SUELTOS for x, z in q[0]]
    for x, z, h in sorted(out, key=lambda t: _lejos(ctx, t[0], t[1])):
        lejos = _lejos(ctx, x, z)
        r = b.azar('arbol', round(x), round(z))
        if lejos == 0 and not plaza or lejos > 170 or (lejos > 95 and r.random() < .45):
            continue
        k = D.capa_en(x, z)[0]
        if k >= 0 and D.trazado()['capas'][k]['tipo'] == 'calzada':
            continue
        if plaza and lejos == 0 and (k < 0 or D.trazado()['capas'][k]['tipo'] != 'parcela' or any(math.hypot(x - q[0], z - q[1]) < 1.6 + q[2] / 2 for q in libres)):
            continue                                          # en la caja, solo dentro de las fincas y sin estorbar en los pasos
        if h > 6.8:
            pid, e = r.choice(('mp_pino_01', 'mp_pino_02')), min(1.55, h / 11.9)
        elif h > 3.4:
            pid, e = 'mp_platano_joven', h / 6.9
        else:
            pid, e = 'mp_adelfa', h / 2.5
        ctx.prop(pid, x, z, r.uniform(0, 6.28), escala=max(.55, min(1.6, e)), y=float(D.terreno(x, z)) if k < 0 else None)
        n += 1
        if n >= (300 if plaza else 190):
            break
    print(f'[entorno] {n} árboles de {len(out)} copas')


MIOS = [(36.0, -82.5), (47.5, -80.5), (13.2, -100.2), (15.4, -100.5), (27.5, -98.5), (35.8, -41.4), (6.4, -42.3)]     # los que se colocan a mano


# ------------------------------------------------------------------------------------------------ terreno de alrededor
def _alrededor(B, ctx):
    ax0, az0, ax1, az1 = D.ambito()
    r0, s0, r1, s1 = D.REGIONES[ctx.ficha.region]['datos']
    # corona hasta el final del relieve fino
    xs = np.unique(np.concatenate([np.linspace(r0, ax0, 7), np.linspace(ax0, ax1, 13), np.linspace(ax1, r1, 7)]))
    zs = np.unique(np.concatenate([np.linspace(s0, az0, 5), np.linspace(az0, az1, 13), np.linspace(az1, s1, 17)]))
    X, Z = np.meshgrid(xs, zs)
    Y = D.terreno(X, Z)
    borde = (X >= ax0 - .01) & (X <= ax1 + .01) & (Z >= az0 - .01) & (Z <= az1 + .01)
    Y = np.where(borde, np.minimum(Y, D.altura(np.clip(X, ax0 + .05, ax1 - .05), np.clip(Z, az0 + .05, az1 - .05))) - .06, Y)
    w = len(xs)
    P = np.stack([X, Y, Z], -1).reshape(-1, 3)
    T = [t for i in range(len(zs) - 1) for j in range(w - 1) if not (xs[j] >= ax0 - .01 and xs[j + 1] <= ax1 + .01 and zs[i] >= az0 - .01 and zs[i + 1] <= az1 + .01)
         for v in (i * w + j,) for t in ((v, v + w, v + w + 1), (v, v + w + 1, v + 1))]
    b.malla(B, 'mp_tierra', P.tolist(), T, [(p[0], -p[2]) for p in P], (.80, .80, .72, 1), 'nb', True)
    # las calles siguen
    for q, an in (([(-40, -90), (-88, -100.7), (-169, -118.8)], 7.2), ([(17.8, -186), (17.8, -234)], 6.6), ([(90, -128), (169, -186)], 14.0), ([(90, -50), (169, -31)], 15.0), ([(20, -13), (20, 120)], 8.0), ([(-46, -11), (-150, 90)], 9.0), ([(-88, -84), (-169, -103)], 8.0)):
        L, R = b.desplaza(q, an / 2), b.desplaza(q, -an / 2)
        n = 14
        f = lambda K: [(float(np.interp(t, np.linspace(0, 1, len(K)), [p[0] for p in K])), float(np.interp(t, np.linspace(0, 1, len(K)), [p[1] for p in K]))) for t in np.linspace(0, 1, n)]  # noqa: E731, B023
        L, R = f(L), f(R)
        V, U = [], []
        for i in range(n):
            y = max(float(D.terreno(*L[i])), float(D.terreno(*R[i])), float(D.terreno((L[i][0] + R[i][0]) / 2, (L[i][1] + R[i][1]) / 2))) + .05
            V += [(L[i][0], y, L[i][1]), (R[i][0], y, R[i][1])]
            U += [(i * 7.0, 0.0), (i * 7.0, an)]
        fuera = lambda t: any(not (ax0 < V[k][0] < ax1 and az0 < V[k][2] < az1) for k in t)  # noqa: E731, B023
        T = [t for i in range(n - 1) for t in ((2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2)) if fuera(t)]
        nn = np.cross(np.subtract(V[1], V[0]), np.subtract(V[3], V[0]))
        b.malla(B, 'mp_asfalto_viejo', V, T if nn[1] > 0 else [t[::-1] for t in T], U, (.75, .75, .76, 1), 'nb', True)
    # y más allá, rejilla gruesa con sus casas y arboledas por clases
    h = D.horizonte()
    M, K, m, c = h['cota'], h['clase'], h['medio'], h['celda']
    n = M.shape[0]
    e = (np.arange(n) + .5) * c - m
    X, Z = np.meshgrid(e, e)
    dentro = (X > r0 + c) & (X < r1 - c) & (Z > s0 + c) & (Z < s1 - c)
    Y = np.where(dentro, M - 6.0, M)
    Y = np.where(K == 5, np.minimum(Y, -.4), Y)
    I = np.arange(0, n, 2)
    P = np.stack([X[np.ix_(I, I)], Y[np.ix_(I, I)], Z[np.ix_(I, I)]], -1).reshape(-1, 3)
    w = len(I)
    seco = (K[np.ix_(I, I)] != 5).ravel()
    # en el mapa entero no pasa por debajo de lo trazado: el fondo del barranco es más hondo que ella y saldría por encima
    bajo = dentro[np.ix_(I, I)].ravel() & (ctx.ficha.id == 'mp_plaza')
    T = [t for i in range(w - 1) for j in range(w - 1) for v in (i * w + j,) if seco[[v, v + 1, v + w, v + w + 1]].any() and not bajo[[v, v + 1, v + w, v + w + 1]].all() for t in ((v, v + w, v + w + 1), (v, v + w + 1, v + 1))]
    b.malla(B, 'mp_tierra', P.tolist(), T, [(p[0], -p[2]) for p in P], (.66, .68, .56, 1), 'nb', True)
    ejes = [math.atan2(*q) for q in ((-1, .2256), (-.05, -1), (.62, -.45), (.97, .23), (0, 1), (-.72, .70))]     # por donde se cuelan las calles
    cx, cz = ctx.ficha.caja[0] / 2 + ctx.ficha.caja[2] / 2, (ctx.ficha.caja[1] + ctx.ficha.caja[3]) / 2
    casas, matas = [], []
    for i in range(n):
        for j in range(n):
            x, z = X[i, j], Z[i, j]
            if r0 < x < r1 and s0 < z < s1 or K[i, j] in (0, 4, 5) and h['tejado'][i, j] < 6 and K[i, j] != 0:
                continue
            R = math.hypot(x - cx, z - cz)
            a = math.atan2(x - cx, z - cz)
            if min(abs((a - q + math.pi) % (2 * math.pi) - math.pi) for q in ejes) > .16 or R > 620:
                continue
            r = b.azar('lejos', i, j)
            if K[i, j] in (2, 3) or h['tejado'][i, j] >= 6:
                casas.append((x + r.uniform(-2, 2), M[i, j], z + r.uniform(-2, 2), r))
            elif r.random() < (.9 if K[i, j] == 1 else .22) and not _ante_el_mar(ctx, x, z):
                matas.append((x + r.uniform(-5, 5), M[i, j], z + r.uniform(-5, 5), r))
    for x, y, z, r in casas:
        a, l_, h_ = r.choice((0, math.pi / 2)) + r.uniform(-.05, .05), r.uniform(4, 7), r.choice((3.4, 6.2, 6.6, 7.0, 9.4 if z > 150 else 6.4, 14.0 if z > 260 else 6.0))
        fr = Frame((x, y - 1.0, z), (math.cos(a), 0, -math.sin(a)), (0, 1, 0), (math.sin(a), 0, math.cos(a)))
        t = _tinte(r.choice(PAREDES))
        w_ = r.uniform(3.6, 5.2)
        B.box_frame('mp_enfoscado', fr, -l_, l_, 0, h_ + 1, -w_, w_, t, 'nb', 'flrk')
        B.box_frame('terrace', fr, -l_ - .3, l_ + .3, h_ + 1, h_ + 1.25, -w_ - .3, w_ + .3, r.choice(((.82, .56, .45, 1), (.85, .62, .50, 1), (.9, .88, .84, 1))), 'nb', 't')
        if (cz - z) * fr.W[2] + (cx - x) * fr.W[0] < 0:
            fr = Frame(fr.O, tuple(-v for v in fr.U), (0, 1, 0), tuple(-v for v in fr.W))
        luz = b.azar('luz lejos', round(x), round(z))
        for k in range(int(h_ / 3)):
            for s in (-.55, .1, .62):
                on = ctx.noche and luz.random() < .3
                _q(B, 'emit' if on else 'flat', fr, s * l_, 1.9 + 3 * k, s * l_ + 1.2, 3.1 + 3 * k, w_ + .05, _luz_casa(luz) if on else (.05, .055, .06, 1), 'nb')
    for x, y, z, r in matas:
        _mata(B, x, y, z, r.uniform(2.6, 4.6), r.uniform(4.5, 9.5), r)
    print(f'[entorno] lejos: {len(casas)} casas y {len(matas)} árboles')


def _ante_el_mar(ctx, x, z):
    """En la plaza, el abanico de mar que se ve desde la pasarela (CLAROS de cielos/hace_cielo.py): ahí una copa sin tronco flotaba sobre el agua."""
    if ctx.ficha.id != 'mp_plaza' or z < 148.5:
        return False
    return abs(math.degrees(math.atan2(z - 140.0, x - 18.7)) - 88.5) < 32.0 + 14.0


def _mata(B, x, y, z, R, H, r):
    """Copa lejana: bulto de tres anillos, sin tronco."""
    pts, tris = [], []
    for k, (h, f) in enumerate(((.30, .55), (.58, 1.0), (.84, .68))):
        a0 = r.uniform(0, 6)
        pts += [(x + R * f * r.uniform(.8, 1.15) * math.cos(a0 * 0 + i * 1.0472 + k * .5), y + H * h * r.uniform(.94, 1.06), z + R * f * r.uniform(.8, 1.15) * math.sin(i * 1.0472 + k * .5)) for i in range(6)]
    pts.append((x, y + H, z))
    for k in range(2):
        for i in range(6):
            p, q = k * 6 + i, k * 6 + (i + 1) % 6
            tris += [(p, q, q + 6), (p, q + 6, p + 6)]
    tris += [(12 + i, 12 + (i + 1) % 6, 18) for i in range(6)]
    P = np.array(pts)
    nn = np.cross(P[tris[0][1]] - P[tris[0][0]], P[tris[0][2]] - P[tris[0][0]])
    if nn[0] * (P[tris[0][0]][0] - x) + nn[2] * (P[tris[0][0]][2] - z) < 0:
        tris = [t[::-1] for t in tris]
    b.malla(B, 'mp_cesped', pts, tris, [(p[0] + p[1], p[2] + p[1]) for p in pts], (.42, .50, .34, 1), 'nb', True)


# ------------------------------------------------------------------------------------------------ farolas y ventanas lejanas
def farolas(ctx):
    """Báculos de las calles de alrededor: (x, z, rumbo hacia la calzada, tipo de lámpara)."""
    out = []
    for i in range(6):                                       # avenida del oeste, a los dos lados
        s = 12 + i * 24
        x, z = -34 - .975 * s, -87.0 - .2256 * s
        out += [(x + .3, z - 3.4, (.2256, .975), 'led'), (x - 9, z + 12.6, (-.2256, -.975), 'led')]
    out += [(13.0, -138 - i * 26, (1, 0), 'sodio') for i in range(3)] + [(29.2, -126 - i * 26, (-1, 0), 'sodio') for i in range(3)]
    out += [(58 + i * 19, -111.5 - i * 15.6, (.55, .83), 'sodio') for i in range(3)]
    out += [D.polar(a, 46.6) + (tuple(-v for v in _rumbo(a)), 'sodio') for a in (64, 96, 140, 176, 215, 250)]
    return out


def _rumbo(a):
    return math.sin(math.radians(a)), -math.cos(math.radians(a))


def _alumbrado(B, ctx):
    for x, z, d, tipo in farolas(ctx):
        k = D.capa_en(x, z)[0]
        if _lejos(ctx, x, z) <= 0 or k < 0 or D.trazado()['capas'][k]['tipo'] == 'calzada':
            continue
        y = float(ctx.suelo(x, z))
        g = (.30, .31, .32, 1)
        B.cylinder('mp_metal_pintado', (x, y - .05, z), .085, 8.0, 8, g, 'vc', radius_top=.05)
        B.tube('mp_metal_pintado', [(x, y + 7.8, z), (x + d[0] * .5, y + 8.35, z + d[1] * .5), (x + d[0] * 1.5, y + 8.5, z + d[1] * 1.5)], .035, seg=6, color=g)
        c = (x + d[0] * 1.75, y + 8.44, z + d[1] * 1.75)
        B.obox('mp_metal_pintado', c, (.24, .12, .62), math.atan2(d[0], d[1]), (.45, .46, .47, 1), 'vc')
        if ctx.noche:
            import fotometria as F
            F.farola(ctx, tipo, (c[0], c[1] - .03, c[2]), d)
            B.obox('emit', (c[0], c[1] - .012, c[2]), (.17, .01, .40), math.atan2(d[0], d[1]), (1.0, .55, .16, .55) if tipo == 'sodio' else (1.0, .93, .82, .55), 'nb', 'b')


# ------------------------------------------------------------------------------------------------
def construir(B, ctx):
    if ctx.solo_desgaste or D.trazado() is None:
        return
    partes = []
    for p in D.catastro()['partes']:
        R = p['anillos'][0]
        q = dict(p, c=(sum(v[0] for v in R) / len(R), sum(v[1] for v in R) / len(R)))
        q['dentro'] = lambda m, R=R: b.dentro(m, R)
        partes.append(q)
    n = 0
    NOMBRES[:] = FRANJAS
    for p in partes:
        if ctx.reservada(p['id']) or p['id'].startswith('6720203CF2462S'):
            continue
        t = B.tri_count
        _edificio(B, ctx, p, partes)
        n += B.tri_count > t
    t1 = B.tri_count
    _tapias(B, ctx, partes)
    t2 = B.tri_count
    _alrededor(B, ctx)
    t3 = B.tri_count
    _alumbrado(B, ctx)
    print(f'[entorno] {n} edificios; tapias {t2 - t1}, alrededores {t3 - t2}, farolas {B.tri_count - t3} triángulos')
    _arboles(ctx, partes)
    for x, z, e in ((36.0, -82.5, 1.05), (47.5, -80.5, 1.12)):
        ctx.prop('mp_chopo_01', x, z, x, escala=e)
    for x, z, e in ((35.8, -41.4, 1.05), (6.4, -42.3, 1.1)):
        ctx.prop('mp_palmera_canaria', x, z, x, escala=e)
