"""Vestir fachadas de la plaza entera por encima de lo que levanta `Obra`, sin tocar el archivo del edificio.

    from . import pz_viste as V
    O = V.obra(B, ctx)                                        # los edificios declarados, sin dibujar
    c = V.cuerpo(O, '6820708CF2462S_part3')
    V.fachada(O, c, cornisa=1, imposta='#e9dcc8', recerco='#e9dcc8', reja='#2a2a2c', bajantes=1, cable=True, clave='bar')
    p = V.pano(O, c, (5.7, -11.6))                            # la cara más cercana a ese punto: p.fr, p.W, p.tr, p.H, p.suelo(u)
    V.balcon(O, p.fr, 1.0, 6.0, y, 1.1, clave=3)              # lo que hay en un balcón: toallas, plantas, tendedero, silla, toldo

En los paños v es la cota sobre el mar y u va de izquierda a derecha visto desde fuera, como en pz_edif_comun. Nada de aquí choca ni añade
coberturas (la posición de los bots es parte del equilibrio): lo que se ponga a menos de 2,2 m del suelo no puede salir más de 25 cm de la pared.
"""
import math
from types import SimpleNamespace as NS

import numpy as np

import fotometria as F
from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_paleta as P

HIERRO, CABLE, CAL = K.liso('#2c2d2f', .5), (.045, .043, .040, .8), '#e4ded0'
TOLDOS = (('#4b6a5e', '#4b6a5e'), ('#8a4438', '#e6dcc2'), ('#4a6a85', '#e6dcc2'), ('#a98a55', '#a98a55'), ('#4b6a5e', '#e6dcc2'))


def obra(B, ctx):
    from . import pz_edificios as E
    return E.obra(B, ctx)


def cuerpo(O, pid):
    return next(c for c in O.cuerpos if c.id == pid)


# ------------------------------------------------------------------------------------------------ paños
def _mano(O, c):
    m = {}
    for k, h in enumerate(c.extra):
        if isinstance(h[0], tuple):
            i, u = O.cerca(c, h[0])
            h = (i, u, *h[1:])
        m.setdefault(O.arista(c, h[0]), []).append((k, h))
    if c.puerta:
        for j, q in enumerate(c.puerta if isinstance(c.puerta, list) else [c.puerta]):
            i, u = O.cerca(c, q) if isinstance(q, tuple) else (O.arista(c, q), 'c')
            m.setdefault(i, []).append((100 + j, (i, u, 'p', 1.0, None, None)))
    return m


def panos(O, c):
    """Las caras vistas de un cuerpo: fr, W, tr (tramos), H (huecos que de verdad se abren), k0 y k1 (inglete de las esquinas u = 0 y u = W)."""
    if getattr(c, 'panos', None) is not None:
        return c.panos
    n, R, mano, out = len(c.ring), c.ring, _mano(O, c), []
    for i in range(n):
        p, q = R[i], R[(i + 1) % n]
        if math.dist(p, q) < .05:
            continue
        fr, W = b.marco(p, q)
        tr = [] if i in c.quita else O.tramos(c, fr, W)

        def giro(a, m, e):
            x0, z0, x1, z1 = m[0] - a[0], m[1] - a[1], e[0] - m[0], e[1] - m[1]
            return math.tan(max(-1.2, min(1.2, math.atan2(x0 * z1 - z0 * x1, x0 * x1 + z0 * z1))) / 2)
        o = NS(i=i, fr=fr, W=W, tr=tr, H=[], k0=giro(p, q, R[(i + 2) % n]), k1=giro(R[i - 1], p, q), c=c)
        o.suelo = lambda u, w=.25, f=fr: O.suelo(*[f.p(u, 0, w)[k] for k in (0, 2)])
        for u0, u1, base in tr:
            sv = o.suelo if base is None else (lambda u, y=base: y)
            o.H += [h for h in O._huecos(c, i, fr, W, mano.get(i, ())) if h.u0 > u0 + .06 and h.u1 < u1 - .06 and h.v1 < c.cima - .1 and h.v0 > max(sv(h.u0), sv(h.u1)) + (.35 if h.auto and h.tipo == 'v' else -.6)]
        out.append(o)
    c.panos = out
    return out


def pano(O, c, p):
    i, u = O.cerca(c, p)
    o = next(q for q in panos(O, c) if q.i == i)
    o.u = u
    return o


# ------------------------------------------------------------------------------------------------ piezas largas
def _plano(mat, col, rug=.8):
    """Las piezas delgadas de mortero o de chapa van en «flat», con el mismo color: así no abren una malla más por material en cada trozo de 48 m."""
    if mat == 'mp_enfoscado':
        return 'flat', (*(min(1.0, v * m) for v, m in zip(col[:3], K.MEDIA_ENF)), rug)
    if mat in ('mp_chapa', 'mp_metal_pintado'):
        return 'flat', (*(min(1.0, v * m) for v, m in zip(col[:3], K.MEDIA_METAL)), .5)
    return mat, col


def moldura(B, fr, u0, u1, v, perfil, col, mat='mp_enfoscado', k0=None, k1=None, paso=3.2):
    """Perfil abierto [(dv, w), …] de abajo arriba corrido de u0 a u1. k0, k1: inglete de la esquina (None: tapado a escuadra)."""
    mat, col = _plano(mat, col)
    n = max(1, int(math.ceil((u1 - u0) / paso - .2)))
    X = [u0 + (u1 - u0) * i / n for i in range(n + 1)]
    en = lambda i, q: fr.p(X[i] - (q[1] * k0 if i == 0 and k0 else 0) + (q[1] * k1 if i == n and k1 else 0), v + q[0], q[1])  # noqa: E731
    for i in range(n):
        s = 0.0
        for a, e in zip(perfil, perfil[1:]):
            d = math.dist(a, e)
            B.quad_uv(mat, [en(i, a), en(i + 1, a), en(i + 1, e), en(i, e)], [(fr.u0 + X[i], s), (fr.u0 + X[i + 1], s), (fr.u0 + X[i + 1], s + d), (fr.u0 + X[i], s + d)], col, 'vc')
            s += d
    for i, k in ((0, k0), (n, k1)):
        if k is None:
            Q = [fr.p(X[i], v + a, w) for a, w in perfil]
            B.poly(mat, Q if i == 0 else Q[::-1], col, 'vc')


CORNISA = {1: [(-.20, 0), (-.20, .035), (-.12, .045), (-.09, .10), (0, .10)], 2: [(-.30, 0), (-.30, .04), (-.22, .05), (-.16, .10), (-.12, .10), (-.10, .16), (0, .16), (0, .0)], 3: [(-.10, 0), (-.10, .06), (0, .06)]}
IMPOSTA = [(-.16, 0), (-.16, .025), (-.02, .035), (0, 0)]


def tramos_en(o, v, holgura=.03):
    """Trozos del paño libres de huecos a la altura v (para impostas y cables)."""
    out = []
    for u0, u1, base in o.tr:
        if base is not None and base > v:
            continue
        x = u0
        for h in sorted((h for h in o.H if h.v0 - holgura < v < h.v1 + holgura + .16 and h.u1 > u0 and h.u0 < u1), key=lambda h: h.u0):
            if h.u0 - x > .05:
                out.append((x, h.u0))
            x = max(x, h.u1)
        if u1 - x > .05:
            out.append((x, u1))
    return out


def corre(B, o, v, perfil, col, mat='mp_enfoscado', **k):
    for u0, u1 in tramos_en(o, v):
        moldura(B, o.fr, u0, u1, v, perfil, col, mat, o.k0 if u0 < .06 else None, o.k1 if u1 > o.W - .06 else None, **k)


def recerco(B, fr, h, col, g=.11, w=.02, mat='mp_enfoscado', abajo=False):
    """Cerco de mortero alrededor de un hueco."""
    mat, col = _plano(mat, col)
    a, e, v0, v1 = h.u0, h.u1, h.v0, h.v1
    L = [((a - g, v0 - (g if abajo else 0)), (a, v0), (a, v1), (a - g, v1 + g)), ((a, v1), (e, v1), (e + g, v1 + g), (a - g, v1 + g)), ((e, v0), (e + g, v0 - (g if abajo else 0)), (e + g, v1 + g), (e, v1))]
    if abajo:
        L.append(((a - g, v0 - g), (e + g, v0 - g), (e, v0), (a, v0)))
    for q in L:
        B.quad_uv(mat, [fr.p(*p, w) for p in q], [(fr.u0 + p[0], p[1]) for p in q], col, 'vc')
    for p, q in (((a - g, v1 + g), (a - g, v0)), ((e + g, v0), (e + g, v1 + g)), ((e + g, v1 + g), (a - g, v1 + g))):
        B.quad_uv(mat, [fr.p(*p, 0), fr.p(*q, 0), fr.p(*q, w), fr.p(*p, w)], [(0, 0), (1, 0), (1, w), (0, w)], C.gris(col, .85), 'vc')


def bajante(B, fr, u, v0, v1, col='#cfc6b4', w=.065, r=.045, clave=0, mancha=True):
    """Bajante de cinco caras con abrazaderas, tramo de hierro abajo y el chorretón al pie."""
    c, hi = K.liso(col, .5), K.liso('#6f5c50', .6)
    n = max(1, int((v1 - v0 - 1.3) / 3.6 + .5))
    B.tube('flat', [fr.p(u, v0 + 1.3 + (v1 - v0 - 1.3) * k / n, w) for k in range(n + 1)], r, seg=5, color=c)
    B.tube('flat', [fr.p(u, v0 + 1.34, w), fr.p(u, v0 + .14, w), fr.p(u, v0 + .04, w + .08)], r + .007, seg=5, color=hi)
    for v in np.arange(v0 + .5, v1 - .2, 1.9):
        B.box_frame('flat', fr, u - r - .012, u + r + .012, v, v + .03, 0, w + r + .010, K.liso('#77797b', .5), 'vc', 'frltb')
    if mancha:
        K.calca(B, 'esquitx', fr, u, v0 + .14, .004, 1.1, .26, .9, trozo=0)


def canalon(B, fr, u0, u1, v, w, col='#b9b2a2'):
    c = K.pint(col)
    P_ = [(.0, .0), (-.06, .012), (-.085, .055), (-.06, .10), (.01, .11)]
    moldura(B, fr.sub(0, 0, w), u0, u1, v, P_, c, 'mp_metal_pintado', paso=2.6)


def cable(B, fr, P_, r=.012, col=CABLE, comba=.05, grapa=2.4):
    """Cable grapado a la fachada: de punto a punto con su comba. P_: [(u, v, w), …]"""
    Q = [P_[0]]
    for a, e in zip(P_, P_[1:]):
        L = math.dist(a, e)
        m = max(1, int(L / grapa + .5)) if abs(e[0] - a[0]) > .5 else 1
        for i in range(m):
            for t in ((.5, 1.0) if m > 1 or abs(e[0] - a[0]) > .5 else (1.0,)):
                s = (i + t) / m
                q = [a[k] + (e[k] - a[k]) * s for k in range(3)]
                if t == .5:
                    q[1] -= comba * min(1.0, L / m / 1.6)
                Q.append(tuple(q))
    B.tube('plastic', [fr.p(*q) for q in Q], r, seg=3, color=col, mode='vc')


def reja(B, fr, h, col='#2a2a2c', sep=.15, vuelo=.05):
    """Reja de cuadradillo delante de un hueco."""
    c = K.liso(col, .5)
    a, e, v0, v1, w = h.u0 - .05, h.u1 + .05, h.v0 - .04, h.v1 + .04, vuelo
    for v in (v0 + .05, (v0 + v1) / 2, v1 - .05):
        B.box_frame('flat', fr, a, e, v - .012, v + .012, w - .005, w + .005, c, 'vc', 'ftb')
        for u, k in ((a, 'lt'), (e, 'rt')):
            B.box_frame('flat', fr, u - .01, u + .01, v - .01, v + .01, 0, w, c, 'vc', k)
    n = max(3, int((e - a) / sep))
    for i in range(n + 1):
        u = a + (e - a) * i / n
        for x0, w0, x1, w1 in ((u - .008, w - .006, u, w + .014), (u, w + .014, u + .008, w - .006)):       # barrote en cuña: dos caras
            B.quad_uv('flat', [fr.p(x0, v0, w0), fr.p(x1, v0, w1), fr.p(x1, v1, w1), fr.p(x0, v1, w0)], [(0, v0), (.01, v0), (.01, v1), (0, v1)], c, 'vc')


def faja(B, o, alto, col, mat='mp_azulejo', w=.032, u=None, v=None, remate=None, trozo=.9, hondo=.05):
    """Franja de la pared desde el suelo hasta `alto` (a nivel: cota v, o `alto` sobre el punto más alto del suelo), cortada en puertas y ventanas: zócalo de
    azulejo, de piedra o de tabla. remate: color de la tira de arriba. hondo: lo que se entierra (más, donde el suelo dibujado queda por debajo del calculado)."""
    fr = o.fr
    for u0, u1, base in o.tr:
        if base is not None:
            continue
        u0, u1 = (max(u0, u[0]), min(u1, u[1])) if u else (u0, u1)
        if u1 - u0 < .2:
            continue
        t = v if v is not None else max(o.suelo(u0), o.suelo(u1)) + alto
        X = sorted({u0, u1} | {x for h in o.H for x in (h.u0, h.u1) if u0 < x < u1 and h.v0 < t})
        for a, e in zip(X, X[1:]):
            m = (a + e) / 2
            H = [h for h in o.H if h.u0 < m < h.u1]
            tope = min([t] + [h.v0 - .055 for h in H])
            piso = min(o.suelo(a), o.suelo(e)) - hondo
            if tope - piso < .12 or e - a < .03:
                continue
            n = max(1, int(math.ceil((e - a) / trozo - .2)))
            k0, k1 = (o.k0 * w if a < .03 else 0), (o.k1 * w if e > o.W - .03 else 0)
            for i in range(n):
                x0, x1 = a + (e - a) * i / n - (k0 if i == 0 else 0), a + (e - a) * (i + 1) / n + (k1 if i == n - 1 else 0)
                B.quad_uv(mat, [fr.p(x0, piso, w), fr.p(x1, piso, w), fr.p(x1, tope, w), fr.p(x0, tope, w)], [(fr.u0 + x0, piso), (fr.u0 + x1, piso), (fr.u0 + x1, tope), (fr.u0 + x0, tope)], col, 'vc')
            for x, s in ((a, 1), (e, 0)):
                if (x > .03 if s else x < o.W - .03):
                    q = [fr.p(x, piso, 0), fr.p(x, piso, w), fr.p(x, tope, w), fr.p(x, tope, 0)]
                    B.quad_uv(mat, q if s else q[::-1], [(0, 0), (w, 0), (w, 1), (0, 1)], col, 'vc')
            if tope > t - .01:
                moldura(B, fr, a, e, t, [(-.035, w), (-.035, w + .012), (0, w + .012), (0, 0)], K.enf(remate) if remate else col, 'mp_enfoscado' if remate else mat, k0=o.k0 if a < .03 else None, k1=o.k1 if e > o.W - .03 else None)


def persiana_cajon(B, fr, h, col='#d9d3c6'):
    B.box_frame('flat', fr, h.u0 + .01, h.u1 - .01, h.v1 - .17, h.v1 - .005, -.12, -.03, K.liso(col, .5), 'vc', 'fb')


def toldo(B, fr, u0, u1, v, clave=0, colores=None, salida=None, luz=0.0, faldon=.18):
    """Toldo de ventana o de balcón: lona lisa o a rayas con sus dos brazos, a medio bajar unas veces y recogido otras."""
    r = b.azar('toldo_v', clave)
    A, D = colores or r.choice(TOLDOS)
    s = salida if salida is not None else r.choice((.08, .55, .8, .95))
    ca = s * (.62 if s > .2 else 1.0) + .04
    p = lambda u, t: fr.p(u, v - ca * t, .05 + s * t)  # noqa: E731
    B.box_frame('flat', fr, u0 - .03, u1 + .03, v - .02, v + .07, 0, .09, K.liso('#c9c5ba', .45), 'vc', 'frltb')
    liso = A == D
    n = 2 if liso else max(3, 2 * int((u1 - u0) / .34) + 1)
    for i in range(n):
        x0, x1 = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        col = P.tinte('mp_lona', D if i % 2 else A, 1, luz)
        L = math.hypot(s, ca)
        B.quad_uv('mp_lona', [p(x0, 1), p(x1, 1), p(x1, 0), p(x0, 0)], [(x0, 0), (x1, 0), (x1, L), (x0, L)], col, 'vc')       # la lona se ve por las dos caras: con dos pegadas, el horneado las deja negras
        f = [fr.p(x0, v - ca - faldon, .05 + s + .004), fr.p(x1, v - ca - faldon, .05 + s + .004), fr.p(x1, v - ca, .05 + s), fr.p(x0, v - ca, .05 + s)]
        B.quad_uv('mp_lona', f, [(x0, 0), (x1, 0), (x1, faldon), (x0, faldon)], C.gris(col, .92), 'vc')
    if s > .2:
        for u in (u0 + .03, u1 - .03):
            B.tube('flat', [fr.p(u, v - .75, .02), p(u, 1)], .011, seg=4, color=K.liso('#d9d6cd', .4))
    B.tube('flat', [p(u0, 1), p(u1, 1)], .016, seg=4, color=K.liso('#d9d6cd', .4))


def aire(O, fr, u, v, clave=0, mancha=True):
    """Aparato de aire en la pared: pieza suelta del catálogo (con sus escuadras), la manguera, el desagüe y el goteo."""
    p = fr.p(u, v, 0)
    if not O.ctx.prop('ac_unit_01', p[0], p[2], math.atan2(fr.W[0], fr.W[2]), y=p[1]):
        return
    B, r = O.B, b.azar('aire', clave)
    s = r.choice((-1, 1))
    B.tube('flat', [fr.p(u + s * .42, v + .35, .14), fr.p(u + s * .52, v + .32, .05), fr.p(u + s * .52, v + .95, .03)], .02, seg=5, color=K.liso('#d6d0c0', .8))
    B.tube('flat', [fr.p(u + s * .30, v + .10, .10), fr.p(u + s * .34, v - .45, .02)], .008, seg=3, color=K.liso('#c9c6bc', .5))
    if mancha:
        K.calca(B, 'regalim', fr, u + s * .34, v - 1.0, .004, .5, 1.2, r.uniform(.5, .95), trozo=0)


# ------------------------------------------------------------------------------------------------ puertas, luces y cuadros
def aplique(O, fr, u, v, w=0.0, lumenes=420.0, K_=2700, tipo='tortuga', luz=.5):
    """Luz de pared junto a una puerta, con su charco. tipo: 'tortuga' (ojo de buey con rejilla) o 'farol'."""
    B, ctx = O.B, O.ctx
    f = fr.sub(u, v, w)
    if tipo == 'tortuga':
        B.cylinder('flat', f.p(0, 0, 0), .10, .035, 10, K.liso('#d2cfc4', .45), 'vc', (False, True), axis=f.W)
        B.cylinder('emit' if ctx.noche else 'flat', f.p(0, 0, .035), .078, .045, 10, (1.0, .74, .42, luz) if ctx.noche else K.liso('#dedbd0', .3), 'vc', (False, True), axis=f.W, radius_top=.05)
        for a in (0, math.pi / 2):
            d = (.088 * math.cos(a), .088 * math.sin(a))
            B.tube('flat', [f.p(d[0], d[1], .03), f.p(d[0] * .6, d[1] * .6, .088), f.p(-d[0] * .6, -d[1] * .6, .088), f.p(-d[0], -d[1], .03)], .005, seg=3, color=HIERRO)
        s = .12
    else:
        c = K.liso('#232325', .45)
        B.box_frame('flat', f, -.035, .035, -.10, .16, 0, .012, c, 'vc', 'frltb')
        B.tube('flat', [f.p(0, .10, .01), f.p(0, .19, .09), f.p(0, .13, .17)], .009, seg=5, color=c)
        q = f.sub(0, -.16, .17)
        B.cylinder('emit' if ctx.noche else 'flat', q.p(0, 0, 0), .045, .20, 6, (1.0, .72, .40, luz) if ctx.noche else K.liso('#dedbd0', .3), 'vc', (True, False), radius_top=.075)
        B.cylinder('flat', q.p(0, .20, 0), .105, .09, 6, c, 'vc', (True, False), radius_top=.012)
        for k in range(6):
            a = math.pi * k / 3
            B.tube('flat', [q.p(.050 * math.cos(a), -.01, .050 * math.sin(a)), q.p(.082 * math.cos(a), .21, .082 * math.sin(a))], .005, seg=3, color=c)
        B.cylinder('flat', q.p(0, -.03, 0), .055, .03, 6, c, 'vc', (True, True))
        s = .30
    if ctx.noche:
        p = f.p(0, -.03, s)
        F.bombilla(ctx, p, lumenes, K_)


def puerta(O, o, h, col='#5b3a26', clave=0, luz=True, buzon=True, marquesina=False, tipo=None):
    """Puerta de casa sobre el hueco plano de Obra: cuarterones o lamas, tirador, umbral de piedra, timbre, buzón y su luz."""
    B, fr, r = O.B, o.fr, b.azar('puerta_v', clave)
    W, H, w = h.u1 - h.u0, h.v1 - h.v0, -.18
    c, osc = K.pint(col), K.pint(col, .72)
    f = fr.sub(h.u0, h.v0, w)
    for u0, u1, v0, v1 in ((0, .06, 0, H), (W - .06, W, 0, H), (.06, W - .06, H - .06, H)):
        B.box_frame('mp_chapa', f, u0, u1, v0, v1, 0, .07, osc, 'vc', 'frlb')
    t = tipo or r.choice(('cuarterones', 'lamas', 'vidriera'))
    if t == 'lamas':
        n = int((W - .16) / .11)
        for i in range(n):
            a, e = .08 + (W - .16) * i / n, .08 + (W - .16) * (i + 1) / n
            B.box_frame('mp_chapa', f, a + .006, e - .006, .03, H - .08, 0, .022, C.gris(c, r.uniform(.92, 1.05)), 'vc', 'frl')
    else:
        m = .10
        for k, (a, e, v0, v1) in enumerate(((m, W / 2 - .03, .14, .78), (W / 2 + .03, W - m, .14, .78), (m, W / 2 - .03, .98, H - .22), (W / 2 + .03, W - m, .98, H - .22))):
            if t == 'vidriera' and k > 1:
                B.box_frame('glass', f, a + .03, e - .03, v0 + .03, v1 - .03, 0, .012, (1, 1, 1, .45), 'nb', 'f')
            else:
                B.box_frame('mp_chapa', f, a + .035, e - .035, v0 + .035, v1 - .035, 0, .022, c, 'vc', 'frltb')
            for x0, x1, y0, y1 in ((a, e, v0, v0 + .022), (a, e, v1 - .022, v1), (a, a + .022, v0, v1), (e - .022, e, v0, v1)):
                B.box_frame('mp_chapa', f, x0, x1, y0, y1, 0, .014, osc, 'vc', 'frltb')
    B.box_frame('flat', f, W - .13, W - .09, 1.0, 1.16, .02, .028, K.ACERO, 'vc', 'frltb')
    B.tube('flat', [f.p(W - .11, 1.10, .03), f.p(W - .11, 1.10, .07), f.p(W - .23, 1.10, .07)], .010, seg=5, color=K.ACERO)
    B.box_frame('mp_terrazo', fr, h.u0 - .08, h.u1 + .08, h.v0 - .07, h.v0 + .004, -.17, .06, (.82, .78, .72, 1), 'vc', 'frlt')
    B.box_frame('flat', fr, h.u1 + .16, h.u1 + .24, h.v0 + 1.32, h.v0 + 1.46, 0, .02, K.liso('#cfcbbf', .4), 'vc', 'frltb')
    if buzon:
        q = fr.sub(h.u0 - .42, h.v0 + 1.22)
        B.box_frame('flat', q, -.14, .14, 0, .34, 0, .10, K.liso(r.choice(('#3c5a48', '#8a4438', '#a9adae', '#2c4460')), .45), 'vc', 'frltb')
        B.box_frame('flat', q, -.10, .10, .25, .275, .10, .102, (.012, .012, .012, .7), 'vc', 'f')
    if marquesina:
        a, e, v = h.u0 - .30, h.u1 + .30, h.v1 + .22
        B.quad_uv('roof_tiles', [fr.p(a, v, .62), fr.p(e, v, .62), fr.p(e, v + .26, 0), fr.p(a, v + .26, 0)], [(0, 0), (e - a, 0), (e - a, .67), (0, .67)], (.9, .86, .82, 1), 'vc')
        B.box_frame('mp_madera', fr, a, e, v - .07, v - .01, 0, .60, (1.0, .72, .52, 1), 'vc', 'frlb')
        for u in (a + .08, e - .08):
            B.tube('flat', [fr.p(u, v - .5, .01), fr.p(u, v - .06, .48)], .016, seg=4, color=HIERRO)
    if luz:
        s = r.choice((-1, 1))
        aplique(O, fr, (h.u0 - .30 if s < 0 else h.u1 + .30), h.v0 + 2.0, 0, 380 + 160 * r.random(), 2700, r.choice(('tortuga', 'farol')))


def contadores(B, fr, u, v, n=2, clave=0, tubo_=1.2):
    """Armarios de contador empotrados y su canaleta."""
    r = b.azar('contador', clave)
    x = u
    for i in range(n):
        W, H = r.choice(((.42, .58), (.36, .50), (.50, .66)))
        c = r.choice(('#c9c6bc', '#b9b6ad', '#dedbd0'))
        B.box_frame('flat', fr, x, x + W, v, v + H, 0, .045, K.liso(c, .5), 'vc', 'frltb')
        B.box_frame('flat', fr, x + .03, x + W - .03, v + .03, v + H - .03, .045, .052, K.liso(c, .5, .82), 'vc', 'frltb')
        B.box_frame('flat', fr, x + W * .3, x + W * .7, v + H * .55, v + H * .80, .052, .054, (.05, .06, .065, .15), 'vc', 'f')
        B.box_frame('flat', fr, x + W - .07, x + W - .05, v + H * .35, v + H * .45, .052, .062, K.ACERO, 'vc', 'frlt')
        if i == 0:
            K.rotulo(B, 'risc', fr, x + W * .5, v + H * .25, .056, .11, .10, dorso=False)
        if tubo_:
            B.box_frame('flat', fr, x + W / 2 - .02, x + W / 2 + .02, v + H, v + H + tubo_ * r.uniform(.7, 1.1), 0, .025, K.liso('#b9b6ad', .5), 'vc', 'frl')
        x += W + .06
    return x


def antena(B, x, y, z, alto=2.2, clave=0):
    r = b.azar('antena', clave)
    a = r.uniform(-.6, .6)
    fr = Frame((x, y, z), (math.cos(a), 0, -math.sin(a)), (0, 1, 0), (math.sin(a), 0, math.cos(a)))
    c = K.liso('#8f9294', .45)
    B.tube('flat', [fr.p(0, 0, 0), fr.p(0, alto, 0)], .018, seg=4, color=c)
    B.tube('flat', [fr.p(-.55, alto - .15, 0), fr.p(.75, alto - .15, 0)], .010, seg=3, color=c)
    for i in range(7):
        u, L = -.5 + i * .2, .34 - .022 * i
        B.tube('flat', [fr.p(u, alto - .15, -L), fr.p(u, alto - .15, L)], .005, seg=3, color=c)
    if r.random() < .5:
        B.cylinder('flat', fr.p(.05, alto * .45, .08), .34, .05, 12, K.liso('#d2d0c8', .5), 'vc', (True, True), axis=(math.sin(a) * .8, .5, math.cos(a) * .8), radius_top=.37)


# ------------------------------------------------------------------------------------------------ vida
def maceta(O, x, y, z, clave=0, alto=.30):
    """Maceta con planta (piezas sueltas del catálogo): albahaca pequeña o aspidistra."""
    r = b.azar('maceta', clave)
    if alto > .45:
        return O.ctx.prop('aspidistra_pot_01', x, z, r.uniform(0, 6), y=y, escala=r.uniform(.85, 1.1))
    return O.ctx.prop('pot_basil_01', x, z, r.uniform(0, 6), y=y, escala=alto / .30 * r.uniform(.85, 1.15))


def jardinera(O, fr, u0, u1, v, w0, w1, alto=.32, col='#b9b2a2', flor=True, clave=0):
    """Jardinera de obra o de fibrocemento con plantas bajas."""
    B, r = O.B, b.azar('jardinera', clave)
    B.box_frame('mp_enfoscado', fr, u0, u1, v, v + alto, w0, w1, K.enf(col), 'vc', 'fkrl')
    B.box_frame('mp_tierra', fr, u0 + .03, u1 - .03, v + alto - .05, v + alto - .04, w0 + .03, w1 - .03, (.5, .45, .4, 1), 'vc', 't')
    for p in ((u0, u1, w1 - .03, w1), (u0, u1, w0, w0 + .03), (u0, u0 + .03, w0, w1), (u1 - .03, u1, w0, w1)):
        B.box_frame('mp_enfoscado', fr, p[0], p[1], v + alto - .05, v + alto, p[2], p[3], K.enf(col), 'vc', 'tfk')
    n = max(1, int((u1 - u0) / .42))
    for i in range(n):
        q = fr.p(u0 + (u1 - u0) * (i + .5) / n + r.uniform(-.06, .06), v + alto - .06, (w0 + w1) / 2)
        O.ctx.prop('mp_planta_baja_flor' if flor and r.random() < .6 else 'mp_planta_baja', q[0], q[2], r.uniform(0, 6), y=q[1], escala=r.uniform(.55, .85))


def toalla(B, fr, u, v, w, clave=0, ancho=.62, cae=.72, lado=1):
    """Toalla doblada sobre un antepecho: cae `cae` metros por fuera y un palmo por dentro."""
    r = b.azar('toalla', clave)
    n, k = f'tovallola_{r.randrange(6)}', r.uniform(.75, .95)
    t, g = (k * .85, k * .85, k * .85), .008
    f = fr.sub(u, v, w)
    K.genero(B, n, f, 0, -cae / 2, g, ancho, cae, .9, t, (0, 0, 1, .72))
    B.quad_uv('mp_lona', [f.p(-ancho / 2, 0, g), f.p(ancho / 2, 0, g), f.p(ancho / 2, .012, -.10), f.p(-ancho / 2, .012, -.10)], [(0, 0), (1, 0), (1, .1), (0, .1)], P.tinte('mp_lona', '#b9b2a2', 1, 0.0), 'vc')
    for s in (-1, 1):
        e = [f.p(s * ancho / 2, -cae, g), f.p(s * ancho / 2, -cae, -.002), f.p(s * ancho / 2, 0, -.002), f.p(s * ancho / 2, 0, g)]
        B.quad_uv('mp_lona', e if s > 0 else e[::-1], [(0, 0), (.01, 0), (.01, 1), (0, 1)], P.tinte('mp_lona', '#8a857a', 1, 0.0), 'vc')


ROPA = ('#dedbd0', '#4a6a85', '#8a4438', '#e6dcc2', '#2c4460', '#a9adae', '#9bb5ae', '#c09a4c', '#6d2f2f')


def prenda(B, fr, u, v, w, r):
    """Una prenda colgada de la cuerda en (u, v): camiseta, pantalón, sábana o toalla. Se ve por las dos caras. Devuelve lo que ocupa."""
    t = r.choice(('camiseta', 'camiseta', 'pantalon', 'toalla', 'sabana', 'calcetin'))
    col = P.tinte('mp_lona', r.choice(ROPA), 1, 0.0)
    ld = r.uniform(-.05, .05)

    def pol(Q):
        q = [fr.p(u + a, v - e, w + ld * e) for a, e in Q]
        T = [(a, -e) for a, e in Q]
        B.quad_uv('mp_lona', q, T, col, 'vc')
    if t == 'camiseta':
        pol([(.10, .62), (.44, .62), (.44, 0), (.10, 0)])
        pol([(-.02, .24), (.10, .20), (.10, 0), (.04, .02)])
        pol([(.44, .20), (.56, .24), (.50, .02), (.44, 0)])
        return .60
    if t == 'pantalon':
        pol([(0, .95), (.17, .95), (.19, .3), (0, 0)])
        pol([(.21, .95), (.38, .95), (.38, 0), (.19, .3)])
        pol([(0, 0), (.19, .3), (.38, 0)])
        return .44
    if t == 'toalla':
        k = f'tovallola_{r.randrange(6)}'
        K.genero(B, k, fr.sub(u + .3, v - .55, w), 0, 0, 0, .55, 1.1, .9)
        return .64
    if t == 'sabana':
        L = r.uniform(1.0, 1.5)
        for i in range(4):
            a, e = L * i / 4, L * (i + 1) / 4
            d = lambda x: .05 * math.sin(x * 9)  # noqa: E731
            q = [fr.p(u + a, v - 1.15, w + d(a)), fr.p(u + e, v - 1.15, w + d(e)), fr.p(u + e, v, w), fr.p(u + a, v, w)]
            B.quad_uv('mp_lona', q, [(a, 0), (e, 0), (e, 1.1), (a, 1.1)], col, 'vc')
        return L + .05
    pol([(0, .30), (.10, .30), (.09, 0), (.01, 0)])
    return .15


def tendedero(B, fr, u0, u1, v, w=.45, n=2, clave=0, lleno=.7):
    """Tendedero de ventana o de galería: dos escuadras, n cuerdas y ropa."""
    r = b.azar('tendedero', clave)
    c = K.liso('#c9c6bc', .4)
    for u in (u0, u1):
        B.box_frame('flat', fr, u - .012, u + .012, v - .012, v + .012, 0, w + .05, c, 'vc', 'frltb')
        B.tube('flat', [fr.p(u, v - .28, 0), fr.p(u, v, w * .8)], .008, seg=3, color=c)
    for k in range(n):
        z = w * (k + 1) / n
        B.tube('flat', [fr.p(u0, v, z), fr.p((u0 + u1) / 2, v - .03, z), fr.p(u1, v, z)], .003, seg=3, color=K.liso('#dcdcd6', .5))
        x = u0 + .08
        while x < u1 - .5:
            if r.random() < lleno:
                x += prenda(B, fr, x, v - .015, z, r) + .05
            else:
                x += .3
        if x < u1 - .2 and r.random() < lleno:
            pass


def letras(B, texto, fr, alto, fondo=0.0, color='#2a2a2c', fuente='gotica', w=0.0, ancho=None, mat='flat', rug=.45, res=None):
    """Como K.letras, pero solo la cara de delante: rótulos pintados, impresos o encendidos (color en (r, g, b, a) con mat='emit'). Diez veces menos triángulos."""
    res = res or (3 if alto >= .35 else 2 if alto >= .19 or fuente == 'gotica' else 1)
    try:
        pt, pol, L = K._trazos(texto, fuente, res, 0.0)
    except ImportError:                                        # sin Blender (pruebas en seco) no hay letras
        return 0.0
    k = alto if not ancho else ancho / L
    pol = [q for q in pol if all(pt[i][2] > 0 for i in q)]
    n = {i: j for j, i in enumerate(sorted({i for q in pol for i in q}))}
    col = K.liso(color, rug) if isinstance(color, str) else color
    b.malla(B, mat, [fr.p(pt[i][0] * k, pt[i][1] * alto, w + fondo) for i in n], [tuple(n[i] for i in q) for q in pol], [(pt[i][0] * k, pt[i][1] * alto) for i in n], col, 'nb' if mat == 'emit' else 'vc', False)
    return L * k


def silla(B, fr, u, v, w, giro, col='#e8e4da'):
    q = fr.p(u, v, w)
    c, s = math.cos(giro), math.sin(giro)
    K.silla(B, Frame(q, (c, 0, -s), (0, 1, 0), (s, 0, c)), col, basta=True)


def balcon(O, fr, u0, u1, y, vuelo, alto=1.0, clave=0, techo=2.7, cara=None, divide=True, vida=1.0, toldos=.4, colores=None, lados=True):
    """Lo que hay en un balcón de losa volada: tabiquillo de separación, toallas en el antepecho, plantas, tendedero, toldo, aparato, silla y luz."""
    B, r = O.B, b.azar('balcon', clave)
    w = vuelo - .02 if cara is None else cara
    if divide:
        for u in (u0, u1) if divide == 2 else (u1,):
            B.box_frame('mp_enfoscado', fr, u - .04, u + .04, y, y + min(techo, 1.95), .0, vuelo - .12, K.enf(CAL), 'vc', 'frlt')
    x = u0 + r.uniform(.3, .9)
    while x < u1 - .5:
        t = r.random() / vida
        if t < .22:
            toalla(B, fr, x + .3, y + alto + .004, w, (clave, round(x, 1)), r.uniform(.5, .75), r.uniform(.55, .85))
            x += .95
        elif t < .40:
            for k in range(r.choice((1, 2, 3))):
                p = fr.p(x + .30 * k, y + alto - .02, vuelo - .22)
                q = fr.p(x + .30 * k, y, vuelo - .28)
                abajo, grande = r.random() < .3, r.random() < .3
                if abajo:                                                    # en el suelo, las hojas se salían por el pretil
                    q = fr.p(x + .30 * k, y, vuelo - (.50 if grande else .36))
                maceta(O, q[0], y + (0 if abajo else alto - .34), q[2], (clave, x, k), .52 if grande else .34)
                del p
            x += 1.1
        elif t < .47:
            B.box_frame('mp_lona', fr, x, x + 1.3, y + .08, y + alto - .02, w - .012, w - .004, P.tinte('mp_lona', r.choice(('#a98a55', '#4b6a5e', '#dedbd0')), 1, 0.0), 'vc', 'f')
            x += 1.5
        else:
            x += r.uniform(.6, 1.5)
    if r.random() < .5 * vida:
        a = r.uniform(u0 + .5, max(u0 + .6, u1 - 1.9))
        tendedero(B, fr.sub(0, 0, .15), a, min(a + 1.7, u1 - .2), y + alto + .62, vuelo * .55, 1, clave, .85)
    if r.random() < toldos:
        a, e = u0 + .15, u1 - .15
        while e - a > 1.0:
            L = min(3.0, e - a)
            if r.random() < .75:
                toldo(B, fr, a, a + L, y + techo - .10, (clave, round(a, 1)), colores, min(vuelo + .1, r.choice((.10, .7, 1.0, 1.2))), luz=.02)
            a += L + .15
    if r.random() < .35 * vida:
        p = fr.p(u0 + .55, y + .02, .30)
        O.ctx.prop('ac_unit_01', p[0], p[2], math.atan2(fr.W[0], fr.W[2]), y=p[1])
    if r.random() < .3 * vida:
        silla(B, fr, u1 - .8, y, vuelo * .45, math.atan2(fr.W[0], fr.W[2]) + r.uniform(-.8, .8), r.choice(('#dcdcd6', '#46684a', '#30557c')))


# ------------------------------------------------------------------------------------------------ una fachada entera
FIJO = dict(cornisa=1, cornisa_col=None, imposta=None, recerco=None, recerco_g=.11, reja=None, rejas=.85, bajantes=1, bajante_col='#cfc6b4', cable=True, aires=.12, toldos=.10, toldo_col=None, manchas=1.0,
            contador=True, puertas=True, puerta_col=None, marquesina=False, macetas=.12, tendederos=.08, canalon=None, solo=None, antenas=0, clave=0, vierte=True, ojo=None)


def fachada(O, c, **k):
    """Pone sobre un cuerpo de Obra lo que le falta para parecer una casa. Opciones en FIJO; solo=[puntos]: nada más que las caras cercanas a esos puntos."""
    assert not set(k) - set(FIJO), set(k) - set(FIJO)
    q = NS(**{**FIJO, **k})
    B, ctx = O.B, O.ctx
    base_ = c.tinte
    claro = (*(min(1.0, v * 1.12) for v in base_[:3]), 1.0)
    P_ = panos(O, c)
    if q.solo:
        s = {O.cerca(c, p)[0] for p in q.solo}
        P_ = [o for o in P_ if o.i in s]
    plana = c.teja not in ('cuatro', 'dos')
    if c.clase != 'macizo':
        return
    ya = O.__dict__.setdefault('bajan', [])
    for o in P_:
        fr, W, r = o.fr, o.W, b.azar('fachada', q.clave, c.id, o.i)
        if not o.tr or W < .5:
            continue
        if q.cornisa and plana and c.teja != 'alero':
            col = K.enf(q.cornisa_col) if q.cornisa_col else claro
            for u0, u1, base in o.tr:
                if u1 - u0 > .25:
                    moldura(B, fr, u0, u1, c.cima - .03, CORNISA[q.cornisa], col, k0=o.k0 if u0 < .06 else None, k1=o.k1 if u1 > W - .06 else None)
        if q.imposta and c.n > 1:
            for pl in range(1, c.n):
                corre(B, o, c.y + c.pb + (pl - 1) * c.piso - .02, IMPOSTA, K.enf(q.imposta) if isinstance(q.imposta, str) else claro)
        if q.canalon and not plana and W > 1.5:
            canalon(B, fr, -c.vuelo * .9, W + c.vuelo * .9, c.alero - .10, c.vuelo + .01, q.canalon)
        for j, h in enumerate(o.H):
            if h.tipo not in 'vb':
                continue
            g = o.suelo((h.u0 + h.u1) / 2)
            baja = h.v0 - g < 2.2
            if q.recerco:
                recerco(B, fr, h, K.enf(q.recerco) if isinstance(q.recerco, str) else claro, q.recerco_g)
            an = h.u1 - h.u0
            con = r.random()
            if q.manchas and r.random() < .8 * q.manchas and h.tipo == 'v':
                K.calca(B, 'xorro_ampit', fr, (h.u0 + h.u1) / 2, h.v0 - .06 - .30, .004, an * 1.12, .60, r.uniform(.45, .95), trozo=0, espejo=r.random() < .5)
            if q.reja and baja and h.tipo == 'v' and con < q.rejas:
                reja(B, fr, h, q.reja)
            elif q.toldos and con > 1 - q.toldos and h.v1 - g > 2.45:
                toldo(B, fr, h.u0 - .12, h.u1 + .12, h.v1 + .12, (q.clave, c.id, o.i, j), q.toldo_col, None if h.v1 - g > 3.2 else r.choice((.08, .5)))
            elif q.tendederos and h.tipo == 'v' and not baja and r.random() < q.tendederos:
                tendedero(B, fr, h.u0 - .1, h.u1 + .1, h.v0 - .12, .42, 2, (q.clave, o.i, j))
            if q.macetas and h.tipo == 'v' and r.random() < q.macetas and not (q.reja and baja):
                p = fr.p(h.u0 + an * r.uniform(.25, .75), h.v0 + .01, -.02)
                maceta(O, p[0], p[1], p[2], (q.clave, o.i, j), .22)
            if q.aires and r.random() < q.aires and h.v0 - g > 1.7:
                u = h.u1 + .75
                if u + .6 < W and all(u + .5 < e.u0 or u - .5 > e.u1 or h.v0 + .6 < e.v0 or h.v0 > e.v1 for e in o.H):
                    aire(O, fr, u, h.v0 + .05, (q.clave, o.i, j))
        if q.puertas:
            for j, h in enumerate(o.H):
                if h.tipo == 'p' and not h.o.get('vidrio'):
                    puerta(O, o, h, q.puerta_col or h.o.get('color', c.puerta_col), (q.clave, c.id, o.i, j), marquesina=q.marquesina)
        for u0, u1, base in o.tr:
            L = u1 - u0
            if L < 1.2:
                continue
            if q.manchas:                                      # chorretones de la coronación y humedad
                n = int(L / 3.4 * q.manchas + r.random())
                for m in range(n):
                    a = r.uniform(1.0, 1.7)
                    u = r.uniform(u0 + a, u1 - a) if L > 2 * a + .1 else (u0 + u1) / 2
                    s = min(2 * a, L - .1)
                    if c.cima - .25 - (base or o.suelo(u)) > 1.4:
                        K.calca(B, r.choice(('xorro_a', 'xorro_b')), fr, u, c.cima - .24 - .45, .003, s, .9, r.uniform(.45, .9), trozo=0, espejo=r.random() < .5)
                if base is None and r.random() < .5 * q.manchas and L > 2.2:
                    u = r.uniform(u0 + 1.0, u1 - 1.0)
                    if all(u + .95 < h.u0 or u - .95 > h.u1 or h.v0 > o.suelo(u) + .6 for h in o.H):
                        K.calca(B, 'humitat', fr, u, o.suelo(u) + .27, .026 if c.zoc else .004, 1.9, .55, r.uniform(.4, .8), trozo=0)
            if q.bajantes and base is None and r.random() < q.bajantes and L > 2.0:
                lado = r.random() < .5
                for u in ((u0 + .22, u1 - .22) if lado else (u1 - .22, u0 + .22)):
                    p = fr.p(u, 0, 0)
                    if all(u + .1 < h.u0 or u - .1 > h.u1 for h in o.H) and all(abs(p[0] - x) + abs(p[2] - z) > 3.6 for x, z in ya):
                        ya.append((p[0], p[2]))                # nunca dos tubos en la misma esquina
                        bajante(B, fr, u, o.suelo(u), (c.cima - .28 if plana else c.alero - .12), q.bajante_col, clave=(c.id, o.i))
                        break
            if q.cable and base is None and L > 2.5:
                v = c.y + (c.pb - .28 if c.n > 1 else c.alto - .45)
                if all(h.v1 < v - .05 or h.v0 > v + .12 for h in o.H if h.u1 > u0 and h.u0 < u1):
                    cable(B, fr, [(u0 + .05, v, .02), (u1 - .05, v + r.uniform(-.06, .06), .02)], r.choice((.007, .009, .011)))
                    if r.random() < .6:
                        u = r.uniform(u0 + .4, u1 - .4)
                        B.box_frame('flat', fr, u - .07, u + .07, v - .10, v + .06, 0, .05, K.liso('#c9c6bc', .5), 'vc', 'frltb')
            if q.contador and base is None and L > 2.4 and r.random() < .45:
                for _ in range(6):
                    u = r.uniform(u0 + .5, u1 - 1.5)
                    if all(u + 1.15 < h.u0 or u - .1 > h.u1 for h in o.H):
                        contadores(B, fr, u, o.suelo(u) + r.uniform(.7, 1.0), r.choice((1, 2)), (c.id, o.i))
                        break
    for m in range(q.antenas):
        r = b.azar('antenas', c.id, m)
        x = sum(p[0] for p in c.ring) / len(c.ring) + r.uniform(-1.5, 1.5)
        z = sum(p[1] for p in c.ring) / len(c.ring) + r.uniform(-1.5, 1.5)
        antena(B, x, c.alero + (0 if plana else .6), z, r.uniform(1.8, 2.8), (c.id, m))
