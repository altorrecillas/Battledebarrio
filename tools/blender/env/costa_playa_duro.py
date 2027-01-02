"""Lámina `mp_playa`: lo que es de madera, corten, hormigón y metal en el paseo y en la playa. Ver costa_playa.py."""
import math
import random

from mathutils import Matrix, Vector

import costa_playa as K
from costa_playa import M, arena, caja, copia, core, encoge, export, geo, giro, hx, mats, material, Molde, mueve, objeto, ondula, pon, rad, tablas, text2d, tornillo

ATLAS = 'mp_playa'
cajas = export.col_boxes


def ob(nombre, *a, **k):
    return objeto(ATLAS, nombre, *a, **k)


@material
def tierra():
    return mats.smart('tierra', hx('#8a6c48'), .95, 0, var=.16, micro=1.0, micro_scale=42, bevel=0, bump_dist=.012, layers=[
        mats.chips(color=hx('#b39a78'), amount=.55, rough=.9, metal=0, scale=30, dh=.6, edge_boost=0), mats.chips(color=hx('#4a3a28'), amount=.35, rough=.95, metal=0, scale=17, dh=-.3, edge_boost=0)])


@material
def negro_mate():
    return mats.smart('negro_mate', (.016, .015, .014), .7, 0, var=.1, bevel=0, layers=[mats.dust(amount=.3)])


@material
def gris_pintado():
    return M._pintado('gris_pintado', hx('#5c666b'), gasto=.3, oxido=.10, polvo=.2)


@material
def azul_marino():
    return M._pintado('azul_marino', hx('#25465c'), gasto=.36, oxido=.16, polvo=.2)


@material
def blanco_pintado():
    return M._madera('blanco_pintado', hx('#d8d3c6'), rough=.6, sol=.3)


def lamina_xz(nombre, w, h, mat):
    """Plano de pie que mira a −y (el `geo.plane` en 'XZ' sale mirando a +y)."""
    o = geo.plane(nombre, w, h, (0, 0, 0), mat, 'XZ')
    o.data.flip_normals()
    return o


def cartel(nombre, w, h, items, fondo, pxm=560, rough=.5, desgaste=.14, base=None):
    """Plano de w × h (mira a −y) con un dibujo impreso. items en píxeles de un lienzo de w·pxm × h·pxm, origen abajo a la izquierda."""
    W, H = int(w * pxm), int(h * pxm)
    img = text2d.graphic(nombre, W, H, items, bg=fondo)
    m = mats.smart(nombre, base or fondo, rough, 0, var=.03, bevel=0, layers=[
        mats.decal(img, lambda nb: nb.vscale(nb.uv('dUV'), (1 / w, 1 / h, 1)), rough=rough, wear=desgaste, wear_scale=34),
        mats.scratches(color=(.6, .58, .52), amount=.3, rough=.7, metal=0, scale=3), mats.streaks(color=(.25, .21, .15), amount=.30), mats.fade(amount=.3, lighten=.1, desat=.2, z0=0, z1=2)])
    return pon(lamina_xz(nombre, w, h, m), 1.0)


# ------------------------------------------------------------------------------------------------------------------ banco y jardinera
@ob('mp_banco_bloque', 'concrete', 'street', lod=((13, .5), (34, .28)), notas='Banco doble de bloque de hormigón blanco, con respaldo macizo en medio y asientos de listones por los dos lados: 2,60 × 0,90 × 0,95 m. Cubre agachado.')
def banco_bloque():
    m = K.hormigon_blanco()
    perf = [(-.400, 0), (.400, 0), (.400, .060), (.450, .085), (.450, .400), (.436, .414), (.420, .414), (.420, .440), (.145, .440), (.100, .925), (.075, .950), (-.075, .950), (-.100, .925), (-.145, .440),
            (-.420, .440), (-.420, .414), (-.436, .414), (-.450, .400), (-.450, .085), (-.400, .060)]
    o = geo.extrude('bloque', perf, 1.297, m, 'YZ', .0015, bevel=.010, seg=2)
    o = pon(encoge(encoge(M.comparte(o, lambda n, c: c.y > .01 and abs(n.x) < .5, (.65, 0)), lambda n, c: n.z < -.9, .2), lambda n, c: n.x < -.9, .25), 1.05)
    P = [o, copia(o, rot=(0, 0, 180))]
    L = tablas(K.teca(), 1.22, .074, .026, 3, r=.005, seg=2)
    for s in (-1, 1):
        for x in (-.65, .65):
            for y in (.190, .272, .354):
                P.append(L((x, s * y, .453), (0, 0, 180 if s > 0 else 0)))
    t = tornillo(.005, .003, (0, 0, 0))
    P += [copia(t, (x + d, s * y, .466)) for s in (-1, 1) for x in (-.65, .65) for d in (-.5, .5) for y in (.190, .272, .354)]
    return P, cajas([((0, 0, .235), (2.6, .90, .47)), ((0, 0, .69), (2.6, .24, .52))])


@ob('mp_jardinera', 'metal', 'street', lod=((13, .5), (34, .28)), notas='Jardinera de chapa corten con tierra a 0,96 m: 2,60 × 0,90 × 1,05 m. Las plantas se ponen aparte, encima. Cubre agachado.')
def jardinera():
    C = K.corten()
    L, W, H = 1.30, .45, 1.04
    P = [caja((2 * L - .14, 2 * W - .14, .07), (0, 0, .035), negro_mate(), 0, 1, .2)]
    # cada costado, una chapa con sus dos dobleces; frente y trasera comparten texeles
    frente = geo.loft('frente', [[(-L, -W, .055), (0, -W - .003, .055), (L, -W, .055)], [(-L, -W, .30), (0, -W - .010, .30), (L, -W, .30)], [(-L, -W, .78), (0, -W - .012, .78), (L, -W, .78)], [(-L, -W, H - .006), (0, -W - .002, H - .006), (L, -W, H - .006)],
                                 [(-L + .004, -W + .004, H), (0, -W + .003, H), (L - .004, -W + .004, H)], [(-L + .05, -W + .05, H), (0, -W + .05, H), (L - .05, -W + .05, H)], [(-L + .05, -W + .05, H - .10), (0, -W + .05, H - .10), (L - .05, -W + .05, H - .10)]], C, closed=False, smooth_angle=30)
    frente = pon(frente, 1.0)
    lado = pon(geo.loft('lado', [[(L, -W, .055), (L, 0, .055), (L, W, .055)], [(L, -W, .5), (L + .005, 0, .5), (L, W, .5)], [(L, -W, H - .006), (L, 0, H - .006), (L, W, H - .006)], [(L - .004, -W + .004, H), (L - .004, 0, H), (L - .004, W - .004, H)], [(L - .05, -W + .05, H), (L - .05, 0, H), (L - .05, W - .05, H)],
                                 [(L - .05, -W + .05, H - .1), (L - .05, 0, H - .1), (L - .05, W - .05, H - .1)]],
                        C, closed=False, smooth_angle=30), 1.0)
    P += [frente, copia(frente, rot=(0, 0, 180)), lado, copia(lado, rot=(0, 0, 180))]
    nervio = pon(geo.box('nervio', (.012, .020, H - .09), (0, 0, 0), C, bevel=.002, seg=1), .5)
    P += [copia(nervio, (x, s * (W + .008), .055 + (H - .09) / 2)) for s in (-1, 1) for x in (-L * .5, 0, L * .5)]
    s = geo.plane('tierra', 2 * L - .10, 2 * W - .10, (0, 0, H - .085), tierra(), 'XY', 14, 6)
    ondula(s, .030, 3.1, 4, (0, 0, 1))
    P.append(pon(s, .8))
    a = random.Random(3)
    c = [pon(ondula(geo.sphere('canto', .04, 7, 5, (0, 0, 0), K.granito_pardo(), .7), .012, 18, k), .7) for k in range(3)]
    for k in range(13):
        P.append(Molde([c[k % 3]])((a.uniform(-1.15, 1.15), a.choice((-1, 1)) * a.uniform(.24, .36), H - .075), (0, a.uniform(0, 40), a.uniform(0, 360)), (a.uniform(.7, 1.5),) * 3))
    P += [copia(c[k], (-.9 + .8 * k, .1, H - .07)) for k in range(3)]
    return P, cajas([((0, 0, H / 2), (2 * L, 2 * W, H))])


# ------------------------------------------------------------------------------------------------------------------ pantallas
def _canas(w, h, fondo, loc, semilla, peso=1.0, lados=True):
    """Paño de cañizo de w × h y `fondo` de grueso, con el remate desigual. Devuelve las piezas."""
    C = K.canizo()
    a = random.Random(semilla)
    nx, nz = max(4, int(w / .16)), 5
    def cara(y, s):
        filas = []
        for j in range(nz + 1):
            f = []
            for i in range(nx + 1):
                x = -w / 2 + w * i / nx
                z = h * j / nz + (a.uniform(-.045, .030) if j == nz else 0)
                f.append((x, y + .010 * math.sin(i * 1.7 + j * 2.1 + semilla) * (1 if 0 < i < nx else 0), z))
            filas.append(f)
        o = geo.loft('canas', filas, C, closed=False, smooth_angle=60, flip=s > 0)
        return pon(o, peso)
    P = [cara(-fondo / 2, -1)]
    d = core.duplicate(P[0])
    P.append(mueve(d, giro(0, 0, 180)))
    if lados:
        e = pon(geo.loft('canto', [[(w / 2, -fondo / 2, z), (w / 2 + .012, 0, z), (w / 2, fondo / 2, z)] for z in (0, h * .5, h - .02)], C, closed=False, smooth_angle=60), peso)
        P += [e, copia(e, rot=(0, 0, 180))]
    t = pon(geo.plane('tapa', w, fondo, (0, 0, h - .008), K.brezo(), 'XY'), .5)
    P.append(t)
    # cuatro cañas sueltas que asoman por arriba
    s = pon(geo.tube('cana', [(0, 0, 0), (.006, 0, .18), (.004, 0, .34)], .0065, 5, C), .5, True)
    for k in range(int(w * 5)):
        P.append(copia(s, (a.uniform(-w / 2 + .05, w / 2 - .05), a.choice((-1, 1)) * (fondo / 2 - .012), h - .30 + a.uniform(-.02, .05)), (a.uniform(-4, 4), a.uniform(-4, 4), a.uniform(0, 360))))
    core.delete(s)
    for o in P:
        core.translate_mesh(o, loc)
    return P


def _pantalla(semilla, rustica):
    """Base de jardinera de 1,40 de fondo y, en medio, la pantalla doble de cañizo entre pies derechos, hasta 2,40 m."""
    a = random.Random(semilla)
    L, W = 1.70, .70
    P = []
    if rustica:                                                                        # traviesas de madera
        T = tablas(K.pino(), 3.38, .118, .070, 3, r=.008, seg=2, semilla=semilla)
        T2 = tablas(K.pino(), 1.26, .118, .070, 2, r=.008, seg=2, semilla=semilla + 9)
        for j in range(4):
            z = .062 + .122 * j
            P += [T((0, s * (W - .035), z), (90 if s < 0 else -90, 0, 0)) for s in (-1, 1)]
            P += [T2((s * (L - .046), 0, z), (90, 0, 90 * s)) for s in (-1, 1)]
        for s in (-1, 1):
            for x in (-L + .012, -.57, .57, L - .012):
                P.append(caja((.05 if abs(x) < 1 else .024, .012, .48), (x, s * (W + .004), .25), K.corten(), .002, 1, .5))
        alto = .49
    else:                                                                              # bloque de hormigón blanco con zócalo remetido
        perf = [(-W + .04, 0), (W - .04, 0), (W - .04, .05), (W, .07), (W, .47), (W - .02, .49), (W - .11, .49), (W - .11, .36), (-W + .11, .36), (-W + .11, .49), (-W + .02, .49), (-W, .47), (-W, .07), (-W + .04, .05)]
        o = geo.extrude('base', perf, 1.697, K.hormigon_blanco(), 'YZ', .0015, bevel=.007, seg=1)
        o = pon(encoge(encoge(M.comparte(o, lambda n, c: c.y > .01 and abs(n.x) < .5, (.85, 0)), lambda n, c: n.z < -.9, .2), lambda n, c: n.x < -.9, .25), .9)
        P += [o, copia(o, rot=(0, 0, 180))]
        q = caja((.10, 2 * W - .1, .13), (L - .052, 0, .42), K.hormigon_blanco(), .006, 1, .6)
        P += [q, copia(q, rot=(0, 0, 180))]
        alto = .49
    s = geo.plane('tierra', 2 * L - .2, 2 * W - .2, (0, 0, alto - .06), tierra(), 'XY', 16, 8)
    P.append(pon(ondula(s, .035, 3.3, semilla, (0, 0, 1)), .6))
    # pies derechos y travesaños
    F = .46                                                                            # grueso de la pantalla
    V = tablas(K.pino(), 2.02, .09, .09, 2, r=.007, seg=2, semilla=semilla + 3)
    for x in (-L + .10, 0, L - .10):
        for y in (-F / 2 - .03, F / 2 + .03):
            P.append(V((x, y, .38 + 1.01), (0, -90, 0)))
    H = tablas(K.pino(), 3.34, .09, .038, 2, r=.005, semilla=semilla + 5)
    for z in (.62, 1.42, 2.28):
        P += [H((0, s * (F / 2 + .030), z), (90, 0, 0)) for s in (-1, 1)]
    tapa = tablas(K.pino(), 3.40, .30, .032, 1, r=.006, semilla=semilla + 6)
    P += [tapa((0, s * .155, 2.382), (s * 2.0, 0, 0)) for s in (-1, 1)]
    P += _canas(3.20, 1.90, F, (0, 0, .44), semilla)
    P += [copia(tornillo(.006, .004, (0, 0, 0)), (x, -F / 2 - .050, z), (90, 0, 0)) for x in (-L + .10, 0, L - .10) for z in (.62, 1.42, 2.28)]
    return P, cajas([((0, 0, .245), (3.4, 1.4, .49)), ((0, 0, 1.445), (3.4, F + .13, 1.91))])


@ob('mp_panel_canizo', 'wood', 'street', lod=((14, .45), (36, .22)), notas='Pantalla doble de cañizo sobre jardinera de hormigón blanco: 3,40 × 1,40 × 2,40 m. Maciza: tapa la vista y para balas. Plantas aparte, en los 40 cm de tierra de cada lado (y = 0,43).')
def panel_canizo():
    return _pantalla(5, False)


@ob('mp_panel_canizo_02', 'wood', 'street', lod=((14, .45), (36, .22)), notas='La misma pantalla sobre cajón de traviesas de madera con herrajes de corten. Mismas medidas: se alternan.')
def panel_canizo_02():
    return _pantalla(11, True)


def _mapa(W, H):
    """Plano inventado de la cala y la historia de su torre, para el panel informativo."""
    az, ar, tx, ro, bl = hx('#3c86a0'), hx('#e2cfa2'), hx('#33413f'), hx('#b0603a'), hx('#f2ede0')
    ver = hx('#7f9557')
    I = [dict(rect=(0, H - .15 * H, W, H), color=hx('#27586c')), dict(text='LA CALA DE LES SIRENES', font='gothic_demi', size=.088 * H, x=.03 * W, y=H - .112 * H, color=bl, align='LEFT'),
         dict(text='roca · mar · pinar', font='gothic_book', size=.055 * H, x=.97 * W, y=H - .102 * H, color=hx('#a9cdd6'), align='RIGHT')]
    x0, x1, y0, y1 = .03 * W, .56 * W, .06 * H, .80 * H
    I.append(dict(rect=(x0, y0, x1, y1), color=az))
    q = lambda u, v: (x0 + u * (x1 - x0), y0 + v * (y1 - y0))                                                                             # noqa: E731
    costa = [(0, .52), (.06, .50), (.12, .40), (.17, .37), (.22, .46), (.27, .60), (.35, .66), (.44, .64), (.50, .56), (.53, .42), (.60, .33), (.70, .30), (.78, .36), (.83, .50), (.90, .58), (1, .60)]
    I.append(dict(poly=[q(*p) for p in [(u, v - .045) for u, v in costa] + [(1, 1), (0, 1)]], color=hx('#6fb3bd')))
    I.append(dict(poly=[q(*p) for p in costa + [(1, 1), (0, 1)]], color=ar))
    I.append(dict(poly=[q(u, v + (.10 if .2 < u < .5 or u > .8 else .03)) for u, v in costa] + [q(1, 1), q(0, 1)], color=ver))
    I.append(dict(poly=[q(0, .80), q(.25, .84), q(.5, .82), q(.75, .72), q(1, .84), q(1, .88), q(.75, .76), q(.5, .86), q(.25, .88), q(0, .84)], color=bl))
    for i, (u, v) in enumerate(((.10, .70), (.16, .62), (.24, .78), (.58, .60), (.66, .52), (.72, .60), (.62, .72), (.90, .76), (.40, .78), (.48, .74))):
        I.append(dict(circle=(*q(u, v), .018 * W), color=hx('#4f6b3c')))
    for n, (u, v) in zip('123', ((.38, .58), (.66, .40), (.14, .50))):
        I += [dict(circle=(*q(u, v), .030 * H), color=ro), dict(text=n, font='gothic_demi', size=.045 * H, x=q(u, v)[0], y=q(u, v)[1] - .016 * H, color=bl)]
    X, Y = q(.90, .16)                                                                                                                    # rosa de los vientos
    for g in range(4):
        c, s = math.cos(math.pi / 2 * g), math.sin(math.pi / 2 * g)
        I.append(dict(poly=[(X + c * .07 * H, Y + s * .07 * H), (X - s * .016 * H, Y + c * .016 * H), (X + s * .016 * H, Y - c * .016 * H)], color=bl))
    a = .60 * W
    I.append(dict(text='La torre que va caure', font='gothic_demi', size=.058 * H, x=a, y=.735 * H, color=ro, align='LEFT'))
    for i, t in enumerate(('Dalt del penya-segat hi havia una', 'torre rodona de guaita. El mar va anar', 'menjant la roca i un dia ja no hi era.', 'Encara en queden pedres al fons.')):
        I.append(dict(text=t, font='gothic_book', size=.036 * H, x=a, y=(.675 - .052 * i) * H, color=tx, align='LEFT'))
    tX, tY = .68 * W, .20 * H                                                                                                              # la torre, dibujada
    I += [dict(poly=[(tX - .055 * W, tY), (tX + .055 * W, tY), (tX + .046 * W, tY + .24 * H), (tX - .046 * W, tY + .24 * H)], color=hx('#c9a877')), dict(rect=(tX - .052 * W, tY + .235 * H, tX + .052 * W, tY + .262 * H), color=hx('#b18d5c')),
          dict(rect=(tX - .010 * W, tY + .12 * H, tX + .010 * W, tY + .17 * H), color=tx)] + [dict(rect=(tX + (k - .35) * .0215 * W, tY + .262 * H, tX + (k + .30) * .0215 * W, tY + .29 * H), color=hx('#b18d5c')) for k in (-2, -1, 0, 1, 2)]
    I.append(dict(poly=[(tX - .09 * W, tY), (tX + .09 * W, tY), (tX + .07 * W, tY - .05 * H), (tX - .01 * W, tY - .07 * H), (tX - .08 * W, tY - .04 * H)], color=hx('#b9794c')))
    for k, (cx, cy, s, c) in enumerate(((.86, .36, 1.0, '#3c86a0'), (.92, .27, .7, '#b0603a'), (.84, .19, .8, '#33413f'))):                       # tres peces
        cx, cy, r = cx * W, cy * H, .045 * W * s
        I += [dict(poly=[(cx + r * math.cos(t), cy + r * .42 * math.sin(t)) for t in [math.tau * i / 22 for i in range(22)]], color=hx(c)), dict(poly=[(cx - r * .85, cy), (cx - r * 1.45, cy + r * .42), (cx - r * 1.3, cy), (cx - r * 1.45, cy - r * .42)], color=hx(c)),
              dict(circle=(cx + r * .62, cy + r * .08, r * .07), color=bl)]
    I.append(dict(text='1 escala   2 mirador   3 pas de les roques', font='gothic_book', size=.032 * H, x=a, y=.065 * H, color=tx, align='LEFT'))
    return I


@ob('mp_panel_info', 'metal', 'street', lod=((16, .5), (40, .3)), notas='Panel informativo inventado (plano de la cala, la torre caída y los peces) en marco de corten sobre zócalo de hormigón: 3,00 × 0,60 × 2,30 m. Macizo.')
def panel_info():
    C = K.corten()
    perf = [(-.27, 0), (.27, 0), (.27, .05), (.30, .07), (.30, .40), (.26, .44), (-.26, .44), (-.30, .40), (-.30, .07), (-.27, .05)]
    z = geo.extrude('zocalo', perf, 1.497, K.hormigon_blanco(), 'YZ', .0015, bevel=.007, seg=1)
    z = pon(encoge(encoge(M.comparte(z, lambda n, c: c.y > .01 and abs(n.x) < .5, (.75, 0)), lambda n, c: n.z < -.9, .2), lambda n, c: n.x < -.9, .25), .9)
    P = [z, copia(z, rot=(0, 0, 180))]
    # cajón: dos hojas de chapa con canto doblado; la de atrás repite los texeles de las mitades
    hoja = pon(geo.extrude('hoja', [(0, .44), (1.43, .44), (1.43, 2.29), (1.42, 2.30), (0, 2.30)], .09, C, 'XZ', .0, bevel=.006, seg=1), .8)
    P += [hoja, copia(hoja, rot=(0, 0, 180))]
    for o in (copia(hoja, (0, .09, 0)), copia(hoja, (0, -.09, 0), (0, 0, 180))):
        P.append(o)
    w, h = 2.52, 1.42
    f = cartel('panel_cala', w, h, _mapa(int(w * 560), int(h * 560)), hx('#ece5d3'), rough=.36, desgaste=0)
    P.append(copia(f, (0, -.0965, 1.46)))
    marco = pon(geo.box('marco', (w + .08, .02, .036), (0, 0, 0), C, bevel=.003, seg=1), .6)
    for zz in (1.46 - h / 2 - .014, 1.46 + h / 2 + .014):
        P.append(copia(marco, (0, -.096, zz)))
    m2 = pon(geo.box('marco2', (h, .02, .036), (0, 0, 0), C, bevel=.003, seg=1), .6)
    P += [copia(m2, (s * (w / 2 + .014), -.096, 1.46), (0, 90, 0)) for s in (-1, 1)]
    t = tornillo(.008, .006, (0, 0, 0))
    P += [copia(t, (sx * (w / 2 + .014), -.106, 1.46 + sz * .55), (90, 0, 0)) for sx in (-1, 1) for sz in (-1, 0, 1)]
    # por detrás, tres pictogramas calados
    W, H = int(1.5 * 420), int(.5 * 420)
    bl = hx('#e9e2d2')
    I = []
    for i in range(3):
        cx = W * (i + .5) / 3
        I.append(dict(circle=(cx, H / 2, H * .44), color=bl, ring=H * .035))
        if i == 0:                                                                     # perro suelto no: una huella
            I += [dict(circle=(cx, H * .42, H * .11), color=bl)] + [dict(circle=(cx + dx * H, H * (.42 + dy), H * .05), color=bl) for dx, dy in ((-.14, .12), (-.05, .19), (.05, .19), (.14, .12))]
        elif i == 1:                                                                   # ola
            I += [dict(poly=[(cx - .24 * H, H * (.40 + .12 * k)), (cx - .08 * H, H * (.47 + .12 * k)), (cx + .08 * H, H * (.40 + .12 * k)), (cx + .24 * H, H * (.47 + .12 * k)), (cx + .24 * H, H * (.43 + .12 * k)), (cx + .08 * H, H * (.36 + .12 * k)), (cx - .08 * H, H * (.43 + .12 * k)), (cx - .24 * H, H * (.36 + .12 * k))], color=bl) for k in (0, 1)]
        else:                                                                          # papelera
            I += [dict(poly=[(cx - .13 * H, H * .62), (cx + .13 * H, H * .62), (cx + .10 * H, H * .28), (cx - .10 * H, H * .28)], color=bl), dict(rect=(cx - .17 * H, H * .65, cx + .17 * H, H * .70), color=bl)]
    img = text2d.graphic('picto_panel', W, H, I)
    m = mats.smart('pictos', hx('#6a3c27'), .8, 0, var=.16, bevel=0, layers=[mats.decal(img, lambda nb: nb.vscale(nb.uv('dUV'), (1 / 1.5, 1 / .5, 1)), rough=.6, wear=.3, wear_scale=40), mats.streaks(color=hx('#b0713f'), amount=.35)])
    P.append(copia(pon(lamina_xz('pictos', 1.5, .5, m), .8), (0, .0975, 1.55), (0, 0, 180)))
    return P, cajas([((0, 0, .22), (3.0, .6, .44)), ((0, 0, 1.37), (2.86, .20, 1.86))])


@ob('mp_jardinera_larga', 'wood', 'street', lod=((14, .5), (36, .25)), notas='Jardinera de traviesas con flejes de corten, para el cierre de los bancales: 4,60 × 1,20 × 1,40 m, tierra a 1,30. Plantas aparte. Maciza.')
def jardinera_larga():
    L, W, H, P = 2.30, .60, 1.40, []
    T = tablas(K.pino(), 2.285, .148, .070, 4, r=.009, seg=1, semilla=61)
    T2 = tablas(K.pino(), 1.05, .148, .070, 3, r=.009, seg=1, semilla=66)
    for j in range(9):
        z = .090 + .1525 * j
        for s in (-1, 1):
            P += [T((sx * 1.148, s * (W - .035), z), (90 if s < 0 else -90, 0, 0)) for sx in (-1, 1)]
            P.append(T2((s * (L - .038), 0, z), (90, 0, 90 * s)))
    P.append(caja((2 * L - .12, 2 * W - .12, .05), (0, 0, .03), negro_mate(), 0, 1, .2))
    fl = caja((.070, .010, 1.36), (0, 0, 0), K.corten(), .002, 1, .7)
    t = tornillo(.009, .007, (0, 0, 0))
    for s in (-1, 1):
        for x in (-L + .04, -1.15, 0, 1.15, L - .04):
            P.append(copia(fl, (x, s * (W + .002), .72)))
            P += [copia(t, (x, s * (W + .008), z), (90 * -s, 0, 0)) for z in (.17, .70, 1.30)]
    core.delete([fl, t])
    g = geo.plane('tierra', 2 * L - .13, 2 * W - .13, (0, 0, H - .10), tierra(), 'XY', 22, 6)
    P.append(pon(ondula(g, .035, 3.0, 9, (0, 0, 1)), .6))
    return P, cajas([((0, 0, H / 2), (2 * L, 2 * W, H))])


def _peces(W, H):
    """Lámina inventada de lo que se ve desde el mirador: fondo de roca, pradera de posidonia y peces de la costa, con su nombre en catalán."""
    bl, tx = hx('#f2ede0'), hx('#27414a')
    I = [dict(rect=(0, 0, W, H), color=hx('#4d9fb0')), dict(rect=(0, 0, W, .46 * H), color=hx('#3b86a0')), dict(rect=(0, 0, W, .20 * H), color=hx('#2f6f8d')), dict(rect=(0, .86 * H, W, H), color=hx('#27586c')),
         dict(text='QUÈ HI HA SOTA L\'AIGUA', font='gothic_demi', size=.075 * H, x=.04 * W, y=.895 * H, color=bl, align='LEFT')]
    I.append(dict(poly=[(0, 0), (W, 0), (W, .10 * H), (.86 * W, .17 * H), (.70 * W, .09 * H), (.52 * W, .15 * H), (.38 * W, .08 * H), (.20 * W, .18 * H), (.08 * W, .22 * H), (0, .17 * H)], color=hx('#a9683f')))
    a = random.Random(5)
    for k in range(46):                                                                # posidonia
        x = a.uniform(.02, .98) * W
        h, d = a.uniform(.07, .17) * H, a.uniform(-.02, .02) * W
        y = .05 * H + a.uniform(0, .06) * H
        I.append(dict(poly=[(x - .004 * W, y), (x + .004 * W, y), (x + d + .003 * W, y + h), (x + d - .001 * W, y + h)], color=hx(a.choice(('#3f6b45', '#5b8450', '#2f5640')))))
    for (x, y, r, c, c2, n) in ((.22, .68, .085, '#c7ccc8', '#27414a', 'sard'), (.62, .72, .070, '#d9a63c', '#b0603a', 'salpa'), (.80, .52, .095, '#8a5d3f', '#4a3226', 'nero'), (.36, .44, .060, '#3f8f7c', '#d9633a', 'donzella'), (.14, .36, .055, '#b0603a', '#f2ede0', 'serrà'), (.58, .32, .050, '#2a2c34', '#5b5f6c', 'castanyola')):
        x, y, r = x * W, y * H, r * W
        I += [dict(poly=[(x - r * .80, y), (x - r * 1.40, y + r * .42), (x - r * 1.22, y), (x - r * 1.40, y - r * .42)], color=hx(c2)), dict(poly=[(x - r * .3, y + r * .30), (x + r * .25, y + r * .60), (x + r * .45, y + r * .28)], color=hx(c2)),
              dict(poly=[(x + r * math.cos(t), y + r * .44 * math.sin(t)) for t in [math.tau * i / 26 for i in range(26)]], color=hx(c)), dict(poly=[(x - r * .18, y + r * .42), (x - r * .05, y + r * .43), (x - r * .05, y - r * .43), (x - r * .18, y - r * .42)], color=hx(c2)),
              dict(circle=(x + r * .64, y + r * .10, r * .10), color=bl), dict(circle=(x + r * .66, y + r * .10, r * .05), color=tx), dict(text=n, font='gothic_book', size=.040 * H, x=x, y=y - r * .44 - .052 * H, color=bl)]
    return I


@ob('mp_panel_mirador', 'wood', 'street', lod=((16, .5), (40, .3)), notas='Costado del mirador: cajón de lamas de madera con cantos de corten y una lámina de peces inventada por el lado de +z: 2,00 × 0,60 × 2,30 m. Macizo de arriba abajo.')
def panel_mirador():
    C, P = K.corten(), []
    L, W, H = 1.0, .30, 2.30
    z = geo.box('zocalo', (2 * L - .06, 2 * W - .06, .08), (0, 0, .04), C, bevel=.003, seg=1)
    P.append(pon(z, .6))
    q = tablas(K.teca(), 1.86, .098, .030, 5, r=.005, seg=1, semilla=71)
    for j in range(20):
        zz = .140 + .1065 * j
        P += [q((0, s * (W - .018), zz), (90 if s < 0 else -90, 0, 0)) for s in (-1, 1)]
    P.append(caja((1.9, 2 * W - .09, 2.18), (0, 0, 1.17), negro_mate(), 0, 1, .15))
    m = pon(geo.box('canto', (.055, 2 * W, H - .09), (0, 0, 0), C, bevel=.004, seg=1), .9)
    P += [copia(m, (s * (L - .0275), 0, .08 + (H - .09) / 2), (0, 0, 90 * (1 - s))) for s in (-1, 1)]
    t = pon(geo.box('tapa', (2 * L - .11, 2 * W, .03), (0, 0, 0), C, bevel=.004, seg=1), .8)
    P += [copia(t, (0, 0, H - .015)), copia(t, (0, 0, .095), (0, 0, 180))]
    core.delete([m, t])
    w, h = 1.44, 1.08
    f = cartel('peces', w, h, _peces(int(w * 620), int(h * 620)), hx('#4d9fb0'), pxm=620, rough=.34, desgaste=0)
    P.append(copia(f, (0, -W - .0145, 1.45)))
    P.append(caja((w + .05, .024, h + .05), (0, -W - .001, 1.45), C, .003, 1, .6))
    v = tornillo(.007, .005, (0, 0, 0))
    P += [copia(v, (sx * (w / 2 - .03), -W - .0145, 1.45 + sz * (h / 2 - .03)), (90, 0, 0)) for sx in (-1, 1) for sz in (-1, 1)]
    core.delete(v)
    return P, cajas([((0, 0, H / 2), (2 * L, 2 * W, H))])


@ob('mp_pergola_3m', 'metal', 'street', lod=((20, .55), (52, .35)), notas='Módulo de pérgola en voladizo, 3,00 m de largo por x: pie de corten en el origen, brazo de 3,7 m hacia +z a 2,80 m de alto y dieciséis listones que rayan la sombra. Se encadena. Solo chocan el pie y el brazo.')
def pergola():
    C, P = K.corten(), []
    pts = geo.rounded_rect_pts(.14, .14, .012, 2)
    P.append(pon(geo.loft('pie', [[(x, y, z) for x, y in pts] for z in (-.06, 1.4, 2.86)], C, smooth_angle=35), 1.0))
    br = [(.24, 2.72), (.24, 2.88), (-3.70, 2.88), (-3.70, 2.80), (-.50, 2.70), (-.14, 2.52), (-.07, 2.40), (.07, 2.40), (.10, 2.66)]
    P.append(pon(geo.extrude('brazo', br, .060, C, 'YZ', -.030, bevel=.004, seg=1), .9))
    al = pon(geo.extrude('ala', [(.24, 0), (-3.70, 0), (-3.70, .010), (.24, .010)], .13, C, 'YZ', -.065, bevel=0), .5)
    P.append(copia(al, (0, 0, 2.878)))
    P.append(caja((.24, .24, .014), (0, 0, .007), C, .002, 1, .7))
    t = tornillo(.009, .010, (0, 0, .014))
    P += [copia(t, (sx * .09, sy * .09, 0)) for sx in (-1, 1) for sy in (-1, 1)]
    S = tablas(K.pino(), 2.995, .110, .042, 5, r=.005, semilla=75)
    for i in range(16):
        P.append(S((0, .16 - i * .2525, 2.944), (90, 0, 0)))
    e = caja((.05, .035, .05), (0, 0, 0), C, 0, 1, .3, True)
    P += [copia(e, (s * .045, .16 - i * .2525 - .036, 2.913)) for i in range(16) for s in (-1, 1)]
    core.delete([al, t, e])
    return P, cajas([((0, 0, 1.4), (.14, .14, 2.8)), ((0, -1.75, 2.79), (.08, 3.9, .18))])


@ob('mp_pasarela_2m', 'wood', 'beach', lod=((11, .5), (28, .2)), notas='Dos metros de pasarela de tablas enrollable sobre la arena, unidas con cabo: 2,00 × 1,50 m, sobresale 3 cm. Se encadena por x con apoyo=(1,4, 2,0). Sin colisión.')
def pasarela():
    V = K.pino()
    T = tablas(V, 1.50, .108, .026, 6, r=.005, semilla=77)
    a, P = random.Random(7), []
    for i in range(16):
        P.append(T((-.9375 + i * .125, a.uniform(-.012, .012), .012 + a.uniform(-.005, .005)), (0, 0, 90 + a.uniform(-.9, .9))))
    for y in (-.56, .56):
        P.append(pon(geo.tube('cabo', [(-1.0 + 2 * i / 32, y + .004 * math.sin(i * 2.1), .030 if i % 4 == 2 else .020 if i % 2 else .002) for i in range(33)], .008, 5, K.cabo(), caps=False), .5))
    return P, None


# ------------------------------------------------------------------------------------------------------------------ luz, bolardo, papelera, reja
def _fuste(mat, lado, h0, h1, trozos, peso=.8):
    """Fuste cuadrado: trozos iguales que comparten texeles."""
    alto = (h1 - h0) / trozos
    pts = geo.rounded_rect_pts(lado, lado, lado * .09, 2)
    o = pon(geo.loft('fuste', [[(x, y, z) for x, y in pts] for z in (h0, h0 + alto)], mat, smooth_angle=35), peso)
    return [o] + [copia(o, (0, 0, alto * i), (0, 0, 90 * (i % 4))) for i in range(1, trozos)]


@ob('mp_farola_corten', 'metal', 'light', lod=((18, .5), (48, .3)), notas='Farola de fuste cuadrado de corten de 5,40 m con brazo y placa de led inclinada hacia +z.', lights=[dict(tipo='led', pos=[0, 5.20, .78], rumbo=[0, 1])], vistas=[(235, 10, 45, 1.04), (290, 8, 90, .5)])
def farola_corten():
    C = K.corten()
    P = _fuste(C, .13, .018, 1.28, 1, 1.0) + _fuste(C, .13, 1.28, 5.30, 3, .8)
    P += M.placa_base(C, .30, .085)
    P += [caja((.085, .006, .30), (0, -.0665, .66), C, .002, 1, 1.0), tornillo(.006, .005, (0, -.0695, .78), (90, 0, 0)), tornillo(.006, .005, (0, -.0695, .54), (90, 0, 0))]
    P.append(caja((.134, .134, .012), (0, 0, 5.306), C, .003, 1, .6))
    P.append(pon(geo.extrude('brazo', [(-.02, 5.10), (.0, 5.24), (.66, 5.265), (.66, 5.235), (.10, 5.20)], .05, C, 'YZ', -.025, bevel=.004, seg=1), .7))
    for o in P[-1:]:
        mueve(o, Matrix.Diagonal((1, -1, 1, 1)))
    inc = giro(7, 0, 0)
    L = [caja((.34, .62, .036), (0, 0, 0), K.M.grafito(), .010, 2, .6), caja((.27, .46, .003), (0, 0, -.0195), K.M.vidrio_luz(), 0, 1, .5)]
    al = caja((.006, .44, .018), (0, 0, 0), K.M.grafito(), 0, 1, .4, True)
    L += [copia(al, (x * .035, 0, .025)) for x in range(-4, 5)]
    core.delete(al)
    P += [mueve(o, Matrix.Translation((0, -.84, 5.215)) @ inc) for o in L]
    return P, cajas([((0, 0, 2.65), (.14, .14, 5.3))])


@ob('mp_baliza_corten', 'metal', 'light', lod=((11, .5), (30, .3)), notas='Baliza en L invertida de corten, 65 cm; alumbra hacia abajo por el lado de +z.', lights=[dict(tipo='led', pos=[0, .60, .16], rumbo=[0, 1])])
def baliza_corten():
    C = K.corten()
    o = pon(geo.extrude('ele', [(.05, 0), (.05, .65), (-.29, .65), (-.29, .585), (-.05, .585), (-.05, 0)], .11, C, 'YZ', -.055, bevel=.004, seg=2), 1.1)
    P = [o, caja((.075, .20, .003), (0, -.175, .5845), K.M.vidrio_luz(), 0, 1, .5), caja((.17, .17, .012), (0, 0, .006), C, .003, 1, .8)]
    t = tornillo(.006, .008, (0, 0, 0))
    P += [copia(t, (sx * .068, sy * .068, .012)) for sx in (-1, 1) for sy in (-1, 1)]
    return P, cajas([((0, 0, .32), (.11, .11, .64)), ((0, -.17, .617), (.11, .24, .065))])


@ob('mp_bolardo_media', 'concrete', 'street', lod=((11, .45), (30, .2)), notas='Bolardo de media esfera de granito pardo: 48 cm de ancho y 27 de alto.')
def bolardo_media():
    r = .24
    perf = [(r - .012, 0), (r - .010, .018), (r - .002, .026), (r, .034)] + [(r * math.cos(rad(a)), .034 + .236 * math.sin(rad(a))) for a in (12, 24, 36, 48, 60, 72, 82)] + [(0, .27)]
    m = pon(geo.lathe('b', perf, 16, K.granito_pardo(), angle=math.pi, planar=0, smooth_angle=50), 1.15)
    return [m, copia(m, rot=(0, 0, 180))], cajas([((0, 0, .075), (.43, .43, .15)), ((0, 0, .075), (.43, .43, .15), 45), ((0, 0, .20), (.30, .30, .11))])


@ob('mp_papelera_lamas', 'wood', 'street', lod=((12, .45), (30, .22)), notas='Papelera cilíndrica de lamas de madera con aros de corten: 46 cm de diámetro y 88 de alto.')
def papelera_lamas():
    C, n = K.corten(), 20
    P = [pon(geo.lathe('pie', [(.16, 0), (.16, .012), (.05, .016), (.045, .09)], 16, C), .7), pon(geo.lathe('culo', [(0, .09), (.195, .09), (.200, .105)], 20, C), .4)]
    L = tablas(K.teca(), .70, .058, .018, 4, r=.004, seg=1, semilla=21)
    for i in range(n):
        g = 360 * i / n
        P.append(L((.216 * math.cos(rad(g)), .216 * math.sin(rad(g)), .455), (0, 0, 0), m=Matrix.Translation((.216 * math.cos(rad(g)), .216 * math.sin(rad(g)), .455)) @ giro(0, 0, g + 90) @ giro(90, 0, 0) @ giro(0, 0, 90)))
    aro = pon(geo.lathe('aro', [(.200, 0), (.206, 0), (.206, .030), (.200, .030)], 20, C), .6)
    P += [copia(aro, (0, 0, z)) for z in (.17, .70)]
    core.delete(aro)
    P.append(pon(geo.lathe('boca', [(.190, .80), (.229, .803), (.232, .812), (.229, .822), (.186, .826), (.180, .818), (.180, .62)], 20, C), .9))
    P.append(pon(geo.lathe('cubo', [(.184, .815), (.180, .30), (0, .30)], 20, negro_mate()), .35))
    P[-1].data.flip_normals()
    P.append(pon(geo.lathe('tejadillo', [(.226, .872), (.229, .876), (.14, .884), (0, .888)], 20, C, planar=.5), .7))
    P.append(pon(geo.lathe('bajo', [(0, .870), (.226, .870)], 20, C, planar=.5), .2))
    P[-1].data.flip_normals()
    pt = pon(geo.box('patilla', (.018, .006, .07), (0, 0, 0), C, bevel=0), .4)
    P += [copia(pt, (.214 * math.cos(rad(a)), .214 * math.sin(rad(a)), .845), (0, 0, a + 90)) for a in (45, 135, 225, 315)]
    core.delete(pt)
    return P, cajas([((0, 0, .44), (.40, .40, .88)), ((0, 0, .44), (.40, .40, .88), 45)])


@ob('mp_reja_1m', 'metal', 'street', lod=((9, .5), (22, .1)), notas='Un metro de reja de desagüe de fundición, 28 cm de ancho; sobresale 6 mm del suelo. Se encadena por x. Sin colisión.')
def reja():
    m = mats.smart('fundicion', hx('#3E3B38'), .62, .35, var=.14, micro=.35, micro_scale=170, bevel=.002, bump_dist=.0012, layers=[
        mats.rust(amount=.20, edge_boost=.1, scale=7), mats.edge_wear(color=(.20, .19, .18), rough=.32, metal=.8, amount=.35, radius=.003), mats.dust(amount=.2)])
    P = [pon(geo.plane('hondo', 1.0, .28, (0, 0, .0012), negro_mate(), 'XY'), .5)]
    b = pon(geo.box('larguero', (.998, .030, .009), (0, 0, 0), m, bevel=.002, seg=1), .9)
    P += [copia(b, (0, s * .125, .0025)) for s in (-1, 1)]
    t = pon(geo.box('barrote', (.016, .222, .008), (0, 0, 0), m, bevel=0), .9)
    P += [copia(t, (-.484 + i * .0333, 0, .002)) for i in range(30)]
    c = pon(geo.box('medio', (.998, .016, .007), (0, 0, 0), m, bevel=0), .7)
    P.append(copia(c, (0, 0, .002)))
    core.delete([b, t, c])
    return P, None


# ------------------------------------------------------------------------------------------------------------------ valla
@ob('mp_valla_madera_2m', 'wood', 'street', lod=((14, .5), (40, .35)), notas='Dos metros de valla de pino del borde: un poste inclinado sobre su dado de hormigón (en x = −1) y tres travesaños hasta el siguiente. 1,10 m de alto. Con noshoot: frena el paso, no las balas. El tramo que cierra una línea lleva detrás mp_valla_madera_fin.')
def valla():
    return _valla(True)


@ob('mp_valla_madera_fin', 'wood', 'street', lod=((14, .5), (40, .35)), notas='El poste suelto que remata una línea de mp_valla_madera_2m; origen en el poste.')
def valla_fin():
    return _valla(False)


def _valla(con):
    W = K.pino_v()
    x = -1.0 if con else 0.0
    P = []
    d = geo.box('dado', (.26, .30, .16), (x, 0, .05), K.hormigon_blanco(), bevel=.012, seg=1)
    P.append(pon(encoge(d, lambda n, c: n.z < -.9, .2), .9))
    inc = math.tan(rad(9))                                                                    # el poste se vence 9° hacia fuera (+y)
    p = geo.loft('poste', [[(a + x, b + (z - .1) * inc, z) for a, b in geo.rounded_rect_pts(s, s, .014, 2)] for z, s in ((.10, .104), (.7, .102), (1.06, .100), (1.085, .088), (1.10, .05))], W, cap_end=True, smooth_angle=32)
    P.append(pon(p, 1.0))
    pl = caja((.13, .012, .10), (x, -.055, .175), K.corten(), .002, 1, .7)
    P += [pl, tornillo(.008, .006, (x - .035, -.061, .175), (90, 0, 0)), tornillo(.008, .006, (x + .035, -.061, .175), (90, 0, 0))]
    if not con:
        return P, cajas([((0, .07, .57), (.13, .28, 1.1))])
    T = []
    for k in range(3):                                                                        # rollizos de 9 cm, algo torcidos, encajados en el poste
        a = random.Random(40 + k)
        r = lambda u: .043 + .003 * math.sin(u * 2 + k)                                       # noqa: E731
        o = geo.tube('rollizo', [(-1.06 + 2.12 * i / 6, .012 * math.sin(i * .9 + k * 2), .008 * math.sin(i * 1.3 + k)) for i in range(7)], .044, 9, W, radii=[r(i / 3) for i in range(7)], up_hint=(0, 0, 1))
        T.append(pon(o, 1.0))
    for k, z in enumerate((.40, .70, .985)):
        P.append(copia(T[k], (0, (z - .1) * inc - .062, z)))
    core.delete(T)
    t = tornillo(.007, .006, (0, 0, 0))
    P += [copia(t, (x, (z - .1) * inc - .106, z), (90, 0, 0)) for z in (.40, .70, .985)]
    core.delete(t)
    return P, cajas([((0, .05, .55), (2.0, .20, 1.10))])


# ------------------------------------------------------------------------------------------------------------------ quiosco
def _botellas():
    """Cinco envases y cuatro cajas sin marca: bandas de color y nada más."""
    def env(n, color, perf, tapon, banda):
        m = mats.smart('env_' + n, hx(color), .22, 0, var=.03, bevel=0, layers=[
            mats.mask_layer(lambda nb, st: nb.mul(nb.mr(nb.sep(nb.uv('dUV'))[1], .055, .057), nb.mr(nb.sep(nb.uv('dUV'))[1], .125, .123)), color=hx(banda), rough=.5),
            mats.mask_layer(lambda nb, st: nb.mr(nb.sep(nb.uv('dUV'))[1], perf[-2][1] - .008, perf[-2][1] - .006), color=hx(tapon), rough=.45)])
        return pon(geo.lathe('env', perf, 9, m, smooth_angle=50), .55)
    bot = [(.0, 0), (.030, .0), (.032, .010), (.032, .130), (.014, .180), (.012, .205), (.0, .206)]
    lata = [(.0, 0), (.026, .0), (.032, .010), (.032, .108), (.026, .118), (.0, .116)]
    return Molde([env('cola', '#2a0e08', bot, '#c9c6bd', '#c8452b'), env('llima', '#5b8f3c', bot, '#e6e2d6', '#e9d84c'), env('aigua', '#a9c4cc', bot, '#2f6ea0', '#e8ebea'), env('taronja', '#d0701e', lata, '#c9cacb', '#f0e3c0'), env('lata', '#3a6f93', lata, '#c9cacb', '#e6e4da')])


@ob('mp_quiosco_playa', 'wood', 'building', lod=((18, .5), (46, .22)), notas='Quiosco de playa de madera con mostrador, estantes con género, nevera, pizarra, flotadores colgados y toldo a rayas: 4,60 × 3,00 × 2,80 m, con el mostrador hacia +z. El toldo se tiñe con `color`.',
    vistas=[(250, 8, 40, 1.05), (70, 16, 40, 1.05), (270, 4, 40, .55)])
def quiosco():
    P = []
    R, V = K.pino_rojo(), K.pino()
    X0, X1, Y0, Y1 = -2.10, 2.10, -.80, 1.36
    # tarima
    T = tablas(V, 1.50, .14, .028, 4, r=.004, semilla=2)
    for i in range(21):
        y = -1.43 + i * .143
        if y > Y0 + .12 and y < Y1 - .12:
            P += [T((s * 1.53, y, .106)) for s in (-1, 0, 1)] if i % 4 == 0 else [T((s * 1.53, y, .106)) for s in (-1, 1)]
        else:
            P += [T((s * 1.53 + (0 if i % 2 else .0), y, .106)) for s in (-1, 0, 1)]
    P += [caja((4.58, .05, .09), (0, s * 1.46, .046), V, .004, 1, .5) for s in (-1, 1)] + [caja((.05, 2.9, .09), (s * 2.27, 0, .046), V, .004, 1, .5) for s in (-1, 1)]
    P.append(pon(geo.plane('dentro', 4.1, 2.1, (0, .28, .104), negro_mate(), 'XY'), .15))
    # paredes: tablas a solape sobre pies derechos
    H = tablas(R, 2.16, .152, .020, 4, r=.004, semilla=6)
    filas = 17
    for j in range(filas):
        z = .20 + j * .136
        for s, x in ((-1, X0), (1, X1)):
            P.append(H((x, (Y0 + Y1) / 2, z), (0, 0, 0), m=Matrix.Translation((x, (Y0 + Y1) / 2, z)) @ giro(0, 0, 90 * s) @ giro(86, 0, 0)))
        P += [H((sx * 1.05, Y1, z), (0, 0, 0), (.972, 1, 1), m=Matrix.Translation((sx * 1.05, Y1, z)) @ giro(0, 0, 180) @ giro(86, 0, 0)) for sx in (-1, 1)]
        if z < 1.02:
            P += [H((sx * 1.05, Y0, z), (0, 0, 0), (.972, 1, 1), m=Matrix.Translation((sx * 1.05, Y0, z)) @ giro(86, 0, 0)) for sx in (-1, 1)]
    ins = pon(geo.box('forro', (4.16, .012, 2.3), (0, 0, 0), V, bevel=0), .35)                    # forro interior de la trasera y los costados
    P.append(copia(ins, (0, Y1 - .05, 1.28)))
    P += [copia(ins, (s * (X1 - .05), .28, 1.28), (0, 0, 90), (.51, 1, 1)) for s in (-1, 1)]
    P.append(copia(ins, (0, Y0 + .05, .57), (0, 0, 0), (1, 1, .40)))
    core.delete(ins)
    Q = tablas(R, 2.42, .09, .09, 2, r=.006, seg=2, semilla=8)
    for x in (X0, 0, X1):
        P += [Q((x, y, .12 + 1.21), (0, -90, 0)) for y in ((Y0, Y1) if x else (Y1,))]
    P += [Q((s * .70, Y0, .12 + 1.21), (0, -90, 0), (1, .8, .8)) for s in (-1, 1)]
    # mostrador
    mo = tablas(K.teca(), 4.36, .17, .038, 1, r=.008, seg=2, semilla=12)
    P += [mo((0, Y0 - .17 + k * .172, 1.075)) for k in range(3)]
    for x in (-1.9, -.7, .7, 1.9):                                                                 # escuadras
        P.append(pon(geo.extrude('esc', [(Y0 - .02, 1.055), (Y0 - .22, 1.055), (Y0 - .22, 1.03), (Y0 - .02, .82)], .04, R, 'YZ', x - .02, bevel=.003, seg=1), .6))
    # dintel con el rótulo
    F = cartel('rotulo_quiosco', 3.30, .34, [dict(text='QUIOSC DE PLATJA', font='gothic_demi', size=128, x=.5 * 3.3 * 560, y=.40 * .34 * 560, color=hx('#f0e6cf')),
                                             dict(text='gelats  ·  begudes  ·  entrepans', font='gothic_book', size=58, x=.5 * 3.3 * 560, y=.10 * .34 * 560, color=hx('#e0c48c'))], hx('#2f5f6a'), rough=.6, desgaste=.10)
    P.append(copia(F, (0, Y0 - .058, 2.44)))
    P.append(caja((4.28, .05, .38), (0, Y0 - .03, 2.44), R, .005, 1, .55))
    # cubierta a un agua: cabios, tablero y brezo
    cub = []
    c = pon(geo.box('cabio', (.06, 2.66, .09), (0, 0, 0), V, bevel=.004, seg=1), .7)
    cub += [copia(c, (x, .18, 2.60)) for x in (-2.2, -1.32, -.44, .44, 1.32, 2.2)]
    core.delete(c)
    cub.append(caja((4.56, 2.66, .018), (0, .18, 2.655), V, 0, 1, .4))
    nx, ny = 22, 12
    for s in (1,):
        b = geo.plane('brezo', 4.60, 2.72, (0, .18, 2.735), K.brezo(), 'XY', nx, ny)
        cub.append(pon(ondula(b, .030, 2.6, 2, (0, 0, 1)), .55))
    for o, w, r in ((0, 4.60, 0), (1, 4.60, 180), (2, 2.72, 90), (3, 2.72, -90)):
        e = geo.loft('canto', [[(-w / 2 + w * i / 16, .012 * math.sin(i * 2.7 + o), z + (.020 * math.sin(i * 3.1 + o) if z < 2.7 else 0)) for i in range(17)] for z in (2.630, 2.690, 2.738)], K.brezo(), closed=False, smooth_angle=60)
        e = pon(e, .7)
        cub.append(mueve(e, Matrix.Translation((0, .18, 0)) @ giro(0, 0, r) @ Matrix.Translation((0, -1.36 if w > 3 else -2.30, 0))))
    M4 = Matrix.Translation((0, 0, 2.62)) @ giro(-3.2, 0, 0) @ Matrix.Translation((0, 0, -2.62))
    P += [mueve(o, M4) for o in cub]
    # toldo a rayas: se abre de 2,30 a 2,08
    rayas = 15
    w = 4.44 / rayas
    bl, co = K.lona_color('toldo_blanco', (.80, .78, .71)), K.lona_color('toldo_color', (.86, .86, .84), 'paint')
    sec = [(Y0 - .06, 2.292), (Y0 - .25, 2.222), (Y0 - .47, 2.138), (Y0 - .655, 2.072), (Y0 - .660, 2.00), (Y0 - .656, 1.945)]
    for i in range(rayas):
        x0 = -2.22 + i * w
        fila = [[(x0 + w * u, y - .004 * math.sin((i + u) * 2.2) * (k > 3), z - .012 * math.sin(math.pi * ((i + u) / rayas * 5 % 1)) * (0 < k < 4) - (.018 * math.sin(math.pi * u) if k == 5 else 0)) for u in (0, .5, 1)] for k, (y, z) in enumerate(sec)]
        o = pon(geo.loft('raya', fila, co if i % 2 == 0 else bl, closed=False, smooth_angle=50, flip=True), .8)
        d = core.duplicate(o)
        d.data.flip_normals()
        d.data.transform(Matrix.Translation((0, .002, -.004)))
        P += [o, d]
    P.append(pon(geo.tube('barra', [(-2.23, Y0 - .652, 2.066), (2.23, Y0 - .652, 2.066)], .014, 7, K.inox()), .5))
    P += [pon(geo.tube('brazo', [(s * 2.14, Y0 - .05, 1.90), (s * 2.14, Y0 - .648, 2.064)], .012, 6, K.inox()), .5) for s in (-1, 1)]
    # estantes y género
    E = tablas(V, 2.5, .28, .024, 1, r=.003, semilla=15)
    a = random.Random(9)
    bot = _botellas()
    cart = Molde([pon(geo.box('caja', (.20, .16, .15), (0, 0, .075), mats.smart(f'cartro{k}', hx(c_), .7, 0, var=.05, bevel=.003, layers=[mats.mask_layer(lambda nb, st: nb.mr(nb.sep(nb.P())[2], .07, .072), color=hx(d_)), mats.dust(amount=.2)]), bevel=.003, seg=1), .5)
                  for k, (c_, d_) in enumerate((('#b9905c', '#c9a06a'), ('#d9b33a', '#e8ddc0'), ('#4f8a8b', '#dfe3da'), ('#b84a36', '#eadfc8')))])
    for z in (1.18, 1.56, 1.94):
        P.append(E((-.70, Y1 - .21, z)))
        x = -1.86
        while x < .46:
            if a.random() < .30:
                P.append(cart((x + .10, Y1 - .20 + a.uniform(-.02, .02), z + .013), (0, 0, a.uniform(-8, 8)), (1, 1, a.uniform(.8, 1.2))))
                x += .225
            else:
                k = a.randrange(5)
                for _ in range(a.randrange(2, 5)):
                    if x < .46:
                        P += [bot((x + .035, Y1 - .27 + a.uniform(-.01, .01), z + .013), (0, 0, a.uniform(0, 360)), k=k)] + ([bot((x + .035, Y1 - .17, z + .013), (0, 0, a.uniform(0, 360)), k=k)] if a.random() < .6 else [])
                        x += .074
                x += a.choice((0, .03, .08))
    # nevera de puerta de cristal, iluminada por el día
    G = K.plastico('nevera_q', hx('#d9dcda'), rough=.35)
    P += [caja((.70, .58, 1.88), (1.52, Y1 - .36, 1.06), G, .012, 2, .55), caja((.58, .010, 1.40), (1.52, Y1 - .655, 1.10), mats.smart('cristal_n', (.020, .030, .032), .06, 0, var=.05, bevel=0), 0, 1, .6)]
    for z in (.48, .82, 1.16, 1.50):
        P += [bot((1.29 + .075 * i, Y1 - .672, z), k=(i + int(z * 10)) % 5, escala=(1, .25, 1)) for i in range(7)]
    P.append(caja((.022, .035, .9), (1.215, Y1 - .68, 1.14), K.inox(), .004, 1, .6))
    # caja registradora, servilletero, bote de pajitas y campana con ensaimadas
    P += [caja((.34, .30, .10), (-.30, Y0 + .18, 1.145), M.grafito(), .01, 2, .8), pon(geo.extrude('visor', [(-.10, 0), (.10, 0), (.10, .16), (-.10, .16)], .02, M.grafito(), 'XZ', 0, bevel=.004, seg=1), .8, False, (-.30, Y0 + .22, 1.20), (-20, 0, 0))]
    P += [bot((.35 + .07 * i, Y0 + .02, 1.094), k=3 - i) for i in range(3)]
    P += [pon(geo.lathe('campana', [(.15, 0), (.15, .05), (.13, .13), (.08, .18), (.02, .20), (.0, .22)], 18, mats.smart('campana', (.42, .36, .27), .12, 0, var=.05, bevel=0)), .7, False, (1.25, Y0 + .08, 1.10)),
          pon(geo.lathe('plat', [(0, 0), (.17, .003), (.18, .012), (.16, .012)], 18, K.inox()), .6, False, (1.25, Y0 + .08, 1.094))]
    # pizarra colgada del frente
    bl_ = hx('#dcd9cd')
    piz = cartel('pizarra', .62, .78, [dict(text=t, font='script', size=s, x=x, y=y, color=hx(c_), align=al) for t, s, x, y, c_, al in (
        ('Avui', 92, 174, 340, '#e8cf7a', 'CENTER'), ('granissat', 62, 24, 268, '#dcd9cd', 'LEFT'), ('2,80', 54, 324, 268, '#dcd9cd', 'RIGHT'), ('orxata', 62, 24, 208, '#dcd9cd', 'LEFT'), ('3,00', 54, 324, 208, '#dcd9cd', 'RIGHT'),
        ('pa amb tomata', 54, 24, 148, '#dcd9cd', 'LEFT'), ('4', 54, 324, 148, '#dcd9cd', 'RIGHT'), ('sardines', 62, 24, 88, '#9fd0cf', 'LEFT'), ('7,50', 54, 324, 88, '#9fd0cf', 'RIGHT'))]
        + [dict(rect=(24, 322, 324, 325), color=bl_)], hx('#23282a'), rough=.85, desgaste=.16)
    P += [copia(piz, (-1.42, Y0 - .050, .60)), caja((.68, .024, .84), (-1.42, Y0 - .034, .60), V, .004, 1, .6)]
    # flotadores y cubos colgados del toldo
    flo = []
    for k, (c1, c2) in enumerate((('#d8d3c4', '#c23f2c'), ('#e2c23c', '#2f7fa6'), ('#d46a9a', '#e8e2d6'))):
        m = mats.smart(f'flotador{k}', hx(c1), .24, 0, var=.03, bevel=0, layers=[mats.mask_layer(lambda nb, st: nb.mr(nb.math('SINE', nb.mul(nb.sep(nb.uv('dUV'))[0], 4 * math.tau)), -.02, .02), color=hx(c2), rough=.24)])
        o = geo.tube('flotador', [(.19 * math.cos(t), 0, .19 * math.sin(t)) for t in [math.tau * i / 18 for i in range(18)]], .072, 9, m, closed=True)
        flo.append(K.uv_vueltas(pon(o, .55), 'Y'))
    P += [copia(flo[0], (-1.85, Y0 - .30, 1.84), (0, 0, 20)), copia(flo[1], (1.78, Y0 - .28, 1.82), (0, 0, -16)), copia(flo[2], (1.52, Y0 - .36, 1.84), (0, 12, 8))]
    core.delete(flo)
    col = [((0, 0, .06), (4.6, 3.0, .12)), ((0, Y0 - .02, .60), (4.3, .36, 1.0)), ((0, Y1, 1.33), (4.3, .10, 2.5)), ((X0, .28, 1.33), (.10, 2.2, 2.5)), ((X1, .28, 1.33), (.10, 2.2, 2.5)), ((0, .18, 2.68), (4.6, 2.72, .14)),
           ((0, Y0 - .03, 2.44), (4.3, .08, .38)), ((1.52, Y1 - .36, 1.06), (.70, .58, 1.88)), ((-.7, Y1 - .2, 1.55), (2.5, .28, .80))]
    return P, cajas(col)


# ------------------------------------------------------------------------------------------------------------------ vestuario, ducha, torre
@ob('mp_vestuario', 'wood', 'building', lod=((16, .5), (42, .2)), notas='Vestuario de playa de listones con dos puertas: 3,60 × 2,00 × 2,50 m, puertas hacia +z.')
def vestuario():
    V, P = K.pino(), []
    X, Y = 1.76, .96
    T = tablas(V, 1.78, .14, .028, 3, r=.004, semilla=30)
    P += [T((s * .90, -.93 + i * .143, .126)) for i in range(14) for s in (-1, 1)]
    P += [caja((3.56, .07, .11), (0, s * .95, .055), V, .004, 1, .5) for s in (-1, 0, 1)]
    Q = tablas(V, 2.30, .09, .09, 2, r=.006, seg=2, semilla=33)
    for x in (-X, 0, X):
        P += [Q((x, y, .12 + 1.15), (0, -90, 0)) for y in (-Y, Y)]
    L = tablas(V, 1.68, .092, .020, 5, r=.004, semilla=36)
    for j in range(19):
        z = .24 + j * .104
        P += [L((s * .88, Y + .002, z), (-90, 0, 0)) for s in (-1, 1)]
        P += [L((s * (X + .002), 0, z), (90, 0, 90 * s), (1.09, 1, 1)) for s in (-1, 1)]
        P.append(L((0, 0, z), (90, 0, 90), (1.05, 1, 1)))
        for s in (-1, 1):
            P.append(L((s * 1.49, -Y - .002, z), (90, 0, 0), (.27, 1, 1)))
            P.append(L((s * .27, -Y - .002, z), (90, 0, 0), (.27, 1, 1)))
    # puertas de listón vertical; una, entornada
    D = tablas(blanco_pintado(), 1.78, .104, .020, 3, r=.004, semilla=42)
    for s, g in ((-1, 0), (1, 24)):
        q = []
        for i in range(7):
            q.append(D((.052 + .1065 * i, 0, 1.17), (0, -90, 0), m=Matrix.Translation((.052 + .1065 * i, 0, 1.17)) @ giro(0, 0, 90) @ giro(0, -90, 0)))
        q += [caja((.72, .026, .09), (.37, .022, z), blanco_pintado(), .004, 1, .6) for z in (.42, 1.90)]
        q += [caja((.30, .006, .035), (.14, -.013, z), K.inox(), .002, 1, .6) for z in (.42, 1.90)]
        q.append(pon(geo.tube('tirador', [(.66, -.012, 1.05), (.66, -.05, 1.07), (.66, -.05, 1.23), (.66, -.012, 1.25)], .008, 6, K.inox()), .6))
        img = text2d.graphic(f'picto_v{s}', 200, 260, [dict(circle=(100, 205, 26), color=hx('#25465c')), dict(poly=[(70, 165), (130, 165), (150 if s > 0 else 128, 80), (50 if s > 0 else 72, 80)], color=hx('#25465c')), dict(rect=(76, 20, 94, 84), color=hx('#25465c')), dict(rect=(106, 20, 124, 84), color=hx('#25465c'))])
        mm = mats.smart(f'chapa_v{s}', hx('#e8e4d8'), .4, 0, var=.03, bevel=0, layers=[mats.decal(img, lambda nb: nb.vscale(nb.uv('dUV'), (1 / .16, 1 / .208, 1))), mats.dust(amount=.1)])
        q.append(copia(pon(lamina_xz('chapa', .16, .208, mm), 1.0), (.37, -.012, 1.55)))
        m4 = Matrix.Translation((-1.26 if s < 0 else .52, -Y - .002, 0)) @ giro(0, 0, -g)
        P += [mueve(o, m4) for o in q]
    # cubierta: correas y listones, que dejan pasar el sol a rayas
    P += [caja((3.58, .05, .10), (0, y, 2.43), V, .004, 1, .6) for y in (-.93, 0, .93)]
    R = tablas(V, 1.99, .06, .030, 3, r=.004, semilla=47)
    P += [R((-1.77 + i * .1222, 0, 2.492), (0, 0, 90)) for i in range(30)]
    b = tablas(K.teca(), 1.5, .11, .03, 1, r=.005, semilla=50)                                  # banco corrido por dentro
    P += [b((s * .88, .78 - k * .12, .56)) for s in (-1, 1) for k in range(2)]
    return P, cajas([((0, 0, .07), (3.6, 2.0, .14)), ((0, Y, 1.25), (3.6, .06, 2.2)), ((X, 0, 1.25), (.06, 2.0, 2.2)), ((-X, 0, 1.25), (.06, 2.0, 2.2)), ((0, 0, 1.25), (.05, 2.0, 2.2)),
                     ((-.89, -Y, 1.15), (1.74, .05, 2.0)), ((1.49, -Y, 1.25), (.48, .05, 2.2)), ((.27, -Y, 1.25), (.48, .05, 2.2)), ((.86, -Y - .16, 1.15), (.70, .04, 1.9), -24), ((0, 0, 2.45), (3.6, 2.0, .10))])


@ob('mp_ducha_playa', 'wood', 'beach', lod=((13, .5), (36, .3)), notas='Poste de ducha de pino sobre tarima de listones, con lavapiés: 1,20 × 1,20 × 2,35 m.')
def ducha():
    V, N = K.pino(), K.inox()
    P = []
    T = tablas(V, 1.18, .088, .028, 4, r=.005, semilla=60)
    P += [T((0, -.54 + i * .1080, .072)) for i in range(11)]
    P += [caja((.07, 1.18, .058), (x, 0, .029), V, .004, 1, .5) for x in (-.5, 0, .5)]
    p = geo.loft('poste', [[(a, b + .38, z) for a, b in geo.rounded_rect_pts(s, s, .016, 2)] for z, s in ((.06, .15), (1.2, .15), (2.28, .15), (2.32, .12), (2.35, .06))], K.pino_v(), cap_end=True, smooth_angle=32)
    P.append(pon(p, 1.0))
    P.append(pon(geo.tube('brazo', [(0, .31, 2.10), (0, .18, 2.16), (0, .02, 2.18), (0, -.04, 2.15), (0, -.045, 2.10)], .013, 8, N), .8))
    P.append(pon(geo.lathe('alcachofa', [(0, -.004), (.072, -.002), (.078, 0), (.075, .012), (.030, .05), (.012, .07)], 16, N), .9, False, (0, -.048, 2.035)))
    for z in (1.12, .46):
        P.append(pon(geo.lathe('pulsador', [(.034, 0), (.034, .012), (.020, .018), (.018, .040), (0, .042)], 12, N), .9, False, (0, .305, z), (90, 0, 0)))
    P.append(pon(geo.tube('lavapies', [(.03, .305, .58), (.03, .24, .60), (.03, .20, .585), (.03, .195, .55)], .011, 7, N), .7))
    P += [tornillo(.009, .007, (x, .305, z), (90, 0, 0)) for x in (-.045, .045) for z in (.20, 1.9)]
    P.append(caja((.155, .03, .012), (0, .38, 2.352), K.corten(), .002, 1, .5))
    return P, cajas([((0, 0, .043), (1.18, 1.18, .086)), ((0, .38, 1.17), (.16, .16, 2.34))])


@ob('mp_torre_vigia', 'wood', 'beach', lod=((18, .5), (46, .25)), notas='Silla alta de vigilancia de madera blanca, con escalerilla y techo de lona (se tiñe con `color`): 1,60 × 1,75 × 3,05 m.')
def torre_vigia():
    B, P = blanco_pintado(), []
    Q = tablas(B, 2.95, .085, .085, 2, r=.006, seg=2, semilla=70)
    inc = 7
    for sx in (-1, 1):
        for sy in (-1, 1):
            P.append(Q((0, 0, 0), m=Matrix.Translation((sx * .64, sy * .68, 1.46)) @ giro(sy * inc * .7, 0, 0) @ giro(0, -sx * inc * .8, 0) @ giro(0, -90, 0)))
    T = tablas(B, 1.16, .12, .026, 3, r=.005, semilla=73)
    P += [T((0, -.50 + i * .125, 1.52)) for i in range(9)]
    for z, l in ((.55, 1.34), (1.47, 1.10)):
        P += [T((0, s * (.79 - z * .085), z), (90, 0, 0), (l / 1.16, .75, 1)) for s in (-1, 1)] + [T((s * (.76 - z * .098), 0, z), (90, 0, 90), (l / 1.10, .75, 1)) for s in (-1, 1)]
    P += [T((0, .44, 2.0 + k * .135), (84, 0, 0), (.95, 1, 1)) for k in range(3)] + [T((0, .30 - k * .125, 1.94), escala=(.92, 1, 1)) for k in range(4)]        # asiento
    P += [T((s * .52, .06, 2.16), (0, 0, 90), (.66, .7, 1)) for s in (-1, 1)]
    for k in range(5):                                                                            # peldaños, por delante
        z = .28 + k * .27
        P.append(T((0, -.76 + z * .085 - .04, z), (20, 0, 0), (1.02 - .03 * k, .62, 1)))
    for s in (-1, 1):                                                                             # aspas de los costados
        P.append(T((s * .68, 0, 1.0), m=Matrix.Translation((s * .675, 0, 1.0)) @ giro(0, 0, 90) @ giro(90, 0, 0) @ giro(0, 0, 32 * s), escala=(1.25, .62, .8)))
    co = K.lona_color('techo_v', (.84, .84, .82), 'paint')
    f = [[(-.72 + 1.44 * i / 6, -.72 + 1.44 * j / 6, 2.98 + .05 * math.cos((i - 3) * .5) - .03 * math.sin(math.pi * j / 6)) for i in range(7)] for j in range(7)]
    o = pon(geo.loft('techo', f, co, closed=False, smooth_angle=60), .8)
    d = core.duplicate(o)
    d.data.flip_normals()
    d.data.transform(Matrix.Translation((0, 0, -.006)))
    P += [o, d]
    for g in range(4):
        fa = geo.loft('faldon', [[(-.72 + 1.44 * i / 12, -.722, 3.0 + (.045 * math.cos((i / 2 - 3) * .5)) - h * (1 + .22 * (i % 2)) - .010) for i in range(13)] for h in (.14, 0)], co, closed=False, smooth_angle=60)
        fa = pon(fa, .7)
        P += [mueve(fa, giro(0, 0, 90 * g))]
        d = core.duplicate(P[-1])
        d.data.flip_normals()
        d.data.transform(Matrix.Diagonal((.992, .992, 1, 1)))
        P.append(d)
    ar = pon(geo.tube('salvavidas', [(.26 * math.cos(t), 0, .26 * math.sin(t)) for t in [math.tau * i / 20 for i in range(20)]], .055, 9, mats.smart('salvavidas', hx('#c8442a'), .4, 0, var=.06, bevel=0, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.math('COSINE', nb.mul(nb.sep(nb.uv('dUV'))[0], 4 * math.tau)), .70, .72), color=(.78, .76, .70), rough=.5), mats.dust(amount=.2)]), closed=True), .8)
    K.uv_vueltas(ar, 'Y')
    P.append(ar)
    core.place(ar, (-.02, -.86, .98), (-7, 0, 0))
    return P, cajas([((0, 0, 1.52), (1.2, 1.2, .06)), ((0, .44, 2.1), (1.1, .06, .5)), ((0, .12, 1.94), (1.05, .6, .05))] + [((sx * .70, sy * .74, .72), (.10, .10, 1.44)) for sx in (-1, 1) for sy in (-1, 1)])


@ob('mp_catalejo', 'metal', 'street', lod=((11, .5), (30, .25)), notas='Catalejo de mirador, de monedas: 1,55 m de alto; mira a +z.')
def catalejo():
    A, N = azul_marino(), K.inox()
    P = [pon(geo.lathe('pie', [(.19, 0), (.19, .014), (.17, .022), (.075, .034), (.060, .06), (.050, .12), (.046, 1.05), (.060, 1.08), (.075, 1.10), (.075, 1.135), (.05, 1.15)], 18, A), 1.0)]
    t = tornillo(.010, .012, (0, 0, 0))
    P += [copia(t, (.14 * math.cos(rad(a)), .14 * math.sin(rad(a)), .018)) for a in (45, 135, 225, 315)]
    P += [pon(geo.tube('horquilla', [(s * .03, 0, 1.14), (s * .15, 0, 1.18), (s * .165, 0, 1.24), (s * .165, 0, 1.36)], .016, 8, A), .8) for s in (-1, 1)]
    q = [pon(geo.loft('cuerpo', [[(x, y, z) for x, z in geo.rounded_rect_pts(w, h, r, 5, 0, 1.36)] for y, w, h, r in ((.20, .10, .09, .04), (.19, .19, .13, .06), (.12, .25, .18, .08), (-.06, .27, .20, .09), (-.20, .27, .19, .085), (-.235, .25, .17, .08), (-.235, .21, .13, .06), (-.215, .20, .12, .055))],
                     A, cap_start=True, cap_end=True, smooth_angle=40), 1.1)]
    for s in (-1, 1):
        q.append(pon(geo.lathe('ocular', [(.030, 0), (.030, .05), (.036, .055), (.036, .075), (.022, .078), (.020, .060), (0, .060)], 12, M.goma()), .8, False, (s * .034, .195, 1.365), (-90, 0, 0)))
        q.append(pon(geo.lathe('lente', [(.050, 0), (.050, .018), (.044, .020), (.040, .008), (0, .012)], 16, mats.smart('lente', (.012, .020, .030), .05, 0, bevel=0)), .8, False, (s * .055, -.224, 1.36), (90, 0, 0)))
    q.append(caja((.06, .012, .09), (.0, -.03, 1.262), N, .002, 1, .9))
    q.append(pon(geo.tube('asa', [(.13, .05, 1.34), (.19, .10, 1.30), (.19, .20, 1.29)], .012, 7, M.goma()), .6))
    q.append(pon(geo.tube('asa', [(-.13, .05, 1.34), (-.19, .10, 1.30), (-.19, .20, 1.29)], .012, 7, M.goma()), .6))
    P += [mueve(o, Matrix.Translation((0, 0, 1.36)) @ giro(5, 0, 0) @ Matrix.Translation((0, 0, -1.36))) for o in q]
    return P, cajas([((0, 0, .58), (.14, .14, 1.16)), ((0, 0, 1.36), (.28, .44, .20))])


@ob('mp_senal_playa', 'wood', 'beach', lod=((15, .5), (40, .3)), notas='Señal de playa de madera con cuatro pictogramas y texto inventado: 1,50 × 0,15 × 2,25 m.')
def senal_playa():
    V, P = K.pino(), []
    Q = tablas(V, 2.2, .10, .10, 2, r=.007, seg=2, semilla=80)
    P += [Q((s * .68, 0, 1.10), (0, -90, 0)) for s in (-1, 1)]
    T = tablas(V, 1.50, .145, .030, 3, r=.005, semilla=83)
    P += [T((0, -.066, 1.18 + .148 * i), (90, 0, 0)) for i in range(7)]
    bl, az, ro = hx('#efeadd'), hx('#1f5f86'), hx('#b3261e')
    W, H = int(1.36 * 620), int(.92 * 620)
    I = [dict(rect=(0, H * .76, W, H), color=az), dict(text='PLATJA', font='gothic_demi', size=H * .17, x=W * .04, y=H * .81, color=bl, align='LEFT'), dict(text='vigilada de juny a setembre', font='gothic_book', size=H * .065, x=W * .97, y=H * .845, color=bl, align='RIGHT')]
    for i in range(4):
        cx, cy, r = W * (.14 + .24 * i), H * .46, W * .095
        I.append(dict(circle=(cx, cy, r), color=az if i < 2 else ro, ring=r * .16))
        if i == 0:                                                                                # nadar
            I += [dict(circle=(cx + .38 * r, cy + .25 * r, .15 * r), color=az), dict(poly=[(cx - .55 * r, cy - .02 * r), (cx + .1 * r, cy + .36 * r), (cx + .24 * r, cy + .20 * r), (cx - .45 * r, cy - .18 * r)], color=az)] + [
                dict(poly=[(cx - .6 * r, cy - .40 * r), (cx - .3 * r, cy - .28 * r), (cx, cy - .40 * r), (cx + .3 * r, cy - .28 * r), (cx + .6 * r, cy - .40 * r), (cx + .6 * r, cy - .50 * r), (cx + .3 * r, cy - .38 * r), (cx, cy - .50 * r), (cx - .3 * r, cy - .38 * r), (cx - .6 * r, cy - .50 * r)], color=az)]
        elif i == 1:                                                                              # sombrilla
            I += [dict(poly=[(cx - .55 * r, cy + .05 * r), (cx - .35 * r, cy + .38 * r), (cx, cy + .52 * r), (cx + .35 * r, cy + .38 * r), (cx + .55 * r, cy + .05 * r)], color=az), dict(rect=(cx - .05 * r, cy - .55 * r, cx + .05 * r, cy + .1 * r), color=az)]
        elif i == 2:                                                                              # hoguera no
            I += [dict(poly=[(cx - .30 * r, cy - .35 * r), (cx - .36 * r, cy + .05 * r), (cx - .10 * r, cy + .10 * r), (cx, cy + .52 * r), (cx + .22 * r, cy + .05 * r), (cx + .34 * r, cy + .12 * r), (cx + .30 * r, cy - .35 * r)], color=hx('#33302c'))]
        else:                                                                                     # vidrio no
            I += [dict(poly=[(cx - .18 * r, cy - .5 * r), (cx + .18 * r, cy - .5 * r), (cx + .18 * r, cy + .1 * r), (cx + .07 * r, cy + .28 * r), (cx + .07 * r, cy + .5 * r), (cx - .07 * r, cy + .5 * r), (cx - .07 * r, cy + .28 * r), (cx - .18 * r, cy + .1 * r)], color=hx('#33302c'))]
        if i > 1:
            d = r * .62
            I.append(dict(poly=[(cx - d - .08 * r, cy + d - .0 * r), (cx - d + .08 * r, cy + d + .08 * r), (cx + d + .08 * r, cy - d + .0 * r), (cx + d - .08 * r, cy - d - .08 * r)], color=ro))
    I.append(dict(text='compte amb les roques  ·  cuidado con las rocas', font='gothic_book', size=H * .052, x=W / 2, y=H * .07, color=hx('#2b2a27')))
    c = cartel('senal_platja', 1.36, .92, I, bl, pxm=620, rough=.42, desgaste=.0)
    P += [caja((1.40, .012, .96), (0, -.088, 1.66), K.inox(), .003, 1, .35), copia(c, (0, -.0950, 1.66))]
    t = tornillo(.007, .005, (0, 0, 0))
    P += [copia(t, (sx * .655, -.0945, 1.66 + sz * .435), (90, 0, 0)) for sx in (-1, 1) for sz in (-1, 1)]
    return P, cajas([((0, -.06, 1.62), (1.5, .07, 1.06)), ((.68, 0, .6), (.10, .10, 1.2)), ((-.68, 0, .6), (.10, .10, 1.2))])
