"""El supermercado vestido: piel de paneles y chapa, luces y carteles de fachada, género de las estanterías, muelle y explanada.

Aquí está el dibujo; por dónde se pasa y qué choca sigue en pz_edif_super.py, que llama a las piezas de interior. El género, la fruta, los carteles y los
fondos salen del atlas mp_super (texturas/super_celdas.py): `genero(B, 'g_conserves', fr, u0, u1, v0, v1, w)`.
"""
import math
import os
import sys

import fotometria as F
from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_paleta as P

sys.path.insert(0, os.path.join(b.FUENTES, 'texturas'))
from super_celdas import FRUITA, SUPER  # noqa: E402

AZUL, BLANCO, GRIS = '#234a7d', '#e6e3d9', '#8f9698'
NEGRO = (.014, .014, .015, .75)
CHAPA = P.chapa


# ------------------------------------------------------------------------------------------------ herramientas
def genero(B, n, fr, u0, u1, v0, v1, w, k=.82, rug=.5, parte=(0, 0, 1, 1), dorso=False, trozo=1.0, girar=0):
    """Una celda de mp_super en el plano w. k: cuánto se oscurece (el motor sube la saturación)."""
    q = SUPER.uv(n, *parte)
    K.lamina(B, 'mp_super', fr, u0, u1, v0, v1, w, (k, k, k, rug), (q[2], q[1], q[0], q[3]) if dorso else q, 'vc', trozo, dorso, girar)


def tumbado(B, n, fr, u0, u1, w0, w1, v0, v1=None, k=.85, rug=.5, parte=(0, 0, 1, 1), nu=1):
    """Una celda mirando hacia arriba: el borde de abajo de la celda, en w1 (delante) a la altura v0, y el de arriba, en w0 a la altura v1."""
    v1 = v0 if v1 is None else v1
    a, c, e, g = SUPER.uv(n, *parte)
    for i in range(nu):
        s, t = i / nu, (i + 1) / nu
        x0, x1 = u0 + (u1 - u0) * s, u0 + (u1 - u0) * t
        B.quad_uv('mp_super', [fr.p(x0, v0, w1), fr.p(x1, v0, w1), fr.p(x1, v1, w0), fr.p(x0, v1, w0)], [(a + (e - a) * s, c), (a + (e - a) * t, c), (a + (e - a) * t, g), (a + (e - a) * s, g)], (k, k, k, rug), 'vc')


def flat(B, fr, u0, u1, v0, v1, w0, w1, col, caras='frlt', trozo=9):
    K.caja(B, fr, u0, u1, v0, v1, w0, w1, col, caras, trozo=trozo)


def ch(B, fr, u0, u1, v0, v1, w0, w1, col, caras='frlt', trozo=1.6, k=1.0):
    m, c = CHAPA(col, k)
    K.caja(B, fr, u0, u1, v0, v1, w0, w1, c, caras, m, trozo=trozo)


def resta(r, huecos):
    """El rectángulo r = (u0, v0, u1, v1) menos los huecos, en rectángulos."""
    out = [r]
    for h in huecos:
        nue = []
        for a in out:
            if h[0] >= a[2] - .01 or h[2] <= a[0] + .01 or h[1] >= a[3] - .01 or h[3] <= a[1] + .01:
                nue.append(a)
                continue
            u0, u1 = max(a[0], h[0]), min(a[2], h[2])
            nue += [q for q in ((a[0], a[1], u0, a[3]), (u1, a[1], a[2], a[3]), (u0, a[1], u1, h[1]), (u0, h[3], u1, a[3])) if q[2] - q[0] > .02 and q[3] - q[1] > .02]
        out = nue
    return out


def libre(s0, s1, H):
    """El tramo s0–s1 menos los de H."""
    out = []
    for h0, h1 in sorted(H) + [(s1, s1)]:
        if h0 - s0 > .02:
            out.append((s0, min(h0, s1)))
        s0 = max(s0, h1)
    return out


def por_dentro(O, c, i, a, d, tipos, m=0.0):
    """Huecos de la arista i medidos desde a, a lo largo de d, sobre la cara de dentro."""
    p, q = c.ring[i], c.ring[(i + 1) % len(c.ring)]
    k = math.dist(p, q) - (a[0] - p[0]) * d[0] - (a[1] - p[1]) * d[1]
    return [(k - h[3] - m, k - h[1] + m) for h in vanos(O, c, i, tipos)]


def vanos(O, c, i, tipos='xyg', holgura=.0):
    """Huecos puestos a mano en la arista i de un cuerpo: (tipo, u0, v0, u1, v1)."""
    out = []
    for h in c.extra:
        k, u = O.cerca(c, h[0]) if isinstance(h[0], tuple) else (O.arista(c, h[0]), h[1])
        tipo, an, v0, alto = h[1:5] if isinstance(h[0], tuple) else h[2:6]
        if k == i and tipo in tipos:
            out.append((tipo, u - an / 2 - holgura, c.y + v0, u + an / 2 + holgura, c.y + v0 + alto))
    return out


# ------------------------------------------------------------------------------------------------ la piel de la nave
def piel(B, fr, u0, u1, filas, huecos, w=.065, clave=0):
    """Paneles de fachada con junta abierta: filas = [(v0, v1, 'liso' | 'onda', color, largo del panel)]. Detrás, un fondo oscuro que hace de junta.
    Cada panel es un rectángulo suelto: así el mapa de luz no deja cortes en diagonal, y la junta es la de verdad."""
    r = b.azar('piel', clave)
    for v0, v1, clase, col, largo in filas:
        n = max(1, int(round((u1 - u0) / largo)))
        for i in range(n):
            a, e = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            k = r.uniform(.93, 1.0)
            for x0, y0, x1, y1 in resta((a, v0, e, v1), huecos):
                g = .007 if clase == 'liso' else .0
                m, c = (CHAPA if clase == 'liso' else P.ondulada)(col, k)
                p, q = (x0 + g, y0 + g, x1 - g, y1 - g), fr.u0
                if p[2] - p[0] < .02 or p[3] - p[1] < .02:
                    continue
                B.quad_uv(m, [fr.p(p[0], p[1], w), fr.p(p[2], p[1], w), fr.p(p[2], p[3], w), fr.p(p[0], p[3], w)], [(q + p[0], p[1]), (q + p[2], p[1]), (q + p[2], p[3]), (q + p[0], p[3])], c, 'lm')
                if g:
                    B.quad_uv('flat', [fr.p(x0, y0, w - .02), fr.p(x1, y0, w - .02), fr.p(x1, y1, w - .02), fr.p(x0, y1, w - .02)], [(0, 0), (1, 0), (1, 1), (0, 1)], (.030, .031, .034, .8), 'vc')


def remate(B, fr, u0, u1, v0, v1, w0, w1, col, caras='ftb', trozo=2.4):
    ch(B, fr, u0, u1, v0, v1, w0, w1, col, caras, trozo)


def cerco(B, fr, h, w0=.0, w1=.10, col=AZUL, g=.07, abajo=True):
    """Tapajuntas de chapa alrededor de un hueco (u0, v0, u1, v1)."""
    u0, v0, u1, v1 = h
    for a, e, c, d, q in ((u0 - g, u0, v0, v1 + g, 'flr'), (u1, u1 + g, v0, v1 + g, 'flr'), (u0, u1, v1, v1 + g, 'ftb')) + (((u0 - g, u1 + g, v0 - g, v0, 'ftb'),) if abajo else ()):
        ch(B, fr, a, e, c, d, w0, w1, col, q)


def aplique(B, ctx, fr, u, v, w=.065, lumenes=1500, K_=4000, brillo=True):
    """Aplique estanco de nave: baña la pared y el suelo."""
    flat(B, fr, u - .13, u + .13, v, v + .12, w, w + .17, K.liso('#3a3d40', .5), 'frltb')
    if ctx.noche:
        B.box_frame('emit', fr, u - .11, u + .11, v - .004, v, w + .02, w + .15, (1.0, .96, .88, .55), 'nb', 'b')
        d = tuple(-fr.V[k] * .95 + fr.W[k] * .30 for k in range(3))
        F.foco(ctx, fr.p(u, v - .05, w + .16), d, lumenes, K_, 128, brillo)


def marquesina(B, ctx, fr, u0, u1, v, vuelo=1.9, col=AZUL):
    """Marquesina de entrada: bandeja de chapa con canto, tirantes y luces por debajo. No choca (está a casi tres metros)."""
    ch(B, fr, u0, u1, v, v + .30, .05, vuelo, col, 'flrt', 1.6)
    ch(B, fr, u0, u1, v - .004, v, .05, vuelo, '#d9d8d0', 'b', 1.2)
    for u in (u0 + .35, u1 - .35):
        K.tubo(B, fr, [(u, v + .28, vuelo - .25), (u, v + 1.15, .10)], .018, K.liso('#9ba0a3', .35), 6)
    n = max(2, int((u1 - u0) / 1.3))
    for i in range(n):
        u = u0 + (u1 - u0) * (i + .5) / n
        B.box_frame('emit' if ctx.noche else 'flat', fr, u - .16, u + .16, v - .012, v - .006, vuelo * .5 - .05, vuelo * .5 + .05, (1.0, .95, .86, .7) if ctx.noche else (.8, .8, .8, .4), 'nb' if ctx.noche else 'vc', 'b')
    if ctx.noche:
        F.foco(ctx, fr.p((u0 + u1) / 2, v - .06, vuelo * .55), tuple(-q for q in fr.V), 3400, 3800, 140)


def cartelera(B, ctx, fr, u, v, n, an=1.40, w=.065, luz=True):
    """Marco de aluminio con su cartel y un foquito encima."""
    al = an * SUPER.medida(n)[1] / SUPER.medida(n)[0]
    _, c = P.aluminio()
    g = .045
    for a, e, x, y, q in ((-an / 2 - g, an / 2 + g, -g, 0, 'ftb'), (-an / 2 - g, an / 2 + g, al, al + g, 'ftb'), (-an / 2 - g, -an / 2, 0, al, 'flr'), (an / 2, an / 2 + g, 0, al, 'flr')):
        flat(B, fr, u + a, u + e, v + x, v + y, w, w + .05, c, q)
    genero(B, n, fr, u - an / 2, u + an / 2, v, v + al, w + .02, .86, .35)
    if luz:
        K.tubo(B, fr, [(u, v + al + .20, w), (u, v + al + .32, w + .20), (u, v + al + .28, w + .45)], .013, K.liso('#4a4d50', .4), 5)
        flat(B, fr, u - .16, u + .16, v + al + .24, v + al + .30, w + .38, w + .50, K.liso('#4a4d50', .4), 'frltbk')
        if ctx.noche:
            B.box_frame('emit', fr, u - .14, u + .14, v + al + .236, v + al + .24, w + .40, w + .48, (1.0, .93, .80, .5), 'nb', 'b')
            d = fr.p(0, -1.0, -.42)
            F.foco(ctx, fr.p(u, v + al + .20, w + .44), tuple(d[k] - fr.p(0, 0, 0)[k] for k in range(3)), 700, 3400, 105)


# ------------------------------------------------------------------------------------------------ carros
def carro(B, f, niu=False, ultimo=True, col=AZUL):
    """Carro de la compra; el origen, en el suelo y en el centro. +w: hacia donde va. niu: metido en el de delante (solo se ve lo que asoma)."""
    c, a, h0, h1 = K.liso('#a9adb0', .34), .27, .52, .98
    q = lambda P_, r, s=3, m=c: K.tubo(B, f, P_, r, m, s)  # noqa: E731
    z0, z1 = -.44, .46
    q([(-a, h1, z0), (-a * .78, h1 - .10, z1), (a * .78, h1 - .10, z1), (a, h1, z0), (-a, h1, z0)], .008)                 # borde de arriba
    q([(-a * .9, h1 + .02, z0 - .06), (a * .9, h1 + .02, z0 - .06)], .017, 6, K.liso(col, .4))                             # mango
    for s in (-1, 1):
        q([(s * a, h1, z0), (s * a * .9, h1 + .02, z0 - .06)], .008)
    n = 3 if niu and not ultimo else 9
    for s in (-1, 1):
        for i in range(n):
            t = i / 8
            x1, y1, z = s * a * (1 - .22 * t), h1 - .10 * t, z0 + (z1 - z0) * t
            q([(x1, y1, z), (x1 * .86, h0 + .06 * t, z * .93)], .0048)
        for t in (.33, .66) if ultimo else (.5,):
            y = lambda k, t=t: (h1 - .10 * k) * (1 - t) + (h0 + .06 * k) * t  # noqa: E731
            q([(s * a * .96, y(0), z0), (s * a * .72, y(1), z1 * .97)], .0048)
    if ultimo:
        for i in range(5):
            x = -a * .74 + a * 1.48 * i / 4
            q([(x, h1 - .10, z1), (x * .88, h0 + .06, z1 * .93)], .0048)
        for i in range(5):
            x = -a * .8 + a * 1.6 * i / 4
            q([(x, h0, z0 * .93), (x * .84, h0 + .06, z1 * .93)], .0048)
    for s in (-1, 1):                                                                                                      # chasis y ruedas
        q([(s * a * .82, h0, z0 * .95), (s * a * .78, .15, z0 * .7), (s * a * .74, .13, z1 * .92)], .011, 4)
        for z in (z0 * .74, z1 * .88) if ultimo or not niu else (z0 * .74,):
            K.cil(B, f, s * a * .78 - .014, .056, z, .056, .028, K.liso('#2a2b2d', .7), 8, 'u', tapas=(True, True))
            flat(B, f, s * a * .78 - .020, s * a * .78 + .020, .06, .15, z - .018, z + .018, c, 'frlk')
    if ultimo:                                                                                                             # bandeja de abajo y travesaños
        q([(-a * .80, .16, z0 * .66), (a * .80, .16, z0 * .66)], .009)
        q([(-a * .74, .14, z1 * .90), (a * .74, .14, z1 * .90)], .009)
        for i in range(3):
            x = -a * .4 + a * .4 * i
            q([(x, .155, z0 * .66), (x, .14, z1 * .90)], .005)


def fila_carros(O, x, z, giro, n, paso=.24, choca=True):
    """Carros metidos uno en otro: el origen es el primero y crece hacia atrás (−w)."""
    y = O.suelo(x, z)
    f = Frame((x, y, z), (math.cos(giro), 0, -math.sin(giro)), (0, 1, 0), (math.sin(giro), 0, math.cos(giro)))
    for i in range(n):
        g = f.sub(0, 0, -paso * i)
        g.O = (g.O[0], O.suelo(g.O[0], g.O[2]), g.O[2])
        carro(O.B, g, True, i in (0, n - 1))
    if choca:
        L = paso * (n - 1) + 1.0
        c = f.p(0, 0, -(L - 1.0) / 2)
        O.B.collider_obox([round(c[0], 3), round(c[1], 3), round(c[2], 3)], [.58, 1.0, round(L, 3)], giro, 'metal')
    return f


# ------------------------------------------------------------------------------------------------ por fuera
def fachada(O, c, piso, cima, puertas, muelle):
    B, ctx = O.B, O.ctx
    n = len(c.ring)
    oeste, norte = O.cerca(c, (-62.2, -50.0))[0], O.cerca(c, (-48.0, -66.2))[0]
    este, calle = O.cerca(c, (-33.7, -45.0))[0], O.cerca(c, (-44.0, -25.6))[0]
    for i in (oeste, norte, este, calle):
        fr, W = b.marco(c.ring[i], c.ring[(i + 1) % n])
        g = max(O.suelo(*[fr.p(W * t, 0, .3)[k] for k in (0, 2)]) for t in (0, .25, .5, .75, 1))
        pie = max(piso + .06, g + .30)
        H = vanos(O, c, i)
        hu = [(h[1], h[2] - (.3 if h[0] != 'y' else 0), h[3], h[4]) for h in H]
        E = .065                                                                   # las esquinas casan: cada cara llega hasta la de al lado
        a, e = (-E if i != calle else 0.0), W + (E if i != calle else 0.0)
        fa0, fa1 = piso + 4.05, piso + 5.30
        if i == calle:
            filas = [(pie, piso + 2.40, 'liso', '#a9aca8', 2.7), (piso + 2.46, cima - .12, 'onda', '#c9cbc6', 5.4)]
        else:
            filas = [(pie, piso + 1.62, 'liso', BLANCO, 2.4), (piso + 1.62, piso + 3.98, 'liso', BLANCO, 2.4), (fa1 + .06, cima - .12, 'onda', '#c4c7c4', 4.8)]
        piel(B, fr, a, e, filas, hu, E, ('super', i))
        _choca(B, fr, a, e, pie, cima, hu, E)
        for h in H:
            cerco(B, fr, h[1:], .02, .11, AZUL if h[0] != 'g' else '#d0a02c', abajo=h[0] == 'y')
        remate(B, fr, a, e, cima - .14, cima + .05, .0, .13, '#c9cbc8', 'ftb')
        x = a                                                                      # vierteaguas del pie, partido en las puertas
        for h in sorted(q for q in hu if q[1] < pie) + [(e, 0, e, 0)]:
            if h[0] - x > .1:
                flat(B, fr, x, h[0], pie - .035, pie, .0, .085, K.liso('#8d9294', .45), 'ftb', 3.0)
            x = h[2]
        if i == calle:
            remate(B, fr, a, e, piso + 2.40, piso + 2.46, .0, .09, '#7d8385')
            _muelle(O, c, fr, W, piso, pie, H)
            continue
        # franja azul: cajón corrido con su canto y, encima, las letras
        m = max(1, int(round((e - a) / 5.0)))
        for k in range(m):
            u0, u1 = a + (e - a) * k / m, a + (e - a) * (k + 1) / m
            w0 = .15
            mt, col = CHAPA(AZUL, b.azar('franja', i, k).uniform(.94, 1.0))
            B.quad_uv(mt, [fr.p(u0 + .004, fa0, w0), fr.p(u1 - .004, fa0, w0), fr.p(u1 - .004, fa1, w0), fr.p(u0 + .004, fa1, w0)], [(u0, fa0), (u1, fa0), (u1, fa1), (u0, fa1)], col, 'lm')
        remate(B, fr, a, e, fa1, fa1 + .06, .0, .17, '#d5d6d1')
        remate(B, fr, a, e, fa0 - .07, fa0, .0, .17, '#d5d6d1')
        # montantes de la estructura: marcan los paños y esconden la junta de cada tres
        m = int(round((e - a) / 7.2))
        for k in range(m + 1):
            u = min(e - .07, max(a + .07, a + (e - a) * k / m))
            if any(h[0] - .2 < u < h[2] + .2 for h in hu):
                continue
            ch(B, fr, u - .075, u + .075, pie, fa0 - .07, E, .17, '#c3c6c4', 'frl')
        lamp = [u for u in (e * (k + .5) / m for k in range(m)) if not any(h[0] - .1 < u < h[2] + .1 and h[3] > piso + 3.4 for h in hu)]
        for u in lamp:
            aplique(B, ctx, fr, u, piso + 3.62, E, 1700)
        for k in range(0, m + 1, 2):                                               # bajantes junto a los montantes
            u = min(e - .35, max(a + .35, a + (e - a) * k / m + .24))
            if not any(h[0] - .3 < u < h[2] + .3 for h in hu):
                K.bajante(B, fr, u, O.suelo(*[fr.p(u, 0, .2)[j] for j in (0, 2)]), fa0 - .06, w=.13, r=.05, color='#c9cbc8', clave=(i, k))
        r = b.azar('xorro', i)
        for _ in range(int(W / 6)):                                                # agua que cae del peto y salpicadura al pie
            u = r.uniform(1.8, W - 1.8)
            K.calca(B, r.choice(('xorro_a', 'xorro_b')), fr, u, cima - .60, E + .006, 3.0, .80, r.uniform(.35, .7))
        for _ in range(int(W / 4)):
            u = r.uniform(1.2, W - 1.2)
            if not any(h[0] - 1.0 < u < h[2] + 1.0 for h in hu):
                K.calca(B, 'esquitx', fr, u, pie + .07, E + .005, 1.9, .16, r.uniform(.6, 1.0))
    _letras(O, c, oeste, norte, este, piso)
    _entradas(O, c, puertas, piso)
    fr, W = b.marco(c.ring[oeste], c.ring[(oeste + 1) % n])
    u_ = lambda z: O.cerca(c, (-62.2, z))[1]  # noqa: E731
    for z, q in ((-54.6, 'o_sindria'), (-58.4, 'o_estiu'), (-62.2, 'o_peix'), (-34.6, 'o_estiu')):
        cartelera(B, ctx, fr, u_(z), piso + .92, q)
    f2, W2 = b.marco(c.ring[este], c.ring[(este + 1) % n])
    for z, q in ((-46.5, 'o_peix'), (-50.2, 'o_sindria')):
        cartelera(B, ctx, f2, O.cerca(c, (-33.7, z))[1], piso + .92, q)
    for z in (-68.6, -37.0):
        K.camara(B, fr.sub(u_(z), piso + 3.86, .07))
    fila_carros(O, -63.02, -52.55, math.pi, 9)
    O.B.box_frame('flat', fr, 0, .001, 0, .001, 0, .001, NEGRO, 'vc', '')


def _choca(B, fr, u0, u1, v0, v1, huecos, w):
    """La chapa para las balas: sin esto, las marcas de los tiros quedaban en el muro de detrás, sin verse."""
    f = fr.sub(0, 0, w)
    H = [(h[0], max(h[1], v0 + .002), h[2], h[3]) for h in huecos if h[3] > v0 + .1]
    abajo = sorted((h for h in huecos if h[1] <= v0 + .01), key=lambda h: h[0])
    P_ = [(u0, v0)]
    for h in abajo:                                                                # las puertas parten el borde de abajo
        P_ += [(h[0], v0), (h[0], h[3]), (h[2], h[3]), (h[2], v0)]
    P_ += [(u1, v0), (u1, v1), (u0, v1)]
    p2, t = b.triangula([P_] + [[(h[0], h[1]), (h[2], h[1]), (h[2], h[3]), (h[0], h[3])] for h in H if h[:1] + h[2:3] not in [q[:1] + q[2:3] for q in abajo]])
    b.col_tris(B, [f.p(*p) for p in p2], t, 'metal')


def _letras(O, c, oeste, norte, este, piso):
    """Letras corpóreas encendidas por dentro: caja azul oscuro y frente que brilla."""
    B, ctx = O.B, O.ctx
    for i, p, alto, an in ((norte, (-48.0, -66.2), .78, 6.8), (oeste, (-62.2, -44.0), .78, 6.8), (este, (-33.75, -52.0), .72, 6.2)):
        fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        u = O.cerca(c, p)[1]
        q = fr.sub(u - an / 2, piso + 4.05 + .625 - alto * .36, .15)
        K.letras(B, 'GREGAL', q, alto, .07, '#dfe3e4', 'gotica', .02, ancho=an)
        if ctx.noche:
            _frente(B, q, 'GREGAL', alto, an, .095, (1.0, .97, .90, .075))
            F.rotulo(ctx, fr.p(u, piso + 4.67, .28), fr.W, an, .8, K=5000, luminancia=240.0)
        # onda de la casa, a los dos lados
        for s in (-1, 1):
            x = u + s * (an / 2 + 1.0)
            for k in range(3):
                pts = [(x - .55 + .11 * j, piso + 4.45 + .20 * k + .055 * math.sin(j * 1.25), .165) for j in range(11)]
                K.tubo(B, fr, pts, .022, K.liso(('#58a3b5', '#8cc0c6', '#dfe3e4')[k], .4), 4)


def _frente(B, fr, texto, alto, an, w, col):
    try:
        V, T, L = K._trazos(texto, 'gotica', 3, 0.0)
    except ImportError:
        return
    k = an / L
    z = max(p[2] for p in V)
    cara = [t for t in T if all(V[i][2] > z - 1e-4 for i in t)]
    b.malla(B, 'emit', [fr.p(x * k, y * alto, w) for x, y, _ in V], cara, [(x, y) for x, y, _ in V], col, 'nb', False)


def _entradas(O, c, puertas, piso):
    B, ctx = O.B, O.ctx
    for j, (p, w, h) in enumerate(puertas):
        i, u = O.cerca(c, p)
        fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
        if j < 2:
            marquesina(B, ctx, fr, u - w / 2 - 1.3, u + w / 2 + 1.3, piso + 2.86)
            # hojas correderas recogidas a los lados, con su carril: el paso queda libre
            _, al = P.aluminio()
            ch(B, fr, u - w / 2 - .95, u + w / 2 + .95, piso + h, piso + h + .20, .07, .26, '#c9ccce', 'flrtb')
            for s in (-1, 1):
                a, e = sorted((u + s * (w / 2 - .02), u + s * (w / 2 + .90)))
                K.cerco(B, fr, a, e, piso + .02, piso + h, .12, .17, .05, CHAPA('#c9ccce')[1], 'mp_chapa', junta=False, dorso=True)
                K.vidrio(B, fr, a + .05, e - .05, piso + .07, piso + h - .05, .145, .2, dorso=True)
            genero(B, 'horari', fr, u + w / 2 + .30, u + w / 2 + .62, piso + 1.25, piso + 1.67, .152, .9, .3)
            K.rotulo(B, 'obert_led', fr, u - w / 2 - .46, piso + 1.75, .155, luz=.6 if ctx.noche else 0.0, dorso=False)
            flat(B, fr, u - w / 2 + .05, u + w / 2 - .05, piso + .001, piso + .010, -1.6, -.30, (.030, .032, .035, .95), 't', 1.2)      # felpudo
            del al
        else:
            aplique(B, ctx, fr, u, piso + h + .30, .065 if j == 2 else .0, 1300)


def _muelle(O, c, fr, W, piso, pie, H):
    """La cara de la calle: portón de la descarga, topes de goma, jaulas, palés y cuadros. Todo pegado a la pared, a menos de un metro."""
    B, ctx = O.B, O.ctx
    por = next(h for h in H if h[0] == 'g')
    u0, u1, v1 = por[1], por[3], por[4]
    um = (u0 + u1) / 2
    y = lambda u, w=.4: O.suelo(*[fr.p(u, 0, w)[k] for k in (0, 2)])  # noqa: E731
    for s in (u0 - .30, u1 + .10):                                                 # topes de goma
        flat(B, fr, s, s + .20, y(s) + .35, y(s) + .95, .06, .24, (.02, .02, .021, .9), 'frltb')
    for s in (u0 - .62, u1 + .50):                                                 # guardaesquinas a rayas
        for k in range(6):
            flat(B, fr, s, s + .12, y(s) + .18 * k, y(s) + .18 * (k + 1), .06, .20, K.liso('#d0a02c' if k % 2 else '#1f1f21', .55), 'frl' + ('t' if k == 5 else ''))
    ch(B, fr, u0 - .5, u1 + .5, v1 + .35, v1 + .50, .06, 1.35, '#8f9698', 'flrtb')
    genero(B, 's_carrega', fr, u0 - 1.75, u0 - .75, piso + 1.35, piso + 1.35 + .625, .075, .85, .5)
    aplique(B, ctx, fr, um, v1 + .20, .10, 2400, 4000)
    for u in (W * .30, W * .92):
        if abs(u - um) > 3:
            aplique(B, ctx, fr, u, piso + 3.4, .065, 1500, 3400)
    r = b.azar('muelle')
    for k, u in enumerate((u0 - 2.6, u0 - 3.45)):                                    # jaulas con género
        jaula(B, fr, u, y(u), .62, r)
    for u, h in ((u1 + 1.6, .62), (u1 + 2.9, .30)):                                  # palés apilados y cartón
        pale(B, fr, u, y(u), .55, int(h / .145), r)
    for a, e, v, d in ((u1 + 1.05, u1 + 1.65, .64, .5), (u1 + 1.60, u1 + 2.10, .64, .42)):
        caixa(B, fr, a, e, y(a) + v, y(a) + v + .40, .25, .25 + d)
    c0 = fr.p(u0 - 3.0, y(u0 - 3), .62)
    B.collider_obox([round(q, 3) for q in c0], [1.75, 1.7, .85], round(math.atan2(-fr.U[2], fr.U[0]), 5), 'metal')
    c0 = fr.p(u1 + 2.25, y(u1 + 2.2), .55)
    B.collider_obox([round(q, 3) for q in c0], [2.55, .62, .95], round(math.atan2(-fr.U[2], fr.U[0]), 5), 'wood')
    # instalaciones: cuadro, bajantes, tubos, rejillas y máquinas de frío
    K.tubo_electrico(B, fr, [(u0 - 4.3, y(u0 - 4.3) + 1.7, .085), (u0 - 4.3, piso + 3.7, .085), (u0 - .8, piso + 3.7, .085)], .016)
    ch(B, fr, u0 - 4.70, u0 - 3.90, y(u0 - 4.3) + .55, y(u0 - 4.3) + 1.75, .06, .30, '#9aa09c', 'frltb')
    genero(B, 'comptadors', fr, u0 - 4.65, u0 - 3.95, y(u0 - 4.3) + 1.0, y(u0 - 4.3) + 1.65, .305, .8, .4)
    for u in (1.2, W * .45, W - 1.0):
        if abs(u - um) > 2.4:
            K.bajante(B, fr, u, y(u), piso + 5.3, w=.12, r=.05, color='#a9adab', clave=('calle', round(u)))
    for u in (W * .20, W * .235, W * .27):
        K.aire(B, fr.sub(u, piso + 2.72, .06), 1.0, .82, .36, clave=u, fino=False)
    for u in (W * .14, W * .52, W * .60):
        flat(B, fr, u - .45, u + .45, piso + 2.62, piso + 3.12, .06, .085, K.liso('#7d8385', .5), 'frltb')
        for k in range(5):
            flat(B, fr, u - .41, u + .41, piso + 2.66 + .088 * k, piso + 2.70 + .088 * k, .085, .10, K.liso('#5f6567', .5), 'ftb')
    for u, n in ((W * .10, 'pintada_a'), (W * .66, 'pintada_b'), (W * .40, 'pintada_b')):
        if abs(u - um) > 2.5:
            K.calca(B, n, fr, u, piso + .95, .072, *(2.4, 1.1) if n == 'pintada_a' else (1.5, .85), .85)
    for u in range(2, int(W), 4):
        if abs(u - um) > 2.4:
            K.calca(B, 'xorro_a' if u % 3 else 'xorro_b', fr, u + r.uniform(-.8, .8), O_c(c) - .62, .071, 3.0, .85, r.uniform(.5, .9))


def O_c(c):
    return c.cima


def jaula(B, fr, u, y, w, r, alto=1.62):
    """Jaula rodante de reparto con cajas dentro."""
    c, a, d = K.liso('#8f9598', .38), .36, .40
    f = fr.sub(u, y, w)
    flat(B, f, -a, a, .14, .18, -d, d, c, 'frltkb')
    for x in (-a, a):
        for z in (-d, d):
            K.tubo(B, f, [(x, .14, z), (x, alto, z)], .014, c, 5)
            flat(B, f, x - .02, x + .02, 0, .13, z - .055, z + .055, (.03, .03, .032, .8), 'frlk')
    for z in (-d, d):
        for k in range(5):
            K.tubo(B, f, [(-a, .42 + .29 * k, z), (a, .42 + .29 * k, z)], .006, c, 3)
        if z < 0:
            for k in range(1, 6):
                K.tubo(B, f, [(-a + 2 * a * k / 6, .18, z), (-a + 2 * a * k / 6, alto, z)], .005, c, 3)
    for x in (-a, a):
        for k in range(4):
            K.tubo(B, f, [(x, .55 + .34 * k, -d), (x, .55 + .34 * k, d)], .006, c, 3)
    v = .18
    while v < alto - .45:
        h = r.uniform(.26, .36)
        x = r.uniform(-.02, .02)
        caixa(B, f, -a + .03 + x, .0 + x, v, v + h, -d + .04, d - .06)
        caixa(B, f, .015 + x, a - .03 + x, v, v + h * r.uniform(.8, 1.0), -d + .05, d - .03)
        v += h + .004


def caixa(B, fr, u0, u1, v0, v1, w0, w1, k=.62, caras='frlkt'):
    """Caja de cartón impresa."""
    a = 'caixa_gregal'
    if 'f' in caras:
        genero(B, a, fr, u0, u1, v0, v1, w1, k, .85)
    if 'k' in caras:
        genero(B, a, fr, u0, u1, v0, v1, w0, k, .85, dorso=True)
    for q in 'lr':
        if q in caras:
            f = Frame(fr.p(u1 if q == 'r' else u0, 0, w1 if q == 'r' else w0), tuple(-x for x in fr.W) if q == 'r' else fr.W, fr.V, fr.U if q == 'r' else tuple(-x for x in fr.U))
            genero(B, a, f, 0, w1 - w0, v0, v1, 0, k * .94, .85)
    if 't' in caras:
        tumbado(B, a, fr, u0, u1, w0, w1, v1, None, k, .85, (0, .42, 1, .58))


def pale(B, fr, u, y, w, n=1, r=None, L=1.2, D=.8, tope=False):
    """Palés de madera apilados: tablas arriba, tacos y tablas abajo."""
    r = r or b.azar('pale', u)
    f = fr.sub(u, y, w)
    for k in range(max(1, n)):
        v, dx = .145 * k, r.uniform(-.02, .02) if k else 0
        t = r.uniform(.75, 1.1)
        c = (1.15 * t, 1.0 * t, .86 * t, 1)
        for j in range(5):
            z = -D / 2 + (D - .11) * j / 4
            if k == n - 1 or j in (0, 4):
                K.caja(B, f, -L / 2 + dx, L / 2 + dx, v + .118, v + .14, z, z + .11, c, 'ftlrk', 'mp_madera', trozo=9)
        for x in (-L / 2, -.05, L / 2 - .1):
            K.caja(B, f, x + dx, x + .1 + dx, v + .02, v + .118, -D / 2, D / 2, tuple(q * .7 for q in c[:3]) + (1,), 'fklr', 'mp_madera', trozo=9)
    return f, .145 * max(1, n)


def pale_aigua(B, fr, u, y, w, alto=1.25, D=.8, L=1.2):
    """Palé de agua embalada."""
    f, v = pale(B, fr, u, y, w, 1, L=L, D=D)
    a = L / 2 - .01
    for k in range(2):
        v0, v1 = v + (alto - v) * k / 2, v + (alto - v) * (k + 1) / 2
        genero(B, 'aigua', f, -a, a, v0, v1, D / 2 - .01, .8, .18)
        genero(B, 'aigua', f, -a, a, v0, v1, -D / 2 + .01, .8, .18, dorso=True)
        for s in (-1, 1):
            g = Frame(f.p(s * a, 0, s * (D / 2 - .01)), tuple(-s * x for x in f.W), f.V, tuple(s * x for x in f.U))
            genero(B, 'aigua', g, 0, D - .02, v0, v1, 0, .8, .18, (0, 0, .667, 1))
    tumbado(B, 'aigua', f, -a, a, -D / 2 + .01, D / 2 - .01, alto, None, .6, .2, (0, .02, 1, .30))


# ------------------------------------------------------------------------------------------------ por dentro
PASILLOS = (('cereals', 'galetes', 'xips', 'galetes'), ('pasta', 'conserves', 'olis', 'conserves'), ('neteja', 'sprais', 'paper', 'neteja'), ('sucs', 'refrescos', 'vins', 'sucs'))


def balda(B, f, u0, u1, v, d, r, tipo, alto=.345, k=.80):
    """Una balda con su canto portaprecios y un metro de género detrás de otro. w = 0, el eje de la góndola."""
    chapa = K.liso('#c9ccca', .42)
    flat(B, f, u0, u1, v - .022, v, .02, d, chapa, 'tb', 1.7)
    flat(B, f, u0, u1, v - .040, v + .006, d, d + .008, K.liso('#e9e7df', .35), 'ftb', 1.7)
    n = max(1, int(round((u1 - u0) / 1.0)))
    L = (u1 - u0) / n
    for i in range(n):
        a = u0 + L * i
        t = tipo if r.random() < .8 else r.choice(('conserves', 'galetes', 'olis', 'xips', 'sucs'))
        genero(B, 'g_' + t, f, a, a + L, v, v + alto * r.uniform(.96, 1.0), d - r.uniform(.025, .085), k * r.uniform(.92, 1.05), .42)
        for _ in range(2):
            x = a + r.uniform(.08, L - .12)
            i_, j_ = r.randrange(4), r.randrange(2)
            K.genero(B, 'preus', f, x, v - .017, d + .0095, .070, .036, tinte=(.85, .85, .85), parte=(i_ / 4, j_ / 2, (i_ + 1) / 4, (j_ + 1) / 2))


def gondola(O, x0, x1, z, piso, alto=1.65, fondo=.95, k=0):
    """Estantería de dos caras con cabeceras: el mismo bulto que choca de siempre, ahora con baldas y género."""
    B, r = O.B, b.azar('gondola', round(x0), round(z))
    a, f_ = (x1 - x0) / 2, fondo / 2
    fr = Frame(((x0 + x1) / 2, piso, z), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    osc, cla = K.liso('#3f4548', .5), K.liso('#c3c6c3', .45)
    flat(B, fr, -a + .02, a - .02, 0, .11, -f_ + .03, f_ - .03, osc, 'fklr', 1.7)
    flat(B, fr, -a + .34, a - .34, .11, alto, -.018, .018, cla, 'fkt', 1.7)
    B.collider_obox([round((x0 + x1) / 2, 3), piso, z], [round(2 * a, 3), alto, fondo], 0.0, 'metal')
    V = (.13, .515, .90, 1.285)
    for s in (1, -1):
        g = fr if s > 0 else Frame(fr.p(0, 0, 0), (-1, 0, 0), (0, 1, 0), (0, 0, -1))
        T = PASILLOS[(k + (s > 0)) % 4]
        for j, v in enumerate(V):
            balda(B, g, -a + .345, a - .345, v, f_ - (.0 if j == 0 else .04 + .015 * j), r, T[(j + r.randrange(2)) % 4])
        for u in (-a + .335, a - .345):                                             # costillas que cierran la cara
            flat(B, g, u, u + .012, .11, alto, .0, f_ - .02, cla, 'lrft')
    for s in (-1, 1):                                                               # cabeceras: oferta con su cartel
        h = Frame(fr.p(s * a, 0, 0), (0, 0, -s), (0, 1, 0), (s, 0, 0))
        flat(B, h, -f_ + .01, f_ - .01, .11, alto, -.33, -.32, cla, 'f')
        for u in (-f_ + .01, f_ - .03):
            flat(B, h, u, u + .02, .11, alto, -.33, -.01, cla, 'lrft')
        t = r.choice(('refrescos', 'xips', 'vins', 'galetes', 'neteja', 'cereals'))
        for v in V[:3]:
            flat(B, h, -f_ + .03, f_ - .03, v - .022, v, -.32, -.02, cla, 'tb')
            flat(B, h, -f_ + .03, f_ - .03, v - .04, v + .006, -.02, -.012, K.liso('#d8b23c', .4), 'f')
            genero(B, 'g_' + t, h, -f_ + .03, f_ - .03, v, v + .32, -.05 - r.uniform(0, .05), .82, .42, (0, 0, .9, 1))
        flat(B, h, -f_ + .01, f_ - .01, alto - .32, alto + .10, -.03, -.01, K.liso(AZUL, .5), 'fkt')
        genero(B, 'o_' + r.choice(('sindria', 'estiu', 'peix')), h, -.30, .30, alto - .30, alto + .08, -.008, .85, .4, (0, .04, 1, .34))
    O.ctx.cover.append(dict(p=[round(fr.O[0] - (a + .45), 2), piso, z], n=[-1, 0.0, 0.0], h=alto))
    O.ctx.cover.append(dict(p=[round(fr.O[0] + (a + .45), 2), piso, z], n=[1, 0.0, 0.0], h=alto))


def cartel_pasillo(B, x, y, z, i, d=(1, 0)):
    """Cartel colgado sobre un pasillo, a dos caras."""
    U = (d[0], 0, d[1])
    f = Frame((x, y, z), U, (0, 1, 0), (-U[2], 0, U[0]))
    flat(B, f, -.62, .62, -.22, .22, -.012, .012, K.liso('#1b3a66', .5), 'lrtb')
    genero(B, f'r_{i}', f, -.61, .61, -.205, .205, .013, .85, .5)
    g = Frame((x, y, z), tuple(-q for q in U), (0, 1, 0), (U[2], 0, -U[0]))
    genero(B, f'r_{i}', g, -.61, .61, -.205, .205, .013, .85, .5)
    for u in (-.5, .5):
        K.tubo(B, f, [(u, .22, 0), (u, 1.05, 0)], .003, K.liso('#77797b', .5), 3)


def congelador(B, fr, x0, x1, alto=.92, f_=.55):
    """Arcón de congelados: cuba blanca con parachoques, género a la vista y tapas de vidrio con marco."""
    flat(B, fr, x0, x1, .10, alto - .05, -f_, f_, K.liso('#dfe1dd', .32), 'fklr', 1.5)
    flat(B, fr, x0 + .04, x1 - .04, 0, .10, -f_ + .05, f_ - .05, NEGRO, 'fklr', 3)
    for s in (-1, 1):
        w0, w1 = sorted((s * f_, s * (f_ + .022)))
        flat(B, fr, x0, x1, .30, .40, w0, w1, K.liso(AZUL, .55), 'ftblr' if s > 0 else 'ktblr', 1.5)
    flat(B, fr, x0 + .07, x1 - .07, .55, alto - .05, -f_ + .07, -f_ + .072, K.liso('#d3dadd', .4), 'f', 1.5)        # paredes de dentro
    flat(B, fr, x0 + .07, x1 - .07, .55, alto - .05, f_ - .072, f_ - .07, K.liso('#d3dadd', .4), 'k', 1.5)
    n = max(1, int(round((x1 - x0 - .14) / 1.42)))
    L = (x1 - x0 - .14) / n
    c = K.liso('#c7cacb', .34)
    for i in range(n):
        a = x0 + .07 + L * i
        tumbado(B, 'm_congelats', fr, a, a + L, -f_ + .07, f_ - .07, .66 + .03 * (i % 2), None, .9, .45, (0, 0, 1, 1) if i % 2 else (1, 0, 0, 1))
        q = [fr.p(a, alto - .012, f_ - .06), fr.p(a + L, alto - .012, f_ - .06), fr.p(a + L, alto - .012, -f_ + .06), fr.p(a, alto - .012, -f_ + .06)]
        B.quad_uv('shopglass', q, [(0, 0), (L, 0), (L, 1), (0, 1)], (1, 1, 1, .22), 'vc')
        flat(B, fr, a - .02, a + .02, alto - .03, alto, -f_ + .05, f_ - .05, c, 'tlr')
    for w0, w1 in ((-f_, -f_ + .07), (f_ - .07, f_)):
        flat(B, fr, x0, x1, alto - .05, alto, w0, w1, c, 'tfk', 1.7)
    for u0, u1 in ((x0, x0 + .07), (x1 - .07, x1)):
        flat(B, fr, u0, u1, alto - .05, alto, -f_, f_, c, 'tlr')


def murales(B, ctx, w, u0, u1, alto=2.05, r=None):
    """Mural refrigerado abierto: fondo oscuro, cuatro baldas con género, su regleta y el zócalo. w: marco pegado a la pared (w hacia la sala)."""
    r = r or b.azar('mural')
    flat(B, w, u0, u1, .10, .52, .02, .80, K.liso('#d3d6d3', .34), 'flrt', 1.4)
    flat(B, w, u0 + .02, u1 - .02, 0, .10, .02, .74, NEGRO, 'f', 3)
    flat(B, w, u0, u1, alto - .20, alto, .02, .72, K.liso(AZUL, .4), 'flrtb', 1.4)
    flat(B, w, u0, u1, .52, alto - .20, .10, .104, K.liso('#b9c0c2', .5), 'f', 1.4)
    for u in (u0, u1 - .04):
        flat(B, w, u, u + .04, .52, alto - .20, .02, .78, K.liso('#d3d6d3', .34), 'flr', 1.6)
    n = int(round((u1 - u0) / 2.6))
    for i in range(n):
        a, e = u0 + .04 + (u1 - u0 - .08) * i / n, u0 + .04 + (u1 - u0 - .08) * (i + 1) / n
        flat(B, w, e - .012, e + .012, .52, alto - .20, .10, .60, K.liso('#c9ccca', .4), 'flr') if i < n - 1 else None
        t = ('lactis', 'lactis', 'embotits', 'embotits', 'refrescos', 'refrescos', 'sucs')[i % 7]
        for j, v in enumerate((.54, .88, 1.21, 1.52)):
            d = .74 - .10 * j
            if j:
                flat(B, w, a, e - .02, v - .02, v, .10, d, K.liso('#c9ccca', .4), 'tb', 1.4)
            flat(B, w, a, e - .02, v - .035, v + .004, d, d + .007, K.liso('#e9e7df', .35), 'f', 1.4)
            m = max(1, int(round((e - a) / 1.0)))
            for k in range(m):
                x0, x1 = a + (e - a) * k / m, a + (e - a) * (k + 1) / m - .02 * (k == m - 1)
                genero(B, 'g_' + t, w, x0, x1, v, v + .305, d - r.uniform(.03, .10), .92, .35)
        if ctx.noche:
            B.box_frame('emit', w, a + .05, e - .07, alto - .206, alto - .202, .60, .66, (.93, .97, 1.0, .55), 'nb', 'b')
            F.interior(ctx, w.p((a + e) / 2, alto - .35, .95), 'local', 620, 5200)
    genero(B, 'r_4', w, u0 + .3, u0 + 1.5, alto + .06, alto + .46, .40, .85, .5)


def mostrador(B, ctx, g, L, celda, titulo, color):
    """Mostrador de fresco. g: marco con +w hacia el cliente, u de 0 a L y w = 0 en la cara del cliente."""
    m, c = P.azulejo('#c9d6d6')
    K.caja(B, g, 0, L, .12, .84, -.80, 0, c, 'flr', m, trozo=1.4)
    flat(B, g, .03, L - .03, 0, .12, -.76, -.05, NEGRO, 'f', 3)
    ac = K.liso('#b3b8ba', .28)
    flat(B, g, 0, L, .84, .90, -.80, .02, ac, 'flrt', 1.4)
    n = max(1, int(round(L / 1.25)))
    for i in range(n):
        a, e = L * i / n, L * (i + 1) / n
        tumbado(B, celda, g, a + .02, e - .02, -.68, -.05, .92, 1.06, .95, .35)
        flat(B, g, a - .008, a + .008, .90, 1.36, -.70, -.02, ac, 'flr') if i else None
        K.vidrio(B, g, a + .01, e - .01, .92, 1.34, -.015, .12)
    flat(B, g, 0, L, 1.34, 1.365, -.45, .0, ac, 'ftbk', 1.6)
    for u in (0, L - .02):
        flat(B, g, u, u + .02, .90, 1.36, -.70, -.02, ac, 'flr')
    if ctx.noche:
        B.box_frame('emit', g, .1, L - .1, 1.334, 1.338, -.40, -.34, (1.0, .92, .84, .6), 'nb', 'b')
        for i in range(max(1, int(L / 3.2))):
            F.interior(ctx, g.p(L * (i + .5) / max(1, int(L / 3.2)), 1.28, -.38), 'local', 520, 3600)
    # la pared de detrás: alicatado, repisa, rótulo y balanza
    f = g.sub(0, 0, -2.31)
    m, c = P.azulejo('#dfe4e0')
    K.lamina(B, m, f, 0, L, .0, 2.25, 0, c, None, 'vc', 1.5)
    m, c = P.azulejo(color)
    K.lamina(B, m, f, 0, L, 2.25, 2.40, .002, c, None, 'vc', 1.5)
    flat(B, f, .3, L - .3, 1.42, 1.45, .0, .28, ac, 'ftb', 1.6)
    K.letras(B, titulo, f.sub(L / 2 - .22 * len(titulo), 2.62, .0), .40, .04, color, 'gotica', .012, ancho=.44 * len(titulo))
    q = g.sub(L * .30, .90, -.42)
    flat(B, q, -.17, .17, .0, .12, -.17, .17, K.liso('#d9dad6', .4), 'frlk')
    flat(B, q, -.19, .19, .12, .14, -.16, .16, ac, 'tfrlk')


def fruta(B, g, a=1.7, D=.6, r=None):
    """Mesa de fruta a dos aguas: patas y faldón de tabla, cajas inclinadas y precios."""
    r = r or b.azar('fruta')
    mt, c = P.tabla('verde_feria')
    K.caja(B, g, -a, a, .08, .56, -D + .06, D - .06, c, 'fklr', mt, trozo=1.4)
    flat(B, g, -a + .05, a - .05, 0, .08, -D + .10, D - .10, NEGRO, 'fklr', 3)
    md = (1.15, 1.0, .82, 1)
    n = 5
    L = 2 * a / n
    k = r.randrange(8)
    for s in (1, -1):
        h = g if s > 0 else Frame(g.p(0, 0, 0), tuple(-x for x in g.U), g.V, tuple(-x for x in g.W))
        for i in range(n):
            u0, u1 = -a + L * i + .015, -a + L * (i + 1) - .015
            k += r.choice((1, 3))
            v0, v1 = .60, .86
            tumbado(B, 'f_' + FRUITA[k % 8], h, u0 + .02, u1 - .02, .05, D - .02, v0 + .10, v1 + .10, .85, .5)
            K.caja(B, h, u0, u1, v0 - .06, v0 + .125, D - .03, D, md, 'ft', 'mp_madera', trozo=9)
            for u in (u0, u1 - .015):
                q = [(u, v0 - .06, D), (u, v0 + .125, D), (u, v1 + .125, .03), (u, v1 - .10, .03)]
                for z in (0, .015):
                    P_ = [h.p(x + z, y, w) for x, y, w in q]
                    B.quad_uv('mp_madera', P_ if z else P_[::-1], [(p[2], p[1]) for p in (q if z else q[::-1])], md, 'vc')
            x = (u0 + u1) / 2 + r.uniform(-.1, .1)
            K.genero(B, 'preus', h, x, v0 + .20, D - .012, .15, .075, tinte=(.9, .9, .9), parte=((i % 4) / 4, (k % 2) / 2, (i % 4 + 1) / 4, (k % 2 + 1) / 2))
    K.caja(B, g, -a, a, .90, .97, -.03, .03, md, 'fkt', 'mp_madera', trozo=1.7)


def caja_cobro(B, ctx, c, i):
    """Puesto de cobro: cinta, murete, lector, pantalla y su número encendido. c: centro del mueble, u a lo largo."""
    flat(B, c, -1.1, 1.1, .08, .80, -.36, .36, K.liso('#d3d4cf', .36), 'frlk', 1.2)
    flat(B, c, -1.1, 1.1, .36, .56, -.366, .366, K.liso(AZUL, .4), 'fk', 1.2)
    flat(B, c, -1.05, 1.05, 0, .08, -.31, .31, NEGRO, 'frlk')
    st = K.liso('#aeb3b5', .28)
    flat(B, c, -1.12, 1.12, .80, .88, -.38, .38, st, 'frlk', 1.2)
    flat(B, c, -1.02, .22, .88, .884, -.27, .27, (.022, .022, .024, .6), 't')
    for a, e, x, y in ((-1.12, 1.12, -.38, -.27), (-1.12, 1.12, .27, .38), (-1.12, -1.02, -.27, .27), (.22, 1.12, -.27, .27)):
        flat(B, c, a, e, .879, .886, x, y, st, 't')
    flat(B, c, .30, .52, .886, .888, -.14, .14, (.01, .012, .014, .08), 't')                              # lector
    flat(B, c, -.32, -.28, .885, .925, -.24, .24, K.liso('#b5382c', .4), 'frlkt')                          # separador
    flat(B, c, .78, .82, .88, 1.22, -.02, .02, K.liso('#2a2c2f', .4), 'frlk')
    flat(B, c, .62, .98, 1.20, 1.45, -.03, .0, K.liso('#1c1e21', .35), 'frltkb')
    if ctx.noche:
        B.box_frame('emit', c, .64, .96, 1.22, 1.43, .0, .002, (.45, .70, .95, .02), 'nb', 'f')
    flat(B, c, .88, 1.02, .88, 1.02, .16, .30, K.liso('#2b2d31', .4), 'frltk')                            # datáfono
    K.tubo(B, c, [(0, .88, -.32), (0, 2.12, -.32)], .020, st, 6)
    flat(B, c, -.17, .17, 1.92, 2.16, -.35, -.29, K.liso('#2a2c2f', .5), 'frltkb')
    if ctx.noche:
        for d in (-.352, -.288):
            B.box_frame('emit', c, -.13, .13, 1.96, 2.12, d - .001, d + .001, (.35, .85, .45, .10) if i in (1, 2) else (.6, .6, .6, .004), 'nb', 'f' if d > -.3 else 'k')
    f = c.sub(-1.13, 0, 0)                                                                                 # chicles y revistas en la punta
    h = Frame(f.p(0, 0, 0), tuple(c.W), c.V, tuple(-x for x in c.U))
    for k in range(3):
        K.genero(B, ('gelats_paper', 'llaunes', 'revistes')[k], h, 0, .26 + .21 * k, .012, .60, .17, tinte=(.8, .8, .8))
    # taburete
    q = c.sub(.55, 0, .62)
    K.cil(B, q, 0, .42, 0, .17, .06, K.liso('#2b2d31', .7), 10)
    K.cil(B, q, 0, .03, 0, .022, .40, st, 6)
    flat(B, q, -.2, .2, 0, .03, -.03, .03, st, 'frlkt')
    flat(B, q, -.03, .03, 0, .03, -.2, .2, st, 'frlkt')


def sala(O, piso, techo):
    """Lo que cuelga y lo que va por las paredes: conducto, carteles, vinilos, extintores y colores."""
    B, ctx = O.B, O.ctx
    y = piso + techo
    fr = Frame((-48.0, piso, -57.8), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    B.cylinder('mp_chapa', fr.p(-13.4, techo - .62, 0), .26, 26.8, seg=12, color=P.tinte('mp_chapa', '#b3b8ba'), mode='vc', caps=(True, True), axis=(1, 0, 0))
    for k in range(9):
        u = -12.6 + 3.1 * k
        K.cil(B, fr, u, techo - .62, 0, .272, .05, K.liso('#8f9598', .4), 12, 'u', tapas=(False, False))
        flat(B, fr, u + .9, u + 1.7, techo - .74, techo - .50, .235, .262, K.liso('#6d7375', .5), 'ftb')
        K.tubo(B, fr, [(u, techo - .36, 0), (u, techo, 0)], .005, K.liso('#77797b', .5), 3)
    for i, (x, z) in enumerate(((-50.7, -57.8), (-50.7, -54.2), (-50.7, -50.6), (-41.5, -50.6))):
        cartel_pasillo(B, x, piso + 2.72, z, i % 4 + 1, (0, 1))
    for x, z, i in ((-41.5, -54.2, 3), (-41.5, -57.6, 2)):
        cartel_pasillo(B, x, piso + 2.72, z, i, (0, 1))
    # techo de placas: la perfilería, y la franja azul de la casa por las paredes
    c = next(q for q in O.cuerpos if q.id.endswith('6820101CF2462S_part1'))
    R = b.desplaza(c.ring, -.28, True)
    gris, x0, z0, z1 = K.liso('#8d9092', .55), -61.8, -69.6, -36.1
    for i in range(int(27.8 / 1.2) + 1):
        x = x0 + 1.2 * i
        a, e = corta(R, (x, -45.0), (0, 1), 0)
        _tira(B, [(x - .013, y, -45.0 + a), (x + .013, y, min(z1, -45.0 + e))], gris, 0)
    for i in range(int((z1 - z0) / 1.2) + 1):
        z = z1 - 1.2 * i
        if z < -69:
            break
        a, e = corta(R, (-60.0 if z < -62.5 else -45.0, z), (1, 0), 0)
        o = -60.0 if z < -62.5 else -45.0
        _tira(B, [(o + a, y, z - .013), (o + e, y, z + .013)], gris, 1)
    n = len(R)
    for i in range(n):
        a, e = R[i], R[(i + 1) % n]
        d = ((e[0] - a[0]) / math.dist(a, e), (e[1] - a[1]) / math.dist(a, e))
        f = Frame((a[0], piso, a[1]), (d[0], 0, d[1]), (0, 1, 0), (-d[1], 0, d[0]))
        L = math.dist(a, e)
        s0, s1 = (0, L)
        if a[1] > -36.1 and e[1] > -36.1:
            continue
        if a[1] > -36.1:
            s0 = (a[1] + 36.1) / abs(d[1])
        if e[1] > -36.1:
            s1 = L - (e[1] + 36.1) / abs(d[1])
        flat(B, f, s0, s1, 3.30, 3.56, 0, .035, K.liso(AZUL, .5), 'ftb', 1.8)
        flat(B, f, s0, s1, 3.24, 3.29, 0, .030, K.liso('#58a3b5', .5), 'ftb', 1.8)
        x = s0                                                                      # rodapié, cortado en las puertas
        H = sorted(por_dentro(O, c, i, a, d, 'x'))
        for h0, h1 in H + [(s1, s1)]:
            if h0 - x > .1:
                flat(B, f, x, h0, 0, .12, 0, .02, K.liso('#4a4f52', .5), 'ft', 1.8)
            x = max(x, h1)
    f = Frame((-61.86, piso, -36.08), (1, 0, 0), (0, 1, 0), (0, 0, -1))
    g = Frame((-34.0, piso, -36.08), (-1, 0, 0), (0, 1, 0), (0, 0, -1))
    flat(B, g, 0, 27.8, 3.30, 3.56, 0, .035, K.liso(AZUL, .5), 'ftb', 1.8)
    for u in (4.1, 26.3):
        _extintor(B, g, u)
    del f


def _tira(B, q, col, eje):
    """Raya mirando hacia abajo, 6 mm por debajo del techo."""
    (x0, y, z0), (x1, _, z1) = q
    n = max(1, int(round(((x1 - x0) if eje else (z1 - z0)) / 2.4)))
    for i in range(n):
        s, t = i / n, (i + 1) / n
        a, e = ((x0 + (x1 - x0) * s, x0 + (x1 - x0) * t), (z0, z1)) if eje else ((x0, x1), (z0 + (z1 - z0) * s, z0 + (z1 - z0) * t))
        B.quad_uv('flat', [(a[0], y - .006, e[0]), (a[1], y - .006, e[0]), (a[1], y - .006, e[1]), (a[0], y - .006, e[1])], [(0, 0), (1, 0), (1, 1), (0, 1)], col, 'vc')


def corta(R, p, d, m):
    """Por dónde sale del polígono R la recta p + t·d, a los dos lados de p, con m de margen."""
    ts = []
    for i in range(len(R)):
        a, e = R[i], R[(i + 1) % len(R)]
        ex, ez = e[0] - a[0], e[1] - a[1]
        q = d[0] * ez - d[1] * ex
        if abs(q) < 1e-9:
            continue
        t, s = ((a[0] - p[0]) * ez - (a[1] - p[1]) * ex) / q, ((a[0] - p[0]) * d[1] - (a[1] - p[1]) * d[0]) / q
        if 0 <= s <= 1:
            ts.append(t)
    lo, hi = [t for t in ts if t < 0], [t for t in ts if t > 0]
    return (max(lo) + m, min(hi) - m) if lo and hi else (0, 0)


def azotea(O, c, y, claraboyas, caja):
    """La cubierta: juntas de la lámina, claraboyas con su marco, bajantes, extractores, conductos y charcos. Nada nuevo choca ni pasa de media pierna,
    salvo los extractores, que van pegados a lo que ya chocaba."""
    B, ctx = O.B, O.ctx
    r, R = b.azar('azotea'), b.desplaza(c.ring, -.40, True)
    osc = (.11, .11, .12, .9)
    for i in range(15):
        x = -61.0 + 1.95 * i
        a, e = corta(R, (x, -40.0 if x > -54 else -45.0), (0, 1), 0)
        o = -40.0 if x > -54 else -45.0
        n = 6
        for k in range(n):
            z0, z1 = o + a + (e - a) * k / n, o + a + (e - a) * (k + 1) / n
            if caja[0] - .1 < x < caja[1] + .1 and z1 > caja[2] and z0 < caja[3]:
                continue
            B.quad_uv('flat', [(x - .02, y + .008, z1), (x + .02, y + .008, z1), (x + .02, y + .008, z0), (x - .02, y + .008, z0)], [(0, 0), (1, 0), (1, 1), (0, 1)], osc, 'vc')
    al, gr = K.liso('#8f9598', .35), K.liso('#6d7377', .5)
    for x, z in claraboyas:
        f = Frame((x, y, z), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        for u0, u1, w0, w1 in ((-1.55, 1.55, .72, .85), (-1.55, 1.55, -.85, -.72), (-1.55, -1.42, -.72, .72), (1.42, 1.55, -.72, .72)):
            flat(B, f, u0, u1, .72, .82, w0, w1, al, 'fklrt', 1.6)
        for u in (-.71, 0, .71):
            flat(B, f, u - .025, u + .025, .78, .80, -.72, .72, al, 'tlr')
        flat(B, f, -1.62, 1.62, 0, .10, -.92, .92, K.liso('#5a5c5e', .85), 'fklrt', 1.6)
    for k, (x, z) in enumerate(((-60.6, -58.6), (-60.6, -45.6), (-57.6, -62.0), (-54.2, -50.0), (-41.8, -50.0), (-37.2, -39.0))):
        K.extractor(B, x, y, z, .17, .80, '#9da1a3', k)
    for u in (.9, 2.4, 3.9, 5.4, 6.9, 8.1):                                            # bridas del conducto
        f = Frame((-60.6, y, -56.0 + u), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        flat(B, f, -.37, .37, .13, .82, -.025, .025, al, 'fklrt')
    for P_ in ([(-50.2, .07, -25.6), (-52.4, .07, -25.6), (-52.4, .07, -33.0), (-60.2, .07, -33.0), (-60.2, .07, -46.6)], [(-45.0, .07, -26.6), (-42.0, .07, -30.2), (-41.6, .07, -48.0), (-41.6, .07, -49.2)]):
        for j, (rad, col) in enumerate(((.045, K.liso('#c9c6bc', .7)), (.028, K.liso('#a8794e', .4)))):
            K.tubo(B, Frame((0, y, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)), [(p[0] + .11 * j, p[1], p[2] + .11 * j) for p in P_], rad, col, 6)
        for a, e in zip(P_, P_[1:]):
            for t in (.25, .75):
                x, z = a[0] + (e[0] - a[0]) * t, a[2] + (e[2] - a[2]) * t
                B.obox('mp_madera', (x + .05, y, z + .05), (.30, .035, .30), 0, (.8, .7, .6, 1), 'vc', 'frlkt')
    for _ in range(16):
        x, z = r.uniform(-60, -36), r.uniform(-64, -34)
        if b.dentro((x, z), R) and all(abs(x - q[0]) > 2.6 or abs(z - q[1]) > 1.9 for q in claraboyas):
            K.calca_suelo(B, r.choice(('taca', 'greix_a', 'humitat')), x, y + .010, z, r.uniform(0, 6.3), fuerza=r.uniform(.5, .9), ancho=r.uniform(1.4, 2.6), alto=r.uniform(.9, 1.6))
    # luz: a la salida del casetón y en la pantalla, frente a la escalera de hierro
    f = Frame((caja[0], y, (caja[2] + caja[3]) / 2), (0, 0, 1), (0, 1, 0), (-1, 0, 0))
    aplique(B, ctx, f, -.95, 2.22, .0, 1700, 3600)
    f = Frame((caja[1], y, (caja[2] + caja[3]) / 2), (0, 0, -1), (0, 1, 0), (1, 0, 0))
    aplique(B, ctx, f, 0, 2.05, .0, 1500, 3600)
    f = Frame(((caja[0] + caja[1]) / 2, y, caja[2]), (-1, 0, 0), (0, 1, 0), (0, 0, -1))
    aplique(B, ctx, f, 0, 2.05, .0, 1500, 3600)
    del gr


def instala(O, piso, techo):
    """Trastienda: estantería de carga con cajas, transpaleta, cuadros."""
    B = O.B
    _paredes_trastienda(O, piso, techo)
    r = b.azar('trastienda')
    for x, z, L, D, h in ((-58.0, -31.6, 3.0, 1.0, 2.2), (-37.6, -34.2, 2.2, .9, 2.2)):
        f = Frame((x, piso, z), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        for u in (-L / 2, 0, L / 2 - .06) if L > 2.5 else (-L / 2, L / 2 - .06):
            for w in (-D / 2, D / 2 - .06):
                flat(B, f, u, u + .06, 0, h + .1, w, w + .06, K.liso('#2f5a8c', .5), 'frlk')
        for v in (.12, .86, 1.60):
            for w in (-D / 2, D / 2 - .05):
                flat(B, f, -L / 2, L / 2, v - .10, v, w, w + .05, K.liso('#c9722c', .5), 'fktb', 1.6)
            flat(B, f, -L / 2, L / 2, v, v + .015, -D / 2, D / 2, K.liso('#a08a68', .8), 'tb', 1.6)
            u = -L / 2 + .08
            while u < L / 2 - .5:
                a, e = r.uniform(.42, .60), r.uniform(.30, .55)
                caixa(B, f, u, u + a, v + .016, v + .016 + e, -D / 2 + .06, D / 2 - .06, r.uniform(.55, .70))
                u += a + r.uniform(.01, .10)
    for x, z, L, D, h in ((-41.6, -30.2, 1.2, 1.0, 1.25), (-50.2, -26.2, 1.2, 1.0, 1.10), (-46.6, -26.6, 1.2, 1.2, 1.4), (-55.4, -26.6, 1.2, .8, 1.15)):
        f = Frame((x, piso, z), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        if x == -41.6:
            pale_aigua(B, f, 0, 0, 0, h, D, L)
            continue
        pale(B, f, 0, 0, 0, 1, r, L, D)
        v = .145
        m = max(2, int((h - v) / .36))
        for k in range(m):
            e = (h - v) / m
            for a, c in ((-L / 2, -.01), (.01, L / 2)):
                j = r.uniform(-.012, .012)
                caixa(B, f, a + j, c + j, v + e * k, v + e * (k + 1) - .004, -D / 2 + .01, D / 2 - .01, r.uniform(.55, .68), 'frlk' + ('t' if k == m - 1 else ''))


def _franja(B, f, tramos):
    """Zócalo pintado hasta 1,2 m, con su raya, y tablón contra golpes de carretilla."""
    for a, e in tramos:
        if e - a < .15:
            continue
        flat(B, f, a, e, .12, 1.20, 0, .006, K.liso('#7f98a5', .45), 'ft', 1.4)
        flat(B, f, a, e, 1.20, 1.25, 0, .008, K.liso(AZUL, .5), 'ft', 1.4)
        flat(B, f, a, e, 0, .12, 0, .02, K.liso('#4a4f52', .5), 'ft', 1.4)
        if e - a > 1.2:
            K.caja(B, f, a + .05, e - .05, .42, .60, .006, .042, (1.05, .92, .78, 1), 'ftblr', 'mp_madera', trozo=1.6)


def _paredes_trastienda(O, piso, techo):
    """Zócalos, puerta de la cámara, tubos, cuadro, tablón de avisos, extintores y el paso pintado en el suelo. Solo lo que va pegado a la pared."""
    from .pz_edif_super import CAJA, TABIQUE_Z
    from .pz_edif_comun import marco_xz
    B, ctx = O.B, O.ctx
    c = next(q for q in O.cuerpos if q.id.endswith('6820101CF2462S_part1'))
    R = b.desplaza(c.ring, -.28, True)
    for i in range(len(R)):
        a, e = R[i], R[(i + 1) % len(R)]
        L = math.dist(a, e)
        d = ((e[0] - a[0]) / L, (e[1] - a[1]) / L)
        zt = TABIQUE_Z + .12
        s0, s1 = 0, L
        if a[1] < zt and e[1] < zt:
            continue
        if a[1] < zt:
            s0 = (zt - a[1]) / d[1]
        if e[1] < zt:
            s1 = (zt - a[1]) / d[1]
        f = marco_xz(a, d, piso)
        _franja(B, f, libre(s0, s1, por_dentro(O, c, i, a, d, 'xyg', .06)))
    x0, x1, z0, z1 = CAJA
    for p, d, L in (((x0 + 1.45, z1 + .07), (1, 0), x1 - x0 - 1.45), ((x1 + .07, z1), (0, -1), z1 - z0), ((x1, z0 - .07), (-1, 0), x1 - x0 - 1.45)):
        _franja(B, marco_xz(p, d, piso), [(0, L)])
    f = marco_xz((-61.86, TABIQUE_Z + .08), (1, 0), piso)
    _franja(B, f, [(.1, 1.95), (4.05, 7.3), (9.7, 21.35), (23.45, 27.8)])
    ac = K.liso('#d9dcdb', .32)
    for u0, u1 in ((1.94, 4.06), (21.34, 23.46)):                                   # cercos de chapa de los dos pasos
        for a, e, x, y in ((u0, u0 + .06, 0, 2.34), (u1 - .06, u1, 0, 2.34), (u0, u1, 2.30, 2.36)):
            flat(B, f, a, e, x, y, 0, .035, K.liso('#8f9598', .35), 'frltb', 1.4)
    # puerta corredera de la cámara, con su carril, y el rótulo
    flat(B, f, 7.5, 9.4, .04, 2.36, .02, .10, ac, 'frltb', 1.0)
    flat(B, f, 7.55, 7.62, .10, 2.30, .10, .108, K.liso('#4a4f52', .5), 'f')
    flat(B, f, 7.5, 9.4, .04, .34, .10, .104, K.liso('#9da3a6', .3), 'f', 1.0)
    flat(B, f, 7.0, 11.4, 2.42, 2.52, 0, .13, K.liso('#8f9598', .35), 'frltb', 1.6)
    for u in (7.9, 9.0):
        flat(B, f, u, u + .08, 2.30, 2.50, .10, .13, K.liso('#3a3d40', .5), 'frlb')
    K.barra(B, 'flat', f.sub(7.72, 0, .16), 'v', .85, 1.35, [(-.014, -.014), (.014, -.014), (.014, .014), (-.014, .014)], K.liso('#26282a', .4), True, False, 9)
    flat(B, f, 9.55, 9.67, 1.30, 1.50, 0, .05, K.liso('#e8e8e4', .4), 'frltb')
    flat(B, f, 9.57, 9.65, 1.42, 1.48, .05, .052, (.16, .02, .02, .3), 'f')
    # tubos por el techo y bajadas
    for z, rad, col, v in ((.35, .055, '#b9bdbd', techo - .30), (.52, .035, '#a8794e', techo - .26), (.64, .035, '#a8794e', techo - .26)):
        K.tubo(B, f, [(.2, v, z), (27.4, v, z)], rad, K.liso(col, .45), 8)
    for k in range(10):
        flat(B, f, 1.4 + 2.8 * k, 1.44 + 2.8 * k, techo - .36, techo, .28, .70, K.liso('#77797b', .5), 'frlk')
    for u, v0, v1 in ((12.3, 1.95, techo - .02), (12.36, 1.95, techo - .02), (12.42, 1.95, techo - .02), (9.61, 1.5, techo - .02), (24.4, 1.45, techo - .02)):
        K.tubo(B, f, [(u, v0, .015), (u, v1, .015)], .009, K.liso('#b9b6ad', .6), 4)
    genero(B, 'comptadors', f, 11.9, 12.9, 1.35, 1.95, .10, .8)
    flat(B, f, 11.87, 12.93, 1.32, 1.98, 0, .099, K.liso('#a8aaa6', .5), 'frltb')
    # tablón con papeles, reloj de fichar
    K.caja(B, f, 14.2, 15.6, 1.30, 2.15, 0, .025, (.95, .72, .50, 1), 'frltb', 'mp_madera', trozo=1.4)
    r = b.azar('avisos')
    for k in range(7):
        u, v = 14.3 + .18 * k + r.uniform(-.02, .02), 1.42 + .36 * (k % 2) + r.uniform(-.04, .06)
        t = r.uniform(.72, .9)
        flat(B, f, u, u + .16, v, v + .22, .025, .027, (t, t * r.uniform(.9, 1), t * r.uniform(.72, 1), .9), 'f')
    genero(B, 'horari', f, 16.2, 16.55, 1.45, 1.95, .008, .85)
    for u in (6.9, 24.9):
        _extintor(B, f, u)
    # paso pintado en el suelo, gastado
    for z in (-34.95, -32.75):
        x = -61.2
        while x < -35.2:
            L = r.uniform(.5, 1.5)
            if r.random() < .88:
                t = r.uniform(.6, 1.0)
                y = piso + .004
                B.quad_uv('flat', [(x, y, z + .04), (x + L, y, z + .04), (x + L, y, z - .04), (x, y, z - .04)], [(0, 0), (1, 0), (1, 1), (0, 1)], (*[q * t for q in K.liso('#d2a51f', .6)[:3]], .6), 'vc')
            x += L + r.uniform(0, .05)
    for _ in range(12):
        K.calca_suelo(B, r.choice(('greix_a', 'greix_b', 'rodada', 'taca')), r.uniform(-61, -36), piso + .005, r.uniform(-35.2, -33), r.uniform(-.3, .3), fuerza=r.uniform(.3, .6), ancho=r.uniform(.8, 1.6), alto=r.uniform(.6, 1.0))


def _extintor(B, f, u):
    K.cil(B, f, u, .92, .10, .062, .40, K.liso('#b3201c', .35), 10, 'v', tapas=(True, True))
    flat(B, f, u - .02, u + .02, 1.12, 1.19, .08, .12, K.liso('#26282a', .5), 'frltb')
    flat(B, f, u - .10, u + .10, 1.45, 1.65, 0, .004, K.liso('#b3201c', .5), 'f')
    flat(B, f, u - .035, u + .035, 1.49, 1.61, .004, .006, (.8, .8, .8, .5), 'f')


# ------------------------------------------------------------------------------------------------ explanada
CENTRO = -76.9                                                                      # raya entre las dos filas de en medio


def explanada(O):
    """Topes de rueda, señales, farolas de doble brazo y manchas. Nada que estreche un paso: lo que choca va en la raya entre filas o junto a la tapia."""
    B, ctx = O.B, O.ctx
    from . import pz_rasgos as R
    from .suciedad import pega
    r = b.azar('explanada')
    hor = (.95, .93, .88, 1)
    z = -66.0
    while z < -4.5:
        for x, si in ((-91.0, True), (CENTRO - .42, -63.5 < z < -11), (CENTRO + .42, -63.5 < z < -11)):
            if not si or r.random() < .10:
                continue
            y = O.suelo(x, z + 1.22)
            f = Frame((x, y, z + 1.22 + r.uniform(-.06, .06)), (0, 0, -1), (0, 1, 0), (1, 0, 0))
            K.barra(B, 'mp_hormigon', f, 'u', -.85, .85, [(-.05, -.075), (-.05, .075), (.09, .05), (.09, -.05)], tuple(q * r.uniform(.75, 1.05) for q in hor[:3]) + (1,), False, True, 9)
        z += 2.45
    for x, z_, g in ((CENTRO, -49.2, math.pi / 2), (CENTRO, -14.6, math.pi / 2)):
        doble(O, x, z_, g)
    for x, z_, g, n, a in ((CENTRO, -64.3, 0.0, 's_clients', .60), (-63.05, -41.95, -math.pi / 2, 's_reservat', .42), (-90.95, -9.0, math.pi / 2, 's_clients', .60)):
        senal(O, x, z_, g, n, a)
    del R
    for k in range(46):                                                             # aceite en las plazas, rodadas en los pasillos
        if k < 26:
            x = r.choice((-88.6, -79.3, -74.6, -64.8)) + r.uniform(-.8, .8)
            z_ = r.uniform(-65, -6)
            pega(B, ctx, r.choice(('greix_a', 'greix_b', 'taca', 'taca')), x, z_, r.uniform(0, 6.3), r.uniform(.8, 1.5), r.uniform(.5, .95), tipos=None)
        elif k < 36:
            pega(B, ctx, 'rodada', r.choice((-83.8, -69.6)) + r.uniform(-1.4, 1.4), r.uniform(-62, -8), math.pi / 2 + r.uniform(-.25, .25), r.uniform(1.2, 2.2), r.uniform(.35, .7), tipos=None)
        else:
            pega(B, ctx, r.choice(('papers', 'xiclets', 'burilles')), r.uniform(-67, -63.4), r.uniform(-60, -36), r.uniform(0, 6.3), 1.0, r.uniform(.5, .9), tipos=None)
    _firme(B, ctx)
    for x, z_, g in ((-86.6, -39.6, .7), (-66.0, -56.8, 2.3), (-71.4, -13.2, -1.1)):       # carros que nadie ha devuelto
        f = Frame((x, O.suelo(x, z_), z_), (math.cos(g), 0, -math.sin(g)), (0, 1, 0), (math.sin(g), 0, math.cos(g)))
        carro(B, f)
        B.collider_obox([x, O.suelo(x, z_), z_], [.55, .98, .95], g, 'metal')


def _cinta(B, ctx, mat, p, q, an, col, h, paso=1.0, modo='vc', borde=0.0, r=None, gasto=0.0):
    """Banda tumbada sobre el terreno de p a q; borde: lo que tiemblan los lados; gasto: parte que se ha borrado."""
    L = math.dist(p, q)
    d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
    n, m = max(1, int(L / paso + .5)), max(1, int(an / 1.0 + .5))
    j = [[(r.uniform(-borde, borde) if borde and k in (0, m) else 0.0) for k in range(m + 1)] for _ in range(n + 1)]
    P = [[(p[0] + d[0] * L * i / n - d[1] * (an * (k / m - .5) + j[i][k]), p[1] + d[1] * L * i / n + d[0] * (an * (k / m - .5) + j[i][k])) for k in range(m + 1)] for i in range(n + 1)]
    Y = [[float(ctx.suelo(*e)) + h for e in f] for f in P]
    for i in range(n):
        if gasto and r.random() < gasto:
            continue
        for k in range(m):
            e = ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))
            t = r.uniform(.72, 1.05) if gasto else 1.0
            B.quad_uv(mat, [(P[a][c][0], Y[a][c], P[a][c][1]) for a, c in e][::-1], [(P[a][c][0], -P[a][c][1]) for a, c in e][::-1], (*(x * t for x in col[:3]), col[3]), modo)


def _firme(B, ctx):
    """Zanjas y remiendos de asfalto más nuevo, con su junta de betún, y la zona de carga pintada junto a la casa de la esquina."""
    r = b.azar('firme')
    bet = (.030, .030, .032, .55)
    for p, q, an, t in (((-84.0, -4.0), (-70.6, 3.2), .62, .62), ((-86.4, 5.6), (-80.4, 4.8), 1.9, .72), ((-70.6, -9.0), (-70.2, -33.0), .60, .58), ((-83.6, -30.0), (-83.2, -58.0), .62, .66), ((-73.0, 4.4), (-70.0, 6.0), 1.6, .60),
                        ((-78.4, -2.6), (-74.8, -3.4), 2.1, .70), ((-88.6, -2.0), (-88.4, 3.6), 1.4, .64)):
        _cinta(B, ctx, 'mp_asfalto_parche', p, q, an, (t, t, t * 1.02, 1), .006, 1.0, 'vc', .03, r)
        d = ((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q))
        for s in (-1, 1):
            o = (-d[1] * an / 2 * s, d[0] * an / 2 * s)
            _cinta(B, ctx, 'flat', (p[0] + o[0], p[1] + o[1]), (q[0] + o[0], q[1] + o[1]), .06, bet, .0085, 1.0, 'vc', .012, r, .06)
    am = K.liso('#b98f22', .75)
    x0, x1, z0, z1 = -67.9, -64.2, -30.6, -18.6
    for p, q in (((x0, z0), (x0, z1)), ((x0, z0), (x1, z0)), ((x0, z1), (x1, z1))):
        _cinta(B, ctx, 'flat', p, q, .11, am, .0075, .5, 'vc', .004, r, .16)
    z = z0 + .4
    while z < z1 + 2.6:                                                             # rayas en diagonal, recortadas al recuadro
        a, e = (x0, z), (x1, z - (x1 - x0) * .8)
        if a[1] > z1:
            a = (x0 + (a[1] - z1) / .8, z1)
        if e[1] < z0:
            e = (x0 + (z - z0) / .8, z0)
        if a[0] < e[0] - .3:
            _cinta(B, ctx, 'flat', a, e, .10, am, .0075, .45, 'vc', .004, r, .22)
        z += 1.35


def senal(O, x, z, g, n, a):
    """Poste con una placa del atlas; g: hacia dónde mira."""
    B, y = O.B, O.suelo(x, z)
    f = Frame((x, y, z), (math.cos(g), 0, -math.sin(g)), (0, 1, 0), (math.sin(g), 0, math.cos(g)))
    h = a * SUPER.medida(n)[1] / SUPER.medida(n)[0]
    K.cil(B, f, 0, -.1, 0, .030, 2.25 + h, K.liso('#8f9598', .42), 8)
    genero(B, n, f, -a / 2, a / 2, 2.05, 2.05 + h, .045, .85, .4)
    flat(B, f, -a / 2, a / 2, 2.05, 2.05 + h, .030, .044, K.liso('#8f9598', .5), 'klrtb')
    B.collider_obox([x, y, z], [.09, 2.2, .09], 0, 'metal')


def doble(O, x, z, g, alto=8.2):
    """Farola de aparcamiento: columna cónica, dos brazos rectos y base de hormigón."""
    B, ctx, y = O.B, O.ctx, O.suelo(x, z)
    f = Frame((x, y, z), (math.cos(g), 0, -math.sin(g)), (0, 1, 0), (math.sin(g), 0, math.cos(g)))
    c = P.chapa('#7f8688')
    K.cil(B, f, 0, -.15, 0, .27, .52, (1.05, 1.02, .96, 1), 12, 'v', 'mp_hormigon', .24)
    K.cil(B, f, 0, .37, 0, .085, alto - .37, c[1], 10, 'v', c[0], .05)
    K.tubo(B, f, [(0, alto - .05, -1.45), (0, alto + .10, 0), (0, alto - .05, 1.45)], .032, c[1], 6, c[0])
    for s in (-1, 1):
        w0, w1 = sorted((s * 1.15, s * 1.85))
        K.caja(B, f, -.15, .15, alto - .10, alto, w0, w1, c[1], 'frltk', c[0])
        if ctx.noche:
            B.box_frame('emit', f, -.12, .12, alto - .105, alto - .10, w0 + .06, w1 - .06, (1.0, .95, .86, .9), 'nb', 'b')
            F.farola(ctx, 'led', f.p(0, alto - .14, s * 1.5), (f.W[0] * s, f.W[2] * s))
    B.collider_obox([x, y, z], [.50, .37, .50], 0, 'concrete')
    B.collider_obox([x, y + .37, z], [.18, 2.6, .18], 0, 'metal')


def _viviendas():
    """La parte de dos plantas de la esquina de Espenyals: oficinas y pisos encima del almacén."""
    from . import pz_viste as V

    def f(B, ctx):
        O = V.obra(B, ctx)
        c = V.cuerpo(O, '6820101CF2462S_part2')
        V.fachada(O, c, cornisa=1, imposta='#c9ccca', recerco='#c9ccca', reja='#3a4046', bajantes=1, bajante_col='#a9adab', cable=True, aires=.25, manchas=1.3, toldos=.15, tendederos=.12, clave='esquina', antenas=2)
    return f


def construir(B, ctx):
    """Lo que cuelga del edificio lo llama pz_edif_super; aquí, la explanada."""
    if ctx.solo_desgaste:
        return
    from types import SimpleNamespace as NS
    O = NS(B=B, ctx=ctx, suelo=lambda x, z: float(ctx.suelo(x, z)))
    t = B.tri_count
    explanada(O)
    print(f'[pz_v_super] explanada: {B.tri_count - t} triángulos')
    t = B.tri_count
    _viviendas()(B, ctx)
    print(f'[pz_v_super] casa de la esquina: {B.tri_count - t} triángulos')
