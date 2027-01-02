"""Cycles (CUDA) bake of the static lighting of calle_del_sol.

What is baked (the real-time sun stays real-time, so nothing is counted twice):
  * 'lm' objects (big surfaces): UV1 lightmap atlas (smart project + pack, shared by all objects)
  * 'vc' objects (details): per-corner light in the float attribute _LIGHT (glTF custom attribute)
  value = irradiance E (same units as three.js: a white Lambert surface shows albedo * E / pi)
        = pi * (indirect diffuse with sun + sky  +  direct diffuse from the sky only)
Kit props (cars...) are added as occluders so they ground themselves in the lightmap.

Encoding: lossless WebP (VP8L), lmencode.py: per channel code = (log2 E + 12) / 15 with a +-1-code TPDF dither
(random per texel, same on R, G, B; runtime: E = 2^(texel * lmLogStops + lmLogMin), texture sampled linear,
JSON bake.lmEncoding = 'log2').
Denoise: per-island noise filter (lmfilter.py) on the indirect and sky passes, then OpenImageDenoise through the
compositor (Denoise node) with a world-normal guide.

Luces con la marca `horno` (fotometria.py; mapas de noche): su luz DIRECTA también se hornea, en una pasada aparte sin cielo ni sol, y no
van en tiempo real. Ningún mapa sin esa marca cambia en nada.

Called from build_map.py:  bake.run(objs, args, ROOT, MAP_ID) -> dict stored in the map JSON as `bake`.
"""
import bpy
import bmesh
import json
import math
import os
import time

import numpy as np

QUALITY = {
    # size of the lightmap atlas, samples for the lightmap, samples for the vertex bake
    'fast': dict(size=2048, samples=48, vsamples=48, margin=3),
    'full': dict(size=4096, samples=256, vsamples=160, margin=4),
}
LM_MAX = 6.0          # legacy sRGB encoding only (E / LM_MAX); the lightmap is now stored log2-encoded:
# (lmencode.py: code 0 = E 2^-12, code 255 = E 2^3; 15 stops / 255 codes = 4.2 % per code everywhere. sRGB put the
#  interiors (E/6 < 0.003) in its linear toe: 10-60 % per code, so the dither and the rounding showed as a regular
#  dot pattern once the GI curve and auto-exposure lifted them)
CELLS = []            # lightmap packing cells of the last unwrap (lmpack), for the per-island filter


def log(*a):
    print('[bake]', *a, flush=True)


# --------------------------------------------------------------------------------------------- scene
def setup_cycles(sc, cfg):
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'CUDA'
    prefs.get_devices()
    # --cpu o BDB_CPU=1: la GPU es compartida con otros procesos y Cycles falla sin VRAM (horneado en CPU, más lento)
    cpu = cfg.get('cpu') or os.environ.get('BDB_CPU') == '1'
    for d in prefs.devices:
        d.use = d.type == 'CUDA' and not cpu
    sc.cycles.device = 'GPU' if any(d.use for d in prefs.devices) else 'CPU'
    if sc.cycles.device == 'CPU':
        sc.render.threads_mode = 'AUTO'
    sc.cycles.samples = cfg['samples']
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 0
    sc.cycles.transmission_bounces = 0
    sc.cycles.volume_bounces = 0
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.sample_clamp_indirect = 8.0
    sc.cycles.use_light_tree = True
    bk = sc.render.bake
    bk.margin = cfg['margin']
    bk.margin_type = 'EXTEND'
    bk.use_clear = True
    log('device', sc.cycles.device, [d.name for d in prefs.devices if d.use])


def setup_world(sc, hdr_path, strength=1.0):
    w = bpy.data.worlds.new('bake_sky')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes['Background']
    env = nt.nodes.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(hdr_path)
    env.interpolation = 'Linear'
    nt.links.new(env.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = strength
    return bg


def setup_sun(sc, info, gain=1.0):
    d = info['sunDirection']                       # towards the sun, game coords
    bd = (d[0], -d[2], d[1])                       # blender coords
    e = info['sunIrradiance']
    lum = 0.2126 * e[0] + 0.7152 * e[1] + 0.0722 * e[2]
    L = bpy.data.lights.new('bake_sun', 'SUN')
    L.energy = lum * gain
    L.color = tuple(info['sunColorHdri'])
    L.angle = math.radians(1.2)
    ob = bpy.data.objects.new('bake_sun', L)
    sc.collection.objects.link(ob)
    # the lamp shines along its local -Z: local +Z must point towards the sun
    from mathutils import Vector
    ob.rotation_euler = Vector(bd).to_track_quat('Z', 'Y').to_euler()
    return ob


def add_practical_lights(sc, lights):
    """PointLights del mapa (data.lights) para las pasadas de luz INDIRECTA: en tiempo real World.js pone la luz
    directa de cada una (PointLight sin sombras, misma intensidad); aquí se hornea solo su rebote, coherente con
    ella. Unidades: three (candela, E = I/d²) → Cycles (W, E = P/(4π d²)): P = 4π·I (la escala S de la escena se
    aplica en tiempo real a las dos por igual). Se ocultan en las pasadas de luz directa (cielo)."""
    out = []
    for i, L in enumerate(lights or []):
        if L.get('horno'):                         # luz directa horneada: forma y reparto de verdad (fotometria.py)
            import fotometria
            for ob in fotometria.crea(sc, i, L):
                ob['horno'] = 1
                out.append(ob)
            continue
        ld = bpy.data.lights.new(f'bake_practical_{i}', 'POINT')
        ld.energy = 4.0 * math.pi * float(L.get('intensity', 1.0))
        ld.color = tuple(L.get('color', (1.0, 1.0, 1.0)))
        ld.shadow_soft_size = 0.06
        try:
            ld.use_soft_falloff = False
        except Exception:   # noqa: BLE001
            pass
        ob = bpy.data.objects.new(f'bake_practical_{i}', ld)
        x, y, z = L['p']
        ob.location = (x, -z, y)
        sc.collection.objects.link(ob)
        out.append(ob)
    log('practical lights', len(out))
    return out


def horneadas(practical):
    """Las lámparas cuya luz directa va horneada (marca `horno`)."""
    return [o for o in practical if o.get('horno')]


class SoloLamparas:
    """Mientras dura, en la escena solo alumbran las lámparas horneadas: ni cielo, ni sol, ni las luces en tiempo real."""

    def __init__(self, sc, sun, practical):
        self.bg = sc.world.node_tree.nodes['Background'].inputs['Strength']
        self.fuera = [sun] + [o for o in practical if not o.get('horno')]
        self.dentro = horneadas(practical)

    def __enter__(self):
        self.antes = (self.bg.default_value, [(o, o.hide_render) for o in self.fuera + self.dentro])
        self.bg.default_value = 0.0
        for o in self.fuera:
            o.hide_render = True
        for o in self.dentro:
            o.hide_render = False

    def __exit__(self, *exc):
        self.bg.default_value = self.antes[0]
        for o, h in self.antes[1]:
            o.hide_render = h
        return False


# --------------------------------------------------------------------------------------------- materials
def deja_pasar_luz(objs):
    """Solo con lámparas horneadas: la tela de toldos y lonas deja pasar el 30 % de la luz con su color, los vidrios toda,
    y las calcas que flotan sobre el suelo no le hacen sombra."""
    for ob in objs:
        mat = ob.get('mat') or ''
        if mat in ('mp_calcas', 'mp_pintadas', 'mp_pinaza', 'mp_pintura', 'mp_pintura_tactica', 'mp_vidrio', 'mp_luz', 'shopglass'):
            for k in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_shadow', 'visible_volume_scatter'):
                setattr(ob, k, False)
        if mat not in ('mp_lona', 'mp_esfera_lona'):
            continue
        for m in ob.data.materials:
            if m is None or not m.node_tree or m.node_tree.nodes.get('bake_tela'):
                continue
            nt = m.node_tree
            out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
            bsdf = nt.nodes.get('Principled BSDF')
            if out is None or bsdf is None:
                continue
            tr, mx = nt.nodes.new('ShaderNodeBsdfTranslucent'), nt.nodes.new('ShaderNodeMixShader')
            mx.name = 'bake_tela'
            mx.inputs[0].default_value = 0.30
            c = bsdf.inputs['Base Color']
            if c.is_linked:
                nt.links.new(c.links[0].from_socket, tr.inputs['Color'])
            else:
                tr.inputs['Color'].default_value = c.default_value
            nt.links.new(bsdf.outputs[0], mx.inputs[1])
            nt.links.new(tr.outputs[0], mx.inputs[2])
            nt.links.new(mx.outputs[0], out.inputs['Surface'])


def luminarias_sin_sombra(sc):
    """Solo con lámparas horneadas: la farola o la guirnalda que lleva la lámpara dentro no puede taparla."""
    for ob in sc.objects:
        if ob.name.startswith('kit_') and any(k in ob.name for k in ('farola', 'guirnalda', 'bombilla', 'aplique', 'lampara')):
            ob.visible_shadow = False


def hide_from_rays(objs):
    """Decals float 1 cm over the ground: they must not occlude the surfaces under them. The fountain water is
    see-through at runtime (Fresnel opacity): as an opaque lid it left the basin floor and walls unlit (black)."""
    for ob in objs:
        if ob.get('mat') in ('decals', 'alb_calcas', 'water', 'emit', 'mp_calcas', 'mp_pintadas', 'mp_pinaza'):
            for k in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_shadow',
                      'visible_volume_scatter'):
                try:
                    setattr(ob, k, False)
                except Exception:
                    pass


def add_ground_occluder(sc, holes, y=-0.04, ext=160.0):
    """Bake-only dark plane just under the ground. Closed buildings have no floor (saves lightmap space), so
    without it the world's lower hemisphere would light their insides and leak through door/window reveals."""
    rects = [(-ext, -ext, ext, ext)]
    for (hx0, hz0, hx1, hz1) in holes:        # game (x, z) rects to keep open (metro pit)
        out = []
        for (x0, z0, x1, z1) in rects:
            if hx1 <= x0 or hx0 >= x1 or hz1 <= z0 or hz0 >= z1:
                out.append((x0, z0, x1, z1))
                continue
            if hx0 > x0:
                out.append((x0, z0, hx0, z1))
            if hx1 < x1:
                out.append((hx1, z0, x1, z1))
            if hz0 > z0:
                out.append((max(x0, hx0), z0, min(x1, hx1), hz0))
            if hz1 < z1:
                out.append((max(x0, hx0), hz1, min(x1, hx1), z1))
        rects = out
    verts, faces = [], []
    for (x0, z0, x1, z1) in rects:
        k = len(verts)
        # game (x, y, z) -> blender (x, -z, y); CCW seen from above (+Z blender)
        verts += [(x0, -z1, y), (x1, -z1, y), (x1, -z0, y), (x0, -z0, y)]
        faces.append((k, k + 1, k + 2, k + 3))
    me = bpy.data.meshes.new('kit_ground_occluder')
    me.from_pydata(verts, [], faces)
    mat = bpy.data.materials.new('bake_ground_dark')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.12, 0.11, 0.1, 1)
    me.materials.append(mat)
    ob = bpy.data.objects.new('kit_ground_occluder', me)
    sc.collection.objects.link(ob)
    log('ground occluder', len(rects), 'rects')
    return ob


def prepare_materials(objs, root):
    """Bake-time tweaks: alpha-tested foliage cards, clear glass is a dark mirror (treated as diffuse dark)."""
    fol = os.path.join(root, 'public', 'assets', 'env', 'textures', 'foliage', 'albedo.webp')
    done = set()
    for ob in objs:
        for m in ob.data.materials:
            if m is None or m.name in done:
                continue
            done.add(m.name)
            if m.get('bdb_mat') == 'netting':
                # malla de andamio: cubre ~65 %, deja pasar el resto de la luz (transparencia estocástica de Cycles)
                bsdf = m.node_tree.nodes.get('Principled BSDF')
                bsdf.inputs['Alpha'].default_value = 0.65
                continue
            if m.get('bdb_mat') == 'foliage' and os.path.exists(fol):
                nt = m.node_tree
                bsdf = nt.nodes.get('Principled BSDF')
                tex = nt.nodes.new('ShaderNodeTexImage')
                tex.image = bpy.data.images.load(fol, check_existing=True)
                uvn = nt.nodes.new('ShaderNodeUVMap')
                uvn.uv_map = 'UVMap'
                nt.links.new(uvn.outputs['UV'], tex.inputs['Vector'])
                nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
                try:
                    m.surface_render_method = 'DITHERED'
                except Exception:
                    pass


def add_kit_occluders(sc, props, root):
    """Instances of the env-kit props (LOD1) as occluders for the bake (removed again before the export).
    Vehicles / furniture: plain grey. Vegetation (manifest category 'vegetation'): its own imported materials, so
    the alpha-card leaves cast dappled, partial occlusion instead of solid grey slabs (orange tree canopies,
    pots on sills) and bounce their own colour."""
    man_p = os.path.join(root, 'public', 'assets', 'env', 'props', 'props_manifest.json')
    if not os.path.exists(man_p):
        return []
    man = json.load(open(man_p)).get('props', {})
    grey = bpy.data.materials.new('bake_kit_grey')
    grey.use_nodes = True
    grey.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.25, 0.25, 1)
    coll = bpy.data.collections.new('bake_kit')
    sc.collection.children.link(coll)
    meshes = {}
    out = []
    for p in props:
        if p.get('kind') != 'kit' or p.get('id') not in man:
            continue
        pid = p['id']
        if pid not in meshes:
            path = os.path.join(root, 'public', 'assets', 'env', 'props', man[pid]['file'])
            before = set(bpy.data.objects)
            try:
                bpy.ops.import_scene.gltf(filepath=path)
            except Exception as e:
                log('kit import failed', pid, e)
                meshes[pid] = None
                continue
            new = [o for o in bpy.data.objects if o not in before]
            cand = [o for o in new if o.type == 'MESH' and o.name.endswith('_LOD1')] or \
                   [o for o in new if o.type == 'MESH' and o.name.endswith('_LOD0')] or \
                   [o for o in new if o.type == 'MESH' and o.name != 'COL']
            ms = []
            veg = man[pid].get('category') == 'vegetation'
            for o in cand:
                me = o.data.copy()
                me.transform(o.matrix_world)
                if not veg:
                    me.materials.clear()
                    me.materials.append(grey)
                ms.append(me)
            for o in new:
                bpy.data.objects.remove(o, do_unlink=True)
            meshes[pid] = ms
        for me in meshes[pid] or []:
            ob = bpy.data.objects.new(f'kit_{pid}', me)
            x, y, z = p['pos']
            ob.location = (x, -z, y)
            ob.rotation_euler = (0.0, 0.0, p.get('yaw', 0.0))
            if p.get('up'):   # apoyado en una cuesta (igual que src/world/props.js)
                import mathutils
                ux, uy, uz = p['up']
                q = mathutils.Vector((0, 0, 1)).rotation_difference(mathutils.Vector((ux, -uz, uy)))
                ob.rotation_euler = (q @ mathutils.Quaternion((0, 0, 1), p.get('yaw', 0.0))).to_euler()
            sc_ = float(p.get('scale', 1.0) or 1.0)
            ob.scale = (sc_, sc_, sc_)
            coll.objects.link(ob)
            out.append(ob)
    log('kit occluders', len(out))
    return out


# --------------------------------------------------------------------------------------------- UV1
def unwrap(lm_objs, cfg, play=None):
    """UV1 'LM' for all lightmapped objects in one shared atlas (lmpack: planar islands + shelf packing)."""
    import lmpack
    t = time.time()
    data = []
    for ob in lm_objs:
        me = ob.data
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        nf = len(me.polygons)
        ls = np.empty(nf, np.int64)
        lt = np.empty(nf, np.int64)
        me.polygons.foreach_get('loop_start', ls)
        me.polygons.foreach_get('loop_total', lt)
        nrm = np.empty(nf * 3)
        me.polygons.foreach_get('normal', nrm)
        nrm = nrm.reshape(-1, 3)
        cen = np.empty(nf * 3)
        me.polygons.foreach_get('center', cen)
        cen = cen.reshape(-1, 3)
        lvi = np.empty(len(me.loops), np.int64)
        me.loops.foreach_get('vertex_index', lvi)
        # texel-density importance: full density where players are, less on high walls / roofs / backdrop
        imp = np.ones(nf)
        zc = cen[:, 2]
        imp[(zc > 12.0)] = 0.6
        imp[(nrm[:, 2] > 0.5) & (zc > 8.0)] = 0.45
        if play:
            x0, z0, x1, z1 = play['x0'] - 3, play['z0'] - 3, play['x1'] + 3, play['z1'] + 3
            gx, gz = cen[:, 0], -cen[:, 1]
            out = (gx < x0) | (gx > x1) | (gz < z0) | (gz > z1)
            imp[out] = np.minimum(imp[out], 0.3)
        d = dict(co=co, ls=ls, lt=lt, lvi=lvi, nrm=nrm, imp=imp)
        at = me.attributes.get('lm_island')
        if at is not None and me.uv_layers.get('UVMap') is not None:
            # curved surfaces (vaults): one island per id, laid out by its unrolled UV0 (metres) -> no seam per facet
            grp = np.zeros(nf, np.int64)
            at.data.foreach_get('value', grp)
            src = np.empty(len(me.loops) * 2)
            me.uv_layers['UVMap'].data.foreach_get('uv', src)
            d['grp'], d['src'] = grp, src.reshape(-1, 2)
        data.append(d)
    uvs, s, n_isl, used, cells = lmpack.pack(data, cfg['size'], margin=cfg['margin'])
    CELLS[:] = cells
    for ob, uv in zip(lm_objs, uvs):
        layer = ob.data.uv_layers.new(name='LM')
        layer.data.foreach_set('uv', uv.ravel())
    area = sum(float(np.sum([p.area for p in ob.data.polygons])) for ob in lm_objs)
    log(f'unwrap {len(lm_objs)} objects, {area:.0f} m2, {n_isl} islands, atlas use {used * 100:.0f}%, '
        f'{s:.1f} texels/m in {time.time() - t:.1f}s')
    return s


# --------------------------------------------------------------------------------------------- bake passes
def select_only(objs):
    for ob in bpy.context.scene.objects:
        ob.select_set(False)
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def set_bake_image(objs, img):
    done = set()
    for ob in objs:
        for m in ob.data.materials:
            if m.name in done:
                continue
            done.add(m.name)
            nt = m.node_tree
            node = nt.nodes.get('bake_target')
            if node is None:
                node = nt.nodes.new('ShaderNodeTexImage')
                node.name = 'bake_target'
            node.image = img
            nt.nodes.active = node


def _free_vram_mb():
    import subprocess
    try:
        out = subprocess.run(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'],
                             capture_output=True, text=True, timeout=20).stdout
        return int(out.split()[0])
    except Exception:
        return 1 << 20


def _external_turn():
    """Clase `Turno` de tools/blender/turno_gpu.py si ese gancho está cargado (`gpu.sh blender …`): envuelve
    bpy.ops.object.bake y ya pide el turno él. Tomarlo otra vez aquí con flock sobre los mismos ficheros dejaría
    al proceso esperándose a sí mismo, así que en ese caso se usa su `Turno` (reentrante)."""
    op = getattr(bpy.ops.object, 'bake', None)
    call = getattr(type(op), '__call__', None)
    t = getattr(call, '__globals__', {}).get('Turno') if call else None
    return t if isinstance(t, type) else None


class _GpuTurn:
    """Turno de horneado de la GPU compartida solo mientras dura cada pasada de Cycles (mismo protocolo que
    tools/blender/turno_gpu.py: gpu.bake exclusivo, torno gpu.gate al entrar, gpu.lock compartido con las capturas
    y espera a que haya VRAM libre). BDB_GPU_TURN = carpeta de esos ficheros;
    sin la variable (o en CPU) no hace nada. Así un horneado largo se trocea solo: entre pasada y pasada (filtros,
    desgaste, exportación) entran los demás sin repetir trabajo. Funciona igual lanzado a mano con BDB_GPU_TURN
    que con `gpu.sh blender` (entonces delega en el `Turno` de turno_gpu.py)."""

    depth = 0          # reentrante: un turno abierto (p. ej. todas las pasadas por vértice) cubre las de dentro

    def __enter__(self):
        import fcntl
        d = os.environ.get('BDB_GPU_TURN')
        self.fds = []
        self.ext = None
        _GpuTurn.depth += 1
        if not d or bpy.context.scene.cycles.device != 'GPU' or _GpuTurn.depth > 1:
            return self
        T = _external_turn()
        if T is not None:
            self.ext = T()
            self.ext.__enter__()
            return self
        # mismo protocolo que tools/blender/turno_gpu.py: un horneado a la vez (gpu.bake), torno solo mientras se
        # entra, cerrojo compartido con las capturas y espera a que quede VRAM libre (BDB_GPU_MB, 3200 MB)
        for name, mode in (('gpu.bake', fcntl.LOCK_EX), ('gpu.gate', fcntl.LOCK_EX), ('gpu.lock', fcntl.LOCK_SH)):
            f = open(os.path.join(d, name), 'a')
            fcntl.flock(f, mode)
            self.fds.append(f)
        need, t1 = int(os.environ.get('BDB_GPU_MB', '3200')), time.time()
        while _free_vram_mb() < need and time.time() - t1 < 300:
            time.sleep(2)
        gate = self.fds.pop(1)
        fcntl.flock(gate, fcntl.LOCK_UN)
        gate.close()
        self.t = time.time()
        return self

    def __exit__(self, *exc):
        import fcntl
        _GpuTurn.depth -= 1
        if self.ext is not None:
            self.ext.__exit__(None, None, None)
        for f in reversed(self.fds):
            fcntl.flock(f, fcntl.LOCK_UN)
            f.close()
        if self.fds and time.time() - self.t > 30:
            log(f'turno de GPU {time.time() - self.t:.0f}s')
        return False


def _bake(kind):
    """bpy.ops.object.bake con reintentos: la GPU es compartida con otros procesos y Cycles puede quedarse sin
    VRAM al abrir una pasada; espera 2 min y reintenta (BDB_GPU_RETRIES, 8 por defecto) y, si sigue sin memoria,
    termina en CPU. Cada intento toma su turno de GPU (BDB_GPU_TURN, ver _GpuTurn)."""
    sc = bpy.context.scene
    tries = int(os.environ.get('BDB_GPU_RETRIES', '8'))
    for attempt in range(tries + 1):
        try:
            with _GpuTurn():
                return bpy.ops.object.bake(type=kind)
        except RuntimeError as e:
            msg = str(e)
            if sc.cycles.device != 'GPU' or ('memory' not in msg.lower() and 'CUDA' not in msg):
                raise
            if attempt < tries:
                log('bake', kind, f'GPU sin memoria, reintento {attempt + 1}/{tries} en 120 s')
                time.sleep(120)
            else:
                log('bake', kind, 'GPU sin memoria: sigo en CPU')
                sc.cycles.device = 'CPU'
    with _GpuTurn():
        return bpy.ops.object.bake(type=kind)


def joined_copy(objs, name='bake_joined'):
    """Copia UNIDA de los objetos del lightmap para hornear: Blender abre una sesión de Cycles por objeto y, con la
    GPU compartida, cada sesión nueva puede no conseguir contexto CUDA a mitad de la pasada (se perdía todo lo
    hecho). Con un solo objeto la memoria se reserva al empezar y la pasada termina. Los originales se ocultan
    al render mientras tanto (misma geometría, mismos materiales, misma UV 'LM')."""
    sc = bpy.context.scene
    copies = []
    for ob in objs:
        c = ob.copy()
        c.data = ob.data.copy()
        sc.collection.objects.link(c)
        copies.append(c)
    for ob in sc.objects:
        ob.select_set(False)
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    with bpy.context.temp_override(active_object=copies[0], object=copies[0], selected_objects=copies,
                                   selected_editable_objects=copies):
        bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    j.name = name
    j.data.uv_layers.active = j.data.uv_layers['LM']
    for ob in objs:
        ob.hide_render = True
    log(f'joined {len(objs)} lightmap objects into one for baking ({len(j.data.polygons)} faces)')
    return j


def drop_joined(j, objs):
    me = j.data
    bpy.data.objects.remove(j, do_unlink=True)
    bpy.data.meshes.remove(me)
    for ob in objs:
        ob.hide_render = False


def bake_pass_each(objs, direct, indirect, target, samples):
    """Luz por vértice de muchos objetos, por tandas y en un mismo turno de GPU (BDB_GPU_TURN). Se hornea una copia con cada cara
    encogida hacia su centro y separada 2 mm (que no proyecta sombra): tomada justo en la esquina, una persiana, una estantería o
    un cierre metidos en su hueco salían negros, porque sus cuatro esquinas tocan la jamba. Y una sesión de Cycles por tanda, no
    por objeto. (Pensado para Albanchez, con más de mil celdas; vale para todos los mapas.)"""
    if target != 'VERTEX_COLORS':
        with _GpuTurn():
            return sum(bake_pass([ob], direct, indirect, target, samples) for ob in objs)
    t, tanda, n = time.time(), [], 0
    with _GpuTurn():
        for ob in objs:
            if not len(ob.data.loops):
                continue
            tanda.append(ob)
            n += len(ob.data.loops)
            if n > 400000:
                _bake_encogidas(tanda, direct, indirect, target, samples)
                tanda, n = [], 0
        if tanda:
            _bake_encogidas(tanda, direct, indirect, target, samples)
    return time.time() - t


def _bake_encogidas(objs, *a):
    P, N, ini, cortes, m0 = [], [], [], [0], 0
    for ob in objs:
        me = ob.data
        nl = len(me.loops)
        co, vi, nor = np.empty(len(me.vertices) * 3), np.empty(nl, np.int32), np.empty(nl * 3)
        me.vertices.foreach_get('co', co)
        me.loops.foreach_get('vertex_index', vi)
        me.corner_normals.foreach_get('vector', nor)
        ls = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get('loop_start', ls)
        M = np.array(ob.matrix_world)
        P.append(co.reshape(-1, 3)[vi] @ M[:3, :3].T + M[:3, 3])
        N.append(nor.reshape(-1, 3) @ M[:3, :3].T)
        ini.append(ls + m0)
        m0 += nl
        cortes.append(m0)
    P, N, ini = (np.concatenate(q) for q in (P, N, ini))
    assert (np.diff(ini) > 0).all(), 'caras desordenadas'
    tot = np.diff(np.append(ini, m0))
    cara = np.repeat(np.arange(len(ini)), tot)
    d = np.add.reduceat(P, ini, 0)[cara] / tot[cara][:, None] - P
    k = np.minimum(.35, .20 / np.maximum(np.linalg.norm(d, axis=1), 1e-9))[:, None]
    me = bpy.data.meshes.new('luz_vertice')
    me.vertices.add(m0)
    me.vertices.foreach_set('co', (P + d * k + N * .002).ravel())
    me.loops.add(m0)
    me.loops.foreach_set('vertex_index', np.arange(m0, dtype=np.int32))
    me.polygons.add(len(ini))
    me.polygons.foreach_set('loop_start', ini.astype(np.int32))
    blanco = bpy.data.materials.get('luz_blanca') or bpy.data.materials.new('luz_blanca')   # los del mapa multiplican por el color de vértice
    blanco.use_nodes = True
    me.materials.append(blanco)
    me.update(calc_edges=True)
    me.normals_split_custom_set(N.tolist())
    me.color_attributes.active_color = me.color_attributes.new('_bake', 'FLOAT_COLOR', 'CORNER')
    j = bpy.data.objects.new('luz_vertice', me)
    bpy.context.scene.collection.objects.link(j)
    for q in ('diffuse', 'glossy', 'transmission', 'shadow', 'volume_scatter'):
        setattr(j, f'visible_{q}', False)
    try:
        bake_pass([j], *a)
        col = np.empty(m0 * 4, np.float32)
        me.color_attributes['_bake'].data.foreach_get('color', col)
    finally:
        bpy.data.objects.remove(j, do_unlink=True)
        bpy.data.meshes.remove(me)
    col = col.reshape(-1, 4)
    for ob, i0, i1 in zip(objs, cortes, cortes[1:]):
        ob.data.color_attributes['_bake'].data.foreach_set('color', col[i0:i1].ravel())


def bake_pass(objs, direct, indirect, target, samples):
    sc = bpy.context.scene
    sc.cycles.samples = samples
    bk = sc.render.bake
    bk.use_pass_direct = direct
    bk.use_pass_indirect = indirect
    bk.use_pass_color = False
    bk.target = target
    select_only(objs)
    t = time.time()
    _bake('DIFFUSE')
    return time.time() - t


def bake_normal(objs, img):
    sc = bpy.context.scene
    sc.cycles.samples = 1
    bk = sc.render.bake
    bk.normal_space = 'OBJECT'
    bk.target = 'IMAGE_TEXTURES'
    set_bake_image(objs, img)
    select_only(objs)
    _bake('NORMAL')


def bake_position(objs, img):
    """Posición (espacio del mundo de Blender) de cada texel del atlas: la usa el mapa de desgaste."""
    sc = bpy.context.scene
    sc.cycles.samples = 1
    bk = sc.render.bake
    bk.target = 'IMAGE_TEXTURES'
    clear = bk.use_clear
    bk.use_clear = False            # conserva el centinela de los texels que no son de ninguna isla
    set_bake_image(objs, img)
    select_only(objs)
    _bake('POSITION')
    bk.use_clear = clear


def wear_map(lm, nrm, N, cache, root, a, map_id, out_dir):
    """Posición + normal del atlas a la caché y mapa de desgaste con tools/world/make_wear.py (Python del sistema:
    numpy + Pillow escriben el WebP RGB sin pérdidas). Devuelve la entrada bake.wear o None."""
    import shutil
    import subprocess
    try:
        pimg = bpy.data.images.new('lm_pos', N, N, float_buffer=True, alpha=True)
        pimg.pixels.foreach_set(np.full(N * N * 4, -9999.0, np.float32))    # centinela: texel fuera de las islas
        bake_position(lm, pimg)
        pos = image_array(pimg)[..., :3].copy()
        bpy.data.images.remove(pimg)
        valid = pos[..., 0] > -9000.0
        log(f'wear: {valid.mean() * 100:.1f} % of the atlas covered by islands (+ bake margin)')
        pg = np.stack([pos[..., 0], pos[..., 2], -pos[..., 1]], -1)          # Blender (x, y, z) -> juego (x, z, -y)
        ng = np.stack([nrm[..., 0], nrm[..., 2], -nrm[..., 1]], -1)
        np.save(os.path.join(cache, 'lm0_pos.npy'), np.clip(np.round(pg * 100), -32767, 32767).astype(np.int16))
        np.save(os.path.join(cache, 'lm0_nrm.npy'), np.clip(np.round(ng * 127), -127, 127).astype(np.int8))
        np.save(os.path.join(cache, 'lm0_wvalid.npy'), valid)
        py = shutil.which('python3') or '/usr/bin/python3'
        cmd = [py, '-P', os.path.join(root, 'tools', 'world', 'make_wear.py'), '--map', map_id,
               '--level', a.get('level', 'lvl.level'), '--out', out_dir, '--nojson']
        env = {k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH')}
        r = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=900)
        for line in (r.stdout + r.stderr).splitlines():
            log(line)
        if r.returncode != 0:
            return None
        return dict(file=f'{map_id}_wear.webp', size=N // 2)
    except Exception as e:   # noqa: BLE001
        log(f'wear map failed: {e}')
        return None


def image_array(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def suaviza(me, e):
    """lmfilter.suaviza_vertices sobre una malla: e = luz (n, 3) por esquina de cara."""
    import lmfilter
    n = len(me.loops)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    vi = np.empty(n, np.int32)
    me.loops.foreach_get('vertex_index', vi)
    nor = np.empty(n * 3, np.float32)
    me.corner_normals.foreach_get('vector', nor)
    ini = np.empty(len(me.polygons), np.int32)
    tot = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_start', ini)
    me.polygons.foreach_get('loop_total', tot)
    return lmfilter.suaviza_vertices(e, co.reshape(-1, 3)[vi], nor.reshape(-1, 3), ini, tot)


suaviza_base = suaviza          # la de este módulo: un mapa puede cambiar `suaviza` por otra que apaga los colores vivos


def denoise(arr, normal=None):
    """OIDN via the compositor (Blender 5: scene.compositing_node_group)."""
    sc = bpy.context.scene
    h, w = arr.shape[:2]
    src = bpy.data.images.new('dn_src', w, h, float_buffer=True, alpha=True)
    src.pixels.foreach_set(arr.astype(np.float32).ravel())
    nimg = None
    if normal is not None:
        nimg = bpy.data.images.new('dn_nrm', w, h, float_buffer=True, alpha=True)
        nimg.pixels.foreach_set(normal.astype(np.float32).ravel())
    ng = bpy.data.node_groups.new('bake_denoise', 'CompositorNodeTree')
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    ni = ng.nodes.new('CompositorNodeImage')
    ni.image = src
    nd = ng.nodes.new('CompositorNodeDenoise')
    for k, v in (('prefilter', 'ACCURATE'), ('use_hdr', True), ('quality', 'HIGH')):
        try:
            setattr(nd, k, v)
        except Exception:
            pass
    for k, v in (('HDR', True),):
        if k in nd.inputs:
            try:
                nd.inputs[k].default_value = v
            except Exception:
                pass
    if 'Prefilter' in nd.inputs:
        try:
            nd.inputs['Prefilter'].default_value = 'Accurate'
        except Exception:
            pass
    no = ng.nodes.new('NodeGroupOutput')
    ng.links.new(ni.outputs['Image'], nd.inputs['Image'])
    if nimg is not None:
        nn = ng.nodes.new('CompositorNodeImage')
        nn.image = nimg
        ng.links.new(nn.outputs['Image'], nd.inputs['Normal'])
    ng.links.new(nd.outputs['Image'], no.inputs[0])
    old = (sc.render.engine, sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage,
           sc.camera, sc.render.filepath, sc.render.image_settings.file_format)
    sc.compositing_node_group = ng
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    cam = bpy.data.objects.new('dn_cam', bpy.data.cameras.new('dn_cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    # hide everything from the (throw-away) workbench render
    hidden = []
    for ob in sc.objects:
        if not ob.hide_render and ob is not cam:
            ob.hide_render = True
            hidden.append(ob)
    tmp = os.path.join(bpy.app.tempdir or '/tmp', 'bdb_denoise.exr')
    sc.render.image_settings.file_format = 'OPEN_EXR'
    sc.render.image_settings.color_depth = '32'
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    for ob in hidden:
        ob.hide_render = False
    res = bpy.data.images.load(tmp)
    out = image_array(res).copy()
    bpy.data.images.remove(res)
    (sc.render.engine, sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage,
     sc.camera, sc.render.filepath, sc.render.image_settings.file_format) = old
    sc.compositing_node_group = None
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.images.remove(src)
    if nimg is not None:
        bpy.data.images.remove(nimg)
    try:
        os.remove(tmp)
    except OSError:
        pass
    return out




def save_webp(codes, path, quality=100):
    """codes: HxWx3 uint8 (lmencode.encode_codes, Blender bottom-up rows) stored as-is, WebP via Blender's writer.
    quality 100 = lossless (VP8L): lossy WebP turns the smooth, dark gradients of interiors into visible
    16x16 macroblocks (~0.9 m at 18 texels/m) once the GI curve and the auto-exposure lift them."""
    h, w = codes.shape[:2]
    s = codes.astype(np.float32) / 255.0
    rgba = np.concatenate([np.clip(s, 0, 1), np.ones((h, w, 1))], -1).astype(np.float32)
    img = bpy.data.images.new('lm_out', w, h, float_buffer=False, alpha=False)
    img.colorspace_settings.name = 'Non-Color'    # pixels are final 8-bit codes (no transfer curve)
    img.pixels.foreach_set(rgba.ravel())
    sc = bpy.context.scene
    st = sc.render.image_settings
    old = (st.file_format, st.quality, st.color_mode)
    st.file_format = 'WEBP'
    st.quality = quality
    st.color_mode = 'RGB'
    img.save_render(path, scene=sc)
    st.file_format, st.quality, st.color_mode = old
    bpy.data.images.remove(img)


# --------------------------------------------------------------------------------------------- entry
def setup_light(sc, objs, root, map_id, lights, level):
    """Cielo, sol, luces del mapa y suelo oscuro: lo que comparten el lightmap y la rejilla de luz (lightgrid.py)."""
    info = json.load(open(os.path.join(root, 'public', 'assets', 'env', 'hdri', f'{map_id}_sky.json')))
    sky_hdr = os.path.join(root, 'tools', 'world', '_gen', f'{map_id}_sky_bake_1k.hdr')
    if not os.path.exists(sky_hdr):      # nombre antiguo (antes de parametrizar el id del mapa)
        sky_hdr = os.path.join(root, 'tools', 'world', '_gen', 'sky_bake_1k.hdr')
    setup_world(sc, sky_hdr)
    sun = setup_sun(sc, info)
    practical = add_practical_lights(sc, lights)
    prepare_materials(objs, root)
    hide_from_rays(objs)
    if horneadas(practical):
        deja_pasar_luz(objs)
    import importlib
    import sys
    sys.path.insert(0, os.path.join(root, 'tools', 'world', 'blender'))
    LY = getattr(importlib.import_module(level), 'LY', None) or importlib.import_module('lvl.layout')
    add_ground_occluder(sc, list(getattr(LY, 'GROUND_HOLES', [])))
    return sun, practical, LY


def run(objs, a, root, map_id, props=None, lights=None):
    t0 = time.time()
    q = a['bake'] if a['bake'] in QUALITY else 'fast'
    cfg = dict(QUALITY[q])
    cfg['cpu'] = a.get('cpu', False)
    if a.get('samples'):
        cfg['samples'] = a['samples']
        cfg['vsamples'] = max(16, a['samples'] // 2)
    sc = bpy.context.scene
    setup_cycles(sc, cfg)
    sun, practical, LY = setup_light(sc, objs, root, map_id, lights, a.get('level', 'lvl.level'))
    if props:
        add_kit_occluders(sc, props, root)
    lm = [o for o in objs if o.get('mode') == 'lm']
    vc = [o for o in objs if o.get('mode') == 'vc']
    lamparas = horneadas(practical)
    if lamparas:
        luminarias_sin_sombra(sc)
    dens = unwrap(lm, cfg, LY.PLAY)
    N = cfg['size']
    out_dir = a['out']

    # ---------------- lightmap: indirect (sun + sky) + direct (sky only)
    img = bpy.data.images.new('lm_bake', N, N, float_buffer=True, alpha=True)
    set_bake_image(lm, img)
    for ob in lm:
        ob.data.uv_layers.active = ob.data.uv_layers['LM']
    lmj = joined_copy(lm)
    dt1 = bake_pass([lmj], False, True, 'IMAGE_TEXTURES', cfg['samples'])
    ind = image_array(img)[..., :3].copy()
    sun.hide_render = True
    for ob in practical:
        ob.hide_render = True
    dt2 = bake_pass([lmj], True, False, 'IMAGE_TEXTURES', max(32, cfg['samples'] // 2))
    sun.hide_render = False
    for ob in practical:
        ob.hide_render = False
    dsky = image_array(img)[..., :3].copy()
    log(f'lightmap {N}^2 indirect {dt1:.0f}s, sky direct {dt2:.0f}s')
    dlamp = None
    if lamparas:                                   # directa de las lámparas horneadas, sola: es casi limpia y conserva el filo de sus sombras
        with SoloLamparas(sc, sun, practical):
            dt3 = bake_pass([lmj], True, False, 'IMAGE_TEXTURES', cfg['samples'])
        dlamp = np.maximum(image_array(img)[..., :3], 0).copy()
        log(f'lightmap {N}^2 directa de {len(lamparas)} lámparas {dt3:.0f}s')
    E = math.pi * (ind + dsky)
    # normal guide for the denoiser
    nimg = bpy.data.images.new('lm_nrm', N, N, float_buffer=True, alpha=True)
    bake_normal([lmj], nimg)
    nrm = image_array(nimg).copy()
    nrm[..., :3] = nrm[..., :3] * 2.0 - 1.0
    valid = (np.abs(E).sum(-1) > 0) | (np.abs(nrm[..., :3]).sum(-1) > 0.5)
    cache = os.path.join(root, 'tools', 'world', '_cache', 'build', map_id)
    os.makedirs(cache, exist_ok=True)
    try:   # raw passes + cells for offline tuning of the filter (cache only, not shipped)
        os.makedirs(cache, exist_ok=True)
        np.save(os.path.join(cache, 'lm0_ind.npy'), ind.astype(np.float16))
        np.save(os.path.join(cache, 'lm0_dsky.npy'), dsky.astype(np.float16))
        np.save(os.path.join(cache, 'lm0_valid.npy'), valid)
        if dlamp is not None:
            np.save(os.path.join(cache, 'lm0_dlamp.npy'), np.minimum(dlamp, 6e4).astype(np.float16))
            np.save(os.path.join(cache, 'lm0_nguia.npy'), nrm[..., :3].astype(np.float16))
        np.save(os.path.join(cache, 'lm0_cells.npy'), np.array(CELLS, np.int32))
    except Exception as e:   # noqa: BLE001
        log(f'cache save failed: {e}')
    wear = wear_map([lmj], nrm[..., :3], N, cache, root, a, map_id, a['out'])
    drop_joined(lmj, lm)
    # per-island smoothing of the sparse interior noise (OIDN keeps isolated bright texels as detail)
    import lmfilter
    t = time.time()
    ind, r_ind = lmfilter.island_filter(ind, valid, CELLS)
    dsky, r_sky = lmfilter.island_filter(dsky, valid, CELLS)
    E = math.pi * (ind + dsky)
    log(f'island filter {time.time() - t:.0f}s; radius indirect p50/p90/max {np.percentile(r_ind, 50):.0f}/'
        f'{np.percentile(r_ind, 90):.0f}/{r_ind.max()}, sky {np.percentile(r_sky, 50):.0f}/{np.percentile(r_sky, 90):.0f}/{r_sky.max()}')
    t = time.time()
    niv = lmfilter.niveles(E, valid, CELLS)[..., None]     # cada isla a su nivel: sin fugas de una fachada a una sala
    den = denoise(np.concatenate([E / niv, np.ones(E.shape[:2] + (1,), np.float32)], -1), nrm)[..., :3] * niv
    den = np.where(valid[..., None], np.maximum(den, 0.0), 0.0)
    if dlamp is not None:
        # los téxeles pegados a una lámpara llegan a miles: se recortan antes, que el limpiador los extendería a los vecinos
        dl = np.minimum(math.pi * dlamp, 16.0)
        niv = lmfilter.niveles(dl, valid, CELLS)[..., None]
        dl = denoise(np.concatenate([dl / niv, np.ones(dl.shape[:2] + (1,), np.float32)], -1), nrm)[..., :3] * niv
        den = np.where(valid[..., None], den + np.maximum(dl, 0.0), 0.0)
    log(f'denoise {time.time() - t:.0f}s; E p50 {np.percentile(den[valid], 50):.3f} p99 {np.percentile(den[valid], 99):.3f}')
    for ob in lm:
        ob.data.uv_layers.active = ob.data.uv_layers['UVMap']
        ob.data.uv_layers['UVMap'].active_render = True
        ob['lightmap'] = 0
    # pixel buffers stay in Blender's bottom-up layout: save_render writes the file top-down, which matches the
    # exported UV1 (glTF flips v) sampled by three.js with flipY = false
    lm_name = f'{map_id}_lm0.webp'
    try:   # float copy for re-encoding experiments without a rebake (cache only, not shipped)
        np.save(os.path.join(cache, 'lm0_E_div_lmmax.npy'), (den / LM_MAX).astype(np.float16))
    except Exception as e:   # noqa: BLE001
        log(f'cache save failed: {e}')
    import lmencode
    save_webp(lmencode.encode_codes(den), os.path.join(out_dir, lm_name))
    bpy.data.images.remove(img)
    bpy.data.images.remove(nimg)

    # ---------------- vertex light for the details
    tv = time.time()
    for ob in vc:
        me = ob.data
        ca = me.color_attributes.new('_bake', 'FLOAT_COLOR', 'CORNER')
        me.color_attributes.active_color = ca
    bake_pass_each(vc, False, True, 'VERTEX_COLORS', cfg['vsamples'])
    acc = {}
    for ob in vc:
        me = ob.data
        v = np.empty(len(me.loops) * 4, np.float32)
        me.color_attributes['_bake'].data.foreach_get('color', v)
        acc[ob.name] = v.reshape(-1, 4)[:, :3].copy()
    sun.hide_render = True
    for ob in practical:
        ob.hide_render = True
    bake_pass_each(vc, True, False, 'VERTEX_COLORS', max(32, cfg['vsamples'] // 2))
    if lamparas:
        for ob in vc:
            v = np.empty(len(ob.data.loops) * 4, np.float32)
            ob.data.color_attributes['_bake'].data.foreach_get('color', v)
            acc[ob.name] += v.reshape(-1, 4)[:, :3]
        with SoloLamparas(sc, sun, practical):
            bake_pass_each(vc, True, False, 'VERTEX_COLORS', max(32, cfg['vsamples'] // 2))
    sun.hide_render = False
    for ob in vc:
        me = ob.data
        v = np.empty(len(me.loops) * 4, np.float32)
        me.color_attributes['_bake'].data.foreach_get('color', v)
        e = math.pi * (acc[ob.name] + v.reshape(-1, 4)[:, :3])
        me.color_attributes.remove(me.color_attributes['_bake'])
        e = suaviza_base(me, np.minimum(e, 16.0)) if lamparas else suaviza(me, e)
        fa = me.attributes.new('_LIGHT', 'FLOAT_VECTOR', 'CORNER')
        fa.data.foreach_set('vector', e.astype(np.float32).ravel())
        col = me.color_attributes.get('Col')
        if col is not None:
            me.color_attributes.active_color = col
            try:
                me.color_attributes.render_color_index = me.color_attributes.find('Col')
            except Exception:
                pass
    log(f'vertex light {len(vc)} objects in {time.time() - tv:.0f}s')

    # remove bake-only helpers
    for ob in list(sc.objects):
        if ob.name.startswith('kit_') or ob.name.startswith('bake_practical_') or ob.name == 'bake_sun':
            bpy.data.objects.remove(ob, do_unlink=True)
    for m in bpy.data.materials:
        if m.node_tree and 'bake_target' in m.node_tree.nodes:
            m.node_tree.nodes.remove(m.node_tree.nodes['bake_target'])
    log(f'total {time.time() - t0:.0f}s')
    return dict(lightmaps=[dict(file=lm_name, size=N)], lmEncoding='log2', lmLogMin=lmencode.LOG_MIN, lmLogStops=lmencode.LOG_STOPS,
                lmScale=LM_MAX, vcScale=1.0, texelsPerMetre=round(dens, 2),
                quality=q, **({'wear': wear} if wear else {}))
