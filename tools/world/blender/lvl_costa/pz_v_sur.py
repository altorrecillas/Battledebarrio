"""La acera sur vestida: bar de la esquina con su terraza, apartamentos blancos, galería de servicios y las casas de Tortosa oeste.

Detalle por encima de pz_edif_sur.py: nada de aquí choca en un paso, tapa una línea de vista que estuviera abierta ni añade coberturas. Mesas, sillas,
sombrillas y macetas son piezas sueltas del catálogo. Los nombres de los locales son inventados.
"""
import math

import fotometria as F
from lvl.geo import Frame

from . import base as b
from . import carpinteria as K
from . import pz_edif_comun as C
from . import pz_edif_sur as S
from . import pz_paleta as P
from . import pz_viste as V

BOTELLA, CREMA, NOGAL = '#2f5a4c', '#e6dcc2', (.78, .54, .40, 1)
VERDE_SERV = '#3f6b4a'
LATON = (.62, .46, .20, .28)


def _emit(ctx, c, luz):
    return ('emit', (*c, luz), 'nb') if ctx.noche else ('flat', K.liso('#dedbd0', .3), 'vc')


def rotulo_luz(O, fr, texto, um, v, alto, ancho, fuente='gotica', fondo='#e6dcc2', tinta='#23483c', luz=.10, grueso=.12, w=0.0, dorso=False, lum=260.0):
    """Cajón luminoso con letras recortadas delante. Con luz de verdad sobre la acera."""
    B, ctx = O.B, O.ctx
    a, h, m = ancho / 2, alto / 2, .035
    B.box_frame('flat', fr, um - a - m, um + a + m, v - h - m, v + h + m, w, w + grueso, K.liso(tinta, .45), 'vc', 'frltb' + ('k' if dorso else ''))
    r, g, bl = b.hexa(fondo)[:3]
    mat, col, modo = _emit(ctx, (r, g, bl), luz)
    n = max(1, int(ancho / .9))
    caras = [(fr, um, w + grueso)] + ([(C.reves(fr, 2 * um, w), um, 0.0)] if dorso else [])
    for f, u, z in caras:
        for i in range(n):
            C.quad(B, mat, f, u - a + ancho * i / n, v - h, u - a + ancho * (i + 1) / n, v + h, z + .004, col, modo)
        L = ancho * .84
        V.letras(B, texto, f.sub(u - L / 2, v - alto * .27, z + .004), alto * .54, .012, tinta, fuente, .002, ancho=L)
    if ctx.noche and lum:
        F.rotulo(ctx, fr.p(um, v, w + grueso), fr.W, ancho, alto, col=(r, g * .92, bl * .78), luminancia=lum)


def mural(O, fr, um, v0, ancho=2.7, alto=1.35, texto='BAR DEL PI'):
    """Azulejos pintados en la tapia: cenefa verde, un pino y el nombre, con dos focos de cuello de cisne encima."""
    B, ctx = O.B, O.ctx
    a = ancho / 2
    n = int(round(ancho / .45))
    for i in range(n):
        for j in range(3):
            C.quad(B, 'mp_azulejo', fr, um - a + ancho * i / n, v0 + alto * j / 3, um - a + ancho * (i + 1) / n, v0 + alto * (j + 1) / 3, .016, P.tinte('mp_azulejo', '#ddd3ba'))
    g = .075
    for u0, u1, y0, y1 in ((-a, a, 0, g), (-a, a, alto - g, alto), (-a, -a + g, g, alto - g), (a - g, a, g, alto - g)):
        B.box_frame('mp_azulejo', fr, um + u0, um + u1, v0 + y0, v0 + y1, .0, .022, P.tinte('mp_azulejo', '#3c6a5a'), 'vc', 'frltb')
    f = fr.sub(um - a + .62, v0, .018)                                             # el pino
    B.poly('flat', [f.p(*q) for q in ((-.03, .20), (.05, .20), (.035, .62), (.02, .80), (-.02, .80), (-.015, .60))], K.liso('#5a3b28', .35), 'vc')
    for cx, cy, rx, ry, k in ((0, .94, .40, .15, '#2f5a42'), (-.17, .85, .22, .09, '#3c6c4c'), (.20, .87, .22, .09, '#264a38'), (.03, 1.03, .24, .09, '#44785a')):
        B.poly('flat', [f.p(cx + rx * math.cos(t * math.pi / 5), cy + ry * math.sin(t * math.pi / 5) * (1.0 if t < 5 else .55), .002 + .001 * abs(cx) * 10) for t in range(10)], K.liso(k, .35), 'vc')
    V.letras(B, texto, fr.sub(um - a + 1.10, v0 + .66, .017), .30, .004, '#264a78', 'libro', .0, ancho=ancho - 1.38)
    V.letras(B, 'tapes · vermut · arrossos', fr.sub(um - a + 1.12, v0 + .40, .017), .125, .003, '#8a4438', 'libro', .0, ancho=ancho - 1.42)
    for u in (-.75, .75):
        q = fr.sub(um + u, v0 + alto + .10, 0)
        B.tube('flat', [q.p(0, 0, 0), q.p(0, .16, .10), q.p(0, .20, .30), q.p(0, .10, .42)], .012, seg=5, color=V.HIERRO)
        B.cylinder('flat', q.p(0, .10, .42), .035, .13, 8, K.liso('#23483c', .4), 'vc', (True, False), radius_top=.13, axis=(-fr.W[0] * .35, -1, -fr.W[2] * .35))
        mat, col, modo = _emit(ctx, (1.0, .80, .52), .8)
        B.cylinder(mat, q.p(0, .00, .375), .035, .05, 6, col, modo, (True, True))
        if ctx.noche:
            F.foco(ctx, q.p(0, -.06, .38), (-fr.W[0] * .55, -1, -fr.W[2] * .55), 620, 2700, 110)


def botellas(B, fr, u0, u1, v, w, clave, paso=.085):
    """Fila de botellas de verdad: cuerpo y cuello, de seis caras."""
    r = b.azar('botellas', clave)
    u = u0 + .05
    while u < u1 - .04:
        if r.random() < .9:
            c = r.choice(((.10, .22, .10, .10), (.30, .14, .03, .10), (.45, .42, .34, .10), (.05, .06, .05, .12), (.36, .05, .03, .14), (.55, .50, .30, .12), (.12, .22, .30, .10)))
            h, k = r.uniform(.17, .22), r.uniform(.030, .040)
            p = fr.p(u, v, w + r.uniform(-.015, .015))
            B.cylinder('flat', p, k, h, 6, c, 'vc', (False, False))
            B.cylinder('flat', (p[0], p[1] + h, p[2]), k, .045, 6, c, 'vc', (False, False), radius_top=.013)
            B.cylinder('flat', (p[0], p[1] + h + .045, p[2]), .013, .06, 6, r.choice((c, (.6, .5, .2, .3), (.5, .05, .04, .4), (.05, .05, .05, .4))), 'vc', (False, True))
            C.quad(B, 'flat', fr.sub(u, v, w + k + .001), -.02, .05, .02, .12, 0, r.choice(((.75, .70, .58, .6), (.55, .12, .08, .6), (.12, .25, .42, .6), (.8, .62, .2, .6))))
        u += paso * r.uniform(.9, 1.3)


def taburete(B, x, y, z, col='#3a2a20'):
    f = Frame((x, y, z), (1, 0, 0))
    B.cylinder('mp_madera', f.p(0, .73, 0), .165, .04, 10, NOGAL, 'vc', (True, True))
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        B.tube('flat', [f.p(.20 * math.cos(a), 0, .20 * math.sin(a)), f.p(.11 * math.cos(a), .73, .11 * math.sin(a))], .013, seg=4, color=K.liso(col, .4))
    B.tube('flat', [f.p(.17 * math.cos(math.pi / 4 + i * math.pi / 2), .24, .17 * math.sin(math.pi / 4 + i * math.pi / 2)) for i in range(5)], .009, seg=4, color=K.liso('#9a9d9f', .3))


def lampara(O, x, y, z, cae=.75, col='#23483c', lumenes=420.0, r=.17):
    """Lámpara de campana colgada del techo (y)."""
    B, ctx = O.B, O.ctx
    B.tube('plastic', [(x, y, z), (x, y - cae, z)], .005, seg=3, color=V.CABLE)
    B.cylinder('flat', (x, y - cae - .16, z), r, .16, 12, K.liso(col, .35), 'vc', (False, False), radius_top=.035, inner=True)
    mat, c, modo = _emit(ctx, (1.0, .78, .48), .75)
    B.cylinder(mat, (x, y - cae - .15, z), .045, .07, 8, c, modo, (True, True), radius_top=.03)
    if ctx.noche:
        F.bombilla(ctx, (x, y - cae - .19, z), lumenes, 2600)


def cuadro(B, fr, u, v, an, al, que=None, marco='#2c211a', w=.0):
    B.box_frame('flat', fr, u - an / 2 - .025, u + an / 2 + .025, v - al / 2 - .025, v + al / 2 + .025, w, w + .022, K.liso(marco, .4), 'vc', 'frltb')
    if que:
        K.calca(B, que, fr, u, v, w + .025, an, al, trozo=0) if que in ('revetlla', 'havaneres', 'correfoc') else K.genero(B, que, fr, u, v, w + .025, an, al, .4)


def barril(B, x, y, z, clave=0):
    f = Frame((x, y, z), (1, 0, 0))
    H = .92
    for v0, v1, r0, r1 in ((0, .24, .24, .285), (.24, .46, .285, .30), (.46, .68, .30, .285), (.68, H, .285, .24)):
        B.cylinder('mp_madera', f.p(0, v0, 0), r0, v1 - v0, 14, (.95, .66, .46, 1), 'vc', (False, False), radius_top=r1)
    B.cylinder('mp_madera', f.p(0, H, 0), .30, .035, 14, (1.1, .80, .58, 1), 'vc', (True, True))
    for v, r in ((.10, .266), (.27, .292), (.64, .292), (.81, .268)):
        B.cylinder('flat', f.p(0, v, 0), r, .035, 14, K.liso('#4a4644', .4), 'vc', (False, False))


def vaso(B, x, y, z, clave):
    r = b.azar('vaso', clave)
    c = r.choice(((.62, .40, .10, .08), (.70, .62, .30, .08), (.35, .05, .05, .08)))
    B.cylinder('flat', (x, y, z), .026, .10, 7, c, 'vc', (False, True), radius_top=.032)


# ================================================================== bar de la esquina
def bar(O):
    B, ctx = O.B, O.ctx
    c = V.cuerpo(O, S.BAR + '_part3')
    y = S.PISO_B
    com = dict(cornisa=2, cornisa_col=CREMA, imposta=CREMA, recerco=CREMA, bajante_col='#6d4a38', clave='bar', manchas=.8)
    V.fachada(O, c, aires=.0, toldos=0, contador=False, cable=False, macetas=.5, **com)
    for k, q in (('_part5', {}), ('_part4', dict(reja='#2a2a2c')), ('_part2', {})):
        V.fachada(O, V.cuerpo(O, S.BAR + k), **{**com, 'cornisa': 1, 'aires': .3, 'puerta_col': '#3f6b4a', **q})
    V.fachada(O, V.cuerpo(O, S.BAR + '_part1'), cornisa=3, clave='bar')
    este, norte, norte2, oeste = (V.pano(O, c, p) for p in ((5.7, -11.6), (-1.2, -17.1), (3.2, -15.83), (-3.95, -11.2)))
    for o in (este, norte, norte2, oeste, V.pano(O, c, (.6, -16.5))):
        V.faja(B, o, 0, P.tinte('mp_azulejo', '#4a7a68'), v=y + .74, remate='#e6dcc2')
    # rótulos: uno largo bajo el balcón, otro a la plaza y la bandera de la esquina, que asoman por encima de la tapia
    rotulo_luz(O, este.fr, 'BAR DEL PI', 4.7, y + 2.96, .46, 4.3, 'romana', lum=300)
    rotulo_luz(O, norte2.fr, 'BAR DEL PI', 2.5, y + 2.86, .42, 3.2, 'romana', lum=300)
    q = este.fr.sub(este.W - .25, y + 4.9, .12)
    f = Frame(q.p(0, 0, 0), tuple(este.fr.W), (0, 1, 0), tuple(-v for v in este.fr.U))
    rotulo_luz(O, f, 'BAR', .52, 0, .62, .95, 'gotica', '#e6dcc2', '#a03a28', .13, .14, dorso=True, lum=420)
    B.tube('flat', [q.p(0, .28, -.10), f.p(1.0, .37, .07)], .014, seg=4, color=V.HIERRO)
    # toldos a rayas sobre las lunas y las puertas
    for o, u0, u1 in ((este, .9, 3.4), (este, 6.2, 8.7), (norte2, .7, 4.1)):
        V.toldo(B, o.fr, u0, u1, y + 2.62, ('bar', u0), ('#3f6656', '#e6dcc2'), .95, luz=.10)
    for o, u, s in ((este, 3.75, 1), (este, 6.05, 1), (norte, .55, 1), (norte, 2.95, 1), (oeste, 4.55, 1), (oeste, 7.0, 1)):
        V.aplique(O, o.fr, u, y + 2.10, 0, 330, 2600, 'farol', .6)
    # balcón corrido: toallas de la fiesta, macetas y la guirnalda
    V.balcon(O, este.fr, .4, este.W - .4, y + 3.54, .92, 1.0, 'barb', 2.9, divide=False, toldos=0, vida=1.4)
    # terraza
    # la tapia de la avenida tiene su cara de dentro en x = 9,45: mesas arrimadas a ella, sillas en las cabeceras y 2,3 m libres hasta la fachada
    mesas = [(8.50, -17.95, .06, (2, 3)), (8.60, -15.7, .0, (0, 2, 3)), (8.55, -8.5, .05, (0, 2)), (8.50, -6.1, -.06, (0, 2, 3)), (8.50, -3.5, .08, (0, 2)), (5.6, -19.75, .31, (1, 3, 0)), (-2.9, -23.2, .5, (0, 1, 3)), (-4.9, -21.9, .45, (0, 2))]
    r = b.azar('terraza', 1)
    for x, z, a, lados in mesas:
        ctx.prop('mp_mesa_terraza', x, z, a)
        for s in lados:
            g = a + math.pi / 2 * s + r.uniform(-.16, .16)
            d = r.uniform(.60, .76) if s % 2 == 0 else .60
            ctx.prop('mp_silla_terraza', x + math.sin(g) * d, z + math.cos(g) * d, g + math.pi + r.uniform(-.2, .2))
    for x, z in ((8.22, -16.95), (8.20, -7.3), (-3.9, -22.45)):
        ctx.prop('mp_sombrilla', x, z, .06)
    from .esfera_verbena import banderines, guirnalda
    alto = lambda x, z, h: (x, float(ctx.suelo(x, z)) + h, z)  # noqa: E731
    postes = [alto(9.45, -19.4, 2.95), alto(9.45, -13.9, 2.95), alto(9.45, -8.9, 2.95), alto(9.45, -3.2, 2.95), alto(4.1, -21.2, 2.95)]
    for x, yy, z in postes:
        s = float(ctx.suelo(x, z))
        B.tube('flat', [(x, s, z), (x, yy + .08, z)], .024, seg=6, color=K.liso('#23483c', .4))
    muro = [este.fr.p(u, y + 3.30, .06) for u in (9.0, 5.1, .4)] + [norte2.fr.p(.5, y + 3.30, .06), norte2.fr.p(4.6, y + 3.30, .06)]
    for a, e in ((postes[0], muro[0]), (muro[0], postes[1]), (postes[1], muro[1]), (muro[1], postes[2]), (postes[2], muro[2]), (muro[2], postes[3]), (postes[0], postes[4]), (postes[4], muro[4])):
        guirnalda(B, ctx, a, e, ctx.noche)
    for k, (a, e) in enumerate(((postes[0], postes[1]), (postes[2], postes[3]))):
        banderines(B, (a[0], a[1] - .1, a[2]), (e[0], e[1] - .1, e[2]), .3, k, .12)
    for x, z, s in ((8.92, -19.2, .44), (8.62, -1.5, .55), (-3.6, -18.2, .55), (8.92, -14.05, .42)):
        ctx.prop('mp_adelfa', x, z, x * 3, escala=s)
    for i, (x, z) in enumerate(((6.02, -13.02), (6.05, -9.80), (.95, -17.5))):
        V.maceta(O, x, float(ctx.suelo(x, z)), z, i, .52)
    for x, z in ((6.18, -14.35),):
        yb = float(ctx.suelo(x, z))
        barril(B, x, yb, z)
        B.collider_obox([x, yb, z], [.55, .95, .55], 0, 'wood')
        for k in range(4):
            vaso(B, x + .17 * math.cos(k * 1.9), yb + .955, z + .17 * math.sin(k * 1.9), k)
        botellas(B, Frame((x - .08, yb + .955, z - .02), (1, 0, 0)), -.02, .10, 0, 0, 'bar', .06)
    # tapia por fuera: el mural a la plaza, carteles de la verbena, cuadro de la luz y atril con la carta
    tap = _tapia(O, (3.46, -22.01), (9.69, -19.94))
    if tap:
        fr, L, g = tap
        mural(O, fr, L * .50, g + .62)
        K.calca(B, 'revetlla', fr, L * .50 - 2.0, g + 1.35, .006, trozo=0)
        K.calca(B, 'havaneres', fr, L * .50 + 1.95, g + 1.40, .006, trozo=0, giro=.03)
    tap = _tapia(O, (9.62, -19.79), (9.55, -13.10))
    if tap:
        fr, L, g = tap
        K.calca(B, 'correfoc', fr, 1.2, g + 1.45, .006, trozo=0, giro=-.03)
        K.calca(B, 'revetlla_rota', fr, 1.85, g + 1.38, .006, trozo=0)
        V.letras(B, 'TERRASSA', fr.sub(L - 2.7, g + 1.25, 0), .30, .012, '#8a4438', 'romana', .004, ancho=1.9)
        for u in (.25, L - .3):
            V.aplique(O, fr, u, g + 1.85, 0, 360, 2600, 'farol', .6)
    tap = _tapia(O, (9.52, -9.90), (9.39, 2.07))
    if tap:
        fr, L, g = tap
        K.calca(B, 'pintada_a', fr, 4.4, g + 1.2, .008, trozo=0)
        K.calca(B, 'revetlla_rota', fr, 7.6, g + 1.4, .006, trozo=0)
        V.aplique(O, fr, L - .35, O.suelo(*[fr.p(L - .35, 0, .2)[j] for j in (0, 2)]) + 1.85, 0, 360, 2600, 'farol', .6)
    for x, z, a in ((3.9, -22.9, -.25), (10.35, -13.5, 1.45)):
        _atril(O, x, z, a)
    _bar_dentro(O, c)


def _tapia(O, p, q):
    """Cara de la calle de una tapia de pz_tapias cuyo eje va de p a q con el contorno en sentido positivo: (marco, largo, cota del suelo a media pared)."""
    L = math.dist(p, q)
    n = ((q[1] - p[1]) / L * .092, -(q[0] - p[0]) / L * .092)  # medio grueso y dos milímetros
    fr, W = b.marco(*((r[0] + n[0], r[1] + n[1]) for r in (p, q)))
    m = fr.p(W / 2, 0, .3)
    return fr, W, O.suelo(m[0], m[2])


def _atril(O, x, z, a):
    B = O.B
    y = O.suelo(x, z)
    for s in (1, -1):
        c, d = math.cos(a), math.sin(a)
        f = Frame((x + d * .20 * s, y, z + c * .20 * s), (c * s, 0, -d * s), (-d * .19 * s, 1, -c * .19 * s))
        B.box_frame('mp_madera', f, -.32, .32, 0, 1.0, -.018, .0, NOGAL, 'vc', 'frltbk')
        C.quad(B, 'flat', f, -.27, .16, .27, .95, .003, K.liso('#23282a', .8))
        K.rotulo(B, 'pissarra', f, 0, .555, .006, .54, .78, dorso=False)


def _bar_dentro(O, c):
    B, ctx, y, T = O.B, O.ctx, S.PISO_B, S.TECHO_B
    oe, no, no2, es, fondo = (_pared(p, q) for p, q in (((-3.64, -5.30), (-3.64, -16.76)), ((-3.7, -16.76), (.35, -16.95)), ((.4, -15.55), (5.4, -15.55)), ((5.36, -15.5), (5.42, -5.3)), ((3.72, -5.27), (-3.62, -5.27))))
    huecos = {id(oe): [(4.85, 6.95, 0, 2.3)], id(no): [(1.45, 3.45, 0, 2.3), (.05, 1.35, .7, 2.5)], id(no2): [(1.35, 4.25, .7, 2.5)], id(es): [(2.9, 4.95, 0, 2.3), (.5, 2.7, .7, 2.5), (5.75, 8.05, .7, 2.5)], id(fondo): [(.5, 2.45, 0, 2.3), (5.0, 7.05, 0, 2.3)]}
    for o in (oe, no, no2, es, fondo):                                             # zócalo de azulejo con listón de madera y pared en crema
        fr, L = o
        x = 0.0
        for u0, u1, v0, v1 in sorted(huecos[id(o)]) + [(L, L, 0, 9)]:
            if u0 - x > .05:
                _azulejos(B, fr, x, u0, y, y + 1.05)
            if v0 > .3:
                _azulejos(B, fr, u0, u1, y, y + v0)
            x = u1
    for z in (-15.0, -13.2, -11.4, -9.6, -7.8, -6.2):                              # vigas
        B.box_frame('mp_madera', C.marco_xz((-3.62, z), (1, 0), y + T - .17), 0, 9.04 if z > -15.4 else 4, 0, .17, -.07, .07, (.55, .36, .26, 1), 'vc', 'fkb')
    # la barra: frente de azulejo, encimera de latón, tirador, cafetera, vitrina de tapas y taburetes
    m = C.marco_xz((-.90, -9.3), (0, 1), y)                                        # u hacia el sur, w hacia el oeste (detrás de la barra)
    frente = Frame(m.p(3.6, 0, -.285), (0, 0, -1))
    for i in range(6):
        B.box_frame('mp_azulejo', frente, .6 * i + .02, .6 * i + .58, .12, .92, 0, .012, P.tinte('mp_azulejo', '#4a7a68' if i % 2 else '#ddd3ba'), 'vc', 'frlt')
    B.box_frame('flat', m, -.07, 3.67, 1.13, 1.165, -.38, .36, LATON, 'vc', 'frltkb')
    B.tube('flat', [m.p(-.05, .20, -.42), m.p(3.65, .20, -.42)], .02, seg=6, color=LATON)
    for u in (.55, 1.25, 1.95, 2.65, 3.3):
        p = m.p(u, 0, -.78)
        taburete(B, p[0], y, p[2])
    t = m.sub(1.75, 1.165, -.05)                                                   # tirador de cerveza
    B.cylinder('steel', t.p(0, 0, 0), .05, .32, 10, (.8, .8, .8, .2), 'vc', (False, False))
    B.box_frame('steel', t, -.20, .20, .32, .42, -.045, .045, (.8, .8, .8, .2), 'vc', 'frltkb')
    for u in (-.13, 0, .13):
        B.tube('flat', [t.p(u, .36, .05), t.p(u, .28, .10)], .012, seg=5, color=K.ACERO)
        B.cylinder('flat', t.p(u, .42, 0), .014, .14, 6, K.liso(('#8a4438', '#c09a4c', '#23483c')[int(u * 7.7 + 1.01)], .3), 'vc', (False, True), radius_top=.02)
    q = m.sub(2.55, 1.165, 0)                                                      # vitrina de tapas
    for u0, u1, v0, v1 in ((-.55, .55, 0, .05), (-.55, .55, .33, .36)):
        B.box_frame('steel', q, u0, u1, v0, v1, -.18, .18, (.75, .76, .77, .25), 'vc', 'frltkb')
    for w, s in ((-.18, -1), (.18, 1)):
        g = q if s > 0 else C.reves(q, 0)
        C.quad(B, 'shopglass', g, -.55, .05, .55, .33, .18, (1, 1, 1, .12))
    r = b.azar('tapas', 1)
    for i in range(6):
        p = q.p(-.45 + .18 * i, .055, r.uniform(-.04, .04))
        B.cylinder('flat', p, .07, .018, 9, K.liso('#dcdcd6', .25), 'vc', (False, True), radius_top=.082)
        B.cylinder('flat', (p[0], p[1] + .018, p[2]), .06, .035, 7, K.liso(r.choice(('#b9793a', '#8a4438', '#c4a272', '#6a7a3a', '#c98f4e')), .7), 'vc', (False, True), radius_top=.035)
    if ctx.noche:
        F.bombilla(ctx, q.p(0, .26, 0), 160, 3000, False)
    # botellero: baldas con botellas delante del fondo iluminado, espejo y cafetera
    e = C.marco_xz((-3.50, -9.4), (0, 1), y)
    fe = C.reves(e, 3.6, -.17)                                                     # la cara que mira a la barra
    for v in (1.12, 1.47, 1.82):
        B.box_frame('mp_madera', fe, .04, 3.56, v - .03, v, 0, .15, (.9, .62, .45, 1), 'vc', 'ftb')
        botellas(B, fe, .08, 3.52, v, .08, ('bot', v))
    B.box_frame('steel', fe, .15, 1.0, 1.0 - .08, 1.0 + .38, .05, .50, (.72, .73, .74, .22), 'vc', 'frlt')
    B.box_frame('mp_madera', fe, 0, 3.6, .84, .92, 0, .55, (.95, .68, .5, 1), 'vc', 'ftrlb')
    B.box_frame('mp_madera', fe, 0, 3.6, 0, .84, 0, .50, (.75, .5, .36, 1), 'vc', 'frl')
    for u in (.35, .8):
        B.cylinder('flat', fe.p(u, 1.03, .52), .035, .05, 8, K.liso('#2a2422', .3), 'vc', (True, True))
    # pared del fondo y de la calle: carteles, tele, neveras y la tragaperras
    fr, L = fondo
    cuadro(B, fr, 2.95, y + 1.75, .50, .71, 'revetlla')
    cuadro(B, fr, 3.72, y + 1.72, .42, .59, 'havaneres')
    cuadro(B, fr, 4.45, y + 1.78, .42, .59, 'correfoc')
    C.quad(B, 'flat', fr, 2.62, y + 2.30, 4.85, y + 2.78, .02, K.liso('#23282a', .7))
    V.letras(B, 'AVUI: ESCALIVADA · SÍPIA · ARRÒS NEGRE', fr.sub(2.74, y + 2.56, .022), .11, .004, '#e6dcc2', 'libro', 0, ancho=2.0)
    V.letras(B, 'COCA DE SANT JOAN', fr.sub(2.92, y + 2.38, .022), .10, .004, '#d9a860', 'libro', 0, ancho=1.6)
    fr, L = oe                                                                     # nevera de refrescos, junto a la puerta del patio
    n = fr.sub(8.0, y, 0)
    B.box_frame('flat', n, -.35, .35, 0, 1.95, 0, .55, K.liso('#8a2f2a', .45), 'vc', 'frlt')
    C.quad(B, 'flat', n, -.30, .12, .30, 1.62, .552, (.02, .02, .022, .4))
    for k, v in enumerate((.20, .50, .80, 1.10, 1.38)):
        K.genero(B, 'llaunes' if k % 2 else 'ampolles', n, 0, v + .10, .556, .58, .19, .3)
    mat, col, modo = _emit(ctx, (.85, .93, 1.0), .10)
    C.quad(B, mat, n, -.31, 1.68, .31, 1.90, .554, col, modo)
    V.letras(B, 'BEN FRED', n.sub(-.24, 1.74, .556), .09, .004, '#2c4460', 'gotica', 0, ancho=.48)
    if ctx.noche:
        F.rotulo(ctx, n.p(0, 1.1, .60), n.W, .6, 1.4, K=5500, luminancia=60)
    tv = _sub(no2[0], .62, y + 2.42, .30, cab=.25)                                    # tele alta en el rincón
    B.box_frame('flat', tv, -.52, .52, -.31, .31, -.06, 0, (.015, .015, .016, .3), 'vc', 'frltbk')
    P.ventana(B, tv, -.49, -.28, .49, .28, .002, 'tele', .22)
    g = C.marco_xz((.95, -15.4), (0, 1), y)                                        # máquina de premios: pantalla y botones de luces
    ft = C.reves(g, .2, -.405)
    for f_, w_ in ((g, .402), (ft, .002)):
        for u0, u1, v0, v1, k in ((-.27, .47, .95, 1.36, (1.0, .62, .14)), (-.20, .40, .58, .84, (.2, .55, 1.0))):
            mat, col, modo = _emit(ctx, k, .20)
            C.quad(B, mat, f_, u0, v0, u1, v1, w_, col, modo)
        for i in range(4):
            B.cylinder('emit' if ctx.noche else 'flat', f_.p(-.12 + .15 * i, .50, w_), .028, .012, 8, ((1, .15, .08, .5), (.1, 1, .2, .4), (1, .8, .1, .5), (.2, .4, 1, .5))[i], 'nb' if ctx.noche else 'vc', (False, True), axis=f_.W)
    if ctx.noche:
        F.rotulo(ctx, g.p(.1, 1.1, -.45), tuple(-v for v in g.W), .7, .5, col=(1.0, .55, .2), luminancia=90)
    for x, z in ((-.55, -8.6), (-.55, -7.3), (-.55, -6.4), (4.2, -8.7), (1.9, -13.7)):
        lampara(O, x, y + T - .01, z, .85 if x < 0 else .95)
    # lo que cuelga y lo que rueda: jamones, reloj, pizarra, sillas y servilletas
    for i in range(4):
        p = (-1.9, y + T - .17, -8.9 + .34 * i)
        B.tube('plastic', [p, (p[0], p[1] - .14, p[2])], .004, seg=3, color=(.6, .55, .4, .8))
        B.cylinder('flat', (p[0], p[1] - .30, p[2]), .035, .17, 7, K.liso('#6d4a38', .6), 'vc', (False, True), radius_top=.022)
        B.cylinder('flat', (p[0], p[1] - .62, p[2]), .045, .32, 8, K.liso('#8a4a30', .55), 'vc', (True, False), radius_top=.035 + .05, smooth=True)
    for x, z, a in ((1.13, -13.14, 1.2), (2.69, -14.23, -2.0), (3.75, -8.3, 2.2), (4.6, -9.25, -.5), (3.9, -14.4, .6)):
        ctx.prop('mp_silla_terraza', x, z, a, y=y + .005)
    for x, z in ((.0, -10.2), (.7, -8.4), (2.4, -11.6), (1.2, -12.4)):
        K.calca_suelo(B, 'papers', x, y + .004, z, x * 7, trozo=0, fuerza=.9)
    v = C.marco_xz((1.5, -8.2), (.94, .34), y).sub(0, 0, .068)                      # la mesa volcada: las patas de tijera, plegadas
    for q0, q1 in (((-.45, .12), (.38, .74)), ((-.38, .74), (.45, .12)), ((-.40, .43), (.40, .43))):
        B.tube('flat', [v.p(*q0, 0), v.p(*q1, 0)], .012, seg=4, color=K.ACERO)
    # delante de la luna, la media tapia que corta la vista: por la calle, un letrero pintado; por dentro, tablas y perchas
    h = 2.25
    fr, L = b.marco((5.11, -14.5), (5.11, -9.0))
    for u0, u1 in ((.0, 5.5),):
        for i in range(6):
            C.quad(B, 'mp_enfoscado', fr, u0 + (u1 - u0) * i / 6, y, u0 + (u1 - u0) * (i + 1) / 6, y + h, .002, K.enf('#c9a262'))
    V.letras(B, 'TAPES', fr.sub(3.35, y + 1.42, .003), .34, .006, '#23483c', 'romana', 0, ancho=1.25)
    V.letras(B, 'VERMUT', fr.sub(3.3, y + 1.0, .003), .28, .006, '#8a4438', 'romana', 0, ancho=1.35)
    f2 = C.reves(fr, L, -.24)
    for i in range(14):
        B.box_frame('mp_madera', f2, L * i / 14 + .004, L * (i + 1) / 14 - .004, 0 + y, y + 1.5, 0, .02, C.gris(NOGAL, .8 + .35 * ((i * 7) % 5) / 5), 'vc', 'frlt')
    B.box_frame('mp_madera', f2, 0, L, y + 1.5, y + 1.56, 0, .05, NOGAL, 'vc', 'ftb')
    for i, k in enumerate(('surf_2', 'pareo_0', 'postals')):
        cuadro(B, f2, 1.0 + 1.6 * i, y + 1.92, .5, .42, k)
    # almacén
    for x, z, n_ in ((-3.1, -3.6, 3), (-3.1, -2.9, 2), (3.0, -1.7, 4)):
        for i in range(n_):
            ctx.prop('crate_fruit_02', x, z, .1 * i, y=y + .27 * i)


def _pared(p, q):
    """Cara de dentro de una pared: p es el extremo que queda a la izquierda mirándola desde la sala."""
    L = math.dist(p, q)
    U = ((q[0] - p[0]) / L, 0.0, (q[1] - p[1]) / L)
    return Frame((p[0], 0.0, p[1]), U, (0, 1, 0), (-U[2], 0.0, U[0])), L


def _azulejos(B, fr, u0, u1, v0, v1, col='#ddd3ba', cenefa='#4a7a68'):
    n = max(1, int(math.ceil((u1 - u0) / .9 - .2)))
    for i in range(n):
        a, e = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        C.quad(B, 'mp_azulejo', fr, a, v0, e, v1 - .15, .012, P.tinte('mp_azulejo', col))
        C.quad(B, 'mp_azulejo', fr, a, v1 - .15, e, v1, .012, P.tinte('mp_azulejo', cenefa))
        if v1 - v0 > .9:
            B.box_frame('mp_madera', fr, a, e, v1, v1 + .05, 0, .03, NOGAL, 'vc', 'ftb')


_sub = K.sub


# ================================================================== apartamentos blancos
def apartamentos(O):
    B, ctx = O.B, O.ctx
    A, D = V.cuerpo(O, S.APARTAMENTOS + '_part1'), V.cuerpo(O, S.APARTAMENTOS + '_part5')
    V.fachada(O, A, cornisa=2, cornisa_col='#f2f2ee', imposta='#4fa3ad', recerco='#dfe6e2', reja='#dcdcd6', rejas=1.0, aires=.16, toldos=.10, toldo_col=('#4a6a85', '#4a6a85'), bajante_col='#e2e0d8', clave='ap', macetas=.2, tendederos=0, antenas=2, puertas=False)
    V.fachada(O, D, cornisa=1, cornisa_col='#f2f2ee', imposta='#4fa3ad', recerco='#dfe6e2', aires=.2, clave='ap5', bajante_col='#e2e0d8', antenas=1)
    y1, y2 = A.y + S.AP_PB, A.y + S.AP_PB + S.AP_PISO
    n = V.pano(O, A, (-25.0, -19.5))
    for y in (y1, y2):
        for k, (a, e) in enumerate(((3.0, 9.0), (15.5, 21.5))):
            V.balcon(O, n.fr, a, e, y, .9, 1.0, ('apn', round(y), k), 2.95, vida=1.3, divide=False, toldos=.55, colores=('#4a6a85', '#4a6a85'))
    s = V.pano(O, A, (-28.0, -5.6))
    for y in (y1, y2):
        V.balcon(O, s.fr, .3, s.W - .3, y, 1.3, 1.0, ('aps', round(y)), 2.95, vida=1.3, divide=False, toldos=.6, colores=('#4a6a85', '#e6dcc2'))
    d = V.pano(O, D, (-20.0, -9.0))
    for y in (D.y + S.AP_PB, D.y + S.AP_PB + S.AP_PISO):
        for k, (a, e) in enumerate(((.4, 6.2), (6.7, d.W - .4))):
            V.balcon(O, d.fr, a, e, y, 1.4, 1.0, ('apd', round(y), k), 2.95, vida=1.3, toldos=.6, colores=('#4a6a85', '#e6dcc2'))
    # zócalo a nivel, bien enterrado: en las dos caras de los lados el suelo dibujado queda hasta 65 cm por debajo del calculado y se veía la calle por debajo del muro
    for p, v in (((-28.0, -5.6), None), ((-13.0, -21.7), None), ((-34.5, -8.2), 22.57), ((-26.0, -18.5), 22.57)):
        o = V.pano(O, A, p)
        t = v or max(o.suelo(o.W * i / 12) for i in range(13)) + .55
        V.faja(B, o, 0, K.enf('#4f8f9a'), 'mp_enfoscado', .032, v=t, remate='#e6ebe8', trozo=1.8, hondo=.9)
    o = V.pano(O, A, (-28.0, -5.6))
    V.aplique(O, o.fr, 3.1, 24.35, 0, 620, 2700, 'tortuga', .6)
    K.calca(B, 'revetlla', o.fr, 4.35, 23.95, .005, trozo=0, giro=.02)
    # portal: puerta de vidrio, marquesina con el nombre, buzones y luz
    o = V.pano(O, A, (-34.5, -8.2))
    for h in o.H:
        if h.tipo == 'p':
            fr, W, H = o.fr, h.u1 - h.u0, h.v1 - h.v0
            f = fr.sub(h.u0, h.v0, -.165)
            for a, e, v0, v1 in ((0, .07, 0, H), (W - .07, W, 0, H), (.07, W - .07, H - .07, H), (.07, W - .07, 0, .16), (.07, W - .07, 1.0, 1.06)):
                B.box_frame('flat', f, a, e, v0, v1, 0, .05, K.liso('#4fa3ad', .45, .8), 'vc', 'frltb')
            P.ventana(B, f, .07, .16, W - .07, H - .07, .02, 'escalera', .20)
            a, e, v = h.u0 - .6, h.u1 + .6, h.v1 + .28
            B.box_frame('mp_hormigon', fr, a, e, v, v + .12, 0, 1.0, (1.5, 1.47, 1.4, 1), 'vc', 'frltb')
            mat, col, modo = _emit(ctx, (1.0, .86, .62), .22)
            C.quad(B, mat, fr, a + .3, v + .002, a + .3, v + .002, 0, col, modo) if False else B.quad_uv(mat, [fr.p(h.u0 + .1, v - .004, .35), fr.p(h.u1 - .1, v - .004, .35), fr.p(h.u1 - .1, v - .004, .60), fr.p(h.u0 + .1, v - .004, .60)], [(0, 0), (1, 0), (1, 1), (0, 1)], col, modo)
            if ctx.noche:
                F.interior(ctx, fr.p((a + e) / 2, v - .12, .5), 'portal', 1100, 3000)
            K.rotulo(B, 'interfon', fr, h.u1 + .30, h.v0 + 1.35, .02, dorso=False)
            K.rotulo(B, 'bustia', fr, h.u0 - .72, h.v0 + 1.25, .05, dorso=False)
            B.box_frame('flat', fr, h.u0 - 1.19, h.u0 - .25, h.v0 + .90, h.v0 + 1.60, 0, .048, K.liso('#8d9092', .4), 'vc', 'frltb')
            V.letras(B, 'APARTAMENTS LA GAVINETA', fr.sub(h.u0 - 1.0, v + .30, 0), .20, .03, '#2f6f78', 'gotica', .02, ancho=3.0)
    K.letras(B, 'LA GAVINETA', n.fr.sub(10.2, A.cima - 1.35, 0), .52, .05, '#3f8c98', 'gotica', .03, ancho=4.6)
    # sillas y toallas en la bandeja redonda de la esquina; murete de Espenyals
    r = b.azar('bandeja', 2)
    T = V.cuerpo(O, S.APARTAMENTOS + '_part3')
    for i in range(1, 4):
        fr, W = b.marco(T.ring[i], T.ring[(i + 1) % len(T.ring)])
        for y in (T.y + S.AP_PB,):
            for u in ([.5] if W < 1.5 else [.6, 1.5, 2.5]):
                if u < W - .3 and r.random() < .75:
                    V.toalla(B, fr, u, y + 1.03, .025, ('b', i, u), .62, .7)


# ================================================================== galería de servicios
LOCALES = [   # u de la persiana, rótulo del atlas (o letras propias), luz
    (2.85, 'f_roda', .55), (8.35, None, 0.0), (13.85, 'f_ones', .0), (19.35, None, .0), (24.75, 'f_salobre', .45)]


def servicios(O):
    B, ctx = O.B, O.ctx
    c = V.cuerpo(O, S.SERVICIOS + '_part1')
    V.fachada(O, c, cornisa=1, cornisa_col='#c9c6ba', recerco='#c3c0b4', reja='#3f5a48', rejas=.8, aires=.35, toldos=0, clave='serv', bajantes=1, tendederos=0, macetas=0, puerta_col=VERDE_SERV, manchas=1.3)
    o = V.pano(O, c, (-52.0, 7.3))
    fr, W, y0, yg = o.fr, o.W, S.S_SUELO, S.S_GAL
    techo = yg - S.GALERIA['canto']
    r = b.azar('serv', 5)
    # zócalo de piedra y franja verde de los locales
    V.faja(B, o, 0, C.gris(P.revoco('piedra')[1], .8), 'mp_piedra', .034, v=y0 + .95, remate='#8d8b83')
    for u0, u1 in V.tramos_en(o, techo - .42):
        C.quad(B, 'mp_enfoscado', fr, u0, techo - .50, u1, techo - .05, .012, K.enf('#4f7a63'))
    for k, (u, nombre, luz) in enumerate(LOCALES):
        a, e, v0, v1 = u - 1.45, u + 1.45, y0 + .05, y0 + 3.05
        K.caja(B, fr, a - .10, e + .10, v1 - .02, v1 + .22, 0, .16, K.liso('#8f9496', .45), 'frltb')      # cajón de la persiana
        for x in (a, e):
            B.box_frame('flat', fr, x - .03, x + .03, v0, v1, -.16, .02, K.liso('#6d7275', .5), 'vc', 'frl')
        for j in range(3):                                                         # lamas con candado y suciedad
            K.calca(B, 'greix_a', fr, u + r.uniform(-1, 1), v0 + r.uniform(.3, 1.4), -.150, .6, .6, r.uniform(.3, .7), trozo=0)
        B.box_frame('flat', fr, u - .10, u + .10, v0 + .02, v0 + .09, -.155, -.11, K.liso('#4a4d50', .4), 'vc', 'frlt')
        K.calca(B, 'ovell_linia', fr, u, v0 + .10, -.150, 1.9, .26, .9, trozo=0)
        if nombre:
            C.cartel(B, fr, nombre, u, techo - .28, 2.9, luz)
            if luz and ctx.noche:
                F.rotulo(ctx, fr.p(u, techo - .28, .10), fr.W, 2.8, .42, K=4000, luminancia=140)
        elif k == 1:
            V.letras(B, 'BUGADERIA', fr.sub(u - 1.2, techo - .40, .012), .24, .03, '#e6dcc2', 'gotica', .01, ancho=2.4)
        else:
            V.letras(B, 'TALLER NÀUTIC', fr.sub(u - 1.3, techo - .40, .012), .22, .03, '#e6dcc2', 'gotica', .01, ancho=2.6)
    # fluorescentes, tubos y bajante bajo la losa; luz de galería cada dos locales
    for u in (5.6, 11.1, 16.6, 22.1, 27.5):
        f = Frame(fr.p(u, techo, 1.15), fr.U, (0, 1, 0), fr.W)
        on = u in (5.6, 16.6, 27.5)
        K.caja(B, f, -.62, .62, -.09, 0, -.07, .07, K.liso('#cfcdc4', .45), 'frlkb')
        mat, col, modo = _emit(ctx, (.92, 1.0, .90), .55 if on else 0.0)
        if on:
            B.box_frame(mat, f, -.58, .58, -.115, -.09, -.02, .02, col, modo, 'frlkb')
            if ctx.noche:
                F.tubo(ctx, f.p(0, -.16, 0), fr.U, 1.2, 1500, 4300)
        else:
            B.box_frame('flat', f, -.58, .58, -.115, -.09, -.02, .02, K.liso('#d9d7cf', .3), 'vc', 'frlkb')
    B.tube('flat', [fr.p(.3, techo - .10, .25), fr.p(W - .3, techo - .10, .25)], .022, seg=5, color=K.liso('#b9b6ad', .5))
    B.tube('flat', [fr.p(.3, techo - .16, .33), fr.p(W * .6, techo - .16, .33), fr.p(W * .6, techo - .16, .06), fr.p(W * .6, y0 + 1.4, .06)], .014, seg=5, color=K.liso('#c09a4c', .5))
    V.cable(B, fr, [(.2, techo - .56, .03), (W - .2, techo - .54, .03)], .016)
    V.contadores(B, fr, 10.15, y0 + .85, 3, 'serv', 1.6)
    V.contadores(B, fr, 21.2, y0 + .95, 2, 'serv2', 1.6)
    # carteles en pilares y paredes
    for u, v, k in ((5.45, 1.75, None), (11.95, 1.6, 'revetlla'), (16.35, 1.55, 'full_a'), (16.65, 1.6, 'full_b'), (21.95, 1.95, 'correfoc'), (26.75, 1.5, 'restes')):
        if k:
            K.calca(B, k, fr, u, y0 + v, .036 if v < 1.0 else .004, trozo=0, giro=r.uniform(-.05, .05))
    for k in range(7):
        u = .15 + (W - .3) * k / 6
        q = fr.sub(u, 0, S.GALERIA['vuelo'] - .15)
        g = o.suelo(u, S.GALERIA['vuelo'])
        for f in (q.sub(0, 0, .125), C.reves(q.sub(0, 0, -.125), 0)):
            C.quad(B, 'mp_enfoscado', f, -.125, g - .1, .125, g + 1.0, .004, K.enf('#4f7a63'))
            if k in (1, 3, 4):
                K.calca(B, ('full_a', 'full_b', 'adhesius', 'havaneres')[k % 4], f, 0, g + 1.55, .006, .22, .31, trozo=0)
    # canto de la losa con goterón, bajo la barandilla
    f = fr.sub(0, 0, S.GALERIA['vuelo'])
    V.moldura(B, f, 0, W, yg, [(-.17, 0), (-.17, .05), (-.05, .05), (0, .03)], K.enf('#d5d3c9'), k0=None, k1=None)
    for u in (3, 9.5, 15, 21, 26.4):
        K.calca(B, 'xorro_ampit', f, u, yg - .17, .052, 1.5, .24, .9, trozo=0, parte=(0, .3, 1, 1))
    # arriba: aparatos sobre la cubierta y tendido de la galería
    for u in (6.6, 12.9, 24.6):
        V.aire(O, fr, u, yg + 1.0, ('gal', u), False)
    V.cable(B, fr, [(.4, yg + 2.45, .02), (W - .4, yg + 2.5, .02)], .014)
    for u in (4.0, 15.6, 21.4):
        V.aplique(O, fr, u, yg + 2.2, 0, 300, 3000, 'tortuga')
    for u in (3.4, 7.6, 16.4, 25.2):
        p = fr.p(u, yg, .35)
        V.maceta(O, p[0], p[1], p[2], ('gal', u), .52 if u > 10 else .4)
    # delante: contenedores no; un banco, macetones y la moto de reparto que no está: cajas del taller
    for u, w in ((1.1, .35), (17.0, .30), (11.3, .32)):
        p = fr.p(u, 0, w)
        V.maceta(O, p[0], O.suelo(p[0], p[2]), p[2], ('pie', u), .55)
    p = fr.p(22.3, 0, .45)
    for i in range(3):
        ctx.prop('crate_fruit_02', p[0] + .1 * i, p[2] - .55 * (i > 1), .67 + .1 * i, y=O.suelo(p[0], p[2]) + (.27 * i if i < 2 else 0))
    # trasera: tendederos y trastos
    t = V.pano(O, c, (-45.7, 16.1))
    for u in (4.0, 14.6, 21.9):
        V.tendedero(B, t.fr, u - .2, u + 1.6, yg + .85, .5, 2, ('tras', u))
    for u in (3.8, 10.8, 18.4, 25.6):
        V.aplique(O, t.fr, u, y0 + 2.75, 0, 420, 2700, 'tortuga')
    # testero de la escalera: por ahí se cruza a los apartamentos, y estaba a oscuras
    n = V.pano(O, c, (-38.0, 2.0))
    for q in (n, t):
        V.faja(B, q, 0, K.enf('#4f7a63'), 'mp_enfoscado', .03, v=y0 + .92, remate='#c3c0b4', trozo=1.6)
    for u in (3.55, 7.15):
        V.aplique(O, n.fr, u, y0 + 2.70, 0, 520, 2700, 'tortuga')
    V.contadores(B, n.fr, 7.0, y0 + 1.05, 1, 'testero', 1.2)
    K.calca(B, 'full_a', n.fr, 3.2, y0 + 1.60, .005, trozo=0, giro=.04)
    K.calca(B, 'correfoc', n.fr, 3.75, y0 + 1.62, .005, trozo=0, giro=-.03)


# ================================================================== casas de Tortosa
def casas(O):
    R = '6820702CF2462S'
    com = dict(recerco='#f0e4d0', imposta='#f0e4d0', reja='#33291f', bajante_col='#a5826a', aires=.15, toldos=.14, macetas=.25, tendederos=.12, clave='702')
    for k in (2, 3, 4):
        V.fachada(O, V.cuerpo(O, f'{R}_part{k}'), cornisa=2, antenas=k == 3, canalon='#a5826a', marquesina=True, **com)
    V.fachada(O, V.cuerpo(O, R + '_part1'), cornisa=3, clave='702')
    a = V.cuerpo(O, R + '_part2')
    o = V.pano(O, a, (-5.1, 30.55))
    V.balcon(O, o.fr, .3, o.W - .3, a.y + a.pb, 1.0, 1.0, '702', 2.8, vida=1.5, divide=False, toldos=.9, colores=('#4b6a5e', '#e6dcc2'))
    R = '6820703CF2461N'
    V.fachada(O, V.cuerpo(O, R + '_part1'), recerco='#9bb5ae', reja='#dcdcd6', rejas=1, bajante_col='#c9c6bc', aires=.1, macetas=.3, marquesina=True, puerta_col='#3f6f78', clave='703a', antenas=1)
    V.fachada(O, V.cuerpo(O, R + '_part2'), recerco='#efe9da', reja='#2f5a4c', rejas=1, bajante_col='#8f7a62', aires=.1, macetas=.3, marquesina=True, puerta_col='#6d2f2f', clave='703b', antenas=1)
    R = '6820704CF2461N'
    a = V.cuerpo(O, R + '_part1')
    V.fachada(O, a, cornisa=2, cornisa_col='#efe6d6', imposta='#c4a272', recerco='#efe6d6', reja='#2a2a2c', aires=.18, toldos=.18, macetas=.2, tendederos=.2, clave='704', antenas=1, puerta_col='#3f5a48', bajante_col='#b9a88c')
    V.fachada(O, V.cuerpo(O, R + '_part2'), cornisa=1, cornisa_col='#efe6d6', recerco='#efe6d6', reja='#2a2a2c', clave='704b', bajante_col='#b9a88c')
    o = V.pano(O, a, (-38.5, 30.2))
    V.balcon(O, o.fr, .3, o.W - .3, a.y + a.pb, 1.1, 1.0, '704', 2.8, vida=1.5, divide=False, toldos=.9, colores=('#8a4438', '#e6dcc2'))


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    O = V.obra(B, ctx)
    for fn in (bar, apartamentos, servicios, casas):
        t = B.tri_count
        fn(O)
        print(f'[v_sur] {fn.__name__}: {B.tri_count - t} triángulos')
