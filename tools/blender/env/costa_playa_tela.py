"""Lámina `mp_playa_tela`: sombrillas, hamacas, toallas y las cosas pequeñas de una playa de septiembre. Ver costa_playa.py."""
import math
import random

from mathutils import Matrix, Vector

import costa_playa as K
from costa_playa import Molde, arena, caja, copia, core, cuerda, espejo, export, geo, giro, hx, material, mats, mueve, objeto, ondula, pon, rad, tablas, tornillo

ATLAS = 'mp_playa_tela'
cajas = export.col_boxes


def ob(nombre, *a, **k):
    return objeto(ATLAS, nombre, *a, **k)


def reves(o, d=.004):
    """La otra cara de una tela: copia vuelta y separada `d` hacia abajo, con los mismos texeles."""
    c = core.duplicate(o)
    c.data.flip_normals()
    c.data.transform(Matrix.Translation((0, 0, -d)))
    return c


@material
def tinte():
    return K.lona_color('tinte', (.86, .86, .84), 'paint', .2)


@material
def crudo():
    return K.lona_color('crudo', hx('#ddd5c0'), sal=.25)


@material
def aluminio_palo():
    return mats.smart('aluminio_palo', hx('#c9cbca'), .34, .85, var=.05, bevel=0, layers=[mats.dust(amount=.2, color=K.SAL), mats.scratches(amount=.5, rough=.5, metal=.6, color=(.5, .5, .5))])


@material
def resina():
    return K.plastico('resina', hx('#dcd9cf'), rough=.42, barro=.06)


# ------------------------------------------------------------------------------------------------------------------ sombrillas
def _sombrilla(lados, r, alto, flecha, faldon, rayas, palo, inclina, rg):
    """Copa de gajos combados entre varillas, palo clavado en la arena. rayas: qué gajos van en crudo."""
    P, Q = [], []
    zt = alto
    def punto(u, t, arriba=0.0):
        g = math.tau * t / lados
        k = t % 1
        hunde = math.sin(math.pi * k)
        rr = r * u * (1 - .055 * hunde * u)
        z = zt - flecha * (u ** 1.75) - .030 * r * hunde * (4 * u * (1 - u)) - .035 * hunde * u * u
        return Vector((rr * math.cos(g), rr * math.sin(g), z + arriba))
    gajos = {}
    for tipo, mat in ((0, tinte()), (1, crudo())):
        filas = [[punto(u, t / 4) for t in range(5)] for u in (.02, .28, .52, .76, 1.0)]
        o = pon(geo.loft('gajo', filas, mat, closed=False, smooth_angle=60, flip=True), 1.0)
        fa = [[punto(1, t / 4) + Vector((0, 0, 0)) for t in range(5)], [punto(1, t / 4) * 1.0 + Vector((.006 * math.cos(math.tau * t / 4 / lados), 0, -faldon * (.82 + .18 * math.sin(math.pi * t / 4)) )) for t in range(5)]]
        f = pon(geo.loft('faldon', fa, mat, closed=False, smooth_angle=60, flip=True), .8)
        gajos[tipo] = [o, f]
    for i in range(lados):
        for o in gajos[rayas(i)]:
            c = copia(o, rot=(0, 0, 360 * i / lados))
            Q += [c]
            d = core.duplicate(c)
            d.data.flip_normals()
            d.data.transform(Matrix.Translation((0, 0, -.005)) if o.name.startswith('gajo') else Matrix.Diagonal((.994, .994, 1, 1)))
            Q.append(d)
    for g in gajos.values():
        core.delete(g)
    A = aluminio_palo()
    v = pon(geo.tube('varilla', [tuple(punto(u, 0, -.012)) for u in (.02, .35, .7, .985)], .0035, 4, A, caps=False), .35)
    b = pon(geo.tube('puntal', [(.018, 0, zt - flecha - .18), (r * .48, 0, punto(.48, 0).z - .014)], .0030, 4, A, caps=False), .3)
    for i in range(lados):
        Q += [copia(v, rot=(0, 0, 360 * i / lados)), copia(b, rot=(0, 0, 360 * i / lados))]
    core.delete([v, b])
    if palo == 'madera':
        Q.append(pon(geo.tube('palo', [(0, 0, 1.02), (0, 0, zt + .01)], .017, 9, K.pino_v()), .7))
        P.append(pon(geo.tube('palo', [(0, 0, -.06), (0, 0, 1.06)], .019, 9, K.pino_v()), .8))
        P.append(pon(geo.tube('casquillo', [(0, 0, .97), (0, 0, 1.09)], .0225, 9, A), .6))
    else:
        Q.append(pon(geo.tube('palo', [(0, 0, 1.02), (0, 0, zt + .01)], .0125, 8, A), .7))
        P.append(pon(geo.tube('palo', [(0, 0, -.06), (0, 0, 1.06)], .016, 8, resina()), .8))
        P.append(pon(geo.lathe('mando', [(.017, .99), (.030, 1.0), (.030, 1.03), (.017, 1.04)], 8, K.M.goma()), .5))
    Q.append(pon(geo.lathe('perilla', [(.020, zt - .006), (.022, zt + .012), (.014, zt + .030), (.016, zt + .045), (.0, zt + .062)], 8, K.pino_v() if palo == 'madera' else resina()), .5))
    Q.append(pon(geo.lathe('corredera', [(.019, zt - flecha - .21), (.030, zt - flecha - .20), (.030, zt - flecha - .165), (.019, zt - flecha - .155)], 8, resina()), .4))
    m = Matrix.Translation((0, 0, 1.05)) @ giro(inclina, 0, rg) @ Matrix.Translation((0, 0, -1.05))
    P += [mueve(o, m) for o in Q]
    mo = pon(geo.lathe('monticulo', [(.17, -.02), (.13, .008), (.08, .032), (.030, .055), (.018, .058)], 12, arenilla()), .5)
    P.append(ondula(mo, .010, 9, 2))
    top = [((0, 0, .55), (.05, .05, 1.1)), (tuple(m @ Vector((0, 0, 1.45))), (.06, .06, .8))]      # la copa no choca: por debajo se pasa
    return P, cajas(top)


@material
def arenilla():
    return mats.smart('arenilla', K.ARENA, .96, 0, var=.10, micro=1.0, micro_scale=55, bevel=0, bump_dist=.005)


@ob('mp_sombrilla_playa_01', 'fabric', 'beach', lod=((14, .5), (38, .28)), notas='Sombrilla de gajos alternos (crudo y el `color` de la pieza), palo de madera clavado en la arena, algo inclinada: 2,0 m de copa, 2,15 de alto. Objeto suelto.')
def sombrilla_01():
    return _sombrilla(8, 1.0, 2.16, .36, .13, lambda i: i % 2, 'madera', 10, 22)


@ob('mp_sombrilla_playa_02', 'fabric', 'beach', lod=((14, .5), (38, .28)), notas='Sombrilla lisa del `color` de la pieza, palo metálico e inclinada hacia el sol: 1,8 m de copa, 1,95 de alto. Objeto suelto.')
def sombrilla_02():
    return _sombrilla(8, .92, 1.98, .30, .06, lambda i: 0, 'metal', 17, 0)


# ------------------------------------------------------------------------------------------------------------------ hamaca y silla
def _lona(perfil, ancho, mat, comba=.02, peso=.9, n=4):
    filas = [[(x, -ancho / 2 + ancho * i / n, z - comba * math.sin(math.pi * i / n)) for i in range(n + 1)] for x, z in perfil]
    o = pon(geo.loft('lona', filas, mat, closed=False, smooth_angle=60), peso)
    return [o, reves(o, .004)]


@ob('mp_hamaca', 'plastic', 'beach', lod=((13, .5), (36, .25)), notas='Hamaca de resina con lona del `color` de la pieza, cabecero levantado: 1,95 × 0,68 × 0,80 m. El largo va en x y la cabecera en −x. Objeto suelto.')
def hamaca():
    R, P = resina(), []
    W = .68
    la = [(.96, .30), (.90, .325), (.10, .325), (-.28, .325), (-.34, .315)]
    for s in (-1, 1):
        P.append(pon(geo.tube('larguero', [(x, s * (W / 2 - .025), z) for x, z in la], .024, 8, R), .9))
        P.append(pon(geo.tube('cabecero', [(-.26, s * (W / 2 - .07), .335), (-.60, s * (W / 2 - .07), .56), (-.90, s * (W / 2 - .07), .775)], .019, 7, R), .8))
        P.append(pon(geo.tube('brazo', [(.16, s * (W / 2 - .02), .33), (.12, s * (W / 2 - .01), .50), (.04, s * (W / 2 - .01), .525), (-.22, s * (W / 2 - .01), .525), (-.30, s * (W / 2 - .02), .44)], .018, 7, R), .7))
        P.append(pon(geo.tube('tirante', [(-.60, s * (W / 2 - .075), .555), (-.72, s * (W / 2 - .03), .30), (-.80, s * (W / 2 - .03), .02)], .016, 6, R), .6))
        P.append(pon(geo.tube('pata', [(.78, s * (W / 2 - .03), .32), (.80, s * (W / 2 - .03), .02)], .022, 7, R), .7))
        P.append(pon(geo.tube('pata', [(-.18, s * (W / 2 - .03), .32), (-.14, s * (W / 2 - .03), .02)], .022, 7, R), .7))
    for x, z, y in ((.95, .30, W / 2 - .02), (-.9, .775, W / 2 - .06), (-.80, .03, W / 2 - .03), (.80, .05, W / 2 - .03), (-.14, .05, W / 2 - .03)):
        P.append(pon(geo.tube('traviesa', [(x, -y, z), (x, y, z)], .018, 6, R), .6))
    P += _lona([(.92, .345), (.55, .340), (.18, .338), (-.24, .342)], .60, tinte(), .020) + _lona([(-.27, .350), (-.50, .505), (-.72, .655), (-.90, .800)], .53, tinte(), .020)
    co = geo.box('cojin', (.30, .44, .07), (0, 0, 0), crudo(), bevel=.03, seg=2)
    P.append(mueve(pon(co, .8), Matrix.Translation((-.74, 0, .715)) @ giro(0, 35.5, 0)))
    return P, cajas([((.30, 0, .31), (1.3, .66, .07)), ((-.60, 0, .56), (.66, .6, .10)), ((.79, 0, .15), (.06, .64, .30)), ((-.16, 0, .15), (.06, .64, .30)), ((-.74, 0, .28), (.10, .64, .5))])


@ob('mp_silla_playa', 'aluminium', 'beach', lod=((12, .5), (32, .25)), notas='Silla baja de playa de aluminio con lona a rayas del `color` de la pieza: 0,62 × 0,60 × 0,78 m, respaldo en −z. Objeto suelto.')
def silla():
    A, P = aluminio_palo(), []
    for s in (-1, 1):
        y = s * .27
        P += [pon(geo.tube('marco', [(.28, y, .05), (.27, y, .26), (.20, y, .285), (-.18, y, .20), (-.24, y, .05)], .011, 6, A), .7), pon(geo.tube('respaldo', [(-.14, y, .20), (-.24, y, .46), (-.34, y, .76)], .011, 6, A), .7),
              pon(geo.tube('brazo', [(-.25, y * 1.05, .47), (.05, y * 1.05, .475), (.24, y * 1.05, .465), (.26, y * 1.02, .27)], .011, 6, A), .6), caja((.24, .035, .016), (.06, y * 1.05, .490), K.pino(), .004, 1, .7)]
    P += [pon(geo.tube('tr', [(x, -.27, z), (x, .27, z)], .010, 6, A), .5) for x, z in ((.28, .05), (-.24, .05), (-.34, .76), (.24, .28))]
    w = .52 / 5
    for i in range(5):
        for perfil in ([(.25, .288), (.05, .235), (-.15, .205)], [(-.155, .22), (-.24, .44), (-.335, .755)]):
            filas = [[(x, -.26 + w * (i + k), z - .018 * math.sin(math.pi * (i + k) / 5)) for k in (0, 1)] for x, z in perfil]
            o = pon(geo.loft('lona', filas, tinte() if i % 2 == 0 else crudo(), closed=False, smooth_angle=60), .8)
            P += [o, reves(o, .004)]
    for o in P:
        mueve(o, giro(0, 0, -90))
    return P, cajas([((0, -.02, .24), (.54, .5, .06)), ((0, .25, .48), (.54, .08, .56)), ((0, .0, .10), (.56, .52, .06))])


# ------------------------------------------------------------------------------------------------------------------ toallas
def _rizo(n, color, dibujo=None, group='main'):
    def f(nb, st):
        if dibujo:
            dibujo(nb, st)
        a, _ = nb.noise(scale=420, detail=2)
        b, _ = nb.noise(scale=22, detail=5)
        v = nb.mr(nb.add(nb.mul(a, .6), nb.mul(b, .4)), .25, .75, .80, 1.10)
        st.col = nb.cmul(st.col, nb.comb(v, v, v))
        st.h = nb.add(st.h, nb.add(nb.mul(a, .5), nb.mul(b, .8)))
    return mats.smart(n, color, .96, 0, var=.05, bevel=0, bump_dist=.006, group=group, layers=[f, mats.dust(color=K.ARENA, amount=.30, scale=14), mats.grime(color=K.ARENA, height=.010, amount=.35, scale=12)])


def _toalla(mat, w, l, semilla, doblez=0.0, arruga=1.0):
    a = random.Random(semilla)
    nx, ny = 18, 11
    f = [a.uniform(0, 6.28) for _ in range(6)]
    filas = []
    for j in range(ny + 1):
        fila = []
        for i in range(nx + 1):
            u, v = i / nx - .5, j / ny - .5
            x, y = l * u + .025 * math.sin(7 * v + f[0]), w * v + .030 * math.sin(5.5 * u + f[1])
            z = .012 + arruga * (.011 * max(0, math.sin(9 * u + 5 * v + f[2])) + .010 * max(0, math.sin(13 * v - 7 * u + f[3])) + .008 * max(0, math.sin(21 * u + 9 * v + f[4])))
            if doblez and u + v > .5 + doblez * .5 - .28:                             # esquina vuelta
                k = (u + v) - (.5 + doblez * .5 - .28)
                x, y, z = x - k * l * 1.1, y - k * w * 1.2, z + .018 + .03 * math.sin(min(1, k * 4) * math.pi) 
            fila.append((x, y, z))
        filas.append(fila)
    o = pon(geo.loft('toalla', filas, mat, closed=False, smooth_angle=70), 1.0)
    uv = o.data.uv_layers['dUV'].data                                                  # dUV en metros de la toalla extendida
    for p in o.data.polygons:
        for i in p.loop_indices:
            v = o.data.loops[i].vertex_index
            uv[i].uv = ((v % (nx + 1)) / nx * l, (v // (nx + 1)) / ny * w)
    # por la normal: en la esquina vuelta la cara de abajo queda arriba. Con sus propios texeles, y pocos: si los comparte, el horno deja arriba la sombra de contacto de la de abajo
    return [o, pon(K.forro(o, .007), .4)]


def _franjas(cols, paso):
    def d(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        for c, a, b in cols:
            k = nb.math('FRACT', nb.mul(x, 1 / paso))
            m = nb.mul(nb.mr(k, a - .004, a + .004), nb.mr(k, b + .004, b - .004))
            st.col = nb.mixc(m, st.col, hx(c))
    return d


@ob('mp_toalla_01', 'fabric', 'beach', lod=((10, .4), (26, .15)), notas='Toalla extendida a franjas blancas y del `color` de la pieza, con arrugas: 1,75 × 0,95 m. Sin colisión.')
def toalla_01():
    return _toalla(_rizo('rizo_rayas', (.84, .84, .82), _franjas((('#ffffff', .0, .22), ('#8f8f8c', .48, .52), ('#8f8f8c', .70, .74)), .35), 'paint'), .95, 1.75, 3), None


@ob('mp_toalla_02', 'fabric', 'beach', lod=((10, .4), (26, .15)), notas='Toalla lisa del `color` de la pieza con cenefa, una esquina vuelta: 1,70 × 0,90 m. Sin colisión.')
def toalla_02():
    def d(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        for a, b in ((.08, .13), (.15, .165), (1.57, 1.62), (1.535, 1.55)):
            st.col = nb.mixc(nb.mul(nb.mr(x, a - .002, a + .002), nb.mr(x, b + .002, b - .002)), st.col, (.95, .94, .90))
    return _toalla(_rizo('rizo_liso', (.84, .84, .82), d, 'paint'), .90, 1.70, 8, doblez=.62, arruga=1.3), None


@ob('mp_toalla_03', 'fabric', 'beach', lod=((10, .4), (26, .15)), notas='Pareo grande de algodón con dibujo geométrico y flecos, color fijo: 2,0 × 1,5 m. Sin colisión.')
def toalla_03():
    def d(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        r = nb.math('SQRT', nb.add(nb.math('POWER', nb.sub(x, 1.0), 2), nb.math('POWER', nb.sub(y, .75), 2)))
        t = nb.math('ARCTAN2', nb.sub(y, .75), nb.sub(x, 1.0))
        for n, r0, r1, c in ((8, .10, .30, '#d9cba6'), (16, .30, .46, '#c9743e'), (24, .46, .64, '#d9cba6')):
            p = nb.math('ABSOLUTE', nb.math('SINE', nb.mul(t, n / 2)))
            lim = nb.add(r0, nb.mul(p, r1 - r0))
            st.col = nb.mixc(nb.mul(nb.mr(nb.sub(lim, r), -.003, .003), nb.mr(r, r0 - .002, r0 + .002)), st.col, hx(c))
        for r0 in (.095, .305, .465, .66, .68):
            st.col = nb.mixc(nb.mr(nb.math('ABSOLUTE', nb.sub(r, r0)), .008, .005), st.col, hx('#e6dbbd'))
        for v, lim in ((x, 2.0), (y, 1.5)):
            for a in (.06, .09, lim - .06, lim - .09):
                st.col = nb.mixc(nb.mr(nb.math('ABSOLUTE', nb.sub(v, a)), .008, .005), st.col, hx('#d9cba6'))
    return _toalla(_rizo('pareo', hx('#33708a'), d), 1.5, 2.0, 15, arruga=1.5), None


# ------------------------------------------------------------------------------------------------------------------ cosas de playa
@ob('mp_nevera_playa', 'plastic', 'beach', lod=((11, .5), (28, .25)), notas='Nevera rígida de playa con asa, cuerpo del `color` de la pieza y tapa blanca: 0,42 × 0,28 × 0,38 m. Objeto suelto.')
def nevera():
    F, B = K.plastico('nevera', (.84, .84, .82), group='paint', rough=.4, barro=.07), K.plastico('nevera_tapa', hx('#e2dfd6'), rough=.38, barro=0)
    o = geo.loft('cuerpo', [[(x, y, z) for x, y in geo.rounded_rect_pts(w, d, .04, 4)] for z, w, d in ((0, .35, .21), (.01, .37, .23), (.20, .395, .255), (.285, .405, .265), (.29, .405, .265))], F, cap_start=True, smooth_angle=40)
    P = [pon(o, 1.0)]
    t = geo.loft('tapa', [[(x, y, z) for x, y in geo.rounded_rect_pts(w, d, .045, 4)] for z, w, d in ((.285, .41, .27), (.285, .425, .285), (.325, .425, .285), (.342, .40, .26), (.345, .34, .20), (.338, .33, .19))], B, cap_end=True, smooth_angle=35)
    P.append(pon(t, 1.0))
    P.append(pon(geo.tube('asa', [(-.212, 0, .265), (-.222, 0, .33), (-.19, 0, .385), (.19, 0, .385), (.222, 0, .33), (.212, 0, .265)], .011, 7, B), .8))
    P += [pon(geo.lathe('eje', [(.024, 0), (.024, .010), (0, .014)], 9, B), .5, False, (s * .205, 0, .265), (0, 90 * s, 0)) for s in (-1, 1)]
    return P, cajas([((0, 0, .17), (.41, .27, .34)), ((0, 0, .385), (.38, .02, .02))])


@ob('mp_cubo_playa', 'plastic', 'beach', lod=((8, .5), (20, .3)), notas='Cubo de playa del `color` de la pieza con su asa y la pala dentro: 21 cm de diámetro, 34 de alto con la pala. Objeto suelto.')
def cubo():
    F, A = K.plastico('cubo', (.86, .86, .84), group='paint', rough=.32, barro=.05), K.plastico('pala', hx('#e0aa23'), rough=.32, barro=0)
    P = [pon(geo.lathe('cubo', [(0, .0), (.066, 0), (.072, .006), (.088, .150), (.096, .152), (.096, .166), (.088, .166), (.070, .012), (0, .010)], 14, F), 1.0)]
    P.append(pon(geo.tube('asa', [(.092 * math.cos(t), .02 - .088 * math.sin(t), .158 - .035 * math.sin(t)) for t in [math.pi * i / 8 for i in range(9)]], .0038, 5, A), .5))
    hoja = geo.loft('hoja', [[(x, y * w, z + .012 * abs(y) * (x > .17)) for y in (-1, -.5, 0, .5, 1)] for x, w, z in ((.16, .030, .012), (.19, .048, .008), (.25, .050, .006), (.29, .030, .010), (.30, .012, .012))], A, closed=False, smooth_angle=60, flip=True)
    d = core.duplicate(hoja)
    d.data.flip_normals()
    d.data.transform(Matrix.Translation((0, 0, -.003)))
    pa = pon(core.join([geo.tube('mango', [(0, 0, .012), (.10, 0, .018), (.17, 0, .016)], .010, 7, A), hoja, d], 'pala'), .8)
    P.append(mueve(pa, Matrix.Translation((.035, .030, .345)) @ giro(0, 76, 205)))
    return P, cajas([((0, 0, .083), (.17, .17, .166))])


@ob('mp_castillo_arena', 'sand', 'beach', lod=((9, .5), (22, .3)), notas='Castillo de arena a medio hacer, con el rastrillo y el molde de estrella al lado: 0,8 × 0,7 m. Sin colisión; no se mueve.')
def castillo():
    R_, S = K.plastico('molde', hx('#d2452f'), rough=.32, barro=0), arenilla()
    P = []
    to = pon(geo.lathe('torre', [(.100, -.01), (.090, .012), (.084, .03), (.070, .150), (.060, .158), (0, .160)], 12, S), .7)
    for k, (x, y, e) in enumerate(((-.09, -.04, 1.0), (.11, -.06, .92), (.01, .12, 1.08))):
        P.append(ondula(copia(to, (x, y, 0), (0, 0, 50 * k), (1, 1, e)), .008, 14, k))
    core.delete(to)
    P.append(ondula(pon(geo.lathe('monton', [(.30, -.012), (.22, .018), (.12, .050), (0, .066)], 16, S), .6), .022, 8, 5))
    ra = [geo.tube('mango', [(0, 0, .012), (.12, 0, .020), (.19, 0, .030)], .009, 6, R_), geo.box('peine', (.022, .11, .010), (.20, 0, .030), R_, bevel=.003, seg=1)] + [geo.box('pua', (.010, .010, .034), (.205, y, .014), R_, bevel=0) for y in (-.045, -.015, .015, .045)]
    P.append(mueve(pon(core.join(ra, 'rastrillo'), .8), Matrix.Translation((-.22, -.34, 0)) @ giro(0, 0, -14)))
    es = [(r * math.cos(math.pi * i / 5 + .3), r * math.sin(math.pi * i / 5 + .3)) for i, r in ((i, .070 if i % 2 == 0 else .036) for i in range(10))]
    e = geo.loft('estrella', [[(x * 1.08, y * 1.08, 0) for x, y in es], [(x, y, .026) for x, y in es], [(x * .85, y * .85, .034) for x, y in es]], R_, cap_end=True, smooth_angle=30)
    P.append(mueve(pon(e, .8), Matrix.Translation((-.40, .06, 0))))
    return P, None


@ob('mp_sandalias', 'rubber', 'beach', lod=((7, .5), (16, .3)), notas='Par de chanclas del `color` de la pieza, una a medio pisar: 0,34 × 0,30 m. Sin colisión.')
def sandalias():
    G, N = K.plastico('chancla', (.84, .84, .82), group='paint', rough=.75, sol=.2, arana=.2, barro=.0), K.M.goma()
    con = [(-.130, -.012), (-.128, .018), (-.11, .034), (-.05, .035), (.02, .040), (.08, .049), (.115, .044), (.135, .018), (.132, -.012), (.11, -.034), (.07, -.043), (.01, -.036), (-.05, -.030), (-.11, -.030)]
    ring = lambda z, k: [(x * k, y * k, z + .012 * max(0, x / .13) ** 2) for x, y in con]   # noqa: E731
    q = [pon(geo.loft('suela', [ring(0, .96), ring(.004, 1), ring(.017, 1), ring(.020, .965)], G, cap_start=True, cap_end=True, smooth_angle=35, flip=True), 1.0)]
    q += [pon(geo.tube('tira', [(.072, .002, .020), (.060, .004, .046), (.030, s * .026, .050), (-.005, s * .036, .032), (-.022, s * .037, .012)], .0058, 6, N, radii=[.004, .005, .008, .007, .006]), .7) for s in (-1, 1)]
    a = pon(core.join(q, 'chancla'), 1.0)
    b = espejo(a)
    return [mueve(a, Matrix.Translation((.0, -.075, 0)) @ giro(0, 0, 12)), mueve(b, Matrix.Translation((.04, .075, .010)) @ giro(6, 4, -24))], None


@ob('mp_balon_playa', 'plastic', 'beach', lod=((9, .5), (24, .3)), notas='Balón hinchable de gajos de colores, 36 cm. Objeto suelto: rueda.')
def balon():
    def gajos(nb, st):
        x, z, _ = nb.sep(nb.uv('dUV'))
        t = nb.mul(nb.math('FRACT', nb.add(x, 1)), 6)
        k = nb.math('FLOOR', t)
        for i, c in enumerate(('#d8452c', '#e8e3d4', '#2c77a4', '#e8e3d4', '#e6b62e', '#e8e3d4')):
            st.col = nb.mixc(nb.mr(nb.math('ABSOLUTE', nb.sub(k, i)), .5, .4), st.col, hx(c))
        f = nb.math('ABSOLUTE', nb.sub(nb.math('FRACT', t), .5))
        st.h = nb.add(st.h, nb.mul(nb.mr(f, .482, .498), -.5))
        st.col = nb.mixc(nb.mr(nb.math('ABSOLUTE', z), .172, .174), st.col, hx('#e8e3d4'))
    m = mats.smart('balon', hx('#e8e3d4'), .26, 0, var=.03, bevel=0, bump_dist=.004, layers=[gajos, mats.scratches(amount=.3, color=(.7, .68, .6), metal=0, rough=.5), mats.grime(color=K.ARENA, height=.12, amount=.5)])
    o = geo.sphere('balon', .18, 18, 12, (0, 0, 0), m)
    o = K.uv_vueltas(pon(o, 1.2))
    mueve(o, Matrix.Translation((0, 0, .18)) @ giro(28, 14, 0))
    return [o], cajas([((0, 0, .18), (.26, .26, .26)), ((0, 0, .18), (.26, .26, .26), 45)])


@ob('mp_bolsa_playa', 'fabric', 'beach', lod=((10, .5), (26, .3)), notas='Capazo de palma con asas de cuerda y una toalla del `color` de la pieza asomando: 0,48 × 0,30 × 0,55 m. Objeto suelto.')
def bolsa():
    def palma(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        a, b = nb.math('SINE', nb.mul(nb.add(x, y), math.tau / .028)), nb.math('SINE', nb.mul(nb.sub(x, y), math.tau / .028))
        k = nb.mul(a, b)
        st.h = nb.add(st.h, nb.mul(nb.math('ABSOLUTE', k), 1.0))
        v = nb.mr(nb.math('ABSOLUTE', k), 0, .5, .45, 1.06)
        st.col = nb.cmul(st.col, nb.comb(v, v, v))
        st.col = nb.mixc(nb.mul(nb.mr(nb.math('ABSOLUTE', nb.sub(y, .19)), .030, .026), nb.mr(a, .0, .1)), st.col, hx('#9c4a2c'))
    m = mats.smart('palma', hx('#c6a76c'), .85, 0, var=.10, bevel=0, bump_dist=.004, layers=[palma, mats.dirt(amount=.4, dist=.05), *arena(.06, .6)])
    sec = [(0, .30, .17), (.02, .34, .20), (.12, .40, .25), (.24, .44, .27), (.33, .47, .26), (.345, .475, .262)]
    an = lambda w, d, z: [(w / 2 * math.cos(t), d / 2 * math.sin(t), z + .018 * math.cos(2 * t) * (z > .3)) for t in [math.tau * i / 18 for i in range(18)]]  # noqa: E731
    o = pon(geo.loft('capazo', [an(w, d, z) for z, w, d in sec], m, cap_start=True, smooth_angle=60), 1.0)
    i = pon(geo.loft('dentro', [an(w - .014, d - .014, z) for z, w, d in sec[2:]], m, smooth_angle=60, flip=True), .4)
    P = [o, i]
    for s in (-1, 1):
        P.append(cuerda(K.cabo(), [(-.11, s * .128, .27), (-.10, s * .135, .36), (-.06, s * .10, .50), (0, s * .07, .545), (.06, s * .10, .50), (.10, s * .135, .36), (.11, s * .128, .27)], .010, 6, .7))
    t = geo.sphere('rollo', .1, 12, 7, (0, 0, 0), _rizo('rizo_bolsa', (.84, .84, .82), None, 'paint'))
    t.data.transform(Matrix.Translation((-.02, 0, .315)) @ Matrix.Diagonal((1.75, 1.0, .62, 1)))
    P.append(pon(ondula(t, .030, 9, 4), .7))
    return P, cajas([((0, 0, .17), (.42, .25, .34))])


@ob('mp_tienda_playa', 'fabric', 'beach', lod=((15, .5), (40, .25)), notas='Tienda baja de media cúpula para la sombra, del `color` de la pieza, abierta hacia +z, con sacos de arena: 2,10 × 1,35 × 1,20 m. Las balas pasan; es un objeto suelto.')
def tienda():
    T, C = tinte(), crudo()
    P = []
    R, D, H = 1.05, 1.15, 1.18
    nx, ny = 14, 7
    filas = []
    for j in range(ny + 1):
        v = j / ny                                                                     # 0 delante (arco), 1 detrás, en el suelo
        ang = v * math.pi / 2
        fila = []
        for i in range(nx + 1):
            t = math.pi * i / nx
            rx, rz = R * (1 - .22 * v ** 2), H * math.cos(ang) ** .8 + .02
            hunde = .030 * math.sin(math.pi * v) * abs(math.sin(t * 2))
            fila.append((-rx * math.cos(t) * (1 - .0 * v), -.55 + D * math.sin(ang) * (.35 + .65 * math.sin(t) ** .6), (rz * math.sin(t) ** .75) - hunde))
        filas.append(fila)
    o = pon(geo.loft('copa', filas, T, closed=False, smooth_angle=60), 1.0)
    P += [o]
    P.append(K.forro(o, .006))
    A = resina()
    P.append(pon(geo.tube('arco', [(-R * math.cos(math.pi * i / 16), -.555, H * 1.0 * math.sin(math.pi * i / 16) ** .75 + .024) for i in range(17)], .008, 6, A), .6))
    P.append(pon(geo.tube('arco', [(-R * .86 * math.cos(math.pi * i / 16), -.57 + D * .50 * (.35 + .65 * math.sin(math.pi * i / 16) ** .6), H * .84 * math.sin(math.pi * i / 16) ** .75 + .0) for i in range(17)], .006, 5, A, caps=False), .4))
    su = geo.plane('suelo', 1.95, 1.05, (0, -.12, .014), C, 'XY', 12, 7)
    for v in su.data.vertices:
        v.co.x *= 1 - .42 * max(0, v.co.y + .15) / .55
    P.append(pon(ondula(su, .016, 4, 3, (0, 0, 1)), .7))
    s = geo.sphere('saco', .10, 10, 6, (0, 0, 0), C)
    s.data.transform(Matrix.Diagonal((1.2, .8, .55, 1)))
    s = pon(ondula(s, .018, 12, 2), .6)
    P += [copia(s, (x, -.60, .045), (0, 0, g)) for x, g in ((-1.0, 20), (1.0, -35))] + [copia(s, (x, .42, .045), (0, 0, g)) for x, g in ((-.55, 70), (.5, 110))]
    core.delete(s)
    for sx in (-1, 1):
        P.append(cuerda(K.cabo(), [(sx * 1.02, -.56, .12), (sx * 1.10, -.95, .01)], .004, 4, .3))
    return P, cajas([((0, .18, .45), (1.3, .5, .9)), ((-.82, -.15, .35), (.3, .8, .7)), ((.82, -.15, .35), (.3, .8, .7))])


@ob('mp_red_voley', 'fabric', 'beach', lod=((20, .6), (60, .4)), notas='Red de voley playa con sus dos postes y vientos: 8,8 m entre postes, 2,45 de alto. La malla deja ver y no para balas; solo chocan los postes.')
def red_voley():
    W, P = K.pino_v(), []
    L, zt, zb = 4.15, 2.38, 1.48
    for s in (-1, 1):
        P.append(pon(geo.tube('poste', [(s * 4.40, 0, -.05), (s * 4.40, 0, 2.46)], .055, 10, W), .6))
        P.append(pon(geo.lathe('proteccion', [(.085, .0), (.095, .03), (.095, 1.35), (.085, 1.38), (.055, 1.38)], 12, K.plastico('espuma', hx('#2f6d94'), rough=.7, barro=.14)), .6, False, (s * 4.40, 0, 0)))
        for z in (zt, zb):
            P.append(cuerda(K.cabo(), [(s * L, 0, z), (s * 4.40, 0, z + .03)], .006, 5, .4))
        P.append(cuerda(K.cabo(), [(s * 4.44, 0, 2.36), (s * 5.4, .0, .0)], .006, 5, .3))
    f = lambda x: .055 * (1 - (x / L) ** 2)                                                 # noqa: E731
    n = 16
    for z, h in ((zt, .065), (zb, .045)):                                                     # cintas de arriba y de abajo
        for y, fl in ((-.004, False), (.004, True)):
            filas = [[(x, y + .03 * math.sin(x * 1.3) * (z < 2), z - f(x) + dz) for x in [-L + 2 * L * i / n for i in range(n + 1)]] for dz in (-h / 2, h / 2)]
            P.append(pon(geo.loft('cinta', filas, crudo(), closed=False, smooth_angle=60, flip=fl), .6))
    H = mats.smart('hilo', hx('#2a2c2c'), .9, 0, var=.05, bevel=0)
    m = .17
    k = int(2 * L / m)
    yv = lambda x, z: .03 * math.sin(x * 1.3) * (zt - z) / (zt - zb)                          # noqa: E731
    hv = geo.tube('hilo', [(0, 0, zb), (0, 0, zt)], .0034, 3, H, caps=False, smooth_angle=180)
    hv = pon(hv, .15)
    for i in range(k + 1):
        x = -L + .03 + (2 * L - .06) * i / k
        P.append(mueve(core.duplicate(hv), Matrix.Translation((x, yv(x, zb) * .5, -f(x)))))
    hz = pon(geo.tube('hilo', [(x, yv(x, (zt + zb) / 2), -f(x)) for x in [-L + 2 * L * i / 10 for i in range(11)]], .0034, 3, H, caps=False, smooth_angle=180), .15)
    for j in range(1, 6):
        P.append(mueve(core.duplicate(hz), Matrix.Translation((0, 0, zb + (zt - zb) * j / 6))))
    core.delete([hv, hz])
    return P, cajas([((s * 4.40, 0, 1.22), (.15, .15, 2.44)) for s in (-1, 1)])
