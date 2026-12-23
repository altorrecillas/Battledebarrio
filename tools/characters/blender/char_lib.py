# Battle de Barrio - utilidades de Blender para el pipeline de personajes realistas (base MakeHuman).
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def deselect_all():
    for o in bpy.context.scene.objects:
        o.select_set(False)


def activate(ob):
    deselect_all()
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def mesh_object(name, co, faces, uvs=None, uv_faces=None, uv_name='UVMap', smooth=True, coll=None):
    """co: (N,3) en metros (Blender); faces: lista de listas; uvs (M,2) + uv_faces (lista de listas) opcional."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, c)) for c in co], [], [list(map(int, f)) for f in faces])
    if uvs is not None and uv_faces is not None:
        uvl = me.uv_layers.new(name=uv_name)
        flat = np.array([uvs[t] for f in uv_faces for t in f], dtype=np.float32)
        uvl.data.foreach_set('uv', flat.ravel())
    me.update()
    if smooth:
        me.shade_smooth() if hasattr(me, 'shade_smooth') else None
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    link(ob, coll)
    return ob


def submesh(co, fv, ft, uvs, face_ids):
    """Extrae caras (índices) con remapeo de vértices. Devuelve (co, faces, uvs, uv_faces, vmap)."""
    used = sorted({v for fi in face_ids for v in fv[fi]})
    remap = {v: i for i, v in enumerate(used)}
    faces = [[remap[v] for v in fv[fi]] for fi in face_ids]
    uv_faces = [list(ft[fi]) for fi in face_ids]
    return co[used], faces, uvs, uv_faces, np.array(used, dtype=np.int64)


def get_co(ob):
    me = ob.data
    a = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


def set_co(ob, co):
    ob.data.vertices.foreach_set('co', np.asarray(co, dtype=np.float32).ravel())
    ob.data.update()


def vnormals(ob):
    me = ob.data
    me.update()
    a = np.empty(len(me.vertices) * 3)
    me.vertex_normals.foreach_get('vector', a)
    return a.reshape(-1, 3)


def edges_np(ob):
    me = ob.data
    e = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', e)
    return e.reshape(-1, 2)


def faces_np(ob):
    """Lista de arrays de vértices por cara."""
    return [np.array(p.vertices) for p in ob.data.polygons]


def tri_count(ob):
    ob.data.calc_loop_triangles()
    return len(ob.data.loop_triangles)


# ------------------------------------------------------------------ esqueleto + pesos
def make_armature(name, bones):
    """bones: lista ordenada (padres primero) de (nombre, head, tail, roll, parent)."""
    ad = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, ad)
    link(arm)
    activate(arm)
    bpy.ops.object.mode_set(mode='EDIT')
    for n, h, t, roll, parent in bones:
        eb = ad.edit_bones.new(n)
        eb.head = Vector(h)
        eb.tail = Vector(t)
        eb.roll = roll
        eb.use_deform = True
    for n, h, t, roll, parent in bones:
        if parent:
            ad.edit_bones[n].parent = ad.edit_bones[parent]
            ad.edit_bones[n].use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    return arm


def set_weights(ob, bones, W, max_inf=4, min_w=0.003):
    """W: (nverts, nbones). Deja como mucho max_inf influencias por vértice y normaliza."""
    W = np.array(W, dtype=np.float64)
    if max_inf and W.shape[1] > max_inf:
        idx = np.argsort(-W, axis=1)[:, max_inf:]
        np.put_along_axis(W, idx, 0.0, axis=1)
    W[W < min_w] = 0.0
    s = W.sum(axis=1, keepdims=True)
    W = W / np.maximum(s, 1e-9)
    ob.vertex_groups.clear()
    for bi, b in enumerate(bones):
        col = W[:, bi]
        nz = np.nonzero(col > 0)[0]
        if len(nz) == 0:
            continue
        vg = ob.vertex_groups.new(name=b)
        # agrupar por peso cuantizado para pocas llamadas
        q = np.round(col[nz] * 4096).astype(np.int64)
        for val in np.unique(q):
            sel = nz[q == val]
            vg.add(sel.tolist(), float(val) / 4096.0, 'REPLACE')
    return W


def get_weights(ob, bones):
    bi = {b: i for i, b in enumerate(bones)}
    gi = {vg.index: bi.get(vg.name) for vg in ob.vertex_groups}
    W = np.zeros((len(ob.data.vertices), len(bones)))
    for v in ob.data.vertices:
        for g in v.groups:
            j = gi.get(g.group)
            if j is not None:
                W[v.index, j] = g.weight
    return W


def bind(ob, arm):
    ob.parent = arm
    m = ob.modifiers.get('Armature') or ob.modifiers.new('Armature', 'ARMATURE')
    m.object = arm
    return m


def transfer_weights_nearest(dst, src_co, src_W, k=4, max_dist=None):
    """Pesos de dst por interpolación inversa a la distancia de los k vértices más cercanos de src."""
    kd = KDTree(len(src_co))
    for i, c in enumerate(src_co):
        kd.insert(Vector(c), i)
    kd.balance()
    co = get_co(dst)
    W = np.zeros((len(co), src_W.shape[1]))
    for i, c in enumerate(co):
        res = kd.find_n(Vector(c), k)
        ws = 0.0
        for (p, j, d) in res:
            w = 1.0 / max(d, 1e-5) ** 2
            W[i] += src_W[j] * w
            ws += w
        W[i] /= max(ws, 1e-12)
    return W


# ------------------------------------------------------------------ suavizados sobre malla
def adjacency(nv, edges):
    deg = np.zeros(nv)
    np.add.at(deg, edges[:, 0], 1)
    np.add.at(deg, edges[:, 1], 1)
    return np.maximum(deg, 1)


def laplace(co, edges, deg):
    acc = np.zeros_like(co)
    np.add.at(acc, edges[:, 0], co[edges[:, 1]])
    np.add.at(acc, edges[:, 1], co[edges[:, 0]])
    return acc / (deg[:, None] if co.ndim == 2 else deg)


def taubin(co, edges, w, iters=10, lam=0.5, mu=-0.53):
    deg = adjacency(len(co), edges)
    wv = w[:, None]
    for _ in range(iters):
        for f in (lam, mu):
            co = co + wv * f * (laplace(co, edges, deg) - co)
    return co


def smooth_scalar(v, edges, iters=4, k=0.5):
    deg = adjacency(len(v), edges)
    v = v.astype(np.float64).copy()
    for _ in range(iters):
        v = (1 - k) * v + k * laplace(v, edges, deg)
    return v


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ render de control
def setup_render(samples=48, res=(1000, 1000), transparent=False):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    use_device(sc)
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    return _setup_rest(sc, transparent)


def use_device(sc):
    """GPU CUDA salvo BDB_CPU=1 (la GPU es compartida: si no hay memoria libre, render en CPU)."""
    import os
    if os.environ.get('BDB_CPU'):
        sc.cycles.device = 'CPU'
        return
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'CUDA'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == 'CUDA'
        sc.cycles.device = 'GPU'
    except Exception as e:
        print('GPU no disponible', e)


def _setup_rest(sc, transparent):
    sc.render.film_transparent = transparent
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    return sc


def studio(sun_energy=3.2, sun_rot=(52, 0, 30), sky=(0.55, 0.6, 0.68), sky_strength=0.75, floor=True, hdri=None):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('W')
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    if hdri and os.path.exists(hdri):
        env = w.node_tree.nodes.new('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(hdri)
        w.node_tree.links.new(env.outputs['Color'], bg.inputs['Color'])
    else:
        bg.inputs['Color'].default_value = (*sky, 1)
    bg.inputs['Strength'].default_value = sky_strength
    sun = bpy.data.lights.new('Sun', 'SUN')
    sun.energy = sun_energy
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new('Sun', sun)
    link(so)
    so.rotation_euler = tuple(math.radians(a) for a in sun_rot)
    if floor:
        me = bpy.data.meshes.new('Floor')
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=12)
        bm.to_mesh(me)
        fl = bpy.data.objects.new('Floor', me)
        link(fl)
        mat = bpy.data.materials.new('FloorMat')
        mat.use_nodes = True
        p = mat.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value = (0.3, 0.29, 0.28, 1)
        p.inputs['Roughness'].default_value = 0.85
        me.materials.append(mat)
    return so


def camera(loc, target, lens=50):
    cam = bpy.data.cameras.new('Cam')
    cam.lens = lens
    co = bpy.data.objects.new('Cam', cam)
    link(co)
    bpy.context.scene.camera = co
    aim(co, loc, target)
    return co


def aim(co, loc, target, lens=None):
    co.location = Vector(loc)
    d = Vector(target) - co.location
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if lens:
        co.data.lens = lens


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
