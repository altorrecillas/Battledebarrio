"""Combat dressing / cover: sandbag wall, jersey barrier, pallets, crates, construction fence, cable reel,
tyres, cardboard boxes, cement sacks."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils import noise as mnoise

from lib import core, export, geo, kit, mats, text2d
from props.street import tag_graphic

INK = (0.07, 0.07, 0.08)


def wood_mat(name, color=(0.48, 0.38, 0.26), tex="rough_wood", scale=1.0, dirt=0.6, coords="duv"):
    return mats.smart(name, color, 0.85, 0.0, tex=tex, tex_mode="color", tex_scale=scale, tex_coords=coords, bump_tex=0.6,
                      var=0.15, var_scale=3.0, layers=[
                          mats.fade(amount=0.4, lighten=0.15, desat=0.4, z0=0.0, z1=1.0),
                          mats.edge_wear(color=(0.62, 0.52, 0.38), rough=0.9, metal=0.0, amount=0.35, radius=0.004),
                          mats.dirt(amount=dirt, dist=0.05), mats.grime(height=0.15, amount=0.6),
                          mats.dust(amount=0.4)])


# =========================================================================== sandbags
def _bag(seed, L=0.58, W=0.32, H=0.15):
    rng = random.Random(seed)
    b = geo.box("bag", (L, W, H), (0, 0, 0), None, bevel=0.06, seg=3)
    bm = bmesh.new()
    bm.from_mesh(b.data)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.12], cuts=1, use_grid_fill=True)
    bm.to_mesh(b.data)
    bm.free()
    off = Vector((seed * 1.7, seed * 0.3, seed * 2.1))
    for v in b.data.vertices:
        x, y, z = v.co
        t = (x + L / 2) / L
        # tied end narrower + flattened top/bottom pillow shape
        pinch = 1.0 - 0.22 * max(0.0, t - 0.82) / 0.18
        v.co.y *= pinch
        v.co.z *= pinch * (0.85 + 0.15 * (1 - (2 * y / W) ** 2))
        v.co += mnoise.noise_vector(v.co * 6.0 + off) * 0.012
    b.data.transform(Matrix.Rotation(rng.uniform(-0.06, 0.06), 4, "Z"))
    return b


@kit.prop("sandbag_wall_01", surface="fabric", category="combat",
          render=dict(floor="cobble", views=[dict(az=210, elev=18, margin=1.1)]))
def sandbag_wall_01():
    name = "sandbag_wall_01"
    rng = random.Random(5)
    bags = []
    rows = [(2, 0), (2, 1), (2, 0), (1, 1), (1, 0), (1, 1)]
    z = 0.065
    for r, (depth, stagger) in enumerate(rows):
        n = 4 if not stagger else 3
        xs = [(-0.87 + 0.58 * i + (0.29 if stagger else 0.0)) for i in range(n)]
        if not stagger:
            xs = [-0.87, -0.29, 0.29, 0.87]
        ys = [0.0] if depth == 1 else [-0.17, 0.17]
        for y in ys:
            for x in xs:
                b = _bag(r * 31 + int(x * 10) + int(y * 50) + 7)
                yy = y + (0.06 if depth == 1 else 0.0) * (r - 3)
                b.data.transform(Matrix.Translation((x + rng.uniform(-0.03, 0.03), yy + rng.uniform(-0.02, 0.02), z)))
                b["uv_share"] = "bag%d" % (len(bags) % 4)
                bags.append(b)
        z += 0.128
    stencil = text2d.graphic(name + "_st", 256, 128, [
        {"text": "LF-07", "font": "dejavu_cond_bold", "size": 60, "x": 128, "y": 36, "color": (0.15, 0.13, 0.1)}])
    m = mats.smart(name + "_burlap", (0.50, 0.42, 0.29), 0.95, 0.0, tex="hessian_230", tex_mode="tint", tex_scale=2.5,
                   bump_tex=0.8, var=0.18, var_scale=2.0, layers=[
                       mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=3.0, detail=6)[0], 0.5, 0.62),
                                       (0.34, 0.30, 0.22), 0.95, 0.0),
                       mats.dirt(amount=0.85, dist=0.08, color=(0.12, 0.10, 0.07)),
                       mats.grime(height=0.35, amount=0.8, color=(0.2, 0.16, 0.11)),
                       mats.dust(amount=0.6, color=(0.58, 0.53, 0.45), lo=0.2)])
    for b in bags:
        core.set_material(b, m)
    col = export.col_boxes([((0, 0, 0.21), (2.02, 0.66, 0.42)), ((0, 0.0, 0.62), (2.0, 0.36, 0.40))])
    root = kit.standard(name, bags, 1024, "fabric", "combat", col=col, lod1_ratio=0.3, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "Sandbag cover wall ~2.35 x 0.70 x 0.80 m (2 bags deep at the base, 6 courses). Crouch cover; "
                     "blocks bullets."}


# =========================================================================== jersey barrier
@kit.prop("jersey_barrier_01", surface="concrete", category="combat",
          render=dict(floor="asphalt", views=[dict(az=210, elev=16, margin=1.1)]))
def jersey_barrier_01():
    name = "jersey_barrier_01"
    L = 2.0
    sec = [(-0.305, 0.0), (0.305, 0.0), (0.305, 0.075), (0.18, 0.33), (0.08, 0.80), (0.06, 0.81), (-0.06, 0.81),
           (-0.08, 0.80), (-0.18, 0.33), (-0.305, 0.075)]
    bm = bmesh.new()
    rings = []
    for x in (-L / 2, L / 2):
        rings.append([bm.verts.new((x, y, z)) for (y, z) in sec])
    n = len(sec)
    for i in range(n):
        bm.faces.new([rings[0][i], rings[0][(i + 1) % n], rings[1][(i + 1) % n], rings[1][i]])
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    body = core.obj_from_bmesh("barrier", bm, None)
    core.bevel(body, 0.015, 2, angle=30)
    # forklift slots
    for x in (-0.5, 0.5):
        cut = geo.box("slot", (0.25, 0.8, 0.08), (x, 0, 0.03), None)
        core.boolean(body, cut, "DIFFERENCE")
    body["uv_mode"] = "smart"
    # end connectors (steel loops)
    loops = []
    for s in (-1, 1):
        for z in (0.25, 0.6):
            pts = [(s * (L / 2 - 0.01), -0.05, z), (s * (L / 2 + 0.05), -0.05, z), (s * (L / 2 + 0.07), 0.0, z),
                   (s * (L / 2 + 0.05), 0.05, z), (s * (L / 2 - 0.01), 0.05, z)]
            loops.append(geo.tube("loop", pts, 0.012, 6))
    tag = tag_graphic(name + "_tag", "Bulla", (0.95, 0.55, 0.15))
    band = text2d.graphic(name + "_band", 512, 64, [{"rect": (0, 0, 512, 64), "color": (0.9, 0.9, 0.88)}] + [
        {"poly": [(x0, 0), (x0 + 40, 0), (x0 + 72, 64), (x0 + 32, 64)], "color": (0.75, 0.05, 0.03)}
        for x0 in range(-64, 560, 80)])
    m_con = mats.smart(name + "_concrete", (0.68, 0.66, 0.62), 0.9, 0.0, tex="concrete_floor_worn_001", tex_mode="tint",
                       tex_scale=1.0, bump_tex=0.5, var=0.1, layers=[
                           mats.decal(band, mats.vec_plane("X", "Z", -1.0, 1.0, 0.66, 0.74), opacity=0.9, rough=0.5,
                                      wear=0.45, wear_scale=20, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -0.05, -0.1)),
                           mats.decal(tag, mats.vec_plane("-X", "Z", -0.85, 0.3, 0.12, 0.55), opacity=0.9, rough=0.5,
                                      wear=0.3, wear_scale=30, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], 0.05, 0.1)),
                           mats.edge_wear(color=(0.70, 0.68, 0.64), rough=0.95, metal=0.0, amount=0.7, radius=0.02,
                                          dh=-0.6),
                           mats.chips(color=(0.48, 0.46, 0.43), amount=0.3, rough=0.95, metal=0.0, scale=5, dh=-0.8),
                           mats.mask_layer(lambda nb, st: nb.mul(nb.mr(nb.noise(scale=1.2, detail=4)[0], 0.6, 0.75),
                                                                 nb.inv(nb.height(0.0, 0.5))), (0.45, 0.42, 0.38), 0.95),
                           mats.streaks(color=(0.36, 0.33, 0.29), amount=0.45, top=0.81, top_fade=0.5),
                           mats.dirt(amount=0.5, dist=0.1), mats.grime(height=0.25, amount=0.6),
                           mats.dust(amount=0.5)])
    m_steel = mats.painted_metal(name + "_steel", (0.3, 0.3, 0.3), rust_amt=0.7, wear=0.8)
    core.set_material(body, m_con)
    for o in loops:
        core.set_material(o, m_steel)
    body["texel_weight"] = 1.0
    col = export.col_hull([body], max_faces=30)
    root = kit.standard(name, [body] + loops, 1024, "concrete", "combat", col=col, lod1_ratio=0.4,
                        bake_kw=dict(ao_dist=0.3))
    return {"root": root, "collider": "mesh",
            "notes": "Precast concrete New-Jersey barrier 2.0 x 0.81 x 0.61 m with forklift slots, steel end loops, "
                     "painted chevron band and a tag. Long axis = X."}


# =========================================================================== pallet
def _pallet_parts(m_wood, z0=0.0, seed=0):
    rng = random.Random(seed)
    parts = []
    L, W = 1.2, 0.8
    # bottom deck (3 boards along X)
    for y in (-W / 2 + 0.0725, 0.0, W / 2 - 0.0725):
        parts.append(geo.box("bottom", (L, 0.145 if y else 0.145, 0.022), (0, y, z0), m_wood, bevel=0.004, seg=1,
                             origin="bottom"))
    # 9 blocks
    for x in (-L / 2 + 0.0725, 0.0, L / 2 - 0.0725):
        for y in (-W / 2 + 0.05, 0.0, W / 2 - 0.05):
            b = geo.box("block", (0.145, 0.10 if y else 0.145, 0.078), (x, y, z0 + 0.022), m_wood, bevel=0.005, seg=1,
                        origin="bottom")
            b["uv_share"] = "block"
            parts.append(b)
    # stringer boards across Y
    for x in (-L / 2 + 0.0725, 0.0, L / 2 - 0.0725):
        parts.append(geo.box("stringer", (0.145, W, 0.022), (x, 0, z0 + 0.10), m_wood, bevel=0.004, seg=1,
                             origin="bottom"))
    # top deck (5 boards along X)
    for k, (y, w) in enumerate(((-W / 2 + 0.0725, 0.145), (-0.19, 0.1), (0.0, 0.145), (0.19, 0.1), (W / 2 - 0.0725, 0.145))):
        b = geo.box("top", (L, w, 0.022), (0, y, z0 + 0.122), m_wood, bevel=0.004, seg=1, origin="bottom")
        b.data.transform(Matrix.Translation((rng.uniform(-0.01, 0.01), 0, 0)))
        parts.append(b)
    return parts


@kit.prop("pallet_wood_01", surface="wood", category="combat",
          render=dict(floor="asphalt", views=[dict(az=210, elev=28, margin=1.15)]))
def pallet_wood_01():
    name = "pallet_wood_01"
    stamp = text2d.graphic(name + "_stamp", 256, 128, [
        {"rect": (8, 8, 248, 15), "color": (0.1, 0.08, 0.06)}, {"rect": (8, 113, 248, 120), "color": (0.1, 0.08, 0.06)},
        {"rect": (8, 8, 15, 120), "color": (0.1, 0.08, 0.06)}, {"rect": (241, 8, 248, 120), "color": (0.1, 0.08, 0.06)},
        {"rect": (60, 84, 196, 104), "color": (0.1, 0.08, 0.06)},
        {"text": "HT  ES-4721", "font": "dejavu_cond_bold", "size": 44, "x": 128, "y": 44, "color": (0.1, 0.08, 0.06)}])
    m_wood = mats.smart(name + "_wood", (0.56, 0.45, 0.31), 0.88, 0.0, tex="rough_wood", tex_mode="color",
                        tex_scale=1.0, tex_coords="duv", bump_tex=0.6, var=0.18, var_scale=2.0, layers=[
                            mats.decal(stamp, mats.vec_plane("X", "Z", -0.66, -0.53, 0.025, 0.09), opacity=0.8,
                                       multiply=True, wear=0.3,
                                       mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -0.39, -0.41)),
                            mats.fade(amount=0.5, lighten=0.15, desat=0.5, z0=0.0, z1=0.15),
                            mats.edge_wear(color=(0.66, 0.56, 0.42), rough=0.9, metal=0.0, amount=0.4, radius=0.004),
                            mats.dirt(amount=0.8, dist=0.04), mats.grime(height=0.06, amount=0.8),
                            mats.dust(amount=0.4)])
    parts = _pallet_parts(m_wood)
    col = export.col_boxes([((0, 0, 0.072), (1.2, 0.8, 0.144))])
    root = kit.standard(name, parts, 1024, "wood", "combat", col=col, lod1_ratio=0.5, bake_kw=dict(ao_dist=0.15))
    return {"root": root, "collider": "box", "notes": "Standard 1200 x 800 x 144 mm wooden pallet (generic HT stamp)."}


# =========================================================================== fruit crates
def _crate_parts(m_wood, L=0.50, W=0.31, H=0.27):
    parts = []
    post = 0.022
    for sx in (-1, 1):
        for sy in (-1, 1):
            b = geo.box("post", (post, post, H), (sx * (L / 2 - post / 2), sy * (W / 2 - post / 2), 0), m_wood,
                        bevel=0.002, seg=1, origin="bottom")
            b["uv_share"] = "post"
            parts.append(b)
    # end boards (solid) on +-X
    for sx in (-1, 1):
        parts.append(geo.box("endb", (0.012, W, H * 0.92), (sx * (L / 2 - 0.006), 0, H * 0.04), m_wood, bevel=0.002,
                             seg=1, origin="bottom"))
    # side slats on +-Y: 3 slats with gaps
    for sy in (-1, 1):
        for k, z in enumerate((0.01, 0.105, 0.20)):
            s = geo.box("slat", (L - 0.002, 0.006, 0.06), (0, sy * (W / 2 + 0.003), z), m_wood, bevel=0.0015, seg=1,
                        origin="bottom")
            s["uv_share"] = "slat%d" % k
            parts.append(s)
    for k in range(4):
        y = -W / 2 + 0.04 + k * (W - 0.08) / 3
        b = geo.box("bottomslat", (L - 0.01, 0.06, 0.006), (0, y, 0.0), m_wood, bevel=0.0015, seg=1, origin="bottom")
        b["uv_share"] = "bslat"
        parts.append(b)
    return parts


def crate_label(name):
    return text2d.graphic(name + "_label", 512, 256, [
        {"rect": (0, 0, 512, 256), "color": (0.93, 0.88, 0.72), "radius": 10},
        {"circle": (90, 128, 62), "color": (0.95, 0.45, 0.04)},
        {"poly": [(90, 190), (120, 215), (140, 205), (100, 186)], "color": (0.15, 0.45, 0.12)},
        {"text": "NARANJAS", "font": "dejavu_cond_bold", "size": 70, "x": 330, "y": 135, "color": (0.70, 0.18, 0.05)},
        {"text": "LAS FLORES · CAT. I", "font": "dejavu_cond_bold", "size": 34, "x": 330, "y": 70, "color": INK}])


def _crate_build(name, with_fruit, seed):
    rng = random.Random(seed)
    label = crate_label(name)
    m_wood = mats.smart(name + "_wood", (0.80, 0.68, 0.50), 0.85, 0.0, tex="plywood", tex_mode="tint", tex_scale=1.2,
                        tex_coords="duv", bump_tex=0.3, var=0.15, var_scale=4.0, layers=[
                            mats.decal(label, mats.vec_plane("Y", "Z", -0.13, 0.13, 0.08, 0.21), opacity=0.92,
                                       wear=0.25, wear_scale=40, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], 0.24, 0.245)),
                            mats.decal(label, mats.vec_plane("-Y", "Z", -0.13, 0.13, 0.08, 0.21), opacity=0.92,
                                       wear=0.25, wear_scale=40,
                                       mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], -0.24, -0.245)),
                            mats.edge_wear(color=(0.82, 0.72, 0.55), rough=0.9, metal=0.0, amount=0.3, radius=0.003),
                            mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=10.0, detail=6)[0], 0.58, 0.68),
                                            (0.45, 0.38, 0.28), 0.9, 0.0),
                            mats.dirt(amount=0.7, dist=0.03), mats.grime(height=0.08, amount=0.6),
                            mats.dust(amount=0.3)])
    parts = _crate_parts(m_wood)
    if with_fruit:
        m_or = mats.smart(name + "_orange", (0.82, 0.30, 0.012), 0.4, 0.0, var=0.2, var_scale=12.0, bump_dist=0.0015,
                          layers=[mats.custom(lambda nb, st: setattr(st, "h", nb.add(st.h, nb.mul(
                              nb.mr(nb.voronoi(scale=140.0)[0], 0.0, 0.3), 0.35))))])
        for i in range(5):
            for j in range(3):
                for lay in range(2):
                    r = rng.uniform(0.036, 0.042)
                    x = -0.2 + i * 0.1 + rng.uniform(-0.01, 0.01) + (0.04 if lay else 0.0)
                    y = -0.09 + j * 0.09 + rng.uniform(-0.01, 0.01) + (0.04 if lay else 0.0)
                    if lay and (i == 4 or j == 2):
                        continue
                    o = geo.sphere("orange", r, 8, 6, loc=(x, y, 0.19 + lay * 0.065 + rng.uniform(0, 0.01)), mat=m_or,
                                   squash=0.94)
                    o["uv_share"] = "orange"
                    o["texel_weight"] = 0.6
                    parts.append(o)
    col = export.col_boxes([((0, 0, 0.135), (0.5, 0.32, 0.27))])
    root = kit.standard(name, parts, 512, "wood", "combat", col=col, lod1_ratio=0.4, bake_kw=dict(ao_dist=0.1))
    return root


@kit.prop("crate_fruit_01", surface="wood", category="combat",
          render=dict(floor="cobble", views=[dict(az=210, elev=34, margin=1.3)]))
def crate_fruit_01():
    return {"root": _crate_build("crate_fruit_01", True, 3), "collider": "box",
            "notes": "Wooden fruit crate (0.5 x 0.3 x 0.27 m) full of oranges, printed end label. Stackable."}


@kit.prop("crate_fruit_02", surface="wood", category="combat",
          render=dict(floor="cobble", views=[dict(az=210, elev=34, margin=1.3)]))
def crate_fruit_02():
    return {"root": _crate_build("crate_fruit_02", False, 4), "collider": "box",
            "notes": "Empty wooden fruit crate (0.5 x 0.3 x 0.27 m). Stackable."}


# =========================================================================== construction fence panel
@kit.prop("fence_panel_01", surface="metal", category="combat",
          render=dict(floor="asphalt", views=[dict(az=205, elev=10, margin=1.05)]))
def fence_panel_01():
    name = "fence_panel_01"
    L, H, z0 = 3.45, 2.0, 0.12
    parts = []
    frame = [(-L / 2, 0, z0), (L / 2, 0, z0), (L / 2, 0, z0 + H), (-L / 2, 0, z0 + H)]
    parts.append(geo.tube("frame", frame, 0.02, 8, closed=True))
    for s in (-1, 1):
        parts.append(geo.tube("pin", [(s * L / 2, 0, z0), (s * L / 2, 0, z0 - 0.09)], 0.016, 8))
    nx, nz = 34, 9
    for i in range(1, nx):
        x = -L / 2 + i * L / nx
        parts.append(geo.tube("wirev", [(x, 0.0, z0 + 0.01), (x, 0.0, z0 + H - 0.01)], 0.0022, 3))
    for j in range(1, nz):
        z = z0 + j * H / nz
        parts.append(geo.tube("wireh", [(-L / 2 + 0.01, 0.004, z), (L / 2 - 0.01, 0.004, z)], 0.0022, 3))
    # concrete-filled plastic feet
    feet = []
    for s in (-1, 1):
        f = geo.box("foot", (0.24, 0.70, 0.13), (s * L / 2, 0, 0), None, bevel=0.03, seg=2, origin="bottom")
        feet.append(f)
    # sign plate
    sign = text2d.graphic(name + "_sign", 512, 384, [
        {"rect": (0, 0, 512, 384), "color": (0.96, 0.80, 0.05)},
        {"rect": (12, 12, 500, 372), "color": (0.08, 0.08, 0.08)},
        {"rect": (20, 20, 492, 364), "color": (0.96, 0.80, 0.05)},
        {"text": "PROHIBIDO", "font": "dejavu_cond_bold", "size": 78, "x": 256, "y": 250, "color": INK},
        {"text": "EL PASO", "font": "dejavu_cond_bold", "size": 78, "x": 256, "y": 168, "color": INK},
        {"text": "A TODA PERSONA AJENA A LA OBRA", "font": "dejavu_cond_bold", "size": 28, "x": 256, "y": 80,
         "color": INK},
        {"text": "CONSTRUCCIONES PAQUITO S.L.", "font": "dejavu_cond_bold", "size": 24, "x": 256, "y": 40, "color": INK}])
    plate = geo.box("plate", (0.6, 0.006, 0.45), (0.6, -0.02, z0 + 1.35), None, bevel=0.002, seg=1)
    m_galv = mats.smart(name + "_galv", (0.62, 0.63, 0.62), 0.45, 1.0, tex="metal_plate", tex_mode="tint",
                        tex_scale=1.5, var=0.12, layers=[
                            mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=5.0, detail=6)[0], 0.45, 0.6),
                                            (0.48, 0.49, 0.48), 0.65, 0.9),
                            mats.rust(amount=0.3, scale=6, tex="rust_coarse_01", tex_scale=0.5, edge_boost=0.4,
                                      tint=(0.8, 0.65, 0.55)),
                            mats.dirt(amount=0.6, dist=0.03), mats.grime(height=0.5, amount=0.6, z0=0.1),
                            mats.dust(amount=0.4)])
    m_foot = mats.smart(name + "_foot", (0.55, 0.12, 0.08), 0.75, 0.0, var=0.1, layers=[
        mats.fade(amount=0.6, z0=0.0, z1=0.15), mats.scratches(color=(0.7, 0.6, 0.55), amount=0.6, metal=0.0, scale=3),
        mats.dirt(amount=0.8, dist=0.05), mats.grime(height=0.1, amount=0.8), mats.dust(amount=0.7)])
    m_sign = mats.smart(name + "_sign", (0.9, 0.9, 0.9), 0.5, 0.0, layers=[
        mats.decal(sign, mats.vec_plane("X", "Z", 0.3, 0.9, z0 + 1.125, z0 + 1.575), opacity=1.0, wear=0.15,
                   mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -0.02, -0.024)),
        mats.dirt(amount=0.5), mats.dust(amount=0.3)])
    for p in parts:
        core.set_material(p, m_galv)
    for f in feet:
        core.set_material(f, m_foot)
    core.set_material(plate, m_sign)
    for p in parts[:3] + feet + [plate]:
        p["texel_weight"] = 1.0
    col = export.col_boxes([((0, 0, z0 + H / 2), (L, 0.06, H)), ((-L / 2, 0, 0.065), (0.24, 0.7, 0.13)),
                            ((L / 2, 0, 0.065), (0.24, 0.7, 0.13))])
    root = kit.standard(name, parts + feet + [plate], 1024, "metal", "combat", col=col, lod1_ratio=0.5,
                        bake_kw=dict(ao_dist=0.2))
    return {"root": root, "collider": "box",
            "notes": "Temporary construction fence panel 3.45 x 2.12 m (welded mesh, galvanised tube) on red feet, with a "
                     "'PROHIBIDO EL PASO' sign. Mesh is see-through: level may let bullets pass (COL blocks movement)."}


# =========================================================================== cable reel
@kit.prop("cable_reel_01", surface="wood", category="combat",
          render=dict(floor="asphalt", views=[dict(az=215, elev=16, margin=1.15)]))
def cable_reel_01():
    name = "cable_reel_01"
    R, Wd, rc = 0.50, 0.62, 0.22
    parts = []
    for s in (-1, 1):
        fl = geo.cylinder("flange", R, 0.035, 36, loc=(0, 0, 0), bevel=0.006)
        fl.data.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
        fl.data.transform(Matrix.Translation((s * (Wd / 2) - (0.035 if s > 0 else 0.0) + (0.0 if s > 0 else 0.0), 0, R)))
        parts.append(fl)
        hole = geo.cylinder("hub", 0.06, 0.04, 16, loc=(0, 0, 0))
        hole.data.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
        hole.data.transform(Matrix.Translation((s * (Wd / 2 + 0.004) - (0.04 if s > 0 else 0.0) + 0.02 * s, 0, R)))
        parts.append(hole)
        for k in range(6):
            a = k * math.tau / 6
            b = geo.cylinder("bolt", 0.012, 0.012, 8)
            b.data.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
            b.data.transform(Matrix.Translation((s * (Wd / 2 + 0.006), 0.15 * math.cos(a), R + 0.15 * math.sin(a))))
            b["uv_share"] = "bolt"
            parts.append(b)
    cable = geo.cylinder("cable", R * 0.80, Wd - 0.07, 40, loc=(0, 0, 0), caps=False)
    cable.data.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
    cable.data.transform(Matrix.Translation((-(Wd - 0.07) / 2, 0, R)))
    loose = geo.tube("cableend", [(0.1, -R * 0.78, R + 0.1), (0.15, -R * 0.9, R * 0.5), (0.2, -0.75, 0.04),
                                  (0.35, -1.0, 0.02), (0.6, -1.1, 0.02)], 0.022, 10)
    stencil = text2d.graphic(name + "_st", 512, 512, [
        {"circle": (256, 256, 230), "color": (0.1, 0.1, 0.1), "ring": 12},
        {"text": "CABLES DEL SUR", "font": "dejavu_cond_bold", "size": 56, "x": 256, "y": 330, "color": (0.1, 0.1, 0.1)},
        {"text": "RZ1-K 0,6/1 kV", "font": "dejavu_cond_bold", "size": 44, "x": 256, "y": 150, "color": (0.1, 0.1, 0.1)}])
    m_wood = mats.smart(name + "_wood", (0.66, 0.54, 0.38), 0.85, 0.0, tex="plywood", tex_mode="tint", tex_scale=0.8,
                        bump_tex=0.4, var=0.15, layers=[
                            mats.decal(stencil, mats.vec_plane("Y", "Z", -0.36, 0.36, R - 0.36, R + 0.36), opacity=0.8,
                                       multiply=True, wear=0.4, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], 0.3, 0.32)),
                            mats.fade(amount=0.5, lighten=0.2, desat=0.5, z0=0.0, z1=1.0),
                            mats.edge_wear(color=(0.75, 0.64, 0.48), rough=0.9, metal=0.0, amount=0.5, radius=0.008),
                            mats.dirt(amount=0.7, dist=0.06), mats.grime(height=0.3, amount=0.8),
                            mats.dust(amount=0.5)])

    def windings(nb, st):
        _, y, z = nb.sep(nb.P())
        x, _, _ = nb.sep(nb.P())
        st.h = nb.add(st.h, nb.mul(nb.math("ABSOLUTE", nb.math("SINE", nb.mul(x, 140.0))), 0.6))
    m_cable = mats.smart(name + "_cable", (0.03, 0.03, 0.032), 0.55, 0.0, bump_dist=0.006, layers=[
        mats.custom(windings), mats.dust(amount=0.6), mats.dirt(amount=0.4)])
    m_steel = mats.painted_metal(name + "_steel", (0.35, 0.35, 0.35), rust_amt=0.6)
    for p in parts:
        core.set_material(p, m_wood if p.name.startswith("flange") else m_steel)
    core.set_material(cable, m_cable)
    core.set_material(loose, m_cable)
    parts += [cable, loose]
    for p in parts:
        if p.name.startswith(("flange", "cable")):
            p["texel_weight"] = 1.0
    src = geo.cylinder("colsrc", R, Wd, 16)
    src.data.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
    src.data.transform(Matrix.Translation((-Wd / 2, 0, R)))
    col = export.col_hull(src, max_faces=40)
    core.delete(src)
    root = kit.standard(name, parts, 1024, "wood", "combat", col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "mesh",
            "notes": "Wooden cable drum (dia 1.0 x 0.62 m) standing on edge, black cable with a loose end. Cover."}


# =========================================================================== tyres
def _tire(seed, R=0.30, Rr=0.19, w=0.19):
    prof = [(Rr, -w * 0.40), (Rr + 0.02, -w * 0.48), (R - 0.03, -w * 0.50), (R - 0.008, -w * 0.42), (R, -w * 0.25),
            (R, w * 0.25), (R - 0.008, w * 0.42), (R - 0.03, w * 0.50), (Rr + 0.02, w * 0.48), (Rr, w * 0.40)]
    t = geo.lathe("tyre", prof, segs=32, smooth_angle=50)
    off = Vector((seed, seed * 0.3, 0))
    for v in t.data.vertices:
        v.co += mnoise.noise_vector(v.co * 3.0 + off) * 0.006
    t["uv_share"] = "tyre"
    return t


@kit.prop("tire_stack_01", surface="fabric", category="combat",
          render=dict(floor="asphalt", views=[dict(az=215, elev=18, margin=1.2)]))
def tire_stack_01():
    name = "tire_stack_01"
    rng = random.Random(2)
    parts = []
    z = 0.095
    for k in range(4):
        t = _tire(k)
        t.data.transform(Matrix.Rotation(rng.uniform(-0.04, 0.04), 4, "X"))
        t.data.transform(Matrix.Translation((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), z)))
        parts.append(t)
        z += 0.185
    lean = _tire(9)
    lean.data.transform(Matrix.Rotation(math.radians(78), 4, "X"))
    lean.data.transform(Matrix.Translation((0.05, -0.42, 0.29)))
    parts.append(lean)

    def tread(nb, st):
        x, y, z = nb.sep(nb.P())
        r = nb.math("SQRT", nb.add(nb.mul(x, x), nb.mul(y, y)))
        a = nb.math("ARCTAN2", y, x)
        outer = nb.mr(r, 0.285, 0.295)
        g = nb.mr(nb.math("ABSOLUTE", nb.math("SINE", nb.add(nb.mul(a, 40.0), nb.mul(z, 25.0)))), 0.25, 0.1)
        st.h = nb.add(st.h, nb.mul(nb.mul(outer, g), -0.8))
    m = mats.smart(name + "_rubber", (0.035, 0.035, 0.037), 0.82, 0.0, var=0.12, bump_dist=0.004, layers=[
        mats.custom(tread), mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=4.0)[0], 0.55, 0.7),
                                            (0.09, 0.085, 0.08), 0.95, 0.0),
        mats.dirt(amount=0.7, dist=0.05, color=(0.12, 0.1, 0.08)), mats.dust(amount=0.7, color=(0.45, 0.42, 0.37))])
    for p in parts:
        core.set_material(p, m)
        p["texel_weight"] = 1.0
    src = geo.cylinder("colsrc", 0.31, 0.75, 12)
    col = export.col_hull(src, max_faces=30)
    core.delete(src)
    root = kit.standard(name, parts, 512, "fabric", "combat", col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.2))
    return {"root": root, "collider": "mesh",
            "notes": "Stack of 4 worn car tyres + one leaning (dia 0.6 m, 0.75 m high). Low cover."}


# =========================================================================== cardboard boxes
def _box_mat(name, seed):
    rng = random.Random(seed)
    words = rng.choice([("FRÁGIL", "ESTE LADO ARRIBA"), ("MUDANZAS ROJAS", "COCINA"), ("ELECTRO SUR", "CONSERVAR SECO")])
    print_img = text2d.graphic(name + "_print", 512, 256, [
        {"text": words[0], "font": "dejavu_cond_bold", "size": 82, "x": 256, "y": 130, "color": (0.18, 0.12, 0.08)},
        {"text": words[1], "font": "dejavu_cond_bold", "size": 40, "x": 256, "y": 60, "color": (0.18, 0.12, 0.08)},
        {"poly": [(30, 40), (60, 90), (45, 90), (45, 120), (15, 120), (15, 90), (0, 90)], "color": (0.18, 0.12, 0.08)}])
    return mats.smart(name, (0.56, 0.42, 0.27), 0.9, 0.0, var=0.08, var_scale=3.0, micro=0.0005, micro_scale=150, layers=[
        mats.decal(print_img, mats.vec_plane("X", "Z", -0.2, 0.2, 0.08, 0.28), opacity=0.85, multiply=True, wear=0.2,
                   mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -0.0, -0.05)),
        mats.mask_layer(lambda nb, st: nb.mul(nb.up(0.7, 0.95), nb.mr(nb.math("ABSOLUTE", nb.sep(nb.P())[0]), 0.035, 0.03)),
                        (0.62, 0.52, 0.36), 0.35, 0.0, 0.1),          # packing tape
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=6.0, detail=5)[0], 0.6, 0.7), (0.38, 0.28, 0.17), 0.95),
        mats.edge_wear(color=(0.66, 0.55, 0.40), rough=0.95, metal=0.0, amount=0.5, radius=0.006),
        mats.dirt(amount=0.6, dist=0.04), mats.grime(height=0.08, amount=0.7), mats.dust(amount=0.4)])


def _box(name, size, loc, mat, seed, rotz=0.0):
    sx, sy, sz = size
    b = geo.box(name, size, (0, 0, 0), mat, bevel=0.008, seg=2, origin="bottom")
    bm = bmesh.new()
    bm.from_mesh(b.data)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.15], cuts=2, use_grid_fill=True)
    bm.to_mesh(b.data)
    bm.free()
    off = Vector((seed * 2.3, seed, 0))
    for v in b.data.vertices:
        if v.co.z > sz * 0.9:
            v.co.z -= 0.012 * max(0.0, 1 - (abs(v.co.x) / (sx / 2)) ** 2) * max(0.0, 1 - (abs(v.co.y) / (sy / 2)) ** 2)
        v.co += mnoise.noise_vector(v.co * 5.0 + off) * 0.004
    b.data.transform(Matrix.Translation(loc) @ Matrix.Rotation(rotz, 4, "Z"))
    return b


@kit.prop("cardboard_boxes_01", surface="wood", category="combat",
          render=dict(floor="cobble", views=[dict(az=210, elev=20, margin=1.2)]))
def cardboard_boxes_01():
    name = "cardboard_boxes_01"
    m1, m2 = _box_mat(name + "_a", 1), _box_mat(name + "_b", 2)
    parts = [_box("box", (0.60, 0.40, 0.40), (0.0, 0.0, 0.0), m1, 1),
             _box("box", (0.50, 0.40, 0.36), (0.62, 0.05, 0.0), m2, 2, 0.12),
             _box("box", (0.42, 0.32, 0.30), (0.05, 0.02, 0.40), m2, 3, -0.2),
             _box("box", (0.36, 0.30, 0.26), (0.55, -0.45, 0.0), m1, 4, 0.6)]
    for p in parts:
        p["texel_weight"] = 1.0
    col = export.col_hull(parts, max_faces=40)
    root = kit.standard(name, parts, 1024, "wood", "combat", col=col, lod1_ratio=0.4, bake_kw=dict(ao_dist=0.2))
    return {"root": root, "collider": "mesh",
            "notes": "Pile of 4 taped cardboard boxes (~1.1 x 0.7 x 0.95 m). Soft cover: does not stop bullets."}


# =========================================================================== cement sacks on a pallet
@kit.prop("cement_sacks_01", surface="fabric", category="combat",
          render=dict(floor="asphalt", views=[dict(az=210, elev=22, margin=1.15)]))
def cement_sacks_01():
    name = "cement_sacks_01"
    rng = random.Random(8)
    m_wood = wood_mat(name + "_wood", (0.55, 0.45, 0.32))
    parts = _pallet_parts(m_wood, seed=1)
    printed = text2d.graphic(name + "_print", 1024, 512, [
        {"rect": (0, 360, 1024, 440), "color": (0.12, 0.30, 0.55)},
        {"text": "CEMENTOS LA PEÑA", "font": "dejavu_cond_bold", "size": 64, "x": 512, "y": 375,
         "color": (0.95, 0.95, 0.92)},
        {"text": "CEMENTO GRIS", "font": "dejavu_cond_bold", "size": 120, "x": 512, "y": 210, "color": (0.12, 0.30, 0.55)},
        {"text": "CEM II/B-L 32,5 N   ·   25 kg", "font": "dejavu_cond_bold", "size": 54, "x": 512, "y": 120,
         "color": INK}])
    # layout first (the top layer gets per-sack printed decals)
    layout = []
    z = 0.144
    for layer in range(4):
        rot = layer % 2
        if rot == 0:
            cells = [(-0.3, -0.2), (-0.3, 0.2), (0.3, -0.2), (0.3, 0.2)]
            size = (0.58, 0.39, 0.12)
        else:
            cells = [(-0.4, 0.0), (0.0, 0.0), (0.4, 0.0)]
            size = (0.39, 0.58, 0.12)
        for k, (x, y) in enumerate(cells):
            layout.append((layer, k, rot, size, x + rng.uniform(-0.02, 0.02), y + rng.uniform(-0.02, 0.02), z + 0.06))
        z += 0.115
    ztop = z
    top_layer = 3
    layers = []
    for (layer, k, rot, size, x, y, zc) in layout:
        if layer != top_layer:
            continue
        a = rng.uniform(-0.05, 0.05)
        layers.append(mats.decal(printed, mats.vec_plane("Y", "-X", y - 0.25, y + 0.25, -x - 0.125, -x + 0.125),
                                 opacity=0.95, rough=0.85, wear=0.25, wear_scale=30,
                                 mask_fn=lambda nb: nb.mul(nb.up(0.6, 0.9), nb.mr(nb.sep(nb.P())[2], ztop - 0.06,
                                                                                    ztop - 0.04))))
    m_sack = mats.smart(name + "_sack", (0.72, 0.68, 0.58), 0.9, 0.0, var=0.06, micro=0.0008, micro_scale=60,
                        layers=layers + [
                            mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=5.0, detail=6)[0], 0.55, 0.68),
                                            (0.60, 0.59, 0.56), 0.95),
                            mats.dirt(amount=0.5, dist=0.04),
                            mats.dust(amount=0.45, color=(0.68, 0.67, 0.64), lo=0.35)])
    for (layer, k, rot, size, x, y, zc) in layout:
        s = geo.box("sack", size, (0, 0, 0), m_sack, bevel=0.04, seg=3)
        geo.displace_noise(s, 0.008, 6.0, seed=layer * 10 + k)
        s.data.transform(Matrix.Translation((x, y, zc)))
        if layer != top_layer:
            s["uv_share"] = "sack%d" % rot
        s["texel_weight"] = 1.0
        parts.append(s)
    col = export.col_boxes([((0, 0, ztop / 2), (1.2, 0.8, ztop))])
    root = kit.standard(name, parts, 1024, "fabric", "combat", col=col, lod1_ratio=0.4, bake_kw=dict(ao_dist=0.2))
    return {"root": root, "collider": "box",
            "notes": "Pallet with 4 layers of 25 kg cement sacks (fictional 'CEMENTOS LA PEÑA'), 1.2 x 0.8 x 0.6 m. Cover."}
