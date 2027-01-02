"""Rejilla de luz indirecta de un mapa: lo que alumbra a todo lo que NO lleva luz horneada (coches, árboles, soldados, arma).

En cada punto de una rejilla se hornea la irradiancia (cielo + rebotes del sol, sin el sol directo, que va en tiempo real) que
llega desde seis direcciones, con la misma escena, el mismo cielo y las mismas unidades que el lightmap (bake.py). De las seis
sale, por canal, E(n) = H·(1 − ny²) + V·ny² + A·n (H: media de las cuatro horizontales; V: media de arriba y abajo; A: semidiferencia por
eje), exacta hacia arriba y hacia abajo: con un armónico de orden 1 a secas el techo de un coche recogía la luz de las fachadas de los
lados. El motor la interpola en el sitio de cada objeto (src/render/LightGrid.js). Así la panza de un coche recibe el rebote del suelo soleado y el soldado que entra en un bar se apaga
con las paredes.

Dos formas de usarlo:
  * dentro del horneado normal: bake.run llama a bake_grid() y la entrada va en bake.grid del JSON del mapa;
  * suelto, para un mapa ya horneado (rehace la geometría, tarda un par de minutos y cabe en CPU):
      blender -b --factory-startup -P tools/world/blender/lightgrid.py -- --map calle_del_sol [--level lvl.level] [--cpu]
              [--samples 256] [--out dir]
    escribe <map>_grid.bin y añade bake.grid al <map>.json que haya en --out.

Rejilla: `cell` metros en planta y 7 capas por encima del suelo, juntas abajo y separadas arriba (ALTURAS). La cota del suelo sale
de `level.altura(x, z)` si el generador la tiene (mapas en cuesta) y si no es 0. Los puntos que caen dentro de un muro o de un
edificio cerrado se rellenan con sus vecinos buenos.

Fichero (<map>_grid.bin): por punto, en orden capa → z → x, 15 bytes: H y V en log2 (3 + 3 × uint8, como lmencode: E = 2^(c/255·15 − 12))
y A (9 × uint8, −1..1, eje x·RGB, y·RGB, z·RGB en coordenadas del juego; x y z relativos a H, y relativo a V). Detrás, la cota del suelo: nz × nx int16 en centímetros.
"""
import json
import math
import os
import sys
import time

import numpy as np

ALTURA_C, ALTURA_D, ALTURA_R, CAPAS = 2.2, 1.95, 1.4, 7   # h(k) = C·R^k − D → 0,25 1,13 2,36 4,09 6,50 9,88 14,6 m
LOG_MIN, LOG_STOPS = -12.0, 15.0
# direcciones en coordenadas del juego: +x −x +y −y +z −z
DIRS = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)


def alturas():
    return [ALTURA_C * ALTURA_R ** k - ALTURA_D for k in range(CAPAS)]


def log(*a):
    print('[grid]', *a, flush=True)


def plan(play, ground=None, cell=None, margin=6.0):
    """Medidas de la rejilla y cota del suelo de cada columna."""
    x0, z0, x1, z1 = play['x0'] - margin, play['z0'] - margin, play['x1'] + margin, play['z1'] + margin
    if cell is None:
        cell = max(1.0, round(math.sqrt((x1 - x0) * (z1 - z0) / 14000.0) * 4) / 4)
    nx, nz = int(math.ceil((x1 - x0) / cell)) + 1, int(math.ceil((z1 - z0) / cell)) + 1
    base = np.zeros((nz, nx))
    if ground:
        for j in range(nz):
            for i in range(nx):
                h = ground(x0 + i * cell, z0 + j * cell)
                base[j, i] = 0.0 if h is None or not math.isfinite(h) else h
    return dict(x0=x0, z0=z0, cell=cell, nx=nx, nz=nz, base=base)


def points(g):
    """Puntos de la rejilla (capa, z, x, 3) en coordenadas del juego."""
    hs = alturas()
    P = np.empty((len(hs), g['nz'], g['nx'], 3))
    P[..., 0] = g['x0'] + np.arange(g['nx']) * g['cell']
    P[..., 2] = (g['z0'] + np.arange(g['nz']) * g['cell'])[:, None]
    for k, h in enumerate(hs):
        P[k, ..., 1] = g['base'] + h
    return P


def probe_mesh(P, size):
    """Un triángulo de 2 cm por punto y dirección; cada uno ocupa un texel de una imagen de size × size."""
    import bpy
    p = P.reshape(-1, 3)
    n = len(p)
    r = 0.01
    verts = np.empty((n, 6, 3, 3))
    for d, D in enumerate(DIRS):
        a = np.array((0, 1, 0)) if abs(D[1]) < 0.5 else np.array((1, 0, 0))
        t = np.cross(a, D)
        b = np.cross(D, t)            # t × b = D: antihorario visto desde fuera
        for k, (u, v) in enumerate(((-1.0, -0.6), (1.0, -0.6), (0.0, 1.2))):
            verts[:, d, k] = p + D * 0.002 + (t * u + b * v) * r
    v = verts.reshape(-1, 3)
    co = np.stack([v[:, 0], -v[:, 2], v[:, 1]], -1)      # juego (x, y, z) -> Blender (x, -z, y)
    nt = n * 6
    me = bpy.data.meshes.new('kit_grid')
    me.vertices.add(nt * 3)
    me.vertices.foreach_set('co', co.ravel())
    me.loops.add(nt * 3)
    me.loops.foreach_set('vertex_index', np.arange(nt * 3))
    me.polygons.add(nt)
    me.polygons.foreach_set('loop_start', np.arange(nt) * 3)
    t = np.arange(nt)
    px, py = t % size, t // size
    uv = np.empty((nt, 3, 2))
    for k, (u, w) in enumerate(((0.05, 0.1), (0.95, 0.1), (0.5, 0.98))):
        uv[:, k, 0] = (px + u) / size
        uv[:, k, 1] = (py + w) / size
    lay = me.uv_layers.new(name='LM')
    lay.data.foreach_set('uv', uv.ravel())
    me.update(calc_edges=True)
    m = bpy.data.materials.new('bake_grid_white')
    m.use_nodes = True
    me.materials.append(m)
    ob = bpy.data.objects.new('kit_grid', me)
    bpy.context.scene.collection.objects.link(ob)
    for k in ('visible_camera', 'visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_shadow', 'visible_volume_scatter'):
        setattr(ob, k, False)
    return ob


def inside(P, skip=()):
    """Puntos que no valen: enterrados o dentro de un edificio cerrado (la mayoría de sus rayos dan en el revés de una cara)."""
    import bpy
    from mathutils import Vector
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    dirs = []
    for i in range(14):                       # espiral de Fibonacci: 14 rayos repartidos
        y = 1 - 2 * (i + 0.5) / 14
        r, a = math.sqrt(1 - y * y), i * 2.399963
        dirs.append(Vector((r * math.cos(a), r * math.sin(a), y)))
    p = P.reshape(-1, 3)
    bad = np.zeros(len(p), bool)
    for i, (x, y, z) in enumerate(p):
        o = Vector((x, -z, y))
        back = hits = 0
        for d in dirs:
            ok, _, nrm, _, ob, _ = sc.ray_cast(dg, o, d, distance=60.0)
            if ok and ob.get('mat') not in skip:
                hits += 1
                back += nrm.dot(d) > 0
        bad[i] = back >= 4 and back > hits * 0.34
    return bad.reshape(P.shape[:3])


def fill(E, bad):
    """Rellena los puntos malos con la media de los vecinos buenos (primero la misma capa), hasta que no queda ninguno."""
    E = E.copy()
    good = ~bad
    w0 = {(0, 0, 1): 1, (0, 0, -1): 1, (0, 1, 0): 1, (0, -1, 0): 1, (0, 1, 1): .5, (0, 1, -1): .5, (0, -1, 1): .5, (0, -1, -1): .5,
          (1, 0, 0): .25, (-1, 0, 0): .25}
    for _ in range(400):
        if good.all() or not good.any():
            break
        acc, W = np.zeros_like(E), np.zeros(good.shape)
        for (dk, dj, di), w in w0.items():
            src = [slice(max(0, -s), n - max(0, s)) for s, n in zip((dk, dj, di), good.shape)]
            dst = [slice(max(0, s), n - max(0, -s)) for s, n in zip((dk, dj, di), good.shape)]
            g = good[tuple(src)] * w
            acc[tuple(dst)] += E[tuple(src)] * g[..., None, None]
            W[tuple(dst)] += g
        new = ~good & (W > 0)
        E[new] = acc[new] / W[new][:, None, None]
        good |= new
    return E


def encode(E):
    """E (capa, z, x, 6, 3) -> bytes del fichero (ver arriba)."""
    H = np.maximum(E[..., [0, 1, 4, 5], :].mean(3), 2.0 ** LOG_MIN)
    V = np.maximum(E[..., [2, 3], :].mean(3), 2.0 ** LOG_MIN)
    A = (E[..., 0::2, :] - E[..., 1::2, :]) * 0.5                                  # (…, eje, RGB)
    A = A / np.stack([H, V, H], 3)
    c0 = np.clip(np.round((np.log2(np.concatenate([H, V], -1)) - LOG_MIN) / LOG_STOPS * 255), 0, 255)
    c1 = np.clip(np.round((np.clip(A, -1, 1) * 0.5 + 0.5) * 255), 0, 255)
    return np.concatenate([c0, c1.reshape(c1.shape[:3] + (9,))], -1).astype(np.uint8)


def bake_grid(root, map_id, out_dir, play, sun, practical=(), ground=None, samples=256, cell=None):
    """Hornea la rejilla en la escena ya preparada (cielo, sol, luces y suelo oscuro puestos) y devuelve la entrada bake.grid."""
    import bpy
    import bake
    t0 = time.time()
    g = plan(play, ground, cell)
    P = points(g)
    n = P[..., 0].size
    size = int(math.ceil(math.sqrt(n * 6)))
    # la rejilla no ve los coches ni las plantas del kit: son ellos los que la leen, y cada uno se taparía a sí mismo
    kit = [o for o in bpy.context.scene.objects if o.name.startswith('kit_') and o.name != 'kit_ground_occluder']
    was = [(o, o.hide_render, o.hide_viewport) for o in kit]
    for o in kit:
        o.hide_render = o.hide_viewport = True
    ligeros = ('decals', 'alb_calcas', 'mp_calcas', 'mp_pintadas', 'mp_pinaza', 'mp_pintura', 'mp_pintura_tactica', 'water', 'emit', 'foliage', 'netting')
    if bake.horneadas(practical):                 # y lo que deja pasar la luz: bajo una lona se está dentro, pero no enterrado
        ligeros += ('mp_calcas', 'mp_pintura', 'mp_vidrio', 'mp_luz', 'shopglass', 'mp_lona', 'mp_esfera_lona')
    bad = inside(P, skip=ligeros)
    log(f'{g["nx"]} x {g["nz"]} x {CAPAS} puntos cada {g["cell"]} m, {bad.mean() * 100:.0f} % dentro de muros, {time.time() - t0:.0f} s')
    ob = probe_mesh(P, size)
    img = bpy.data.images.new('grid_bake', size, size, float_buffer=True, alpha=True)
    bk = bpy.context.scene.render.bake
    margin, bk.margin = bk.margin, 0
    bake.set_bake_image([ob], img)
    sun.hide_render = False
    for o in practical:
        o.hide_render = False                     # cuentan en el rebote
    bake.bake_pass([ob], False, True, 'IMAGE_TEXTURES', samples)
    ind = bake.image_array(img).reshape(-1, 4)[:n * 6, :3].copy()
    sun.hide_render = True
    for o in practical:
        o.hide_render = True
    bake.bake_pass([ob], True, False, 'IMAGE_TEXTURES', max(64, samples // 2))
    sky = bake.image_array(img).reshape(-1, 4)[:n * 6, :3].copy()
    if bake.horneadas(practical):                 # mapas de noche: la directa de farolas, rótulos y bombillas también va aquí
        with bake.SoloLamparas(bpy.context.scene, sun, practical):
            bake.bake_pass([ob], True, False, 'IMAGE_TEXTURES', samples)
        sky += np.minimum(bake.image_array(img).reshape(-1, 4)[:n * 6, :3], 16.0 / math.pi)
    sun.hide_render = False
    for o in practical:
        o.hide_render = False
    bk.margin = margin
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.images.remove(img)
    for o, r, v in was:
        o.hide_render, o.hide_viewport = r, v
    E = (math.pi * (ind + sky)).reshape(P.shape[:3] + (6, 3))
    bad |= E.sum((-1, -2)) < 1e-3                 # huecos cerrados que el recuento de rayos da por buenos
    E = np.maximum(fill(E, bad), 0.0)
    ok = E[~bad]
    up, down = ok[:, 2].mean(1), ok[:, 3].mean(1)
    log(f'E hacia arriba p10/p50/p90 {np.percentile(up, 10):.3f}/{np.percentile(up, 50):.3f}/{np.percentile(up, 90):.3f}, '
        f'hacia abajo {np.percentile(down, 10):.3f}/{np.percentile(down, 50):.3f}/{np.percentile(down, 90):.3f}')
    name = f'{map_id}_grid.bin'
    with open(os.path.join(out_dir, name), 'wb') as f:
        f.write(encode(E).tobytes())
        f.write(np.clip(np.round(g['base'] * 100), -32767, 32767).astype('<i2').tobytes())
    try:
        cache = os.path.join(root, 'tools', 'world', '_cache', 'build', map_id)
        os.makedirs(cache, exist_ok=True)
        np.savez_compressed(os.path.join(cache, 'grid.npz'), E=E.astype(np.float16), bad=bad)
    except Exception as e:   # noqa: BLE001
        log(f'sin copia en la caché: {e}')
    log(f'{name}: {os.path.getsize(os.path.join(out_dir, name)) / 1e6:.2f} MB en {time.time() - t0:.0f} s')
    return dict(file=name, x0=round(g['x0'], 3), z0=round(g['z0'], 3), cell=g['cell'], nx=g['nx'], nz=g['nz'], ny=CAPAS,
                hC=ALTURA_C, hD=ALTURA_D, hR=ALTURA_R, logMin=LOG_MIN, logStops=LOG_STOPS)


def main():
    import importlib
    import bpy
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.path.dirname(here)):
        if p not in sys.path:
            sys.path.insert(0, p)
    import bake
    import build_map as bm
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d     # noqa: E731
    map_id, out = opt('--map', bm.MAP_ID), opt('--out', bm.OUT_DIR)
    path = os.path.join(out, f'{map_id}.json')
    json.load(open(path))                                      # si no hay mapa publicado, mejor saberlo antes de hornear
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm.level = level = importlib.import_module(opt('--level', 'lvl.level'))
    B, ctx, _ = level.build(None)
    mats = json.load(open(os.path.join(bm.ROOT, 'public', 'assets', 'env', 'textures', 'materials.json')))
    objs = bm.build_scene(B, mats.get('materials', mats))
    log(f'escena: {len(objs)} objetos, {B.tri_count} triángulos en {time.time() - t0:.0f} s')
    sc = bpy.context.scene
    bake.setup_cycles(sc, dict(bake.QUALITY['full'], cpu='--cpu' in argv))
    sun, practical, LY = bake.setup_light(sc, objs, bm.ROOT, map_id, getattr(ctx, 'lights', []), opt('--level', 'lvl.level'))
    entry = bake_grid(bm.ROOT, map_id, out, LY.PLAY, sun, practical, getattr(level, 'altura', None), int(opt('--samples', '256')))
    data = json.load(open(path))                               # otra vez: puede haberse publicado otro mientras tanto
    data.setdefault('bake', {})['grid'] = entry
    with open(path + '.tmp', 'w') as f:
        json.dump(data, f, separators=(',', ':'))
    os.replace(path + '.tmp', path)
    log(f'bake.grid en {path}; total {time.time() - t0:.0f} s')


if __name__ == '__main__':
    main()
