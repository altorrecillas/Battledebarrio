#!/usr/bin/env python3
"""Impostores de los árboles y arbustos del kit: atlas de vistas para dibujarlos de lejos con dos triángulos.

Dos pasos (el segundo no necesita Blender):

    bash gpu.sh blender -P tools/blender/env/impostores.py -- [ids…]     # 1. vistas: _work/impostores/<id>.npz
    python3 tools/blender/env/impostores.py                              # 2. atlas:  public/assets/env/impostors/

Qué se guarda de cada planta (del GLB publicado, su LOD0. Hay que repetirlo si cambia el modelo)
  AZ acimuts × 3 alturas de cámara (EL, grados), en ortográfica, alrededor del centro de su caja. Por vista:
  · color sin luz (sRGB) y cobertura en alfa. El color es EXACTAMENTE el que calcula src/world/foliage.js para la hoja (verde
    natural, variación por racimo) menos lo que depende del sitio (tinte por ejemplar y manchas de tono: las pone el juego);
  · normal doblada de la copa con el relieve de la hoja, vista desde esa cámara y llevada al lado visible como en foliage.js. Dos canales: z = √(1−x²−y²);
  · oclusión de la copa y fondo (distancia al plano que pasa por el centro), a la mitad de resolución como la normal.
  Las hojas se leen a su tamaño, con el umbral 0,5: el horno promedia y sale la cobertura de verdad.

Atlas (página) = <pagina>_color.webp (RGBA), _normal.webp y _aux.webp (R oclusión, G fondo); lado múltiplo de 8 para que casen los
bloques de compresión. El color se extiende fuera del alfa (sin halos). impostores.json lleva la posición de cada bloque y la
geometría; `cob` es lo que hay que multiplicar el alfa en cada mipmap para que, con umbral 0,5, la planta conserve su cobertura.
Lo lee src/world/impostors.js. Formato en docs/assets/PROPS.md §4d.

Otros grupos de plantas, con su página y su ficha aparte (no tocan lo de arriba): `--grupo costa` en los dos pasos. Sus carpetas
de entrada y salida salen de MP_SALIDA (props) y MP_IMPOSTORES; la ficha es impostores.mas.plantas.json, que se suma a la general.
"""
import json
import math
import os
import shutil
import struct
import sys
import tempfile

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, '..', '..', '..'))
PROPS = os.path.join(RAIZ, 'public', 'assets', 'env', 'props')
SALIDA = os.path.join(RAIZ, 'public', 'assets', 'env', 'impostors')
OBRA = os.path.join(AQUI, '_work', 'impostores')

AZ = 12
EL = (0.0, 18.0, 36.0)          # a intervalos iguales (impostors.js cuenta con ello)
TEX = 1024                     # lado al que se leen las texturas del kit: la hoja entera, sin mipmap, con su recorte de verdad
MARGEN = 6                     # px libres a cada lado de una vista
# id: (página, píxeles por metro). A 1080p y 80° de campo, una planta a d metros ocupa 643 / d píxeles por metro
PLANTAS = {
    'olive_tree_01': ('campo', 29), 'olive_tree_02': ('campo', 30), 'almond_tree_01': ('campo', 29), 'almond_tree_02': ('campo', 30),
    'fig_tree_01': ('campo', 27), 'mulberry_tree_01': ('campo', 25), 'pine_tree_01': ('campo', 21), 'pine_tree_02': ('campo', 23),
    'plaza_tree_01': ('campo', 29), 'plaza_tree_02': ('campo', 30),
    'prickly_pear_01': ('campo', 36), 'agave_01': ('campo', 34), 'agave_02': ('campo', 27),
    'dry_shrub_01': ('campo', 54), 'dry_shrub_02': ('campo', 66), 'esparto_01': ('campo', 54),
    'orange_tree_01': ('citricos', 32), 'orange_tree_02': ('citricos', 32), 'orange_tree_03': ('citricos', 34),
}
# albedo de cada especie de hoja: SPECIES en src/world/foliage.js
NORMAL = {'citrus': 0.6, 'olive': 0.45, 'almond': 0.5, 'fig': 0.6, 'mulberry': 0.6, 'pine': 0.4, 'plaza': 0.5, 'scrub': 0.4, 'esparto': 0.3}   # y su normalScale
ALBEDO = {'citrus': 0.92, 'olive': 1.0, 'almond': 1.0, 'fig': 0.95, 'mulberry': 0.95, 'pine': 1.0, 'plaza': 1.0, 'scrub': 1.0, 'esparto': 1.0}


# brillo medido en el juego, planta de verdad / impostor, a la distancia del cambio y con el sol en todas las posiciones
BRILLO = {'almond_tree_01': 0.98, 'almond_tree_02': 1.13, 'fig_tree_01': 0.9, 'mulberry_tree_01': 0.89, 'olive_tree_01': 0.92, 'olive_tree_02': 0.97,
          'pine_tree_01': 0.81, 'pine_tree_02': 0.84, 'plaza_tree_01': 0.96, 'plaza_tree_02': 1.02, 'prickly_pear_01': 0.84, 'agave_01': 0.93,
          'agave_02': 1.02, 'dry_shrub_01': 0.84, 'esparto_01': 0.69, 'dry_shrub_02': 0.93,
          'orange_tree_01': 0.88, 'orange_tree_02': 0.88, 'orange_tree_03': 0.88,
          'mp_chopo_01': 1.02, 'mp_palmera_canaria': 1.07, 'mp_platano_joven': 1.02, 'mp_adelfa': 0.9}
# grupos aparte: {grupo: (plantas, ficha)}. Lo propio de cada hoja (albedo, relieve…) lo trae el material en extras.follaje
GRUPOS = {
    'costa': ({'mp_pino_01': ('costa', 20), 'mp_pino_02': ('costa', 20), 'mp_chopo_01': ('costa', 18), 'mp_palmera_canaria': ('costa', 20), 'mp_platano_joven': ('costa', 25),
               'mp_adelfa': ('costa', 30)}, 'impostores.mas.plantas.json'),
}
FICHA = 'impostores.json'
FRUTA = 1.35                   # la naranja mide 2 px en el atlas y se apaga al mezclarse con las hojas de alrededor


def elige_grupo(argv):
    """quita `--grupo X` de argv y pone sus plantas y carpetas en lugar de las del kit."""
    global PLANTAS, PROPS, SALIDA, FICHA
    if '--grupo' not in argv:
        return argv
    i = argv.index('--grupo')
    PLANTAS, FICHA = GRUPOS[argv[i + 1]]
    corte = os.environ.get('MP_CORTE', os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte'))
    PROPS = os.environ.get('MP_SALIDA', os.path.join(corte, 'borrador', 'assets', 'env', 'props'))
    SALIDA = os.environ.get('MP_IMPOSTORES', os.path.join(os.path.dirname(PROPS), 'impostors'))
    return argv[:i] + argv[i + 2:]


def base_vista(az, el):
    """derecha, arriba y hacia la cámara (ejes glTF) de la vista en acimut az (0 = +Z, 90° = +X) y altura el, en radianes."""
    ca, sa, ce, se = math.cos(az), math.sin(az), math.cos(el), math.sin(el)
    return np.array(((ca, 0, -sa), (-se * sa, ce, -se * ca), (sa * ce, se, ca * ce)))


def a_lineal(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def a_srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-8) ** (1 / 2.4) - 0.055)


# ------------------------------------------------------------------------------------------------------------- 1. vistas (Blender)
class Glb:
    TIPO = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

    def __init__(self, ruta):
        b = open(ruta, 'rb').read()
        n = struct.unpack('<I', b[12:16])[0]
        self.j, self.b = json.loads(b[20:20 + n]), b[28 + n:]
        self.dir = os.path.dirname(ruta)

    def acc(self, i):
        a = self.j['accessors'][i]
        v = self.j['bufferViews'][a['bufferView']]
        t, c = np.dtype(self.TIPO[a['componentType']]), self.NC[a['type']]
        o, paso = v.get('byteOffset', 0) + a.get('byteOffset', 0), v.get('byteStride') or c * t.itemsize
        q = np.frombuffer(self.b, np.uint8, paso * (a['count'] - 1) + c * t.itemsize, o)
        q = np.lib.stride_tricks.as_strided(q, (a['count'], c * t.itemsize), (paso, 1)).copy().view(t).reshape(-1, c)
        return q.astype(np.float32) / np.iinfo(t).max if a.get('normalized') else q

    def imagen(self, tex):
        t = self.j['textures'][tex]
        i = self.j['images'][t.get('extensions', {}).get('EXT_texture_webp', t).get('source', t.get('source'))]
        if 'uri' in i:                                          # atlas compartido, fuera del GLB
            return open(os.path.join(self.dir, i['uri']), 'rb').read(), i['mimeType'].split('/')[1]
        v = self.j['bufferViews'][i['bufferView']]
        o = v.get('byteOffset', 0)
        return self.b[o:o + v['byteLength']], i['mimeType'].split('/')[1]


def lee_imagen(bpy, glb, tex, tmp):
    """textura del GLB como matriz de reales (v hacia arriba), al tamaño original."""
    datos, ext = glb.imagen(tex)
    ruta = os.path.join(tmp, f't{tex}.{ext}')
    with open(ruta, 'wb') as f:
        f.write(datos)
    im = bpy.data.images.load(ruta)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)


def reduce(a, k):
    h, w = a.shape[:2]
    return a.reshape(h // k, k, w // k, k, -1).mean((1, 3)) if k > 1 else a


def vistas(ids):
    import bpy
    sys.path.insert(0, AQUI)
    from lib import core
    os.makedirs(OBRA, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='impostores_')
    for pid in ids:
        una_planta(bpy, core, pid, tmp)
    shutil.rmtree(tmp, ignore_errors=True)


def una_planta(bpy, core, pid, tmp):
    glb = Glb(os.path.join(PROPS, pid + '.glb'))
    core.reset()
    core.setup_cycles(96)
    sc = bpy.context.scene
    J = glb.j
    raiz = next(n for n in J['nodes'] if n.get('name') == pid)
    especie = raiz.get('extras', {}).get('foliage')
    lod = next(n for n in J['nodes'] if n.get('name') == pid + '_LOD0')
    partes = []
    for p in J['meshes'][lod['mesh']]['primitives']:
        A = p['attributes']
        mat = J['materials'][p['material']]
        partes.append(dict(P=glb.acc(A['POSITION']), N=glb.acc(A['NORMAL']), T=glb.acc(A['TEXCOORD_0']),
                           V=glb.acc(A['_VEG']) if '_VEG' in A else None, I=glb.acc(p['indices']).reshape(-1, 3).astype(np.int64),
                           hoja='foliage' in mat.get('extras', {}), mat=mat))
    todo = np.concatenate([q['P'] for q in partes])

    # ---------------- encuadre
    B = [[base_vista(2 * math.pi * k / AZ, math.radians(e)) for k in range(AZ)] for e in EL]
    C = (todo.min(0) + todo.max(0)) / 2
    ppm = PLANTAS[pid][1]
    q = todo - C
    hw = max(np.abs(q @ b[0]).max() for f in B for b in f)
    alto = [(min((q @ b[1]).min() for b in f), max((q @ b[1]).max() for b in f)) for f in B]
    dr = float(max(np.abs(q @ b[2]).max() for f in B for b in f))
    px = lambda m: int(math.ceil((m * ppm + 2 * MARGEN) / 8) * 8)
    tw, th = px(2 * hw), [px(b - a) for a, b in alto]

    # ---------------- materiales: emisión con la salida que toque (0 color, 1 normal, 2 oclusión y fondo)
    mats = []
    for q_ in partes:
        mats.append(material(bpy, glb, q_, especie, dr, tmp))
        me = bpy.data.meshes.new('m')
        me.vertices.add(len(q_['P']))
        me.vertices.foreach_set('co', (q_['P'] - C).astype(np.float32).ravel())
        t = q_['I']
        me.loops.add(t.size)
        me.loops.foreach_set('vertex_index', t.ravel().astype(np.int32))
        me.polygons.add(len(t))
        me.polygons.foreach_set('loop_start', np.arange(0, t.size, 3, dtype=np.int32))
        uv = me.uv_layers.new(name='uv')
        w = q_['T'][t.ravel()].copy()
        w[:, 1] = 1 - w[:, 1]
        uv.data.foreach_set('uv', w.astype(np.float32).ravel())
        for nom, d in (('nrm', q_['N']), ('veg', np.concatenate([q_['V'] if q_['V'] is not None else np.tile((0.5, 1.0), (len(q_['P']), 1)), np.zeros((len(q_['P']), 1))], 1))):
            at = me.attributes.new(nom, 'FLOAT_VECTOR', 'POINT')
            at.data.foreach_set('vector', d.astype(np.float32).ravel())
        # ejes de la textura en cada triángulo (dP/du y −dP/dv), para el relieve
        p3, t3 = q_['P'][t].astype(np.float64), q_['T'][t].astype(np.float64)
        e1, e2, d1, d2 = p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0], t3[:, 1] - t3[:, 0], t3[:, 2] - t3[:, 0]
        det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
        det = np.where(np.abs(det) < 1e-12, np.inf, det)[:, None]
        tu, tv = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det, -(e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det
        lar = np.maximum(np.maximum(np.linalg.norm(tu, axis=1), np.linalg.norm(tv, axis=1)), 1e-9)[:, None]
        for nom, d in (('tu', tu / lar), ('tv', tv / lar)):
            at = me.attributes.new(nom, 'FLOAT_VECTOR', 'CORNER')
            at.data.foreach_set('vector', np.repeat(d, 3, 0).astype(np.float32).ravel())
        me.update()
        me.materials.append(mats[-1])
        q_['me'] = me

    # ---------------- todas las vistas a la vez: una copia girada por vista, delante de una sola cámara ortográfica
    from mathutils import Matrix
    W, H = tw * AZ, sum(th)
    y = 0.0
    for e, f in enumerate(B):
        cy = (alto[e][0] + alto[e][1]) / 2
        y0 = (H / 2 - sum(th[:e]) - th[e] / 2) / ppm
        for k, b in enumerate(f):
            x0 = (-W / 2 + tw * (k + 0.5)) / ppm
            M = Matrix([[*b[0], x0], [*b[1], y0 - cy], [*b[2], 0], [0, 0, 0, 1]])
            for q_ in partes:
                o = bpy.data.objects.new('o', q_['me'])
                o.matrix_world = M
                sc.collection.objects.link(o)
    cam = bpy.data.cameras.new('cam')
    cam.type = 'ORTHO'
    cam.ortho_scale = max(W, H) / ppm
    cam.clip_end = 1000
    co = bpy.data.objects.new('cam', cam)
    co.location = (0, 0, 200)
    sc.collection.objects.link(co)
    sc.camera = co
    R = sc.render
    R.resolution_x, R.resolution_y, R.resolution_percentage = W, H, 100
    R.film_transparent = True
    sc.cycles.pixel_filter_type = 'BOX'
    sc.cycles.filter_width = 1.0
    sc.cycles.max_bounces = 0
    sc.cycles.transparent_max_bounces = 64
    sc.cycles.use_adaptive_sampling = False
    sc.view_settings.view_transform = 'Raw' if 'Raw' in [v.name for v in type(sc.view_settings).bl_rna.properties['view_transform'].enum_items] else 'Standard'
    R.image_settings.file_format = 'OPEN_EXR'
    R.image_settings.color_mode = 'RGBA'
    R.image_settings.color_depth = '32'
    sal = []
    for paso in range(3):
        for m in mats:
            m.node_tree.nodes['PASO0'].inputs[0].default_value = 1.0 if paso == 1 else 0.0
            m.node_tree.nodes['PASO1'].inputs[0].default_value = 1.0 if paso == 2 else 0.0
        R.filepath = os.path.join(tmp, f'{pid}_{paso}.exr')
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(R.filepath)
        im.colorspace_settings.name = 'Non-Color'
        a = np.empty(W * H * 4, np.float32)
        im.pixels.foreach_get(a)
        bpy.data.images.remove(im)
        os.remove(R.filepath)
        sal.append(a.reshape(H, W, 4)[::-1])                                 # fila 0 = arriba
    rug = np.mean([m['rug'] for m in mats if m.get('hoja')] or [mats[0]['rug']])
    np.savez_compressed(os.path.join(OBRA, pid + '.npz'), color=sal[0].astype(np.float16), normal=sal[1].astype(np.float16), aux=sal[2].astype(np.float16),
                        meta=json.dumps(dict(id=pid, especie=especie, C=C.tolist(), dr=dr, tw=tw, th=th, ppm=ppm, alto=alto, az=AZ, el=EL,
                                             tam=(todo.max(0) - todo.min(0)).tolist(), base=float(todo[:, 1].min()), rug=float(rug))))
    a = sal[0][..., 3]
    print(f'[impostores] {pid}: {W}×{H} px, vista {tw}×{th}, cobertura {a.mean():.3f}, color medio {np.round(sal[0][..., :3].sum((0, 1)) / a.sum(), 3)}', flush=True)


def material(bpy, glb, q, especie, dr, tmp):
    M = q['mat']
    pbr = M['pbrMetallicRoughness']
    lee = lambda k: lee_imagen(bpy, glb, k['index'], tmp) if k else None
    col, orm = lee(pbr.get('baseColorTexture')), lee(M.get('occlusionTexture') or pbr.get('metallicRoughnessTexture'))
    red = max(1, col.shape[0] // TEX)
    alfa = reduce(col[..., 3:4], red)
    rgb = reduce(a_lineal(col[..., :3]), red)
    ao = reduce(orm[..., :1], max(1, orm.shape[0] // TEX)) if orm is not None else np.ones((4, 4, 1), np.float32)
    rel = lee(M.get('normalTexture'))
    fo = M.get('extras', {}).get('follaje') or {}
    fuerza = fo.get('normalScale', NORMAL.get(especie, 0.5)) if q['hoja'] else 1.0
    if rel is not None:
        rel = reduce(rel[..., :2], max(1, rel.shape[0] // TEX))
    rug = float(orm[..., 1][col[..., 3] > 0.5].mean()) if orm is not None and orm.shape[:2] == col.shape[:2] else 0.75
    if q['hoja']:
        # mismo cálculo que `hoja` en foliage.js (colorNode)
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        t = np.clip((g - np.maximum(r, b)) / 0.03, 0, 1)
        v = t * t * (3 - 2 * t) * 0.85
        rgb = np.stack([r + np.maximum(0, g * 0.6 - r) * v, g * (1 - 0.1 * v), b + np.maximum(0, g * 0.3 - b) * v], -1)
    f = pbr.get('baseColorFactor')
    if f and not q['hoja']:
        rgb = rgb * np.array(f[:3])

    def imagen(nom, a):
        h, w = a.shape[:2]
        im = bpy.data.images.new(nom, w, h, alpha=True, float_buffer=True)
        im.colorspace_settings.name = 'Non-Color'
        im.alpha_mode = 'CHANNEL_PACKED'
        im.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 4 - a.shape[2]), np.float32)], 2).astype(np.float32).ravel())
        im.update()
        return im

    m = bpy.data.materials.new('m')
    m.use_nodes = True
    m['rug'], m['hoja'] = rug, bool(q['hoja'])
    nt = m.node_tree
    nt.nodes.clear()

    def nodo(tipo, **k):
        n = nt.nodes.new(tipo)
        for a, v in k.items():
            setattr(n, a, v)
        return n

    def une(a, b):
        nt.links.new(a, b)

    def entra(s, v):
        if isinstance(v, (int, float, tuple)):
            s.default_value = v
        else:
            une(v, s)

    def mat(op, a, b=0.0, c=0.0):
        n = nodo('ShaderNodeMath', operation=op)
        entra(n.inputs[0], a), entra(n.inputs[1], b), entra(n.inputs[2], c)
        return n.outputs[0]

    def vec(op, a, b=(0, 0, 0), k=None):
        n = nodo('ShaderNodeVectorMath', operation=op)
        entra(n.inputs[0], a), entra(n.inputs[1], b)
        if k is not None:
            entra(n.inputs['Scale'], k)
        return n.outputs['Value'] if op == 'DOT_PRODUCT' else n.outputs[0]

    def une3(x, y, z):
        n = nodo('ShaderNodeCombineXYZ')
        entra(n.inputs[0], x), entra(n.inputs[1], y), entra(n.inputs[2], z)
        return n.outputs[0]

    def atributo(nom):
        return nodo('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name=nom).outputs['Vector']

    uv = nodo('ShaderNodeUVMap', uv_map='uv').outputs[0]

    def tex(im):
        n = nodo('ShaderNodeTexImage', image=im, interpolation='Linear', extension='REPEAT')
        une(uv, n.inputs[0])
        return n

    veg = nodo('ShaderNodeSeparateXYZ')
    une(atributo('veg'), veg.inputs[0])
    tc = tex(imagen('color', np.concatenate([rgb, alfa], 2)))
    c = tc.outputs[0]
    if q['hoja']:
        alb = fo.get('albedo', ALBEDO.get(especie, 1.0))
        v0, v1 = np.array((0.66, 0.71, 0.59)) * alb, np.array((0.86, 0.85, 0.79)) * alb
        f = vec('ADD', tuple(v0), vec('SCALE', tuple(v1 - v0), k=veg.outputs[0]))
        c = vec('MULTIPLY', c, f)
        opaco = mat('GREATER_THAN', tc.outputs[1], 0.5)
    else:
        opaco = 1.0
    # normal en los ejes de la vista (la copia está girada) y al lado visible: n + V·max(0, 0,1 − n·V)
    vt = nodo('ShaderNodeVectorTransform', vector_type='VECTOR', convert_from='OBJECT', convert_to='WORLD')
    n = atributo('nrm')
    if rel is not None:
        w = nodo('ShaderNodeSeparateXYZ')
        une(tex(imagen('relieve', rel)).outputs[0], w.inputs[0])
        x, y = (mat('MULTIPLY_ADD', w.outputs[i], 2.0, -1.0) for i in (0, 1))
        z = mat('SQRT', mat('MAXIMUM', mat('SUBTRACT', 1.0, mat('ADD', mat('MULTIPLY', x, x), mat('MULTIPLY', y, y))), 0.0))
        n = vec('ADD', vec('SCALE', n, k=z), vec('ADD', vec('SCALE', atributo('tu'), k=mat('MULTIPLY', x, fuerza)), vec('SCALE', atributo('tv'), k=mat('MULTIPLY', y, fuerza))))
    une(n, vt.inputs['Vector'])
    n = vec('NORMALIZE', vt.outputs[0])
    n = vec('NORMALIZE', vec('ADD', n, une3(0.0, 0.0, mat('MAXIMUM', 0.0, mat('SUBTRACT', 0.1, vec('DOT_PRODUCT', n, (0, 0, 1)))))))
    n = vec('ADD', vec('SCALE', n, k=0.5), (0.5, 0.5, 0.5))
    ta = nodo('ShaderNodeSeparateXYZ')
    une(tex(imagen('ao', ao)).outputs[0], ta.inputs[0])
    z = nodo('ShaderNodeSeparateXYZ')
    une(nodo('ShaderNodeNewGeometry').outputs['Position'], z.inputs[0])
    aux = une3(mat('MULTIPLY', ta.outputs[0], mat('MINIMUM', veg.outputs[1], 1.0)), mat('MULTIPLY_ADD', z.outputs[2], 0.5 / dr, 0.5), 0.0)
    p0 = nodo('ShaderNodeMix', data_type='VECTOR', name='PASO0')
    p1 = nodo('ShaderNodeMix', data_type='VECTOR', name='PASO1')
    vs = [s for s in p0.inputs if s.type == 'VECTOR']
    une(c, vs[-2]), une(n, vs[-1])
    ws = [s for s in p1.inputs if s.type == 'VECTOR']
    une([s for s in p0.outputs if s.type == 'VECTOR'][0], ws[-2]), une(aux, ws[-1])
    em, tr, mx, out = nodo('ShaderNodeEmission'), nodo('ShaderNodeBsdfTransparent'), nodo('ShaderNodeMixShader'), nodo('ShaderNodeOutputMaterial')
    une([s for s in p1.outputs if s.type == 'VECTOR'][0], em.inputs[0])
    entra(mx.inputs[0], opaco)
    une(tr.outputs[0], mx.inputs[1]), une(em.outputs[0], mx.inputs[2]), une(mx.outputs[0], out.inputs[0])
    return m


# ------------------------------------------------------------------------------------------------------------- 2. atlas (PIL)
def rellena(c, w):
    """extiende c (…, k) desde donde w > 0 a todo el recuadro (pirámide de medias ponderadas): el color no salta en el canto del alfa."""
    niv = [(c * w[..., None], w)]
    while max(niv[-1][1].shape) > 1:
        p, a = niv[-1]
        p = np.pad(p, ((0, p.shape[0] % 2), (0, p.shape[1] % 2), (0, 0)))
        a = np.pad(a, ((0, a.shape[0] % 2), (0, a.shape[1] % 2)))
        niv.append((p[::2, ::2] + p[1::2, ::2] + p[::2, 1::2] + p[1::2, 1::2], a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]))
    p, a = niv.pop()
    r = p / np.maximum(a, 1e-9)[..., None]
    while niv:
        p, a = niv.pop()
        g = np.repeat(np.repeat(r, 2, 0), 2, 1)[:a.shape[0], :a.shape[1]]
        k = np.clip(a / 0.25, 0, 1)[..., None]
        r = np.where(a[..., None] > 1e-6, p / np.maximum(a, 1e-9)[..., None], 0) * k + g * (1 - k)
    return r


def coloca(bloques, ancho):
    """[(clave, [(columnas, w, h)…])] → {clave: (x, y, columnas)} y alto total: rincón más bajo de un perfil de cotas de 8 px."""
    perfil, pos = np.zeros(ancho // 8, int), {}
    for k, formas in bloques:
        mejor = None
        for nc, w, h in formas:
            n = w // 8
            if n > len(perfil):
                continue
            v = np.lib.stride_tricks.sliding_window_view(perfil, n)
            y = v.max(1)
            hueco = (y[:, None] - v).sum(1) * 8
            nota = (y + h) * 1.0 + hueco * 8 / max(w, 1) * 0.6
            i = int(nota.argmin())
            if mejor is None or nota[i] < mejor[0]:
                mejor = (nota[i], i, int(y[i]), nc, n, h)
        _, i, y, nc, n, h = mejor
        perfil[i:i + n] = y + h
        pos[k] = (i * 8, y, nc)
    return pos, int(perfil.max())


def empaqueta():
    from PIL import Image
    faltan = [i for i in PLANTAS if not os.path.exists(os.path.join(OBRA, i + '.npz'))]
    if faltan:                                                              # publicar un atlas a medias dejaría el mapa sin esas plantas
        sys.exit(f'[impostores] faltan las vistas de {", ".join(faltan)}: hornéalas antes (paso 1)')
    paginas, plantas, peso = {}, {}, 0
    for pag in dict.fromkeys(p for p, _ in PLANTAS.values()):
        ids = [i for i, (p, _) in PLANTAS.items() if p == pag]
        D = {i: np.load(os.path.join(OBRA, i + '.npz')) for i in ids}
        Q = {i: json.loads(str(D[i]['meta'])) for i in ids}
        bl = []
        for i in ids:
            q = Q[i]
            for e in range(len(EL)):
                bl.append(((i, e), [(nc, nc * q['tw'], (AZ // nc) * q['th'][e]) for nc in (12, 6, 4, 3, 2)]))
        bl.sort(key=lambda b: -b[1][0][1] * b[1][0][2])
        W, mejor = 0, None
        for ancho in (4096, 3584, 3072, 2560, 2048, 1536):
            pos, alto = coloca(bl, ancho)
            alto = -(-alto // 64) * 64
            if alto <= 4096 and (mejor is None or ancho * alto < mejor[0]):
                mejor = (ancho * alto, ancho, alto, pos)
        _, W, H, pos = mejor
        color, normal, aux = np.zeros((H, W, 4), np.float32), np.zeros((H // 2, W // 2, 3), np.float32), np.zeros((H // 2, W // 2, 3), np.float32)
        normal[...] = (0.5, 0.5, 1.0)
        aux[...] = (0.6, 0.5, 0.0)
        for i in ids:
            q = Q[i]
            C, N, X = (D[i][k].astype(np.float32) for k in ('color', 'normal', 'aux'))
            k = np.full(C.shape[:-1] + (1,), BRILLO.get(i, 1.0), np.float32)
            if q['especie'] == 'citrus':
                k += (FRUTA - k) * np.clip((C[..., :1] / np.maximum(C[..., 1:2], 1e-4) - 1.1) / 0.5, 0, 1) * (C[..., 2:3] < C[..., :1] * 0.2)
            C[..., :3] *= k
            v0, tw = 0, q['tw']
            cob = [[] for _ in EL]
            for e in range(len(EL)):
                th = q['th'][e]
                x0, y0, nc = pos[(i, e)]
                for k in range(AZ):
                    s = np.s_[v0:v0 + th, k * tw:(k + 1) * tw]
                    x, y = x0 + (k % nc) * tw, y0 + (k // nc) * th
                    a = np.clip(C[s][..., 3], 0, 1)
                    lim = lambda p, w: rellena(np.where(w[..., None] > 1e-4, p / np.maximum(w, 1e-4)[..., None], 0), np.where(w > 0.02, w, 0))
                    color[y:y + th, x:x + tw, :3] = a_srgb(np.clip(lim(C[s][..., :3], a), 0, 1))
                    color[y:y + th, x:x + tw, 3] = a
                    m = lambda p: p.reshape(th // 2, 2, tw // 2, 2, -1).mean((1, 3))
                    a2 = m(a[..., None])[..., 0]
                    n = lim(m(N[s][..., :3]), a2) * 2 - 1
                    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
                    normal[y // 2:(y + th) // 2, x // 2:(x + tw) // 2] = n * 0.5 + 0.5
                    aux[y // 2:(y + th) // 2, x // 2:(x + tw) // 2, :2] = lim(m(X[s][..., :2]), a2)
                    if k % 3 == 0:
                        cob[e].append(cobertura(a))
                v0 += th
            q['cob'] = np.mean(cob, (0, 1)).round(3).tolist()
            bloques = [{'x': pos[(i, e)][0], 'y': pos[(i, e)][1], 'col': pos[(i, e)][2], 'h': q['th'][e], 'cv': round(sum(q['alto'][e]) / 2, 4)} for e in range(len(EL))]
            plantas[i] = {'pagina': pag, 'pie': pie(i), 'especie': q['especie'], 'w': q['tw'], 'ppm': q['ppm'], 'centro': [round(v, 4) for v in q['C']], 'fondo': round(q['dr'], 4),
                          'tam': [round(v, 3) for v in q['tam']], 'lod': lod_dist(i), 'rug': round(q['rug'], 3), 'vistas': bloques, 'cob': q['cob']}
            sp = follaje(i)
            if sp:
                plantas[i]['sp'] = sp
        os.makedirs(SALIDA, exist_ok=True)
        fich = {}
        for nom, a, op in (('color', color, dict(quality=82, alpha_quality=75)), ('normal', normal, dict(quality=92, use_sharp_yuv=True)), ('aux', aux, dict(quality=88, use_sharp_yuv=True))):
            f = f'{pag}_{nom}.webp'
            im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA' if a.shape[2] == 4 else 'RGB')
            t = os.path.join(SALIDA, '.tmp_' + f)
            im.save(t, 'WEBP', method=6, exact=True, **op)
            os.replace(t, os.path.join(SALIDA, f))
            v = np.asarray(Image.open(os.path.join(SALIDA, f)), np.float32)[..., :2] / 255
            print(f'[impostores]   {f}: {os.path.getsize(os.path.join(SALIDA, f)) / 1e6:.2f} MB, error medio {np.abs(v - a[..., :2]).mean() * 255:.1f}/255')
            fich[nom] = f
            peso += os.path.getsize(os.path.join(SALIDA, f))
        ocupa = sum(Q[i]['tw'] * AZ * sum(Q[i]['th']) for i in ids) / (W * H)
        vram = W * H * 1.5 * 4 / 3 / 1e6
        paginas[pag] = {'tam': [W, H], **fich}
        print(f'[impostores] {pag}: {W}×{H}, {len(ids)} plantas, lleno al {ocupa:.0%}, {vram:.1f} MB en la gráfica')
    t = os.path.join(SALIDA, '.tmp_impostores.json')
    json.dump({'version': 2, 'acimuts': AZ, 'alturas': list(EL), 'paginas': paginas, 'plantas': plantas}, open(t, 'w'), separators=(',', ':'))
    os.replace(t, os.path.join(SALIDA, FICHA))
    print(f'[impostores] descarga {peso / 1e6:.2f} MB')


def lod_dist(pid):
    """distancia (m) a la que el juego pasaría al modelo simplificado: ahí acaba el cambio al impostor."""
    n = next(n for n in Glb(os.path.join(PROPS, pid + '.glb')).j['nodes'] if n.get('name') == pid)
    return n.get('extras', {}).get('lod_dist', 28)


def follaje(pid):
    """parámetros de la hoja que trae el propio GLB (extras.follaje del material), si los trae: sustituyen a los de SPECIES."""
    return next((m['extras']['follaje'] for m in Glb(os.path.join(PROPS, pid + '.glb')).j['materials'] if m.get('extras', {}).get('follaje')), None)


def pie(pid):
    """radio (m) de lo que la planta apoya en el suelo: alcorque, cepa o mata entera."""
    glb = Glb(os.path.join(PROPS, pid + '.glb'))
    lod = next(n for n in glb.j['nodes'] if n.get('name') == pid + '_LOD0')
    P = np.concatenate([glb.acc(p['attributes']['POSITION']) for p in glb.j['meshes'][lod['mesh']]['primitives']])
    P = P[P[:, 1] < 0.12]
    return round(float(np.clip(np.hypot(P[:, 0], P[:, 2]).max() if len(P) else 0.2, 0.1, 1.2)), 3)


def cobertura(a, niveles=6):
    """por mipmap: factor del alfa con el que el umbral 0,5 tapa la misma superficie que en el original."""
    area, r = (a > 0.5).mean(), [1.0]
    h, w = (s // 64 * 64 for s in a.shape)
    q = np.pad(a, ((0, 64), (0, 64)))[:h + 64, :w + 64]
    area = (q > 0.5).mean()
    for _ in range(niveles - 1):
        q = q.reshape(q.shape[0] // 2, 2, q.shape[1] // 2, 2).mean((1, 3))
        o = np.sort(q.ravel())[::-1]
        u = o[min(len(o) - 1, max(0, int(round(area * len(o)))))]
        r.append(float(np.clip(0.5 / max(u, 0.05), 0.5, 4)))
    return r


if __name__ == '__main__':
    try:
        import bpy  # noqa: F401
        dentro = True
    except ImportError:
        dentro = False
    if dentro:
        ids = elige_grupo(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
        vistas(ids or list(PLANTAS))
    else:
        elige_grupo(sys.argv[1:])
        empaqueta()
