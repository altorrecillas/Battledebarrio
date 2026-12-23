"""Scene / object helpers shared by every prop script."""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

LIB_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_DIR = os.path.dirname(LIB_DIR)                       # tools/blender/env
PROJECT = os.path.abspath(os.path.join(ENV_DIR, "..", "..", ".."))
CACHE = os.path.join(ENV_DIR, "_cache")
WORK = os.path.join(ENV_DIR, "_work")                    # bake intermediates (re-creatable)
OUT_DIR = os.path.join(PROJECT, "public", "assets", "env", "props")
RENDER_DIR = os.path.join(PROJECT, "docs", "renders", "env")

for _d in (WORK, OUT_DIR, RENDER_DIR):
    os.makedirs(_d, exist_ok=True)


# --------------------------------------------------------------------------- scene
def reset():
    """Empty factory scene, metric units, Cycles on the GPU (CUDA)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    setup_cycles()
    return sc


def setup_cycles(samples=32, use_gpu=None):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    if use_gpu is None:
        use_gpu = os.environ.get("ENV_CPU", "0") != "1"
    if use_gpu:
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "CUDA"
            prefs.get_devices()
            ok = False
            for d in prefs.devices:
                d.use = d.type == "CUDA"
                ok = ok or d.use
            sc.cycles.device = "GPU" if ok else "CPU"
        except Exception as e:  # pragma: no cover
            print("GPU setup failed, using CPU:", e)
            sc.cycles.device = "CPU"
    else:
        # make sure nothing (device list, GPU denoiser) still touches CUDA after a GPU failure
        try:
            bpy.context.preferences.addons["cycles"].preferences.compute_device_type = "NONE"
        except Exception:  # pragma: no cover
            pass
        sc.cycles.device = "CPU"
    try:
        sc.cycles.denoising_use_gpu = bool(use_gpu)
    except Exception:  # pragma: no cover
        pass
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    return sc


def collection():
    return bpy.context.scene.collection


def link(obj):
    if obj.name not in collection().objects:
        collection().objects.link(obj)
    return obj


def select_only(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


# --------------------------------------------------------------------------- objects
def obj_from_bmesh(name, bm, mat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    link(ob)
    if mat is not None:
        set_material(ob, mat)
    if smooth:
        me.shade_smooth()
    return ob


def set_material(ob, mat, replace=True):
    if replace:
        ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


def apply_transform(ob):
    """Bake loc/rot/scale into the mesh data (keeps world placement)."""
    if ob.type != "MESH":
        return ob
    mw = ob.matrix_world.copy()
    if ob.parent:
        ob.parent = None
        ob.matrix_world = mw
    ob.data.transform(ob.matrix_basis)
    ob.matrix_basis = Matrix.Identity(4)
    return ob


def apply_modifiers(ob):
    """Apply the whole modifier stack (keeps custom normals / UVs)."""
    if not ob.modifiers:
        return ob
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


def bevel(ob, width=0.01, segments=2, angle=35, profile=0.5, harden=False, limit="ANGLE",
          clamp=True, apply=True, miter="ARC"):
    m = ob.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = limit
    m.angle_limit = math.radians(angle)
    m.profile = profile
    m.use_clamp_overlap = clamp
    m.harden_normals = harden
    try:
        m.miter_outer = "MITER_ARC" if miter == "ARC" else "MITER_SHARP"
    except Exception:
        pass
    if apply:
        apply_modifiers(ob)
    return ob


def smooth(ob, angle=35):
    """Shade smooth with sharp edges above `angle` degrees."""
    me = ob.data
    me.shade_smooth()
    if angle is not None:
        me.set_sharp_from_angle(angle=math.radians(angle))
    return ob


def weighted_normals(ob, angle=35, weight=50, apply=True):
    smooth(ob, angle)
    m = ob.modifiers.new("WN", "WEIGHTED_NORMAL")
    m.keep_sharp = True
    m.mode = "FACE_AREA"
    m.weight = weight
    if apply:
        apply_modifiers(ob)
    return ob


def subsurf(ob, levels=1, apply=True):
    m = ob.modifiers.new("Sub", "SUBSURF")
    m.levels = levels
    m.render_levels = levels
    if apply:
        apply_modifiers(ob)
    return ob


def decimate(ob, ratio, apply=True, triangulate=False):
    m = ob.modifiers.new("Dec", "DECIMATE")
    m.decimate_type = "COLLAPSE"
    m.ratio = ratio
    m.use_collapse_triangulate = triangulate
    if apply:
        apply_modifiers(ob)
    return ob


def solidify(ob, thickness=0.01, offset=-1, apply=True, even=True):
    m = ob.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = thickness
    m.offset = offset
    m.use_even_offset = even
    if apply:
        apply_modifiers(ob)
    return ob


def boolean(ob, cutter, op="DIFFERENCE", solver="EXACT", apply=True, delete_cutter=True):
    m = ob.modifiers.new("Bool", "BOOLEAN")
    m.operation = op
    m.object = cutter
    m.solver = solver
    if apply:
        apply_modifiers(ob)
    if delete_cutter:
        bpy.data.objects.remove(cutter, do_unlink=True)
    return ob


def duplicate(ob, name=None):
    o2 = ob.copy()
    o2.data = ob.data.copy()
    if name:
        o2.name = name
        o2.data.name = name
    link(o2)
    return o2


def join(objs, name=None):
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    for o in objs:
        apply_modifiers(o)
    target = objs[0]
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=target, object=target,
                                       selected_objects=objs, selected_editable_objects=objs):
            bpy.ops.object.join()
    if name:
        target.name = name
        target.data.name = name
    return target


def delete(objs):
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    for o in objs:
        if o and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)


def tri_count(ob):
    me = ob.data
    return sum(len(p.vertices) - 2 for p in me.polygons)


def world_bounds(objs):
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            w = mw @ v.co
            mn = Vector((min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)))
            mx = Vector((max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)))
    return mn, mx


def translate_mesh(ob, d):
    ob.data.transform(Matrix.Translation(Vector(d)))
    return ob


def place(ob, loc=(0, 0, 0), rot=(0, 0, 0), scale=None, apply=True):
    ob.location = loc
    ob.rotation_euler = [math.radians(a) for a in rot]
    if scale is not None:
        ob.scale = scale if isinstance(scale, (list, tuple)) else (scale,) * 3
    if apply:
        apply_transform(ob)
    return ob


def mirror_copy(ob, axis="X", name=None, join_back=True):
    """Duplicate mirrored across the given axis (in world space, about the origin)."""
    o2 = duplicate(ob, name or ob.name + "_mir")
    s = {"X": (-1, 1, 1), "Y": (1, -1, 1), "Z": (1, 1, -1)}[axis]
    o2.data.transform(Matrix.Diagonal((*s, 1)))
    o2.data.flip_normals()
    if join_back:
        return join([ob, o2])
    return o2


def set_origin_bottom_center(objs, keep_xy=False):
    """Move geometry so the combined bbox bottom-center sits on the origin."""
    mn, mx = world_bounds(objs)
    off = Vector(((mn.x + mx.x) / 2 if not keep_xy else 0, (mn.y + mx.y) / 2 if not keep_xy else 0, mn.z))
    for o in objs:
        o.data.transform(Matrix.Translation(-off))
    return off


def recalc_normals(ob, inside=False):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if inside:
        for f in bm.faces:
            f.normal_flip()
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def merge_by_distance(ob, dist=1e-4):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def triangulate(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob
