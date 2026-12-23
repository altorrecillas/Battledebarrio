"""Vehicle pipeline: design (Spec) -> shells + parts -> three baked texture sets -> GLB hierarchy.

  <id>_LOD0   body shell (grooved, real lamps) + details + 4 wheels + cabin              ~60-90k tris
  <id>_LOD1   same design one subdivision level lower, no grooves, decimated parts        ~12-18k tris
  <id>_LOD2   LOD1 without cabin, decimated                                               ~3k tris (extra node)
  COL         convex hull of the body

Materials (one draw call each): <id> (body atlas, opaque), <id>_paint (same atlas, neutral paint: tintable,
KHR_materials_clearcoat), <id>_glass (same atlas, alpha blend: windows + lenses), <id>_wheel, <id>_int.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from lib import bake, core, export, geo
from props import _vbody as vb
from props import _vinterior as vi
from props import _vmat as vm
from props import _vparts as vp


def fast():
    return os.environ.get("ENV_FAST") == "1"


# --------------------------------------------------------------------------- shared GPU manners
class cpu_gfx:
    """with cpu_gfx(): ...   the small plate / badge / sticker graphics (lib.text2d) render with Cycles on the CPU,
    so they never queue for the shared GPU. Also usable as a decorator of a design function."""

    def __enter__(self):
        sc = bpy.context.scene
        self.dev = sc.cycles.device
        sc.cycles.device = "CPU"
        return self

    def __exit__(self, *exc):
        try:
            bpy.context.scene.cycles.device = self.dev
        except Exception:
            pass
        return False

    def __call__(self, fn):
        def wrapped(*a, **k):
            with cpu_gfx():
                return fn(*a, **k)
        wrapped.__name__ = getattr(fn, "__name__", "design")
        wrapped.__doc__ = fn.__doc__
        return wrapped


def gpu_turn():
    """Context manager holding the shared GPU turn across all the bake passes of ONE texture set (a few minutes)
    instead of queueing again for each of its passes. Re-entrant with the per-operator turns of
    tools/blender/turno_gpu.py; a no-op when that script is not active or Cycles runs on the CPU."""
    import contextlib
    op = getattr(bpy.ops.object, "bake", None)
    call = getattr(type(op), "__call__", None)
    T = getattr(call, "__globals__", {}).get("Turno")
    if T is None or bpy.context.scene.cycles.device != "GPU":
        return contextlib.nullcontext()
    return T()


# --------------------------------------------------------------------------- mesh utilities
def tag(ob, value, name="lod"):
    me = ob.data
    a = me.attributes.get(name) or me.attributes.new(name, "INT", "FACE")
    a.data.foreach_set("value", [int(value)] * len(me.polygons))
    return ob


def split_faces(ob, attr, value, name):
    """Move the faces whose int attribute == value into a new object."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.faces.layers.int.get(attr)
    bm2 = bm.copy()
    lay2 = bm2.faces.layers.int.get(attr)
    bmesh.ops.delete(bm2, geom=[f for f in bm2.faces if f[lay2] != value], context="FACES")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[lay] == value], context="FACES")
    bm.to_mesh(me)
    bm.free()
    me2 = bpy.data.meshes.new(name)
    bm2.to_mesh(me2)
    bm2.free()
    o2 = bpy.data.objects.new(name, me2)
    core.link(o2)
    for m in me.materials:
        me2.materials.append(m)
    for k in ("uv_mode",):
        if k in ob:
            o2[k] = ob[k]
    return o2


def copy_faces(ob, attr, value, name):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.faces.layers.int.get(attr)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[lay] != value], context="FACES")
    me2 = bpy.data.meshes.new(name)
    bm.to_mesh(me2)
    bm.free()
    o2 = bpy.data.objects.new(name, me2)
    core.link(o2)
    for m in me.materials:
        me2.materials.append(m)
    return o2


def decimated(ob, name, ratio=None, tris=None):
    o = core.duplicate(ob, name)
    n = core.tri_count(o)
    if tris is not None:
        ratio = min(1.0, tris / max(n, 1))
    if ratio is not None and ratio < 0.999 and n > 16:
        core.decimate(o, ratio)
        a = o.data.attributes.get("custom_normal")          # meaningless after a collapse
        if a is not None:
            o.data.attributes.remove(a)
        core.smooth(o, 42)
    return o


def to_group(ob, emats, src="glass", dst="main"):
    """Move the faces of one export material to another (LOD2: opaque dark windows)."""
    me = ob.data
    names = [m.name if m else "" for m in me.materials]
    if emats.get(src) is None or emats[src].name not in names or emats[dst].name not in names:
        return
    i, j = names.index(emats[src].name), names.index(emats[dst].name)
    idx = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", idx)
    idx[idx == i] = j
    me.polygons.foreach_set("material_index", idx)
    me.update()


def col_proxy(sp, src):
    """Convex hull of the body plus the tyre contact patches (the hull reaches the ground, like a parked car)."""
    w = sp.wheel
    bm = bmesh.new()
    bm.from_mesh(src.data)
    for y in (w["yf"], w["yr"]):
        for s in (1.0, -1.0):
            for dy in (-0.12, 0.12):
                bm.verts.new((s * (w["x"] + w["W"] / 2 - 0.01), y + dy, 0.015))
    bm.to_mesh(src.data)
    bm.free()
    return export.col_hull(src, max_faces=sp.col_faces or 96)


def drop_slivers(ob, area=1e-9):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bad = [f for f in bm.faces if f.calc_area() < area]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context="FACES")
        bm.to_mesh(ob.data)
    bm.free()
    return len(bad)


# --------------------------------------------------------------------------- baking
def _srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def paint_mask(tex):
    """alpha of the base colour := (window / lens alpha) * (1 - paint coverage). The coverage was parked in the
    emission colour by _vmat.cover_to_emit. Opaque materials ignore it; the game can use it to tint only paint."""
    if "emissive" not in tex:
        return
    b, e = tex["basecolor"], tex["emissive"]
    w, h = b.size
    pb = np.empty(w * h * 4, dtype=np.float32)
    pe = np.empty(w * h * 4, dtype=np.float32)
    b.pixels.foreach_get(pb)
    e.pixels.foreach_get(pe)
    pb = pb.reshape(-1, 4)
    cover = _srgb_to_lin(np.clip(pe.reshape(-1, 4)[:, 0], 0.0, 1.0))
    pb[:, 3] = np.clip(pb[:, 3] * (1.0 - cover), 16.0 / 255.0, 1.0)
    b.pixels.foreach_set(pb.ravel())
    b.filepath_raw = tex["paths"]["basecolor"]
    b.file_format = "PNG"
    b.save()
    b.reload()
    b.alpha_mode = "STRAIGHT"


def uv_mask(me, size, face_sel, layer="UVMap", grow=0.75):
    """Rasterise the UV triangles of the selected polygons: (size, size) bool, row 0 = v 0 (Blender pixel order)."""
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tl = np.empty(nt * 3, dtype=np.int32)
    tp = np.empty(nt, dtype=np.int32)
    me.loop_triangles.foreach_get("loops", tl)
    me.loop_triangles.foreach_get("polygon_index", tp)
    uv = np.empty(len(me.loops) * 2, dtype=np.float32)
    me.uv_layers[layer].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * size - 0.5                      # pixel centres at integer coordinates
    tri = uv[tl.reshape(-1, 3)[face_sel[tp]]]                # (n, 3, 2)
    mask = np.zeros((size, size), dtype=bool)
    for a, b, c in tri:
        x0 = max(int(math.floor(min(a[0], b[0], c[0]) - grow)), 0)
        x1 = min(int(math.ceil(max(a[0], b[0], c[0]) + grow)), size - 1)
        y0 = max(int(math.floor(min(a[1], b[1], c[1]) - grow)), 0)
        y1 = min(int(math.ceil(max(a[1], b[1], c[1]) + grow)), size - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-9:
            continue
        sg = 1.0 if d > 0 else -1.0
        ok = np.ones(xs.shape, dtype=bool)
        for p, q in ((a, b), (b, c), (c, a)):
            ln = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
            e = ((q[0] - p[0]) * (ys - p[1]) - (q[1] - p[1]) * (xs - p[0])) * sg / ln
            ok &= e >= -grow
        mask[y0:y1 + 1, x0:x1 + 1] |= ok
    return mask


def fix_ao(ob, tex):
    """Materials tagged with ao_floor (glass, lenses, lamp internals) get at least that much baked AO: a pane of
    glass must not be darkened by what is behind it, and a lamp bowl behind its lens must still catch light."""
    me = ob.data
    floors = {}
    for i, sl in enumerate(ob.material_slots):
        if sl.material is not None and "ao_floor" in sl.material:
            floors.setdefault(float(sl.material["ao_floor"]), []).append(i)
    if not floors:
        return
    img = tex["orm"]
    size = img.size[0]
    px = np.empty(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(size, size, 4)
    mi = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", mi)
    for v, slots in sorted(floors.items()):
        m = uv_mask(me, size, np.isin(mi, slots))
        px[..., 0][m] = np.maximum(px[..., 0][m], v)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = tex["paths"]["orm"]
    img.file_format = "PNG"
    img.save()
    img.reload()


def resize(tex, key, size):
    img = tex[key]
    if img.size[0] <= size:
        return
    img.scale(size, size)
    p = tex["paths"][key].replace(".png", f"_{size}.png")
    img.filepath_raw = p
    img.file_format = "PNG"
    img.save()
    img.reload()
    tex["paths"][key] = p


def bake_set(name, parts, size, groups=None, ground=False, occluders=(), alpha=False, emission=False, margin=0.003,
             split_lod1=False, paint_group="paint", **bk):
    """atlas + bake + export materials. Returns (lod0 object, lod1 object or None, tex, export materials)."""
    if fast():
        size = max(256, size // 4)
        bk.update(samples_ao=24, samples_emit=6, samples_nrm=4)
    ob = bake.atlas(parts, name + "_bake", margin=margin)
    l1 = split_faces(ob, "lod", 1, name + "_l1") if split_lod1 else None
    if l1 is not None:
        l1.hide_render = True
    if emission:                                 # emission colour = paint coverage. Unlinked it is white by default:
        for sl in ob.material_slots:             # it must read 'no cover' except on the unpainted materials of the
            if sl.material is None or sl.material.get("bake_group") == paint_group:      # paint group (see in_paint)
                continue
            for nd in sl.material.node_tree.nodes:
                if nd.type == "BSDF_PRINCIPLED" and not nd.inputs["Emission Color"].is_linked:
                    nd.inputs["Emission Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    with gpu_turn():                             # one GPU turn per texture set (all its passes), released in between
        tex = bake.bake(ob, name, size, ground=ground, occluders=list(occluders), alpha=alpha, emission=emission, **bk)
    if emission:
        paint_mask(tex)
    fix_ao(ob, tex)
    emats = bake.assign_export_materials(ob, name, tex, groups)
    bake.strip_uv(ob)
    if l1 is not None:
        assign_like(l1, emats)
        bake.strip_uv(l1)
        l1.hide_render = False
    return ob, l1, tex, emats


def assign_like(ob, emats):
    """Give `ob` (same procedural materials, never baked) the export materials of the baked object."""
    me = ob.data
    sg = []
    for s in ob.material_slots:
        g = s.material.get("bake_group", "main") if s.material else "main"
        sg.append(g if g in emats else "main")
    uniq = [g for g in emats if g in sg]
    idx = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", idx)
    remap = np.array([uniq.index(g) for g in sg], dtype=np.int32) if sg else np.zeros(1, dtype=np.int32)
    new = remap[np.clip(idx, 0, len(remap) - 1)]
    me.materials.clear()
    for g in uniq:
        me.materials.append(emats[g])
    me.polygons.foreach_set("material_index", new)
    me.update()


# --------------------------------------------------------------------------- exterior details
def exterior(sp, M, body, detail=True):
    """Mirrors, wipers, plates, handles, antenna, lamp internals, exhaust... placed on the clean body surface."""
    n = sp.name
    parts = []
    hw = sp.hw
    mi = sp.mirrors
    if mi:
        for s in (1.0, -1.0):
            ps = vp.mirror(f"{n}_mirror{'L' if s > 0 else 'R'}", M, s, mi.get("mat", "trim"))
            x = body.side_x(mi["y"], mi["z"], s) - 0.012
            for p in ps:
                p.data.transform(Matrix.Translation((s * x, mi["y"], mi["z"])))
            parts += ps
    for k, (pv, tip, bl) in enumerate(sp.wipers or []):
        parts += vp.wiper(f"{n}_wiper{k}", M, pv, tip, body, bl)
    if sp.antenna:
        ax, ay = sp.antenna[:2]
        loc, _ = body.ray((ax, ay, 3.0), (0, 0, -1))
        if loc is not None:
            parts += vp.antenna(n + "_antenna", M, loc, *(sp.antenna[2:]))
    for key, y0, d in (("plate_f", -4.0, 1.0), ("plate_r", 4.0, -1.0)):
        z = sp.get(key + "_z")
        if z is None:
            continue
        ps = vp.plate(f"{n}_{key}", M, key)
        for p in ps:
            vb.place_on(p, body, (sp.get(key + "_x") or 0.0, y0, z), (0, d, 0), lift=sp.get(key + "_lift", 0.004))
        parts += ps
    for k, h in enumerate(sp.handles or []):
        hy, hz = h[0], h[1]
        for s in ((1.0, -1.0) if len(h) < 3 or not h[2] else (float(h[2]),)):       # (y, z[, side])
            for o in vp.handle_unit(f"{n}_handle{k}", M, sp.handle_mat or "trim", *(sp.handle_size or (0.135, 0.044))):
                vb.place_on(o, body, (s * 3.0, hy, hz), (-s, 0, 0), lift=-0.001)
                parts.append(o)
    if sp.fuel_flap:                                                 # (y, z, side[, w, h])
        fy, fz, fs = sp.fuel_flap[:3]
        for o in vp.fuel_flap(n + "_fuel", M, *sp.fuel_flap[3:5]):
            vb.place_on(o, body, (fs * 3.0, fy, fz), (-fs, 0, 0), lift=-0.0015)
            parts.append(o)
    if detail:
        for k, (bx, bz, br, bd, bulb) in enumerate(sp.head_bowls or []):
            for s in (1.0, -1.0):
                loc, _ = body.ray((s * bx, -4.0, bz), (0, 1, 0))
                if loc is None:
                    continue
                for p in vp.reflector(f"{n}_bowl{k}", M, br, bd, bulb):
                    p.data.transform(Matrix.Translation((loc.x, loc.y + 0.02, loc.z)))
                    parts.append(p)
        for k, (bx, bz, kind) in enumerate(sp.tail_bulbs or []):
            for s in (1.0, -1.0):
                loc, _ = body.ray((s * bx, 4.0, bz), (0, -1, 0))
                if loc is None:
                    continue
                b = geo.sphere(f"{n}_tbulb{k}", 0.014, 10, 7, (loc.x, loc.y - 0.03, loc.z), M["bulb_" + kind])
                parts.append(b)
    for k, (ry, rz) in enumerate(sp.repeaters or []):
        for s in (1.0, -1.0):
            r = vp.rbox(f"{n}_rep{k}", (0.05, 0.012, 0.022), 0.008, M["bulb_amber"], levels=0)
            vb.place_on(r, body, (s * 3.0, ry, rz), (-s, 0, 0), lift=0.002)
            parts.append(r)
    if sp.exhaust:
        ex, ey, ez = sp.exhaust
        t = vp.tube(n + "_exhaust", [(ex, ey - 0.35, ez + 0.02), (ex, ey - 0.06, ez), (ex, ey, ez - 0.004)], 0.024, 10, M["exhaust"], caps=False)
        parts.append(t)
        t2 = vp.tube(n + "_exhaust_in", [(ex, ey - 0.0005, ez - 0.004), (ex, ey - 0.08, ez)], 0.021, 10, M["gap"], caps=True)
        parts.append(t2)
    for fn in sp.extra_parts or []:
        parts += fn(sp, M, body)
    for p in parts:
        tag(p, 2)
    return parts


# --------------------------------------------------------------------------- the whole vehicle (unbaked)
def collect(sp, lod1=True):
    """Build every part with its procedural materials. Returns a dict (objects are in the scene)."""
    w = sp.wheel
    with cpu_gfx():
        Mb = vm.body_materials(sp)
        Mw = vm.wheel_materials(sp, w["R"], w["Rr"], w["W"])
        Mi = vm.interior_materials(sp) if sp.cab else None
    out = {"Mb": Mb, "Mw": Mw, "Mi": Mi}
    b0 = vb.Body(sp, Mb, sp.level or 2, True)
    o0 = b0.run()
    out["body0"] = b0
    shell0 = [o0["body"], *o0["glass"], *o0["lens"]]
    for o in shell0:
        tag(o, 0)
    det = exterior(sp, Mb, b0) + [tag(o, 2) for o in o0["parts"]]
    shell1 = []
    if lod1:
        b1 = vb.Body(sp, Mb, max(1, (sp.level or 2) - 1), False, tag="_l1")
        o1 = b1.run()
        shell1 = [o1["body"], *o1["glass"]]
        for o in shell1:
            tag(o, 1)
        core.delete(o1["parts"])
        out["col_src"] = core.duplicate(o1["body"], sp.name + "_colsrc")
    else:
        out["col_src"] = core.duplicate(o0["body"], sp.name + "_colsrc")
    out["col_src"].hide_render = True
    out["shell0"], out["shell1"], out["details"] = shell0, shell1, det
    out["wheel"] = vp.wheel(sp.name + "_w", Mw, w["W"], w["R"], w["Rr"], w.get("style"), True, w.get("nuts", 4))
    if sp.cab:
        cab = vi.shell(sp, Mi, b0.cols)
        out["cabin"] = [cab] + vi.contents(sp, Mi, b0)
    else:
        out["cabin"] = []
    return out


def wheel_positions(sp):
    w = sp.wheel
    z = sp.wheel_z
    pos = []
    for i, y in enumerate((w["yf"], w["yr"])):
        for s in (1.0, -1.0):
            steer = (w.get("steer", 0.0) if i == 0 else 0.0)
            pos.append((s * w["x"], y, z, 37.0 + 83.0 * len(pos), steer))
    return pos


def preview(sp, lod=0):
    """Unbaked car for fast look-dev renders (procedural materials straight in Cycles)."""
    c = collect(sp, lod1=bool(lod))
    one = core.join(c["wheel"], sp.name + "_wheel")
    ws = vp.place_wheels(one, wheel_positions(sp), sp.name, as_objects=True)
    core.delete(one)
    core.delete(c["col_src"])
    if lod:
        core.delete(c["shell0"])
    return c


# --------------------------------------------------------------------------- bake + assemble
def build(sp):
    name = sp.name
    c = collect(sp, lod1=True)
    # ---- collision proxy from the low body (no mirrors / antenna)
    col = col_proxy(sp, c["col_src"])
    core.delete(c["col_src"])
    col.hide_render = True
    if True:
        # ---- wheel set (one wheel at the origin)
        wsize = sp.wheel_tex or 2048
        wob, _, wtex, _ = bake_set(name + "_wheel", c["wheel"], wsize, ground=False, margin=0.004, ao_dist=0.12)
        wob.hide_render = True
        # ---- cabin set
        iob = None
        if c["cabin"]:
            isize = sp.int_tex or 1024
            for o in c["cabin"]:
                o.hide_render = False
            iob, _, itex, _ = bake_set(name + "_int", c["cabin"], isize, ground=False, margin=0.004, ao_dist=0.30,
                                       ao_strength=0.55, ao_in_base=0.2)
            iob.hide_render = True
        # ---- body set: LOD0 + LOD1 shells share UVs (one part), details are separate parts
        shell = core.join(c["shell0"] + c["shell1"], name + "_shell")
        shell["uv_mode"] = "own"
        # occluders for the AO of the body: wheels in their arches
        occ = vp.place_wheels(wob, wheel_positions(sp), name + "_occ")
        for o in occ:
            o.hide_render = False
        bsize = sp.body_tex or 4096
        pg = sp.paint_group or "paint"
        groups = {"glass": {"alpha_mode": "BLEND"}}
        if sp.paint_factor:                       # default colour for props the map does not tint (scooter)
            groups[pg] = {"tint": tuple(sp.paint_factor)}
        bob, l1, btex, emats = bake_set(name, [shell] + c["details"], bsize, groups=groups,
                                        ground=True, occluders=occ, alpha=True, emission=True, margin=0.0025,
                                        split_lod1=True, paint_group=pg, ao_dist=0.35, ao_in_base=0.25)
        core.delete(occ)
    if not fast():
        resize(btex, "orm", bsize // 2)
    if pg in emats:
        p = emats[pg].node_tree.nodes.get("Principled BSDF")
        if p is not None:                                   # exported as KHR_materials_clearcoat
            p.inputs["Coat Weight"].default_value = 1.0
            p.inputs["Coat Roughness"].default_value = sp.coat_rough or 0.07
    # ---- LOD0
    wheels0 = vp.place_wheels(wob, wheel_positions(sp), name)
    lod0_parts = [bob] + wheels0 + ([iob] if iob else [])
    # ---- LOD1: low shell + decimated details / wheels / cabin
    det1 = decimated(copy_faces(bob, "lod", 2, name + "_det1src"), name + "_det1", sp.det1_ratio or 0.22)
    w1 = decimated(wob, name + "_w1", tris=sp.wheel1_tris or 700)
    wheels1 = vp.place_wheels(w1, wheel_positions(sp), name + "_l1")
    parts1 = [l1, det1] + wheels1
    if iob:
        parts1.append(decimated(iob, name + "_int1", tris=sp.int1_tris or 2200))
    # ---- LOD2 source: low shell + wheels, no cabin (glass goes opaque-dark by decimation of the same faces)
    w2 = decimated(wob, name + "_w2", tris=110)
    l2 = core.duplicate(l1, name + "_l2a")
    to_group(l2, emats, "glass", "main")
    parts2 = [l2] + vp.place_wheels(w2, wheel_positions(sp), name + "_l2")
    core.delete([w1, w2, wob])
    for o in lod0_parts + parts1 + parts2:
        o.hide_render = False
    lod1 = core.join(parts1, name + "_LOD1tmp")
    lod2 = core.join(parts2, name + "_LOD2tmp")
    n2 = core.tri_count(lod2)
    if n2 > (sp.lod2_tris or 3200):
        core.decimate(lod2, (sp.lod2_tris or 3200) / n2)
        a = lod2.data.attributes.get("custom_normal")
        if a is not None:
            lod2.data.attributes.remove(a)
        core.smooth(lod2, 42)
    for o in (lod1, lod2):
        for lay in list(o.data.uv_layers):
            if lay.name != "UVMap":
                o.data.uv_layers.remove(lay)
    mn, mx = core.world_bounds(lod0_parts)
    off = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    extras = {"texture_size": bsize if not fast() else max(256, bsize // 4), "lod_dist": sp.lod_dist or 14.0,
              "lod2_dist": sp.lod2_dist or 45.0}
    root, lod0, lod1, col = export.assemble(name, lod0_parts, sp.surface or "metal", "vehicle", col, None, "bottom",
                                            extras, lod1=lod1)
    core.apply_transform(lod2)
    lod2.data.transform(Matrix.Translation(-off))
    lod2.parent = root
    lod2.name = f"{name}_LOD2"
    lod2.data.name = f"{name}_LOD2"
    lod2["surface"] = sp.surface or "metal"
    for o in (lod0, lod1, lod2):
        clean_attributes(o)
        if o.data.validate(clean_customdata=False):          # decimation leftovers (degenerate / doubled faces)
            print("VALIDATED", o.name)
            o.data.update()
    print("VEHICLE", name, "tris LOD0", core.tri_count(lod0), "LOD1", core.tri_count(lod1), "LOD2", core.tri_count(lod2))
    return root


def clean_attributes(ob):
    """Drop the construction attributes (cage coordinates, stored normals...) before export."""
    me = ob.data
    for a in list(me.attributes):
        if a.name in ("v_col", "v_ring", "v_n0", "v_edge", "f_kind", "f_uvnew", "lod", "crease_edge"):
            try:
                me.attributes.remove(a)
            except Exception:
                pass
