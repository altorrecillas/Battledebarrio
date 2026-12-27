"""El lado este vestido: farmacia, bloque turquesa con su escalera, callejón, horno de pan y las casas con jardín.

Detalle por encima de pz_edif_este.py y pz_edif_avenida.py: nada de aquí choca en un paso, abre una línea de vista ni añade coberturas. Macetas, cajas
y aparatos son piezas sueltas del catálogo. Los nombres son inventados.
"""
import math

import fotometria as F
from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_edif_este as E
from . import pz_paleta as P
from . import pz_viste as V
from .pz_v_sur import _emit, rotulo_luz

ALU, VERDE, INOX = '#c3c7c8', '#2f7f56', '#b9bfc0'
PAN = ('#b9793a', '#a5652c', '#c98f4e', '#8f5526', '#d2a566')
NOGAL = (.95, .68, .5, 1)


def _super():
    from .pz_v_super import genero
    return genero


def cerco(B, fr, h, col=ALU, g=.06, fuera=.03, fondo=-.12):
    """Marco de aluminio o de madera de un hueco de tienda."""
    c = K.liso(col, .4)
    for u0, u1, v0, v1 in ((h.u0 - g, h.u0, h.v0, h.v1 + g), (h.u1, h.u1 + g, h.v0, h.v1 + g), (h.u0, h.u1, h.v1, h.v1 + g)):
        B.box_frame('flat', fr, u0, u1, v0, v1, fondo, fuera, c, 'vc', 'frltb')


def calado(B, ctx, fr, u0, u1, v0, v1, w=.16, clave=0, paso=.36, luz=.05):
    """Frente de chapa blanca calada con celdas de panal torcido, y detrás un fondo turquesa encendido."""
    r = b.azar('calado', clave)
    mat, col, modo = _emit(ctx, (.12, .72, .78), luz)
    n = max(1, int((u1 - u0) / 1.2 + .5))
    for i in range(n):
        C.quad(B, mat, fr, u0 + (u1 - u0) * i / n, v0, u0 + (u1 - u0) * (i + 1) / n, v1, .03, col, modo)
    c = K.liso('#eceae4', .45)
    for a, e, y0, y1 in ((u0 - .05, u1 + .05, v0 - .05, v0), (u0 - .05, u1 + .05, v1, v1 + .05), (u0 - .05, u0, v0, v1), (u1, u1 + .05, v0, v1)):
        B.box_frame('flat', fr, a, e, y0, y1, 0, w + .01, c, 'vc', 'frltb')
    nx, ny = int((u1 - u0) / paso + .5), max(2, int((v1 - v0) / (paso * .87) + .5))
    dx, dy = (u1 - u0) / nx, (v1 - v0) / ny
    pt = {}

    def q(i, j):                                              # vértices de un panal: dos por columna, movidos al azar y pegados al marco
        if (i, j) not in pt:
            y = v0 + dy * j + (dy * .17 if (i + j) % 2 else -dy * .17)
            borde = i in (0, 2 * nx) or j in (0, ny)
            pt[i, j] = (u0 + dx * i / 2 + (0 if borde else r.uniform(-.045, .045)), min(v1, max(v0, y + (0 if borde else r.uniform(-.03, .03)))))
        return pt[i, j]
    L = [(q(i, j), q(i + 1, j)) for j in range(ny + 1) for i in range(2 * nx)] + [(q(i, j), q(i, j + 1)) for j in range(ny) for i in range(2 * nx + 1) if (i + j) % 2]
    for a, e in L:
        d = math.dist(a, e)
        if d < .02:
            continue
        g = r.uniform(.016, .030)
        t = ((e[0] - a[0]) / d, (e[1] - a[1]) / d)
        o = (-t[1] * g, t[0] * g)
        a, e = (a[0] - t[0] * g * .5, a[1] - t[1] * g * .5), (e[0] + t[0] * g * .5, e[1] + t[1] * g * .5)
        P4 = [(a[0] - o[0], a[1] - o[1]), (e[0] - o[0], e[1] - o[1]), (e[0] + o[0], e[1] + o[1]), (a[0] + o[0], a[1] + o[1])]
        P4 = [(min(u1, max(u0, x)), min(v1, max(v0, y))) for x, y in P4]
        B.quad_uv('flat', [fr.p(x, y, w) for x, y in P4], P4, c, 'vc')
    if ctx.noche:
        F.rotulo(ctx, fr.p((u0 + u1) / 2, (v0 + v1) / 2, w + .05), fr.W, u1 - u0, v1 - v0, col=(.25, .95, 1.0), luminancia=70)


def balda(B, f, u0, u1, v, d, col='#e9ecea'):
    B.box_frame('flat', f, u0, u1, v - .02, v, 0, d, K.liso(col, .4), 'vc', 'ftb')


def capsas(B, f, u0, u1, v, d, r, paso=1.0, dorso=''):
    """Cajas en fila sobre una balda: cada caja con su cara, su canto y su etiqueta. dorso='k': también por detrás, si se ven desde los dos lados."""
    x = u0 + .02
    paleta = ('#dfe8e4', '#3f8f6a', '#e8e4da', '#4a7fae', '#c9574a', '#e3c25a', '#cfe0e6', '#7a5fa0')
    while x < u1 - .05:
        k = r.choice(paleta)
        m = r.randint(1, 4)
        w, h = r.uniform(.05, .11), r.uniform(.09, .20)
        e = r.uniform(0, .02)
        m = min(m, int((u1 - .01 - x) / w))
        for i in range(m):                                     # los costados, solo en las puntas del grupo
            B.box_frame('flat', f, x, x + w - .004, v, v + h, d - .11 - e, d - .02 - e, K.liso(k, .5), 'vc', 'ft' + dorso + ('l' if i == 0 else '') + ('r' if i == m - 1 else ''))
            B.box_frame('flat', f, x + .006, x + w - .012, v + h * .45, v + h * .72, d - .02 - e, d - .018 - e, K.liso('#f2f0ea' if k not in ('#dfe8e4', '#e8e4da') else '#3f8f6a', .5), 'vc', 'f')
            x += w
        x += r.choice((0, 0, .03, .08)) * paso


CARTON = '#a98050'


def caixa(B, q, u0, u1, v0, v1, w0, w1, r, caras='frlkt'):
    """Caja de cartón con su cinta y su rótulo impreso por delante y por detrás."""
    k = r.uniform(.72, 1.0)
    B.box_frame('flat', q, u0, u1, v0, v1, w0, w1, C.gris(K.liso(CARTON, .85), k), 'vc', ''.join(c for c in caras if c in 'rlt'))
    S = _super()
    for c, f, a, e, w in (('f', q, u0, u1, w1), ('k', C.reves(q, 0), -u1, -u0, -w0)):
        if c in caras:
            S(B, 'caixa_gregal', f, a, e, v0, v1, w, .62 * k, .85, parte=(0, 0, 1, .44) if r.random() < .6 else (0, .45, 1, .56))       # sin la marca del súper: es la farmacia


def almacen(B, q, L, d, h, r, niveles=4):
    """Estantería metálica de almacén centrada en q (u a lo largo), llena de cajas de cartón por las dos caras."""
    c = K.liso('#7f8a90', .45)
    for u in (-L / 2, 0, L / 2):
        for w in (-d / 2, d / 2):
            B.box_frame('flat', q, u - .02, u + .02, 0, h, w - .02, w + .02, c, 'vc', 'frlk')
    for n in range(niveles):
        v = .10 + (h - .10) * n / niveles
        B.box_frame('flat', q, -L / 2, L / 2, v - .035, v, -d / 2, d / 2, c, 'vc', 'fktb')
        u, alto = -L / 2 + .04, (h - .10) / niveles - .05
        while u < L / 2 - .25:
            an, al = r.uniform(.26, .46), alto * r.uniform(.55, .96)
            an = min(an, L / 2 - .03 - u)
            if r.random() < .88:
                caixa(B, q, u, u + an - .015, v, v + al, -d / 2 + r.uniform(.0, .06), d / 2 - r.uniform(.0, .06), r)
            u += an


def pila(B, q, L, d, h, n, r):
    """Pila maciza de cajas (n = a lo largo, a lo alto, a lo ancho) del tamaño de su choque."""
    for i in range(n[0]):
        for j in range(n[1]):
            for k in range(n[2]):
                g = r.uniform(.0, .025)
                caixa(B, q, -L / 2 + L * i / n[0] + g, -L / 2 + L * (i + 1) / n[0] - .008, h * j / n[1], h * (j + 1) / n[1], -d / 2 + d * k / n[2] + g, -d / 2 + d * (k + 1) / n[2] - .008, r)


# ================================================================== farmacia
def farmacia(O):
    B, ctx, y = O.B, O.ctx, E.PISO_F
    c = V.cuerpo(O, E.FARMACIA + '_part1')
    V.fachada(O, c, cornisa=2, cornisa_col='#f1f0ea', recerco=None, toldos=0, macetas=0, aires=0, contador=True, bajante_col='#dcdcd6', clave='farm', manchas=.8)
    P_ = {i: V.pano(O, c, p) for i, p in enumerate(((64.0, -36.2), (74.2, -38.8), (84.3, -29.7), (66.2, -39.1), (67.1, -40.1)))}
    r = b.azar('farmacia_v', 1)
    U, W = (.969, .2475), (-.2475, .969)
    en = lambda s, t: (67.65 + U[0] * s + W[0] * t, -40.50 + U[1] * s + W[1] * t)  # noqa: E731
    fu = lambda s, t, d=U: C.marco_xz(en(s, t), d, y)  # noqa: E731
    for o in P_.values():                                      # zócalo de piedra pulida
        V.faja(B, o, 0, (.42, .54, .50, 1), 'mp_terrazo', .03, v=y + .50, remate='#dfe3e0')
    for k in (0, 1):                                           # escaparates: marco, género en baldas de vidrio y luz
        o = P_[k]
        for h in o.H:
            if h.tipo in 'xy':
                cerco(B, o.fr, h, '#dfe3e1' if h.tipo == 'y' else VERDE)
            if h.tipo != 'y':
                continue
            f = o.fr.sub(0, 0, -.62)
            B.box_frame('flat', f, h.u0, h.u1, h.v0 - .30, h.v0 + .02, 0, .42, K.liso('#e6eae7', .45), 'vc', 'frlt')
            for j, v in enumerate((h.v0 + .02, h.v0 + .48, h.v0 + .90)):
                if j:
                    B.box_frame('shopglass', f, h.u0 + .03, h.u1 - .03, v - .008, v, .02, .30, (1, 1, 1, .1), 'vc', 'fkt')
                capsas(B, f, h.u0 + .06, h.u1 - .06, v, .30, r, 2.5, 'k')
            um = (h.u0 + h.u1) / 2
            if h.u1 - h.u0 > 2:
                K.rotulo(B, 'oferta_0', o.fr, h.u0 + .42, h.v1 - .42, -.09, .55, .62, dorso=False)
                V.letras(B, 'CREMES SOLARS -20 %', o.fr.sub(um - .55, h.v1 - .22, -.07), .13, .004, '#f4f6f2', 'gotica', 0, ancho=1.6)
            if ctx.noche:
                F.escaparate(ctx, o.fr.p(um, (h.v0 + h.v1) / 2, .02), o.fr.W, h.u1 - h.u0, h.v1 - h.v0, 4300, 120)
    o = P_[0]                                                  # rótulo: la franja verde, encendida, y toldo corto
    fr, L = o.fr, o.W
    mat, col, modo = _emit(ctx, (.02, .36, .14), .030)
    for i in range(6):
        C.quad(B, mat, fr, .36 + (L - .72) * i / 6, y + 2.80, .36 + (L - .72) * (i + 1) / 6, y + 3.40, .124, col, modo)
    V.letras(B, 'FARMÀCIA', fr.sub(L / 2 - 1.55, y + 2.92, .130), .38, 0, (.92, 1.0, .94, .12 if ctx.noche else 0.0), ancho=3.1, mat='emit' if ctx.noche else 'flat')
    if ctx.noche:
        F.rotulo(ctx, fr.p(L / 2, y + 3.1, .2), fr.W, L - .8, .6, col=(.35, 1.0, .55), luminancia=130)
    h = next(h for h in o.H if h.tipo == 'x')
    for u, n in ((h.u1 + .24, 'orari'), ((h.u0 + h.u1) / 2, 'obert')):
        K.rotulo(B, n, fr, u, y + (1.55 if n == 'orari' else 2.45), .012 if n == 'orari' else -.05, dorso=False)
    k = P_[1]                                                  # lateral: cartel del atlas, persiana de la cochera, cámara
    calado(B, ctx, k.fr, 10.2, 18.0, y + 2.72, y + 3.92, clave=1)
    C.cartel(B, k.fr.sub(0, 0, .17), 'f_farmacia', 14.1, y + 3.32, 3.6, .14)
    for u in (4.6, 9.6):
        V.aplique(O, k.fr, u, y + 2.55, 0, 460, 3000, 'tortuga')
    K.calca(B, 'pintada_b', k.fr, 2.3, y + 1.25, -.14, 1.9, 1.0, .8, trozo=0)
    K.rotulo(B, 'camera', k.fr, 6.2, y + 1.7, .01, dorso=False)
    for u, n in ((5.35, 'full_a'), (9.4, 'revetlla'), (9.95, 'havaneres')):
        K.calca(B, n, k.fr, u, y + 1.45, .005, trozo=0, giro=r.uniform(-.04, .04))
    V.aplique(O, P_[2].fr, 7.0, y + 2.4, 0, 460, 3000, 'tortuga')
    # dentro: suelo, estanterías de pared con cajoneras, góndolas llenas, mostrador, cartel y puestos
    est = C.marco_xz(en(E.REBOTICA - .49, 3.4), W, y)          # estantería grande detrás del mostrador, hacia la puerta
    est = Frame(est.O, (W[0], 0, W[1]), (0, 1, 0), (-U[0], 0, -U[1]))
    for v in (.30, .68, 1.04, 1.40, 1.76):
        balda(B, est, .04, 4.36, v, .13)
        capsas(B, est, .06, 4.34, v, .15, r)
    B.box_frame('flat', est, -.02, 4.42, 2.12, 2.40, -.02, .22, K.liso(VERDE, .45), 'vc', 'frltb')
    V.letras(B, 'DERMO · INFANTIL · SOLARS · ORTOPÈDIA', est.sub(.25, 2.20, .22), .13, .004, '#f4f6f2', 'gotica', 0, ancho=3.9)
    for s, t, L_, h_, d in ((1.4, 4.4, 1.6, 1.45, .5), (1.6, 7.4, 1.8, 1.45, .5)):      # góndolas: baldas llenas por las dos caras
        q = fu(s, t)
        for g in (q.sub(-L_ / 2, 0, d / 2), C.reves(q, 0, -d / 2).sub(-L_ / 2, 0, 0)):
            B.box_frame('mp_chapa', g, .02, L_ - .02, .02, h_, .0, .012, K.pint('#dfe6e2'), 'lm', 'f')
            B.box_frame('flat', g, 0, L_, 0, .12, 0, .14, K.liso(VERDE, .45), 'vc', 'frlt')
            for v in (.16, .52, .86, 1.18):
                balda(B, g, .02, L_ - .02, v, .10)
                capsas(B, g, .04, L_ - .04, v, .12, r)
        for u, fuera, dentro in ((-L_ / 2 - .02, 'l', 'r'), (L_ / 2, 'r', 'l')):       # costados: la cara de dentro, con luz de mapa (por vértice, los rincones salen negros)
            B.box_frame('flat', q, u, u + .02, 0, h_ + .02, -d / 2 - .13, d / 2 + .13, K.liso('#eef1ee', .45), 'vc', 'fkt' + fuera)
            B.box_frame('mp_chapa', q, u, u + .02, 0, h_ + .02, -d / 2 - .13, d / 2 + .13, K.pint('#eef1ee'), 'lm', dentro)
        g = q.sub(-L_ / 2, h_, 0)
        B.box_frame('flat', g, 0, L_, 0, .22, -.02, .02, K.liso(VERDE, .45), 'vc', 'frlkt')
        V.letras(B, 'PROTECCIÓ SOLAR' if t < 5 else 'HIGIENE', g.sub(.2, .06, .021), .10, .003, '#f4f6f2', 'gotica', 0, ancho=1.1)
    m = Frame(fu(5.9, 5.6).p(-.36, 0, -2.6), (W[0], 0, W[1]), (0, 1, 0), (-U[0], 0, -U[1]))              # frente del mostrador, hacia la sala
    for i in range(4):
        B.box_frame('flat', m, .10 + 1.28 * i, 1.26 + 1.28 * i, .14, .92, 0, .018, K.liso('#dfe6e2', .45), 'vc', 'frltb')
    V.letras(B, 'FARMÀCIA', m.sub(1.75, .42, .02), .26, .012, VERDE, 'gotica', 0, ancho=1.7)
    for i, u in enumerate((.8, 2.5, 4.2)):                     # pantallas, terminal y expositores
        q = m.sub(u, 1.10, -.35)
        B.box_frame('flat', q, -.20, .20, .10, .40, -.02, .015, (.02, .02, .022, .35), 'vc', 'frltk')
        P.ventana(B, C.reves(q, 0, -.021), -.18, .12, .18, .38, .002, 'tele', .10, clave=i)
        B.box_frame('flat', q, -.03, .03, 0, .10, -.02, .0, (.05, .05, .05, .4), 'vc', 'frlk')
        B.box_frame('flat', q, .38, .50, 0, .05, .02, .20, (.05, .05, .055, .4), 'vc', 'frltk')
        capsas(B, m.sub(u - .55, 1.10, -.22), 0, .30, 0, .14, r, 1, 'k')
    for s, t in ((3.2, 1.0), (3.2, 10.6)):                     # estantes en las paredes largas
        d = 1 if t < 5 else -1
        q = Frame((en(s - 1.4 * d, t - .72 * d)[0], y, en(s - 1.4 * d, t - .72 * d)[1]), (U[0] * d, 0, U[1] * d), (0, 1, 0), (W[0] * d, 0, W[1] * d))
        if t > 5:
            for v in (.75, 1.12, 1.50, 1.86):
                balda(B, q, 0, 2.8, v, .24)
                capsas(B, q, .02, 2.78, v, .24, r)
            B.box_frame('flat', q, -.03, 2.83, 0, .70, 0, .26, K.liso('#dfe3e1', .45), 'vc', 'frlt')
            for i in range(4):
                B.box_frame('flat', q, .03 + .70 * i, .70 + .70 * i, .06, .64, .26, .272, K.liso('#cfd6d3', .4), 'vc', 'frltb')
    rebotica = C.marco_xz(en(13.7, 5.6), W, y)       # la trastienda: estanterías de almacén y pilas de cajas en vez de bloques lisos
    almacen(B, rebotica, 3.4, .5, 2.1, r)
    almacen(B, fu(12.0, 10.9), 2.2, .5, 2.1, r)
    pila(B, fu(16.9, 1.2), 1.4, 1.0, 1.05, (3, 2, 2), r)
    pila(B, fu(16.6, 10.5), 1.8, .8, .95, (4, 2, 2), r)
    for i in range(6):                                         # líneas en el suelo y publicidad
        q = en(4.3, 3.3 + .8 * i)
        B.obox('flat', (q[0], y + .002, q[1]), (.42, .002, .05), math.atan2(-U[1], U[0]), K.liso('#3f8f6a', .5), 'vc', 't')
    if ctx.noche:
        F.interior(ctx, (*en(4.0, 5.6)[:1], y + 2.7, en(4.0, 5.6)[1]), 'local', 1500, 4300)
    # chalets pegados
    com = dict(recerco='#f6f0e2', reja='#2b2420', bajante_col='#b9a88c', aires=.12, toldos=0, macetas=.25, contador=True, manchas=1.1)
    V.fachada(O, V.cuerpo(O, E.FARMACIA + '_part1c'), cornisa=2, cornisa_col='#f0e8d8', puerta_col='#3f5a4c', marquesina=True, clave='chalet_c', **com)
    V.fachada(O, V.cuerpo(O, E.FARMACIA + '_part2'), cornisa=0, clave='chalet_2', **com)
    V.fachada(O, V.cuerpo(O, E.FARMACIA + '_part3'), canalon='#b9a88c', clave='chalet_3', antenas=1, tendederos=.3, **com)
    V.fachada(O, V.cuerpo(O, E.FARMACIA + '_part4'), cornisa=1, clave='chalet_4', **{**com, 'reja': '#dcdcd6'})


# ================================================================== bloque turquesa
def turquesa(O):
    B, ctx = O.B, O.ctx
    R = E.TURQUESA
    T = lambda k: V.cuerpo(O, f'{R}_part{k}')  # noqa: E731
    cla = ('#dcdcd6', '#dcdcd6')
    for k, caras in ((18, [(93.3, -24), (92.8, -31.6), (99, -32.5)]), (20, [(90.5, -8), (92.5, -16)]), (21, [(86.0, 9.5), (87.9, 1.8), (88, 15.9)]), (23, [(88.4, 27.0), (98.2, 7.3), (91, 31.6)]), (6, [(93.5, 34.1), (91.3, 32.5)])):
        V.fachada(O, T(k), cornisa=1, cornisa_col='#f2f1ea', imposta='#f2f1ea' if k in (21,) else None, aires=.10, toldos=.10, toldo_col=cla if k % 2 else ('#4a8a96', '#4a8a96'), reja='#dcdcd6', rejas=.9, bajante_col='#dcdcd6', macetas=.05, tendederos=.10,
                  solo=caras, clave=('turq', k), antenas=1, puertas=False, contador=k in (20, 21))
    for k in (18, 20, 21, 23):                                 # el mismo zócalo del callejón alrededor de todo el bloque
        c = T(k)
        for o in V.panos(O, c):
            if o.W > .3 and min(o.fr.p(0, 0, 0)[0], o.fr.p(o.W, 0, 0)[0]) < 97.5:
                V.faja(B, o, 0, K.enf('#4f97a2'), 'mp_enfoscado', .03, v=c.y + .94, remate='#efe9da', trozo=1.8)
    for q, p, us in ((18, (93.2, -24), [(.45, 6.0), (6.5, -.45)]), (20, (90.5, -8), [(.45, 6.0), (6.5, -.45)]), (21, (86.0, 9.5), [(.5, -.4)]), (21, (87.9, 1.8), [(.4, -.4)]), (23, (88.4, 27.0), [(.4, -.4)])):
        c = T(q)
        o = V.pano(O, c, p)
        for pl in (1, 2, 3, 4):
            y = c.y + c.pb + (pl - 1) * c.piso
            for k, (a, e) in enumerate(us):
                a, e = (o.W + a if a < 0 else a), (o.W + e if e <= 0 else e)
                V.balcon(O, o.fr, a, e, y, 1.10, 1.0, ('turq', q, round(p[1]), pl, k), 2.74, divide=True, vida=1.0 if pl < 3 else .55, toldos=.55, colores=r_toldo(q, pl, k))
    _horno_calle(O, T(3))
    _escalera(O, T(21), T(7))
    _callejon(O, T(3), T(7), T(21))


def r_toldo(q, pl, k):
    return b.azar('toldo_t', q, pl, k).choice((('#4a8a96', '#4a8a96'), ('#4a8a96', '#dcdcd6'), ('#c9bfa6', '#c9bfa6'), ('#4a6a85', '#dcdcd6')))


def _et(e, t):
    return E._et(e, t)


def _escalera(O, d, bajo):
    """La escalera abierta: zócalo de azulejo, números de planta, buzones, contadores, lámparas de verdad y puertas al fondo."""
    B, ctx = O.B, O.ctx
    o = V.pano(O, d, (87.6, 15.9))                             # pared del cuerpo, al norte del hueco; u crece hacia el este
    fr = o.fr
    p = fr.p(0, 0, 0)
    e0 = (p[0] - E.E_O[0]) * E.E_E[0] + (p[2] - E.E_O[1]) * E.E_E[1]                     # a qué e de la escalera cae u = 0
    ue = lambda e: e - e0  # noqa: E731
    for k, y in enumerate((E.E_Y[0], E.E_Y[1], E.E_Y[2])):
        for i in range(3):
            C.quad(B, 'mp_azulejo', fr, max(.05, ue(.3)) + .9 * i, y + .0, min(ue(3.0), max(.05, ue(.3)) + .9 * (i + 1)), y + 1.15, .012, P.tinte('mp_azulejo', '#7fb3ba'))
        B.box_frame('mp_azulejo', fr, max(.05, ue(.3)), ue(3.0), y + 1.15, y + 1.21, 0, .02, P.tinte('mp_azulejo', '#2f7c8c'), 'vc', 'frt')
        V.letras(B, ('PB', '1', '2')[k], fr.sub(ue(1.95), y + 1.45, 0), .42, .012, '#2f7c8c', 'gotica', .004)
        if k == 0:
            K.rotulo(B, 'bustia', fr, ue(1.05), y + 1.60, .06, dorso=False)
        else:
            q = fr.p(ue(1.0), y, .28)
            V.maceta(O, q[0], y, q[2], ('esc', k), .52)
            K.rotulo(B, 'extintor', fr, ue(2.65), y + 1.75, .012, dorso=False)
    # pared del fondo del pasillo y puertas de los pisos
    for k, y in enumerate(E.E_Y[1:]):
        q = Frame((_et(6.80, 4.62)[0], y, _et(6.80, 4.62)[1]), (E.E_T[0] * -1, 0, E.E_T[1] * -1), (0, 1, 0), (-E.E_E[0], 0, -E.E_E[1]))
        col, osc = K.pint('#7a4a32'), K.pint('#54321f')
        for a, e_, v0, v1 in ((.10, .42, .16, .80), (.53, .85, .16, .80), (.10, .42, 1.0, 1.88), (.53, .85, 1.0, 1.88)):
            B.box_frame('mp_chapa', q, a, e_, v0, v1, .0, .02, col, 'vc', 'frltb')
        for a, e_, v0, v1 in ((-.07, 0, 0, 2.14), (.95, 1.02, 0, 2.14), (-.07, 1.02, 2.08, 2.15)):
            B.box_frame('mp_chapa', q, a, e_, v0, v1, -.03, .035, osc, 'vc', 'frltb')
        B.cylinder('flat', q.p(.12, 1.02, .02), .026, .05, 7, K.liso('#c9a04c', .25), 'vc', (False, True), axis=q.W)
        B.box_frame('mp_lona', q, .08, .88, .004, .018, .10, .60, P.tinte('mp_lona', '#6d4a38', 1, 0.0), 'vc', 'ftrl')
    # tubos y luces con pantalla: la que había queda dentro
    for k, y in enumerate((E.E_Y[1] - .18, E.E_Y[2] - .18, E.E_CUB)):
        x, z = _et(1.5, 2.6)
        B.cylinder('flat', (x, y - .10, z), .23, .10, 14, K.liso('#d9d6cd', .4), 'vc', (False, True))
        a, e = _et(1.5, 2.6), _et(1.5, .05)
        B.tube('flat', [(a[0], y - .02, a[1]), (e[0], y - .02, e[1]), (e[0], y - 1.6, e[1])], .012, seg=4, color=K.liso('#b9b6ad', .5))
    A, Z = E.HUECO[0], E.HUECO[4]
    f, W = b.marco(A, Z) if b.marco(A, Z)[0].W[0] < 0 else b.marco(Z, A)
    for y in E.E_Y[1:]:
        for u, s in ((W * .28, 1.6), (W * .72, 1.9)):
            K.calca(B, 'xorro_ampit', f.sub(0, 0, -.03), u, y + .60, .012, s, .7, .85, trozo=0)
        V.moldura(B, f.sub(0, 0, -.02), 0, W, y - .02, [(-.16, 0), (-.16, .05), (0, .05), (0, 0)], K.enf('#f2f1ea'))


def _callejon(O, c3, c7, d):
    """Callejón: cuadros de contadores, cables de lado a lado, bajantes, cubos, apliques y las paredes con uso."""
    B, ctx = O.B, O.ctx
    S = _super()
    w3, w7 = V.pano(O, c3, (83.75, 30)), V.pano(O, c7, (84.05, 21.8))
    com = dict(recerco='#f4eedf', reja='#2f5f68', bajante_col='#cfc6b4', macetas=0, toldos=0, tendederos=0, puertas=False)
    V.fachada(O, c3, cornisa=1, cornisa_col='#efe9da', aires=0, clave='horno', solo=[(83.75, 30)], cable=False, **com)
    V.fachada(O, c7, cornisa=0, aires=.6, clave='bajo7', solo=[(84.05, 21.8), (86, 24.4)], **com)
    fr, W = w3.fr, w3.W
    # zócalo de azulejo oscuro de quita y pon y franja turquesa
    V.faja(B, w3, 0, K.enf('#4f97a2'), 'mp_enfoscado', .03, v=c3.y + 1.05, remate='#efe9da')
    V.faja(B, w7, 0, K.enf('#4f97a2'), 'mp_enfoscado', .03, v=c7.y + .85, remate='#efe9da')
    for u, n in ((4.4, 2), (9.7, 3)):                          # contadores de verdad: cuatro esferas por armario
        for i in range(n):
            q = fr.sub(u + .58 * i, c3.y + 1.25, .0)
            B.box_frame('flat', q, 0, .54, 0, .78, .0, .09, K.liso('#c9c6bc', .45), 'vc', 'frltb')
            S(B, 'comptadors', q, .03, .51, .05, .73, .092, .75, parte=((i % 2) * .5, 0, (i % 2) * .5 + .5, 1))
            B.box_frame('flat', q, .24, .28, .78, 1.75 + .1 * i, 0, .03, K.liso('#b9b6ad', .5), 'vc', 'frl')
    V.cable(B, fr, [(.1, c3.y + 3.05, .03), (W - .1, c3.y + 3.0, .03)], .022)
    V.cable(B, fr, [(.1, c3.y + 3.16, .03), (W - .1, c3.y + 3.12, .03)], .012)
    V.cable(B, fr, [(6.3, c3.y + 3.05, .03), (6.3, c3.y + .4, .03)], .014)
    for u in (.75, 3.75, 8.7):
        V.aplique(O, fr, u, c3.y + 2.55, 0, 620, 2700, 'tortuga', .6)
    V.aplique(O, w7.fr, .7, c7.y + 2.55, 0, 520, 2700, 'tortuga', .6)
    r = b.azar('callejon', 1)
    for u, v, n in ((3.85, 1.6, 'full_a'), (7.6, 1.65, 'revetlla'), (8.2, 1.60, 'restes'), (11.6, 1.7, 'correfoc')):
        K.calca(B, n, fr, u, c3.y + v, .034 if v < 1.1 else .005, trozo=0, giro=r.uniform(-.05, .05))
    K.calca(B, 'pintada_a', fr, 6.9, c3.y + .62, .036, 1.7, .8, .8, trozo=0)
    for u, n in ((2.4, 'xorro_a'), (8.0, 'xorro_b'), (11.2, 'xorro_a')):
        K.calca(B, n, fr, min(u, W - 1.6), c3.cima - .75, .004, 3.1, 1.0, .8, trozo=0)
    for u in (3.9, 5.5, 9.0):
        K.calca(B, 'escrostonat', fr, u, c3.y + 1.35 + .3 * (u > 5), .004, trozo=0, fuerza=.9)
    # tendidos de lado a lado del callejón, altos
    for z, h, g in ((21.0, 5.6, .5), (27.4, 4.7, .35), (33.2, 4.5, .45)):
        x1 = 84.0 if z < 24 else 83.45 + .51 * (36.57 - z) / 12.8
        A, D = (x1 - .02, O.suelo(82, z) + h, z), (76.75, O.suelo(77, z) + 3.0, z + .6)
        P_ = [tuple(A[k] + (D[k] - A[k]) * t - (4 * g * t * (1 - t) if k == 1 else 0) for k in range(3)) for t in (0, .2, .4, .6, .8, 1)]
        B.tube('plastic', P_, .011, seg=3, color=V.CABLE)
    # tubo de humos del horno y salida de vapor
    f = fr.sub(5.35, 0, .12)
    B.cylinder('steel', f.p(0, c3.y + 2.9, 0), .11, 2.3, 10, (.55, .56, .57, .4), 'vc', (False, False))
    B.cylinder('steel', f.p(0, c3.y + 5.2, 0), .17, .16, 10, (.5, .5, .5, .4), 'vc', (True, True), radius_top=.05)
    K.calca(B, 'aire_negre', fr, 5.35, c3.y + 2.75, .006, 1.0, .9, .9, trozo=0)
    B.box_frame('flat', fr, 5.12, 5.58, c3.y + 2.45, c3.y + 2.9, 0, .06, K.liso('#77797b', .5), 'vc', 'frltb')
    # suelo: papeles y manchas junto a la pared; macetas en la puerta trasera
    for i in range(7):
        q = fr.p(r.uniform(.5, W - .5), 0, r.uniform(.3, 2.2))
        K.calca_suelo(B, r.choice(('papers', 'taca', 'burilles', 'fulles')), q[0], O.suelo(q[0], q[2]) + .004, q[2], r.uniform(0, 6), trozo=0, fuerza=.8)
    for u, a in ((3.55, .52), (.35, .50)):
        q = fr.p(u, 0, .24)
        V.maceta(O, q[0], O.suelo(q[0], q[2]), q[2], ('calle', u), a)


def _horno_calle(O, c):
    """Horno de pan: fachada a la calle, género a la vista, obrador y mesas de trabajo."""
    B, ctx, y = O.B, O.ctx, c.y
    s = V.pano(O, c, (88.4, 36.57))
    fr, W = s.fr, s.W
    r = b.azar('horno_v', 2)
    V.faja(B, s, 0, P.tinte('mp_azulejo', '#e6dcc2'), v=y + .72, remate='#8a5a2f')
    V.fachada(O, c, solo=[(88.4, 36.57)], cornisa=2, cornisa_col='#f0e6d2', aires=0, toldos=0, macetas=0, contador=False, cable=True, puertas=False, clave='horno_s', bajante_col='#8f6a4a', manchas=.8)
    for h in s.H:
        if h.tipo in 'xy':
            cerco(B, fr, h, '#7a4a2c', .09, .04)
    X = next(h for h in s.H if h.tipo == 'x')
    Y = next(h for h in s.H if h.tipo == 'y')
    um, L = V.pano(O, c, (87.4, 36.57)).u, 5.84
    mat, col, modo = _emit(ctx, (1.0, .78, .48), .085)         # la franja del rótulo, encendida, con el nombre en madera
    for i in range(6):
        C.quad(B, mat, fr, um - L / 2 + L * i / 6 + .0, y + 2.68, um - L / 2 + L * (i + 1) / 6, y + 3.18, .126, col, modo)
    V.letras(B, 'LA BARANA', fr.sub(um - 2.3, y + 2.76, .128), .32, .02, '#54321f', 'libro', 0, ancho=2.3)
    V.letras(B, 'forn de pa i coques', fr.sub(um + .30, y + 2.80, .128), .20, .015, '#8a4438', 'libro', 0, ancho=1.95)
    if ctx.noche:
        F.rotulo(ctx, fr.p(um, y + 2.93, .20), fr.W, L, .5, col=(1.0, .74, .42), luminancia=170)
    V.toldo(B, fr, Y.u0 - .25, Y.u1 + .25, y + 2.58, 'horno', ('#8a5a2f', '#e6dcc2'), .85, luz=.05)
    for u in (X.u0 - .35, X.u1 + .30, Y.u1 + .75):
        V.aplique(O, fr, u, y + 2.05, 0, 420, 2600, 'farol', .6)
    K.rotulo(B, 'orari', fr, X.u1 + .32, y + 1.45, .012, dorso=False)
    B.box_frame('mp_madera', fr, Y.u1 + .36, Y.u1 + 1.40, y + 1.22, y + 1.58, 0, .02, NOGAL, 'vc', 'frltb')
    _super()(B, 'menu_forn', fr, Y.u1 + .40, Y.u1 + 1.36, y + 1.26, y + 1.54, .022, .8, parte=(.06, .205, .94, .395))
    # escaparate: baldas con panes y cocas
    f = fr.sub(0, 0, -.66)
    B.box_frame('mp_madera', f, Y.u0, Y.u1, Y.v0 - .28, Y.v0, 0, .46, NOGAL, 'vc', 'frlt')
    for v in (Y.v0, Y.v0 + .52, Y.v0 + 1.0):
        if v > Y.v0:
            B.box_frame('mp_madera', f, Y.u0 + .02, Y.u1 - .02, v - .025, v, .0, .32, NOGAL, 'vc', 'ftb')
        panes(B, f, Y.u0 + .08, Y.u1 - .08, v, .17, r)
    if ctx.noche:
        F.escaparate(ctx, fr.p((Y.u0 + Y.u1) / 2, (Y.v0 + Y.v1) / 2, .02), fr.W, Y.u1 - Y.u0, Y.v1 - Y.v0, 3000, 170)
    for u in (Y.u0 - .22, Y.u1 + .22):                         # cestas y macetas en la acera, pegadas a la pared
        q = fr.p(u, 0, .22)
        V.maceta(O, q[0], O.suelo(q[0], q[2]), q[2], ('hor', round(u)), .5)
    _horno_dentro(O, c, r)


def _masa(B, P_, F_, C_):
    """Malla suavizada de un pan con el color por vértice: pálida por abajo, tostada en el lomo."""
    cel = b.geo.cell_of(P_[0][0], P_[0][2])
    b.malla(B, 'flat', P_, F_, [(q[0], q[2]) for q in P_], (1, 1, 1, 1), 'vc', True, celda=cel)
    n = sum(len(t) for t in F_)
    B.bucket('flat', 'vc', cel).col[-4 * n:] = [v for t in F_ for i in t for v in C_[i]]


def hogaza(B, p, a, k, col, r, n=10):
    """Pan redondo: base pálida, costado dorado, lomo tostado y los cortes de la cruz más claros."""
    P_, C_ = [], []
    g0 = r.uniform(0, 3)
    for rr, h, c in ((.80, 0, 1.22), (1.0, .30, 1.10), (.93, .60, .92), (.58, .90, .72)):
        for i in range(n):
            t = g0 + 2 * math.pi * i / n
            m = 1 + .05 * math.sin(t * 3 + g0)
            P_.append((p[0] + a * rr * m * math.cos(t), p[1] + k * h, p[2] - a * rr * m * math.sin(t)))
            C_.append((*(min(1.0, v * (c if rr > .6 or i % 5 else 1.55)) for v in col[:3]), .72))
    P_.append((p[0], p[1] + k, p[2]))
    C_.append((*(min(1.0, v * 1.35) for v in col[:3]), .75))
    F_ = [(n * j + i, n * j + (i + 1) % n, n * (j + 1) + (i + 1) % n, n * (j + 1) + i) for j in range(3) for i in range(n)] + [(3 * n + i, 3 * n + (i + 1) % n, 4 * n) for i in range(n)]
    _masa(B, P_, F_, C_)


def barra(B, p, L, yaw, col, claro, n=6):
    """Barra de cuarto: puntas finas, lomo tostado y cuatro cortes al sesgo."""
    d, o = (math.cos(yaw), -math.sin(yaw)), (math.sin(yaw), math.cos(yaw))
    P_, C_ = [], []
    S_ = ((-.5, .010), (-.42, .029), (-.12, .036), (.2, .036), (.42, .028), (.5, .010))
    for s, g in S_:
        for i in range(n):
            t = 2 * math.pi * (i + .5) / n - math.pi / 2
            w, h = g * math.cos(t), max(0.0, .026 + g * math.sin(t) * .95)
            P_.append((p[0] + d[0] * L * s + o[0] * w, p[1] + h, p[2] + d[1] * L * s + o[1] * w))
            C_.append((*(min(1.0, v * (.74 if h > .045 else 1.0 if h > .02 else 1.3)) for v in col[:3]), .7))
    m = len(S_)
    F_ = [(n * j + i, n * (j + 1) + i, n * (j + 1) + (i + 1) % n, n * j + (i + 1) % n) for j in range(m - 1) for i in range(n)] + [tuple(range(n)), tuple(range(n * (m - 1), n * m))[::-1]]
    _masa(B, P_, F_, C_)
    for t in (-.28, -.1, .08, .26):
        c = (p[0] + d[0] * L * t, p[1] + .0625, p[2] + d[1] * L * t)
        B.obox('flat', c, (.075, .002, .014), yaw + .55, claro, 'vc', 't')


def panes(B, f, u0, u1, v, w, r):
    """Género de una balda: barras en fila, hogazas, cocas en bandeja."""
    u = u0
    yaw = math.atan2(-f.U[2], f.U[0])
    while u < u1 - .15:
        t, c = r.random(), K.liso(r.choice(PAN), .75)
        claro = K.liso('#dcb87e', .8)
        if t < .35:
            n = r.randint(3, 5)
            for k in range(n):
                if u + .09 * k < u1 - .05:
                    barra(B, f.p(u + .05 + .09 * k, v, w + r.uniform(-.01, .01)), r.uniform(.34, .42), yaw + math.pi / 2 + r.uniform(-.06, .06), c, claro)
            u += .09 * n + .06
        elif t < .7:
            for k in range(r.randint(1, 3)):
                if u + .11 < u1:
                    hogaza(B, f.p(u + .11, v, w + r.uniform(-.03, .03)), r.uniform(.09, .115), r.uniform(.09, .12), c, r)
                u += .23
        else:                                                  # coca de Sant Joan en su bandeja: masa, fruta confitada y piñones
            if u + .34 > u1:
                break
            B.box_frame('steel', f, u, u + .32, v, v + .012, w - .14, w + .14, (.7, .71, .72, .3), 'vc', 'frlt')
            B.box_frame('flat', f, u + .02, u + .30, v + .012, v + .045, w - .11, w + .11, K.liso('#c48a48', .7), 'vc', 'frlt')
            for _ in range(8):
                q = f.p(u + r.uniform(.05, .27), v + .045, w + r.uniform(-.085, .085))
                B.obox('flat', q, (.028, .012, .02), r.uniform(0, 3), K.liso(r.choice(('#b5392f', '#5f8a3c', '#e3b04a', '#e8dcc0')), .4), 'vc', 'frltk')
            u += .37


def _horno_dentro(O, c, r):
    B, ctx, y = O.B, O.ctx, c.y
    g = lambda x, z: C.marco_xz((x, z), (1, 0), y)  # noqa: E731
    # mostrador: frente de azulejo, vitrina de cristal con género y caja
    m = g(88.0, 34.0).sub(0, 0, .345)
    for i in range(5):
        B.box_frame('mp_azulejo', m, -1.28 + .60 * i, -.70 + .60 * i, .12, .96, 0, .014, P.tinte('mp_azulejo', '#7fb3ba' if i % 2 else '#e6dcc2'), 'vc', 'frlt')
    q = g(88.4, 34.0).sub(0, 1.09, 0)
    for u0, u1, v0, v1, w0, w1 in ((-.95, .95, .40, .425, -.26, .24), (-.95, -.93, 0, .40, -.26, .24), (.93, .95, 0, .40, -.26, .24)):
        B.box_frame('steel', q, u0, u1, v0, v1, w0, w1, (.74, .75, .76, .25), 'vc', 'frltkb')
    B.box_frame('shopglass', q, -.93, .93, .0, .40, .232, .238, (1, 1, 1, .1), 'vc', 'f')
    panes(B, q, -.90, .90, .0, -.02, r)
    q = g(87.05, 34.0)                                         # la caja: cajón, pantalla inclinada y visor hacia el cliente
    B.box_frame('flat', q, -.20, .20, 1.09, 1.19, -.20, .18, K.liso('#3a3c3e', .4), 'vc', 'frltk')
    B.box_frame('flat', q, -.17, .17, 1.11, 1.17, .18, .184, K.liso('#55585b', .35), 'vc', 'f')
    B.box_frame('flat', q, -.02, .02, 1.19, 1.27, -.04, .0, K.liso('#2b2c2e', .4), 'vc', 'frlk')
    t = K.sub(C.reves(q, 0, .02), 0, 1.38, 0, cab=.25)
    B.box_frame('flat', t, -.17, .17, -.12, .12, -.025, .0, K.liso('#1d1e20', .35), 'vc', 'frltbk')
    P.ventana(B, t, -.155, -.105, .155, .105, .002, 'tele', .08)
    B.box_frame('flat', q, .06, .19, 1.19, 1.31, .06, .10, K.liso('#2b2c2e', .4), 'vc', 'frltk')
    mat, col, modo = _emit(ctx, (.25, 1.0, .55), .16)
    C.quad(B, mat, q, .075, 1.255, .175, 1.295, .101, col, modo)
    # estantería de detrás: baldas de verdad y panes por delante de la caja que había
    e = g(88.6, 32.2)
    f = e.sub(0, 0, .185)
    for v in (.80, 1.18, 1.56, 1.94):
        B.box_frame('mp_madera', f, -1.58, .88, v - .03, v, 0, .30, NOGAL, 'vc', 'frltb')
        if v < 1.9:
            panes(B, f, -1.54, .84, v, .15, r)
    for u in (-1.59, -.36, .86):
        B.box_frame('mp_madera', f, u, u + .03, 0, 1.94, 0, .30, NOGAL, 'vc', 'frl')
    B.box_frame('mp_madera', f, -1.58, .88, .06, .74, 0, .28, (.8, .55, .4, 1), 'vc', 'ft')
    V.letras(B, 'PA DE PAGÈS · BARRES · COQUES', f.sub(-1.45, 2.06, .02), .13, .006, '#54321f', 'libro', 0, ancho=2.2, res=2)
    # paredes: azulejo a media altura y encima carteles (menos donde hay hueco)
    from .pz_v_sur import _azulejos, _pared, lampara
    oeste, L = _pared((83.46 + .275, 36.3), (83.96 + .275, 23.9))
    n = 14
    zq = lambda u: 36.3 - u * (36.3 - 23.9) / L  # noqa: E731
    for i in range(n):
        a, e_ = L * i / n, L * (i + 1) / n
        if zq(a) > 25.30 and zq(e_) < 27.10:
            continue
        _azulejos(B, oeste, a, e_, y, y + 1.45, '#efe9da', '#7fb3ba')
    for u, k in ((3.0, 'revetlla'), (4.0, 'havaneres')):
        K.calca(B, k, oeste, u, y + 1.95, .006, trozo=0)
    K.rotulo(B, 'calendari', oeste, 5.2, y + 1.85, .01, dorso=False)
    # horno de pisos: puertas con tirador, mandos, campana y tiro
    h = Frame(g(87.0, 28.7).p(-.565, 0, -.95), (0, 0, 1), (0, 1, 0), (-1, 0, 0))
    B.box_frame('steel', h, .05, 1.85, 1.75, 1.92, 0, .03, (.70, .71, .72, .25), 'vc', 'frltb')
    for v in (.55, 1.0, 1.45):
        for u0, u1, v0, v1 in ((.18, 1.72, v - .05, v), (.18, 1.72, v + .22, v + .27), (.18, .25, v, v + .22), (1.65, 1.72, v, v + .22), (.93, .97, v, v + .22)):
            B.box_frame('steel', h, u0, u1, v0, v1, 0, .035, (.66, .67, .68, .28), 'vc', 'frltb')
        B.tube('flat', [h.p(.3, v + .30, .02), h.p(.3, v + .30, .08), h.p(1.6, v + .30, .08), h.p(1.6, v + .30, .02)], .013, seg=5, color=K.ACERO)
        for k in range(4):
            B.cylinder('flat', h.p(.45 + .33 * k, v + .03, -.004), .05, .05, 6, K.liso(PAN[k % 3], .7), 'vc', (True, True))
    for k in range(5):
        B.cylinder('flat', h.p(.3 + .3 * k, 1.835, .03), .028, .025, 8, K.liso('#232325', .4), 'vc', (False, True), axis=h.W)
    B.box_frame('steel', h, -.05, 1.95, 2.10, 2.38, -.9, .42, (.62, .63, .64, .3), 'vc', 'frltb')
    B.cylinder('steel', h.p(.95, 2.38, -.3), .16, .68, 12, (.6, .61, .62, .3), 'vc', (False, False))
    if ctx.noche:
        F.bombilla(ctx, h.p(.95, 1.35, .45), 260, 2000, False)
    # mesa de amasar con masa, harina, rodillo y sacos; carros de bandejas
    t = g(86.3, 31.2).sub(0, .92, 0)
    B.box_frame('mp_madera', t, -.47, .47, 0, .035, -.78, .78, (1.25, .98, .72, 1), 'vc', 'frltk')
    B.box_frame('flat', t, -.30, .22, .036, .038, -.55, .30, K.liso('#e8e2d4', .95), 'vc', 't')
    for u, w in ((-.15, -.40), (.10, -.30), (-.12, -.05), (.12, .08)):
        hogaza(B, t.p(u, .037, w), .085, .075, K.liso('#e0cfa8', .85), r)
    B.cylinder('mp_madera', t.p(-.20, .075, .52), .032, .42, 8, (1.4, 1.05, .75, 1), 'vc', (True, True), axis=(1, 0, .25))
    B.cylinder('steel', t.p(.25, .036, .55), .13, .10, 10, (.72, .73, .74, .25), 'vc', (False, False), radius_top=.17, inner=True)
    for x, z, a in ((83.98 + .72, 28.95, 0), (83.98 + .72, 29.55, .15)):                       # sacos de harina apilados contra la pared
        for k in range(3):
            q = Frame((x, y + .17 * k, z), (math.cos(a + k * .2), 0, -math.sin(a + k * .2)))
            K.bloque(B, 'mp_lona', q, -.32, .32, 0, .165, -.22, .22, .06, P.tinte('mp_lona', ('#d9cdb4', '#cfc0a0', '#e2d8c2')[k], 1, 0.0))
            V.letras(B, 'FARINA', q.sub(-.18, .05, .22), .07, .002, '#8a4438', 'gotica', 0, ancho=.36)
    for x, z in ((88.55, 30.6), (89.35, 30.55)):
        carro(B, g(x, z), r)
    for x, z in ((87.4, 35.2), (89.6, 34.9)):
        lampara(O, x, y + E.TECHO_H - .01, z, .70, '#8a5a2f', 380)
    for x, z in ((85.2, 33.2), (85.0, 28.2), (87.6, 35.4)):
        K.calca_suelo(B, 'papers' if x > 87 else 'taca', x, y + .004, z, x * 5, trozo=0, fuerza=.6)


def carro(B, q, r):
    """Carro de bandejas de panadero, con barras."""
    c = (.70, .71, .72, .28)
    for u in (-.27, .27):
        for w in (-.22, .22):
            B.box_frame('steel', q, u - .013, u + .013, .10, 1.70, w - .013, w + .013, c, 'vc', 'frlk')
            B.cylinder('flat', q.p(u, 0, w), .045, .09, 7, K.liso('#232325', .5), 'vc', (True, True))
    for k in range(7):
        v = .30 + .20 * k
        B.box_frame('steel', q, -.27, .27, v, v + .014, -.23, .23, c, 'vc', 'frltkb')
        if r.random() < .75:
            for i in range(4):
                B.tube('flat', [q.p(-.20 + .13 * i, v + .045, -.18), q.p(-.20 + .13 * i, v + .045, .18)], .034, seg=5, color=K.liso(r.choice(PAN), .75))


# ================================================================== casas con jardín
def casas(O):
    B, ctx = O.B, O.ctx
    for pid, p, h, tipo in (('6921104CF2462S_part1c', (51.9, -18.2), 2.15, 'farol'), ('6921104CF2462S_part1c', (53.3, -16.15), 2.20, 'tortuga'), ('6921104CF2462S_part3', (62.3, -11.7), 2.45, 'tortuga'),
                               ('6921104CF2462S_part4', (68.0, -5.3), 2.45, 'tortuga'), ('6921104CF2462S_part4', (65.8, -10.1), 2.70, 'tortuga'), ('6921102CF2462S_part7', (54.3, 4.0), 2.40, 'farol'),
                               ('6921102CF2462S_part8', (53.1, 20.6), 2.35, 'tortuga'), ('6921102CF2462S_part8', (48.5, 19.6), 2.40, 'tortuga'), ('6921102CF2462S_part9', (61.8, 26.9), 2.40, 'farol')):
        o = V.pano(O, V.cuerpo(O, pid), p)                     # luz de pared en las fachadas que quedaban a oscuras
        V.aplique(O, o.fr, o.u, o.suelo(o.u) + h, 0, 560, 2700, tipo, .55)
    ctx.prop('mp_mesa_terraza', 58.10, -13.75, .25)            # porche del chalet, en el rincón por el que no se pasa
    for x, z, a in ((57.45, -13.98, 1.5), (57.95, -13.02, 2.9)):
        ctx.prop('mp_silla_terraza', x, z, a)
    for x, z, h in ((58.55, -14.42, .55), (57.35, -14.62, .42), (52.75, -22.55, .5), (59.65, 6.3, .5), (59.65, 8.9, .42)):
        V.maceta(O, x, O.suelo(x, z), z, ('jardi', x), h)
    com = dict(aires=.14, macetas=.25, contador=True, manchas=1.1, tendederos=.15)
    A = '6921103CF2462S'                                       # la casa baja de la avenida
    V.fachada(O, V.cuerpo(O, A + '_part1'), recerco='#f4ead4', reja='#2f4f45', rejas=1, canalon='#9d8a6c', bajante_col='#9d8a6c', puerta_col='#2f5a4c', marquesina=True, antenas=1, clave='a103', **com)
    V.fachada(O, V.cuerpo(O, A + '_part2'), cornisa=1, clave='a103b', **{**com, 'aires': 0})
    A = '6921101CF2462S'                                       # la de la esquina del callejón
    V.fachada(O, V.cuerpo(O, A + '_part1'), cornisa=1, clave='a101a', **{**com, 'aires': 0})
    V.fachada(O, V.cuerpo(O, A + '_part2'), recerco='#f7f0dc', reja='#5a3a28', rejas=1, canalon='#a5694a', bajante_col='#a5694a', puerta_col='#6d3f2a', marquesina=True, antenas=1, clave='a101b', **com)
    V.fachada(O, V.cuerpo(O, A + '_part3'), cornisa=2, cornisa_col='#f7f0dc', recerco='#f7f0dc', reja='#5a3a28', rejas=1, bajante_col='#a5694a', clave='a101c', **com)
    A = '6921102CF2462S'                                       # la grande del centro
    V.fachada(O, V.cuerpo(O, A + '_part2'), cornisa=1, bajantes=0, clave='a102_2', **{**com, 'aires': 0})
    for k, q in ((3, dict(cornisa=1)), (4, dict(cornisa=1, cornisa_col='#dfe3e0')), (5, dict(cornisa=1)), (6, dict(cornisa=1)), (7, dict(canalon='#a5826a', antenas=1)), (8, dict(cornisa=2, cornisa_col='#f7f4ec')), (9, dict(canalon='#a5826a'))):
        V.fachada(O, V.cuerpo(O, f'{A}_part{k}'), recerco='#f5ecda', reja='#33291f', rejas=.9, imposta='#f5ecda' if k in (7, 8, 9) else None, bajante_col='#a5826a', puerta_col=('#3f5a48', '#6d2f2f')[k % 2], marquesina=k in (7, 9), clave=('a102', k), **com)


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    O = V.obra(B, ctx)
    for fn in (farmacia, turquesa, casas):
        t = B.tri_count
        fn(O)
        print(f'[v_este] {fn.__name__}: {B.tri_count - t} triángulos')
