"""Motor de los edificios de la plaza: cada edificio se describe (planta del Catastro, altura, caras, huecos) y aquí se levanta.

    O = Obra(B, ctx)
    c = O.parte('6920604CF2462N_part2', alto=7.0, n=2, color='#efe9da', teja='cuatro', puerta='s')      # una parte del Catastro
    O.cuerpo('caseta', [(x, z), …], y=21.4, alto=2.4)                                                    # un volumen propio
    O.luego(fn)                                                                                           # detalles: fn(O), al final
    O.levanta()

Primero se declara todo y luego se dibuja: así cada paño sabe qué vecino lo tapa y solo se levanta lo que se ve. Cotas absolutas (y = sobre
el mar); en un paño, v es la cota y u va de izquierda a derecha visto desde fuera. Las caras se nombran por su rumbo en el mapa: 'n' (−z, monte),
's' (+z, mar), 'e' (+x), 'o' (−x), y cada letra señala el tramo más largo que mira hacia ahí; un número señala la arista del contorno.
"""
import colorsys
import math
from types import SimpleNamespace as NS

import numpy as np

import fotometria as F
from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import datos as D
from . import pz_paleta as P

# materiales que el plan quiere cambiar por propios (mp_teja, mp_chapa): están solo aquí
T_TEJA, T_CHAPA, T_CIERRE, T_LAMA = 'roof_tiles', 'corrugated', 'shutter_metal', 'louver'
RASILLA, GRAVA, BLANCA = (.95, .60, .46, 1), (1.12, 1.06, .96, 1), (1.75, 1.72, 1.66, 1)       # tintes de mp_hormigon para cubiertas planas
MAT_CUB = 'mp_hormigon'
RUMBOS = dict(n=(0, -1), s=(0, 1), e=(1, 0), o=(-1, 0))
PUERTA_H, PASO_MIN = 2.10, 1.30
LUCES = ((1.0, .62, .30, .034), (1.0, .70, .38, .045), (1.0, .58, .26, .022), (.86, .90, 1.0, .040), (1.0, .66, .34, .055))
VIDRIOS = (.45, .5, .6, .65, .72, .3, .1, .2)
TOPE_LUCES = 70                                      # ventanas y escaparates que además alumbran la calle (van horneadas)



def viva(c, k=2.0, tope=.56):
    """Color de fachada con más cuerpo: de noche los cremas pálidos del Catastro salían todos grises. La cal se queda en cal; crema, ocre y coral, claros."""
    if not isinstance(c, str):
        return c
    r, g, a = (int(c[j:j + 2], 16) / 255 for j in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, a)
    if s < .055 or v < .55:
        return c
    r, g, a = colorsys.hsv_to_rgb(h, max(s, min(tope, s * k)), v)
    return '#%02x%02x%02x' % tuple(int(round(q * 255)) for q in (r, g, a))


def gris(c, k):
    return (min(1.0, c[0] * k), min(1.0, c[1] * k), min(1.0, c[2] * k), c[3] if len(c) > 3 else 1.0)


def quad(B, mat, fr, u0, v0, u1, v1, w, col=b.BLANCO, modo='vc'):
    B.quad_uv(mat, [fr.p(u0, v0, w), fr.p(u1, v0, w), fr.p(u1, v1, w), fr.p(u0, v1, w)],
              [(fr.u0 + u0, v0), (fr.u0 + u1, v0), (fr.u0 + u1, v1), (fr.u0 + u0, v1)], col, modo)


def reves(fr, W, w=0.0):
    """El mismo paño visto por detrás: u' = W − u, a `w` metros de la cara de fuera."""
    f = Frame(fr.p(W, 0, w), tuple(-c for c in fr.U), fr.V, tuple(-c for c in fr.W))
    f.u0 = fr.u0
    return f


def col_quad(B, P, sup='concrete'):
    b.col_tris(B, P, [(0, 1, 2), (0, 2, 3)], sup)


def col_muro(B, fr, W, poligono, huecos=(), sup='plaster'):
    p2, t = b.triangula([poligono] + [[(h[0], h[1]), (h[2], h[1]), (h[2], h[3]), (h[0], h[3])] for h in huecos])
    b.col_tris(B, [fr.p(*p) for p in p2], t, sup)


def marco_xz(p, d, y=0.0):
    """Marco con origen en p=(x, z), u hacia d=(dx, dz), v arriba y w a la DERECHA de la marcha vista desde arriba… mirando hacia d."""
    L = math.hypot(*d)
    U = (d[0] / L, 0.0, d[1] / L)
    return Frame((p[0], y, p[1]), U, (0, 1, 0), (-U[2], 0.0, U[0]))


# ------------------------------------------------------------------------------------------------ piezas de interior y de calle
def caja(B, mat, fr, u0, u1, v0, v1, w0, w1, col=b.BLANCO, caras='frltk', modo=None, choca=True, sup=None, ctx=None, cubre=''):
    """Bulto con su colisión. cubre: lados ('f', 'k', 'l', 'r') donde los bots se pueden cubrir."""
    B.box_frame(mat, fr, u0, u1, v0, v1, w0, w1, col, modo or ('lm' if max(u1 - u0, w1 - w0) * (v1 - v0) > 1.2 else 'vc'), caras)
    if choca:
        c = fr.p((u0 + u1) / 2, v0, (w0 + w1) / 2)
        B.collider_obox([round(q, 3) for q in c], [round(u1 - u0, 3), round(v1 - v0, 3), round(w1 - w0, 3)], round(math.atan2(-fr.U[2], fr.U[0]), 5), sup or 'wood')
    for k in cubre:
        n = dict(f=fr.W, k=tuple(-q for q in fr.W), r=fr.U, l=tuple(-q for q in fr.U))[k]
        L = (u1 - u0) if k in 'fk' else (w1 - w0)
        m = max(1, int(L / 1.6))
        for i in range(m):
            t = (i + .5) / m
            q = fr.p(u0 + (u1 - u0) * t, v0, w1 if k == 'f' else w0) if k in 'fk' else fr.p(u1 if k == 'r' else u0, v0, w0 + (w1 - w0) * t)
            ctx.cover.append(dict(p=[round(q[0] + n[0] * .45, 2), round(q[1], 2), round(q[2] + n[2] * .45, 2)], n=[round(n[0], 3), 0.0, round(n[2], 3)], h=round(v1 - v0, 2)))


def tabique(B, p, q, y0, y1, g=.14, puertas=(), col=(.92, .90, .86, 1), mat='plaster', extremos=''):
    """Pared interior de p a q (en planta), g de gruesa, con huecos de paso [(s0, s1, alto)] medidos desde p."""
    L = math.dist(p, q)
    d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
    fr = marco_xz(p, d)
    H = [(s0, y0, s1, y0 + h) for s0, s1, h in puertas]
    for f, hs in ((fr.sub(0, 0, g / 2), H), (reves(fr, L, -g / 2), [(L - h[2], h[1], L - h[0], h[3]) for h in H])):
        b.muro(B, mat, f, L, y0, y1, hs, col, 'lm', None)
        col_muro(B, f, L, [(0, y0), (L, y0), (L, y1), (0, y1)], hs)
    for s0, _, s1, v in H:                                                        # derrames
        for a, c in (((s0, y0), (s0, v)), ((s0, v), (s1, v)), ((s1, v), (s1, y0))):
            B.quad_uv(mat, [fr.p(*a, g / 2), fr.p(*a, -g / 2), fr.p(*c, -g / 2), fr.p(*c, g / 2)], [(0, a[1]), (g, a[1]), (g, c[1] + .01), (0, c[1] + .01)], gris(col, .95), 'vc')
    for k in extremos:
        s = 0.0 if k == 'p' else L
        P = [fr.p(s, y0, -g / 2), fr.p(s, y0, g / 2), fr.p(s, y1, g / 2), fr.p(s, y1, -g / 2)]
        B.quad_uv(mat, P if k == 'p' else P[::-1], [(0, y0), (g, y0), (g, y1), (0, y1)], col, 'vc')
        col_quad(B, P, 'plaster')
    return fr


def baranda(B, linea, alto=1.05, col='#e8e6df', sep=.13, choca=True, macizo=None, tope=2.0):
    """Barandilla barata por una polilínea 3D (cota del piso): pasamanos, pletina de abajo, montantes y barrotes planos por las dos caras.
    macizo=(material, tinte): antepecho ciego en vez de barrotes. tope: metros de más que choca por encima del pasamanos (solo al jugador, no a las balas):
    sin ellos se podía andar por encima de todas las barandillas y desde ahí se veía el mapa entero."""
    c = K.liso(col, .45)
    for p, q in zip(linea, linea[1:]):
        L = math.hypot(q[0] - p[0], q[2] - p[2])
        if L < .05:
            continue
        inc = (q[1] - p[1]) / L
        fr = marco_xz((p[0], p[2]), (q[0] - p[0], q[2] - p[2]), p[1])
        P = lambda u, v, w: fr.p(u, v + inc * u, w)  # noqa: E731, B023

        def barra(v0, v1, w, caras='ftkb'):
            A = dict(f=[(0, v0, w), (L, v0, w), (L, v1, w), (0, v1, w)], k=[(L, v0, -w), (0, v0, -w), (0, v1, -w), (L, v1, -w)], t=[(0, v1, w), (L, v1, w), (L, v1, -w), (0, v1, -w)],  # noqa: B023
                     b=[(0, v0, -w), (L, v0, -w), (L, v0, w), (0, v0, w)])  # noqa: B023
            for k in caras:
                B.quad_uv('flat', [P(*e) for e in A[k]], [(e[0], e[1] + e[2]) for e in A[k]], c, 'vc')
        if macizo:
            g = .06
            for w, s in ((g, 1), (-g, -1)):
                e = [(0, 0, w), (L, 0, w), (L, alto, w), (0, alto, w)][::s]
                B.quad_uv(macizo[0], [P(*k) for k in e], [(fr.u0 + k[0], k[1]) for k in e], macizo[1], 'lm')
            e = [(0, alto, g + .02), (L, alto, g + .02), (L, alto, -g - .02), (0, alto, -g - .02)]
            B.quad_uv(macizo[0], [P(*k) for k in e], [(k[0], k[2]) for k in e], gris(macizo[1], 1.05), 'vc')
        else:
            barra(alto - .045, alto, .022)
            barra(.09, .12, .010, 'fk')
            n = max(1, int(L / 1.7 + .5))
            for i in range(n + 1):
                u = min(L - .02, max(.02, L * i / n))
                B.box_frame('flat', Frame(P(u, 0, 0), fr.U, fr.V, fr.W), -.02, .02, -.04, alto - .04, -.02, .02, c, 'vc', 'frlk')
            m = int(L / sep)
            for i in range(1, m):
                u = L * i / m
                for s in (1, -1):
                    e = [(u - .008, .12, 0), (u + .008, .12, 0), (u + .008, alto - .04, 0), (u - .008, alto - .04, 0)][::s]
                    B.quad_uv('flat', [P(*k) for k in e], [(k[0], k[1]) for k in e], c, 'vc')
        if choca:
            col_quad(B, [P(0, -.05, 0), P(L, -.05, 0), P(L, alto + tope, 0), P(0, alto + tope, 0)], 'metal')


def celosia(B, p, q, y, alto=2.7, desde=.10, col='#a9a294', poste='#6d675c', huecos=()):
    """Celosía de lamas de p a q (x, z) sobre la cota y: corta la vista desde las cubiertas y galerías, que si no dominaban el mapa entero.
    huecos=[(u0, u1, v0)]: ventanas para asomarse, con antepecho hasta v0. Choca 1 m por encima."""
    L = math.dist(p, q)
    fr = marco_xz(p, (q[0] - p[0], q[1] - p[1]), y)
    lama, hierro = K.pint(col), K.liso(poste, .5)
    tramos, u = [], 0.0
    for u0, u1, v0 in sorted(huecos):
        tramos += [(u, u0, alto), (u0, u1, v0)]
        u = u1
    for u0, u1, h in tramos + [(u, L, alto)]:
        if u1 - u0 < .05:
            continue
        n = max(1, int((u1 - u0) / 2.6 + .5)) if h > desde + .1 else 0
        for i in range(n):
            a, e = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            B.box_frame('louver', fr, a + .03, e - .03, desde, h, -.03, .03, lama, 'lm', 'fkt')
            B.box_frame('flat', fr, a - .03, a + .03, 0, alto + .03, -.05, .05, hierro, 'vc', 'frlkt')
        B.box_frame('flat', fr, u1 - .03, u1 + .03, 0, alto + .03, -.05, .05, hierro, 'vc', 'frlkt')
    c = [fr.p(0, 0, 0), fr.p(L, 0, 0), fr.p(L, alto + 1.0, 0), fr.p(0, alto + 1.0, 0)]
    col_quad(B, c, 'metal')
    col_quad(B, c[::-1], 'metal')


def pantalla(B, linea, alto=1.95, paso=1.5, **k):
    """Celosía por fuera de una escalera o de un rellano: linea = puntos (x, y, z) del borde, a la cota del paso. El remate va a nivel, a `alto` del punto
    más alto: si baja con los peldaños, desde arriba se ve por encima de los paños de más abajo."""
    cima = max(p[1] for p in linea) + alto
    for p, q in zip(linea, linea[1:]):
        n = max(1, int(math.dist(p, q) / paso + .5))
        for i in range(n):
            a, e = ([p[j] + (q[j] - p[j]) * t for j in range(3)] for t in (i / n, (i + 1) / n))
            celosia(B, (a[0], a[2]), (e[0], e[2]), max(a[1], e[1]), alto=cima - max(a[1], e[1]), **k)


def no_se_sube(B, fr, u0, u1, v, w0, w1, alto=1.9):
    """Encima de un armario no se está de pie: tope invisible, solo para el jugador."""
    c = fr.p((u0 + u1) / 2, v, (w0 + w1) / 2)
    B.collider_obox([round(q, 3) for q in c], [round(u1 - u0, 3), alto, round(w1 - w0, 3)], round(math.atan2(-fr.U[2], fr.U[0]), 5), 'metal')


def escalera(B, p, d, ancho, y0, y1, huella=.28, mat='mp_hormigon', col=(1.2, 1.17, 1.1, 1), lados='id', fondo=True, zanca=.16, macizo=False, n=None):
    """Tramo recto. p=(x, z): centro del pie (la primera tabica); d: hacia dónde sube; macizo=True: relleno hasta y0 por los lados.
    La malla son peldaños; la colisión, una rampa por los cantos. Devuelve (centro de la cabeza en planta, largo)."""
    n = n or max(2, int(math.ceil((y1 - y0) / .175)))
    t = (y1 - y0) / n
    fr = marco_xz(p, d, y0)
    a = ancho / 2
    L = huella * (n - 1)
    for i in range(n):
        u, v = i * huella, i * t
        B.quad_uv(mat, [fr.p(u, v, -a), fr.p(u, v, a), fr.p(u, v + t, a), fr.p(u, v + t, -a)], [(0, v), (ancho, v), (ancho, v + t), (0, v + t)], gris(col, .86), 'vc')
        if i < n - 1:
            B.quad_uv(mat, [fr.p(u, v + t, a), fr.p(u + huella, v + t, a), fr.p(u + huella, v + t, -a), fr.p(u, v + t, -a)], [(u, 0), (u + huella, 0), (u + huella, ancho), (u, ancho)], col, 'vc')
    pie = lambda u: 0.0 if macizo else max(0.0, u * t / huella - zanca)  # noqa: E731
    for k in lados:                                                               # costados: un cuadro por peldaño
        s = a if k == 'd' else -a
        for i in range(n - 1):
            u, v = i * huella, (i + 1) * t
            P = [(u, pie(u)), (u + huella, pie(u + huella)), (u + huella, v), (u, v)]
            Q = [fr.p(x, y, s) for x, y in P]
            B.quad_uv(mat, Q if k == 'd' else Q[::-1], (P if k == 'd' else P[::-1]), gris(col, .9), 'vc')
        if macizo:
            col_quad(B, [fr.p(-.02, 0, s), fr.p(L, 0, s), fr.p(L, y1 - y0, s), fr.p(-.02, t, s)])
    if fondo and not macizo:
        P = [fr.p(0, pie(0), -a), fr.p(L, pie(L), -a), fr.p(L, pie(L), a), fr.p(0, pie(0), a)]
        B.quad_uv(mat, P, [(0, 0), (L, 0), (L, ancho), (0, ancho)], gris(col, .7), 'vc')
        col_quad(B, P)
    col_quad(B, [fr.p(-huella, 0, a), fr.p(L, y1 - y0, a), fr.p(L, y1 - y0, -a), fr.p(-huella, 0, -a)])
    c = fr.p(L, 0, 0)
    return (c[0], c[2]), L


def losa(B, anillos, y, canto=.18, mat='mp_hormigon', col=(1.25, 1.22, 1.15, 1), vientre=True, sup='concrete', canto_col=None):
    """Losa pisable de contorno cualquiera (con huecos): cara de arriba con colisión, canto y vientre."""
    A = [r if (b.area(r) > 0) == (i == 0) else r[::-1] for i, r in enumerate(anillos)]
    b.tapa(B, mat, A, y, col, 'lm', colision=None if mat in b.SUELOS else sup)
    if vientre:
        b.tapa(B, mat, A, y - canto, gris(col, .8), 'lm', abajo=True, colision=sup)
    for r in A:
        for p, q in zip(r, r[1:] + r[:1]):
            fr, W = b.marco(p, q)
            quad(B, mat, fr, 0, y - canto, W, y, 0, canto_col or gris(col, .9))


def umbral(B, ctx, fr, u0, u1, y, color=(1.15, 1.12, 1.05, 1), fondo=.35, w=0.0):
    """Salva lo que haya entre el piso de un local (y) y la acera delante de su puerta: nada si es poco, rampa si no pasa de 66 cm
    (por dentro si es la acera la que queda más alta) y peldaños si pasa. w: cara de donde arranca."""
    um = (u0 + u1) / 2
    h = lambda s: float(ctx.suelo(*[fr.p(um, 0, w + s)[k] for k in (0, 2)]))  # noqa: E731
    dh = y - h(.9)
    a, c = u0 - .15, u1 + .15
    if dh < -.05:                                                                  # la acera queda más alta: la rampa baja por dentro
        dh = y - h(.12)
        L = max(.6, -dh / .13)
        P = [fr.p(u0, y - dh, w + .02), fr.p(u1, y - dh, w + .02), fr.p(u1, y + .005, w - .25 - L), fr.p(u0, y + .005, w - .25 - L)]
        B.quad_uv('mp_hormigon', P, [(u0, 0), (u1, 0), (u1, L), (u0, L)], color, 'lm')
        col_quad(B, P)
        for s in (u0, u1):
            q = [fr.p(s, y, w - .25 - L), fr.p(s, y, w), fr.p(s, y - dh, w)]
            B.poly('mp_hormigon', q if s == u1 else q[::-1], gris(color, .85), 'vc')
        return
    if dh < .05:
        return
    if 0 < dh <= .66:
        L = max(.5, dh / .15)
        dh = y - h(L)
        P = [fr.p(a, y - dh - .02, w + L), fr.p(c, y - dh - .02, w + L), fr.p(c, y, w), fr.p(a, y, w)]
        B.quad_uv('mp_hormigon', P, [(a, 0), (c, 0), (c, L), (a, L)], color, 'lm')
        col_quad(B, P)
        for s in (a, c):
            q = [fr.p(s, y - dh - .3, w + L), fr.p(s, y - dh - .02, w + L), fr.p(s, y, w), fr.p(s, y - dh - .3, w)]
            B.poly('mp_hormigon', q if s == a else q[::-1], gris(color, .85), 'vc')
    else:
        n = int(math.ceil(dh / .17))
        L = .30 * (n - 1) + fondo
        dh = y - h(L)
        n = max(1, int(math.ceil(dh / .17)))
        g = fr.sub(um, 0, w)
        P = [(0, 0), (1.2, 0)]                                                    # rellano y peldaños
        caja(B, 'mp_hormigon', fr, a, c, y - dh - .3, y, w, w + 1.2, color, 'flrt', 'vc', sup='concrete')
        q = g.p(0, 0, 1.2 + .30 * n - .30)
        escalera(B, (q[0], q[2]), (-fr.W[0], -fr.W[2]), c - a, y - dh, y, .30, col=color, macizo=True, n=n) if n > 1 else None
        del P


def cartel(B, fr, nombre, um, v, ancho=3.2, luz=0.0, caja_col=(.32, .32, .31, 1)):
    h = ancho * .147
    B.box_frame('mp_metal_pintado', fr, um - ancho / 2 - .03, um + ancho / 2 + .03, v - h / 2 - .03, v + h / 2 + .03, 0, .09, caja_col, 'vc', 'ftblr')
    K.rotulo(B, nombre, fr, um, v, .092, ancho, h, luz, dorso=False)


def toldo(B, fr, u0, u1, v, r, salida=1.25, colores=('#8f3b2e', '#e9dcc0')):
    A, C = (b.hexa(c) for c in colores)
    n = max(3, 2 * int((u1 - u0) / 1.2) + 1)
    for i in range(n):
        a, c = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        col = (*(C if i % 2 else A)[:3], 0.0)
        s = salida
        B.quad_uv('mp_lona', [fr.p(a, v - .42 * s, s), fr.p(c, v - .42 * s, s), fr.p(c, v, .02), fr.p(a, v, .02)], [(a, 0), (c, 0), (c, s * 1.08), (a, s * 1.08)], col, 'vc')
        quad(B, 'mp_lona', fr, a, v - .42 * s - .2, c, v - .42 * s, s, col)


# ------------------------------------------------------------------------------------------------ un cuerpo de edificio
DEF = dict(
    alto=3.0, y=None, peto=.45, n=1, pb=3.0, piso=2.9,          # alto: del piso bajo a la cubierta (o al alero); pb, piso: altura de cada planta
    color='#ece8df', mat='mp_enfoscado', zoc='#a8a193', zoc_h=.55,
    teja=None, vuelo=.40, pend=.34, tinte_cub=RASILLA,           # teja: None (plana), 'cuatro', 'dos' o 'alero' (plana con alero corrido)
    caras='nseo', paso=2.9, an=1.25, hv=(1.0, 1.25), prob=.9,    # ventanas repetidas: caras que las llevan, cada cuánto, ancho, (alféizar, alto)
    balcon='', balcon_h=2.15,                                    # caras con balconeras (del primero en adelante) y losa volada
    carp='#e8e6df', persiana='#d9d3c6', puerta=None, puerta_col='#5b3a26',
    extra=(), quita=(),                                          # huecos a mano: (cara, u, tipo, ancho, alféizar, alto[, dict]); aristas que no se dibujan
    choca=True, topa=1.6, azotea=False,                          # topa: lo que sigue chocando por encima; azotea: se pisa
    interior=None, clase='macizo', tapa=True, luces=.30, cubierta=True, luz_calle=True,
    sucio=.6)                                                    # sucio: salpicadura y humedad al pie de la fachada (0: ninguna)


class Obra:
    def __init__(self, B, ctx, solo=None):
        self.B, self.ctx, self.solo = B, ctx, solo
        self.cat = {p['id']: p for p in D.catastro()['partes']}
        self.cuerpos, self.tareas, self.vecinos = [], [], []
        self.nluces, self.pasos, self.cuenta = 0, [], {}

    def suelo(self, x, z):
        return float(self.ctx.suelo(x, z))

    # ---------------------------------------------------------------- declarar
    def anillo(self, pid, tol=.12):
        r = b.limpia([tuple(q) for q in self.cat[pid]['anillos'][0]], tol)
        return r if b.area(r) > 0 else r[::-1]

    def parte(self, pid, alto, **k):
        p = self.cat[pid]
        k.setdefault('y', p['suelo'])
        return self.cuerpo(pid, k.pop('anillo', None) or self.anillo(pid), alto=alto, **k)

    def cuerpo(self, nombre, ring, **k):
        malas = set(k) - set(DEF)
        assert not malas, f'{nombre}: no conozco {malas}'
        c = NS(id=nombre, ring=ring if b.area(ring) > 0 else ring[::-1], **{**DEF, **k})
        if c.y is None:
            c.y = float(np.median([self.suelo(*q) for q in c.ring]))
        c.alero = c.y + c.alto
        c.cima = c.alero + (0.0 if c.teja in ('cuatro', 'dos') else c.peto)
        c.bb = (min(q[0] for q in c.ring), min(q[1] for q in c.ring), max(q[0] for q in c.ring), max(q[1] for q in c.ring))
        c.tinte = K.enf(viva(c.color)) if c.mat == 'mp_enfoscado' else b.hexa(c.color, (.60, .60, .60)) if isinstance(c.color, str) else c.color
        self.cuerpos.append(c)
        return c

    def vecino(self, ring, cima, alero=None):
        """Lo que dibuja otro y puede tapar una medianera."""
        self.vecinos.append(NS(id='', ring=ring, cima=cima, alero=alero or cima, tapa=True, bb=(min(q[0] for q in ring), min(q[1] for q in ring), max(q[0] for q in ring), max(q[1] for q in ring))))

    def luego(self, fn, *a, **k):
        self.tareas.append((fn, a, k))

    # ---------------------------------------------------------------- buscar
    def arista(self, c, cara):
        """Índice de la arista: un número, o la más larga que mira a ese rumbo."""
        if isinstance(cara, int):
            return cara % len(c.ring)
        d = RUMBOS[cara]
        mejor, k = -1, 0
        for i in range(len(c.ring)):
            p, q = c.ring[i], c.ring[(i + 1) % len(c.ring)]
            L = math.dist(p, q)
            s = ((q[1] - p[1]) * d[0] - (q[0] - p[0]) * d[1]) / L
            if s > .70 and L * s * s > mejor:
                mejor, k = L * s * s, i
        return k

    def pano(self, c, cara):
        i = self.arista(c, cara)
        return b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])

    def cerca(self, c, p):
        """(arista, u) del punto del contorno más cercano a p=(x, z)."""
        mejor = None
        for i in range(len(c.ring)):
            a, e = c.ring[i], c.ring[(i + 1) % len(c.ring)]
            L = math.dist(a, e)
            if L < .3:
                continue
            t = min(L, max(0.0, ((p[0] - a[0]) * (e[0] - a[0]) + (p[1] - a[1]) * (e[1] - a[1])) / L))
            d = math.hypot(a[0] + (e[0] - a[0]) * t / L - p[0], a[1] + (e[1] - a[1]) * t / L - p[1])
            if mejor is None or d < mejor[0]:
                mejor = (d, i, L - t)
        return mejor[1], mejor[2]

    @staticmethod
    def rumbo(fr):
        return max(RUMBOS, key=lambda k: RUMBOS[k][0] * fr.W[0] + RUMBOS[k][1] * fr.W[2])

    def tramos(self, c, fr, W):
        """[(u0, u1, base)] de un paño: base = None (llega al suelo) o cota de la cubierta del vecino; lo tapado del todo no sale.
        Una terraza o un porche no tapan nada: están abiertos y detrás tiene que haber pared."""
        n = max(3, int(W / .10))
        u = (np.arange(n) + .5) * W / n
        X, Z = fr.O[0] + fr.U[0] * u + fr.W[0] * .14, fr.O[2] + fr.U[2] * u + fr.W[2] * .14
        cima, base = np.full(n, -1e9), np.full(n, -1e9)
        for o in self.cuerpos + self.vecinos:
            if o is c or not o.tapa or getattr(o, 'clase', '') in ('terrazas', 'techado') or o.bb[0] > X.max() + .3 or o.bb[2] < X.min() - .3 or o.bb[1] > Z.max() + .3 or o.bb[3] < Z.min() - .3:
                continue
            d = b.dentro_anillos([o.ring], X, Z) & (o.cima > cima)
            cima[d], base[d] = o.cima, o.alero
        out, i = [], 0
        while i < n:
            j = i
            while j < n and base[j] == base[i] and cima[j] == cima[i]:
                j += 1
            if j - i <= 2 and out and i > 0 and j < n:                     # esquirla: se la queda el de antes
                out[-1][1] = j * W / n
            else:
                out.append([i * W / n, j * W / n, cima[i], base[i]])
            i = j
        return [(u0, u1, None if ci < -1e8 else ba) for u0, u1, ci, ba in out if ci < c.cima - .06]

    # ---------------------------------------------------------------- levantar
    def levanta(self):
        for c in self.cuerpos:                                                     # con PZ_SOLO, los demás solo cuentan como vecinos
            if self.solo and not any(c.id.startswith(s) for s in self.solo):
                continue
            t = self.B.tri_count
            if c.clase == 'terrazas':
                self._terrazas(c)
            elif c.clase == 'techado':
                self._techado(c)
            else:
                self._macizo(c)
            ref = c.id.split('_')[0]
            self.cuenta[ref] = self.cuenta.get(ref, 0) + self.B.tri_count - t
        for fn, a, k in self.tareas:
            ref = k.pop('_ref', '')
            if self.solo and not any(ref.startswith(s) for s in self.solo):
                continue
            t = self.B.tri_count
            fn(self, *a, **k)
            self.cuenta[ref] = self.cuenta.get(ref, 0) + self.B.tri_count - t

    def _macizo(self, c):
        B, n = self.B, len(c.ring)
        c.visto = []
        grueso = c.interior['muro'] if c.interior else 0.0
        den = b.desplaza(c.ring, -grueso, True) if c.interior else None
        mano = {}
        for k, h in enumerate(c.extra):
            if isinstance(h[0], tuple):                                            # por un punto del mapa: la arista más cercana y su u
                i, u = self.cerca(c, h[0])
                h = (i, u, *h[1:])
            mano.setdefault(self.arista(c, h[0]), []).append((k, h))
        if c.puerta:
            for j, q in enumerate(c.puerta if isinstance(c.puerta, list) else [c.puerta]):
                i, u = self.cerca(c, q) if isinstance(q, tuple) else (self.arista(c, q), 'c')
                mano.setdefault(i, []).append((100 + j, (i, u, 'p', 1.0, None, None)))
        for i in range(n):
            p, q = c.ring[i], c.ring[(i + 1) % n]
            if math.dist(p, q) < .05:
                continue
            fr, W = b.marco(p, q)
            H = self._huecos(c, i, fr, W, mano.get(i, ()))
            tr = [] if i in c.quita else self.tramos(c, fr, W)
            c.visto.append((i, fr, W, tr))
            for u0, u1, base in tr:
                if u1 - u0 < .04:
                    continue
                m = max(1, int((u1 - u0) / 3.0))
                us = [u0 + (u1 - u0) * k / m for k in range(m + 1)]
                S = [self.suelo(*[fr.p(u, 0, .25)[k] for k in (0, 2)]) for u in us] if base is None else [base] * (m + 1)
                if base is not None:
                    us, S = [u0, u1], [base, base]
                abajo = [(u, s - (b.ENTERRADO + .1 if base is None else .1)) for u, s in zip(us, S)]
                sv = lambda u: float(np.interp(u, us, S))  # noqa: E731, B023
                hs = [h for h in H if h.u0 > u0 + .06 and h.u1 < u1 - .06 and h.v1 < c.cima - .1 and (h.v0 > max(sv(h.u0), sv(h.u1)) + (.35 if h.auto and h.tipo == 'v' else -.6))]
                if c.sucio and base is None and not c.zoc and c.mat == 'mp_enfoscado':
                    P.muro_sucio(B, fr, W, abajo, c.cima, [(h.u0, h.v0, h.u1, h.v1) for h in hs], c.tinte, .7, c.sucio, (c.id, i, round(u0, 1)), u=(u0, u1), suelo=list(zip(us, S)))
                else:
                    b.muro(B, c.mat, fr, W, abajo, c.cima, [(h.u0, h.v0, h.u1, h.v1) for h in hs], c.tinte, 'lm', None, u=(u0, u1))
                if c.choca:
                    ar = c.cima if c.azotea else c.cima + c.topa
                    pol = [(u0, abajo[0][1])] + [(a_, v) for a_, v in abajo[1:-1]] + [(u1, abajo[-1][1]), (u1, ar), (u0, ar)]
                    col_muro(B, fr, W, pol, [(h.u0, h.v0, h.u1, h.v1) for h in hs if h.tipo == 'x'])
                for h in hs:
                    self._hueco(c, fr, W, h, grueso)
                if c.zoc and base is None and u1 - u0 > .5:
                    self._zocalo(c, fr, u0, u1, us, S, hs)
                if c.interior:
                    self._cara_interior(c, fr, W, i, den, u0, u1, hs, grueso)
            if c.interior and sum(t[1] - t[0] for t in tr) < W - .1:                    # tramos tapados por el vecino: dentro se ven igual
                x = 0.0
                for u0, u1, _ in tr + [(W, W, None)]:
                    if u0 - x > .1:
                        self._cara_interior(c, fr, W, i, den, x, u0, [h for h in H if h.u0 > x and h.u1 < u0 and h.tipo == 'x'], grueso)
                    x = u1
        if c.interior:
            self._interior(c, den)
        if c.cubierta:
            self._cubierta(c)

    # ---------------------------------------------------------------- huecos
    def _huecos(self, c, i, fr, W, mano):
        r, luz = b.azar('pz', c.id, i), b.azar('luz', c.id, i)
        cara = self.rumbo(fr)
        out = []
        for k, h in sorted(mano, key=lambda t: t[0]):
            _, u, tipo, an, v0, alto = h[:6]
            o = h[6] if len(h) > 6 else {}
            u = W / 2 if u == 'c' else W + u if u < 0 else u
            g = self.suelo(*[fr.p(u, 0, .5)[j] for j in (0, 2)])
            if tipo == 'p':
                v0 = g + .04 if v0 is None else c.y + v0
                alto = alto or PUERTA_H
            else:
                v0 = (c.y if c.interior else max(c.y, g) + .02) if v0 is None else c.y + v0
            out.append(NS(tipo=tipo, u0=u - an / 2, u1=u + an / 2, v0=v0, v1=v0 + (alto or PUERTA_H), pl=0, auto=False, r=r, luz=luz, o=o))
        libre = lambda a, e, v, w: all(e < h.u0 - .25 or a > h.u1 + .25 or v > h.v1 + .15 or w < h.v0 - .15 for h in out)  # noqa: E731
        if W > 1.7 and (cara in c.caras or cara in c.balcon):
            k = max(1, int((W - .5) / c.paso + .25))
            for pl in range(c.n):
                y = c.y + (0 if pl == 0 else c.pb + (pl - 1) * c.piso)
                if y + 2.0 > c.cima:
                    break
                for j in range(k):
                    u = (j + .5) * W / k
                    bal = pl and cara in c.balcon
                    if cara not in c.caras and not bal:
                        continue
                    an = min(c.an, W - .5) if not bal else 1.7
                    if r.random() > c.prob and not bal:
                        continue
                    if not bal and r.random() < .16:
                        an *= .55
                    v0 = y + (.06 if bal else c.hv[0])
                    v1 = min(v0 + (c.balcon_h if bal else c.hv[1]), c.cima - .28)
                    if v1 - v0 > .5 and libre(u - an / 2, u + an / 2, v0, v1):
                        out.append(NS(tipo='b' if bal else 'v', u0=u - an / 2, u1=u + an / 2, v0=v0, v1=v1, pl=pl, auto=True, r=r, luz=luz, o={}))
        return out

    def _jambas(self, fr, h, p, col, alf=True, mat='mp_enfoscado'):
        P = fr.p
        L = [((h.u0, h.v0), (h.u0, h.v1)), ((h.u0, h.v1), (h.u1, h.v1)), ((h.u1, h.v1), (h.u1, h.v0))] + ([((h.u1, h.v0), (h.u0, h.v0))] if alf else [])
        for a, e in L:
            hz = a[1] == e[1]
            B_uv = [(a[0], 0), (a[0], p), (e[0], p), (e[0], 0)] if hz else [(0, a[1]), (p, a[1]), (p, e[1]), (0, e[1])]
            self.B.quad_uv(mat, [P(*a, 0), P(*a, -p), P(*e, -p), P(*e, 0)], B_uv, col, 'vc')

    def _enciende(self, fr, h, tono, lum, tipo='ventana'):
        if self.nluces < TOPE_LUCES and self.ctx.noche:
            p = fr.p((h.u0 + h.u1) / 2, (h.v0 + h.v1) / 2, .02)
            if self.ctx.en_caja(p[0], p[2], 2):
                self.nluces += 1
                k = 2900 if tono[0] > .95 else 4300
                getattr(F, tipo)(self.ctx, p, fr.W, h.u1 - h.u0, h.v1 - h.v0, k, lum)

    def _hueco(self, c, fr, W, h, grueso):
        B, r, q = self.B, h.r, quad
        jam = gris(c.tinte, .92) if c.mat == 'mp_enfoscado' else (.80, .79, .76, 1)
        carp = K.liso(h.o.get('color', c.carp), .5)
        noche = self.ctx.noche
        if h.tipo == 'x':                                                          # paso libre: derrames y nada más
            self._jambas(fr, h, grueso or .25, jam, False)
            self.pasos.append((c.id, [round(v, 2) for v in fr.p((h.u0 + h.u1) / 2, h.v0, 0)], round(h.u1 - h.u0, 2)))
            if h.o.get('cerco', True):
                g = grueso or .25
                for u0, u1, v0, v1 in ((h.u0, h.u0 + .06, h.v0, h.v1), (h.u1 - .06, h.u1, h.v0, h.v1), (h.u0 + .06, h.u1 - .06, h.v1 - .06, h.v1)):
                    B.box_frame('flat', fr, u0, u1, v0, v1, -g * .6, -g * .4, carp, 'vc', 'frlkb')
            return
        if h.tipo == 'y':                                                          # luna de un local en el que se entra
            g = grueso or .25
            self._jambas(fr, h, g, jam)
            w, m = -g / 2, max(1, int((h.u1 - h.u0) / 1.7 + .5))
            for a, e, v0, v1 in ((h.u0, h.u1, h.v0, h.v0 + .06), (h.u0, h.u1, h.v1 - .06, h.v1)):
                B.box_frame('flat', fr, a, e, v0, v1, w - .03, w + .03, carp, 'vc', 'ftkb')
            for j in range(m + 1):
                u = h.u0 + .03 + (h.u1 - h.u0 - .06) * j / m
                B.box_frame('flat', fr, u - .03, u + .03, h.v0 + .06, h.v1 - .06, w - .03, w + .03, carp, 'vc', 'frlk')
                if j < m:
                    K.vidrio(B, fr, u + .03, h.u0 + .03 + (h.u1 - h.u0 - .06) * (j + 1) / m - .03, h.v0 + .06, h.v1 - .06, w, h.o.get('sucio', .25), dorso=True, trozo=9)
            if h.o.get('luz', True):
                self._enciende(fr, h, (1, .95, .85), h.o.get('lum', 45.0), 'escaparate')
            return
        if h.tipo in 'vb':
            p = .16
            self._jambas(fr, h, p, jam)
            q(B, 'flat', fr, h.u0, h.v0, h.u1, h.v1, -p, carp)
            enc = noche and h.luz.random() < c.luces and h.luz.choice(LUCES)
            baja = r.choice((0, 0, .25, .4, .6, 1.0)) if c.persiana else 0.0
            hojas, todo_, cuarto = [], (h.u0 + .055, h.u1 - .055), h.o.get('que') or ('tele' if enc and enc[0] < .95 else 'casa')
            f, m = .055, 2 if h.u1 - h.u0 > .85 else 1
            if baja < 1:
                for j in range(m):
                    a, e = h.u0 + (h.u1 - h.u0) * j / m + f, h.u0 + (h.u1 - h.u0) * (j + 1) / m - f
                    dentro = r.choice(VIDRIOS)
                    if enc:
                        hojas.append((a, e))
                    else:
                        B.quad_uv('glass', [fr.p(a, h.v0 + f, -p + .025), fr.p(e, h.v0 + f, -p + .025), fr.p(e, h.v1 - f, -p + .025), fr.p(a, h.v1 - f, -p + .025)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, dentro), 'nb')
                if hojas:
                    P.ventana(B, fr, *(todo_[0], h.v0 + f, todo_[1], h.v1 - f), -p + .025, cuarto, .09 + 2.4 * enc[3], (c.id, h.pl), hojas=hojas)
                if enc and h.pl < 2 and c.luz_calle and baja < .5:
                    self._enciende(fr, h, enc, 45.0)
            if baja:
                q(B, T_LAMA, fr, h.u0 + .01, h.v1 - (h.v1 - h.v0) * baja, h.u1 - .01, h.v1, -p + .06, b.hexa(c.persiana, (.62, .62, .62)))
            if h.tipo == 'v':                                                      # vierteaguas
                B.box_frame('mp_hormigon', fr, h.u0 - .04, h.u1 + .04, h.v0 - .05, h.v0 + .006, -.02, .045, (1.5, 1.46, 1.4, 1), 'vc', 'ft')
            return
        if h.tipo == 'p':                                                          # puerta de casa o de escalera
            p = .18
            self._jambas(fr, h, p, jam, False)
            col = h.o.get('color', c.puerta_col)
            if h.o.get('vidrio'):
                q(B, 'flat', fr, h.u0, h.v0, h.u1, h.v1, -p, K.liso(col, .4))
                enc = noche and (1.0, .80, .55, .020)
                a, e = h.u0 + .09, h.u1 - .09
                if enc:
                    q(B, 'emit', fr, a, h.v0 + .12, e, h.v1 - .09, -p + .025, enc, 'nb')
                else:
                    B.quad_uv('glass', [fr.p(a, h.v0 + .12, -p + .025), fr.p(e, h.v0 + .12, -p + .025), fr.p(e, h.v1 - .09, -p + .025), fr.p(a, h.v1 - .09, -p + .025)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, .4), 'nb')
            else:
                q(B, 'mp_metal_pintado', fr, h.u0, h.v0, h.u1, h.v1, -p, K.pint(col), 'lm')
                B.box_frame('flat', fr, h.u1 - .16, h.u1 - .10, h.v0 + .95, h.v0 + 1.08, -p, -p + .06, K.ACERO, 'vc', 'frlt')
            return
        if h.tipo == 'g':                                                          # portón o cierre de local
            p = .16
            self._jambas(fr, h, p, jam, False)
            col = h.o.get('color', '#8d9193')
            q(B, h.o.get('mat', T_CIERRE), fr, h.u0, h.v0, h.u1, h.v1, -p, b.hexa(col, (.60, .60, .60)), 'lm')
            if h.o.get('pintada'):
                K.calca(B, h.o['pintada'], fr, (h.u0 + h.u1) / 2, h.v0 + 1.2, -p + .012, trozo=0)
            return
        if h.tipo == 'e':                                                          # escaparate de tienda cerrada al paso
            p = .20
            self._jambas(fr, h, p, jam, False)
            q(B, 'flat', fr, h.u0, h.v0, h.u1, h.v1, -p, carp)
            enc = noche and (h.o['luz'] if 'luz' in h.o else h.luz.random() < .5) and h.luz.choice(((1.0, .80, .55, .020), (.88, .94, 1.0, .022)))
            m = max(1, int((h.u1 - h.u0) / 1.5 + .5))
            for j in range(m):
                a, e = h.u0 + (h.u1 - h.u0) * j / m + .04, h.u0 + (h.u1 - h.u0) * (j + 1) / m - .04
                pu = h.o.get('puerta', 0) == j
                v0 = h.v0 + (.06 if pu else .45)
                if enc:
                    q(B, 'emit', fr, a, v0, e, h.v1 - .06, -p + .03, enc, 'nb')
                else:
                    B.quad_uv('glass', [fr.p(a, v0, -p + .03), fr.p(e, v0, -p + .03), fr.p(e, h.v1 - .06, -p + .03), fr.p(a, h.v1 - .06, -p + .03)], [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, r.choice(VIDRIOS)), 'nb')
            if enc:
                self._enciende(fr, h, enc, 55.0, 'escaparate')
            if h.o.get('rotulo'):
                cartel(B, fr, h.o['rotulo'], (h.u0 + h.u1) / 2, h.v1 + .42, min(3.2, h.u1 - h.u0 + .3), .55 if enc else 0.0)
            if h.o.get('toldo'):
                toldo(B, fr, h.u0 - .1, h.u1 + .1, h.v1 + .14, r, colores=h.o['toldo'])

    def _zocalo(self, c, fr, u0, u1, us, S, hs):
        B, col, w = self.B, K.enf(c.zoc) if c.mat == 'mp_enfoscado' else (.7, .68, .64, 1), .022
        en = lambda u: float(np.interp(u, us, S))  # noqa: E731
        mancha = lambda u: P.suciedad(col, c.sucio * b.azar('zoc', c.id, round(fr.u0 + u, 1)).uniform(.8, 1.7))  # noqa: E731
        x = u0
        for a, e in sorted((h.u0, h.u1) for h in hs if h.v0 < en(h.u0) + c.zoc_h) + [(u1, u1)]:
            if a - x > .08:
                q = [x] + [u for u in us if x + .05 < u < a - .05] + [a]
                for s, t in zip(q, q[1:]):
                    v = [en(s) - .4, en(t) - .4, en(t) + c.zoc_h, en(s) + c.zoc_h]
                    P.degradado(B, c.mat, [fr.p(s, v[0], w), fr.p(t, v[1], w), fr.p(t, v[2], w), fr.p(s, v[3], w)], [(fr.u0 + s, v[0]), (fr.u0 + t, v[1]), (fr.u0 + t, v[2]), (fr.u0 + s, v[3])], [mancha(s), mancha(t), col, col], 'lm')
                    B.quad_uv(c.mat, [fr.p(s, v[3], w), fr.p(t, v[2], w), fr.p(t, v[2], 0), fr.p(s, v[3], 0)], [(s, 0), (t, 0), (t, w), (s, w)], col, 'vc')
            x = max(x, e)
        for h in hs:                                                               # bajo las ventanas, hasta el alféizar
            g = min(en(h.u0), en(h.u1))
            if h.tipo in 'vy' and h.v0 < en(h.u0) + c.zoc_h and h.v0 > max(en(h.u0), en(h.u1)) + .12:
                B.quad_uv(c.mat, [fr.p(h.u0, g - .4, w), fr.p(h.u1, g - .4, w), fr.p(h.u1, h.v0 - .05, w), fr.p(h.u0, h.v0 - .05, w)], [(fr.u0 + h.u0, g - .4), (fr.u0 + h.u1, g - .4), (fr.u0 + h.u1, h.v0), (fr.u0 + h.u0, h.v0)], col, 'lm')

    # ---------------------------------------------------------------- interior al que se entra
    def _cara_interior(self, c, fr, W, i, den, u0, u1, hs, g):
        t = c.interior
        f = reves(fr, W, -g)
        a, e = den[i], den[(i + 1) % len(den)]
        pu = lambda p: (p[0] - fr.O[0]) * fr.U[0] + (p[1] - fr.O[2]) * fr.U[2]  # noqa: E731
        lo, hi = pu(e) if u0 < .02 else max(u0, pu(e)) if u0 < .3 else u0, pu(a) if u1 > W - .02 else min(u1, pu(a)) if u1 > W - .3 else u1      # en las esquinas entrantes la cara de dentro es más larga
        if hi - lo < .02:
            return
        H = [(W - h.u1, h.v0, W - h.u0, h.v1) for h in hs if h.tipo in 'xy' and h.u0 > lo and h.u1 < hi]
        b.muro(self.B, t.get('mat', 'plaster'), f, W, c.y - .02, c.y + t['techo'], H, t.get('pared', (.92, .90, .86, 1)), 'lm', None, u=(W - hi, W - lo))
        P = [(W - hi, c.y - .02), (W - lo, c.y - .02), (W - lo, c.y + t['techo']), (W - hi, c.y + t['techo'])]
        col_muro(self.B, f, W, P, [(W - h.u1, h.v0, W - h.u0, h.v1) for h in hs if h.tipo == 'x' and h.u0 > lo and h.u1 < hi])

    def _interior(self, c, den):
        t, B = c.interior, self.B
        b.tapa(B, t.get('suelo', 'mp_terrazo'), [c.ring] + list(t.get('foso', ())), c.y, t.get('tinte_suelo', (1, 1, 1, 1)), 'lm', giro=t.get('giro', 0.0))
        b.tapa(B, t.get('mat', 'plaster'), [den] + list(t.get('hueco_techo', ())), c.y + t['techo'], t.get('cielo', (.95, .94, .92, 1)), 'lm', abajo=True, colision='plaster')
        x, z = [q[0] for q in den], [q[1] for q in den]
        self.ctx.audio['indoor'].append(dict(min=[round(min(x), 2), round(c.y - .1, 2), round(min(z), 2)], max=[round(max(x), 2), round(c.y + t['techo'], 2), round(max(z), 2)]))

    # ---------------------------------------------------------------- cubiertas
    def _cubierta(self, c):
        B = self.B
        if c.teja in ('cuatro', 'dos'):
            return self._teja(c)
        hoyos = list((c.azotea or {}).get('hueco', ())) if isinstance(c.azotea, dict) else []
        b.tapa(B, MAT_CUB, [c.ring] + hoyos, c.alero, c.tinte_cub, 'lm', colision='concrete' if c.azotea or c.choca else None)
        den, n = b.desplaza(c.ring, -.20, True), len(c.ring)
        fue, dem = b.desplaza(c.ring, .03, True), b.desplaza(c.ring, -.23, True)
        if c.peto < .1:
            return
        for i, fr, W, tr in c.visto:
            j = (i + 1) % n
            for u0, u1, base in tr:
                if u1 - u0 < .15:
                    continue
                s, t = 1 - u1 / W, 1 - u0 / W                                      # en el sentido del contorno
                en = lambda R: [(R[i][0] + (R[j][0] - R[i][0]) * k, R[i][1] + (R[j][1] - R[i][1]) * k) for k in (s, t)]  # noqa: E731, B023
                a, e = en(den)
                b.cinta(B, c.mat, [(a[0], c.alero - .02, a[1]), (e[0], c.alero - .02, e[1])], [(a[0], c.cima, a[1]), (e[0], c.cima, e[1])], gris(c.tinte, .9), 'vc', colision='plaster' if c.azotea else None)
                f, g = en(fue), en(dem)
                P = [(f[1][0], c.cima + .03, f[1][1]), (f[0][0], c.cima + .03, f[0][1]), (g[0][0], c.cima + .03, g[0][1]), (g[1][0], c.cima + .03, g[1][1])]
                B.quad_uv('mp_hormigon', P, [(0, 0), (u1 - u0, 0), (u1 - u0, .26), (0, .26)], (1.6, 1.55, 1.46, 1), 'vc')
                quad(B, 'mp_hormigon', fr, u0, c.cima - .03, u1, c.cima + .03, .03, (1.5, 1.45, 1.36, 1))
                if c.azotea:
                    col_quad(B, P)
        if c.teja == 'alero':                                                      # faldón corrido de teja por encima del muro, hacia fuera
            v, ca = c.vuelo, c.vuelo * c.pend
            fuera = b.desplaza(c.ring, v, True)
            con = {i for i, fr, W, tr in c.visto if tr and W >= .3 and tr[0][2] is None and (self.rumbo(fr) in c.caras or i in tuple(c.caras))}
            for i, fr, W, tr in c.visto:
                if i not in con:
                    continue
                j = (i + 1) % n
                p, q, y = fuera[i], fuera[j], c.cima - .10
                a, e = c.ring[i], c.ring[j]
                # donde la cara de al lado no lleva alero (medianera o testero), el faldón acaba a escuadra y tapado: así casa con el del vecino
                for lado, k in ((0, (i - 1) % n), (1, j)):
                    if k in con:
                        continue
                    r = e if lado else a
                    f = (r[0] + fr.W[0] * v, r[1] + fr.W[2] * v)
                    p, q = (p, f) if lado else (f, q)
                    T = [(f[0], y - ca - .1, f[1]), (f[0], y - ca, f[1]), (r[0], y, r[1]), (r[0], y - ca - .1, r[1])]
                    B.quad_uv('mp_enfoscado', T[::-1] if lado else T, [(0, 0), (0, .1), (v, ca + .1), (v, 0)][::-1 if lado else 1], (.9, .88, .84, 1), 'vc')
                P = [(q[0], y - ca, q[1]), (p[0], y - ca, p[1]), (a[0], y, a[1]), (e[0], y, e[1])]
                L = math.hypot(v, ca)
                B.quad_uv(T_TEJA, P, [(0, 0), (math.dist(p, q), 0), (math.dist(p, q), L), (0, L)], (1, .95, .9, 1), 'lm')
                B.quad_uv('mp_enfoscado', [(p[0], y - ca - .1, p[1]), (q[0], y - ca - .1, q[1]), (e[0], y - ca - .1, e[1]), (a[0], y - ca - .1, a[1])], [(0, 0), (W, 0), (W, v), (0, v)], (.85, .83, .79, 1), 'vc')
                B.quad_uv('mp_hormigon', [(q[0], y - ca - .1, q[1]), (p[0], y - ca - .1, p[1]), (p[0], y - ca, p[1]), (q[0], y - ca, q[1])], [(0, 0), (W, 0), (W, .1), (0, .1)], (1.3, 1.25, 1.15, 1), 'vc')

    def _teja(self, c):
        from . import entorno as E
        ce, d, a, h, caja_ = E._obb(c.ring)
        B, v, y = self.B, c.vuelo, c.alero
        nn = np.array([-d[1], d[0]])
        ha = h + v
        alto = ha * c.pend * 1.05
        r = b.azar('teja', c.id)
        E_v, A_ = v, a + v
        cuatro = c.teja == 'cuatro'
        q = max(.05, A_ - ha) if cuatro else A_
        en = lambda s, t, yy: (float(ce[0] + d[0] * s + nn[0] * t), yy, float(ce[1] + d[1] * s + nn[1] * t))  # noqa: E731
        tinte = r.choice(((.86, .84, .84, 1), (.78, .76, .76, 1), (.92, .86, .82, 1)))
        f = math.hypot(ha, alto)
        for k in (1, -1):
            E._cara(B, T_TEJA, [en(-A_ * k, ha * k, y), en(A_ * k, ha * k, y), en(q * k, 0, y + alto), en(-q * k, 0, y + alto)], [(0, 0), (2 * A_, 0), (A_ + q, f), (A_ - q, f)], tinte, 'lm', arriba=True)
            if cuatro:
                E._cara(B, T_TEJA, [en(A_ * k, ha * k, y), en(A_ * k, -ha * k, y), en(q * k, 0, y + alto)], [(0, 0), (2 * ha, 0), (ha, math.hypot(A_ - q, alto))], tinte, 'lm', arriba=True)
            else:
                E._cara(B, c.mat, [en((A_ - v) * k, h * k, y - .05), en((A_ - v) * k, -h * k, y - .05), en((A_ - v) * k, 0, y + alto * .97)], [(0, 0), (2 * h, 0), (h, alto)], c.tinte, 'lm', hacia=(d[0] * k, d[1] * k))
        e = [en(-A_, -ha, y), en(A_, -ha, y), en(A_, ha, y), en(-A_, ha, y)]
        for i in range(4):
            p, s = e[i], e[(i + 1) % 4]
            L = math.dist(p, s)
            m = ((p[0] + s[0]) / 2 - ce[0], (p[2] + s[2]) / 2 - ce[1])
            E._cara(B, 'mp_hormigon', [(p[0], y - .13, p[2]), (s[0], y - .13, s[2]), (s[0], y + .01, s[2]), (p[0], y + .01, p[2])], [(0, 0), (L, 0), (L, .14), (0, .14)], (1.4, 1.35, 1.25, 1), 'vc', hacia=m)
        E._cara(B, 'mp_enfoscado', [(p[0], y - .13, p[2]) for p in e], [(p[0], p[2]) for p in e], (.8, .78, .74, 1), 'vc', arriba=False)
        if b.area(c.ring) / caja_ < .97:
            b.tapa(B, MAT_CUB, [c.ring], y - .02, c.tinte_cub, 'lm')
        if c.choca:
            P = [en(-A_, -ha, y), en(A_, -ha, y), en(A_, ha, y), en(-A_, ha, y), en(-q, 0, y + alto), en(q, 0, y + alto)]
            b.col_tris(B, P, [(0, 1, 5), (0, 5, 4), (2, 3, 4), (2, 4, 5), (1, 2, 5), (3, 0, 4)], 'tile')
        del E_v

    # ---------------------------------------------------------------- cuerpos abiertos
    def _terrazas(self, c):
        """Bandeja de terrazas: una losa por planta con su antepecho. pb/piso marcan las alturas; peto, el antepecho."""
        B = self.B
        pet = c.peto if c.peto > .6 else 1.0
        den = b.desplaza(c.ring, -.10, True)
        for pl in range(c.n + 1):
            y = c.y + (0 if pl == 0 else c.pb + (pl - 1) * c.piso)
            if y > c.alero + .3:
                break
            if pl:
                b.tapa(B, 'mp_hormigon', [c.ring], y - .20, (1.35, 1.32, 1.25, 1), 'lm', abajo=True, colision='concrete' if pl == 1 else None)
            b.tapa(B, 'mp_terrazo' if pl == 0 else 'mp_hormigon', [c.ring], y + (.02 if pl == 0 else 0), (.95, .92, .88, 1) if pl == 0 else (1.4, 1.3, 1.2, 1), 'lm')
            ultimo = y + c.piso > c.alero + .3
            for i in range(len(c.ring)):
                fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
                if i in c.quita:
                    continue
                tr = self.tramos(NS(id=c.id, cima=1e6, bb=c.bb), fr, W) if W > .12 else []
                for h in c.extra if pl == 0 else ():                               # salidas a la calle: (punto, 'x', ancho, …)
                    ia, u = self.cerca(c, h[0])
                    if ia == i:
                        a, e = u - h[2] / 2, u + h[2] / 2
                        g = min(self.suelo(*[fr.p(v, 0, .2)[k] for k in (0, 2)]) for v in (a, e))
                        quad(B, c.mat, fr, a, g - .4, e, y + .02, 0, c.tinte, 'lm')
                        tr = [t for u0, u1, ba in tr for t in ((u0, min(u1, a), ba), (max(u0, e), u1, ba)) if t[1] - t[0] > .05]
                for u0, u1, base in tr:
                    if base is not None and base > y + .3 or any(b.dentro((fr.p((u0 + u1) / 2, 0, .2)[0], fr.p((u0 + u1) / 2, 0, .2)[2]), o.ring) and o.cima > y + 1 for o in self.cuerpos if o is not c):
                        continue
                    if pl == 0:
                        g = min(self.suelo(*[fr.p(u, 0, .2)[k] for k in (0, 2)]) for u in (u0, u1))
                        quad(B, c.mat, fr, u0, g - .4, u1, y + .02, 0, c.tinte, 'lm')
                    else:
                        quad(B, c.mat, fr, u0, y - .20, u1, y, 0, c.tinte)
                    if ultimo and pl:
                        continue
                    quad(B, c.mat, fr, u0, y, u1, y + pet, 0, c.tinte, 'lm')
                    f = reves(fr, W, -.10)
                    quad(B, c.mat, f, W - u1, y, W - u0, y + pet, 0, gris(c.tinte, .95), 'lm')
                    P = [fr.p(u0, y + pet, .02), fr.p(u1, y + pet, .02), fr.p(u1, y + pet, -.12), fr.p(u0, y + pet, -.12)]
                    B.quad_uv('mp_hormigon', P, [(u0, 0), (u1, 0), (u1, .14), (u0, .14)], (1.5, 1.46, 1.4, 1), 'vc')
                    if pl == 0:
                        col_quad(B, [fr.p(u0, y - 1, -.05), fr.p(u1, y - 1, -.05), fr.p(u1, y + pet, -.05), fr.p(u0, y + pet, -.05)], 'plaster')
        del den

    def _techado(self, c):
        """Porche o pérgola: cubierta sobre pies derechos, abierto por los lados."""
        B = self.B
        y, g = c.alero, .12
        den = b.desplaza(c.ring, -.18, True)
        b.tapa(B, 'mp_losa', [c.ring], lambda x, z: self.ctx.suelo(x, z), (.95, .92, .88, 1), 'lm', paso=1.5)
        chapa = c.mat == T_CHAPA
        b.tapa(B, c.mat, [c.ring], y, c.tinte, 'lm', colision='metal' if c.choca else None)
        b.tapa(B, c.mat, [c.ring], y - g, gris(c.tinte, .8), 'lm', abajo=True, colision='metal' if c.choca else None)
        for i in range(len(c.ring)):
            fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
            quad(B, 'mp_metal_pintado' if chapa else c.mat, fr, 0, y - g, W, y, 0, K.pint('#8f9598') if chapa else c.tinte)
        P, L = [], sum(math.dist(p, q) for p, q in zip(den, den[1:] + den[:1]))
        for p, q in zip(den, den[1:] + den[:1]):
            m = max(1, int(math.dist(p, q) / 4.2 + .4))
            P += [(p[0] + (q[0] - p[0]) * k / m, p[1] + (q[1] - p[1]) * k / m) for k in range(m)]
        for x, z in P:
            if any(o is not c and o.tapa and b.dentro((x, z), o.ring) for o in self.cuerpos):
                continue
            s = self.suelo(x, z)
            B.obox('mp_metal_pintado', (x, s - .1, z), (.10, y - g - s + .1, .10), 0.0, K.pint(c.carp), 'vc', 'frlk')
            B.collider_obox([round(x, 3), round(s - .1, 3), round(z, 3)], [.12, round(y - g - s + .1, 3), .12], 0.0, 'metal')
        del L


def balcones(O, c, cara, tramos, pisos, vuelo=1.15, pared=None, canto=None, tipo='macizo', alto=1.0):
    """Losas voladas con antepecho en una cara de un cuerpo: tramos [(u0, u1)] y pisos [1, 2, …]. tipo: 'macizo' o 'chapa' (antepecho de
    chapa de color entre losas blancas)."""
    B = O.B
    i, _ = O.cerca(c, cara) if isinstance(cara, tuple) else (O.arista(c, cara), 0)
    fr, W = b.marco(c.ring[i], c.ring[(i + 1) % len(c.ring)])
    pared = pared or c.tinte
    canto = canto or (1.5, 1.47, 1.4, 1)
    mat = 'mp_metal_pintado' if tipo == 'chapa' else c.mat
    for pl in pisos:
        y = c.y + c.pb + (pl - 1) * c.piso
        for u0, u1 in tramos:
            u0, u1 = (W + u0 if u0 < 0 else u0), (W + u1 if u1 <= 0 else u1)
            m = max(1, int((u1 - u0) / 8 + .5))
            for k in range(m):
                a, e = u0 + (u1 - u0) * k / m, u0 + (u1 - u0) * (k + 1) / m
                B.box_frame('mp_hormigon', fr, a, e, y - .18, y, 0, vuelo, canto, 'lm', 'ftb' + ('l' if k == 0 else '') + ('r' if k == m - 1 else ''))
                B.box_frame(mat, fr, a, e, y + (.06 if tipo == 'chapa' else 0), y + alto, vuelo - .10, vuelo - .02, pared, 'lm', 'ftk')
            for a, e, f in ((u0 + .02, u0 + .10, 'lr'), (u1 - .10, u1 - .02, 'lr')):
                B.box_frame(mat, fr, a, e, y + (.06 if tipo == 'chapa' else 0), y + alto, 0, vuelo - .10, pared, 'vc', f + 't')


def aires(O, pts, y, choca=False):
    for k, (x, z, yaw) in enumerate(pts):
        O.ctx.prop('ac_unit_01', x, z, yaw, y=y)
        if choca:
            O.B.collider_obox([x, y, z], [1.0, .95, .45], yaw, 'metal')


# ------------------------------------------------------------------------------------------------ luz de interiores
def luminarias(B, ctx, pts, y, K_=4000, lumenes=3200, tipo='local', largo=1.2, eje=(1, 0), brillo=.30):
    """Regletas en el techo (y) y su luz horneada."""
    for x, z in pts:
        a = math.atan2(-eje[1], eje[0])
        B.obox('mp_metal_pintado', (x, y - .07, z), (largo, .07, .16), a, (.95, .95, .93, 1), 'vc', 'frlk')
        c = (1.0, .95, .88) if K_ < 4500 else (.93, .97, 1.0)
        if K_ < 3200:
            c = (1.0, .82, .58)
        B.obox('emit', (x, y - .075, z), (largo - .04, .005, .12), a, (*c, brillo if ctx.noche else .03), 'nb', 'b')
        if ctx.noche or tipo != 'bar':
            F.interior(ctx, (x, y - .25, z), tipo, lumenes, K_)
