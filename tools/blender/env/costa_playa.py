"""Objetos del paseo y de la playa de las calas: barcas, patín, quiosco, vestuario, bancos, pantallas, farolas, sombrillas, toallas…

    bash gpu.sh blender -t 3 -P tools/blender/env/costa_playa.py -- [lámina …] [--rapido] [--sin-horno] [--vistas] [--solo mp_a,mp_b] [--nada]

Tres atlas de 2048² fuera de los .glb, para bajarlos una sola vez y que cada objeto pese pocos KB:
  mp_playa       costa_playa_duro.py     madera, corten, hormigón: bancos, pantallas, quiosco, vestuario, farolas, papelera…
  mp_barcas      costa_playa_barcas.py   barcas, patín, tablas, boyas
  mp_playa_tela  costa_playa_tela.py     lonas, toallas y las cosas pequeñas de la arena
Cada lámina se modela en una escena, se hornea de una vez y se reparte en objetos con tres niveles de detalle y su caja de choque.

· Ejes: aquí z es arriba y el frente mira a −y; en el juego, el frente mira a +z y el origen queda a ras de suelo. El LARGO va en x.
· Un material `<atlas>_paint` lleva lo que se tiñe por pieza (`color=(r, g, b)` lineal en ctx.prop): su base es casi blanca. Sin `color`, blanco.
· --vistas: una imagen de cada objeto en $BDB_P/vistas, sin hornear ni exportar. --solo: solo esos en las vistas. --sin-horno: aprovecha lo
  ya horneado (vale si no ha cambiado el orden ni la forma de las piezas). --nada: solo cuenta triángulos.
Las herramientas de piezas, UV y atlas son las de costa_mobiliario.py.
"""
import json
import math
import os
import random
import subprocess
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import costa_mobiliario as M  # noqa: E402
from lib import bake, core, export, geo, mats, render, text2d  # noqa: E402

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
TALLER = os.environ.get('BDB_P') or sys.exit('falta BDB_P: la carpeta de trabajo (allí van los objetos, y a su lado el borrador)')
SALIDA = os.environ.get('BDB_KIT', os.path.join(os.path.dirname(TALLER), 'borrador', 'assets', 'env', 'props'))
OBRA = TALLER + '/objetos'
LADO = 1024 if '--rapido' in ARGS else 2048
rad = math.radians
hx, pon, copia, caja, uv_tabla, encoge, tornillo = M.hx, M.pon, M.copia, M.caja, M.uv_tabla, M.encoge, M.tornillo
LAMINAS = {}                                                  # atlas → {objeto: ficha}


def objeto(atlas, nombre, surface='wood', category='beach', lod=((14, .45), (38, .16)), notas='', **extra):
    def d(fn):
        LAMINAS.setdefault(atlas, {})[nombre] = dict(fn=fn, surface=surface, category=category, lod=lod, notas=notas, extra=extra)
        return fn
    return d


# ------------------------------------------------------------------------------------------------------------------ piezas repetidas
def mueve(o, m):
    o.data.transform(m)
    if m.determinant() < 0:
        o.data.flip_normals()
    return o


def giro(rx=0, ry=0, rz=0):
    return Matrix.Rotation(rad(rz), 4, 'Z') @ Matrix.Rotation(rad(ry), 4, 'Y') @ Matrix.Rotation(rad(rx), 4, 'X')


class Molde:
    """Unas pocas piezas de las que salen muchas: `m(lugar, giro, escala)` da una copia con los mismos texeles que su molde, por turno."""

    def __init__(self, piezas):
        self.p, self.n = list(piezas), 0
        for o in self.p:
            o['molde'] = 1

    def __call__(self, loc=(0, 0, 0), rot=(0, 0, 0), escala=(1, 1, 1), k=None, fino=None, m=None):
        k = self.n if k is None else k
        self.n += 1
        o = core.duplicate(self.p[k % len(self.p)])
        del o['molde']
        if fino is not None:
            o['fino'] = int(fino)
        return mueve(o, (m if m is not None else Matrix.Translation(Vector(loc)) @ giro(*rot)) @ Matrix.Diagonal((*escala, 1)))


def tablas(mat, largo, ancho, grueso, n=3, peso=1.0, r=.004, seg=1, semilla=1, comba=.0):
    """Molde de tablas a lo largo de x, centradas en el origen; cada una con su veta."""
    out = []
    for k in range(n):
        o = geo.box('tabla', (largo, ancho, grueso), (0, 0, 0), mat, bevel=0, smooth_angle=None)
        if comba:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0))
            for v in bm.verts:
                v.co.z += comba * (1 - (2 * v.co.x / largo) ** 2) * (1 if k % 2 else -1)
            bm.to_mesh(o.data)
            bm.free()
        core.bevel(o, r, seg)
        core.weighted_normals(o, 35)
        uv_tabla(o)
        pon(o, peso)
        for c in o.data.uv_layers['dUV'].data:
            c.uv += Vector(((semilla + k) * 7.31, (semilla * 3 + k) * 3.17))
        out.append(o)
    return Molde(out)


def uv_vueltas(o, eje='Z', centro=(0, 0, 0)):
    """dUV = (vueltas alrededor del eje, altura en metros): para dibujar gajos sin depender de dónde esté la pieza en el horno."""
    uv, c = (o.data.uv_layers.get('dUV') or o.data.uv_layers.new(name='dUV')).data, Vector(centro)
    for p in o.data.polygons:
        t = []
        for i in p.loop_indices:
            v = o.data.vertices[o.data.loops[i].vertex_index].co - c
            a, b, h = {'Z': (v.x, v.y, v.z), 'Y': (v.x, v.z, v.y)}[eje]
            t.append([math.atan2(b, a) / math.tau if a * a + b * b > 1e-10 else None, h])
        ref = next((q[0] for q in t if q[0] is not None), 0)
        for q in t:
            q[0] = ref if q[0] is None else q[0] - round(q[0] - ref)
        for i, q in zip(p.loop_indices, t):
            uv[i].uv = q
    return o


def forro(o, d=.005):
    """La cara de dentro de una lona curva: copia vuelta y metida `d` hacia dentro por su normal."""
    c = core.duplicate(o)
    n = [v.normal.copy() for v in c.data.vertices]
    for v, q in zip(c.data.vertices, n):
        v.co -= q * d
    c.data.flip_normals()
    return c


def espejo(o, eje='Y'):
    """Copia al otro lado, con los mismos texeles."""
    c = core.duplicate(o)
    return mueve(c, Matrix.Diagonal({'X': (-1, 1, 1, 1), 'Y': (1, -1, 1, 1)}[eje]))


def ondula(o, fuerza, escala, semilla=0, eje=None, peso=None):
    """Como geo.displace_noise, pero con un peso por vértice: peso(co) → 0..1."""
    from mathutils import noise
    d = Vector((semilla * 13.17, semilla * 7.31, semilla * 3.77))
    for v in o.data.vertices:
        n = noise.noise_vector(v.co * escala + d)
        v.co += (Vector(eje) * n.x if eje else n) * fuerza * (peso(v.co) if peso else 1)
    return o


def cuerda(mat, puntos, r=.007, lados=6, peso=.5, fino=0):
    return pon(geo.tube('cuerda', puntos, r, lados, mat, caps=True), peso, fino)


def rollo(mat, loc, r0=.16, vueltas=3.4, r=.009, semilla=1, n=12, alto=.5, lados=5):
    """Cabo adujado en el suelo: vueltas que se montan unas sobre otras."""
    a = random.Random(semilla)
    P = []
    for i in range(int(n * vueltas) + 1):
        t = i / n
        q = r0 * (1 + .12 * math.sin(t * 2.3 + semilla) + a.uniform(-.03, .03)) * (1 - .05 * t)
        P.append((loc[0] + q * math.cos(t * math.tau), loc[1] + q * 1.06 * math.sin(t * math.tau), loc[2] + r + r * 2 * alto * t + .004 * math.sin(t * 9)))
    k = P[-1]
    P += [(k[0] + .05, k[1] + .05, loc[2] + r * 1.4), (k[0] + .16, k[1] + .07, loc[2] + r), (k[0] + .30, k[1] + .02, loc[2] + r)]
    return cuerda(mat, P, r, lados)


# ------------------------------------------------------------------------------------------------------------------ materiales de la costa
material = M.material
SAL = (.62, .58, .50)
ARENA = (.52, .41, .27)


def arena(alto=.10, cuanto=.8):
    """Arena pegada al pie y posada encima de lo que mira arriba."""
    return [mats.grime(color=ARENA, height=alto, amount=cuanto, rough=.95, scale=9), mats.dust(color=ARENA, amount=.22, scale=11)]


@material
def pino():
    return M._madera('pino', hx('#b08c61'), rough=.72, sol=.75)


@material
def pino_v():
    return M._madera('pino_v', hx('#ab8658'), rough=.74, sol=.7, largo='v')


@material
def pino_rojo():
    return M._madera('pino_rojo', hx('#96592f'), rough=.60, sol=.45)


@material
def teca():
    return M._madera('teca', hx('#9a6b42'), rough=.62, sol=.6)


@material
def corten():
    """Acero corten: piel de óxido fina y aterciopelada, con aguas anaranjadas por donde escurre la lluvia."""
    def piel(nb, st):
        a, _ = nb.noise(scale=3.2, detail=8, rough=.62)
        b, _ = nb.noise(nb.vscale(nb.P(), (14, 14, 1.6)), scale=1.0, detail=4)
        c, _ = nb.noise(scale=210, detail=3)
        d, _ = nb.noise(scale=26, detail=5, rough=.7)
        v = nb.add(nb.mul(a, .55), nb.mul(b, .45))
        st.col = nb.ramp(v, [(.30, hx('#35211a')), (.46, hx('#543528')), (.58, hx('#6a4532')), (.74, hx('#865a3d'))])
        k = nb.mr(c, .3, .7, .78, 1.22)
        st.col = nb.cmul(st.col, nb.comb(k, k, k))
        st.col = nb.mixc(nb.mul(nb.mr(d, .60, .74), .45), st.col, hx('#96683f'))
        st.rough = nb.add(.80, nb.mr(c, .3, .7, -.05, .07))
        st.h = nb.add(nb.mul(c, .30), nb.mul(d, .35))
    return mats.smart('corten', hx('#5A3524'), .82, 0.0, var=.06, bevel=.003, bump_dist=.0011, layers=[
        piel, mats.streaks(color=hx('#94643f'), amount=.30, rough=.8, stretch=(30, 30, .9)), mats.edge_wear(color=hx('#8a5a3c'), rough=.6, metal=.15, amount=.25, radius=.004),
        mats.dirt(amount=.55, dist=.05, color=(.05, .034, .025)), mats.dust(amount=.16)])


@material
def hormigon_blanco():
    return M._hormigon('hormigon_blanco', hx('#efe9dc'), golpes=.13, churretes=.42, alto=1.0, barro=.10)


@material
def granito_pardo():
    def grano(nb, st):
        _, c, _ = nb.voronoi(scale=300)
        v = nb.mr(nb.bw(c), .1, .9, .42, 1.18)
        st.col = nb.cmul(st.col, nb.comb(v, v, nb.mul(v, .97)))
    return mats.smart('granito_pardo', hx('#8E867A'), .66, 0, var=.08, bevel=.004, layers=[grano, mats.streaks(color=(.16, .14, .11), amount=.4), mats.dirt(amount=.5, dist=.05), mats.grime(height=.09, amount=.7)])


@material
def canizo():
    """Cañizo: cañas de 11 mm atadas, doradas unas y grises otras. La caña corre por V (vertical) de su UV en metros."""
    def f(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        w, _ = nb.noise(nb.comb(nb.mul(x, 3), nb.mul(y, 1.4), 0), scale=1.0, detail=2)
        u = nb.add(nb.mul(x, 1 / .0115), nb.mul(nb.sub(w, .5), 1.5))
        k = nb.math('FLOOR', u)
        t = nb.sub(nb.math('FRACT', u), .5)
        h = nb.math('SQRT', nb.maxf(nb.sub(.25, nb.mul(t, t)), 0))                               # perfil redondo
        r, rc = nb.noise(nb.comb(nb.mul(k, 3.71), nb.mul(y, .35), 0), scale=1.0, detail=1)
        g, _ = nb.noise(nb.comb(nb.mul(k, 9.13), nb.mul(y, 2.2), 0), scale=1.0, detail=5, rough=.6)
        st.col = nb.ramp(nb.add(nb.mul(r, .62), nb.mul(g, .38)), [(.30, hx('#6e5738')), (.44, hx('#a78552')), (.56, hx('#c9ab74')), (.70, hx('#b5a589'))])
        # nudos de la caña: un anillo claro cada 25-35 cm, a distinta altura en cada una
        q = nb.math('FRACT', nb.add(nb.mul(y, 3.4), nb.mul(k, .377)))
        n = nb.mr(nb.math('ABSOLUTE', nb.sub(q, .5)), .026, .008)
        st.col = nb.mixc(nb.mul(n, .6), st.col, hx('#5e4526'))
        st.col = nb.mixc(nb.mr(h, .24, .05), st.col, (.016, .011, .007))
        st.h = nb.add(nb.mul(h, 1.9), nb.mul(n, .14))
        st.rough = nb.add(.62, nb.mul(g, .2))
    return mats.smart('canizo', hx('#b99a64'), .68, 0, var=.10, bevel=0, bump_dist=.0066, layers=[f, mats.dirt(amount=.5, dist=.05, color=(.07, .05, .03)), mats.streaks(color=(.13, .105, .08), amount=.4, stretch=(20, 20, 1))])


@material
def brezo():
    """Brezo: ramitas finas y revueltas, pardas."""
    def f(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        w, _ = nb.noise(nb.comb(nb.mul(x, 7), nb.mul(y, 5), 0), scale=1.0, detail=3)
        a, _ = nb.noise(nb.comb(nb.add(nb.mul(x, 210), nb.mul(w, 22)), nb.mul(y, 9), 0), scale=1.0, detail=4, rough=.6)
        b, _ = nb.noise(nb.comb(nb.add(nb.mul(x, 95), nb.mul(w, -18)), nb.mul(y, 6), 0), scale=1.0, detail=3)
        v = nb.add(nb.mul(a, .6), nb.mul(b, .4))
        st.col = nb.ramp(v, [(.36, (.010, .007, .005)), (.47, hx('#4d3826')), (.57, hx('#7a5c3e')), (.70, hx('#a08562'))])
        st.h = nb.mul(v, 2.0)
    return mats.smart('brezo', hx('#6b5138'), .9, 0, var=.16, bevel=0, bump_dist=.010, layers=[f, mats.dust(amount=.15)])


@material
def cabo():
    """Cabo de cáñamo o nailon viejo: cordones retorcidos."""
    def f(nb, st):
        x, y, _ = nb.sep(nb.uv('dUV'))
        s = nb.math('SINE', nb.mul(nb.add(nb.mul(x, 1 / .012), nb.mul(y, 1 / .022)), math.tau))
        st.h = nb.add(st.h, nb.mul(s, .5))
        st.col = nb.cmul(st.col, nb.comb(*[nb.mr(s, -1, .3, .42, 1.1)] * 3))
    return mats.smart('cabo', hx('#b9a988'), .88, 0, var=.16, bevel=0, bump_dist=.0016, layers=[f, mats.dirt(amount=.5, dist=.03), *arena(.03, .5)])


@material
def cabo_azul():
    return mats.smart('cabo_azul', hx('#3d6f86'), .7, 0, var=.16, bevel=0, layers=[mats.custom(lambda nb, st: cabo_trenza(nb, st)), mats.dirt(amount=.5, dist=.03), mats.dust(amount=.25, color=SAL)])


def cabo_trenza(nb, st):
    x, y, _ = nb.sep(nb.uv('dUV'))
    s = nb.math('SINE', nb.mul(nb.add(nb.mul(x, 1 / .012), nb.mul(y, 1 / .022)), math.tau))
    st.col = nb.cmul(st.col, nb.comb(*[nb.mr(s, -1, .3, .45, 1.1)] * 3))


@material
def inox():
    return mats.smart('inox', hx('#b9bab7'), .30, .92, var=.06, bevel=.0015, layers=[mats.rust(amount=.10, edge_boost=.4), mats.dust(amount=.2, color=SAL), mats.dirt(amount=.5, dist=.02)])


def lona_color(n, color, group='main', sal=.25):
    def f(nb, st):
        d = nb.bw(nb.tex('rough_linen', 'diff', .30, 'duv'))
        v = nb.mr(d, .1, .7, .84, 1.07, clamp=False)
        st.col = nb.cmul(st.col, nb.comb(v, v, v))
        n_, _ = nb.noise(scale=6, detail=6, rough=.65)
        st.col = nb.mixc(nb.mul(nb.mr(n_, .50, .80), sal), st.col, nb.cmul(st.col, (.74, .71, .64)))
        w, _ = nb.noise(M.GRANO(3.0, 9)(nb), scale=1, detail=2, distortion=.7)
        st.h = nb.add(st.h, nb.add(nb.mul(d, .12), nb.mul(w, .7)))
    return mats.smart(n, color, .86, 0, var=.05, bevel=0, bump_dist=.0035, group=group, layers=[f, mats.dirt(amount=.35, dist=.04, color=(.25, .21, .15))])


def plastico(n, color, group='main', rough=.44, sol=.5, arana=.5, barro=.18, extra=()):
    """Plástico o resina al sol: mate por arriba, rayado, con arena en los rincones."""
    return mats.smart(n, color, rough, 0, var=.06, micro=.10, micro_scale=600, bevel=.005, bump_dist=.0012, group=group, layers=[
        mats.fade(amount=sol, lighten=.16, desat=.25), mats.scratches(color=tuple(min(1, c * 1.4 + .05) for c in color), amount=arana, rough=.66, metal=0, scale=2.4, stretch=(1, 1, 26)),
        *extra, mats.streaks(color=tuple(c * .55 for c in color), amount=.30, rough=.6), mats.dirt(amount=.6, dist=.06, color=(.16, .13, .095)), *arena(barro, .7)])


# ------------------------------------------------------------------------------------------------------------------ vistas de trabajo
def suelo_arena(z=0.0):
    m = mats.smart('suelo_vista', (.46, .36, .23), .95, 0, var=.10, micro=1.0, micro_scale=55, bevel=0, bump_dist=.006)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
    o = core.obj_from_bmesh('suelo_vista', bm, m)
    o.location.z = z
    return o


def caras():
    """Material de repaso: gris lo que mira bien, rojo lo que se ve por detrás (en el motor saldría negro o no saldría)."""
    m = bpy.data.materials.new('caras')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    g, l, e, o = (t.nodes.new('ShaderNode' + k) for k in ('NewGeometry', 'LayerWeight', 'Emission', 'OutputMaterial'))
    x = t.nodes.new('ShaderNodeMix')
    x.data_type = 'RGBA'
    r = t.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (.75, .78, .8, 1), (.12, .14, .2, 1)
    t.links.new(l.outputs['Facing'], r.inputs[0])
    t.links.new(g.outputs['Backfacing'], x.inputs[0])
    t.links.new(r.outputs[0], x.inputs[6])
    x.inputs[7].default_value = (1, 0, 0, 1)
    t.links.new(x.outputs[2], e.inputs[0])
    t.links.new(e.outputs[0], o.inputs[0])
    return m


def vistas(lam, objs):
    """Una imagen por objeto con sus materiales sin hornear, al sol de las 10:45."""
    sal = TALLER + '/vistas'
    os.makedirs(sal, exist_ok=True)
    render.world(strength=.55, sun_az=250)
    s = render.sun(250, 34, 4.6, (1.0, .93, .82), .5)
    s.name = 'sol'
    suelo_arena()
    res = (1100, 760)
    render.setup_render(res, 24 if '--rapido' in ARGS else 40, .1)
    if '--caras' in ARGS:
        v2 = caras()
        for ob, _ in objs.values():
            for i in range(len(ob.material_slots)):
                ob.material_slots[i].material = v2
    for nom, (ob, v) in objs.items():
        for o in bpy.context.scene.objects:
            if o.type == 'MESH':
                o.hide_render = o.name != 'suelo_vista' and o is not ob
        mn, mx = core.world_bounds([ob])
        for i, (az, el, lente, k) in enumerate(v):
            c = render.camera(mn, mx, az=az, elev=el, lens=lente, margin=k, res=res)
            render.render_to(f'{sal}/{nom}{"_" + str(i) if i else ""}.png')
            bpy.data.objects.remove(c)
        print('[vista]', nom, flush=True)


# ------------------------------------------------------------------------------------------------------------------ salida
SUF = {'main': '', 'paint': '_paint', 'luz': '_luz'}


def hornea(lam, piezas):
    ob = M.atlas(piezas, lam + '_horno')
    png = {k: f'{OBRA}/{lam}/{lam}_{k}.png' for k in ('basecolor', 'normal', 'orm')}
    if not ('--sin-horno' in ARGS and all(map(os.path.exists, png.values()))):
        h = core.duplicate(ob, lam + '_solo_horno')
        rap = '--rapido' in ARGS
        bake.bake(h, lam, LADO, ao_dist=.35, samples_ao=24 if rap else 64, samples_emit=8 if rap else 16, samples_nrm=8 if rap else 16, ao_in_base=.25, out_dir=f'{OBRA}/{lam}')
        core.delete(h)
    os.makedirs(SALIDA, exist_ok=True)
    subprocess.run(['python3', '-P', '-c', 'import sys, os; from PIL import Image\nfor a, b, q in zip(*[iter(sys.argv[1:])] * 3):\n im = Image.open(a).convert("RGB"); im.save(b + ".tmp~", "WEBP", quality=int(q), method=6); os.replace(b + ".tmp~", b); '
                    'print("[playa]", os.path.basename(b), im.size, os.path.getsize(b) // 1024, "KB", flush=True)']
                   + [v for k, n, q in (('basecolor', 'color', 92), ('normal', 'normal', 91), ('orm', 'orm', 86)) for v in (png[k], f'{SALIDA}/{lam}_{n}.webp', str(q))], check=True)
    return ob


def comprime(fichas):
    """Geometría con meshopt, en su sitio, y el peso bueno a la ficha: un cuarto de la descarga."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['node', os.path.join(AQUI, '..', '..', 'world', 'miami_platja', 'plantas', 'comprime.mjs'), d, *[f'{SALIDA}/{f["file"]}' for f in fichas.values()]], check=True, stdout=subprocess.DEVNULL)
        for f in fichas.values():
            ruta = f'{SALIDA}/{f["file"]}'
            with open(f'{d}/{f["file"]}', 'rb') as a, open(ruta + '.tmp~', 'wb') as b:
                b.write(a.read())
            os.replace(ruta + '.tmp~', ruta)
            f['sizeKB'] = round(os.path.getsize(ruta) / 1024)


def reparte(lam, D, ob, cols):
    simple = {g: bpy.data.materials.new(lam + s) for g, s in SUF.items()}
    orden = list(SUF)
    gr = [s.material.get('bake_group', 'main') if s.material.get('bake_group') in SUF else 'main' for s in ob.material_slots]
    idx = [orden.index(gr[p.material_index]) for p in ob.data.polygons]
    ob.data.materials.clear()
    for g in orden:
        ob.data.materials.append(simple[g])
    ob.data.polygons.foreach_set('material_index', idx)
    fichas = {}
    for i, (nom, d) in enumerate(D.items()):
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
        for k, v in dict(prop=nom, surface=d['surface'], category=d['category'], pivot='origin', lod_dist=d1, lod2_dist=d2, texture_size=LADO).items():
            raiz[k] = v
        col = cols[nom]
        if col:
            for o in [o for o in bpy.data.objects if o is not col and o.name == 'COL']:          # si queda otro con ese nombre, Blender le pone «COL.001» a este y el motor no lo encuentra
                o.name = 'pendiente'
            col.name, col.data.name = 'COL', nom + '_COL'
            assert col.name == 'COL', col.name
            col['collider'] = True
            hijos.append(col)
        for o in hijos:
            o.parent = raiz
            o['surface'] = d['surface']
        core.select_only([raiz] + hijos, raiz)
        tmp, ruta = f'{OBRA}/{nom}.glb', f'{SALIDA}/{nom}.glb'
        bpy.ops.export_scene.gltf(filepath=tmp, use_selection=True, export_extras=True, export_yup=True, export_apply=False, export_image_format='NONE', export_tangents=True,
                                  export_materials='EXPORT', export_cameras=False, export_lights=False, export_animations=False, export_morph=False, export_skins=False)
        M.ATLAS = lam
        M.parchea(tmp, [1.0, .9, .75])
        with open(tmp, 'rb') as f, open(ruta + '.tmp~', 'wb') as g:
            g.write(f.read())
        os.replace(ruta + '.tmp~', ruta)
        os.remove(tmp)
        mn, mx = core.world_bounds([hijos[0]])
        t = [core.tri_count(o) for o in hijos[:3]]
        ms = [m.name.split('.')[0] for m in hijos[0].data.materials]
        fichas[nom] = dict(id=nom, file=nom + '.glb', node=nom, size=[round(mx.x - mn.x, 3), round(mx.z - mn.z, 3), round(mx.y - mn.y, 3)], tris=t[0], sizeKB=round(os.path.getsize(ruta) / 1024),
                           surface=d['surface'], category=d['category'], collider='mesh' if col else None, colliderNode='COL' if col else None, lod1=f'{nom}_LOD1', lod1Tris=t[1], lod2Tris=t[2],
                           materials=ms, pivot='origin', notes=d['notas'], **d['extra'])
        print(f'[playa] {nom}.glb {t} {fichas[nom]["sizeKB"]} KB {fichas[nom]["size"]} {ms}', flush=True)
        for o in hijos:
            o.name = f'{nom}_{o.name}' if o.name == 'COL' else o.name
        core.delete(hijos + [raiz])
    comprime(fichas)
    ruta = f'{SALIDA}/props_manifest.mas.P.json'
    todo = {}
    if os.path.exists(ruta):
        with open(ruta) as f:
            todo = json.load(f)['props']
    todo.update(fichas)
    with open(ruta + '.tmp~', 'w') as f:
        json.dump(dict(props=dict(sorted(todo.items()))), f, indent=1, ensure_ascii=False)
    os.replace(ruta + '.tmp~', ruta)


def lamina(lam):
    core.reset()
    M._M.clear()
    mats._img_cache.clear()
    core.WORK = OBRA
    M.LADO = LADO
    D, piezas, cols, sueltas = LAMINAS[lam], [], {}, {}
    solo = ARGS[ARGS.index('--solo') + 1].split(',') if '--solo' in ARGS else None
    ver = '--vistas' in ARGS
    for i, (nom, d) in enumerate(D.items()):
        if ver and solo and nom not in solo:
            continue
        antes = set(bpy.context.scene.objects)
        P, col = d['fn']()
        P = [p for p in P if p is not None]
        vivos = set(P) | {col}
        core.delete([o for o in bpy.context.scene.objects if o not in antes and o not in vivos])        # moldes y piezas de paso
        for p in P:
            M.numera(p, i, p.get('fino', 0))
            core.translate_mesh(p, (M.PASO * i, 0, 0))
        mn, mx = core.world_bounds(P)
        d['tris0'] = sum(core.tri_count(p) for p in P)
        print(f'[playa] {nom}: {d["tris0"]} triángulos, {mx.x - mn.x:.2f} × {mx.y - mn.y:.2f} × {mx.z:.2f} m (base {mn.z:.3f})', flush=True)
        if col:
            col.hide_render = True
        cols[nom] = col
        if ver:
            sueltas[nom] = (core.join(P, nom), d['extra'].get('vistas') or [(235, 14, 45, 1.06), (70, 22, 45, 1.06)])
        piezas += P
    if '--nada' in ARGS:
        return
    for d in D.values():
        d['extra'].pop('vistas', None)
    if ver:
        return vistas(lam, sueltas)
    ob = hornea(lam, piezas)
    reparte(lam, D, ob, cols)


def main():
    for m in ('costa_playa_duro', 'costa_playa_barcas', 'costa_playa_tela'):
        try:
            __import__(m)
        except ModuleNotFoundError as e:
            if e.name != m:
                raise
    for a in [a for a in ARGS if a in LAMINAS] or list(LAMINAS):
        lamina(a)


if __name__ == '__main__':
    sys.modules['costa_playa'] = sys.modules['__main__']
    main()
