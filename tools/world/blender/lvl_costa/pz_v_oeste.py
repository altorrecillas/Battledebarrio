"""Edificio del oeste, sus anejos y la hilera norte, vestidos: tiendas con su fondo de verdad detrás de la luna, la trasera, las azoteas y la pizzería.

Los huecos los abren pz_edif_oeste.py y pz_edif_hilera.py (tipo 'y': luna que no se cruza); aquí va lo que hay detrás del vidrio y lo que cuelga de las
paredes. Nada de esto choca, salvo lo que se dice: lo que está a menos de 2,2 m del suelo no sale más de 25 cm de la pared.
"""
import math

import fotometria as F
from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_paleta as P
from . import pz_v_super as S
from . import pz_viste as V
from .pz_edif_comun import cartel, marco_xz, quad

gen, tum, flat = S.genero, S.tumbado, S.flat
CROMO, NEGRO = K.liso('#aeb3b5', .28), (.014, .014, .015, .75)
MAD = (1.25, 1.0, .80, 1)


# ------------------------------------------------------------------------------------------------ tiendas
def cuarto(O, fr, h, hondo=2.3, pared='#d9d6cc', suelo=(1, .98, .94, 1), lumenes=1300, K_=3400, abre=.55, fondo=None, mat='mp_revoco', ancho=None):
    """Lo que se ve por una luna: suelo, techo, tres paredes y su luz. Devuelve el marco del cuarto (u = 0 en el centro, v = 0 en el suelo, w = 0 en la cara
    de dentro del muro y hacia fuera) y su ancho y alto."""
    B, ctx = O.B, O.ctx
    um, a = (h.u0 + h.u1) / 2, (h.u1 - h.u0) / 2 + abre
    a = ancho / 2 if ancho else a
    alto = h.v1 - h.v0 + .22
    f = fr.sub(um, h.v0, -.25)
    f.u0 = 0
    pared, cielo = K.enf(pared), K.enf('#e2e1da')
    q = lambda P_, T, m, c: B.quad_uv(m, [f.p(*p) for p in P_], T, c, 'lm')  # noqa: E731
    q([(-a, 0, 0), (a, 0, 0), (a, 0, -hondo), (-a, 0, -hondo)], [(0, 0), (2 * a, 0), (2 * a, hondo), (0, hondo)], 'mp_terrazo', suelo)
    q([(-a, alto, -hondo), (a, alto, -hondo), (a, alto, 0), (-a, alto, 0)], [(0, 0), (2 * a, 0), (2 * a, hondo), (0, hondo)], mat, cielo)
    q([(-a, 0, 0), (-a, 0, -hondo), (-a, alto, -hondo), (-a, alto, 0)], [(0, 0), (hondo, 0), (hondo, alto), (0, alto)], mat, pared)
    q([(a, 0, -hondo), (a, 0, 0), (a, alto, 0), (a, alto, -hondo)], [(0, 0), (hondo, 0), (hondo, alto), (0, alto)], mat, pared)
    q([(-a, 0, -hondo), (a, 0, -hondo), (a, alto, -hondo), (-a, alto, -hondo)], [(0, 0), (2 * a, 0), (2 * a, alto), (0, alto)], mat, pared)
    if fondo:
        W_, H_ = S.SUPER.medida(fondo)
        L = 2 * a
        t = min(alto, L * H_ / W_)
        gen(B, fondo, f, -a, a, 0, t, -hondo + .02, .92, .6, (0, 0, 1, 1), trozo=.7)
    n = max(1, int(round(2 * a / 2.0)))
    for i in range(n):
        u = -a + 2 * a * (i + .5) / n
        flat(B, f, u - .30, u + .30, alto - .06, alto, -hondo * .5 - .09, -hondo * .5 + .09, K.liso('#d9d9d4', .4), 'frlk')
        if ctx.noche and lumenes:
            B.box_frame('emit', f, u - .28, u + .28, alto - .064, alto - .06, -hondo * .5 - .07, -hondo * .5 + .07, (1.0, .90, .74, .35), 'nb', 'b')
            F.interior(ctx, f.p(u, alto - .14, -hondo * .5), 'local', lumenes, K_)
    return f, a, alto


def hoja(B, fr, h, i=0, tirador=True):
    """La puerta de la luna: marco más grueso, tirador vertical y zócalo de aluminio."""
    m = max(1, int((h.u1 - h.u0) / 1.7 + .5))
    a, e = h.u0 + .03 + (h.u1 - h.u0 - .06) * i / m, h.u0 + .03 + (h.u1 - h.u0 - .06) * (i + 1) / m
    e = min(e, a + 1.05)
    c = K.liso('#8f9598', .35)
    for u0, u1, v0, v1 in ((a, a + .07, h.v0 + .05, h.v1 - .30), (e - .07, e, h.v0 + .05, h.v1 - .30), (a, e, h.v1 - .37, h.v1 - .30), (a, e, h.v0 + .05, h.v0 + .22)):
        flat(B, fr, u0, u1, v0, v1, -.145, -.085, c, 'frltb')
    if tirador:
        K.tubo(B, fr, [(e - .12, h.v0 + .85, -.05), (e - .12, h.v0 + 1.35, -.05)], .013, CROMO, 6)
    gen(B, 'horari', fr, a + .14, a + .36, h.v0 + 1.35, h.v0 + 1.35 + .293, -.108, .9, .3)
    K.rotulo(B, 'obert_led' if i == 0 else 'orari', fr, (a + e) / 2, h.v1 - .52, -.10, .40, None, luz=.5 if i == 0 else 0.0, dorso=False)


def sillon(B, f, u, w, giro=0.0, col='#26282b'):
    """Butaca de peluquería."""
    c, s = math.cos(giro), math.sin(giro)
    g = f.sub(u, 0, w)
    g = Frame(g.O, tuple(g.U[k] * c + g.W[k] * s for k in range(3)), g.V, tuple(-g.U[k] * s + g.W[k] * c for k in range(3)))
    k = K.liso(col, .45)
    K.cil(B, g, 0, 0, 0, .26, .03, CROMO, 12)
    K.cil(B, g, 0, .03, 0, .035, .42, CROMO, 8)
    K.bloque(B, 'flat', g, -.27, .27, .45, .56, -.26, .26, .03, k, 'u', 2)
    K.bloque(B, 'flat', g, -.25, .25, .60, 1.02, -.30, -.21, .03, k, 'u', 2)
    for x in (-.31, .31):
        K.bloque(B, 'flat', g, x - .03, x + .03, .68, .73, -.22, .18, .012, k, 'w', 1)
        K.tubo(B, g, [(x, .50, -.05), (x, .70, -.05)], .012, CROMO, 5)


def bici(B, g, col='#a8352b'):
    """Bicicleta de paseo; el origen, en el suelo entre las dos ruedas y u a lo largo."""
    c, n, R = K.liso(col, .3), K.liso('#17181a', .8), .33
    for x in (-.52, .52):
        K.tubo(B, g, [(x + R * math.cos(a), R + R * math.sin(a), 0) for a in [2 * math.pi * i / 16 for i in range(17)]], .018, n, 4)
        for i in range(6):
            a = math.pi * i / 6
            K.tubo(B, g, [(x - R * math.cos(a), R - R * math.sin(a), 0), (x + R * math.cos(a), R + R * math.sin(a), 0)], .0022, CROMO, 3)
        K.cil(B, g, x, R, -.03, .022, .06, CROMO, 6, 'w', tapas=(True, True))
    for p, q in (((-.52, R), (-.16, .74)), ((-.52, R), (-.06, .30)), ((-.06, .30), (-.19, .84)), ((-.06, .30), (.36, .72)), ((-.15, .72), (.34, .78))):
        K.tubo(B, g, [(*p, 0), (*q, 0)], .015, c, 5)
    K.tubo(B, g, [(.52, R, 0), (.38, .72, 0), (.33, .92, 0), (.38, .97, 0)], .013, c, 5)
    K.tubo(B, g, [(.26, .99, -.24), (.38, .97, -.10), (.38, .97, .10), (.26, .99, .24)], .011, CROMO, 5)
    K.bloque(B, 'flat', g, -.32, -.06, .84, .89, -.07, .07, .015, n, 'u', 2)
    K.cil(B, g, -.06, .30, -.02, .09, .012, CROMO, 10, 'w', tapas=(True, True))


def estante(B, f, a, w, V_, tipos, r, d=.32, k=.85):
    for j, v in enumerate(V_):
        S.balda(B, f.sub(0, 0, w), -a, a, v, d, r, tipos[j % len(tipos)], .30, k)


def mostra(B, g, u0, u1, w0, w1, alto=1.02, mat='mp_madera', col=MAD, tapa='#d9d6cc'):
    K.caja(B, g, u0, u1, 0, alto, w0, w1, col, 'frlk', mat, trozo=1.3)
    flat(B, g, u0 - .03, u1 + .03, alto, alto + .04, w0 - .03, w1 + .03, K.liso(tapa, .3), 'frlktb', 1.3)


def t_peluqueria(O, fr, h):
    B = O.B
    f, a, alto = cuarto(O, fr, h, 2.4, '#d3dcda', lumenes=1500, K_=3800, fondo='b_perruqueria', abre=.30)
    for u in (-a * .55, a * .30):
        sillon(B, f, u, -1.45, .35 if u < 0 else -.5)
    mostra(B, f, a - .62, a - .06, -1.0, -.25, .98, 'mp_chapa', P.chapa('#d9dedb')[1])
    r = b.azar('pelu')
    g = Frame(f.p(-a, 0, -2.0), tuple(-x for x in f.W), f.V, f.U)
    g = Frame(f.p(-a, 0, -.2), tuple(-x for x in f.W), f.V, f.U)
    S.balda(B, g, .1, 1.5, 1.25, .16, r, 'sprais', .26)
    S.balda(B, g, .1, 1.5, 1.62, .16, r, 'neteja', .26)
    hoja(B, fr, h, 0)


def t_fruiteria(O, fr, h):
    B = O.B
    f, a, alto = cuarto(O, fr, h, 2.2, '#d6d3b8', lumenes=800, K_=3000, fondo='b_fruiteria')
    r = b.azar('fruiteria')
    n = max(2, int(2 * a / .62))
    for i in range(n):                                                            # caballete de cajas contra el vidrio
        u0, u1 = -a + 2 * a * i / n + .02, -a + 2 * a * (i + 1) / n - .02
        for j, (v0, v1, w0, w1) in enumerate(((.42, .58, -.62, -.18), (.66, .82, -1.08, -.64))):
            tum(B, 'f_' + S.FRUITA[r.randrange(8)], f, u0, u1, w0, w1, v0 + .10, v1 + .10, .9)
            K.caja(B, f, u0, u1, v0 - .04, v0 + .13, w1, w1 + .02, MAD, 'ft', 'mp_madera', trozo=9)
            K.genero(B, 'preus', f, (u0 + u1) / 2, v0 + .19, w1 + .01, .16, .08, tinte=(.9, .9, .9), parte=(i % 4 / 4, j / 2, (i % 4 + 1) / 4, (j + 1) / 2))
    K.caja(B, f, -a, a, 0, .38, -1.05, -.20, tuple(q * .7 for q in MAD[:3]) + (1,), 'f', 'mp_madera', trozo=1.3)


def t_bicis(O, fr, h):
    B = O.B
    f, a, alto = cuarto(O, fr, h, 2.3, '#c9c0a8', lumenes=1400, K_=3600, fondo='b_bicis')
    for u, w, col, g in ((-a * .42, -.62, '#2f6f8f', .16), (a * .40, -1.25, '#a8352b', -.22)):
        c, s = math.cos(g), math.sin(g)
        q = f.p(u, 0, w)
        bici(B, Frame(q, tuple(f.U[k] * c + f.W[k] * s for k in range(3)), f.V, tuple(-f.U[k] * s + f.W[k] * c for k in range(3))), col)
    for k in range(5):
        K.cil(B, f, a - .32, .02 + .055 * k, -.55, .30, .045, K.liso('#1a1b1d' if k % 2 else '#232427', .85), 14, 'v')
    hoja(B, fr, h, 1)


def t_finques(O, fr, h):
    B = O.B
    f, a, alto = cuarto(O, fr, h, 2.2, '#d9d4c6', lumenes=1300, K_=4000)
    H = h.v1 - h.v0
    for i in range(2):                                                             # paneles de anuncios colgados delante del vidrio
        u0 = -(h.u1 - h.u0) / 2 + .10 + i * ((h.u1 - h.u0) / 2)
        u1 = u0 + (h.u1 - h.u0) / 2 - .18
        t = (u1 - u0) * .62
        gen(B, 'b_finques', f, u0, u1, H * .36, H * .36 + t, -.12, .95, .4, trozo=.6)
        for u in (u0 + .05, u1 - .05):
            K.tubo(B, f, [(u, H * .36 + t, -.12), (u, alto, -.12)], .003, CROMO, 3)
    mostra(B, f, -a * .5, a * .35, -1.7, -1.0, .74, 'mp_madera', MAD)
    flat(B, f, -.12, .34, .86, 1.16, -1.45, -1.42, K.liso('#1c1e21', .4), 'frlktb')
    K.silla(B, Frame(f.p(-a * .1, 0, -.72), f.U, f.V, tuple(-x for x in f.W)), '#3a4a5a', basta=True) if a > .9 else None


def t_forn(O, fr, h, anejo=True):
    """Panadería: mostrador de vidrio con cocas y estantes de panes inclinados."""
    B, ctx = O.B, O.ctx
    f, a, alto = cuarto(O, fr, h, 2.4, '#e0cfa9', lumenes=1500, K_=2900)
    r = b.azar('forn')
    pan = lambda u0, u1, w0, w1, v0, v1, k: tum(B, 'f_patates', f, u0, u1, w0, w1, v0, v1, k, .6, (.05, .06, .95, .94))  # noqa: E731
    for j, v in enumerate((.95, 1.35, 1.75)):
        K.caja(B, f, -a + .1, a - .1, v - .05, v - .02, -2.36, -1.95, MAD, 'ftb', 'mp_madera', trozo=1.3)
        n = max(3, int(2 * a / .55))
        for i in range(n):
            u0, u1 = -a + .12 + (2 * a - .24) * i / n, -a + .12 + (2 * a - .24) * (i + 1) / n
            pan(u0 + .02, u1 - .02, -2.34, -1.97, v + .02, v + .17, r.uniform(1.05, 1.35))
            K.caja(B, f, u0, u1, v - .02, v + .05, -1.97, -1.95, MAD, 'ft', 'mp_madera', trozo=9)
    mostra(B, f, -a + .5, a - .06, -1.35, -.80, .92, 'mp_madera', MAD)
    n = max(2, int((2 * a - .6) / .6))
    for i in range(n):
        u0, u1 = -a + .54 + (2 * a - .62) * i / n, -a + .54 + (2 * a - .62) * (i + 1) / n
        pan(u0, u1 - .03, -1.30, -.86, .99, 1.03, 1.3) if i % 2 else tum(B, 'f_tomaquets', f, u0, u1 - .03, -1.30, -.86, .99, 1.03, .75, .5, (.06, .08, .94, .92))
    K.vidrio(B, f, -a + .5, a - .06, .96, 1.32, -.80, .1)
    flat(B, f, -a + .5, a - .06, 1.32, 1.345, -1.35, -.79, CROMO, 'ftb', 1.4)
    gen(B, 'menu_forn', f, -a + .15, -a + .72, 1.72, 1.72 + .73, -2.36 + .5, .9, .6) if alto > 2.6 else None
    del ctx
    hoja(B, fr, h, 1 if h.u1 - h.u0 > 2.6 else 0)


def t_drogueria(O, fr, h):
    B = O.B
    f, a, alto = cuarto(O, fr, h, 2.2, '#d6d6cf', lumenes=1300, K_=4200)
    r = b.azar('droga')
    estante(B, f, a - .04, -2.18, (.12, .50, .88, 1.26, 1.64, 2.0), ('neteja', 'paper', 'sprais', 'neteja', 'sprais', 'paper'), r)
    estante(B, f, a - .35, -1.05, (.12, .48), ('neteja', 'paper'), r, .34)
    flat(B, f, -a + .35, a - .35, 0, .86, -1.07, -1.05, K.liso('#c3c6c3', .45), 'fk', 1.4)
    hoja(B, fr, h, 0)


def t_bar(O, fr, h, i=0):
    B, ctx = O.B, O.ctx
    f, a, alto = cuarto(O, fr, h, 2.4, '#bfa27c', (.80, .66, .56, 1), lumenes=1100, K_=2700)
    r = b.azar('barra', i)
    m, c = P.azulejo('#3f6f78')
    K.lamina(B, m, f, -a, a, .0, 1.25, -2.38, c, None, 'vc', 1.2)
    for v, t in ((1.32, 'vins'), (1.70, 'refrescos')):
        K.caja(B, f, -a + .2, a - .2, v - .04, v, -2.38, -2.12, MAD, 'ftb', 'mp_madera', trozo=1.3)
        n = max(1, int(round((2 * a - .4) / 1.0)))
        for k in range(n):
            u0 = -a + .2 + (2 * a - .4) * k / n
            gen(B, 'g_' + t, f, u0, u0 + (2 * a - .4) / n, v, v + .33, -2.20, .95, .4)
    mostra(B, f, -a + .35, a, -1.55, -1.05, 1.06, m, c, '#b9b4a8')
    for k in range(3):
        u = -a + .85 + .75 * k
        if u < a - .2:
            K.cil(B, f, u, .74, -.72, .16, .05, K.liso('#7a2f28', .5), 10)
            K.cil(B, f, u, 0, -.72, .02, .74, CROMO, 6)
            K.cil(B, f, u, 0, -.72, .18, .02, CROMO, 10)
    flat(B, f, a - .9, a - .3, 1.10, 1.46, -1.5, -1.15, CROMO, 'frltk')                       # cafetera
    if ctx.noche:
        P.ventana(B, f, -a + .25, 1.86, -a + 1.0, 2.24, -2.30, 'tele', .3, ('bar', i))
    for x in (-a + .55, a - .55):                                                            # lámparas colgadas sobre la barra
        K.tubo(B, f, [(x, alto, -1.3), (x, alto - .55, -1.3)], .004, NEGRO, 3)
        K.cil(B, f, x, alto - .72, -1.3, .13, .17, K.liso('#33403b', .5), 10, 'v', rt=.04, tapas=(False, True))
    hoja(B, fr, h, 0)


def t_peix(O, fr, h):
    B, ctx = O.B, O.ctx
    f, a, alto = cuarto(O, fr, h, 2.6, '#cfdcdd', lumenes=1500, K_=4300)
    g = f.sub(-a + .15, 0, -.70)
    m, c = P.azulejo('#c9d6d6')
    L = 2 * a - .3
    K.caja(B, g, 0, L, .1, .80, -.9, 0, c, 'flr', m, trozo=1.2)
    n = max(1, int(round(L / 1.25)))
    for i in range(n):
        tum(B, 'm_peix', g, L * i / n, L * (i + 1) / n - .02, -.85, -.04, .84, 1.02, .95, .35)
    m2, c2 = P.azulejo('#2f7f93')
    K.lamina(B, m2, f, -a, a, 0, 1.6, -2.58, c2, None, 'vc', 1.2)
    flat(B, g, 0, L, .80, .86, -.9, .02, CROMO, 'flrt', 1.3)
    del ctx
    hoja(B, fr, h, 0)


def t_portal(O, fr, h):
    """Portal de escalera: buzones, zócalo de terrazo, los primeros peldaños y la puerta de aluminio."""
    B = O.B
    f, a, alto = cuarto(O, fr, h, 3.4, '#d6c8a6', (.92, .80, .70, 1), lumenes=900, K_=2800, ancho=1.66)
    for i in range(6):
        K.caja(B, f, -a, a, .17 * i, .17 * (i + 1), -3.4, -1.75 - .28 * i, (.95, .90, .84, 1), 'ft', 'mp_terrazo', trozo=1.2)
    g = Frame(f.p(a, 0, -1.55), f.W, f.V, tuple(-x for x in f.U))
    for i in range(3):
        for j in range(3):
            flat(B, g, .06 + .36 * i, .40 + .36 * i, 1.05 + .27 * j, 1.30 + .27 * j, 0, .10, K.liso('#6f4a2f', .5), 'frltb')
            flat(B, g, .11 + .36 * i, .35 + .36 * i, 1.24 + .27 * j, 1.26 + .27 * j, .10, .102, NEGRO, 'f')
    K.tubo(B, f, [(-a + .08, .95, -1.6), (-a + .08, 1.95, -3.3)], .02, K.liso('#5b3a26', .5), 6)
    e = h.u1 - .03
    c = K.liso('#5b3a26', .45)
    for v in (.62, 1.28):
        flat(B, fr, h.u0 + .05, e, h.v0 + v, h.v0 + v + .06, -.15, -.08, c, 'ftbk')
    K.tubo(B, fr, [(e - .14, h.v0 + .80, -.05), (e - .14, h.v0 + 1.22, -.05)], .013, CROMO, 6)
    K.rotulo(B, 'interfon', fr, h.u0 - .28, h.v0 + 1.40, .012, dorso=False, luz=.4 if O.ctx.noche else 0.0)


def hueco(O, c, p):
    o = V.pano(O, c, p)
    return o, min(o.H, key=lambda h: abs((h.u0 + h.u1) / 2 - o.u))


def toldo(O, o, h, colores, salida=1.15, clave=0):
    V.toldo(O.B, o.fr, h.u0 - .18, h.u1 + .18, h.v1 + .16, clave, colores, salida, .012 if O.ctx.noche else 0.0, .20)


def rotulo(O, o, h, n, luz=.55):
    cartel(O.B, o.fr, n, (h.u0 + h.u1) / 2, h.v1 + .56, min(3.2, h.u1 - h.u0 + .3), luz if O.ctx.noche else 0.0)


def luz_tienda(O, o, h, lumenes=900, K_=3000):
    """Dos focos de brazo sobre el rótulo, que bañan la fachada."""
    B, ctx, um = O.B, O.ctx, (h.u0 + h.u1) / 2
    for u in (um - .9, um + .9):
        v = h.v1 + .78
        K.tubo(B, o.fr, [(u, v, .02), (u, v + .14, .22), (u, v + .10, .48)], .010, K.liso('#2a2b2d', .45), 5)
        K.cil(B, o.fr, u, v + .02, .48, .075, .09, K.liso('#2a2b2d', .45), 10, 'v', rt=.03, tapas=(False, True))
        if ctx.noche:
            B.cylinder('emit', o.fr.p(u, v + .022, .48), .066, .004, 10, (1.0, .82, .56, .5), 'nb', (True, False), axis=o.fr.V)
    if ctx.noche:
        q = o.fr.p(um, h.v1 + .74, .50)
        F.foco(ctx, q, (-.35 * o.fr.W[0], -.94, -.35 * o.fr.W[2]), lumenes, K_, 130)


# ------------------------------------------------------------------------------------------------ hilera norte
ROJO, AZUL = ('#8a3a30', '#e2d8bf'), ('#3a5a7d', '#dfdacb')


def hilera(O):
    B, ctx = O.B, O.ctx
    c = V.cuerpo(O, '6721501CF2462S_part1')
    for p, fn, tol, foco, rot in (((43.4, -115.9), t_peluqueria, None, True, 'f_ones'), ((40.6, -117.25), t_fruiteria, ROJO, False, 'f_sindria'), ((35.5, -119.12), t_bicis, AZUL, True, 'f_roda'),
                                  ((33.86, -122.4), t_finques, AZUL, False, None), ((46.0, -114.5), t_portal, None, False, None)):
        o, h = hueco(O, c, p)
        fn(O, o.fr, h)
        if rot:
            rotulo(O, o, h, rot, .55 if foco else .25)
        if tol:
            toldo(O, o, h, tol, 1.2, p)
        if foco:
            luz_tienda(O, o, h)
    V.fachada(O, c, cornisa=0, bajantes=.55, cable=False, contador=True, aires=.18, manchas=1.3, recerco=False, reja='#2f3a36', toldos=0, tendederos=.15, clave='hilera', antenas=2)
    p = V.cuerpo(O, '6721501CF2462S_part1p')
    V.fachada(O, p, cornisa=0, bajantes=1.0, cable=False, contador=False, aires=0, manchas=.6, clave='forn', antenas=1)
    o = V.pano(O, p, (50.9, -111.56))
    V.toldo(B, o.fr, .35, o.W - .35, c.y + 2.66, 'forn', ROJO, 1.15, .012 if ctx.noche else 0.0, .22)
    # canalón bajo el alero y guirnalda de bombillas a lo largo de los locales
    for q in (c, p):
        for o in V.panos(O, q):
            if o.i in q.caras and o.W > 1.2 and o.tr:
                V.canalon(B, o.fr, .0, o.W, q.cima - .55, .855, '#8f8a7c')
    o = V.pano(O, p, (50.9, -111.56))
    m, col = P.tabla('verde_feria')
    for u in (.62, o.W - .62):                                                     # macetones a los lados de la puerta, pegados al muro
        g = o.suelo(u)
        if all(u + .2 < h.u0 or u - .2 > h.u1 for h in o.H if h.tipo == 'x'):
            K.caja(B, o.fr, u - .19, u + .19, g, g + .42, .03, .24, col, 'frlt', m, trozo=9)
            q = o.fr.p(u, g + .40, .14)
            ctx.prop('mp_planta_baja_flor', q[0], q[2], u, y=q[1], escala=.7)
    h = next(h for h in o.H if h.tipo == 'x')
    q = h.u1 + .20
    gen(B, 'menu_forn', o.fr, q, q + .48, h.v0 + 1.15, h.v0 + 1.15 + .61, .03, .9, .55)
    flat(B, o.fr, q - .03, q + .51, h.v0 + 1.12, h.v0 + 1.79, .0, .026, K.liso('#4a2c1c', .5), 'frltb')
    p2 = V.cuerpo(O, '6721501CF2462S_part2')
    o, h = hueco(O, p2, (62.0, -118.6))
    t_peix(O, o.fr, h)
    rotulo(O, o, h, 'f_salobre')
    toldo(O, o, h, AZUL, 1.1, 'salobre')
    V.fachada(O, p2, cornisa=1, bajantes=1, cable=True, aires=.4, manchas=1.2, reja='#2f3a36', clave='salobre', antenas=1)


def _cuadros(B, dn, y):
    """Marinas y botellas en la pared ciega del Forn de Sal (la que da a los locales)."""
    i = min(range(len(dn)), key=lambda k: math.dist(((dn[k][0] + dn[(k + 1) % len(dn)][0]) / 2, (dn[k][1] + dn[(k + 1) % len(dn)][1]) / 2), (48.8, -118.0)))
    a, e = dn[i], dn[(i + 1) % len(dn)]
    L = math.dist(a, e)
    f = marco_xz(a, (e[0] - a[0], e[1] - a[1]), y)
    for u, an, al, v, cielo_, mar in ((L * .22, .62, .46, 1.55, '#d9a765', '#2f6f86'), (L * .40, .42, .58, 1.50, '#9db9c4', '#24506b'), (L * .54, .74, .50, 1.56, '#c98a6a', '#3a5f73')):
        K.caja(B, f, u - an / 2 - .04, u + an / 2 + .04, v - .04, v + al + .04, 0, .03, (.60, .42, .30, 1), 'ftblr', 'mp_madera', trozo=9)
        flat(B, f, u - an / 2, u + an / 2, v, v + al, .030, .032, K.liso('#e8e2d2', .5), 'f')
        x0, x1, y0, y1 = u - an / 2 + .05, u + an / 2 - .05, v + .05, v + al - .05
        ym = y0 + (y1 - y0) * .42
        flat(B, f, x0, x1, ym, y1, .032, .034, K.liso(cielo_, .5), 'f')
        flat(B, f, x0, x1, y0, ym, .032, .034, K.liso(mar, .4), 'f')
        flat(B, f, x0, x1, y0, y0 + (ym - y0) * .30, .034, .035, K.liso('#d8c196', .5), 'f')
        B.poly('flat', [f.p(u - .06, ym - .01, .036), f.p(u + .05, ym - .01, .036), f.p(u + .01, ym + (y1 - ym) * .6, .036)], K.liso('#f2efe6', .5), 'vc')
    K.caja(B, f, L * .66, L * .92, 1.62, 1.66, 0, .20, MAD, 'ftblr', 'mp_madera', trozo=1.3)
    r = b.azar('botelles')
    u = L * .66 + .06
    while u < L * .92 - .05:
        c = K.liso(r.choice(('#3a5a34', '#5b3a1c', '#8a9a4a', '#c9b98a', '#7a2f1c')), .15)
        K.cil(B, f, u, 1.66, .10, .036, .19, c, 7, 'v')
        K.cil(B, f, u, 1.85, .10, .014, .09, c, 6, 'v')
        u += r.uniform(.10, .19)


def pizzeria(O, y, techo):
    """Forn de Sal por dentro: barra con sus cosas, horno de leña de bóveda, estantes, zócalo de azulejo, vigas y lámparas."""
    B, ctx = O.B, O.ctx
    c = V.cuerpo(O, '6721501CF2462S_part1p')
    r = b.azar('forn de sal')
    # vigas y lámparas
    cen, d = (54.0, -116.2), (.84, .55)
    for k in range(-3, 4):
        x, z = cen[0] - d[1] * 0 + d[0] * 1.45 * k, cen[1] + d[1] * 1.45 * k
        f = marco_xz((x, z), (-d[1], d[0]), y + techo)
        L0, L1 = S.corta(c.ring, (x, z), (-d[1], d[0]), .30)
        if L1 - L0 > 1:
            K.caja(B, f, L0, L1, -.17, .0, -.075, .075, (.78, .56, .42, 1), 'fkb', 'mp_madera', trozo=1.6)
    # zócalo de azulejo y repisa por las paredes de dentro
    n = len(c.ring)
    m, col = P.azulejo('#3f6f78')
    dn = b.desplaza(c.ring, -.26, True)
    for i in range(n):
        a, e = dn[i], dn[(i + 1) % n]                                              # así w mira hacia dentro
        L = math.dist(a, e)
        if L < .6:
            continue
        f = marco_xz(a, (e[0] - a[0], e[1] - a[1]), y)
        o = next((q for q in V.panos(O, c) if q.i == i), None)
        pu = lambda q: (q[0] - f.O[0]) * f.U[0] + (q[2] - f.O[2]) * f.U[2]  # noqa: E731, B023
        H = sorted(sorted((pu(o.fr.p(h.u0, 0, 0)), pu(o.fr.p(h.u1, 0, 0)))) for h in o.H if h.tipo == 'x') if o else []
        x = .0
        for h0, h1 in H + [(L, L)]:
            if h0 - x > .1:
                K.lamina(B, m, f, x + .01, h0 - .03, 0, .95, .035, col, None, 'vc', .9)
                K.caja(B, f, x, h0 - .02, .95, .985, 0, .07, (.95, .70, .50, 1), 'ftb', 'mp_madera', trozo=1.4)
            x = h1 + .03
    _cuadros(B, dn, y)
    for x, z, d_, e in ((53.6, -112.9, (.955, .296), .64), (57.7, -116.4, (.713, -.70), .66)):      # dos sillas por mesa, a lo largo de la pared
        for s_, gi in ((1, .15), (-1, -.35)):
            ctx.prop('mp_silla_terraza', x + d_[0] * e * s_, z + d_[1] * e * s_, math.atan2(-d_[0] * s_, -d_[1] * s_) + gi, y=y)
    # la barra
    g = marco_xz((52.7, -117.3), (.919, .393), y)
    if math.dist(g.p(0, 0, 1)[::2], (52.5, -113)) > math.dist(g.p(0, 0, -1)[::2], (52.5, -113)):
        g = marco_xz((52.7, -117.3), (-.919, -.393), y)
    for i in range(3):                                                             # vitrina de cocas
        u = -1.55 + .52 * i
        tum(B, ('f_tomaquets', 'f_patates', 'f_pebrots')[i], g, u, u + .48, -.16, .22, 1.17, 1.19, 1.0, .5, (.08, .08, .92, .92))
        flat(B, g, u - .01, u + .49, 1.135, 1.165, -.18, .24, CROMO, 'frlkt')
    K.vidrio(B, g, -1.58, .02, 1.14, 1.42, .27, .12)
    flat(B, g, -1.58, .02, 1.42, 1.44, -.10, .27, CROMO, 'frlktb')
    flat(B, g, .55, .92, 1.13, 1.40, -.16, .14, K.liso('#2a2c2f', .4), 'frlkt')                          # caja
    for k in range(3):                                                             # tirador de cerveza
        K.tubo(B, g, [(1.15 + .12 * k, 1.13, -.05), (1.15 + .12 * k, 1.50, -.05)], .022, CROMO, 7)
        K.tubo(B, g, [(1.15 + .12 * k, 1.44, -.05), (1.15 + .12 * k, 1.40, .07)], .010, CROMO, 5)
        flat(B, g, 1.13 + .12 * k, 1.17 + .12 * k, 1.50, 1.62, -.065, -.035, K.liso(('#a8352b', '#d9b53d', '#234a7d')[k], .4), 'frlkt')
    for x in (-1.1, 0, 1.1):
        q = g.p(x, 0, .05)
        K.tubo(B, g, [(x, techo, .05), (x, 2.12, .05)], .004, NEGRO, 3)
        K.cil(B, g, x, 1.94, .05, .17, .20, K.liso('#2f4a42', .45), 12, 'v', rt=.05, tapas=(False, True), dentro=True)
        if ctx.noche:
            B.cylinder('emit', g.p(x, 1.95, .05), .06, .07, 8, (1.0, .78, .46, .5), 'nb', (True, True))
            F.foco(ctx, g.p(x, 1.92, .05), (0, -1, 0), 330, 2700, 118)
        del q
    # horno de bóveda: arco de ladrillo, brasa al fondo y campana hasta el techo
    h = marco_xz((52.15, -121.55), (.81, .586), y)
    s = 1 if math.dist(h.p(0, 0, 1)[::2], cen) < math.dist(h.p(0, 0, -1)[::2], cen) else -1
    h = h if s > 0 else marco_xz((52.15, -121.55), (-.81, -.586), y)
    arco = [(.46 * math.cos(math.pi * i / 10), 1.02 + .44 * math.sin(math.pi * i / 10)) for i in range(11)]
    lad = (1.0, .82, .70, 1)
    for i in range(10):                                                            # rosca del arco
        (x0, v0), (x1, v1) = arco[i], arco[i + 1]
        e0, e1 = (x0 * 1.30, 1.02 + (v0 - 1.02) * 1.30), (x1 * 1.30, 1.02 + (v1 - 1.02) * 1.30)
        k = (.88 if i % 2 else 1.06)
        B.poly('mp_ladrillo', [h.p(*x0_, .76) for x0_ in ((x0, v0), e0, e1, (x1, v1))], tuple(q * k for q in lad[:3]) + (1,), 'vc')
        B.poly('mp_ladrillo', [h.p(x0, v0, .76), h.p(x1, v1, .76), h.p(x1, v1, .702), h.p(x0, v0, .702)], tuple(q * .5 for q in lad[:3]) + (1,), 'vc')
    B.poly('flat', [h.p(x, v, .703) for x, v in arco], (.02, .012, .009, .95), 'vc')
    if ctx.noche:
        for x, w, t, br in ((-.22, .16, .10, .006), (-.12, .15, .17, .010), (-.02, .17, .23, .013), (.09, .15, .18, .010), (.19, .14, .12, .008), (.28, .10, .07, .005)):          # llamas y brasa
            B.poly('emit', [h.p(x - w / 2, 1.04, .706), h.p(x + w / 2, 1.04, .706), h.p(x + w * .12, 1.04 + t, .706)], (1.0, .30, .035, br), 'nb')
        B.quad_uv('emit', [h.p(-.38, 1.02, .705), h.p(.38, 1.02, .705), h.p(.32, 1.06, .705), h.p(-.32, 1.06, .705)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1.0, .13, .012, .010), 'nb')
        F.foco(ctx, h.p(0, 1.18, .80), h.W, 420, 1900, 130)
    K.caja(B, h, -.62, .62, .94, 1.01, .70, 1.02, (.72, .70, .66, 1), 'frltb', 'mp_hormigon', trozo=9)
    for v0, v1, a0, a1, w0, w1 in ((1.9, 2.35, .92, .60, .72, .42), (2.35, techo, .60, .60, .42, .42)):
        B.quad_uv('mp_ladrillo', [h.p(-a0, v0, w0), h.p(a0, v0, w0), h.p(a1, v1, w1), h.p(-a1, v1, w1)], [(-a0, v0), (a0, v0), (a1, v1), (-a1, v1)], lad, 'vc')
        for q in (-1, 1):
            P_ = [h.p(q * a0, v0, w0), h.p(q * a0, v0, -.70), h.p(q * a1, v1, -.70), h.p(q * a1, v1, w1)]
            B.quad_uv('mp_ladrillo', P_ if q > 0 else P_[::-1], [(w0, v0), (-.7, v0), (-.7, v1), (w1, v1)][::1 if q > 0 else -1], lad, 'vc')
    for x in (-.80, .80):                                                          # palas apoyadas
        K.tubo(B, h, [(x, .02, .95), (x * .98, 2.0, .74)], .014, K.liso('#a07a4a', .7), 5)
    for i in range(16):                                                            # leña debajo
        K.cil(B, h, -.55 + .156 * (i % 8), .10 + .15 * (i // 8), .70, .066, .06, K.liso(r.choice(('#7a5a3a', '#8a6a48', '#5f452c')), .9), 7, 'w')
    # estantería: botes, botellas y vasos
    e = marco_xz((57.55, -118.25), (.811, .585), y)
    if math.dist(e.p(0, 0, 1)[::2], cen) > math.dist(e.p(0, 0, -1)[::2], cen):
        e = marco_xz((57.55, -118.25), (-.811, -.585), y)
    w = max(.36, .02) + .012
    for v, t in ((.22, 'conserves'), (.62, 'olis'), (1.02, 'vins'), (1.44, 'vins')):
        gen(B, 'g_' + t, e, -1.22, -.02, v, v + .36, w, .95, .5)
        gen(B, 'g_' + ('refrescos' if v > .9 else 'pasta'), e, .02, 1.22, v, v + .36, w, .95, .5)
        K.caja(B, e, -1.3, 1.3, v - .035, v, w, w + .05, (1.3, 1.0, .8, 1), 'ftb', 'mp_madera', trozo=1.4)
    for u in (-1.3, -.02, 1.26):
        K.caja(B, e, u, u + .04, 0, 1.98, w, w + .05, (1.3, 1.0, .8, 1), 'flr', 'mp_madera', trozo=9)
    gen(B, 'menu_forn', e, -.45, .45, 2.05, techo - .10, w, .95, .55, (0, .18, 1, 1))
    # lo que hay en las mesas
    for x, z in ((53.6, -112.9), (48.9, -116.6), (57.7, -116.4)):
        f = marco_xz((x, z), (1, 0), y + .752)
        K.cil(B, f, .05, 0, -.05, .15, .012, K.liso('#e9e4d6', .3), 14)
        K.cil(B, f, .05, .012, -.05, .125, .008, K.liso('#c98a3c', .7), 12)
        for q in range(4):
            K.cil(B, f, .05 + .06 * math.cos(q * 1.6), .02, -.05 + .06 * math.sin(q * 1.6), .025, .004, K.liso('#9c2c20', .5), 7)
        for u, v in ((-.18, .14), (.26, -.2)):
            K.cil(B, f, u, 0, v, .032, .11, (.75, .85, .86, .10), 8, rt=.036)
        flat(B, f, -.26, -.16, 0, .012, -.26, -.06, K.liso('#d9d3c0', .8), 'frlkt')


# ------------------------------------------------------------------------------------------------ edificio del oeste
def anejos(O):
    c = V.cuerpo(O, '6720203CF2462S_part4')
    o, h = _por_u(O, c, 2.3)
    t_forn(O, o.fr, h)
    rotulo(O, o, h, 'f_forn')
    luz_tienda(O, o, h)
    o, h = _por_u(O, c, 6.0)
    t_drogueria(O, o.fr, h)
    toldo(O, o, h, ROJO, 1.2, 'drogueria')
    V.fachada(O, c, cornisa=1, bajantes=1, cable=True, aires=.5, reja='#2f3a36', manchas=1.2, clave='anejo4', antenas=1)
    c = V.cuerpo(O, '6720203CF2462S_part5')
    for k, u in enumerate((2.4, 6.1)):
        o, h = _por_u(O, c, u)
        t_bar(O, o.fr, h, k)
    V.toldo(O.B, o.fr, .6, o.W - .6, c.cima - .08 if c.cima - h.v1 < .3 else h.v1 + .14, 'bar5', ('#4b6a5e', '#e2d8bf'), 1.05, .012 if O.ctx.noche else 0.0, .2)
    V.fachada(O, c, cornisa=1, bajantes=1, cable=False, aires=.4, reja='#5b3a30', manchas=1.0, clave='anejo5', antenas=1)
    for q, k in (('part1', dict(cornisa=1, recerco='#d9c8a6', reja='#2f3a36', aires=.35, macetas=.4, antenas=2, canalon='#8f8a7c')), ('part2', dict(cornisa=1, reja='#2a2a2c', aires=.5, tendederos=.3, antenas=1)), ('part6', dict(cornisa=0, contador=False))):
        V.fachada(O, V.cuerpo(O, '6720203CF2462S_' + q), manchas=1.2, clave=q, **k)


def _por_u(O, c, u):
    i = O.arista(c, 's')
    o = next(q for q in V.panos(O, c) if q.i == i)
    return o, min(o.H, key=lambda h: abs((h.u0 + h.u1) / 2 - u))


def ventana_puesta(B, fr, u0, u1, v0, v1, que, luz, clave, reja=False, bajada=0.0):
    """Ventana de oficina sobre un muro liso: cerco de aluminio, dos hojas, alféizar y cajón de persiana."""
    c, m = K.liso('#8f9598', .35), (u0 + u1) / 2
    P.ventana(B, fr, u0 + .05, v0 + .05, u1 - .05, v1 - .05, .030, que, luz, clave, hojas=[(u0 + .05, m - .02), (m + .02, u1 - .05)])
    for a, e, x, y in ((u0, u1, v0, v0 + .05), (u0, u1, v1 - .05, v1), (u0, u0 + .05, v0, v1), (u1 - .05, u1, v0, v1), (m - .025, m + .025, v0, v1)):
        flat(B, fr, a, e, x, y, 0, .065, c, 'frltb')
    K.caja(B, fr, u0 - .08, u1 + .08, v0 - .07, v0, 0, .11, (1.5, 1.45, 1.38, 1), 'frltb', 'mp_hormigon', trozo=9)
    flat(B, fr, u0 - .02, u1 + .02, v1, v1 + .18, 0, .10, K.liso('#c9c6bc', .45), 'frltb')
    if bajada:
        quad(B, 'louver', fr, u0 + .02, v1 - (v1 - v0) * bajada, u1 - .02, v1, .070, b.hexa('#d9d6cc', (.62, .62, .62)))
    if reja:
        V.reja(B, fr, V.NS(u0=u0, u1=u1, v0=v0, v1=v1), '#3a3d40', .12, .13)
    K.calca(B, 'xorro_ampit', fr, m, v0 - .40, .004, (u1 - u0) * 1.15, .62, .8)


def fondo_sur(O, E):
    """La otra cara de atrás, la que mira a la tapia del sur."""
    P_ = [E.EO.S1] + E.EO.FONDO[::-1] + [E.EO.N1]
    p, q = P_[3], P_[4]
    fr, W = b.marco(p, q)
    trasera(O, fr, W, E.Y0, E.Y1, E.Y2, E.EO.Y_PETO, [(.2, W - .2)], (W / 2,), 'sur')


def trasera(O, FB, WB, Y0, Y1, Y2, peto, libres, cortes, clave='trasera'):
    """El muro del fondo del edificio del oeste, que da al patio de las salidas: pilastras en las juntas, bajantes, cuadros, tubos, extractores, luces y puertas
    de servicio. libres: tramos (u0, u1) sin escalera ni puertas; cortes: dónde se parte el muro."""
    B, ctx, fr = O.B, O.ctx, FB
    g = lambda u, w=.35: O.suelo(*[fr.p(u, 0, w)[k] for k in (0, 2)])  # noqa: E731
    r = b.azar(clave)
    en = lambda u, m=.3: any(a + m <= u <= e - m for a, e in libres)  # noqa: E731
    pil = K.enf('#c9bda8', .95)
    for u in cortes:
        v0 = g(u) - .3 if en(u, .0) else Y1 + 2.6
        K.caja(B, fr, u - .16, u + .16, v0, peto - .02, 0, .055, pil, 'frl', 'mp_enfoscado', trozo=1.6)
    for a, e in ((0, WB),):                                                        # cornisa y faja de forjado
        V.moldura(B, fr, a, e, peto - .02, [(-.24, 0), (-.24, .07), (-.10, .09), (-.04, .13), (.05, .13), (.05, 0)], K.enf('#cfc3ae'), k0=0, k1=0)
    for a, e in libres:
        V.moldura(B, fr, a, e, Y1 - .02, V.IMPOSTA, pil)
        # canaleta con sus bajadas, tubos y cable
        V.cable(B, fr, [(a + .05, Y1 - .55, .03), (e - .05, Y1 - .50, .03)], .015)
        V.cable(B, fr, [(a + .05, Y1 - .66, .03), (e - .05, Y1 - .68, .03)], .010)
    n = 0
    for a, e in libres:
        u = a + .55
        while u < e - .5:
            t, s = ('bajante', 'puerta', 'aire', 'contador', 'foco', 'persiana', 'rejilla', 'foco', 'aire')[n % 9], g(u)
            n += 1
            an = dict(bajante=.7, puerta=1.5, aire=1.5, contador=1.3, foco=.8, persiana=3.1, rejilla=1.1)[t]
            if u + an > e - .1:
                u += .4
                if an < 1.2 or e - u < 1.0:
                    break
                continue
            if t == 'bajante':
                V.bajante(B, fr, u + .2, s, peto - .25, '#b9b2a2', clave=n)
            elif t == 'puerta':
                f = fr.sub(u, s, .012)
                m, c = P.chapa(r.choice(('#5f7268', '#7d8286', '#6e4a3a')))
                for x0, x1, v0, v1 in ((0, .07, 0, 2.17), (1.03, 1.10, 0, 2.17), (.07, 1.03, 2.10, 2.17)):
                    K.caja(B, f, x0, x1, v0, v1, -.01, .06, tuple(q * .8 for q in c[:3]) + (1,), 'frltb', m, trozo=9)
                K.caja(B, f, .07, 1.03, .03, 2.10, 0, .022, c, 'f', m, trozo=9)
                for k in range(7):
                    flat(B, f, .25, .85, .28 + .055 * k, .31 + .055 * k, .022, .034, K.liso('#4f5a55', .5), 'ftb')
                flat(B, f, .90, .94, 1.0, 1.14, .022, .06, CROMO, 'frltb')
                V.aplique(O, fr, u + .55, s + 2.42, 0, 620, 2900)
                K.calca(B, 'esquitx', fr, u + .55, s + .15, .004, 1.6, .28, .9)
            elif t == 'aire':
                V.aire(O, fr, u + .6, s + 2.55 + r.uniform(0, .3), n)
            elif t == 'contador':
                V.contadores(B, fr, u, s + .75, 2, n, 1.4)
            elif t == 'foco':
                flat(B, fr, u - .1, u + .1, s + 3.0, s + 3.1, 0, .20, K.liso('#33363a', .5), 'frltb')
                if ctx.noche:
                    B.box_frame('emit', fr, u - .08, u + .08, s + 2.995, s + 3.0, .04, .18, (1.0, .74, .42, .6), 'nb', 'b')
                    F.foco(ctx, fr.p(u, s + 2.96, .20), (fr.W[0] * .5, -.86, fr.W[2] * .5), 1500, 2600, 128)
            elif t == 'persiana':
                f = fr.sub(u, s, 0)
                c = b.hexa(r.choice(('#8d9193', '#7f8f86')), (.60, .60, .60))
                for x0, x1, v0, v1 in ((-.10, 0, 0, 2.5), (2.6, 2.7, 0, 2.5), (-.10, 2.7, 2.5, 2.78)):
                    K.caja(B, f, x0, x1, v0, v1, 0, .11, K.pint('#8d9193'), 'frltb', 'mp_metal_pintado', trozo=9)
                quad(B, 'shutter_metal', f, 0, 0, 2.6, 2.5, .045, c, 'lm')
                K.calca(B, ('pintada_a', 'pintada_b')[n % 2], f, 1.3, 1.15, .056, 2.1, .95, .85)
            elif t == 'rejilla':
                for k in range(2):
                    v = s + 2.3 + .75 * k
                    flat(B, fr, u, u + .55, v, v + .40, 0, .035, K.liso('#6d6f70', .5), 'frltb')
                    for q in range(5):
                        flat(B, fr, u + .04, u + .51, v + .04 + .07 * q, v + .075 + .07 * q, .035, .05, K.liso('#3f4142', .6), 'ftb')
                K.calca(B, 'aire_negre', fr, u + .28, s + 3.7, .004, .9, 1.0, .8)
            u += an + r.uniform(.25, .9)
    if clave == 'trasera':                                                         # oficinas a los lados de la escalera de hierro y ventanucos de la caja
        for k, u in enumerate((21.05, 22.85, 25.3)):
            ventana_puesta(B, fr, u, u + 1.35, Y1 + .95, Y1 + 2.05, ('oficina', 'libros', 'oficina')[k], (.13, .10, .02)[k], (clave, k), bajada=(0, .35, .7)[k])
        for k, u in enumerate((13.2, 15.6)):
            ventana_puesta(B, fr, u, u + .80, Y1 + 1.35, Y1 + 2.05, 'escalera', .10, (clave, 'c', k), reja=True)
        ventana_puesta(B, fr, 6.4, 7.4, Y1 - 1.55, Y1 - .75, 'bano', .08, (clave, 'b'), reja=True)
        V.bajante(B, fr, 12.3, Y1 + .12, peto - .25, '#b9b2a2', clave='t2', mancha=False)
        V.cable(B, fr, [(.4, Y1 - .52, .03), (9.6, Y1 - .50, .03)], .015)
        V.cable(B, fr, [(12.0, Y1 - .50, .03), (17.6, Y1 - .54, .03), (19.8, Y1 - .55, .03)], .015)
        for u, v in ((18.74, Y0 + 2.45), (10.9, Y1 + 2.40)):                       # luz sobre las dos puertas
            V.aplique(O, fr, u, v, 0, 900, 2900)
        V.aire(O, fr, 14.5, Y1 + .35, 'esc')
    else:
        for k in range(int(WB / 3.4)):
            ventana_puesta(B, fr, 1.0 + 3.4 * k, 2.35 + 3.4 * k, Y1 + .95, Y1 + 2.05, 'casa', (.02, .12, .03)[k % 3], (clave, k), bajada=(0, .5, 1.0)[k % 3])
    for k in range(int(WB / 3.2)):                                                 # chorretones
        u = 1.3 + 3.2 * k + r.uniform(-.6, .6)
        if u < WB - 1.2:
            K.calca(B, r.choice(('xorro_a', 'xorro_b')), fr, u, peto - .85, .004, 3.0, 1.1, r.uniform(.5, .95))
    for a, e in libres:
        for k in range(int((e - a) / 2.6)):
            u = a + 1.3 + 2.6 * k
            K.calca(B, 'humitat', fr, u, g(u) + .30, .0045, 2.3, .62, r.uniform(.5, .9))


def azotea(O, P_, y):
    """La cubierta que se pisa: juntas de la lámina, parches, conductos, luz del casetón y trastos donde no estorban ni tapan."""
    from . import pz_edif_oeste as E
    B, ctx = O.B, O.ctx
    r = b.azar('azotea oeste')
    for u, w in ((12.0, -12.6), (28.6, -13.0), (34.2, -4.2)):
        x, z = P_(u, w)
        V.antena(B, x, y, z, 2.4, (u, w))
    a, e = E.U_AZOTEA
    osc = (.075, .072, .075, .85)

    def raya(p, q, an, col, h=.009):
        """Banda tumbada de p a q, siempre mirando hacia arriba."""
        L = math.dist(p, q)
        d = (-(q[1] - p[1]) / L * an / 2, (q[0] - p[0]) / L * an / 2)
        P1 = [(p[0] - d[0], p[1] - d[1]), (q[0] - d[0], q[1] - d[1]), (q[0] + d[0], q[1] + d[1]), (p[0] + d[0], p[1] + d[1])]
        if sum(P1[i][0] * P1[(i + 1) % 4][1] - P1[(i + 1) % 4][0] * P1[i][1] for i in range(4)) > 0:
            P1 = P1[::-1]
        B.quad_uv('flat', [(x, y + h, z) for x, z in P1], [(0, 0), (1, 0), (1, 1), (0, 1)], col, 'vc')

    cas = (E.U_PAS[0] - .1, E.U_FIN + .25)                                          # el casetón y su ojo de escalera
    u = a + .6
    while u < e - .3:                                                               # rollos de un metro, con su solape
        f0, f1 = P_(u, E.W_PRETIL - .15), (E.fondo(u, -.35) if not cas[0] < u < cas[1] else P_(u, E.W_CAJA + .2))
        n = 5
        for k in range(n):
            p, q = [(f0[0] + (f1[0] - f0[0]) * t, f0[1] + (f1[1] - f0[1]) * t) for t in (k / n, (k + 1) / n)]
            raya(q, p, .045, osc)
        u += 1.02
    for u, w, an, la in ((23.4, -4.4, 1.6, 1.1), (30.8, -6.6, .9, 1.7), (12.6, -5.2, 1.2, .8), (33.6, -9.0, 1.4, 1.0)):       # remiendos de lámina nueva
        p, q = P_(u - an / 2, w), P_(u + an / 2, w)
        raya(p, q, la, (.045, .046, .050, .7), .012)
    for _ in range(14):
        x, z = P_(r.uniform(a + 1, e - 1), r.uniform(-9.8, -2.2))
        K.calca_suelo(B, r.choice(('taca', 'humitat', 'greix_a')), x, y + .014, z, r.uniform(0, 6.3), fuerza=r.uniform(.45, .9), ancho=r.uniform(1.2, 2.4), alto=r.uniform(.8, 1.5))
    # tubos de los aparatos, sobre tacos, hasta el casetón; bajan a la cubierta donde se cruzan
    g = Frame((0, y, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    for P1 in ([(14.7, -9.9), (14.7, -9.2), (16.3, -9.2), (16.3, -11.2)], [(31.6, -10.5), (31.6, -11.0), (28.0, -11.0), (28.0, -12.4)]):
        for j, (rad, col) in enumerate(((.045, K.liso('#c9c6bc', .7)), (.028, K.liso('#a8794e', .4)))):
            K.tubo(B, g, [(P_(u_ + .10 * j, w_ + .10 * j)[0], .09, P_(u_ + .10 * j, w_ + .10 * j)[1]) for u_, w_ in P1], rad, col, 6)
        for (u0, w0), (u1, w1) in zip(P1, P1[1:]):
            x, z = P_((u0 + u1) / 2 + .05, (w0 + w1) / 2 + .05)
            B.obox('mp_madera', (x, y, z), (.30, .045, .30), 0, (.8, .7, .6, 1), 'vc', 'frlkt')
    # luz: en el casetón, junto a la puerta, y en el pretil
    q = P_(E.U_PAS[0] + 2.95, E.W_CAJA + .12)
    V.aplique(O, marco_xz(q, E.FR.U[::2], y), 0, 2.20, 0, 1500, 3000)
    for u in (12.4, 25.0, 33.4):
        f = marco_xz(P_(u, E.W_PRETIL - .12), tuple(-t for t in E.FR.U[::2]), y)
        V.aplique(O, f, 0, 1.75, 0, 650, 3000)
        V.cable(B, f, [(-3.0, 1.95, .02), (0, 1.90, .02), (3.0, 1.95, .02)], .010)


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    O = V.obra(B, ctx)
    from . import pz_edif_oeste as E
    for n, f in (('hilera', lambda: hilera(O)), ('forn de sal', lambda: pizzeria(O, 24.30, 3.05)), ('anejos', lambda: anejos(O)),
                 ('trasera', lambda: trasera(O, E.FB, E.WB, E.Y0, E.Y1, E.Y2, E.EO.Y_PETO, E.libres(), E.CORTES)), ('fondo sur', lambda: fondo_sur(O, E)), ('azotea', lambda: azotea(O, E.P, E.Y2))):
        t = B.tri_count
        f()
        print(f'[pz_v_oeste] {n}: {B.tri_count - t} triángulos')

