"""
make_tp.py - modelo en tercera persona de un arma, sacado de su GLB de primera persona.

    blender -b --factory-startup -P make_tp.py -- <wid> [--out CARPETA] [--tris 10000] [--l1 3200] [--l2 900]
                                                  [--res 1024] [--norender] [--nobake]

--out CARPETA   deja ahí tp/<wid>_tp.glb y weapons_manifest.mas.tp.json (solo la entrada «tp»), sin tocar public/ ni el
                manifiesto del juego. Sin --out escribe en public/assets/weapons y en weapons_manifest.json, como siempre.

1. importa public/assets/weapons/<wid>.glb y quita brazos, retícula y cristales (los de la mira telescópica se quedan, opacos)
2. suelda cada pieza y quita las menudas (tornillos, pasadores) ANTES de mirar qué se ve: así no dejan un agujero detrás
3. borra las caras que no se ven desde fuera. Cada cara se prueba en muchos puntos (esquinas, lados y uno cada 4 mm), y se
   conserva un anillo de caras alrededor de lo visible: el borde abierto queda siempre escondido. El arma se mira como está,
   sin el cargador y con la corredera o el cerrojo atrás, porque en el juego esas piezas se mueven (Cargador3p.js)
4. diezma a tres niveles: cerca (--tris), medio (--l1, desde 8 m) y lejos (--l2, desde 25 m)
5. un solo atlas para todos (los niveles lejanos, a menor escala) horneado desde la primera persona: color, ORM y normales
6. exporta tp/<wid>_tp.glb:
       <wid>_tp (raíz) -> TP, Mag / Pump / Bolt     nivel de cerca (las piezas que se mueven, aparte)
                       -> TP_L1, Mag_L1…            nivel medio
                       -> TP_L2                     nivel lejano, de una pieza
                       -> Muzzle, LeftHand, Eject   puntos, en el mismo sitio que en primera persona
   Todas las mallas llevan el mismo material, M_<wid>_tp: el juego las funde en una sola llamada de dibujo.
7. lo vuelve a leer, lo comprueba y apunta la entrada «tp» en el manifiesto
"""
import os
import sys
import math
import time
import json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import bmesh
import numpy as np
from math import radians, sqrt, pi, cos, sin
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import openvdb
import bdb_lib as L

ARGS = L.script_args()
WID = ARGS[0]


def op(k, d):
    return type(d)(ARGS[ARGS.index(k) + 1]) if k in ARGS else d


TRIS, TRIS1, TRIS2 = op('--tris', 10000), op('--l1', 3200), op('--l2', 900)
RES = op('--res', 1024)
NORENDER, NOBAKE = '--norender' in ARGS, '--nobake' in ARGS
OUT = os.path.abspath(op('--out', '')) if '--out' in ARGS else None
BASE = OUT or L.OUT_DIR
TP_DIR = os.path.join(BASE, 'tp')
BUILD = os.path.join(OUT, 'obra', WID) if OUT else os.path.join(L.BUILD, WID, 'tp')

# piezas que el juego separa del arma y hacia dónde se van (ejes de Blender: +Y boca, +Z arriba). None = se quita del todo
SUELTAS = {'Mag': None, 'Pump': Vector((0, -0.085, 0))}
if WID == 'halcon_sr':
    SUELTAS['Bolt'] = Vector((0, -0.095, 0))
FUERA = ('Reticle',)
CRISTAL = {'halcon_sr': ((0.075, 0.085, 0.13), 0.10, 1.0)}   # color, rugosidad y metal del cristal opaco de la mira
PUNTOS_MIRA = (0.35, 0.8, 0.25)                              # puntos de las miras abiertas: sin brillo propio


def fib_dirs(n):
    out = []
    ga = pi * (3 - sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = sqrt(max(0.0, 1 - z * z))
        out.append(Vector((r * cos(ga * i), r * sin(ga * i), z)))
    return out


DIRS = fib_dirs(160)
DIRS_EXP = fib_dirs(48)


def muestras(f, paso=0.004, tope=96):
    """Puntos repartidos por la cara, algo metidos hacia dentro: esquinas, mitades de los lados, centro y una siembra uniforme
    con un punto cada `paso` (en las caras largas y finas, a lo largo). Con el centro solo se perdían las caras largas tapadas
    a medias: tubo de la culata, cierre tras la ventana, visor entre las anillas."""
    P = [v.co for v in f.verts]
    c = f.calc_center_median()
    out = [c.copy()]
    n = len(P)
    for i in range(n):
        out.append(P[i].lerp(c, 0.06))
        out.append(((P[i] + P[(i + 1) % n]) / 2).lerp(c, 0.06))
    for i in range(1, n - 1):
        a, b, d = P[0], P[i], P[i + 1]
        u, v = b - a, d - a
        ar = u.cross(v).length / 2
        largo = max(u.length, v.length, (d - b).length)
        k = min(tope, int(max(ar / paso ** 2, 2 * largo / paso)))
        for j in range(k):
            r, s = (0.5 + (j + 1) * 0.7548776662) % 1, (0.5 + (j + 1) * 0.5698402910) % 1
            if r + s > 1:
                r, s = 1 - r, 1 - s
            out.append(a + u * r + v * s)
    return out


def malla_bvh(bms):
    V, F = [], []
    for bm, d in bms:
        b = len(V)
        bm.verts.index_update()
        V += [v.co + d for v in bm.verts] if d else [v.co.copy() for v in bm.verts]
        F += [[b + v.index for v in f.verts] for f in bm.faces]
    return BVHTree.FromPolygons(V, F)


def libre(bvh, o, q):
    """Si desde o se sale fuera hacia q. Solo tapan las caras que la cámara vería de frente: el juego no dibuja los reversos, y
    las armas llevan forros de una sola cara (el hueco del cierre) que por fuera son transparentes."""
    for _ in range(12):
        p, n, _i, _d = bvh.ray_cast(o, q, 2.0)
        if p is None:
            return True
        if n.dot(q) > 0:
            return False
        o = p + q * 2e-5
    return False


def se_ven(bm, bvh, ya, d=None):
    """Marca en `ya` las caras de bm (movidas d) que se ven desde fuera con lo que hay en bvh."""
    d = d or Vector()
    for f in bm.faces:
        if f.index in ya or f.calc_area() < 1e-13:
            continue
        n = f.normal
        ds = [q for q in DIRS if q.dot(n) > 0.06]
        ok = False
        for p in muestras(f):
            o = p + d + n * 4e-5
            for q in ds:
                if libre(bvh, o, q):
                    ok = True
                    break
            if ok:
                ya.add(f.index)
                break


def exposicion(bm, bvh):
    """Marca en la capa «baja» las caras que solo se ven por una rendija (menos del 4 % de las direcciones): interior del
    guardamanos, del túnel del cargador… Se conservan, pero se diezman antes y mucho más que lo de fuera."""
    lay = bm.faces.layers.int.new('baja')
    for f in bm.faces:
        n = f.normal
        c = f.calc_center_median()
        ds = [q for q in DIRS_EXP if q.dot(n) > 0.06]
        P = [c] + [v.co.lerp(c, 0.3) for v in f.verts][:3]
        k = sum(libre(bvh, p + n * 4e-5, q) for p in P for q in ds)
        f[lay] = int(k < 0.04 * len(P) * len(ds))


def poda(bm, ya, anillos=1):
    """Deja las caras vistas y un anillo alrededor."""
    ve = set(ya)
    bm.faces.ensure_lookup_table()
    for _ in range(anillos):
        ve |= {g.index for i in list(ve) for v in bm.faces[i].verts for g in v.link_faces}
    kill = [f for f in bm.faces if f.index not in ve]
    n = len(bm.faces)
    fuera = [f.calc_center_median().copy() for f in kill]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    return fuera, n


def normales(o):
    """Normales pesadas por el área de las caras: al diezmar, un costado plano comparte esquinas con triangulitos inclinados y con
    el promedio de siempre se sombreaba torcido, con triángulos claros en mitad de la corredera."""
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new('normales', 'WEIGHTED_NORMAL')
    m.mode, m.weight, m.keep_sharp = 'FACE_AREA', 100, True
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
        bpy.ops.object.modifier_apply(modifier=m.name)


def recorta(o, fuera):
    """Quita del original las mismas caras ocultas: si no, al hornear, un forro que no se ve taparía lo que hay detrás."""
    if not fuera:
        return
    kd = KDTree(len(fuera))
    for i, c in enumerate(fuera):
        kd.insert(c, i)
    kd.balance()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    kill = [f for f in bm.faces if kd.find(o.matrix_world @ f.calc_center_median())[2] < 3e-6]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bm.to_mesh(o.data)
    bm.free()


def piezas(bm):
    bm.verts.ensure_lookup_table()
    vis, out = set(), []
    for v in bm.verts:
        if v in vis:
            continue
        pila, comp = [v], []
        vis.add(v)
        while pila:
            x = pila.pop()
            comp.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y not in vis:
                    vis.add(y)
                    pila.append(y)
        out.append(comp)
    return out


def quita_menudas(bm, diag):
    kill = []
    for comp in piezas(bm):
        a = np.array([p.co for p in comp])
        if np.linalg.norm(a.max(0) - a.min(0)) < diag:
            kill += comp
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    return len(kill)


def limpia(o):
    """bmesh soldado de un objeto de primera persona, en ejes del arma."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=4e-5)
    for e in bm.edges:
        e.smooth = True
        e.seam = False
    bm.faces.index_update()
    return bm


def del_reves(bm):
    """Caras de las piezas cerradas que están vueltas del revés (volumen negativo) y no son el hueco interior de otra."""
    P = []
    for comp in piezas(bm):
        fs = {f for v in comp for f in v.link_faces}
        vol = sum(f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co)) for f in fs for i in range(1, len(f.verts) - 1)) / 6
        a = np.array([v.co for v in comp])
        P.append((a.min(0), a.max(0), vol, fs, any(e.is_boundary for v in comp for e in v.link_edges)))
    out = set()
    for a, b, vol, fs, abierta in P:
        if vol < -1e-9 and not abierta and not any(q is not fs and (c <= a + 1e-4).all() and (d >= b - 1e-4).all() for c, d, _, q, _ in P):
            out |= fs
    return out


def endereza(o):
    """Da la vuelta a las piezas del revés del original (si las hay): si no, su interior se hornearía como exterior."""
    bm = limpia(o)
    mal = del_reves(bm)
    if mal:
        L.log('tp: %s trae %d caras del revés: se enderezan' % (o.name, len(mal)))
        bmesh.ops.reverse_faces(bm, faces=list(mal))
        bm.transform(o.matrix_world.inverted())
        with bpy.context.temp_override(object=o, active_object=o):
            if o.data.has_custom_normals:
                bpy.ops.mesh.customdata_custom_splitnormals_clear()
        bm.to_mesh(o.data)
        L.smooth_sharp(o, 35)
    bm.free()


def envolvente(nombre, o, voxel, cierre):
    """Piel exterior de una malla para los niveles lejanos: una sola superficie cerrada, sin interiores, sin piezas que se
    corten unas a otras y con las rendijas de menos de 2 × cierre tapadas (de lejos solo dan motas de cielo)."""
    me = o.data
    me.calc_loop_triangles()
    P = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', P)
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get('vertices', T)
    tr = openvdb.createLinearTransform(voxelSize=voxel)
    ancho = cierre / voxel + 2.5
    g = openvdb.FloatGrid.createLevelSetFromPolygons(P.reshape(-1, 3), triangles=T.reshape(-1, 3).astype(np.uint32), transform=tr, halfWidth=ancho)
    V, T3, Q = g.convertToPolygons(isovalue=cierre)
    g = openvdb.FloatGrid.createLevelSetFromPolygons(V, triangles=T3 if len(T3) else None, quads=Q, transform=tr, halfWidth=ancho)
    V, T3, Q = g.convertToPolygons(isovalue=-cierre)
    m = bpy.data.meshes.new(nombre)
    m.from_pydata(V.tolist(), [], [t[::-1] for t in T3.tolist()] + [q[::-1] for q in Q.tolist()])
    m.update()
    r = bpy.data.objects.new(nombre, m)
    L.link(r)
    bm = bmesh.new()
    bm.from_mesh(m)
    if sum(f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co)) for f in bm.faces for i in range(1, len(f.verts) - 1)) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    kill = []                                  # fuera las burbujas de dentro
    for comp in piezas(bm):
        fs = {f for v in comp for f in v.link_faces}
        if sum(g2.verts[0].co.dot(g2.verts[i].co.cross(g2.verts[i + 1].co)) for g2 in fs for i in range(1, len(g2.verts) - 1)) < 0:
            kill += comp
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.to_mesh(m)
    bm.free()
    m.shade_smooth()
    return r


def objeto(nombre, bms):
    me = bpy.data.meshes.new(nombre)
    t = bmesh.new()
    for bm in bms:
        m = bpy.data.meshes.new('t')
        bm.to_mesh(m)
        t.from_mesh(m)
        bpy.data.meshes.remove(m)
    for lay in list(t.loops.layers.uv):
        t.loops.layers.uv.remove(lay)
    for lay in list(t.loops.layers.color) + list(t.loops.layers.float_color):
        (t.loops.layers.color if lay in list(t.loops.layers.color) else t.loops.layers.float_color).remove(lay)
    for f in t.faces:
        f.material_index = 0
        f.smooth = True
    t.to_mesh(me)
    t.free()
    o = bpy.data.objects.new(nombre, me)
    L.link(o)
    return o


def diezma(o, meta, diag=0.0, oculto=0.12):
    if diag:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        quita_menudas(bm, diag)
        bm.to_mesh(o.data)
        bm.free()
    # primero lo que apenas se ve: hasta quedarse con una octava parte (o menos en los niveles lejanos)
    me = o.data
    baja = me.attributes.get('baja')
    if baja:
        b = np.zeros(len(me.polygons), np.int32)
        baja.data.foreach_get('value', b)
        libre = np.ones(len(me.vertices), bool)
        n = 0
        for p in me.polygons:
            if b[p.index]:
                n += len(p.vertices) - 2
            else:
                libre[list(p.vertices)] = False
        cur = L.tri_count(o)
        if n > 40 and libre.any() and cur > meta:
            g = o.vertex_groups.new(name='baja')
            g.add(np.nonzero(libre)[0].tolist(), 1.0, 'REPLACE')
            m = o.modifiers.new('dec', 'DECIMATE')
            m.decimate_type = 'COLLAPSE'
            m.vertex_group = 'baja'
            m.vertex_group_factor = 0.0
            m.ratio = (cur - n + n * oculto) / cur
            L.apply_all(o)
            o.vertex_groups.clear()
            L.log('tp:   %s apenas a la vista %d tri; %d -> %d' % (o.name, n, cur, L.tri_count(o)))
    for it in range(4):
        cur = L.tri_count(o)
        if cur <= meta * 1.01:
            break
        m = o.modifiers.new('dec', 'DECIMATE')
        m.decimate_type = 'COLLAPSE'
        m.ratio = max(0.005, min(1.0, meta / cur * (0.998 if it == 0 else 0.985)))
        m.use_collapse_triangulate = True
        L.apply_all(o)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=2e-5)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return L.tri_count(o)


def find_tex(mat):
    """(nodo de color, nodo ORM) de un material importado de glTF."""
    base = orm = None
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return None, None, None
    for l in nt.links:
        if l.to_node == bsdf and l.to_socket.name == 'Base Color' and l.from_node.type == 'TEX_IMAGE':
            base = l.from_node
        if l.to_node == bsdf and l.to_socket.name in ('Roughness', 'Metallic'):
            fn = l.from_node
            if fn.type in ('SEPARATE_COLOR', 'SEPRGB', 'SEPARATE_RGB'):
                for l2 in nt.links:
                    if l2.to_node == fn and l2.from_node.type == 'TEX_IMAGE':
                        orm = l2.from_node
    return bsdf, base, orm


def hornea(high, lows, mats_fijos):
    """Hornea color, ORM y normales de high (dict pieza → objetos) a los objetos low [(objeto, pieza o None = todas)] en un atlas."""
    L.setup_cycles(samples=4, denoise=False)
    # el fondo va transparente: así el alfa dice qué téxeles han dado en algo
    modos = {'base': 'sRGB', 'orm': 'Non-Color', 'normal': 'Non-Color'}
    todas = [o for l in high.values() for o in l]
    info = {}
    for m in L.objs_materials(todas):
        bsdf, base, orm = find_tex(m)
        nt = m.node_tree
        info[m.name] = (bsdf, base, orm, next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), nt.nodes.new('ShaderNodeEmission'))
    tn = {}
    for o, _ in lows:
        mt = bpy.data.materials.new('H_' + o.name)
        mt.use_nodes = True
        tn[o.name] = mt.node_tree.nodes.new('ShaderNodeTexImage')
        mt.node_tree.nodes.active = tn[o.name]
        o.data.materials.clear()
        o.data.materials.append(mt)
    paths = {}
    for key, cs in modos.items():
        img = L.new_image('%s_tp_%s' % (WID, key), RES, cs, alpha=True)
        img.pixels.foreach_set(np.zeros(RES * RES * 4, np.float32))
        for m in L.objs_materials(todas):
            bsdf, base, orm, out, em = info[m.name]
            nt = m.node_tree
            if key == 'normal':
                nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
                continue
            srcn = base if key == 'base' else orm
            fijo = mats_fijos.get(m.name)
            for l in list(em.inputs['Color'].links):
                nt.links.remove(l)
            if fijo:
                em.inputs['Color'].default_value = (*fijo[0], 1) if key == 'base' else (1, fijo[1], fijo[2], 1)
            elif srcn is not None:
                nt.links.new(srcn.outputs['Color'], em.inputs['Color'])
            else:
                em.inputs['Color'].default_value = (0.05, 0.05, 0.05, 1) if key == 'base' else (1, 0.6, 0, 1)
            nt.links.new(em.outputs[0], out.inputs['Surface'])
        t = time.time()
        for o, cual in lows:
            tn[o.name].image = img
            src = [q for k, l in high.items() for q in l if cual is None or k in cual]
            for q in todas:                     # lo que no se hornea no debe tapar los rayos
                q.hide_render = q not in src
            L.select_only(src + [o], active=o)
            # los niveles lejanos se apartan más del original: caja más ancha
            k = 3.0 if o.name.endswith('_L2') else 1.6 if o.name.endswith('_L1') else 1.0
            L.gpu_retry(lambda: bpy.ops.object.bake(
                type='EMIT' if key != 'normal' else 'NORMAL', use_selected_to_active=True,
                cage_extrusion=0.0018 * k, max_ray_distance=0.010 * k, margin=0, margin_type='EXTEND',
                use_clear=False, normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y',
                normal_b='POS_Z', target='IMAGE_TEXTURES'), 'tp bake')
        arr = L.fill_margin(img, WID + '_tp', 'normal' if key == 'normal' else 'color', iters=10)
        if key == 'normal':                 # rayos que han dado en el reverso de otra pieza: normal plana
            arr[arr[:, :, 2] < 0.55] = (0.5, 0.5, 1.0, 1.0)
        lleno = L.np_img(arr, '%s_tp_%s_f' % (WID, key), cs)
        os.makedirs(BUILD, exist_ok=True)
        paths[key] = L.save_png(lleno, os.path.join(BUILD, '%s_tp_%s.png' % (WID, key)))
        L.log('tp: horneado %s %.1f s' % (key, time.time() - t))
    return paths


def main():
    t0 = time.time()
    L.reset_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(L.OUT_DIR, WID + '.glb'))
    bpy.context.view_layer.update()
    pts = {n: bpy.data.objects[n].matrix_world.translation.copy() for n in ('Muzzle', 'LeftHand', 'Eject', 'Tip')
           if n in bpy.data.objects}
    high = {}
    for o in list(bpy.data.objects):
        if o.type != 'MESH':
            continue
        if o.name.startswith('Arm') or o.name in FUERA or (o.name == 'Lens' and WID not in CRISTAL):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        high.setdefault(o.name if o.name in SUELTAS else 'TP', []).append(o)
    todas = [o for l in high.values() for o in l]
    n_high = sum(L.tri_count(o) for o in todas)
    for o in todas:
        endereza(o)
    # ---- limpieza y caras ocultas
    bms = {k: [limpia(o) for o in l] for k, l in high.items()}
    for k, l in bms.items():
        for bm in l:
            quita_menudas(bm, 0.0065)
            bm.faces.index_update()
            bm.normal_update()
    cuerpo = [(bm, None) for bm in bms['TP']]
    sueltas = [k for k in bms if k != 'TP']
    todo = malla_bvh(cuerpo + [(bm, None) for k in sueltas for bm in bms[k]])
    vista = {id(bm): set() for l in bms.values() for bm in l}
    for l in bms.values():
        for bm in l:
            se_ven(bm, todo, vista[id(bm)])
    for k in sueltas:                       # sin la pieza, o con ella corrida: lo que descubre
        d = SUELTAS[k]
        mov = malla_bvh(cuerpo + ([(bm, d) for bm in bms[k]] if d else []))
        for bm in bms['TP']:
            se_ven(bm, mov, vista[id(bm)])
        sola = malla_bvh([(bm, d) for bm in bms[k]] + (cuerpo if d else []))
        for bm in bms[k]:
            se_ven(bm, sola, vista[id(bm)], d)
    fuera = n = 0
    # cuerpos enteros (cerrados) para las envolventes de los niveles lejanos
    enteros = {k: objeto('e_' + k, l) for k, l in bms.items()}
    for k, l in bms.items():
        for o, bm in zip(high[k], l):
            if o.name != 'Bolt':            # el cierre asoma por la ventana: se cuida como lo de fuera
                exposicion(bm, todo)
            quitadas, m = poda(bm, vista[id(bm)])
            recorta(o, quitadas)
            fuera += len(quitadas)
            n += m
    L.log('tp: caras ocultas %d de %d (%.1f s)' % (fuera, n, time.time() - t0))
    # ---- niveles
    base = {k: objeto('b_' + k, l) for k, l in bms.items()}
    tris0 = {k: L.tri_count(o) for k, o in base.items()}
    total = sum(tris0.values())
    lows = []
    for suf, meta, diag, ang in (('', TRIS, 0.0, 40), ('_L1', TRIS1, 0.014, 42), ('_L2', TRIS2, 0.03, 50)):
        if suf == '_L2':
            partes = [('TP', envolvente('TP', objeto_union(list(enteros.values())), 0.0022, 0.006), None)]
            reparto = {'TP': meta}
        else:
            partes = [(k, copia(o) if not suf else envolvente(k, enteros[k], 0.0014, 0.0036), (k,)) for k, o in base.items()]
            # el reparto sigue al área y no al número de caras: un cargador sencillo no necesita su parte de los raíles
            peso = {k: 0.5 * tris0[k] / total + 0.5 * area(o) / sum(area(q) for q in base.values()) for k, o in base.items()}
            reparto = {k: meta * peso[k] for k in base}
        for k, o, cual in partes:
            o.name = o.data.name = o['nombre'] = k + suf
            m = diezma(o, reparto[k], diag, {'': 0.12, '_L1': 0.05, '_L2': 0.02}[suf])
            o.data.shade_smooth()
            o.data.set_sharp_from_angle(angle=radians(ang))
            normales(o)
            lows.append((o, cual))
            L.log('tp: %-8s %6d -> %5d tri' % (o.name, tris0.get(k, 0) if suf != '_L2' else total, m))
    for o in list(base.values()) + list(enteros.values()):
        bpy.data.objects.remove(o, do_unlink=True)
    objs = [o for o, _ in lows]
    pes = {o.name: 0.36 if o.name.endswith('_L1') else 0.2 if o.name.endswith('_L2') else 1.0 for o in objs}
    for o in objs:                          # el atlas necesita algún material puesto
        o.data.materials.append(bpy.data.materials.get('H0') or bpy.data.materials.new('H0'))
    for o in objs:                          # cada nivel aparte: si no, unos taparían a otros al pesar las islas
        o.matrix_world = Matrix.Translation((5.0 * (1 + ('_L1', '_L2').index(o.name[-3:]) if o.name[-3:] in ('_L1', '_L2') else 0), 0, 0))
    bpy.context.view_layer.update()
    L.uv_atlas(objs, res=RES, weights=pes, margin_frac=3.0 / RES, island_weight=lambda c, n, tapada: 0.4 if tapada > 0.6 else 1.0)
    for o in objs:
        o.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    fijos = {}
    if WID in CRISTAL:
        for o in todas:
            if o.name == 'Lens':
                for m in o.data.materials:
                    fijos[m.name] = CRISTAL[WID]
    fijos['M_SightDots'] = (PUNTOS_MIRA, 0.35, 0.0)
    if NOBAKE:
        mat = bpy.data.materials.new('M_%s_tp' % WID)
        mat.use_backface_culling = True
    else:
        mat = L.make_gltf_material('M_%s_tp' % WID, hornea(high, lows, fijos))
    for o in todas:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in objs:
        o.name = o.data.name = o['nombre']      # los originales ya no ocupan el nombre
        o.hide_render = False
        o.data.materials.clear()
        L.assign_mat(o, mat)
    # ---- jerarquía y exportación
    for o in list(bpy.data.objects):
        if o not in objs:
            bpy.data.objects.remove(o, do_unlink=True)
    root = L.empty(WID + '_tp')
    for o in objs:
        L.parent_keep(o, root)
    for k, p in pts.items():
        L.parent_keep(L.empty(k, p, size=0.01), root)
    os.makedirs(TP_DIR, exist_ok=True)
    path = os.path.join(TP_DIR, WID + '_tp.glb')
    tmp = os.path.join(BUILD, WID + '_tp.glb')
    os.makedirs(BUILD, exist_ok=True)
    L.export_glb(root, tmp, quality=88)
    comprueba(tmp, pts, [o.name for o in objs], path, n_high, t0)


def area(o):
    return sum(p.area for p in o.data.polygons)


def copia(o):
    c = bpy.data.objects.new(o.name, o.data.copy())
    L.link(c)
    return c


def objeto_union(l):
    bms = []
    for o in l:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bms.append(bm)
    r = objeto('TP_union', bms)
    for bm in bms:
        bm.free()
    return r


def comprueba(tmp, pts, mallas, path, n_high, t0):
    js = L.read_glb_json(tmp)
    names = [n.get('name') for n in js['nodes']]
    prob = []
    tris = {}
    for n in js['nodes']:
        if 'mesh' in n:
            tris[n['name']] = sum(js['accessors'][p['indices']]['count'] // 3 for p in js['meshes'][n['mesh']]['primitives'])
    if sorted(tris) != sorted(mallas):
        prob.append('mallas %s' % sorted(tris))
    if len(js.get('materials', [])) != 1:
        prob.append('%d materiales' % len(js.get('materials', [])))
    if names[js['scenes'][0]['nodes'][0]] != WID + '_tp':
        prob.append('nombre de la raíz')
    L.reset_scene()
    bpy.ops.import_scene.gltf(filepath=tmp)
    bpy.context.view_layer.update()
    imp = {o.name: o for o in bpy.data.objects}
    for k, p in pts.items():
        if k not in imp or (imp[k].matrix_world.translation - p).length > 1e-4:
            prob.append('punto %s movido' % k)
    os.replace(tmp, path + '.tmp~') if os.stat(tmp).st_dev == os.stat(os.path.dirname(path)).st_dev else __import__('shutil').copyfile(tmp, path + '.tmp~')
    os.replace(path + '.tmp~', path)
    niv = [sum(v for k, v in tris.items() if (k.endswith(s) if s else not k.endswith(('_L1', '_L2')))) for s in ('', '_L1', '_L2')]
    kb = os.path.getsize(path) / 1024
    L.log('tp: %s  tris %s  %.1f KB  %s' % (path, niv, kb, 'OK' if not prob else prob))
    fila = {'file': 'tp/%s_tp.glb' % WID, 'tris': niv[0], 'lodTris': niv, 'sizeKB': round(kb, 1),
            'nodes': sorted(n for n in names if n), 'texture': '%d base/normal/ORM (webp), 1 material' % RES,
            'checks': 'ok' if not prob else prob}
    if OUT:
        # trozo que el servidor de pruebas funde encima del manifiesto (y que se copia a mano al publicar)
        f = os.path.join(OUT, 'weapons_manifest.mas.tp.json')
        d = json.load(open(f)) if os.path.exists(f) else {}
        d[WID] = {'tp': fila}
        json.dump(d, open(f + '.tmp~', 'w'), indent=1, ensure_ascii=False)
        os.replace(f + '.tmp~', f)
    else:
        data = json.load(open(L.MANIFEST)) if os.path.exists(L.MANIFEST) else {}
        entry = data.get(WID, {'file': WID + '.glb'})
        entry['tp'] = fila
        L.update_manifest(WID, entry)
    if not NORENDER:
        sc = L.setup_cycles(samples=64, denoise=True)
        ms = [imp[k] for k in tris if not k.endswith(('_L1', '_L2'))]
        for k in tris:
            imp[k].hide_render = imp[k] not in ms
        mn, mx = L.bbox_objs(ms)
        ctr = (mn + mx) / 2
        L.make_world('studio', rot_z=140)
        d = Vector((-1.0, 0.85, 0.55)).normalized()
        L.make_camera('CamTP', ctr + d * L.frame_dist(mn, mx, -d, 70, margin=1.0), ctr, lens=70)
        sc.view_settings.view_transform = 'AgX'
        L.render_still(os.path.join(BUILD if OUT else L.RENDER_DIR, WID + '_tp.png'), res=(1200, 675), samples=64)
    L.log('tp terminado en %.1f s (1ª persona %d tri -> %s)' % (time.time() - t0, n_high, niv))


if __name__ == '__main__':
    main()
