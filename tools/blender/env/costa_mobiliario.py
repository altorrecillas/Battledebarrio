"""Mobiliario urbano de los mapas de la costa: farolas, bancos, papelera, bolardo, contenedor, terraza, gaviones, guirnalda y señal.

    bash gpu.sh blender -t 3 -P tools/blender/env/costa_mobiliario.py -- [--rapido] [--sin-horno] [--vistas]

Todos comparten UN atlas de 2048² fuera de los .glb (mp_mobiliario_{color,normal,orm}.webp): se modelan juntos en una sola escena, se hornean de
una vez y luego se reparten. Así cada mueble son 3-60 KB y el atlas se baja una vez. Un solo material (mp_mobiliario) y, en lo que brilla,
otro (mp_mobiliario_luz).

· Con ENV_CPU=1 hornea con el procesador (3 hilos, unos minutos) y no hace falta turno de gráfica.
· --rapido: atlas de 1024² y pocas muestras. --sin-horno: aprovecha las imágenes ya horneadas (solo si no ha cambiado el orden de las piezas).
· Ejes: aquí z es arriba y el frente mira a −y; en el juego, el frente mira a +z y el origen queda a ras de suelo.
· Cada pieza se crea con sus UV en metros. `copia` repite una pieza en otro sitio con los MISMOS texeles; `peso` reparte la densidad.
· Detalles: _LOD0; _LOD1 y _LOD2 sin tornillería ni alambres (`fino`) y con los triángulos que quedan reducidos.
"""
import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from lib import bake, core, export, geo, mats, text2d  # noqa: E402

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
RAPIDO, SIN_HORNO = '--rapido' in ARGS, '--sin-horno' in ARGS
TALLER = os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte')
SALIDA = os.environ.get('BDB_KIT', TALLER + '/borrador/assets/env/props')
OBRA = TALLER + '/esfera/mobiliario'
LADO = 1024 if RAPIDO else 2048
PASO = 14.0                                         # separación entre muebles mientras se hornean
rad = math.radians
os.makedirs(OBRA, exist_ok=True)
core.WORK = OBRA


def hx(s, k=1.0):
    """#rrggbb → lineal."""
    v = [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(k * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in v)


# ------------------------------------------------------------------------------------------------------------------ piezas y UV
def uv_lista(ob, angulo=72):
    """Deja los modificadores aplicados y la UV en metros: desde aquí la pieza se puede copiar y girar sin perderla."""
    if ob.get('uv_lista'):
        return ob
    core.apply_modifiers(ob)
    core.apply_transform(ob)
    me = ob.data
    if ob.get('uv_mode', 'smart') != 'own' or 'UVMap' not in me.uv_layers:
        bake.smart_project(ob, angulo)
    a3, auv = sum(p.area for p in me.polygons), bake._poly_uv_area(me, 'UVMap')
    if auv > 1e-12:
        bake._scale_uv(me, 'UVMap', math.sqrt(a3 / auv))
    d = me.uv_layers.new(name='dUV')
    v = np.empty(len(me.loops) * 2)
    me.uv_layers['UVMap'].data.foreach_get('uv', v)
    d.data.foreach_set('uv', v)
    for n in list(me.uv_layers):
        if n.name not in ('UVMap', 'dUV'):
            me.uv_layers.remove(n)
    ob['uv_lista'] = 1
    return ob


def uv_tabla(ob):
    """Tabla a lo largo de x: U = x en todas las caras (la veta corre a lo largo) y una tira por cara."""
    core.apply_modifiers(ob)
    me = ob.data
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    uv = me.uv_layers['UVMap'].data
    for p in me.polygons:
        n = p.normal
        k = max(((abs(n.z), 0 if n.z > 0 else 1), (abs(n.y), 2 if n.y > 0 else 3), (abs(n.x) - .2, 4 if n.x > 0 else 5)))[1]
        for i in p.loop_indices:
            x, y, z = me.vertices[me.loops[i].vertex_index].co
            uv[i].uv = ((x, y) if k == 0 else (x, y + .3) if k == 1 else (x, z + .6) if k == 2 else (x, z + .8) if k == 3 else (z + 2 + k * .2, y))
    ob['uv_mode'] = 'own'
    return ob


def encoge(ob, cual, k=.35):
    """Menos texeles para las caras que nadie ve (el culo de un banco): cual(normal, centro) → bool. Han de ser islas aparte."""
    uv_lista(ob)
    me = ob.data
    ca = [p for p in me.polygons if cual(p.normal, p.center)]
    uv = me.uv_layers['UVMap'].data
    li = [i for p in ca for i in p.loop_indices]
    if li:
        c = sum((uv[i].uv for i in li), Vector((0, 0))) / len(li)
        for i in li:
            uv[i].uv = c + (uv[i].uv - c) * k
    return ob


def comparte(ob, cual, eje=(0.0, 0.0)):
    """Las caras elegidas toman los texeles de las que quedan al darles media vuelta en torno al eje vertical (x, y): los dos frentes de un
    banco no se ven a la vez, y el atlas se gasta en densidad."""
    uv_lista(ob)
    me = ob.data
    gira = lambda p: (round(2 * eje[0] - p.x, 3), round(2 * eje[1] - p.y, 3), round(p.z, 3))                       # noqa: E731
    dic = {tuple(round(v, 3) for v in p.center): p for p in me.polygons}
    uv, n = me.uv_layers['UVMap'].data, 0
    for p in me.polygons:
        q = dic.get(gira(p.center)) if cual(p.normal, p.center) else None
        if q is None or q.loop_total != p.loop_total or cual(q.normal, q.center):
            continue
        sitio = {tuple(round(v, 3) for v in me.vertices[me.loops[i].vertex_index].co): i for i in q.loop_indices}
        for i in p.loop_indices:
            j = sitio.get(gira(me.vertices[me.loops[i].vertex_index].co))
            if j is not None:
                uv[i].uv = uv[j].uv
                n += 1
    return ob


_serie = [0]


def pon(ob, peso=1.0, fino=False, loc=None, rot=None, escala=None):
    """Pieza terminada. peso: densidad de texeles; fino: 1 = solo existe en el nivel 0; 2 = también en el 1, tal cual."""
    uv_lista(ob)
    _serie[0] += 1
    ob['clave'], ob['peso'], ob['fino'] = f'p{_serie[0]}', float(peso), int(fino)
    if loc or rot or escala:
        core.place(ob, loc or (0, 0, 0), rot or (0, 0, 0), escala)
    return ob


def copia(ob, loc=(0, 0, 0), rot=(0, 0, 0), escala=None):
    """La misma pieza en otro sitio, con los mismos texeles (se coloca sobre donde esté la original)."""
    o = core.duplicate(ob)
    core.place(o, loc, rot, escala)
    return o


def atlas(piezas, nombre, margen=.0013):
    grupos, areas = {}, {}
    for p in piezas:
        k = p['clave']
        if k not in grupos:
            grupos[k] = len(grupos)
        if p['peso'] != 1.0:
            bake._scale_uv(p.data, 'UVMap', p['peso'])
        g = grupos[k]
        areas.setdefault(k, (bake._poly_uv_area(p.data, 'UVMap'), p.name.split('.')[0]))
        bake._offset_uv(p.data, 'UVMap', (g % 64) * 300.0, (g // 64) * 300.0)
    ob = core.join(piezas, nombre)
    me = ob.data
    for lay in me.uv_layers:
        lay.active_render = lay.name == 'UVMap'
    me.uv_layers.active = me.uv_layers['UVMap']
    antes = bake._poly_uv_area(me, 'UVMap')
    print('[mobiliario] texeles por pieza (m² de atlas): ' + ' · '.join(f'{n} {a:.2f}' for a, n in sorted(areas.values(), reverse=True)[:26]) + f' · total {sum(a for a, _ in areas.values()):.1f}', flush=True)
    core.select_only(ob)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    mejor = None
    for forma, giro in (('CONCAVE', 'ANY'), ('CONCAVE', 'CARDINAL'), ('CONVEX', 'ANY'), ('AABB', 'CARDINAL')):
        bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM', rotate=True, rotate_method=giro, scale=True, merge_overlap=True,
                                margin_method='FRACTION', margin=margen, pin=False, shape_method=forma)
        bpy.ops.object.mode_set(mode='OBJECT')
        k = bake._poly_uv_area(me, 'UVMap')
        print(f'[mobiliario] empaquetado {forma} {giro}: {math.sqrt(k / antes) * LADO:.0f} px/m', flush=True)
        if mejor is None or k > mejor[0]:
            v = np.empty(len(me.loops) * 2)
            me.uv_layers['UVMap'].data.foreach_get('uv', v)
            mejor = (k, v)
        bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.object.mode_set(mode='OBJECT')
    me.uv_layers['UVMap'].data.foreach_set('uv', mejor[1])
    print(f'[mobiliario] atlas: {len(grupos)} piezas distintas, {math.sqrt(bake._poly_uv_area(me, "UVMap") / antes) * LADO:.0f} px/m a peso 1; ocupado {100 * sum(a for a, _ in areas.values()) * bake._poly_uv_area(me, "UVMap") / antes:.0f} %', flush=True)
    return ob


# ------------------------------------------------------------------------------------------------------------------ materiales
_M = {}


def material(f):
    def g():
        if f.__name__ not in _M:
            _M[f.__name__] = f()
        return _M[f.__name__]
    return g


GRANO = lambda u, v: (lambda nb: nb.vscale(nb.uv('dUV'), (u, v, 1)))      # noqa: E731


def _poros(escala=140, k=.5, umbral=.30):
    """coqueras del hormigón: agujeritos de aire del encofrado."""
    def f(nb, st):
        d, _, _ = nb.voronoi(scale=escala, rand=1.0)
        n, _ = nb.noise(scale=9, detail=3)
        m = nb.mul(nb.mr(d, umbral, umbral * .45), nb.mr(n, .46, .62))
        st.h = nb.sub(st.h, nb.mul(m, k))
        st.col = nb.mixc(nb.mul(m, .55), st.col, (0.10, .09, .075))
    return f


@material
def galva():
    def flor(nb, st):                               # la flor del galvanizado: manchas angulosas de gris
        _, c, _ = nb.voronoi(scale=46)
        v = nb.mr(nb.bw(c), 0, 1, .80, 1.12)
        st.col = nb.cmul(st.col, nb.comb(v, v, v))
        st.rough = nb.add(st.rough, nb.mr(nb.bw(c), 0, 1, -.07, .09))
    return mats.smart('galva', hx('#9aa09f'), .46, .72, var=.10, layers=[
        flor, mats.streaks(color=(.62, .62, .58), amount=.28, rough=.75, stretch=(30, 30, 1.0)),
        mats.rust(amount=.10, edge_boost=.35, scale=9, tint=(.7, .6, .55)), mats.dirt(amount=.55, dist=.05), mats.grime(height=.38, amount=.62, color=(.20, .165, .12))])


def _pintado(n, color, rough=.46, gasto=.32, oxido=.12, polvo=.26, barro=.22):
    return mats.smart(n, color, rough, 0.0, var=.10, micro=.10, micro_scale=420, bump_dist=.0012, bevel=.003, layers=[
        mats.chips(color=mats.PRIMER, amount=.08, metal=0.2, rough=.6, edge_boost=.5), mats.edge_wear(color=(.42, .42, .41), amount=gasto, metal=.8, radius=.005),
        mats.rust(amount=oxido, edge_boost=.46, scale=11, tint=(.62, .52, .48)), mats.streaks(color=mats.RUST, amount=.12), mats.dirt(amount=.5, dist=.05),
        mats.grime(height=barro, amount=.55, color=(.20, .165, .12), scale=8), mats.dust(amount=polvo)])


@material
def grafito():
    return _pintado('grafito', hx('#3f4a53'), gasto=.26, oxido=.06)


@material
def negro():
    return _pintado('negro', hx('#282b2d'), rough=.5)


@material
def aluminio():
    return mats.smart('aluminio', hx('#8d8f8e'), .38, .85, var=.05, bevel=.002, layers=[
        mats.scratches(color=(.75, .75, .74), amount=.35, rough=.3, metal=1.0, scale=5), mats.dirt(amount=.4, dist=.03)])


@material
def acero():
    return mats.smart('acero', hx('#a5a6a3'), .34, .9, var=.08, bevel=.0015, layers=[mats.rust(amount=.22, edge_boost=.5), mats.dirt(amount=.6, dist=.02)])


def _hormigon(n, color, **k):
    return mats.smart(n, color, .82, 0.0, tex='concrete_floor_worn_001', tex_mode='tint', tex_scale=.55, tex_contrast=.75, bump_tex=.35, var=.09,
                      micro=.10, micro_scale=150, bevel=.010, layers=[
                          _poros(), mats.chips(color=tuple(c * 1.12 for c in color), amount=k.get('golpes', .20), rough=.92, metal=0, scale=9, dh=-.9, edge_boost=.62),
                          mats.streaks(color=(.17, .15, .115), amount=k.get('churretes', .55), rough=.85, stretch=(16, 16, .9), top=k.get('alto', .46), top_fade=.35),
                          mats.dirt(amount=.55, dist=.06, color=(.12, .10, .075)), mats.grime(height=k.get('barro', .16), amount=.75, color=(.21, .165, .11), scale=7),
                          mats.dust(color=(.40, .345, .26), amount=.22)])


@material
def hormigon():
    return _hormigon('hormigon', hx('#cdc3ad'))


@material
def hormigon_gris():
    return _hormigon('hormigon_gris', hx('#aca79b'), alto=.52, barro=.12)


@material
def granito():
    def grano(nb, st):
        _, c, _ = nb.voronoi(scale=420)
        v = nb.mr(nb.bw(c), .1, .9, .55, 1.4)
        st.col = nb.cmul(st.col, nb.comb(v, v, v))
    return mats.smart('granito', hx('#8f8b85'), .62, 0, var=.06, bevel=.004, layers=[grano, mats.dirt(amount=.5, dist=.05), mats.grime(height=.05, amount=.6)])


def _madera(n, color, **k):
    """Tabla: la veta corre a lo largo de la pieza (U de su UV en metros)."""
    def base(nb, st):
        U = nb.uv('dUV')
        if k.get('largo') == 'v':                                                                             # piezas de torno: a lo largo es la V
            x, y, _ = nb.sep(U)
            U = nb.comb(y, x, 0.0)
        d, _ = nb.noise(nb.vscale(U, (1.1, 5, 1)), scale=1.0, detail=2)                                        # las aguas de la veta
        uv = nb.vadd(U, nb.comb(0.0, nb.mul(nb.sub(d, .5), .05), 0.0))
        a, _ = nb.noise(nb.vscale(uv, (1.7, 46, 1)), scale=1.0, detail=6, rough=.62)
        f, _ = nb.noise(nb.vscale(uv, (7, 330, 1)), scale=1.0, detail=3, rough=.6)                           # fibra
        l_ = nb.add(nb.mr(a, .30, .72, .60, 1.36), nb.mr(f, .3, .7, -.12, .12))
        st.col = nb.cmul(nb.rgb(color), nb.comb(l_, nb.mul(l_, .97), nb.mul(l_, .92)))
        g, _ = nb.noise(nb.vscale(uv, (2.4, 95, 1)), scale=1.0, detail=4, rough=.55)                         # fendas finas
        m = nb.mr(g, .66, .72)
        st.col = nb.mixc(nb.mul(m, .7), st.col, (.050, .036, .025))
        st.h = nb.sub(nb.add(st.h, nb.add(nb.mul(a, .30), nb.mul(f, .22))), nb.mul(m, .7))
        st.rough = nb.add(st.rough, nb.mr(a, .3, .7, .08, -.05))
    return mats.smart(n, color, k.get('rough', .66), 0.0, var=.12, bevel=.006, bump_dist=.0022, layers=[
        base, mats.fade(amount=k.get('sol', .55), lighten=.18, desat=.40), mats.edge_wear(color=hx('#a08a6c'), rough=.8, metal=0, amount=.34, radius=.006, scale=22, dh=-.2),
        mats.dirt(amount=.5, dist=.018, color=(.06, .048, .035)), mats.dust(amount=.14)])


@material
def iroko():
    return _madera('iroko', hx('#8a5a33'), rough=.56, sol=.42)


@material
def pino_poste():
    return _madera('pino_poste', hx('#a5865c'), rough=.74, sol=.7, largo='v')


@material
def laminado():
    return mats.smart('laminado', hx('#dcd7cb'), .36, 0, var=.03, bevel=.003, layers=[
        mats.scratches(color=(.42, .40, .36), amount=.42, rough=.6, metal=0, scale=4, stretch=(1, 30, 30)),
        mats.chips(color=hx('#5b4b39'), amount=.05, rough=.8, metal=0, scale=14, edge_boost=.5), mats.dirt(amount=.45, dist=.02), mats.dust(amount=.10)])


@material
def trenzado():
    """Rejilla de médula sintética: cintas de 7 mm que pasan por encima y por debajo."""
    def f(nb, st):
        u, v, _ = nb.sep(nb.vscale(nb.uv('dUV'), (1 / .0085, 1 / .0085, 1)))
        pi = math.pi
        su, sv = nb.math('SINE', nb.mul(u, pi)), nb.math('SINE', nb.mul(v, pi))
        au, av = nb.math('ABSOLUTE', su), nb.math('ABSOLUTE', sv)
        par = nb.mr(nb.math('SINE', nb.mul(nb.add(nb.math('FLOOR', u), nb.math('FLOOR', v)), pi / 1.0)), -.1, .1)
        ch = nb.math('MODULO', nb.add(nb.math('FLOOR', u), nb.math('FLOOR', v)), 2.0)
        ch = nb.math('ABSOLUTE', ch)
        h = nb.mixf(ch, nb.mul(av, nb.add(.55, nb.mul(au, .45))), nb.mul(au, nb.add(.55, nb.mul(av, .45))))
        st.h = nb.add(st.h, h)
        st.col = nb.mixc(nb.mr(h, .5, .05), st.col, (.012, .010, .008))
        n, _ = nb.noise(scale=60, detail=2)
        st.col = nb.cmul(st.col, nb.comb(*[nb.mr(n, .3, .7, .8, 1.2)] * 3))
    return mats.smart('trenzado', hx('#5e5145'), .52, 0, var=.10, bevel=0, bump_dist=.0022, layers=[f, mats.dust(amount=.18), mats.dirt(amount=.3, dist=.04)])


@material
def lona():
    def f(nb, st):
        d = nb.bw(nb.tex('rough_linen', 'diff', .35, 'duv'))
        v = nb.mr(d, .1, .7, .88, 1.06, clamp=False)
        st.col = nb.cmul(st.col, nb.comb(v, v, v))
        n, _ = nb.noise(scale=7, detail=6, rough=.65)
        st.col = nb.mixc(nb.mul(nb.mr(n, .52, .78), .34), st.col, hx('#a99c7f'))
        w, _ = nb.noise(GRANO(3.0, 11)(nb), scale=1, detail=2, distortion=.7)
        st.h = nb.add(st.h, nb.add(nb.mul(d, .12), nb.mul(w, .9)))
    return mats.smart('lona', hx('#e6e1d4'), .88, 0, var=.05, bevel=0, bump_dist=.004, layers=[f, mats.dirt(amount=.45, dist=.05, color=(.22, .19, .14))])


def _plastico(n, color, extra=(), **k):
    return mats.smart(n, color, k.get('rough', .52), 0, var=.07, micro=.12, micro_scale=700, bevel=.006, bump_dist=.0015, layers=[
        mats.fade(amount=k.get('sol', .45), lighten=.30, desat=.35, z0=.5, z1=1.4),
        mats.scratches(color=tuple(min(1, c * 1.7 + .07) for c in color), amount=.55, rough=.7, metal=0, scale=2.0, stretch=(1, 1, 30)), *extra,
        mats.streaks(color=(.17, .145, .105), amount=.6, rough=.72, top=1.2, top_fade=.5), mats.dirt(amount=.7, dist=.08, color=(.085, .072, .055)),
        mats.grime(height=.42, amount=.8, color=(.19, .155, .11), scale=5), mats.dust(amount=k.get('polvo', .22))])


@material
def goma():
    return mats.smart('goma', hx('#1d1e1f'), .72, 0, var=.08, bevel=.003, layers=[mats.dust(amount=.45), mats.grime(height=.25, amount=.7, color=(.22, .18, .125), scale=9)])


@material
def alambre():
    return mats.smart('alambre', hx('#8c908d'), .5, .7, var=.18, var_scale=9, bevel=0, layers=[mats.grime(height=.12, amount=.6, color=(.22, .15, .09), scale=14)])


@material
def cable():
    return mats.simple('cable', hx('#17181a'), .6)


@material
def bolsa():
    return mats.smart('bolsa', hx('#1a1c22'), .30, 0, var=.05, bevel=0, micro=.9, micro_scale=26, bump_dist=.006, layers=[mats.dust(amount=.25)])


@material
def vidrio_luz():
    """Lo que brilla: horneado liso y claro; el brillo lo pone el material mp_mobiliario_luz del .glb."""
    return mats.simple('vidrio_luz', hx('#f3efe4'), .25, group='luz')


def piedra(k):
    """Caliza de escollera: cuatro tonos."""
    if f'piedra{k}' not in _M:
        c = (hx('#c2b190'), hx('#ab9b80'), hx('#cbbda3'), hx('#9c8f7d'))[k % 4]
        _M[f'piedra{k}'] = mats.smart(f'piedra{k}', c, .86, 0, tex='worn_rock_natural_01', tex_mode='tint', tex_scale=.45, bump_tex=.9, tex_contrast=.8, var=.16, var_scale=6,
                                      bevel=.012, bump_dist=.010, layers=[mats.dirt(amount=.75, dist=.07, color=(.075, .06, .045)), mats.grime(height=.18, amount=.55, color=(.23, .18, .115)),
                                                                            mats.dust(color=(.46, .39, .29), amount=.35)])
    return _M[f'piedra{k}']


# ------------------------------------------------------------------------------------------------------------------ registro
MUEBLES = {}


def mueble(nombre, surface='metal', category='street', lod=((14, .45), (38, .16)), notas='', luces=(), pivote='origin'):
    def d(fn):
        MUEBLES[nombre] = dict(fn=fn, surface=surface, category=category, lod=lod, notas=notas, luces=list(luces))
        return fn
    return d


def caja(size, loc, mat, r=.006, seg=2, peso=1.0, fino=False, **k):
    return pon(geo.box('c', size, loc, mat, bevel=r, seg=seg, **k), peso, fino)


def tornillo(r, h, loc, rot=(0, 0, 0), mat=None):
    """Cabeza hexagonal con su arandela."""
    a = geo.lathe('t', [(r * 1.55, 0), (r * 1.5, h * .28), (r * .98, h * .3), (r * .96, h * .92), (r * .7, h), (0, h)], 6, mat or acero(), smooth_angle=20)
    return pon(a, .6, True, loc, rot)


# ------------------------------------------------------------------------------------------------------------------ farolas
def poste(mat, r0, r1, h, base_h, trozos, lados=14, peso=.8):
    """Fuste cónico: el arranque lleva textura propia y el resto repite un tramo (nadie lo mira de cerca)."""
    R = lambda z: r0 + (r1 - r0) * z / h                                       # noqa: E731
    P = [pon(geo.lathe('fuste', [(R(z), z) for z in np.linspace(.012, base_h, 4)], lados, mat), 1.0)]
    alto = (h - base_h) / trozos
    ref = None
    for i in range(trozos):
        z0 = base_h + i * alto
        o = geo.lathe('tramo', [(R(z0), z0), (R(z0 + alto), z0 + alto)], lados, mat, u_scale=2 * math.pi * r0)
        if ref is None:
            ref = pon(o, peso)
        else:                                                                    # misma UV que el primero, aunque adelgace
            uv_lista(o)
            v = np.empty(len(o.data.loops) * 2)
            ref.data.uv_layers['UVMap'].data.foreach_get('uv', v)
            o.data.uv_layers['UVMap'].data.foreach_set('uv', v)
            o['clave'], o['peso'], o['fino'] = ref['clave'], ref['peso'], 0
            ref_o = o
            P.append(ref_o)
            continue
        P.append(o)
    return P


def placa_base(mat, lado, r, h=.014):
    P = [caja((lado, lado, h), (0, 0, h / 2 + .002), mat, .003, 1)]
    t = None
    for sx in (-1, 1):
        for sy in (-1, 1):
            l_ = (sx * lado * .36, sy * lado * .36, h + .002)
            if t is None:
                t = tornillo(.011, .022, (0, 0, 0))
                P.append(t)
                core.place(t, l_)
                base = l_
            else:
                P.append(copia(t, (l_[0] - base[0], l_[1] - base[1], 0)))
    # cartelas de refuerzo
    c = None
    for i in range(4):
        if c is None:
            c = pon(geo.extrude('cart', [(r * .9, .014), (lado * .47, .014), (lado * .47, .024), (r * .9, .12)], .007, mat, 'XZ', center_depth=True, bevel=0), .7, False, rot=(0, 0, 0))
            P.append(c)
        else:
            P.append(copia(c, rot=(0, 0, 90 * i)))
    return P


def registro(mat, r, z, alto=.34, ancho=62):
    """Portezuela del registro: chapa curvada 3 mm por fuera del fuste, con su cerradura."""
    r2 = r + .0035
    o = geo.lathe('reg', [(r - .004, z), (r2 - .001, z + .0005), (r2, z + .004), (r2, z + alto - .004), (r2 - .001, z + alto - .0005), (r - .004, z + alto)], 5, mat,
                  angle=rad(ancho), start=rad(-90 - ancho / 2), planar=0)
    return [pon(o, 1.0), tornillo(.007, .006, (0, -r2 + .001, z + alto * .82), (90, 0, 0)), tornillo(.007, .006, (0, -r2 + .001, z + alto * .15), (90, 0, 0))]


@mueble('mp_farola_isla', lod=((16, .5), (45, .3)), luces=[dict(tipo='led', pos=[0, 5.90, .62], rumbo=[0, 1])],
        notas='Poste fino galvanizado de 6 m con luminaria cuadrada y plana de led; el brazo sale hacia +z (a la calzada). '
              'Luz: fotometria.farola tipo "led" en el punto de `lights`, rumbo = el frente girado.')
def farola_isla():
    G = galva()
    P = placa_base(G, .28, .062) + poste(G, .060, .036, 6.02, 1.30, 4) + registro(G, .057, .52)
    P.append(pon(geo.lathe('tapa', [(.036, 6.02), (.039, 6.022), (.039, 6.045), (.025, 6.058), (0, 6.060)], 14, G), .5))
    P.append(pon(geo.tube('brazo', [(0, .02, 5.93), (0, -.12, 5.945), (0, -.40, 5.965)], .024, 8, G, caps=False), .5))
    P.append(pon(geo.tube('abraza', [(0, 0, 5.885), (0, 0, 5.975)], .050, 14, G, caps=True), .5))
    # luminaria: 46 × 46 × 6 cm, con aletas arriba
    P.append(caja((.46, .46, .042), (0, -.62, 5.967), grafito(), .010, 2, .55))
    al = caja((.30, .006, .018), (0, 0, 0), grafito(), 0, 1, .4, True)
    P.append(al)
    core.place(al, (0, -.50, 5.996))
    P += [copia(al, (0, -.04 * i, 0)) for i in range(1, 7)]
    P.append(caja((.36, .36, .004), (0, -.62, 5.9445), vidrio_luz(), .001, 1, .35))
    marco = pon(geo.loft('marco', [[(x, y - .62, z) for x, y in geo.rounded_rect_pts(a, a, .012, 2)] for a, z in ((.42, 5.947), (.42, 5.936), (.362, 5.936), (.362, 5.946))], grafito()), .4)
    P.append(marco)
    return P, export.col_boxes([((0, 0, 3.0), (.12, .12, 6.0))])


@mueble('mp_farola_disco', lod=((16, .5), (45, .28)), luces=[dict(tipo='disco', pos=[0, 3.90, 0], rumbo=[0, 1])],
        notas='Farola peatonal de 4 m con disco plano. Luz: fotometria.farola tipo "disco" en el punto de `lights`.')
def farola_disco():
    M = grafito()
    P = [pon(geo.lathe('pie', [(.115, .0), (.115, .012), (.106, .020), (.070, .030), (.064, .075), (.054, .085)], 18, M), 1.0)]
    P += poste(M, .050, .036, 3.90, 1.20, 2, 14) + registro(M, .049, .42, .28, 70)
    for z in (1.20, 3.62):
        P.append(pon(geo.lathe('anillo', [(.036, z), (.055, z + .004), (.055, z + .030), (.036, z + .034)], 14, M), .6))
    P.append(pon(geo.lathe('cuello', [(.036, 3.88), (.060, 3.90), (.075, 3.935), (.075, 3.962)], 16, M), .6))
    P.append(pon(geo.lathe('disco', [(.075, 3.947), (.13, 3.945), (.132, 3.950), (.268, 3.950), (.270, 3.945), (.318, 3.945), (.330, 3.952), (.334, 3.966), (.328, 3.982), (.300, 3.994),
                                     (.16, 4.016), (.05, 4.026), (0, 4.027)], 36, M, planar=.7), .55))
    P.append(pon(geo.lathe('aro', [(.268, 3.9465), (.132, 3.9465)], 36, vidrio_luz(), planar=.7), .35))
    return P, export.col_boxes([((0, 0, 2.0), (.12, .12, 4.0))])


# ------------------------------------------------------------------------------------------------------------------ hormigón
@mueble('mp_bolardo_cupula', 'concrete', lod=((10, .4), (30, .16)), notas='Bolardo de hormigón en cúpula: 45 cm de ancho y 50 de alto. «mp_bolardo» es el mismo.')
def bolardo():
    r, zc = .225, .245
    perf = [(r - .028, 0), (r - .026, .028), (r - .006, .040), (r, .048), (r, zc)] + [(r * math.cos(rad(a)), zc + .255 * math.sin(rad(a))) for a in (14, 28, 42, 56, 70, 82)] + [(0, .50)]
    medio = pon(geo.lathe('b', perf, 14, hormigon_gris(), angle=math.pi, planar=0, smooth_angle=50), 1.0)      # media vuelta, y la otra media igual
    return [medio, copia(medio, rot=(0, 0, 180))], export.col_boxes([((0, 0, .19), (.38, .38, .38)), ((0, 0, .43), (.24, .24, .13)), ((0, 0, .19), (.38, .38, .38), 45)])


@mueble('mp_banco_hormigon', 'concrete', lod=((12, .5), (32, .3)), notas='Banco de hormigón crema sin respaldo, de dos piezas: 2,00 × 0,50 × 0,45 m.')
def banco_hormigon():
    m = hormigon()
    perf = [(-.232, 0), (.232, 0), (.232, .055), (.250, .075), (.250, .45), (-.250, .45), (-.250, .075), (-.232, .055)]         # zócalo remetido
    o = comparte(geo.extrude('banco', perf, .994, m, 'YZ', .003, bevel=.012, seg=2), lambda n, c: c.y > .2 and n.z < .3 and abs(n.x) < .5, (.5, 0))
    a = pon(encoge(encoge(o, lambda n, c: n.z < -.9, .25), lambda n, c: n.x < -.9, .3), 1.12)
    return [a, copia(a, rot=(0, 0, 180))], export.col_boxes([((0, 0, .225), (2.0, .5, .45))])


# ------------------------------------------------------------------------------------------------------------------ banco de listones
@mueble('mp_banco_listones', 'wood', lod=((12, .5), (30, .3)), notas='Banco de listones de madera sobre pies de fundición: 1,80 m, asiento a 45 cm, respaldo a 82.')
def banco_listones():
    N, I = negro(), iroko()
    # pie: perfil en (y, z) con la pata delantera, la trasera que sube al respaldo y el puente bajo el asiento
    pie = [(-.285, 0), (-.215, 0), (-.205, .02), (-.196, .335), (-.170, .372), (.130, .345), (.165, .310), (.215, .03), (.225, 0), (.300, 0), (.292, .03),
           (.236, .36), (.318, .800), (.300, .825), (.272, .812), (.185, .412), (.160, .392), (-.200, .420), (-.236, .402), (-.262, .36), (-.278, .03)]
    a = pon(geo.extrude('pie', pie, .045, N, 'YZ', -.0225, bevel=.007, seg=2), 1.0)
    P = [a] + [copia(a, (s * .72, 0, 0), (0, 0, 0)) for s in (1,)]
    core.place(a, (-.72, 0, 0))
    P.append(pon(geo.tube('tirante', [(-.72, .02, .20), (.72, .02, .20)], .011, 8, N), .6))
    L = []
    for k in range(2):
        o = uv_tabla(geo.box('liston', (1.80, .096, .034), (0, 0, 0), I, bevel=.007, seg=2))
        L.append(pon(o, 1.0))
        for c in o.data.uv_layers['dUV'].data:                                     # cada tabla, su veta
            c.uv += Vector((k * 7.3, k * 3.1))
    # asiento: cinco listones que siguen la curva; respaldo: tres
    sitios = [(-.205, .438, 4), (-.104, .431, 1), (-.002, .424, -2), (.100, .417, -5), (.199, .560, -102), (.222, .670, -102), (.246, .780, -102)]
    for i, (y, z, g) in enumerate(sitios):
        o = L[i % 2]
        if i >= 2:
            o = copia(ORIG[i % 2], (0, y, z), (g, 0, 180 * ((i // 2) % 2)))
            P.append(o)
            continue
        if i == 0:
            ORIG = [core.duplicate(x) for x in L]
        core.place(o, (0, y, z), (g, 0, 0))
        P.append(o)
    core.delete(ORIG)
    # tirafondos: dos por listón y pie
    t = tornillo(.006, .004, (0, 0, 0))
    for (y, z, g) in sitios:
        n = Vector((0, -math.sin(rad(g)), math.cos(rad(g))))
        for x in (-.72, .72):
            for d in (-.025, .025):
                e = Vector((0, math.cos(rad(g)), math.sin(rad(g))))
                P.append(copia(t, tuple(Vector((x, y, z)) + n * .0168 + e * d), (g, 0, 0)))
    core.delete(t)
    return P, export.col_boxes([((0, -.02, .22), (1.8, .50, .44)), ((0, .245, .62), (1.8, .10, .42))])


# ------------------------------------------------------------------------------------------------------------------ papelera
@mueble('mp_papelera', lod=((12, .45), (32, .22)), notas='Papelera cilíndrica oscura con su bolsa: 46 cm de diámetro, 88 de alto.')
def papelera():
    M = negro()
    P = [pon(geo.lathe('pie', [(.17, 0), (.17, .010), (.16, .016), (.055, .022), (.050, .10)], 18, M), .8)]
    n = 24                                                                          # cuerpo: chapa con acanaladura vertical de verdad
    def aro(r, z, k=0.0):
        return [((r - (k if i % 2 else 0)) * math.cos(2 * math.pi * i / (2 * n)), (r - (k if i % 2 else 0)) * math.sin(2 * math.pi * i / (2 * n)), z) for i in range(2 * n)]
    aros = [aro(.190, .085), aro(.214, .100), aro(.216, .150), aro(.216, .165, .009), aro(.216, .735, .009), aro(.216, .750), aro(.216, .815)]
    c = pon(geo.loft('cuerpo', [a[:n + 1] for a in aros], M, closed=False, smooth_angle=28), 1.12)
    la = pon(geo.lathe('labio', [(.216, .800), (.227, .806), (.230, .830), (.224, .848), (.208, .853), (.196, .846), (.194, .820)], 16, M, angle=math.pi, planar=0), 1.12)
    P += [c, copia(c, rot=(0, 0, 180)), la, copia(la, rot=(0, 0, 180)), pon(geo.lathe('culo', [(0, .085), (.190, .085)], 24, M), .3)]
    # bolsa: vuelta por encima del labio, con pliegues, y su fondo hundido
    r = random.Random(4)
    fl = [r.uniform(-1, 1) for _ in range(24)]
    B = lambda R, z, k: [((R + k * fl[i]) * math.cos(2 * math.pi * i / 24), (R + k * fl[i]) * math.sin(2 * math.pi * i / 24), z + k * .9 * fl[(i * 7) % 24]) for i in range(24)]       # noqa: E731
    P.append(pon(geo.loft('bolsa', [B(.236, .752, .008), B(.235, .79, .005), B(.234, .838, .002), B(.222, .860, .001), B(.190, .853, .003), B(.176, .77, .008), B(.150, .62, .016), B(.07, .585, .02)],
                          bolsa(), cap_end=True, smooth_angle=60), .62))
    # basura: dos vasos de cartón y un papel arrugado
    v = pon(geo.lathe('vaso', [(.0, 0), (.026, 0), (.036, .085), (.038, .087), (.035, .084), (.0, .060)], 10, laminado()), .8)
    P += [v, copia(v, (-.05, -.045, .63), (70, 10, 30))]
    core.place(v, (.05, .03, .62), (28, 15, 0))
    s = geo.sphere('papel', .045, 8, 5, (0, 0, 0), laminado())
    geo.displace_noise(s, .022, 22.0, 3)
    P.append(pon(s, .8, True, (.0, -.09, .64)))
    # cerradura y chapa del cubo
    P.append(caja((.075, .012, .10), (0, -.2145, .60), aluminio(), .003, 1, 1.0))
    P.append(tornillo(.009, .006, (0, -.2205, .615), (90, 0, 0)))
    return P, export.col_boxes([((0, 0, .43), (.38, .38, .86)), ((0, 0, .43), (.38, .38, .86), 45)])


# ------------------------------------------------------------------------------------------------------------------ verbena: guirnalda y su poste
VANO, FLECHA, BOMBILLAS = 4.0, .34, 9


def catenaria(x):
    return -FLECHA * (1 - (2 * x / VANO) ** 2)


@mueble('mp_guirnalda', category='light', lod=((14, .4), (40, .2)), luces=[dict(tipo='bombilla', pos=[round(-VANO / 2 + VANO * (i + .5) / BOMBILLAS, 3), 0, 0], lumenes=95, K=2200) for i in range(BOMBILLAS)],
        notas='Tramo de 4,00 m de guirnalda de bombillas, colgada de (−2, 0, 0) a (2, 0, 0) con 34 cm de flecha; se encadenan de poste en poste. Sin colisión. '
              'Luces: fotometria.bombilla en cada punto de `lights`. A más de 40 m sigue viéndose la fila de puntos.')
def guirnalda():
    xs = np.linspace(-VANO / 2, VANO / 2, 19)
    P = [pon(geo.tube('cable', [(x, 0, catenaria(x)) for x in xs], .0042, 4, cable(), caps=False), .35)]
    cas = pon(geo.lathe('casquillo', [(.006, .004), (.0165, .0), (.0165, -.036), (.0145, -.040), (.0145, -.046)], 7, goma()), .6)
    bom = pon(geo.lathe('bombilla', [(.013, -.044), (.0165, -.058), (.0275, -.079), (.0300, -.093), (.0265, -.108), (.015, -.120), (0, -.124)], 9, vidrio_luz(), smooth_angle=80), .5)
    for i in range(BOMBILLAS):
        x = -VANO / 2 + VANO * (i + .5) / BOMBILLAS
        g = 9 * math.sin(i * 2.3)
        P += [copia(cas, (x, 0, catenaria(x) - .002), (g, g * .6, 40 * i)), copia(bom, (x, 0, catenaria(x) - .002), (g, g * .6, 40 * i))]
    core.delete([cas, bom])
    return P, None


for _l in MUEBLES['mp_guirnalda']['luces']:
    _l['pos'][1] = round(catenaria(_l['pos'][0]) - .092, 3)


@mueble('mp_poste_guirnalda', 'wood', lod=((14, .45), (38, .25)), notas='Poste de madera de 3,60 m hincado en un cubo de hormigón, para colgar mp_guirnalda del gancho (y = 3,50).')
def poste_guirnalda():
    W = pino_poste()
    P = []
    n = 7
    R = lambda z: .044 - .010 * z / 3.6                                        # noqa: E731
    P.append(pon(geo.lathe('palo', [(R(z), z) for z in (.30, .9, 1.5)], n * 2, W, planar=0), 1.0))
    ref = None
    for i in range(3):
        z0, z1 = 1.5 + .7 * i, 1.5 + .7 * (i + 1)
        o = geo.lathe('palo2', [(R(z0), z0), (R(z1), z1)], n * 2, W, planar=0, u_scale=2 * math.pi * .042)
        if ref is None:
            ref = pon(o, .7)
        else:
            uv_lista(o)
            v = np.empty(len(o.data.loops) * 2)
            ref.data.uv_layers['UVMap'].data.foreach_get('uv', v)
            o.data.uv_layers['UVMap'].data.foreach_set('uv', v)
            o['clave'], o['peso'], o['fino'] = ref['clave'], ref['peso'], 0
        P.append(o)
    P.append(pon(geo.lathe('punta', [(R(3.6), 3.6), (R(3.6) - .006, 3.608), (0, 3.612)], n * 2, W), .7))
    P.append(pon(geo.lathe('cubo', [(.170, 0), (.178, .008), (.200, .285), (.212, .290), (.212, .310), (.196, .310), (.194, .285)], 10, goma(), angle=math.pi, planar=0), .9))
    P.append(copia(P[-1], rot=(0, 0, 180)))
    P.append(pon(geo.lathe('masa', [(.196, .282), (.12, .292), (.040, .300)], 20, hormigon_gris(), planar=.5), .9))
    P.append(pon(geo.tube('asa', [(.215 * math.cos(a), -.215 * math.sin(a) * .35 - .19, .17 - .10 * math.sin(a)) for a in np.linspace(0, math.pi, 9)], .004, 5, acero()), .5, True))
    # abrazadera con dos ganchos, y el cable que baja enrollado
    P.append(pon(geo.lathe('abraz', [(.035, 3.47), (.040, 3.472), (.040, 3.50), (.035, 3.502)], n * 2, acero()), .6))
    for s in (-1, 1):
        P.append(pon(geo.tube('gancho', [(s * .034, 0, 3.487), (s * .062, 0, 3.487), (s * .078, 0, 3.498), (s * .074, 0, 3.512), (s * .060, 0, 3.512)], .0042, 5, acero()), .5, True))
    P.append(pon(geo.tube('cuerda', [((R(z) + .006) * math.cos(z * 7.5), (R(z) + .006) * math.sin(z * 7.5), z) for z in np.linspace(3.46, .34, 40)], .004, 4, cable(), caps=False), .3))
    return P, export.col_boxes([((0, 0, .155), (.36, .36, .31)), ((0, 0, 1.95), (.08, .08, 3.3))])


# ------------------------------------------------------------------------------------------------------------------ terraza
@mueble('mp_mesa_terraza', lod=((10, .45), (26, .25)), notas='Mesa cuadrada de terraza, 70 × 70 cm y 74 de alto, tablero claro y pie de fundición.')
def mesa():
    N = negro()
    tab = geo.extrude('tab', geo.rounded_rect_pts(.70, .70, .045, 4), .022, laminado(), 'XY', .716, bevel=.004, seg=2)
    canto = geo.loft('canto', [[(x, y, z) for x, y in geo.rounded_rect_pts(a, a, .046, 4)] for a, z in ((.694, .713), (.706, .714), (.706, .733), (.698, .735))], aluminio())
    P = [pon(encoge(tab, lambda n, c: n.z < -.9, .4), 1.0), pon(canto, .6)]
    P.append(pon(geo.lathe('col', [(.030, .05), (.030, .69)], 12, N), .9))
    P.append(pon(geo.lathe('plato', [(.030, .685), (.10, .705), (.10, .715), (0, .715)], 12, N), .4))
    P.append(pon(geo.lathe('nudo', [(.062, .045), (.056, .062), (.034, .080)], 12, N), .8))
    a = pon(geo.loft('pata', [[(x, y * w, z0 + (z + .5) * h_) for y, z in ((-.5, -.5), (.5, -.5), (.5, .3), (.25, .5), (-.25, .5), (-.5, .3))] for x, w, z0, h_ in
                              ((.02, .060, .018, .045), (.18, .052, .012, .034), (.30, .046, .006, .022), (.335, .040, .008, .012))], N, cap_end=True), .9)
    P += [a] + [copia(a, rot=(0, 0, 90 * i)) for i in (1, 2, 3)]
    p = pon(geo.lathe('taco', [(.0, 0), (.019, 0), (.021, .010), (.012, .012)], 8, goma()), .4, True)
    P += [copia(p, (.30 * math.cos(rad(90 * i)), .30 * math.sin(rad(90 * i)), 0)) for i in range(4)]
    core.delete(p)
    return P, export.col_boxes([((0, 0, .725), (.70, .70, .03)), ((0, 0, .36), (.10, .10, .70))])


@mueble('mp_silla_terraza', lod=((9, .42), (24, .2)), notas='Silla de terraza con brazos: tubo oscuro y rejilla de médula sintética. 56 × 58 × 84 cm. Conviene ponerla con nocol si estorba el paso.')
def silla():
    A, T = grafito(), trenzado()
    lado = pon(geo.tube('lado', [(-.245, -.255, .012), (-.248, -.245, .30), (-.250, -.238, .60), (-.250, -.215, .640), (-.250, -.17, .655), (-.250, .10, .663), (-.244, .195, .660), (-.226, .236, .655)], .0125, 7, A), .8)
    atras = pon(geo.tube('atras', [(-.232, .275, .012), (-.228, .215, .40), (-.225, .235, .62), (-.215, .268, .80), (-.190, .278, .832), (-.12, .281, .842), (.0, .282, .844)], .0125, 7, A), .8)
    P = [lado, core.mirror_copy(core.duplicate(lado), 'X', join_back=False), atras, core.mirror_copy(core.duplicate(atras), 'X', join_back=False)]
    for o in list(bpy.context.scene.objects):                                   # los duplicados de paso
        if o.type == 'MESH' and o.get('clave') in (lado['clave'], atras['clave']) and o not in P:
            core.delete(o)
    for y, z, r in ((-.235, .415, .011), (.212, .395, .011)):
        P.append(pon(geo.tube('trav', [(-.243, y, z), (.243, y, z)], r, 6, A, caps=False), .5))

    def piel(filas, columnas, f, n):
        """superficie f(u, v) → punto, con grosor de 12 mm: haz y envés comparten texeles."""
        g = [[f(i / columnas, j / filas) for i in range(columnas + 1)] for j in range(filas + 1)]
        o = geo.loft(n, [[Vector(p) for p in fila] for fila in g], T, closed=False, smooth_angle=70)
        return o
    asiento = lambda u, v: (-.236 + .472 * u, -.250 + .470 * v, .432 - .034 * v - .016 * math.sin(math.pi * u) * math.sin(math.pi * min(1, v * 1.1)) - .055 * max(0, .12 - v) / .12)   # noqa: E731
    resp = lambda u, v: (-.216 + .432 * u + 0, .222 + .055 * v + .026 * math.sin(math.pi * u) * (.35 + .65 * v) - .010, .430 + .395 * v)                                            # noqa: E731
    for f, nf, nc, n, giro in ((asiento, 6, 6, 'asiento', 1), (resp, 5, 6, 'respaldo', -1)):
        o = piel(nf, nc, f, n)
        me = o.data
        media = sum((p.normal for p in me.polygons), Vector())
        quiere = Vector((0, 0, 1)) if n == 'asiento' else Vector((0, -1, 0))
        if media.dot(quiere) < 0:
            me.flip_normals()
        pon(o, 1.0)
        e = core.duplicate(o)                                                    # envés, 9 mm detrás
        e.data.flip_normals()
        e.data.transform(Matrix.Translation(quiere * -.009))
        P += [o, e]
        b = [f(i / 6, 0) for i in range(7)] + [f(1, j / 5) for j in range(1, 6)] + [f(i / 6, 1) for i in range(5, -1, -1)] + [f(0, j / 5) for j in range(4, 0, -1)]
        P.append(pon(geo.tube('ribete', [Vector(p) - quiere * .0045 for p in b], .0085, 5, T, closed=True), .6))
    for x, y in ((-.245, -.255), (.245, -.255), (-.232, .275), (.232, .275)):
        P.append(pon(geo.cylinder('taco', .015, .022, 7, (x, y, 0), goma()), .3, True))
    return P, export.col_boxes([((0, -.01, .42), (.50, .50, .06)), ((0, .255, .62), (.46, .06, .42)), ((0, 0, .2), (.44, .44, .38))])


@mueble('mp_sombrilla', 'metal', lod=((14, .5), (36, .28)), notas='Sombrilla cuadrada abierta de lona blanca, 2,40 × 2,40 m, 2,55 de alto, faldón a 1,87; base de granito. Colisiona solo el mástil y la base.')
def sombrilla():
    L, A = lona(), aluminio()
    P = [caja((.50, .50, .075), (0, 0, .0385), granito(), .010, 2, .8)]
    encoge(P[0], lambda n, c: n.z < -.9, .2)
    P.append(pon(geo.lathe('vaina', [(.052, .076), (.050, .084), (.029, .088), (.029, .36), (.026, .364)], 12, A), .8))
    P.append(tornillo(.010, .020, (0, -.028, .30), (90, 0, 0)))
    P.append(pon(geo.lathe('mastil', [(.0225, .10), (.0225, 1.35)], 12, A), .8))
    m2 = pon(geo.lathe('mastil2', [(.0225, 1.35), (.0225, 2.50)], 12, A), .5)
    P.append(m2)
    P.append(pon(geo.lathe('perilla', [(.0225, 2.50), (.034, 2.512), (.034, 2.535), (.018, 2.552), (0, 2.556)], 10, A), .4))
    P.append(pon(geo.lathe('corredera', [(.024, 1.80), (.036, 1.803), (.036, 1.88), (.024, 1.883)], 10, A), .4))
    h0, h1, a = 2.505, 2.045, 1.20
    # lona: ocho gajos; la tela cuelga un poco entre varilla y varilla. Se modela un gajo con su faldón y se copia (cuatro) y refleja
    def gajo(cx, cy, dx, dy, nombre):
        """de la varilla de la esquina a la del medio del lado."""
        N, M = 5, 4
        filas = []
        for j in range(1, N + 1):
            t = j / N
            fila = []
            for i in range(M + 1):
                s = i / M
                x, y = t * (cx + (dx - cx) * s), t * (cy + (dy - cy) * s)
                z = h0 + (h1 - h0) * t ** 1.02 - .052 * math.sin(math.pi * s) * t ** 1.2
                fila.append((x, y, z))
            filas.append(fila)
        falda = []
        for k, (dz, fuera) in enumerate(((-.095, .010), (-.175, .004))):
            falda.append([(p[0] + (fuera + .006 * math.sin(i * 2.4 + k)) * (0 if abs(cy - dy) < 1e-6 else 1), p[1] - (fuera + .006 * math.sin(i * 2.4 + k)) * (1 if abs(cy - dy) < 1e-6 else 0),
                           p[2] + dz + .012 * math.cos(i * math.pi)) for i, p in enumerate(filas[-1])])
        bm = bmesh.new()
        uvl = geo._uv(bm)
        V, U = [[bm.verts.new((0, 0, h0))]], [[(0, 0)]]
        for fila in filas + falda:
            V.append([bm.verts.new(p) for p in fila])
        for j, fila in enumerate(filas):
            t = (j + 1) / N
            U.append([(math.hypot(p[0], p[1]) * math.sin((i / M - .5) * .79), math.hypot(p[0], p[1]) * math.cos((i / M - .5) * .79)) for i, p in enumerate(fila)])
        for k in range(2):
            U.append([(u, v + (.095, .175)[k]) for u, v in U[N]])
        def cara(ids):
            f = bm.faces.new([V[j][i] for j, i in ids])
            for lp, (j, i) in zip(f.loops, ids):
                lp[uvl].uv = U[j][i]
        for i in range(M):
            cara([(0, 0), (1, i), (1, i + 1)])
        for j in range(1, len(V) - 1):
            for i in range(M):
                cara([(j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)])
        bm.normal_update()
        o = geo._finish(nombre, bm, L, 50, True)
        if o.data.polygons[0].normal.z < 0:
            o.data.flip_normals()
        return pon(o, .62)
    g1, g2 = gajo(-a, -a, 0, -a, 'gajo1'), gajo(0, -a, a, -a, 'gajo2')
    dorso = []
    for g in (g1, g2):
        d = core.duplicate(g)
        d.data.flip_normals()
        d.data.transform(Matrix.Translation((0, 0, -.004)))
        dorso.append(d)
    for o in (g1, g2, *dorso):
        P += [o] + [copia(o, rot=(0, 0, 90 * i)) for i in (1, 2, 3)]
    # varillas y tornapuntas
    var = {}
    for i in range(8):
        g = 45 * i
        esq = i % 2 == 1
        largo = a * (math.sqrt(2) if esq else 1.0)
        if esq not in var:
            v = pon(geo.tube('varilla', [(.03, 0, h0 - .022), (largo * .985, 0, h1 - .012)], .0085, 5, A), .4)
            tp = pon(geo.tube('tornap', [(.034, 0, 1.845), (largo * .48, 0, h0 + (h1 - h0) * .48 - .025)], .0075, 5, A), .4)
            var[esq] = (core.duplicate(v), core.duplicate(tp))
            for o in (v, tp):
                core.place(o, rot=(0, 0, g))
                P.append(o)
        else:
            P += [copia(o, rot=(0, 0, g)) for o in var[esq]]
    for v in var.values():
        core.delete(list(v))
    return P, export.col_boxes([((0, 0, .04), (.50, .50, .08)), ((0, 0, 1.25), (.06, .06, 2.5))])


# ------------------------------------------------------------------------------------------------------------------ contenedor
@mueble('mp_contenedor', 'metal', lod=((16, .42), (42, .18)), notas='Contenedor oscuro de 1.100 litros con ruedas y pedal: 1,36 × 1,14 × 1,42 m. Rótulo inventado («RESTA», con dibujo).')
def contenedor():
    W = (.86, .86, .83)
    pega = text2d.graphic('mp_cont_pega', 640, 480, [
        dict(rect=(0, 0, 640, 480), color=W, radius=30), dict(rect=(18, 18, 622, 462), color=hx('#4b5559'), radius=22), dict(rect=(18, 330, 622, 350), color=W),
        dict(text='RESTA', font='gothic_demi', size=112, x=320, y=370, color=W),
        dict(poly=[(238, 90), (402, 90), (430, 190), (402, 262), (352, 292), (288, 292), (238, 262), (210, 190)], color=W), dict(poly=[(300, 288), (340, 288), (366, 324), (320, 308), (274, 324)], color=W),
        dict(text='tanqueu la tapa', font='gothic_book', size=40, x=320, y=42, color=W)])
    num = text2d.graphic('mp_cont_num', 512, 128, [dict(text='C-0417', font='narrow_bold', size=104, x=256, y=28, color=W)])
    cuerpo = _plastico('cont_cuerpo', hx('#363c3e'), sol=.3)
    rotulo = _plastico('cont_rotulo', hx('#363c3e'), sol=.2, extra=[
        mats.decal(pega, lambda nb: mats.vec_plane('X', 'Z', DX - .23, DX + .23, .64, .985)(nb), opacity=.96, rough=.42, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -.34, -.44)),
        mats.decal(num, lambda nb: mats.vec_plane('X', 'Z', DX - .15, DX + .15, 1.215, 1.29)(nb), opacity=.9, rough=.5, wear=.12, wear_scale=30)])
    tapa = _plastico('cont_tapa', hx('#48594b'), sol=.16, polvo=.09)
    anillo = lambda w, d, r, z: [(x, y, z) for x, y in geo.rounded_rect_pts(w, d, r, 4)]                                                                    # noqa: E731
    fila = []
    for z, o in ((.20, 0), (.215, .006), (.50, .006), (.505, .018), (.575, .018), (.58, .006), (1.20, .006), (1.205, .036), (1.292, .036), (1.296, .022)):
        t = (z - .20) / 1.10
        fila.append(anillo(1.14 + .10 * t + 2 * o, .90 + .10 * t + 2 * o, .080 + .02 * t + o, z))
    n = len(fila[0]) // 2                                                                 # el anillo empieza en +x: media vuelta y su copia girada
    media = pon(geo.loft('cuerpo', [f[:n] + [(-f[0][0], -f[0][1], f[0][2])] for f in fila], cuerpo, closed=False, smooth_angle=42), .74)
    P = [media, copia(media, rot=(0, 0, 180)), pon(geo.extrude('fondo', [(x, y) for x, y, _ in fila[0]], .004, cuerpo, 'XY', .198), .2)]
    # chapa del rótulo: sigue la inclinación del frente, 1,5 mm por delante
    y_ = lambda z: -(.45 + .05 * (z - .20) / 1.10 + .006)                                 # noqa: E731
    P.append(pon(geo.loft('chapa', [[(x, y_(z) - d, z) for x in (-.245, .245)] for z, d in ((.625, 0), (.627, .003), (.998, .003), (1.0, 0))], rotulo, closed=False, smooth_angle=20), 1.15))
    P.append(pon(geo.plane('numero', .32, .08, (0, -.541, 1.252), rotulo, 'XZ'), 1.0))
    # nervios verticales del frente y del dorso
    nv = pon(geo.box('nervio', (.045, .016, .58), (0, 0, 0), cuerpo, bevel=.006, seg=1), .5)
    for sy, g in ((-1, 0), (1, 180)):
        for x in (-.46, -.36, .36, .46):
            P.append(copia(nv, (x, sy * .491, .89), (-2.6 * sy * -1 if sy < 0 else 2.6, 0, g)))
    core.delete(nv)
    t = geo.loft('tapa', [anillo(1.33, 1.11, .11, 1.292), anillo(1.345, 1.125, .115, 1.300), anillo(1.345, 1.125, .115, 1.330), anillo(1.30, 1.08, .10, 1.352), anillo(1.02, .84, .10, 1.392), anillo(.50, .40, .08, 1.408)],
                 tapa, cap_start=True, cap_end=True, smooth_angle=40)
    P.append(pon(encoge(t, lambda n, c: n.z < -.9, .15), .62))
    for x in (-.42, .42):                                                                # nervios de la tapa y bisagras
        P.append(caja((.06, .80, .018), (x, 0, 1.386), tapa, .007, 1, .45))
    P.append(pon(geo.tube('asa', [(-.30, -.555, 1.325), (-.28, -.598, 1.322), (.28, -.598, 1.322), (.30, -.555, 1.325)], .013, 7, goma()), .6))
    b = pon(geo.cylinder('bis', .024, .15, 10, (0, 0, 0), goma(), bevel=.004), .5)
    P += [copia(b, (x - .075, .575, 1.305), (0, 90, 0)) for x in (-.40, .40)]
    core.delete(b)
    P.append(caja((.96, .055, .07), (0, -.545, 1.135), cuerpo, .014, 2, .6))             # peine de elevación
    G = galva()
    muñon = pon(geo.lathe('muñon', [(.060, 0), (.060, .012), (.036, .014), (.034, .070), (.040, .072), (.040, .084), (0, .086)], 12, G), .6)
    P += [copia(muñon, (s * .640, 0, 1.02), (0, 90 * s, 0)) for s in (1, -1)]
    core.delete(muñon)
    # ruedas: horquilla, llanta y goma
    pl = pon(geo.box('pl', (.13, .13, .010), (0, 0, .198), G, bevel=.002, seg=1), .5)
    ho = pon(geo.extrude('ho', [(-.05, .195), (.05, .195), (.028, .06), (-.004, .055)], .004, G, 'YZ', .030, bevel=0), .5)
    ho2 = copia(ho, (-.064, 0, 0))
    ru = pon(geo.lathe('ru', [(.0, -.014), (.050, -.014), (.052, -.021), (.072, -.021), (.080, -.012), (.080, .012), (.072, .021), (.052, .021), (.050, .014), (0, .014)], 16, goma()), .7)
    core.place(ru, (0, .018, .080), (0, 90, 0))
    for x, y, g in ((-.46, -.32, 20), (.46, -.32, -35), (-.46, .32, 160), (.46, .32, 185)):
        for o in (pl, ho, ho2, ru):
            c = core.duplicate(o)
            c.data.transform(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rad(g), 4, 'Z'))
            P.append(c)
    core.delete([pl, ho, ho2, ru])
    P.append(pon(geo.tube('pedal', [(-.26, -.46, .225), (-.26, -.545, .165), (.26, -.545, .165), (.26, -.46, .225)], .012, 7, G), .6))
    return P, export.col_boxes([((0, 0, .75), (1.26, 1.02, 1.10)), ((0, 0, 1.35), (1.34, 1.12, .11))])


# ------------------------------------------------------------------------------------------------------------------ gaviones
def _canto(semilla):
    """Piedra partida: cubo dividido, a medio redondear, con las caras algo planas."""
    r = random.Random(semilla)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    planos = [(Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))).normalized(), r.uniform(.40, .47)) for _ in range(5)]
    for v in bm.verts:
        p = v.co.copy()
        p = p.lerp(p.normalized() * .56, .52) + Vector((r.uniform(-.05, .05), r.uniform(-.05, .05), r.uniform(-.05, .05)))
        for n, d in planos:
            e = p.dot(n) - d
            if e > 0:
                p -= n * e
        v.co = p
    o = core.obj_from_bmesh('canto', bm)
    core.smooth(o, 38)
    return o


_CANTOS = []


def _gavion(semilla):
    r = random.Random(semilla)
    L, D, H = 1.0, .50, .55
    if not _CANTOS:                                                                 # diez piedras distintas para los dos módulos
        for k in range(10):
            o = _canto(100 + k)
            core.set_material(o, piedra(k))
            o.data.transform(Matrix.Diagonal((.215, .20, .145, 1)))
            _CANTOS.append(pon(o, .95))
            o.hide_render = True
            o['molde'] = 1
    P = []
    # núcleo oscuro: por las rendijas no se ve el otro lado
    P.append(pon(geo.box('nucleo', (L - .16, D - .20, H - .13), (0, 0, H / 2 - .012), goma(), bevel=0), .10))
    k = semilla
    for cara, sy in ((0, -1), (1, 1)):
        z, fila = .004, 0
        alturas = [r.uniform(.118, .150) for _ in range(4)]
        q = (H - .012) / sum(alturas)
        for al in alturas:
            al *= q
            x = -L / 2 + .008
            fila += 1
            while x < L / 2 - .05:
                an = r.uniform(.145, .255)
                if L / 2 - .008 - (x + an) < .10:
                    an = L / 2 - .008 - x
                k += 1
                m = _CANTOS[k % 10]
                fondo = r.uniform(.22, .26)
                e = (an / .215 * 1.10, fondo / .20 * 1.05, al / .145 * 1.34)
                o = core.duplicate(m)
                del o['molde']
                o['repetida'] = 1
                o.hide_render = False
                giro = 180 * (r.random() < .5)
                M4 = (Matrix.Translation((x + an / 2, sy * (D / 2 - fondo / 2 - .010), z + al / 2)) @ Matrix.Rotation(rad(r.uniform(-5, 5)), 4, 'Y') @ Matrix.Rotation(rad(r.uniform(-7, 7)), 4, 'Z')
                      @ Matrix.Diagonal((*e, 1)) @ Matrix.Rotation(rad(giro), 4, 'Z') @ Matrix.Rotation(rad(180 * (r.random() < .5)), 4, 'X'))
                o.data.transform(M4)
                for v in o.data.vertices:                                       # que nada se salga de la malla
                    v.co.x = max(-L / 2 + .004, min(L / 2 - .004, v.co.x))
                    v.co.y = max(-D / 2 + .004, min(D / 2 - .004, v.co.y))
                    v.co.z = max(0, min(H - .004, v.co.z))
                P.append(o)
                x += an
            z += al
    # malla electrosoldada de 10 × 10: cada alambre vertical sube por delante, cruza y baja por detrás
    ra = .0024
    y0, z1 = D / 2 + .001, H + .001
    ref = pon(geo.tube('al', [(0, -y0, 0), (0, -y0, z1), (0, y0, z1), (0, y0, 0)], ra, 3, alambre(), caps=False), .35, 2)
    P += [copia(ref, (-L / 2 + .003 + (L - .006) * i / 10, 0, 0)) for i in range(11)]
    h_ = pon(geo.tube('alh', [(-L / 2, 0, 0), (L / 2, 0, 0)], ra, 3, alambre(), caps=False), .35, 2)
    for i in range(6):
        for s in (-1, 1):
            P.append(copia(h_, (0, s * (y0 + ra), .006 + (H - .008) * i / 5.0)))
    P += [copia(h_, (0, -D / 2 + D * i / 5, z1 + ra)) for i in range(1, 5)]
    t = pon(geo.tube('alt', [(0, -D / 2, 0), (0, D / 2, 0)], ra, 3, alambre(), caps=False), .35, True)
    for s in (-1, 1):
        P += [copia(t, (s * (L / 2 - .001), 0, .006 + (H - .008) * i / 5)) for i in range(6)]
        v = [copia(h_, (0, 0, 0)) for _ in range(4)]
        for i, o in enumerate(v):
            o.data.transform(Matrix.Translation((s * (L / 2 + .001), -D / 2 + D * (i + 1) / 5, H / 2)) @ Matrix.Rotation(rad(90), 4, 'Y') @ Matrix.Diagonal((H, 1, 1, 1)))
        P += v
        for o in v:
            o['fino'] = 1
    core.delete([ref, h_, t])
    return P, export.col_boxes([((0, 0, H / 2), (L, D, H))])


@mueble('mp_gavion_01', 'stone', lod=((12, .40), (28, .16)), notas='Módulo de gavión de 1,00 × 0,50 × 0,55 m: piedra caliza dentro de malla electrosoldada. Alterna con mp_gavion_02 y girado 180°.')
def gavion_01():
    return _gavion(3)


@mueble('mp_gavion_02', 'stone', lod=((12, .40), (28, .16)), notas='Como mp_gavion_01, con otras piedras.')
def gavion_02():
    return _gavion(58)


# ------------------------------------------------------------------------------------------------------------------ señal
@mueble('mp_senal_ceda', lod=((14, .5), (40, .3)), notas='Señal de ceda el paso: triángulo de 90 cm, borde inferior a 2,10 m, poste galvanizado de 60 mm.')
def senal():
    G = galva()
    P = [pon(geo.lathe('poste', [(.030, 0), (.030, 1.2)], 12, G), .9)]
    P.append(pon(geo.lathe('poste2', [(.030, 1.2), (.030, 2.92), (.027, 2.928), (0, 2.93)], 12, G), .45))
    P.append(pon(geo.lathe('mortero', [(.078, 0), (.070, .008), (.040, .016), (.030, .017)], 12, hormigon_gris(), planar=0), .6, True))
    lado, rr = .90, .045
    h = lado * math.sqrt(3) / 2

    def tri(m, r_):                                                         # triángulo con la punta abajo, redondeado, encogido m
        c = [(-lado / 2, h), (lado / 2, h), (0, 0)]
        o = []
        for i in range(3):
            a, b, d = Vector(c[i - 1]), Vector(c[i]), Vector(c[(i + 1) % 3])
            u, v = (a - b).normalized(), (d - b).normalized()
            q = b + (u + v).normalized() * (2 * (m + r_))
            e0 = math.atan2(-(u.x), u.y) if False else None
            n0, n1 = Vector((-u.y, u.x)), Vector((v.y, -v.x))
            if n0.dot(b - q) < 0:
                n0 = -n0
            if n1.dot(b - q) < 0:
                n1 = -n1
            for t in (0, .25, .5, .75, 1):
                k = (n0 * (1 - t) + n1 * t).normalized()
                o.append(tuple(q + k * r_))
        return o
    img = text2d.graphic('mp_ceda', 1024, 1024, [dict(rect=(0, 0, 1024, 1024), color=hx('#b3141b')),
                                                 dict(poly=[(512 + x / .96 * 1024, 40 + z / .96 * 1024) for x, z in tri(.085, .012)], color=(.86, .86, .84))])
    cara = mats.smart('ceda', hx('#b3141b'), .34, 0, var=.03, bevel=.002, layers=[
        mats.decal(img, lambda nb: mats.vec_plane('X', 'Z', DX - .48, DX + .48, 2.10 - .0375, 3.06 - .0375)(nb)),
        mats.scratches(color=(.55, .55, .53), amount=.25, rough=.5, metal=0, scale=3), mats.streaks(color=(.20, .17, .12), amount=.35, top=2.95, top_fade=.5), mats.dust(amount=.2)])
    F_ = pon(encoge(geo.extrude('placa', tri(0, rr), .0025, cara, 'XZ', -.0415, bevel=0), lambda n, c: n.y > .9, .3), .8)
    P.append(F_)
    borde = geo.loft('pestana', [[(x, y, z) for x, z in tri(m, rr)] for m, y in ((.0, -.0440), (0, -.018), (.012, -.018), (.012, -.0400))], G, smooth_angle=30)
    P += [pon(borde, .5)]
    for z in (.30, .60):
        P.append(caja((.44 if z > .5 else .24, .012, .035), (0, -.034, z), G, .002, 1, .4))
        P.append(pon(geo.lathe('abraz', [(.0305, z - .016), (.0335, z - .016), (.0335, z + .016), (.0305, z + .016)], 12, G), .4, True))
    for o in P[3:]:
        core.translate_mesh(o, (0, 0, 2.10))
    return P, export.col_boxes([((0, 0, 1.45), (.07, .07, 2.9))])


# ------------------------------------------------------------------------------------------------------------------ salida
DX = 0.0
ATLAS = 'mp_mobiliario'


def numera(ob, i, fino):
    c = ob.data.attributes.new('repetida', 'INT', 'FACE')                 # 1: no se hornea; sus texeles los pinta otra pieza igual
    c.data.foreach_set('value', np.full(len(ob.data.polygons), int(ob.get('repetida', 0)), np.int32))
    a = ob.data.attributes.new('mueble', 'INT', 'FACE')
    a.data.foreach_set('value', np.full(len(ob.data.polygons), i, np.int32))
    b = ob.data.attributes.new('fino', 'INT', 'FACE')
    b.data.foreach_set('value', np.full(len(ob.data.polygons), fino, np.int32))


def parte(ob, i, nombre, finos):
    """Copia de las caras del mueble i."""
    o = core.duplicate(ob, nombre)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    m, f = bm.faces.layers.int['mueble'], bm.faces.layers.int['fino']
    bmesh.ops.delete(bm, geom=[c for c in bm.faces if c[m] != i or c[f] not in finos], context='FACES')
    bm.to_mesh(o.data)
    bm.free()
    o.data.transform(Matrix.Translation((-PASO * i, 0, 0)))
    for a in ('mueble', 'fino', 'repetida'):
        o.data.attributes.remove(o.data.attributes[a])
    bake.strip_uv(o)
    return o


def limpia_materiales(o):
    usados = sorted({p.material_index for p in o.data.polygons})
    ms = [o.data.materials[k] for k in usados]
    mapa = {k: j for j, k in enumerate(usados)}
    idx = [mapa[p.material_index] for p in o.data.polygons]
    o.data.materials.clear()
    for m in ms:
        o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index', idx)


def parchea(ruta, luz_k):
    """El .glb sale sin imágenes: aquí se le ponen los materiales con el atlas de fuera. luz_k: color de lo que brilla."""
    b = open(ruta, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j, resto = json.loads(b[20:20 + n]), b[20 + n:]
    j['images'] = [dict(uri=f'{ATLAS}_{k}.webp', mimeType='image/webp', name=f'{ATLAS}_{k}') for k in ('color', 'normal', 'orm')]
    j['samplers'] = [dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)]
    j['textures'] = [dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=k))) for k in range(3)]
    for m in j.get('materials', []):
        nom = m['name'].split('.')[0]
        m.clear()
        m.update(name=nom, pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2)), normalTexture=dict(index=1), occlusionTexture=dict(index=2))
        if nom.endswith('_luz'):
            m['emissiveFactor'] = luz_k
    j['extensionsUsed'] = sorted(set(j.get('extensionsUsed', [])) | {'EXT_texture_webp'})
    j['extensionsRequired'] = sorted(set(j.get('extensionsRequired', [])) | {'EXT_texture_webp'})
    t = json.dumps(j, separators=(',', ':'), ensure_ascii=False).encode()
    t += b' ' * (-len(t) % 4)
    sal = b[:8] + struct.pack('<I', 20 + len(t) + len(resto)) + struct.pack('<I', len(t)) + b'JSON' + t + resto
    with open(ruta + '.tmp~', 'wb') as f:
        f.write(sal)
    os.replace(ruta + '.tmp~', ruta)
    return j


def main():
    global DX
    core.reset()
    piezas, cols = [], {}
    for i, (nom, d) in enumerate(MUEBLES.items()):
        DX = PASO * i
        P, col = d['fn']()
        P = [p for p in P if p is not None]
        for p in P:
            numera(p, i, p['fino'])
            core.translate_mesh(p, (DX, 0, 0))
        piezas += P
        cols[nom] = col
        if col:
            col.hide_render = True
        d['tris0'] = sum(core.tri_count(p) for p in P)
        d['fijas'] = any(p['fino'] == 2 for p in P)
        print(f'[mobiliario] {nom}: {d["tris0"]} triángulos', flush=True)
    for k, o in enumerate(_CANTOS):                                       # las piedras del gavión se hornean sueltas y en el aire: si no, la cara
        numera(o, -1, 0)                                                  # de arriba saldría negra, tapada por la piedra que lleva encima
        core.translate_mesh(o, (-PASO - k, 0, 2))
        o.hide_render = False
        piezas.append(o)
    vivos = set(piezas) | {c for c in cols.values() if c}
    core.delete([o for o in bpy.context.scene.objects if o.type == 'MESH' and o not in vivos])
    ob = atlas(piezas, ATLAS + '_horno')
    png = {k: f'{OBRA}/{ATLAS}/{ATLAS}_{k}.png' for k in ('basecolor', 'normal', 'orm')}
    if '--solo-atlas' in ARGS:
        return
    if SIN_HORNO and all(map(os.path.exists, png.values())):
        tex = {k: bpy.data.images.load(p) for k, p in png.items()}
    else:
        h = core.duplicate(ob, ATLAS + '_solo_horno')
        bm = bmesh.new()
        bm.from_mesh(h.data)
        c = bm.faces.layers.int['repetida']
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[c]], context='FACES')
        bm.to_mesh(h.data)
        bm.free()
        tex = bake.bake(h, ATLAS, LADO, ao_dist=.35, samples_ao=24 if RAPIDO else 64, samples_emit=8 if RAPIDO else 16, samples_nrm=8 if RAPIDO else 16, ao_in_base=.25)
    os.makedirs(SALIDA, exist_ok=True)
    import subprocess
    subprocess.run(['python3', '-P', '-c', 'import sys, os; from PIL import Image\nfor a, b, q in zip(*[iter(sys.argv[1:])] * 3):\n im = Image.open(a).convert("RGB"); im.save(b + ".tmp~", "WEBP", quality=int(q), method=6); os.replace(b + ".tmp~", b); '
                    'print("[mobiliario]", os.path.basename(b), im.size, os.path.getsize(b) // 1024, "KB", flush=True)']
                   + [v for k, n, q in (('basecolor', 'color', 92), ('normal', 'normal', 91), ('orm', 'orm', 86)) for v in (png[k], f'{SALIDA}/{ATLAS}_{n}.webp', str(q))], check=True)
    core.delete([o for o in bpy.context.scene.objects if o.name.startswith(ATLAS + '_solo_horno')])
    simple = {g: bpy.data.materials.new(ATLAS + ('' if g == 'main' else '_luz')) for g in ('main', 'luz')}
    gr = ['luz' if s.material.get('bake_group') == 'luz' else 'main' for s in ob.material_slots]
    idx = [0 if gr[p.material_index] == 'main' else 1 for p in ob.data.polygons]
    ob.data.materials.clear()
    for g in ('main', 'luz'):
        ob.data.materials.append(simple[g])
    ob.data.polygons.foreach_set('material_index', idx)
    fichas = {}
    for i, (nom, d) in enumerate(MUEBLES.items()):
        raiz = bpy.data.objects.new(nom, None)
        core.link(raiz)
        (d1, k1), (d2, k2) = d['lod']
        hijos = [parte(ob, i, f'{nom}_LOD0', (0, 1, 2))]
        for n, k in ((1, k1), (2, k2)):
            o = parte(ob, i, f'{nom}_LOD{n}', (0,))
            core.decimate(o, k * d['tris0'] / max(1, core.tri_count(o)) if k * d['tris0'] < core.tri_count(o) else 1.0)
            if n == 1 and d['fijas']:
                q = parte(ob, i, f'{nom}_fijas', (2,))
                o = core.join([o, q], f'{nom}_LOD1')
            hijos.append(o)
        for o in hijos:
            limpia_materiales(o)
        for k, v in dict(prop=nom, surface=d['surface'], category=d['category'], pivot='origin', lod_dist=d1, lod2_dist=d2, texture_size=LADO).items():
            raiz[k] = v
        col = cols[nom]
        if col:
            col.name, col.data.name = 'COL', nom + '_COL'
            col['collider'] = True
            hijos.append(col)
        for o in hijos:
            o.parent = raiz
            o['surface'] = d['surface']
        core.select_only([raiz] + hijos, raiz)
        ruta = f'{SALIDA}/{nom}.glb'
        tmp = f'{OBRA}/{nom}.glb'
        bpy.ops.export_scene.gltf(filepath=tmp, use_selection=True, export_extras=True, export_yup=True, export_apply=False, export_image_format='NONE', export_tangents=True,
                                  export_materials='EXPORT', export_cameras=False, export_lights=False, export_animations=False, export_morph=False, export_skins=False)
        parchea(tmp, dict(mp_guirnalda=[1.0, .66, .30], mp_farola_disco=[1.0, .84, .62]).get(nom, [1.0, .96, .88]))
        with open(tmp, 'rb') as f, open(ruta + '.tmp~', 'wb') as g:
            g.write(f.read())
        os.replace(ruta + '.tmp~', ruta)
        mn, mx = core.world_bounds([hijos[0]])
        t = [core.tri_count(o) for o in hijos[:3]]
        fichas[nom] = dict(id=nom, file=nom + '.glb', node=nom, size=[round(mx.x - mn.x, 3), round(mx.z - mn.z, 3), round(mx.y - mn.y, 3)], tris=t[0], sizeKB=round(os.path.getsize(ruta) / 1024),
                           surface=d['surface'], category=d['category'], collider='mesh' if col else None, colliderNode='COL' if col else None, lod1=f'{nom}_LOD1', lod1Tris=t[1], lod2Tris=t[2],
                           materials=[m.name for m in hijos[0].data.materials], pivot='origin', notes=d['notas'])
        if d['luces']:
            fichas[nom]['lights'] = d['luces']
        print(f'[mobiliario] {nom}.glb {t} {fichas[nom]["sizeKB"]} KB {fichas[nom]["size"]}', flush=True)
        for o in hijos:
            o.name = f'{nom}_{o.name}' if o.name == 'COL' else o.name
        core.delete(hijos + [raiz])
    with open(f'{SALIDA}/mp_bolardo_cupula.glb', 'rb') as f, open(f'{SALIDA}/mp_bolardo.glb.tmp~', 'wb') as g:      # el motor busca <id>.glb
        g.write(f.read())
    os.replace(f'{SALIDA}/mp_bolardo.glb.tmp~', f'{SALIDA}/mp_bolardo.glb')
    fichas['mp_bolardo'] = dict(fichas['mp_bolardo_cupula'], id='mp_bolardo', file='mp_bolardo.glb')
    ruta = f'{SALIDA}/props_manifest.mas.mobiliario.json'
    with open(ruta + '.tmp~', 'w') as f:
        json.dump(dict(props=fichas), f, indent=1, ensure_ascii=False)
    os.replace(ruta + '.tmp~', ruta)
    bpy.ops.wm.save_as_mainfile(filepath=OBRA + '/ultimo.blend', compress=True) if '--guarda' in ARGS else None


if __name__ == '__main__':
    main()
