"""Objetos de la obra de la torre blanca (mapa de las calas): palés de ladrillo y cemento, andamio, caseta, camión hormigonera y valla de malla.

    bash gpu.sh blender -t 3 -P tools/blender/env/costa_obra.py -- [--rapido] [--sin-horno] [--vistas] [--solo mp_a,mp_b] [--nada]

Un atlas de 2048² fuera de los .glb (mp_obra_{color,normal,orm}.webp) y un material, mp_obra. Las herramientas de piezas, UV y atlas son las de
costa_mobiliario.py; el manifiesto propio, props_manifest.mas.E.json. Salida en $BDB_KIT (por defecto, el borrador de las calas).

· Ejes: aquí z es arriba y el frente mira a −y; en el juego, el frente mira a +z y el origen queda a ras de suelo. El LARGO va en x.
· Ninguna marca: los rótulos («CIMENT», «OFICINA D'OBRA») son genéricos. El camión es un dibujo propio, sin modelo de referencia.
"""
import json
import math
import os
import random
import subprocess
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import costa_mobiliario as M  # noqa: E402
from lib import bake, core, geo, mats, render, text2d  # noqa: E402

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
TALLER = os.environ.get('BDB_E') or sys.exit('falta BDB_E: la carpeta de trabajo (allí van los objetos, y a su lado el borrador)')
SALIDA = os.environ.get('BDB_KIT', os.path.join(os.path.dirname(TALLER), 'borrador', 'assets', 'env', 'props'))
OBRA = TALLER + '/objetos'
LADO = 1024 if '--rapido' in ARGS else 2048
LAM = 'mp_obra'
rad = math.radians
hx, pon, copia, caja, uv_tabla, tornillo, material = M.hx, M.pon, M.copia, M.caja, M.uv_tabla, M.tornillo, M.material
OBJETOS, DX = {}, 0.0
POLVO = (.50, .47, .42)                                               # polvo de cemento


def objeto(nombre, surface, lod=((14, .45), (38, .16)), notas='', **extra):
    def d(fn):
        OBJETOS[nombre] = dict(fn=fn, surface=surface, category='combat', lod=lod, notas=notas, extra=extra)
        return fn
    return d


def choque(cajas):
    """Malla de choque: cajas (tamaño, centro[, giro z])."""
    P = []
    for c in cajas:
        o = geo.box('col', c[0], c[1], None, bevel=0, smooth_angle=None)
        if len(c) > 2:
            o.data.transform(Matrix.Translation(Vector(c[1])) @ Matrix.Rotation(rad(c[2]), 4, 'Z') @ Matrix.Translation(-Vector(c[1])))
        P.append(o)
    o = core.join(P, 'col')
    o.data.materials.clear()
    return o


def cierra(o):
    """Caras hacia fuera en una pieza cerrada hecha con geo.loft."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    core.weighted_normals(o, 20)
    return o


def tubo(mat, p, q, r=.024, lados=8, peso=.6, fino=0):
    """Barra de p a q."""
    return pon(geo.tube('tubo', [p, q], r, lados, mat, caps=True), peso, fino)


def serie(molde, sitios, giros=None, fino=None):
    """El molde y sus copias, con los mismos texeles: devuelve las piezas puestas en `sitios`."""
    out = []
    for k, s in enumerate(sitios):
        o = copia(molde, s, giros[k] if giros else (0, 0, 0))
        if fino is not None:
            o['fino'] = fino
        out.append(o)
    return out


# ------------------------------------------------------------------------------------------------------------------ materiales
def sucio(n=.35, alto=.25):
    return [mats.dust(color=POLVO, amount=n, scale=7), mats.grime(height=alto, amount=.7, color=(.34, .30, .24), scale=6)]


@material
def galva():
    return mats.smart('galva_obra', hx('#9ea3a2'), .48, .70, var=.10, bevel=0, layers=[
        mats.streaks(color=(.62, .62, .58), amount=.28, rough=.75, stretch=(30, 30, 1.0)), mats.rust(amount=.18, edge_boost=.35, scale=9, tint=(.7, .6, .55)),
        mats.chips(color=(.55, .53, .49), amount=.22, metal=0, rough=.95, scale=16, dh=.35), mats.dirt(amount=.5, dist=.04), *sucio(.25, .30)])


@material
def pino():
    return M._madera('pino_obra', hx('#a98a60'), rough=.78, sol=.65)


@material
def tablon():
    """Tablón de andamio con lechada seca encima."""
    def f(nb, st):
        n, _ = nb.noise(scale=7, detail=8, rough=.7)
        m = nb.mul(nb.mr(n, .52, .62), .85)
        st.col = nb.mixc(m, st.col, (.52, .50, .46))
        st.rough = nb.add(st.rough, nb.mul(m, .12))
        st.h = nb.add(st.h, nb.mul(m, .35))
    return mats.smart('tablon', hx('#8f744e'), .82, 0, var=.14, bevel=.003, bump_dist=.002, layers=[veta(hx('#9b7c52')), f, mats.dirt(amount=.5, dist=.02), mats.dust(color=POLVO, amount=.4)])


def veta(color):
    def base(nb, st):
        U = nb.uv('dUV')
        a, _ = nb.noise(nb.vscale(U, (1.7, 46, 1)), scale=1.0, detail=6, rough=.62)
        f, _ = nb.noise(nb.vscale(U, (7, 330, 1)), scale=1.0, detail=3, rough=.6)
        v = nb.add(nb.mr(a, .30, .72, .62, 1.34), nb.mr(f, .3, .7, -.10, .10))
        st.col = nb.cmul(nb.rgb(color), nb.comb(v, nb.mul(v, .97), nb.mul(v, .92)))
        st.h = nb.add(st.h, nb.add(nb.mul(a, .30), nb.mul(f, .22)))
    return base


def ladrillo(k):
    """Ladrillo hueco doble: barro naranja, estrías a lo largo y seis huecos por testa (la testa va en u > 1,5 del dUV de uv_tabla)."""
    n = f'hueco{k}'
    if n not in M._M:
        c = (hx('#b0694a'), hx('#a05d40'), hx('#b97b5a'))[k % 3]

        def f(nb, st):
            x, y, _ = nb.sep(nb.uv('dUV'))
            testa = nb.mr(x, 1.4, 1.5)
            cen = nb.mixf(nb.mr(x, 2.89, 2.91), 2.8, 3.0)                                       # centro en z de cada testa
            a = nb.math('ABSOLUTE', nb.sub(nb.math('FRACT', nb.add(nb.mul(y, 1 / .0345), .5)), .5))
            b_ = nb.math('ABSOLUTE', nb.sub(nb.math('FRACT', nb.mul(nb.sub(x, cen), 1 / .040)), .5))
            dentro = nb.mul(nb.mr(a, .40, .36), nb.mr(b_, .38, .34))
            orilla = nb.mul(nb.mr(nb.math('ABSOLUTE', y), .0530, .0515), nb.mr(nb.math('ABSOLUTE', nb.sub(x, cen)), .0405, .0390))
            m = nb.mul(nb.mul(dentro, orilla), testa)
            s = nb.math('SINE', nb.mul(y, math.tau / .0105))
            st.h = nb.add(st.h, nb.mul(nb.mul(s, nb.sub(1.0, testa)), .55))
            g, _ = nb.noise(scale=16, detail=7, rough=.65)
            st.col = nb.cmul(st.col, nb.comb(*[nb.mr(g, .3, .7, .84, 1.14)] * 3))
            st.col = nb.mixc(nb.mul(nb.mr(g, .60, .72), .35), st.col, (.50, .36, .27))
            st.col = nb.mixc(m, st.col, (.030, .016, .010))
            st.h = nb.sub(st.h, nb.mul(m, 2.5))
        M._M[n] = mats.smart(n, c, .88, 0, var=.16, bevel=0, bump_dist=.0016, layers=[f, mats.chips(color=tuple(min(1, q * 1.25) for q in c), amount=.16, metal=0, rough=.9, scale=20, edge_boost=.6), mats.dust(color=(.52, .36, .27), amount=.3)])
    return M._M[n]


@material
def bloque():
    return mats.smart('bloque_gris', hx('#9d988c'), .93, 0, var=.14, micro=.5, micro_scale=120, bevel=0, bump_dist=.003, layers=[M._poros(190, .6, .33), mats.chips(color=(.50, .48, .44), amount=.2, metal=0, rough=.95, scale=14), mats.dirt(amount=.5, dist=.05)])


@material
def saco():
    img = text2d.graphic('mp_obra_saco', 600, 400, [
        dict(rect=(0, 0, 600, 400), color=hx('#c9c0ab')), dict(rect=(0, 292, 600, 352), color=hx('#37647a')), dict(rect=(0, 50, 600, 74), color=hx('#37647a')),
        dict(text='CIMENT', font='gothic_demi', size=118, x=300, y=150, color=hx('#37647a')), dict(text='25 kg · gris', font='gothic_book', size=40, x=300, y=95, color=hx('#4a4a46'))])

    def f(nb, st):
        n, _ = nb.noise(scale=26, detail=4, rough=.6)
        r_, _ = nb.noise(nb.vscale(nb.uv('dUV'), (16, 5, 1)), scale=1.0, detail=5, distortion=1.2)
        st.h = nb.add(st.h, nb.mul(r_, 1.3))
        st.col = nb.cmul(st.col, nb.comb(*[nb.mr(r_, .3, .7, .84, 1.10)] * 3))
        st.col = nb.mixc(nb.mul(nb.mr(n, .55, .75), .35), st.col, POLVO)

    def v(nb):
        x, y, _ = nb.sep(nb.uv('dUV'))
        return nb.comb(nb.add(nb.mul(x, 1 / .62), .5), nb.add(nb.mul(y, 1 / .42), .5), 0)
    return mats.smart('saco', hx('#c9c0ab'), .86, 0, var=.05, bevel=0, bump_dist=.007, layers=[mats.decal(img, v, opacity=.92, rough=.8, wear=.16, wear_scale=16), f, mats.dirt(amount=.6, dist=.035, color=(.13, .12, .10)), mats.dust(color=POLVO, amount=.45)])


def chapa(n, color, **k):
    return mats.smart(n, color, k.get('rough', .46), 0, var=.05, bevel=.002, bump_dist=.0012, group='main', layers=[
        mats.fade(amount=.3, lighten=.15, desat=.25), mats.scratches(color=(.45, .44, .42), amount=.3, rough=.6, metal=.2, scale=2.5), mats.chips(color=mats.PRIMER, amount=.07, metal=.1, rough=.7, edge_boost=.6),
        mats.rust(amount=k.get('oxido', .14), edge_boost=.5, scale=8, tint=(.66, .54, .48)), *k.get('extra', ()), mats.streaks(color=(.30, .22, .15), amount=.38, rough=.75, stretch=(26, 26, 1)),
        mats.dirt(amount=.6, dist=.05), *sucio(k.get('polvo', .25), k.get('barro', .35))])


@material
def blanca():
    return chapa('chapa_blanca', hx('#dcd9cf'))


@material
def azul():
    return chapa('chapa_azul', hx('#35597a'), oxido=.2)


@material
def crema():
    return chapa('chapa_crema', hx('#e2d9c2'), polvo=.3)


@material
def naranja():
    return chapa('chapa_naranja', hx('#c96a2c'), polvo=.3)


@material
def negra():
    return chapa('chapa_negra', hx('#2c2e30'), oxido=.25, polvo=.35, barro=.7)


@material
def goma():
    return mats.smart('goma_obra', hx('#1d1e1f'), .82, 0, var=.08, bevel=.003, layers=[mats.dust(color=POLVO, amount=.55), mats.grime(height=.5, amount=.8, color=(.34, .29, .22), scale=7)])


@material
def luna():
    return mats.smart('luna_obra', (.018, .022, .025), .10, 0, var=.0, bevel=0, layers=[mats.dust(color=POLVO, amount=.30, scale=5), mats.grime(height=.5, amount=.25, color=(.34, .30, .24))])


@material
def faro():
    return mats.smart('faro_obra', hx('#c9ced0'), .18, .1, var=.02, bevel=0, layers=[mats.dust(color=POLVO, amount=.25)])


@material
def piloto():
    return mats.smart('piloto_obra', hx('#a3281c'), .28, 0, var=.02, bevel=0, layers=[mats.dust(color=POLVO, amount=.3)])


@material
def verde_red():
    """Malla de sombreo verde, opaca: se ve la trama de cerca."""
    def f(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        a = nb.math('SINE', nb.mul(x, math.tau / .010))
        b_ = nb.math('SINE', nb.mul(y, math.tau / .007))
        h = nb.maxf(a, b_)
        st.h = nb.add(st.h, nb.mul(h, .5))
        st.col = nb.mixc(nb.mul(nb.mr(h, .25, -.3), .7), st.col, (.012, .03, .02))
        w, _ = nb.noise(nb.vscale(nb.uv('dUV'), (1.1, 3.2, 1)), scale=1.0, detail=4, distortion=.8)
        st.h = nb.add(st.h, nb.mul(w, 2.4))
        st.col = nb.cmul(st.col, nb.comb(*[nb.mr(w, .3, .7, .80, 1.18)] * 3))
    return mats.smart('red_verde', hx('#3f7355'), .88, 0, var=.08, bevel=0, bump_dist=.005, layers=[f, mats.fade(amount=.4, lighten=.2, desat=.3), *sucio(.3, .3)])


@material
def hormigon():
    return M._hormigon('hormigon_obra', hx('#b1aa9b'), alto=.3, barro=.1)


def rotulo(n, w, h, items, fondo, rect, cara=-1):
    """Chapa con un rótulo dibujado: rect = (x0, x1, z0, z1) en el objeto, sobre una cara que mira a −y."""
    img = text2d.graphic('mp_obra_' + n, w, h, items)
    x0, x1, z0, z1 = rect
    return mats.smart('rot_' + n, fondo, .5, 0, var=.03, bevel=.002, layers=[
        mats.decal(img, mats.vec_plane('X' if cara < 0 else '-X', 'Z', (DX + x0) if cara < 0 else -(DX + x1), (DX + x1) if cara < 0 else -(DX + x0), z0, z1), opacity=.96, rough=.45, wear=.10, wear_scale=26),
        mats.streaks(color=(.30, .24, .17), amount=.3, rough=.7), *sucio(.2, .1)])


# ------------------------------------------------------------------------------------------------------------------ piezas comunes
def pale(cx, cy, largo=1.2, ancho=1.0):
    """Palé de tablas: tres patines de taco y siete tablas."""
    P = []
    t = uv_tabla(core_bisel(geo.box('tb', (largo, .105, .020), (0, 0, 0), pino(), bevel=0, smooth_angle=None), .003))
    pon(t, .8)
    for j in range(7):
        P.append(copia(t, (cx, cy + (ancho - .105) * (j / 6 - .5), .134), (0, 0, random.Random(j + int(cx * 10)).uniform(-.4, .4))))
    s = uv_tabla(core_bisel(geo.box('tr', (ancho, .10, .020), (0, 0, 0), pino(), bevel=0, smooth_angle=None), .003))
    pon(s, .7)
    c = pon(geo.box('taco', (.14, .10, .084), (0, 0, 0), pino(), bevel=.004, seg=1), .7)
    for i in (-1, 0, 1):
        x = cx + i * (largo / 2 - .07)
        P.append(copia(s, (x, cy, .114), (0, 0, 90)))
        b_ = copia(s, (x, cy, .010), (0, 0, 90))
        b_['fino'] = 1
        P.append(b_)
        for j in (-1, 0, 1):
            P.append(copia(c, (x, cy + j * (ancho / 2 - .05), .062), (0, 0, 90 if j else 0)))
    return P


def core_bisel(o, r=.004, seg=1):
    core.bevel(o, r, seg)
    core.weighted_normals(o, 35)
    return o


def caja_g(size, loc, mat, rot=(0, 0, 0), r=.006, seg=1, peso=1.0, fino=0):
    """Caja biselada y girada sobre su centro."""
    o = pon(geo.box('c', size, (0, 0, 0), mat, bevel=r, seg=seg), peso, fino)
    core.place(o, loc, rot)
    return o


# ------------------------------------------------------------------------------------------------------------------ palés
@objeto('mp_pales_obra', 'brick', lod=((13, .40), (34, .12)), notas='Dos palés de obra: ladrillo hueco a medio gastar y sacos de cemento con bloques encima. Cobertura de 2,4 × 1,2 × 1,25.', vistas=[(235, 16, 42, 1.08), (60, 24, 42, 1.08), (265, 4, 70, .55)])
def pales_obra():
    r = random.Random(5)
    P = pale(-.60, 0, 1.2, 1.0) + pale(.60, .02, 1.2, 1.0)
    L, A, H = .24, .115, .090
    mol = []
    for k in range(3):
        o = geo.box('hueco', (L, A, H), (0, 0, 0), ladrillo(k), bevel=0, smooth_angle=None)
        pon(uv_tabla(o), 1.25)
        mol.append(o)
    nx, ny, nz = 4, 9, 12
    for iz in range(nz):
        for ix in range(nx):
            for iy in range(ny):
                fuera = ix in (0, nx - 1) or iy in (0, ny - 1)
                if iz == nz - 1:                                                # última hilada, a medio coger
                    if ix + iy * .45 > 3.4 or (ix, iy) == (2, 2):
                        continue
                elif iz == nz - 2:
                    if ix == 3 and iy > 6:
                        continue
                elif not fuera:
                    continue
                x, y = -.60 + (ix - (nx - 1) / 2) * (L + .006), (iy - (ny - 1) / 2) * (A + .002)
                P.append(copia(mol[r.randrange(3)], (x + r.uniform(-.004, .004), y + r.uniform(-.003, .003), .146 + H / 2 + iz * (H + .001)), (0, 0, r.uniform(-.7, .7) + 180 * r.randrange(2))))
    P.append(caja_g((.24, .115, .09), (-.18, -.34, .146 + .09 * 11 + .05), ladrillo(1), (0, 0, 38), .002, 1, 1.0))
    # flejes de plástico que cinchan el palé
    for x in (-.86, -.34):
        y, z1 = .5310, .146 + (H + .001) * 11 + .003
        P.append(pon(geo.extrude('fleje', [(-y, .13), (-y, z1), (y, z1), (y, .13), (y + .003, .13), (y + .003, z1 + .003), (-y - .003, z1 + .003), (-y - .003, .13)], .014, goma(), 'YZ', offset=x, bevel=0), .5, 1))
    # sacos: cojín blando de 60 × 38, cruzados a hiladas
    sac = []
    for k in range(3):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=7, y_segments=4, size=.5)
        rk = random.Random(20 + k)
        fa = [(rk.uniform(0, 6.28), rk.uniform(6, 11), rk.uniform(6, 11)) for _ in range(3)]
        vs = list(bm.verts)
        arr = {}
        for v in vs:
            u, w = v.co.x * 2, v.co.y * 2
            hinch = (1 - abs(u) ** 5) * (1 - abs(w) ** 4)
            on = sum(math.sin(a + u * p_ + w * q) for a, p_, q in fa) * .0035
            v.co = Vector((u * .300 * (1 - .05 * abs(w) ** 3), w * .195 * (1 - .07 * abs(u) ** 3), .012 + .052 * hinch ** .40 + on * hinch))
            arr[v] = (u, w)
        g = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
        ab = [e for e in g['geom'] if isinstance(e, bmesh.types.BMVert)]
        for v in ab:
            v.co.z = -v.co.z * .92
        bmesh.ops.reverse_faces(bm, faces=[f for f in g['geom'] if isinstance(f, bmesh.types.BMFace)])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0005)
        bo = [e for e in bm.edges if e.is_boundary]
        bmesh.ops.bridge_loops(bm, edges=bo)
        o = core.obj_from_bmesh('saco', bm, saco(), smooth=True)
        uv = o.data.uv_layers.new(name='UVMap') if 'UVMap' not in o.data.uv_layers else o.data.uv_layers['UVMap']
        for p in o.data.polygons:
            s = 1 if p.normal.z >= 0 else -1
            for i in p.loop_indices:
                c = o.data.vertices[o.data.loops[i].vertex_index].co
                uv.data[i].uv = (c.x * s, c.y) if s > 0 else (c.x * s, c.y)
        # el derecho y el revés comparten dibujo: en el atlas van aparte
        for p in o.data.polygons:
            if p.normal.z < 0:
                for i in p.loop_indices:
                    uv.data[i].uv = (uv.data[i].uv[0], uv.data[i].uv[1] + 1.0)
        o['uv_mode'] = 'own'
        pon(o, 1.15)
        sac.append(o)
    for iz in range(7):
        z = .146 + .060 + iz * .0985
        if iz % 2 == 0:
            S = [(.60 - .29, -.30, 0), (.60 + .31, -.30, 0), (.60 - .29, .10, 0), (.60 + .31, .10, 0)]
            S += [(.60 - .28, .42, 0), (.60 + .30, .42, 0)] if iz < 5 else []
        else:
            S = [(.60 - .40, -.20, 90), (.60 - .0, -.20, 90), (.60 + .40, -.20, 90), (.60 - .40, .32, 90), (.60, .32, 90), (.60 + .40, .32, 90)]
        for x, y, g in S:
            P.append(copia(sac[r.randrange(3)], (x + r.uniform(-.014, .014), y * .93 + r.uniform(-.012, .012), z), (r.uniform(-1.2, 1.2), r.uniform(-1.2, 1.2), g + r.uniform(-3, 3) + 180 * r.randrange(2))))
    # bloques sueltos y un cubo encima
    b_ = pon(bloque_hueco(), 1.0)
    z = .146 + .060 + 6 * .0985 + .052
    for x, y, q, g in ((.40, -.22, 0, 4), (.83, -.20, 0, -3), (.60, .08, 0, 87), (.52, -.20, 1, 2)):
        P.append(copia(b_, (x, y, z + q * .201), (0, 0, g)))
    P += cubo((.93, .24, z), -14)
    return P, choque([((1.20, 1.06, 1.20), (-.60, 0, .60)), ((1.20, 1.04, 1.10), (.60, 0, .55)), ((.72, .60, .20), (.62, -.10, 1.15))])


def bloque_hueco():
    """Bloque de hormigón 40 × 20 × 20 con sus dos ojos."""
    bm = bmesh.new()
    X, Y = (-.2, -.165, -.0175, .0175, .165, .2), (-.1, -.068, .068, .1)
    V = {(i, j, k): bm.verts.new((X[i], Y[j], .2 * k)) for i in range(6) for j in range(4) for k in (0, 1)}
    hueco = lambda i, j: j == 1 and i in (1, 3)  # noqa: E731
    for i in range(5):
        for j in range(3):
            if hueco(i, j):
                for a, b_ in (((i, j), (i + 1, j)), ((i + 1, j), (i + 1, j + 1)), ((i + 1, j + 1), (i, j + 1)), ((i, j + 1), (i, j))):
                    bm.faces.new((V[(*b_, 0)], V[(*a, 0)], V[(*a, 1)], V[(*b_, 1)]))
            else:
                bm.faces.new((V[i, j, 1], V[i + 1, j, 1], V[i + 1, j + 1, 1], V[i, j + 1, 1]))
    for i in range(5):
        bm.faces.new((V[i, 0, 0], V[i + 1, 0, 0], V[i + 1, 0, 1], V[i, 0, 1]))
        bm.faces.new((V[i + 1, 3, 0], V[i, 3, 0], V[i, 3, 1], V[i + 1, 3, 1]))
    for j in range(3):
        bm.faces.new((V[0, j + 1, 0], V[0, j, 0], V[0, j, 1], V[0, j + 1, 1]))
        bm.faces.new((V[5, j, 0], V[5, j + 1, 0], V[5, j + 1, 1], V[5, j, 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return core.obj_from_bmesh('bloque', bm, bloque())


def cubo(loc, giro=0):
    """Capazo de goma con restos de mortero."""
    x, y, z = loc
    o = pon(geo.lathe('capazo', [(.0, .004), (.125, .004), (.135, .012), (.185, .235), (.197, .242), (.190, .250), (.176, .238), (.127, .022), (.0, .018)], 18, goma(), smooth_angle=45), .8)
    m = pon(geo.lathe('mortero', [(.168, .165), (.12, .176), (.0, .184)], 14, hormigon()), .6)
    return [copia(o, (x, y, z), (0, 0, giro)), copia(m, (x, y, z), (2, 3, giro))]


# ------------------------------------------------------------------------------------------------------------------ andamio
@objeto('mp_andamio_4m', 'metal', lod=((16, .5), (40, .2)), notas='Andamio bajo de dos tramos: 4,0 × 1,3 × 2,4, plataforma a 1,45 m, barandilla, rodapié y escala. Se ve y se dispara a través; los tablones y el rodapié paran las balas.', peso=.7, vistas=[(235, 12, 42, 1.06), (50, 20, 42, 1.06)])
def andamio():
    g, P = galva(), []
    X, Y, ALT = (-1.93, 0, 1.93), .52, 1.45
    marco = []
    for y in (-Y, Y):
        marco.append(tubo(g, (0, y, .06), (0, y, 2.40), .0245, 9, .8))
    for z in (.42, 1.36):
        marco.append(tubo(g, (0, -Y, z), (0, Y, z), .019, 7, .7))
    marco += [tubo(g, (0, -Y, 1.02), (0, -.16, 1.36), .014, 6, .6), tubo(g, (0, Y, 1.02), (0, .16, 1.36), .014, 6, .6)]
    for y in (-Y, Y):
        marco.append(pon(geo.box('husillo', (.13, .13, .008), (0, y, .006), g, bevel=.002, seg=1), .6))
        marco.append(tubo(g, (0, y, .01), (0, y, .08), .017, 7, .6))
        for z in (.40, 1.40, 1.86, 2.32):                                       # cuñas de enganche
            marco.append(pon(geo.box('cuña', (.05, .016, .05), (.0, y * 1.06, z), g, bevel=.002, seg=1), .5, 1))
    for x in X:
        P += [copia(o, (x, 0, 0)) for o in marco]
    larg = tubo(g, (-.965, 0, 0), (.965, 0, 0), .0195, 7, .7)
    for x in (-.965, .965):
        for y, z in ((Y, 1.90), (Y, 2.36), (-Y, 2.36)) if x < 0 else ((Y, 1.90), (Y, 2.36), (-Y, 1.90), (-Y, 2.36)):
            P.append(copia(larg, (x, y * 1.05, z)))
        P.append(copia(larg, (x, Y * 1.05, .42)))
    for x0, x1, y in ((-1.93, 0, Y * 1.07), (1.93, 0, Y * 1.07), (0, 1.93, -Y * 1.07)):   # cruces de San Andrés
        P.append(tubo(g, (x0, y, .42), (x1, y, 1.36), .0165, 6, .6))
    t = uv_tabla(core_bisel(geo.box('tablon', (1.98, .245, .038), (0, 0, 0), tablon(), bevel=0, smooth_angle=None), .004))
    pon(t, 1.1)
    r = random.Random(3)
    for x in (-.975, .975):
        for j in range(4):
            P.append(copia(t, (x + r.uniform(-.03, .03), -.378 + .252 * j + r.uniform(-.004, .004), ALT + .002 * (j % 2)), (0, 0, r.uniform(-.3, .3) + 180 * r.randrange(2))))
    rp = uv_tabla(core_bisel(geo.box('rodapie', (1.94, .024, .145), (0, 0, 0), tablon(), bevel=0, smooth_angle=None), .003))
    pon(rp, .9)
    for x in (-.965, .965):
        P += [copia(rp, (x, .495, ALT + .095)), copia(rp, (x, -.495, ALT + .095))]
    # escala por el hueco de la barandilla
    for y in (-.20, .20):
        P.append(tubo(g, (-2.0, y - .0, .02), (-1.90, y, 2.10), .014, 6, .6))
    for k in range(6):
        z = .28 + .28 * k
        P.append(tubo(g, (-1.995 + .1 * z / 2.1, -.20, z), (-1.995 + .1 * z / 2.1, .20, z), .010, 5, .5, 1))
    P += cubo((.55, .18, ALT + .02), 30)
    for x, y, q, a in ((1.30, .22, 0, 8), (1.33, .21, 1, -14), (1.02, .24, 0, 92)):
        P.append(caja_g((.24, .115, .09), (x, y, ALT + .067 + q * .091), ladrillo(q), (0, 0, a), .002, 1, .9))
    P.append(pon(geo.extrude('regle', [(0, 0), (1.9, 0), (1.9, .018), (0, .018)], .08, galva(), 'XY', 0, bevel=.002), .6, False, (-.95, -.33, ALT + .022), (0, 0, 2)))
    return P, choque([((4.0, 1.06, .07), (0, 0, ALT)), ((3.95, .05, 1.0), (0, .55, ALT + .48)), ((3.95, .05, .18), (0, -.52, ALT + .10))]
                     + [((.07, .07, 2.4), (x, y, 1.2)) for x in X for y in (-Y, Y)] + [((.05, 1.0, .06), (x, 0, .42)) for x in X] + [((3.9, .05, .06), (0, .55, .42))])


# ------------------------------------------------------------------------------------------------------------------ caseta
@objeto('mp_caseta_obra', 'metal', lod=((18, .5), (48, .2)), notas="Caseta de obra de panel nervado, 4,0 × 2,4 × 2,6, con puerta, ventana enrejada, aire acondicionado y peldaño. Frente a +Z.", vistas=[(235, 12, 42, 1.06), (50, 16, 42, 1.06), (268, 3, 60, .62)])
def caseta():
    P, L, A, Z0, H = [], 3.96, 2.26, .17, 2.52
    az, bl = azul(), blanca()
    # bastidor: dos zunchos y cuatro pilares
    for z, h in ((Z0, .14), (H - .12, .16)):
        for s in (-1, 1):
            P.append(caja_g((L, .09, h), (0, s * (A / 2 - .045), z + h / 2), az, (0, 0, 0), .008, 1, .5))
            P.append(caja_g((A - .18, .09, h), (s * (L / 2 - .045), 0, z + h / 2), az, (0, 0, 90), .008, 1, .5))
    pil = pon(geo.box('pilar', (.128, .128, H - Z0 + .048), (0, 0, 0), az, bevel=.012, seg=2), .6)
    P += serie(pil, [(sx * (L / 2 - .06), sy * (A / 2 - .06), (H + Z0) / 2 + .02) for sx in (-1, 1) for sy in (-1, 1)])
    # panel nervado de 92 cm: se repite; los del frente dejan hueco a puerta y ventana
    z0, z1 = Z0 + .14, H - .12
    def nervado(w, a0, a1, mat):  # noqa: E306
        pf, x = [(-w / 2, 0)], -w / 2
        k = max(1, int(w / .23 + .5))
        for i in range(k):
            c = -w / 2 + w * (i + .5) / k
            pf += [(c - .045, 0), (c - .030, -.016), (c + .030, -.016), (c + .045, 0)]
        pf.append((w / 2, 0))
        return geo.loft('panel', [[(x_, y, z) for x_, y in pf] for z in (a0, a1)], mat, closed=False, smooth_angle=20)
    pa = pon(nervado(.93, z0, z1, bl), .85)
    F, D = -A / 2 + .03, A / 2 - .03
    P += serie(pa, [(-1.395 + .93 * k, D, 0) for k in range(4)], [(0, 0, 180)] * 4)                         # trasera
    lat = pon(nervado(1.02, z0, z1, bl), .85)
    P += serie(lat, [(-(L / 2 - .03), y, 0) for y in (-.51, .51)], [(0, 0, -90)] * 2)
    for w, sitio, g in ((1.02, (L / 2 - .03, -.51, 0), 90), (1.02, (L / 2 - .03, .51, 0), 90), (.93, (0, F, 0), 0)):   # los que tienen algo delante llevan sus propios texeles: la sombra del aparato no se repite
        o = pon(nervado(w, z0, z1, bl), .85)
        core.place(o, sitio, (0, 0, g))
        P.append(o)
    PX, VX, VZ0, VZ1 = -1.16, 1.16, 1.12, 2.02
    for x0, x1, a, e in ((-1.86, PX - .44, z0, z1), (PX + .44, -.465, z0, z1), (PX - .44, PX + .44, 2.22, z1), (.465, VX - .56, z0, z1), (VX + .56, 1.86, z0, z1), (VX - .56, VX + .56, z0, VZ0), (VX - .56, VX + .56, VZ1, z1)):
        o = pon(nervado(x1 - x0, a, e, bl), .85)
        core.place(o, ((x0 + x1) / 2, F, 0))
        P.append(o)
    # puerta
    rot = rotulo('oficina', 640, 260, [dict(rect=(0, 0, 640, 260), color=hx('#e9e5da'), radius=12), dict(rect=(14, 14, 626, 246), color=hx('#a33226'), radius=8), dict(rect=(22, 22, 618, 238), color=hx('#e9e5da'), radius=6),
                                       dict(text="OFICINA D'OBRA", font='gothic_demi', size=74, x=320, y=138, color=hx('#a33226')), dict(text='accés només personal autoritzat', font='gothic_book', size=34, x=320, y=70, color=hx('#333230'))], hx('#e9e5da'), (PX - .30, PX + .30, 1.62, 1.865))
    P += [caja_g((.80, .035, 1.96), (PX, F + .012, z0 - .07 + 1.0), az, r=.006, peso=.9), caja_g((.60, .006, .245), (PX, F - .0085, 1.7425), rot, r=.001, peso=1.6)]
    for x, w in ((PX - .42, .05), (PX + .42, .05)):
        P.append(caja_g((w, .07, 1.968), (x, F, 1.225), az, r=.004, peso=.5))
    P.append(caja_g((.89, .07, .05), (PX, F, 2.235), az, r=.004, peso=.5))
    P += [pon(geo.tube('manilla', [(PX + .33, F - .005, 1.22), (PX + .33, F - .05, 1.22), (PX + .22, F - .05, 1.22)], .009, 7, galva(), caps=True), .8, 1), caja_g((.045, .012, .16), (PX + .33, F - .010, 1.20), galva(), r=.003, peso=.8, fino=1),
          caja_g((.05, .03, .05), (PX + .33, F - .02, .98), galva(), r=.005, peso=.8, fino=1)]
    # ventana con reja
    P += [caja_g((1.10, .012, .88), (VX, F + .020, (VZ0 + VZ1) / 2), luna(), r=.001, peso=.5)]
    for a, b_, w, h in ((VX, VZ0 + .02, 1.14, .05), (VX, VZ1 - .02, 1.14, .05), (VX - .55, (VZ0 + VZ1) / 2, .05, .90), (VX + .55, (VZ0 + VZ1) / 2, .05, .90), (VX, (VZ0 + VZ1) / 2, .045, .84)):
        P.append(caja_g((w, .068 if w > 1 else .06, h), (a, F, b_), bl, r=.004, peso=.6))
    ba = tubo(galva(), (0, 0, VZ0 - .04), (0, 0, VZ1 + .04), .0075, 6, .6)
    P += serie(ba, [(VX - .50 + .125 * k, F - .055, 0) for k in range(9)])
    for z in (VZ0 + .04, VZ1 - .04):
        P.append(caja_g((1.12, .006, .03), (VX, F - .055, z), galva(), r=.001, peso=.6))
    # techo: chapa con pestaña, a dos pendientes muy bajas
    P.append(pon(cierra(geo.loft('techo', [[(x, -A / 2 - .03, H + .035), (x, -A / 2 - .03, H + .065), (x, 0, H + .085), (x, A / 2 + .03, H + .065), (x, A / 2 + .03, H + .035)] for x in (-L / 2 - .02, L / 2 + .02)], bl, closed=True, cap_start=True, cap_end=True, smooth_angle=20)), .25))
    for s in (-1, 1):                                                            # goterón del techo
        P.append(caja_g((L + .056, .012, .045), (0, s * (A / 2 + .034), H + .046), bl, r=.003, peso=.8))
        P.append(caja_g((A + .080, .012, .045), (s * (L / 2 + .024), 0, H + .046), bl, (0, 0, 90), r=.003, peso=.8))
    for sx in (-1, 1):                                                           # cáncamos de izado
        for sy in (-1, 1):
            P.append(pon(geo.extrude('cancamo', [(-.04, 0), (.04, 0), (.025, .05), (-.025, .05)], .012, az, 'XZ', center_depth=True, bevel=0), .5, 1, (sx * (L / 2 - .08), sy * (A / 2 - .08), H + .045)))
    # aire acondicionado en el costado, con su tubo
    P += [caja_g((.30, .74, .52), (L / 2 + .11 - .02, .35, 1.75), bl, r=.014, seg=2, peso=.9)]
    P.append(pon(geo.lathe('rejilla', [(0, .0), (.045, .004), (.05, .008), (.19, .006), (.21, .012), (.215, 0)], 20, negra(), smooth_angle=30), .8, False, (L / 2 + .245, .28, 1.75), (0, 90, 0)))
    for y in (.08, .62):
        P.append(caja_g((.30, .035, .035), (L / 2 + .11, y, 1.47), galva(), r=.003, peso=.5))
    P.append(pon(geo.tube('tubo_ac', [(L / 2 + .02, .66, 1.58), (L / 2 + .03, .80, 1.55), (L / 2 + .02, .82, 1.2), (L / 2 + .02, .82, .45)], .014, 6, goma(), caps=True), .5, 1))
    # tacos, peldaño y cuadro
    ta = pon(geo.box('taco', (.34, .24, .19), (0, 0, .085), bloque(), bevel=.008, seg=1), .7)
    P += serie(ta, [(x, y, 0) for x in (-1.7, 0, 1.7) for y in (-.92, .92)])
    P += [caja_g((.86, .30, .035), (PX, F - .16, .255), tablon(), r=.004, peso=.9), caja_g((.10, .26, .235), (PX - .32, F - .16, .1175), bloque(), r=.004, peso=.6), caja_g((.10, .26, .235), (PX + .32, F - .16, .1175), bloque(), r=.004, peso=.6)]
    P.append(caja_g((.26, .14, .34), (.20, F - .05, 1.42), chapa('cuadro', hx('#8d9496')), r=.012, seg=2, peso=.9))
    P.append(pon(geo.tube('cable', [(.20, F - .05, 1.26), (.20, F - .035, .6), (.26, F - .05, .12), (.55, F - .10, .02), (1.3, F - .06, .018), (1.96, F - .02, .018)], .011, 6, goma(), caps=True), .5, 1))
    return P, choque([((L, A, 2.43), (0, 0, 1.385)), ((.84, .30, .27), (PX, F - .16, .135)), ((.32, .74, .52), (L / 2 + .10, .35, 1.75)), ((3.7, 2.1, .17), (0, 0, .085))])


# ------------------------------------------------------------------------------------------------------------------ camión hormigonera
def rueda(r=.46, w=.25):
    """Rueda de camión: neumático con dibujo, llanta honda y tuercas. Eje en Y, cara buena hacia −y."""
    g, P = goma(), []
    pf = [(.235, -w / 2 + .01), (.30, -w / 2), (r - .05, -w / 2 - .004), (r - .012, -w / 2 + .025), (r, -w / 2 + .05), (r, w / 2 - .05), (r - .012, w / 2 - .025), (r - .05, w / 2), (.235, w / 2)]
    P.append(pon(geo.lathe('neumatico', pf, 26, g, smooth_angle=35), .8, False, (0, 0, 0), (90, 0, 0)))
    P.append(pon(geo.lathe('llanta', [(0, .035), (.07, .035), (.085, .012), (.13, .005), (.15, -.045), (.205, -.055), (.222, .05), (.238, .062), (.240, .045)], 18, crema(), smooth_angle=35), .9, False, (0, -w / 2 + .055, 0), (90, 0, 0)))
    t = tornillo(.014, .024, (0, 0, 0), mat=galva())
    for k in range(8):
        a = math.tau * k / 8
        P.append(copia(t, (.108 * math.cos(a), -w / 2 + .050, .108 * math.sin(a)), (90, 0, 0)))
    ta = pon(geo.box('taco', (.030, .085, .012), (0, 0, 0), g, bevel=.002, seg=1), .4, 1)
    for k in range(32):
        a = math.tau * k / 32
        o = copia(ta, (0, (.052 if k % 2 else -.052), r - .002))
        o.data.transform(Matrix.Rotation(a, 4, 'Y'))
        P.append(o)
    return P


@objeto('mp_hormigonera_camion', 'metal', lod=((18, .45), (48, .15)), notas='Camión hormigonera de dos ejes, dibujo propio: 5,5 × 2,3 × 2,8. La cabina mira a −X; la canal de descarga, a +X.', peso=.45, vistas=[(215, 10, 45, 1.04), (40, 16, 45, 1.04), (268, 5, 60, 1.0)])
def hormigonera():
    P, ne, cr, na = [], negra(), crema(), naranja()
    R, XD, XT = .46, -1.78, 1.45                                               # radio y ejes
    # chasis
    for y in (-.40, .40):
        P.append(caja_g((4.75, .075, .22), (.20, y, .80), ne, r=.006, peso=.4))
    for x in (-2.1, -.9, .3, 1.45, 2.4):
        P.append(caja_g((.09, .74, .14), (x, 0, .80), ne, r=.005, peso=.35))
    for x in (XD, XT):
        P.append(tubo(ne, (x, -.80, R), (x, .80, R), .065, 10, .4))
    w1 = rueda(R, .26)
    for x, y, g in [(XD, -.96, 0), (XD, .96, 180), (XT, -.99, 0), (XT, .99, 180)]:
        P += [copia(o, (x, y, R), (0, 0, g)) for o in w1]
    for y, g in ((-.70, 0), (.70, 180)):                                        # gemelas de dentro
        P.append(copia(w1[0], (XT, y, R), (0, 0, g)))
    core.delete(w1)
    # cabina: perfil lateral (x, z) extruido, con el parabrisas tumbado
    x0 = -2.74
    pf = [(x0 + .02, .62), (x0, .70), (x0 + .005, 1.30), (x0 + .06, 1.42), (x0 + .30, 2.20), (x0 + .40, 2.29), (x0 + 1.50, 2.31), (x0 + 1.58, 2.24), (x0 + 1.60, .74), (x0 + 1.50, .70), (x0 + 1.46, .98), (x0 + 1.30, 1.10), (x0 + .62, 1.10), (x0 + .46, .98), (x0 + .42, .62)]
    cab = geo.extrude('cabina', pf, 2.12, cr, 'XZ', center_depth=True, bevel=.055, seg=3)
    P.append(pon(cab, .8))
    # lunas: parabrisas, puertas y trasera, a 3 mm de la chapa
    a_ = math.atan2(.24, .78)
    cx, cz = x0 + .18 - .006, 1.81
    P.append(caja_g((.006, 1.86, .74), (cx, 0, cz), luna(), (0, math.degrees(a_), 0), .002, 1, .6))
    P.append(caja_g((.010, 1.96, .84), (cx + .004, 0, cz), goma(), (0, math.degrees(a_), 0), .002, 1, .3))
    for s in (-1, 1):
        y = s * 1.063
        P.append(pon(geo.extrude('luna', [(x0 + .24, 1.46), (x0 + .44, 2.14), (x0 + 1.18, 2.16), (x0 + 1.18, 1.46)], .006, luna(), 'XZ', offset=(y + .003), bevel=0), .6))
        P.append(pon(geo.extrude('junta', [(x0 + .19, 1.43), (x0 + .41, 2.18), (x0 + 1.22, 2.20), (x0 + 1.22, 1.43)], .004, goma(), 'XZ', offset=(y + .002), bevel=0), .3))
        for p, q in (((x0 + .14, 1.40), (x0 + .14, 1.05)), ((x0 + 1.26, 2.20), (x0 + 1.26, 1.12))):            # juntas de la puerta
            P.append(caja_g((.010, .004, abs(p[1] - q[1])), (p[0], y, (p[1] + q[1]) / 2), ne, r=.0008, peso=.3, fino=1))
        P.append(caja_g((.15, .03, .035), (x0 + 1.10, s * 1.078, 1.34), ne, r=.008, peso=.6, fino=1))
        P.append(caja_g((.42, .22, .05), (x0 + .98, s * .97, .60), ne, r=.008, peso=.5))                       # estribo
        P.append(pon(geo.tube('brazo', [(x0 + .16, s * 1.05, 2.02), (x0 + .02, s * 1.10, 2.00), (x0 - .0, s * 1.11, 1.70)], .012, 6, ne, caps=True), .5, 1))
        P.append(caja_g((.07, .15, .36), (x0 + .03, s * 1.085, 1.72), ne, r=.018, seg=2, peso=.6))                # espejo
        ar = [(XD + .60 * math.cos(t), R + .62 * math.sin(t)) for t in np.linspace(.18, math.pi - .18, 9)]      # guardabarros
        P.append(pon(geo.extrude('guarda', ar + [(x, z + .025) for x, z in ar[::-1]], .30, ne, 'XZ', offset=(s * 1.0 + .15), bevel=0), .4))
        P.append(caja_g((.05, .22, .15), (x0 + .002, s * .78, .92), faro(), r=.016, seg=2, peso=1.0))
        P.append(caja_g((.045, .07, .15), (x0 + .004, s * .96, .92), chapa('ambar', hx('#c9781f')), r=.012, peso=.8, fino=1))
        ab = [(XT + .60 * math.cos(t), R + .60 * math.sin(t)) for t in np.linspace(.10, math.pi - .10, 9)]
        P.append(pon(geo.extrude('guarda2', ab + [(x, z + .025) for x, z in ab[::-1]], .52, ne, 'XZ', offset=(s * .86 + .26), bevel=0), .4))
        P.append(caja_g((.03, .30, .10), (2.62, s * .82, .78), piloto(), r=.008, peso=.8))
    P.append(caja_g((.10, 2.10, .26), (x0 + .02, 0, .66), ne, r=.022, seg=2, peso=.6))                            # parachoques
    for k in range(4):
        P.append(caja_g((.02, 1.20, .035), (x0 + .002, 0, 1.00 + .075 * k), ne, r=.006, peso=.6))
    P.append(caja_g((.24, 1.9, .10), (x0 + .44, 0, 2.33), cr, r=.03, seg=2, peso=.5))                             # visera
    for y in (-.5, .1):
        P.append(pon(geo.tube('limpia', [(x0 + .045, y, 1.43), (x0 + .16, y + .30, 1.66)], .008, 5, ne, caps=True), .4, 1))
    # depósito de agua y de gasóleo, escalerilla
    P.append(pon(geo.cylinder('agua', .24, 1.25, 18, (0, 0, 0), cr, bevel=.02), .6, False, (-.82, 0, 1.12), (90, 0, 0)))
    P.append(caja_g((.62, .40, .40), (-.45, -.72, .72), galva(), r=.05, seg=2, peso=.6))
    P.append(caja_g((.55, .36, .34), (-.45, .74, .72), ne, r=.03, seg=2, peso=.5))
    # bombo: doble cono inclinado 12°, con dos hélices marcadas y franjas
    pfb = [(.0, 0), (.34, .0), (.46, .05), (.98, .62), (1.06, .92), (1.06, 1.42), (.98, 1.72), (.60, 2.52), (.50, 2.78), (.52, 2.84), (.46, 2.84), (.42, 2.70), (.0, 2.60)]

    def franjas(nb, st):
        x, y, z = nb.sep(nb.P())
        xl, zl = nb.sub(x, DX - .55), nb.sub(z, 1.50)
        an = rad(12)
        e = nb.add(nb.mul(xl, math.cos(an)), nb.mul(zl, math.sin(an)))
        c = nb.sub(nb.mul(zl, math.cos(an)), nb.mul(xl, math.sin(an)))
        th = nb.math('ARCTAN2', c, y)
        f = nb.math('FRACT', nb.add(nb.mul(th, 2 / math.tau), nb.mul(e, .95)))
        m = nb.mul(nb.mr(f, .28, .285), nb.mr(f, .545, .54))
        st.col = nb.mixc(m, st.col, hx('#c96a2c'))
    bm_ = mats.smart('bombo', hx('#e2dccb'), .5, 0, var=.05, bevel=0, bump_dist=.003, layers=[franjas, mats.scratches(color=(.5, .48, .44), amount=.3, rough=.6, metal=0, scale=2), mats.chips(color=(.55, .52, .47), amount=.25, metal=0, rough=.95, scale=9, dh=.5),
                                                                                        mats.rust(amount=.10, edge_boost=.3), mats.streaks(color=(.45, .42, .37), amount=.5, rough=.9), mats.dust(color=POLVO, amount=.45)])
    bo = geo.lathe('bombo', [(r_, z) for r_, z in pfb], 32, bm_, smooth_angle=40)
    pon(bo, .8)
    bo.data.transform(Matrix.Translation((-.55, 0, 1.50)) @ Matrix.Rotation(rad(90 - 12), 4, 'Y'))
    P.append(bo)
    # nervio espiral soldado
    an = rad(12)
    ex, ez = Vector((math.cos(an), 0, math.sin(an))), Vector((-math.sin(an), 0, math.cos(an)))
    ps = []
    for k in range(41):
        q = k / 40
        h = .25 + 2.25 * q
        rr = float(np.interp(h, [p[1] for p in pfb[2:9]], [p[0] for p in pfb[2:9]])) + .004
        t = math.tau * 1.6 * q
        ps.append(tuple(Vector((-.55, 0, 1.50)) + ex * h + (Vector((0, 1, 0)) * math.cos(t) + ez * math.sin(t)) * rr))
    P.append(pon(geo.tube('helice', ps, .014, 5, bm_, caps=True), .5, 1))
    # apoyos del bombo
    P += [caja_g((.16, .90, .62), (-.60, 0, 1.18), ne, r=.01, peso=.5), caja_g((.12, 1.00, .10), (1.62, 0, 1.26), ne, r=.01, peso=.5)]
    for y in (-.42, .42):
        P.append(tubo(ne, (1.62, y, .90), (1.62, y, 1.28), .045, 8, .5))
        P.append(tubo(ne, (1.30, y * 1.1, .90), (1.95, y * .8, 1.95), .035, 8, .5))
        P.append(pon(geo.cylinder('rodillo', .11, .10, 12, (0, 0, 0), galva(), bevel=.008), .5, False, (1.50, y * .95, 1.36), (0, 78, 0)))
    # tolva y canal
    P.append(pon(cierra(geo.loft('tolva', [[(2.02, -.20, 2.30), (2.02, .20, 2.30), (2.40, .17, 2.22), (2.40, -.17, 2.22)], [(1.86, -.40, 2.72), (1.86, .40, 2.72), (2.62, .36, 2.66), (2.62, -.36, 2.66)], [(1.88, -.38, 2.72), (1.88, .38, 2.72), (2.60, .34, 2.66), (2.60, -.34, 2.66)], [(2.05, -.17, 2.30), (2.05, .17, 2.30), (2.38, .15, 2.22), (2.38, -.15, 2.22)]], na, smooth_angle=20)), .8))
    P.append(pon(cierra(geo.loft('boca', [[(2.02, -.30, 2.02), (2.02, .30, 2.02), (2.46, .24, 1.92), (2.46, -.24, 1.92)], [(2.20, -.17, 1.46), (2.20, .17, 1.46), (2.52, .17, 1.40), (2.52, -.17, 1.40)]], na, smooth_angle=20)), .6))
    can = [(2.30, 1.40), (2.72, .98)]
    se = [(-.19, .13), (-.16, .02), (-.08, -.035), (.08, -.035), (.16, .02), (.19, .13)]
    n_ = Vector((.707, 0, .707))
    an_ = [[tuple(Vector((x, 0, z)) + Vector((0, y, 0)) + n_ * d * s_) for y, d in se] + [tuple(Vector((x, 0, z)) + Vector((0, y * .93, 0)) + n_ * (d + .012) * s_) for y, d in se[::-1]] for (x, z), s_ in zip(can, (1, 1))]
    P.append(pon(cierra(geo.loft('canal', an_, galva(), cap_start=True, cap_end=True, smooth_angle=35)), .9))
    P += [tubo(ne, (2.50, 0, 1.12), (2.42, 0, .84), .03, 7, .5), caja_g((.08, 2.0, .12), (2.58, 0, .58), ne, r=.01, peso=.5)]
    for y in (-.62, -.98):
        P.append(tubo(ne, (2.30, y, .84), (2.02, y * .86, 2.45), .016, 6, .5))
    for k in range(6):
        z = 1.0 + .26 * k
        x = 2.30 - .28 * (z - .84) / 1.61
        f_ = 1 - .14 * (z - .84) / 1.61
        P.append(tubo(ne, (x, -.62 * f_, z), (x, -.98 * f_, z), .011, 5, .5, 1))
    return P, choque([((1.62, 2.12, 1.70), (x0 + .80, 0, 1.46)), ((5.3, 2.1, .60), (-.02, 0, .70)), ((1.1, 1.6, 1.3), (-.35, 0, 1.55)), ((1.5, 2.0, 1.85), (.75, 0, 1.82)), ((.9, 1.3, 1.4), (1.95, 0, 1.95)),
                      ((.9, 2.2, .50), (XT, 0, .30)), ((.9, 2.2, .50), (XD, 0, .30)), ((.5, .4, .5), (2.52, 0, 1.15))])


# ------------------------------------------------------------------------------------------------------------------ valla
@objeto('mp_valla_obra', 'metal', lod=((16, .5), (42, .25)), notas='Valla trasladable de obra con malla electrosoldada, red verde atada por dentro y pies de hormigón: 3,5 × 2,0. Empalma cada 3,5 m. La red tapa la vista hasta 1,9 m.', peso=.6, vistas=[(235, 10, 42, 1.06), (50, 14, 42, 1.06)])
def valla():
    g, P, L, H = galva(), [], 3.46, 1.98
    for x in (-L / 2, L / 2):
        P.append(tubo(g, (x, 0, .06), (x, 0, H), .021, 8, .8))
    for z in (.20, H - .02, 1.10):
        P.append(tubo(g, (-L / 2, 0, z), (L / 2, 0, z), .019 if z != 1.10 else .006, 7, .7))
    v = tubo(g, (0, -.006, .20), (0, -.006, H - .02), .0032, 4, .5, 1)
    P += serie(v, [(-L / 2 + .105 * k + .1, 0, 0) for k in range(32)])
    h = tubo(g, (-L / 2, -.011, 0), (L / 2, -.011, 0), .0032, 4, .5, 1)
    P += serie(h, [(0, 0, .20 + .21 * k + .15) for k in range(8)])
    # la red: una lámina con bolsas entre atadura y atadura
    nx, nz = 22, 8
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    V = []
    for j in range(nz + 1):
        for i in range(nx + 1):
            u, w = i / nx, j / nz
            b_ = math.sin(math.pi * ((u * 4) % 1)) * .6 + .4
            borde = (.030 * math.sin(math.pi * ((u * 4) % 1))) if j == nz else 0
            V.append(bm.verts.new(((u - .5) * (L - .05), .022 + .035 * b_ * math.sin(math.pi * w) + .010 * math.sin(u * 23 + w * 7), .16 + w * 1.74 - borde)))
    for j in range(nz):
        for i in range(nx):
            f = bm.faces.new([V[j * (nx + 1) + i], V[j * (nx + 1) + i + 1], V[(j + 1) * (nx + 1) + i + 1], V[(j + 1) * (nx + 1) + i]])
            for lo, (a, c) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lo[uvl].uv = (a / nx * L, c / nz * 1.74)
    o = core.obj_from_bmesh('red', bm, verde_red(), smooth=True)
    o['uv_mode'] = 'own'
    pon(o, .9)
    P.append(o)
    q = core.duplicate(o)
    q.data.flip_normals()
    q.data.transform(Matrix.Translation((0, .004, 0)))
    P.append(q)
    for k in range(5):
        x = (k / 4 - .5) * (L - .08)
        for z in (.24, 1.08, 1.90):
            P.append(pon(geo.tube('brida', [(x, -.026, z), (x + .006, .0, z + .024), (x, .030, z), (x - .006, 0, z - .024), (x, -.026, z)], .0025, 4, goma(), caps=False), .3, 1))
    pie = pon(geo.extrude('pie', [(-.11, -.33), (.11, -.33), (.14, -.24), (.14, .24), (.11, .33), (-.11, .33), (-.14, .24), (-.14, -.24)], .12, hormigon(), 'XY', 0, bevel=.012, seg=2), .9)
    P += serie(pie, [(-L / 2 + .0, 0, 0), (L / 2 - .0, 0, 0)])
    return P, choque([((3.5, .06, 1.96), (0, .01, .99)), ((.28, .66, .12), (-L / 2, 0, .06)), ((.28, .66, .12), (L / 2, 0, .06))])


# ------------------------------------------------------------------------------------------------------------------ salida
def vistas(objs):
    """Una imagen por objeto con sus materiales sin hornear, al sol de las 10:45."""
    sal = TALLER + '/vistas'
    os.makedirs(sal, exist_ok=True)
    render.world(strength=.55, sun_az=250)
    render.sun(250, 34, 4.6, (1.0, .93, .82), .5).name = 'sol'
    m = mats.smart('suelo_vista', (.36, .32, .26), .95, 0, var=.10, micro=1.0, micro_scale=55, bevel=0, bump_dist=.006)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
    suelo = core.obj_from_bmesh('suelo_vista', bm, m)
    res = (800, 560)
    render.setup_render(res, 14, .1)
    for nom, (ob, v) in objs.items():
        suelo.location.x = ob.location.x
        for o in bpy.context.scene.objects:
            if o.type == 'MESH':
                o.hide_render = o is not suelo and o is not ob
        mn, mx = core.world_bounds([ob])
        for i, (az, el, lente, k) in enumerate(v):
            c = render.camera(mn, mx, az=az, elev=el, lens=lente, margin=k, res=res)
            render.render_to(f'{sal}/{nom}{"_" + str(i) if i else ""}.png')
            bpy.data.objects.remove(c)


def hornea(piezas):
    ob = M.atlas(piezas, LAM + '_horno')
    png = {k: f'{OBRA}/{LAM}/{LAM}_{k}.png' for k in ('basecolor', 'normal', 'orm')}
    if not ('--sin-horno' in ARGS and all(map(os.path.exists, png.values()))):
        h = core.duplicate(ob, LAM + '_solo_horno')
        rap = '--rapido' in ARGS
        bake.bake(h, LAM, LADO, ao_dist=.35, samples_ao=24 if rap else 64, samples_emit=8 if rap else 16, samples_nrm=8 if rap else 16, ao_in_base=.25, out_dir=f'{OBRA}/{LAM}')
        core.delete(h)
    os.makedirs(SALIDA, exist_ok=True)
    subprocess.run(['python3', '-P', '-c', 'import sys, os; from PIL import Image\nfor a, b, q in zip(*[iter(sys.argv[1:])] * 3):\n im = Image.open(a).convert("RGB"); im.save(b + ".tmp~", "WEBP", quality=int(q), method=6); os.replace(b + ".tmp~", b); '
                    'print("[obra]", os.path.basename(b), im.size, os.path.getsize(b) // 1024, "KB", flush=True)']
                   + [v for k, n, q in (('basecolor', 'color', 92), ('normal', 'normal', 91), ('orm', 'orm', 86)) for v in (png[k], f'{SALIDA}/{LAM}_{n}.webp', str(q))], check=True)
    return ob


def reparte(ob, cols):
    mat = bpy.data.materials.new(LAM)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index', [0] * len(ob.data.polygons))
    fichas = {}
    for i, (nom, d) in enumerate(OBJETOS.items()):
        raiz = bpy.data.objects.new(nom, None)
        core.link(raiz)
        (d1, k1), (d2, k2) = d['lod']
        hijos = [M.parte(ob, i, f'{nom}_LOD0', (0, 1, 2))]
        for n, k in ((1, k1), (2, k2)):
            o = M.parte(ob, i, f'{nom}_LOD{n}', (0,))
            quiere = k * d['tris0']
            if quiere < core.tri_count(o):
                core.decimate(o, quiere / core.tri_count(o))
            hijos.append(o)
        for o in hijos:
            M.limpia_materiales(o)
            o.modifiers.new('tri', 'TRIANGULATE')                      # con caras de más de cuatro lados no salen las tangentes
            core.select_only([o], o)
            bpy.ops.object.modifier_apply(modifier='tri')
        for k, v in dict(prop=nom, surface=d['surface'], category=d['category'], pivot='origin', lod_dist=d1, lod2_dist=d2, texture_size=LADO).items():
            raiz[k] = v
        col = cols[nom]
        col.name, col.data.name = 'COL', nom + '_COL'
        col['collider'] = True
        hijos.append(col)
        for o in hijos:
            o.parent = raiz
            o['surface'] = d['surface']
        core.select_only([raiz] + hijos, raiz)
        tmp, ruta = f'{OBRA}/{nom}.glb', f'{SALIDA}/{nom}.glb'
        bpy.ops.export_scene.gltf(filepath=tmp, use_selection=True, export_extras=True, export_yup=True, export_apply=False, export_image_format='NONE', export_tangents=True,
                                  export_materials='EXPORT', export_cameras=False, export_lights=False, export_animations=False, export_morph=False, export_skins=False)
        M.ATLAS = LAM
        M.parchea(tmp, [1.0, .9, .75])
        with open(tmp, 'rb') as f, open(ruta + '.tmp~', 'wb') as g:
            g.write(f.read())
        os.replace(ruta + '.tmp~', ruta)
        os.remove(tmp)
        mn, mx = core.world_bounds([hijos[0]])
        t = [core.tri_count(o) for o in hijos[:3]]
        fichas[nom] = dict(id=nom, file=nom + '.glb', node=nom, size=[round(mx.x - mn.x, 3), round(mx.z - mn.z, 3), round(mx.y - mn.y, 3)], tris=t[0], sizeKB=round(os.path.getsize(ruta) / 1024),
                           surface=d['surface'], category=d['category'], collider='mesh', colliderNode='COL', lod1=f'{nom}_LOD1', lod1Tris=t[1], lod2Tris=t[2],
                           materials=[LAM], pivot='origin', notes=d['notas'])
        print(f'[obra] {nom}.glb {t} {fichas[nom]["sizeKB"]} KB {fichas[nom]["size"]}', flush=True)
        for o in hijos:
            o.name = f'{nom}_{o.name}' if o.name == 'COL' else o.name
        core.delete(hijos + [raiz])
    ruta = f'{SALIDA}/props_manifest.mas.E.json'
    todo = {}
    if os.path.exists(ruta):
        with open(ruta) as f:
            todo = json.load(f)['props']
    todo.update(fichas)
    with open(ruta + '.tmp~', 'w') as f:
        json.dump(dict(props=dict(sorted(todo.items()))), f, indent=1, ensure_ascii=False)
    os.replace(ruta + '.tmp~', ruta)


def main():
    global DX
    os.makedirs(OBRA, exist_ok=True)
    core.reset()
    M._M.clear()
    mats._img_cache.clear()
    core.WORK, M.LADO = OBRA, LADO
    solo = ARGS[ARGS.index('--solo') + 1].split(',') if '--solo' in ARGS else None
    ver = '--vistas' in ARGS
    piezas, cols, sueltas = [], {}, {}
    for i, (nom, d) in enumerate(OBJETOS.items()):
        if ver and solo and nom not in solo:
            continue
        DX = M.PASO * i
        antes = set(bpy.context.scene.objects)
        P, col = d['fn']()
        vivos = set(P) | {col}
        core.delete([o for o in bpy.context.scene.objects if o not in antes and o not in vivos])
        for p in P:
            p['peso'] = p.get('peso', 1.0) * d['extra'].get('peso', 1.0)
            M.numera(p, i, p.get('fino', 0))
            core.translate_mesh(p, (DX, 0, 0))
        mn, mx = core.world_bounds(P)
        d['tris0'] = sum(core.tri_count(p) for p in P)
        for p in P:                                                   # piezas cerradas vueltas del revés: se ven negras en el juego
            bm = bmesh.new()
            bm.from_mesh(p.data)
            if not any(e.is_boundary for e in bm.edges) and bm.calc_volume(signed=True) < -1e-7:
                print('[obra] del revés:', nom, p.name, flush=True)
            bm.free()
        print(f'[obra] {nom}: {d["tris0"]} triángulos, {mx.x - mn.x:.2f} × {mx.y - mn.y:.2f} × {mx.z:.2f} m (base {mn.z:.3f})', flush=True)
        col.hide_render = True
        cols[nom] = col
        if ver:
            sueltas[nom] = (core.join(P, nom), d['extra'].get('vistas') or [(235, 14, 45, 1.06)])
        piezas += P
    if '--nada' in ARGS:
        return
    if ver:
        return vistas(sueltas)
    reparte(hornea(piezas), cols)


if __name__ == '__main__':
    main()
