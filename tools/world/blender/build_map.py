"""Blender 5.x headless level builder (map "calle_del_sol" by default).

  blender -b --factory-startup -P tools/world/blender/build_map.py -- [--map calle_del_sol] [--level lvl.level]
          [--bake none|fast|full] [--samples N] [--only W1a,W1b] [--out dir] [--cpu]

  --map    id del mapa: nombres de salida (<map>.glb, <map>.json, <map>_lm0.webp), cielo <map>_sky.json y la caché
           del horneado (_cache/build/<map>/)
  --cpu    hornea en CPU (también con BDB_CPU=1): la GPU es compartida y Cycles falla si no queda VRAM
  --level  módulo Python del generador (en tools/world/blender/): build(only) -> (Builder, ctx, lots) y un `LY`
           con PLAY, spawns() y MENU_CAMERAS (ver docs/assets/WORLD.md → «Cómo construir y hornear un mapa nuevo»)

Stages:
  1. pure-Python generation (lvl.level) -> buckets of polygons in game coordinates
  2. merge buckets (untextured materials -> 'flat'), create Blender meshes (UV0 metres, COLOR_0 tint)
  3. (optional) lightmap UV1 + Cycles bake of indirect light (see bake.py)
  4. export GLB (meshopt) to public/assets/env/maps/<map>.glb + gameplay JSON
"""
import bpy
import importlib
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_WORLD = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(TOOLS_WORLD, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS_WORLD)

from lvl import geo  # noqa: E402

level = None    # módulo del generador (--level), lo carga main()
import matlib  # noqa: E402

MAP_ID = 'calle_del_sol'
OUT_DIR = os.path.join(ROOT, 'public', 'assets', 'env', 'maps')
CACHE = os.path.join(TOOLS_WORLD, '_cache', 'build')

# untextured materials merged into one 'flat' material: albedo = COLOR_0.rgb, roughness = COLOR_0.a
MERGE_FLAT = {'iron': 0.55, 'paint': 0.42, 'plastic': 0.38}


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    a = dict(bake='none', only=None, out=OUT_DIR, samples=None, nojson=False, map=MAP_ID, level='lvl.level')
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == '--bake':
            a['bake'] = argv[i + 1]; i += 2
        elif k == '--only':
            a['only'] = argv[i + 1].split(','); i += 2
        elif k == '--out':
            a['out'] = argv[i + 1]; i += 2
        elif k == '--samples':
            a['samples'] = int(argv[i + 1]); i += 2
        elif k == '--cpu':
            a['cpu'] = True; i += 1
        elif k == '--nogrid':
            a['nogrid'] = True; i += 1
        elif k == '--map':
            a['map'] = argv[i + 1]; i += 2
        elif k == '--level':
            a['level'] = argv[i + 1]; i += 2
        else:
            i += 1
    return a


def geometric_normals(b):
    # suaves donde las caras son suaves (cilindros, tubos, piezas de torno): antes salían planas en cuanto el cubo de
    # destino traía normales propias
    return geo.corner_normals(b.verts, b.polys, b.smooth)


def merged_buckets(B):
    out = {}
    for (mat, mode, cell), b in B.buckets.items():
        if b.npoly == 0:
            continue
        m2 = mat
        rough = None
        if mat in MERGE_FLAT:
            m2 = 'flat'
            rough = MERGE_FLAT[mat]
        key = (m2, mode, cell)
        tgt = out.get(key)
        if tgt is None:
            tgt = out[key] = geo.Bucket(key)
        base = tgt.nverts()
        # normales propias (terreno, follaje): si un cubo las trae y otro no, el que no las trae aporta las geométricas
        if b.nrm is not None or tgt.nrm is not None:
            if tgt.nrm is None:
                tgt.nrm = geometric_normals(tgt)
            tgt.nrm.extend(b.nrm if b.nrm is not None else geometric_normals(b))
        tgt.verts.extend(b.verts)
        for p in b.polys:
            tgt.polys.append(tuple(i + base for i in p))
        tgt.uv.extend(b.uv)
        if rough is None:
            tgt.col.extend(b.col)
        else:
            c = b.col
            for i in range(0, len(c), 4):
                tgt.col.extend((c[i], c[i + 1], c[i + 2], rough))
        tgt.smooth.extend(b.smooth)
        if b.isl is not None or tgt.isl is not None:   # islas de lightmap desenrolladas (bóvedas): ids únicos del Builder
            if tgt.isl is None:
                tgt.isl = [0] * tgt.npoly
            tgt.isl.extend(b.isl if b.isl is not None else [0] * b.npoly)
        tgt.npoly += b.npoly
    return out


def material_for(name, mat, mode, avg_albedo):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    # albedo = avg texture albedo x vertex tint (for the bake); runtime replaces the material entirely
    attr = nt.nodes.new('ShaderNodeVertexColor')
    attr.layer_name = 'Col'
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 1.0
    mix.inputs['A'].default_value = (*avg_albedo, 1.0)
    nt.links.new(attr.outputs['Color'], mix.inputs['B'])
    nt.links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.85
    m['bdb_mat'] = mat
    m['bdb_mode'] = mode
    return m


def make_mesh(name, b, smooth_all=False):
    nv = b.nverts()
    me = bpy.data.meshes.new(name)
    # game (x, y, z) -> blender (x, -z, y)
    v = b.verts
    co = [0.0] * (nv * 3)
    co[0::3] = v[0::3]
    co[1::3] = [-z for z in v[2::3]]
    co[2::3] = v[1::3]
    me.vertices.add(nv)
    me.vertices.foreach_set('co', co)
    loops = []
    starts = []
    totals = []
    for p in b.polys:
        starts.append(len(loops))
        totals.append(len(p))
        loops.extend(p)
    me.loops.add(len(loops))
    me.loops.foreach_set('vertex_index', loops)
    me.polygons.add(len(b.polys))
    me.polygons.foreach_set('loop_start', starts)
    me.polygons.foreach_set('use_smooth', b.smooth)
    uv = me.uv_layers.new(name='UVMap')
    uv.data.foreach_set('uv', b.uv)
    col = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    col.data.foreach_set('color', b.col)
    me.color_attributes.active_color = col
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    if getattr(b, 'isl', None) is not None and any(b.isl) and len(me.polygons) == len(b.isl):
        a = me.attributes.new('lm_island', 'INT', 'FACE')   # bake.unwrap: una isla por id, colocada según UV0
        a.data.foreach_set('value', b.isl)
    if b.nrm is not None:
        n = b.nrm
        # per-corner normals in game coords -> blender (x, -z, y)
        cn = [(n[i], -n[i + 2], n[i + 1]) for i in range(0, len(n), 3)]
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.normals_split_custom_set(cn)
    return me


def build_scene(B, mats_json):
    bk = merged_buckets(B)
    coll = bpy.data.collections.new('level')
    bpy.context.scene.collection.children.link(coll)
    objs = []
    for (mat, mode, cell), b in sorted(bk.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        info = mats_json.get(mat, {})
        avg = tuple(info.get('avg', matlib.FLAT.get(mat, (0.5, 0.5, 0.5))))[:3] if mat != 'flat' else (1.0, 1.0, 1.0)
        mname = f'{mat}.{mode}'
        oname = f'{mat}.{mode}.{cell[0]}_{cell[1]}'
        me = make_mesh(oname, b)
        me.materials.append(material_for(mname, mat, mode, avg))
        ob = bpy.data.objects.new(oname, me)
        ob['mat'] = mat
        ob['mode'] = mode
        if mode == 'nb' and mat in getattr(level, 'BACKDROP', ()):
            ob['backdrop'] = True     # horizonte: el motor lo pinta sin colisión, navmesh ni sombra
        ob['surface'] = getattr(level, 'SURFACE', {}).get(mat, 'metal' if mat == 'flat' else 'concrete')
        coll.objects.link(ob)
        objs.append(ob)
    return objs


def precision_glb(bits=18):
    """El exportador de Blender 5.3 comprime las posiciones a 12 bits: a 32 m del centro redondea a 1,6 cm y a 64 m a 3 cm, y se comen
    molduras, carteles y objetos pequeños. Con 18 bits el paso es de medio milímetro (GLB +9 %). Solo cambia POSITION."""
    try:
        from io_scene_gltf2.io.exp import meshopt as M
    except ImportError:
        print('[build] aviso: no encuentro el compresor del exportador; las posiciones saldrán redondeadas a centímetros')
        return
    if getattr(M, '_bdb', False):
        return
    M._bdb, normal, codifica = True, M.EXP_FILTER_BITS, M.MeshoptEncoder.encode_attribute

    def encode_attribute(nombre, *a, **k):
        M.EXP_FILTER_BITS = bits if nombre == 'POSITION' else normal
        try:
            return codifica(nombre, *a, **k)
        finally:
            M.EXP_FILTER_BITS = normal
    M.MeshoptEncoder.encode_attribute = staticmethod(encode_attribute)


def export_glb(path):
    precision_glb()
    bpy.ops.export_scene.gltf(
        filepath=path, export_format='GLB', export_extras=True, export_yup=True, export_apply=False,
        export_texcoords=True, export_normals=True, export_tangents=False, export_materials='EXPORT',
        export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_attributes=True,
        export_meshopt_compression_enable=True, export_animations=False, export_image_format='NONE',
        export_cameras=False, export_lights=False)


def gameplay_json(B, ctx, lots, path, map_id=MAP_ID, LY=None):
    if LY is None:
        from lvl import layout as LY
    data = dict(
        id=map_id, version=1,
        name=getattr(LY, 'NAME', map_id),
        minimap=dict(file=f'{map_id}_minimap.png', bounds=list(getattr(LY, 'MINIMAP_BOUNDS', (-60.0, -76.0, 60.0, 84.0)))),
        play=LY.PLAY,
        spawns=LY.spawns(),
        menuCameras=LY.MENU_CAMERAS,
        colliders=B.colliders,
        cover=getattr(ctx, 'cover', []),
        props=ctx.props,
        markers=B.markers + getattr(ctx, 'markers', []),
        lights=[L for L in getattr(ctx, 'lights', []) if not L.get('rebote')],     # las de `rebote` son solo para el horno
        audio=getattr(ctx, 'audio', None),
        bake=getattr(ctx, 'bake', None),
        probes=B.probes,
        rooms=getattr(ctx, 'rooms', []),
    )
    if getattr(ctx, 'arboles', None):            # {planta del kit: [x, y, z, giro, escala, …]}: las dibuja src/world/impostors.js
        data['arboles'] = ctx.arboles
    data.update(getattr(ctx, 'extra', None) or {})   # campos propios de un mapa (lvl_costa/cl_mar.py: `mar`)
    with open(path, 'w') as f:
        json.dump(data, f, separators=(',', ':'))


def main():
    a = parse_args()
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global level
    level = importlib.import_module(a['level'])
    map_id = a['map']
    B, ctx, lots = level.build(a['only'])
    print(f'[build] generated {len(B.buckets)} buckets, {B.tri_count} tris in {time.time() - t0:.1f}s')
    mats_json = json.load(open(os.path.join(ROOT, 'public', 'assets', 'env', 'textures', 'materials.json')))
    mats_json = mats_json.get('materials', mats_json)
    objs = build_scene(B, mats_json)
    print(f'[build] {len(objs)} objects in {time.time() - t0:.1f}s')
    ctx.bake = None
    os.makedirs(a['out'], exist_ok=True)     # el horneado ya escribe aquí (desgaste)
    if a['bake'] != 'none':
        import bake
        ctx.bake = bake.run(objs, a, ROOT, map_id, props=ctx.props, lights=getattr(ctx, 'lights', []))
    glb = os.path.join(a['out'], f'{map_id}.glb')
    export_glb(glb)
    gameplay_json(B, ctx, lots, os.path.join(a['out'], f'{map_id}.json'), map_id, getattr(level, 'LY', None))
    print(f'[build] exported {glb} ({os.path.getsize(glb) / 1e6:.1f} MB) in {time.time() - t0:.1f}s')
    if a['bake'] != 'none' and not a['only'] and not a.get('nogrid'):
        # rejilla de luz de lo no horneado (lightgrid.py): en otro Blender y con el mapa ya escrito, para que un fallo no cueste nada
        import subprocess
        import bake
        turno = os.path.join(ROOT, 'tools', 'blender', 'turno_gpu.py')
        cmd = [bpy.app.binary_path, '-b', '--factory-startup'] + (['-P', turno] if os.environ.get('BDB_GPU_TURN') else [])
        cmd += ['-P', os.path.join(HERE, 'lightgrid.py'), '--', '--map', map_id, '--level', a['level'], '--out', a['out'],
                '--samples', str(a['samples'] or bake.QUALITY[a['bake']]['samples'])] + (['--cpu'] if a.get('cpu') else [])
        r = subprocess.run(cmd)
        print(f'[build] light grid: {"ok" if r.returncode == 0 else f"FAILED ({r.returncode})"}')


if __name__ == '__main__':
    main()
