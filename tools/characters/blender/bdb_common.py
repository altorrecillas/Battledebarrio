# Battle de Barrio - shared Blender helpers for the character pipeline.
# Run inside Blender 5.3 (bpy). Imported by build_soldier.py / build_anims.py.
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
from mathutils.bvhtree import BVHTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
CACHE = os.path.join(ROOT, 'tools', 'characters', '_cache')
UBC_DIR = os.path.join(CACHE, 'ubc', 'Universal Base Characters[Standard]')
UBC_BASE = os.path.join(UBC_DIR, 'Base Characters', 'Godot - UE')
UBC_MALE = os.path.join(UBC_BASE, 'Superhero_Male_FullBody.gltf')
UBC_FEMALE = os.path.join(UBC_BASE, 'Superhero_Female_FullBody.gltf')
UBC_HAIR = os.path.join(UBC_DIR, 'Hairstyles', 'Rigged to Head Bone', 'glTF (Godot -Unreal)')
UAL1_FBX = os.path.join(CACHE, 'ual1', 'Animation Library[Standard]', 'Unreal Engine', 'AL_Standard.fbx')
UAL2_GLB = os.path.join(CACHE, 'ual2', 'Universal Animation Library 2 [Standard]', 'Unreal-Godot', 'UAL2_Standard.glb')


def argv_after_dashes():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_gltf(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def import_fbx(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def set_active(obj):
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply_modifiers(obj, keep_types=('ARMATURE',)):
    set_active(obj)
    for m in list(obj.modifiers):
        if m.type in keep_types:
            continue
        bpy.ops.object.modifier_apply(modifier=m.name)


def mesh_arrays(me):
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get('co', co)
    return co.reshape(n, 3)


def set_mesh_co(me, co):
    me.vertices.foreach_set('co', co.reshape(-1).astype(np.float32))
    me.update()


def edges_array(me):
    e = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', e)
    return e.reshape(-1, 2)


def vertex_normals(me):
    me.update()
    n = np.empty(len(me.vertices) * 3, dtype=np.float64)
    # Blender 4.1+: vertex normals via mesh.vertex_normals
    me.vertex_normals.foreach_get('vector', n)
    return n.reshape(-1, 3)


def laplacian_smooth(co, edges, weights, iters=10, lam=0.5):
    """Weighted umbrella smoothing. weights[i] in [0,1] scales how much vertex i moves."""
    n = co.shape[0]
    deg = np.zeros(n)
    np.add.at(deg, edges[:, 0], 1)
    np.add.at(deg, edges[:, 1], 1)
    deg = np.maximum(deg, 1)
    w = (weights * lam)[:, None]
    for _ in range(iters):
        acc = np.zeros_like(co)
        np.add.at(acc, edges[:, 0], co[edges[:, 1]])
        np.add.at(acc, edges[:, 1], co[edges[:, 0]])
        avg = acc / deg[:, None]
        co = co + w * (avg - co)
    return co


def taubin_smooth(co, edges, weights, iters=10, lam=0.5, mu=-0.53):
    """Taubin smoothing: removes detail without much shrinkage."""
    n = co.shape[0]
    deg = np.zeros(n)
    np.add.at(deg, edges[:, 0], 1)
    np.add.at(deg, edges[:, 1], 1)
    deg = np.maximum(deg, 1)
    wv = weights[:, None]
    for _ in range(iters):
        for f in (lam, mu):
            acc = np.zeros_like(co)
            np.add.at(acc, edges[:, 0], co[edges[:, 1]])
            np.add.at(acc, edges[:, 1], co[edges[:, 0]])
            co = co + wv * f * (acc / deg[:, None] - co)
    return co


def smooth_scalar(values, edges, iters=4):
    n = values.shape[0]
    deg = np.zeros(n)
    np.add.at(deg, edges[:, 0], 1)
    np.add.at(deg, edges[:, 1], 1)
    deg = np.maximum(deg, 1)
    v = values.astype(np.float64).copy()
    for _ in range(iters):
        acc = np.zeros_like(v)
        np.add.at(acc, edges[:, 0], v[edges[:, 1]])
        np.add.at(acc, edges[:, 1], v[edges[:, 0]])
        v = 0.5 * v + 0.5 * acc / deg
    return v


def bone_weights(obj):
    """Returns (names, W) where W is (nverts, nbones) weight matrix."""
    names = [vg.name for vg in obj.vertex_groups]
    W = np.zeros((len(obj.data.vertices), len(names)), dtype=np.float32)
    for v in obj.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    return names, W


def group_weight(names, W, prefixes):
    idx = [i for i, n in enumerate(names) if any(n.startswith(p) for p in prefixes)]
    if not idx:
        return np.zeros(W.shape[0])
    return W[:, idx].sum(axis=1)


# ---------------------------------------------------------------- rendering
def setup_cycles(samples=64, res=(1200, 1000), device='CUDA'):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = device
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == device)
        scene.cycles.device = 'GPU'
    except Exception as e:
        print('GPU setup failed', e)
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    return scene


def setup_studio(hdri=None, sun_energy=3.0, sun_rot=(50, 0, 35), bg=(0.55, 0.6, 0.66), bg_strength=0.7, floor=True):
    scene = bpy.context.scene
    world = bpy.data.worlds.new('World')
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bgn = nt.nodes['Background']
    if hdri and os.path.exists(hdri):
        env = nt.nodes.new('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(hdri)
        nt.links.new(env.outputs['Color'], bgn.inputs['Color'])
        bgn.inputs['Strength'].default_value = bg_strength
    else:
        bgn.inputs['Color'].default_value = (*bg, 1)
        bgn.inputs['Strength'].default_value = bg_strength
    sun = bpy.data.lights.new('Sun', 'SUN')
    sun.energy = sun_energy
    sun.angle = math.radians(2.0)
    so = bpy.data.objects.new('Sun', sun)
    scene.collection.objects.link(so)
    so.rotation_euler = tuple(math.radians(a) for a in sun_rot)
    if floor:
        me = bpy.data.meshes.new('Floor')
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=15)
        bm.to_mesh(me)
        fl = bpy.data.objects.new('Floor', me)
        scene.collection.objects.link(fl)
        mat = bpy.data.materials.new('FloorMat')
        mat.use_nodes = True
        p = mat.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value = (0.32, 0.31, 0.3, 1)
        p.inputs['Roughness'].default_value = 0.85
        me.materials.append(mat)
    return so


def add_camera(loc, target, lens=50):
    scene = bpy.context.scene
    cam = bpy.data.cameras.new('Cam')
    cam.lens = lens
    co = bpy.data.objects.new('Cam', cam)
    scene.collection.objects.link(co)
    scene.camera = co
    aim_camera(co, loc, target)
    return co


def aim_camera(co, loc, target):
    co.location = Vector(loc)
    d = Vector(target) - co.location
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def render_to(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


# ---------------------------------------------------------------- materials
def principled(name, color=(0.5, 0.5, 0.5), rough=0.7, metal=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p = mat.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    return mat


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hex_lin(h):
    h = h.lstrip('#')
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(float(x) for x in srgb_to_linear(rgb))
