"""Atlas UVs + Cycles bakes of the procedural materials into glTF-ready texture sets.

Passes: base colour (emission trick, metallic-safe), tangent normal (OpenGL, includes
bevel-shader rounding + all bump layers), AO (self + optional ground), roughness and
metallic (emission trick). ORM is packed R=AO G=rough B=metal.
"""
import math
import os

import bmesh
import bpy
import numpy as np

from . import core

# --------------------------------------------------------------------------- UVs


def _poly_uv_area(me, layer):
    n = len(me.loops)
    uv = np.empty(n * 2, dtype=np.float64)
    me.uv_layers[layer].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    starts = np.empty(len(me.polygons), dtype=np.int64)
    totals = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_start", starts)
    me.polygons.foreach_get("loop_total", totals)
    # shoelace per polygon
    nxt = np.arange(n) + 1
    ends = starts + totals
    nxt[ends - 1] = starts
    cross = uv[:, 0] * uv[nxt, 1] - uv[nxt, 0] * uv[:, 1]
    poly_idx = np.repeat(np.arange(len(starts)), totals)
    areas = np.abs(np.bincount(poly_idx, weights=cross, minlength=len(starts))) * 0.5
    return float(areas.sum())


def _scale_uv(me, layer, s):
    n = len(me.loops)
    uv = np.empty(n * 2, dtype=np.float64)
    me.uv_layers[layer].data.foreach_get("uv", uv)
    uv *= s
    me.uv_layers[layer].data.foreach_set("uv", uv)


def smart_project(ob, angle=60, margin=0.0):
    core.select_only(ob)
    me = ob.data
    if "UVMap" not in me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers.active = me.uv_layers["UVMap"]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def prepare_part(ob, weight=1.0):
    """UVs for one part: unwrap (unless own), normalise to meters, copy to dUV, apply weight."""
    core.apply_modifiers(ob)
    core.apply_transform(ob)
    me = ob.data
    if len(me.polygons) == 0:
        return ob
    if ob.get("uv_mode", "smart") != "own" or "UVMap" not in me.uv_layers:
        smart_project(ob, ob.get("uv_angle", 60))
    # keep only UVMap (+ an optional pre-existing decal layer)
    a3 = sum(p.area for p in me.polygons)
    auv = _poly_uv_area(me, "UVMap")
    if auv > 1e-12 and a3 > 1e-12:
        _scale_uv(me, "UVMap", math.sqrt(a3 / auv))
    if "dUV" not in me.uv_layers:
        d = me.uv_layers.new(name="dUV")
        src = np.empty(len(me.loops) * 2)
        me.uv_layers["UVMap"].data.foreach_get("uv", src)
        d.data.foreach_set("uv", src)
    w = ob.get("texel_weight", weight)
    if w != 1.0:
        _scale_uv(me, "UVMap", w)
    me.uv_layers.active = me.uv_layers["UVMap"]
    return ob


def _offset_uv(me, layer, du, dv):
    n = len(me.loops)
    uv = np.empty(n * 2, dtype=np.float64)
    me.uv_layers[layer].data.foreach_get("uv", uv)
    uv[0::2] += du
    uv[1::2] += dv
    me.uv_layers[layer].data.foreach_set("uv", uv)


def atlas(parts, name, margin=0.004, pack_shape="CONVEX"):
    """Prepare every part, join them and pack the UVMap into 0..1.
    Parts sharing the same ob["uv_share"] key (identical meshes, e.g. 4 wheels) overlap
    in the atlas and share texels; every other part is kept apart."""
    parts = [p for p in parts if p is not None and len(p.data.polygons)]
    groups = {}
    for k, p in enumerate(parts):
        prepare_part(p)
        g = p.get("uv_share") or f"__{k}"
        if g not in groups:
            groups[g] = len(groups)
        # move every share-group far away from the others before packing
        gi = groups[g]
        _offset_uv(p.data, "UVMap", (gi % 64) * 300.0, (gi // 64) * 300.0)
    ob = core.join(parts, name)
    me = ob.data
    for lay in me.uv_layers:
        lay.active_render = lay.name == "UVMap"
    me.uv_layers.active = me.uv_layers["UVMap"]
    core.select_only(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, rotate_method="ANY", scale=True,
                            merge_overlap=True, margin_method="FRACTION", margin=margin, pin=False,
                            shape_method=pack_shape)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


# --------------------------------------------------------------------------- bake


def _principled(mat):
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    return None


def _output(mat):
    for n in mat.node_tree.nodes:
        if n.type == "OUTPUT_MATERIAL" and n.is_active_output:
            return n
    for n in mat.node_tree.nodes:
        if n.type == "OUTPUT_MATERIAL":
            return n


def _rewire(mat, socket_name):
    nt = mat.node_tree
    out = _output(mat)
    p = _principled(mat)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    inp = p.inputs[socket_name]
    if inp.is_linked:
        nt.links.new(inp.links[0].from_socket, em.inputs["Color"])
    else:
        v = inp.default_value
        if hasattr(v, "__len__"):
            em.inputs["Color"].default_value = (v[0], v[1], v[2], 1.0)
        else:
            em.inputs["Color"].default_value = (v, v, v, 1.0)
    old = out.inputs["Surface"].links[0].from_socket
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return em, old


def _restore(mat, em, old):
    nt = mat.node_tree
    nt.links.new(old, _output(mat).inputs["Surface"])
    nt.nodes.remove(em)


def _new_image(name, size, noncolor, alpha=False):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, size, size, alpha=alpha, float_buffer=False)
    img.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    return img


def _pixels(img):
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def _save(img, path):
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


def bake(ob, name, size=1024, ao_dist=0.5, ground=True, samples_ao=96, samples_emit=24, samples_nrm=12,
         alpha=False, ao_strength=0.9, ao_in_base=0.35, emission=False, out_dir=None, occluders=(), _retry=False):
    """Bake the texture set of `ob` (single object, materials = smart bake sources).
    Returns dict with bpy images + file paths."""
    sc = bpy.context.scene
    out_dir = out_dir or os.path.join(core.WORK, name)
    os.makedirs(out_dir, exist_ok=True)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("bake_world")
    sc.world.color = (0, 0, 0)
    # only the baked object (plus ground / occluders) is visible to the bake
    hidden = []
    for o in sc.objects:
        if o is not ob and o not in occluders and not o.hide_render:
            o.hide_render = True
            hidden.append(o)
    gnd = None
    if ground:
        mn, mx = core.world_bounds(ob)
        c = (mn + mx) / 2
        ext = max(mx.x - mn.x, mx.y - mn.y) * 2 + 2
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=ext / 2)
        for v in bm.verts:
            v.co.x += c.x
            v.co.y += c.y
            v.co.z = mn.z - 0.002
        gnd = core.obj_from_bmesh("__bake_ground", bm)
    core.select_only(ob)
    bk = sc.render.bake
    bk.target = "IMAGE_TEXTURES"
    bk.margin = max(4, size // 96)
    bk.margin_type = "EXTEND"
    bk.use_clear = True
    bk.normal_space = "TANGENT"
    mats = [s.material for s in ob.material_slots if s.material]
    mats = list(dict.fromkeys(mats))
    tnodes = {}
    for m in mats:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.name = "__bake_target"
        tnodes[m] = n

    def target(img):
        for m, n in tnodes.items():
            n.image = img
            for x in m.node_tree.nodes:
                x.select = False
            n.select = True
            m.node_tree.nodes.active = n

    def run(kind, samples):
        sc.cycles.samples = samples
        try:
            bpy.ops.object.bake(type=kind)
        except RuntimeError as e:
            if "out of memory" in str(e).lower() or "CUDA" in str(e):
                print("bake on GPU failed, retrying on CPU:", e)
                sc.cycles.device = "CPU"
                bpy.ops.object.bake(type=kind)
            else:
                raise

    imgs = {}
    # normal
    img_n = _new_image(f"{name}_normal", size, True)
    img_n.generated_color = (0.5, 0.5, 1.0, 1.0)
    target(img_n)
    run("NORMAL", samples_nrm)
    imgs["normal"] = img_n
    # AO
    img_ao = _new_image(f"{name}_ao", size, True)
    target(img_ao)
    sc.world.light_settings.distance = ao_dist
    run("AO", samples_ao)
    if gnd:
        core.delete(gnd)
    # emission-trick passes
    chans = [("base", "Base Color", False), ("rough", "Roughness", True), ("metal", "Metallic", True)]
    if alpha:
        chans.append(("alpha", "Alpha", True))
    if emission:
        chans.append(("emit", "Emission Color", False))
    for tag, sock, nc in chans:
        img = _new_image(f"{name}_{tag}", size, nc)
        target(img)
        saved = [(m, *_rewire(m, sock)) for m in mats]
        run("EMIT", samples_emit if tag == "base" else max(8, samples_emit // 2))
        for m, em, old in saved:
            _restore(m, em, old)
        imgs[tag] = img
    for m, n in tnodes.items():
        m.node_tree.nodes.remove(n)
    for o in hidden:
        o.hide_render = False

    # ---- sanity check: a GPU bake that silently failed (shared GPU under memory pressure) leaves AO and roughness
    # at ~0 everywhere -> redo the whole bake on the CPU
    ao_mean = float(_pixels(img_ao)[..., 0].mean())
    rough_mean = float(_pixels(imgs["rough"])[..., 0].mean())
    if (ao_mean < 0.04 or rough_mean < 0.02) and sc.cycles.device == "GPU" and not _retry:
        print("bake sanity check failed (AO %.3f, rough %.3f) -> re-baking %s on CPU" % (ao_mean, rough_mean, name))
        for img in list(imgs.values()) + [img_ao]:
            if img.name in bpy.data.images and img is not img_n:
                bpy.data.images.remove(img)
        bpy.data.images.remove(img_n)
        core.setup_cycles(sc.cycles.samples, use_gpu=False)
        return bake(ob, name, size, ao_dist, ground, samples_ao, samples_emit, samples_nrm, alpha, ao_strength,
                    ao_in_base, emission, out_dir, occluders, _retry=True)
    # ---- post: pack ORM, fold a bit of AO into base colour, alpha
    ao = _pixels(img_ao)[..., 0]
    ao = 1.0 - (1.0 - ao) * ao_strength
    rough = _pixels(imgs["rough"])[..., 0]
    metal = _pixels(imgs["metal"])[..., 0]
    h, w = ao.shape
    orm = np.ones((h, w, 4), dtype=np.float32)
    orm[..., 0], orm[..., 1], orm[..., 2] = ao, np.clip(rough, 0.03, 1.0), metal
    img_orm = _new_image(f"{name}_orm", size, True)
    img_orm.pixels.foreach_set(orm.ravel())
    base = _pixels(imgs["base"]).copy()
    if ao_in_base > 0:
        k = 1.0 - (1.0 - ao) * ao_in_base
        base[..., :3] *= k[..., None]
    if alpha:
        a = _pixels(imgs["alpha"])[..., 0]
        base[..., 3] = a
        img_b = _new_image(f"{name}_basecolor", size, False, alpha=True)
        img_b.alpha_mode = "STRAIGHT"
    else:
        base[..., 3] = 1.0
        img_b = _new_image(f"{name}_basecolor", size, False)
    img_b.pixels.foreach_set(base.ravel())
    paths = {}
    for tag, img in (("basecolor", img_b), ("normal", img_n), ("orm", img_orm)):
        p = os.path.join(out_dir, f"{name}_{tag}.png")
        _save(img, p)
        paths[tag] = p
    if emission:
        p = os.path.join(out_dir, f"{name}_emissive.png")
        _save(imgs["emit"], p)
        paths["emissive"] = p
    # reload from disk so the exporter embeds clean files
    res = {}
    for tag, p in paths.items():
        img = bpy.data.images.load(p, check_existing=False)
        img.colorspace_settings.name = "sRGB" if tag in ("basecolor", "emissive") else "Non-Color"
        if tag == "basecolor" and alpha:
            img.alpha_mode = "STRAIGHT"
        res[tag] = img
    for t in ("normal", "ao", "base", "rough", "metal", "alpha", "emit"):
        if t in imgs and imgs[t].name in bpy.data.images:
            bpy.data.images.remove(imgs[t])
    for i in (img_orm, img_b):
        bpy.data.images.remove(i)
    res["paths"] = paths
    return res


# --------------------------------------------------------------------------- export materials


def _occlusion_group():
    g = bpy.data.node_groups.get("glTF Material Output")
    if g:
        return g
    g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    g.interface.new_socket("Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def export_material(name, tex, tint=None, alpha_mode=None, double_sided=False, emissive=None,
                    emissive_strength=1.0, rough_mul=None):
    """glTF-friendly Principled material referencing the baked images."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    p = N["Principled BSDF"] if "Principled BSDF" in N else N.new("ShaderNodeBsdfPrincipled")
    tb = N.new("ShaderNodeTexImage")
    tb.image = tex["basecolor"]
    if tint is not None:
        mx = N.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        L.new(tb.outputs[0], mx.inputs[6])
        mx.inputs[7].default_value = (*tint[:3], 1.0)
        L.new(mx.outputs[2], p.inputs["Base Color"])
    else:
        L.new(tb.outputs[0], p.inputs["Base Color"])
    to = N.new("ShaderNodeTexImage")
    to.image = tex["orm"]
    sp = N.new("ShaderNodeSeparateColor")
    L.new(to.outputs[0], sp.inputs[0])
    L.new(sp.outputs[1], p.inputs["Roughness"])
    L.new(sp.outputs[2], p.inputs["Metallic"])
    g = N.new("ShaderNodeGroup")
    g.node_tree = _occlusion_group()
    L.new(sp.outputs[0], g.inputs["Occlusion"])
    tn = N.new("ShaderNodeTexImage")
    tn.image = tex["normal"]
    nm = N.new("ShaderNodeNormalMap")
    L.new(tn.outputs[0], nm.inputs["Color"])
    L.new(nm.outputs[0], p.inputs["Normal"])
    if alpha_mode == "MASK":
        rnd = N.new("ShaderNodeMath")
        rnd.operation = "ROUND"
        L.new(tb.outputs[1], rnd.inputs[0])
        L.new(rnd.outputs[0], p.inputs["Alpha"])
    elif alpha_mode == "BLEND":
        L.new(tb.outputs[1], p.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
    if emissive is not None:
        if isinstance(emissive, bpy.types.Image):
            te = N.new("ShaderNodeTexImage")
            te.image = emissive
            L.new(te.outputs[0], p.inputs["Emission Color"])
        else:
            p.inputs["Emission Color"].default_value = (*emissive[:3], 1.0)
        p.inputs["Emission Strength"].default_value = emissive_strength
    m.use_backface_culling = not double_sided
    return m


def assign_export_materials(ob, name, tex, groups=None):
    """Replace the procedural materials by export materials, one per bake group.
    groups: {'main': {...kwargs for export_material}, 'paint': {'tint': (r,g,b)}, ...}"""
    groups = groups or {}
    me = ob.data
    slot_groups = []
    for s in ob.material_slots:
        g = s.material.get("bake_group", "main") if s.material else "main"
        if g == "keep" and "keep" not in groups:
            g = "main"          # constant-colour parts are baked into the atlas: no need for a separate material
        slot_groups.append(g)
    uniq = list(dict.fromkeys(slot_groups))
    emats = {}
    for g in uniq:
        kw = dict(groups.get(g, {}))
        suffix = "" if g == "main" else "_" + g
        emats[g] = export_material(f"{name}{suffix}", tex, **kw)
    idx = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", idx)
    remap = np.array([uniq.index(g) for g in slot_groups], dtype=np.int32)
    new_idx = remap[np.clip(idx, 0, len(remap) - 1)] if len(remap) else idx
    me.materials.clear()
    for g in uniq:
        me.materials.append(emats[g])
    me.polygons.foreach_set("material_index", new_idx)
    me.update()
    return emats


def strip_uv(ob, keep=("UVMap",)):
    me = ob.data
    for lay in list(me.uv_layers):
        if lay.name not in keep:
            me.uv_layers.remove(lay)
    if "UVMap" in me.uv_layers:
        me.uv_layers.active = me.uv_layers["UVMap"]
        me.uv_layers["UVMap"].active_render = True
