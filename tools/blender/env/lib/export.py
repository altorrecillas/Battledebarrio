"""Final assembly + glTF export + verification + manifest.

GLB layout (glTF, Y-up, meters):
  <name>            root node (empty) - extras: surface, category, prop, pivot, ...
    <name>_LOD0     render mesh (1..n primitives)
    <name>_LOD1     optional decimated mesh (same materials)
    COL             optional collision proxy (no material, extras.collider=true)
"""
import fcntl
import json
import math
import os
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import bake, core

MANIFEST = os.path.join(core.OUT_DIR, "props_manifest.json")


# --------------------------------------------------------------------------- colliders
def col_boxes(boxes, name="COL"):
    """boxes: list of (center(x,y,z), size(sx,sy,sz)[, rot_z_deg]) in Blender space."""
    bm = bmesh.new()
    for b in boxes:
        c, s = b[0], b[1]
        rz = b[2] if len(b) > 2 else 0.0
        res = bmesh.ops.create_cube(bm, size=1.0)
        vs = res["verts"]
        m = Matrix.Translation(Vector(c)) @ Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Diagonal((*s, 1))
        bmesh.ops.transform(bm, matrix=m, verts=vs)
    return core.obj_from_bmesh(name, bm)


def col_hull(src, name="COL", max_faces=120):
    """Convex hull of a mesh (or list of meshes), simplified."""
    srcs = src if isinstance(src, (list, tuple)) else [src]
    bm = bmesh.new()
    for o in srcs:
        for v in o.data.vertices:
            bm.verts.new(o.matrix_world @ v.co)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
    res = bmesh.ops.convex_hull(bm, input=bm.verts, use_existing_faces=False)
    # drop interior verts
    keep = set(res["geom"])
    for v in [v for v in bm.verts if v not in keep and not v.link_faces]:
        bm.verts.remove(v)
    ob = core.obj_from_bmesh(name, bm)
    if len(ob.data.polygons) > max_faces:
        core.decimate(ob, max_faces / len(ob.data.polygons))
    return ob


def col_bbox(objs, name="COL", pad=0.0):
    mn, mx = core.world_bounds(objs)
    c = (mn + mx) / 2
    s = (mx - mn) + Vector((pad, pad, pad))
    return col_boxes([(tuple(c), tuple(s))], name)


# --------------------------------------------------------------------------- LOD
def make_lod(ob, name, ratio=0.4):
    lod = core.duplicate(ob, name)
    core.decimate(lod, ratio)
    return lod


# --------------------------------------------------------------------------- assemble + export
def assemble(name, lod0_parts, surface, category, col=None, lod1_ratio=None, pivot="bottom", extras=None,
             lod1=None):
    """Join render parts into <name>_LOD0, normalise pivot, create root/LOD1/COL hierarchy."""
    lod0 = core.join(lod0_parts, f"{name}_LOD0")
    for lay in list(lod0.data.uv_layers):
        if lay.name != "UVMap":
            lod0.data.uv_layers.remove(lay)
    objs = [lod0] + ([col] if col else []) + ([lod1] if lod1 else [])
    # pivot
    mn, mx = core.world_bounds([lod0])
    if pivot == "bottom":
        off = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    elif pivot == "wall":       # back (wall side) at Blender y=max -> y=0, bottom z=0
        off = Vector(((mn.x + mx.x) / 2, mx.y, mn.z))
    elif pivot == "wall_top":   # hanging from the wall: back at y=0, top z=0
        off = Vector(((mn.x + mx.x) / 2, mx.y, mx.z))
    else:
        off = Vector((0, 0, 0))
    for o in objs:
        core.apply_transform(o)
        o.data.transform(Matrix.Translation(-off))
    if lod1_ratio and lod1 is None:
        lod1 = make_lod(lod0, f"{name}_LOD1", lod1_ratio)
        objs.append(lod1)
    root = bpy.data.objects.new(name, None)
    core.link(root)
    props = {"prop": name, "surface": surface, "category": category, "pivot": pivot}
    props.update(extras or {})
    for k, v in props.items():
        root[k] = v
    for o in objs:
        o.parent = root
        o["surface"] = surface
    lod0.data.name = f"{name}_LOD0"
    if col:
        col.name = "COL"
        col.data.name = f"{name}_COL"
        col["collider"] = True
        col.data.materials.clear()
    if lod1:
        lod1.name = f"{name}_LOD1"
        lod1.data.name = f"{name}_LOD1"
    return root, lod0, lod1, col


def export_glb(root, path=None, quality=88, attributes=False):
    """attributes=True also exports custom vertex attributes whose name starts with '_' (vegetation: _wind, _veg)."""
    name = root.name
    path = path or os.path.join(core.OUT_DIR, f"{name}.glb")
    objs = [root] + list(root.children_recursive)
    core.select_only(objs, root)
    bpy.ops.export_scene.gltf(
        filepath=path, use_selection=True, export_extras=True, export_yup=True, export_apply=False,
        export_image_format="WEBP", export_image_quality=quality, export_tangents=True,
        export_materials="EXPORT", export_cameras=False, export_lights=False, export_animations=False,
        export_morph=False, export_skins=False, export_texcoords=True, export_normals=True,
        export_attributes=bool(attributes))
    return path


# --------------------------------------------------------------------------- verification
def _glb_json(path):
    import struct
    b = open(path, "rb").read()
    ln = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + ln])


def verify(path):
    """Re-import the GLB in an empty scene and measure it. Leaves the imported scene loaded."""
    core.reset()
    bpy.ops.import_scene.gltf(filepath=path)
    info = {"file": os.path.basename(path), "sizeKB": int(round(os.path.getsize(path) / 1024))}
    roots = [o for o in bpy.context.scene.objects if o.parent is None]
    info["roots"] = [r.name for r in roots]
    meshes = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH"}
    tris = {}
    for n, o in meshes.items():
        me = o.data
        tris[n] = sum(len(p.vertices) - 2 for p in me.polygons)
    info["mesh_tris"] = tris
    lod0 = [o for n, o in meshes.items() if n.endswith("_LOD0")]
    lod0 = lod0 or [o for n, o in meshes.items() if n != "COL" and not n.endswith("_LOD1")]
    mn, mx = core.world_bounds(lod0)
    # Blender (imported, Z-up) -> glTF Y-up: x, z, y
    info["size"] = [round(mx.x - mn.x, 3), round(mx.z - mn.z, 3), round(mx.y - mn.y, 3)]
    info["min_blender"] = [round(v, 3) for v in mn]
    info["max_blender"] = [round(v, 3) for v in mx]
    info["tris"] = sum(tris[o.name] for o in lod0)
    j = _glb_json(path)
    info["materials"] = [m.get("name") for m in j.get("materials", [])]
    info["images"] = len(j.get("images", []))
    info["extensions"] = j.get("extensionsUsed", [])
    root = next((n for n in j["nodes"] if n.get("extras", {}).get("prop")), None)
    info["extras"] = root.get("extras") if root else None
    return info


def update_manifest(name, entry):
    lock_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_work")
    os.makedirs(lock_dir, exist_ok=True)
    lock = os.path.join(lock_dir, "manifest.lock")   # keep lock files out of public/
    with open(lock, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        data = {"props": {}}
        if os.path.exists(MANIFEST):
            try:
                data = json.load(open(MANIFEST))
            except Exception:
                pass
        data.setdefault("props", {})[name] = entry
        data["props"] = dict(sorted(data["props"].items()))
        data["generated"] = time.strftime("%Y-%m-%d %H:%M")
        data["conventions"] = {
            "units": "meters", "up": "+Y", "front": "+Z (props face +Z; wall props: back plane at z=0, protruding to +Z)",
            "hierarchy": "root(<name>, extras) > <name>_LOD0, <name>_LOD1 (optional), COL (optional collision proxy, hide it)",
            "textures": "embedded WebP (EXT_texture_webp): baseColor sRGB, normal (OpenGL), ORM (R=AO, G=rough, B=metal)",
            "tint": "materials named *_paint have a neutral baked base; recolor via material.color (or instanceColor)",
        }
        tmp = MANIFEST + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, MANIFEST)
        fcntl.flock(lf, fcntl.LOCK_UN)
