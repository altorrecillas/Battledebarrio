"""Small street / building dressing: bollard, planters, geranium pot, AC unit, TV antenna, satellite dish,
rooftop water tank, solar water heater, butane bottle."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils import noise as mnoise

from lib import bake, core, export, geo, kit, mats, text2d
from props import trees

GALV = (0.62, 0.63, 0.62)


def galv_mat(name, rust=0.35):
    return mats.smart(name, GALV, 0.5, 1.0, tex="metal_plate", tex_mode="tint", tex_scale=1.5, var=0.1, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=6.0, detail=6)[0], 0.45, 0.65), (0.45, 0.46, 0.45), 0.7, 0.8),
        mats.rust(amount=rust, scale=5, tex="rust_coarse_01", tex_scale=0.5, edge_boost=0.6, tint=(0.8, 0.65, 0.55)),
        mats.streaks(color=(0.3, 0.16, 0.08), amount=0.4), mats.dirt(amount=0.6, dist=0.05), mats.dust(amount=0.4)])


# =========================================================================== bollard
@kit.prop("bollard_iron_01", surface="metal", category="street",
          render=dict(floor="cobble", views=[dict(az=215, elev=14, margin=1.25)]))
def bollard_iron_01():
    name = "bollard_iron_01"
    prof = [(0.0, 0.0), (0.105, 0.0), (0.105, 0.03), (0.092, 0.045), (0.092, 0.075), (0.08, 0.09), (0.076, 0.12),
            (0.068, 0.70), (0.078, 0.715), (0.078, 0.745), (0.07, 0.76), (0.066, 0.80), (0.075, 0.83), (0.08, 0.87),
            (0.07, 0.91), (0.045, 0.94), (0.0, 0.955)]
    body = geo.lathe("body", prof, segs=32, smooth_angle=38)
    # dents from car bumpers
    for v in body.data.vertices:
        if 0.2 < v.co.z < 0.6:
            n = mnoise.noise(v.co * 9.0 + Vector((3.1, 1.2, 0.7)))
            if n > 0.25:
                r = math.hypot(v.co.x, v.co.y)
                k = 1 - (n - 0.25) * 0.06
                v.co.x *= k
                v.co.y *= k
    band = geo.lathe("band", [(0.0681, 0.70), (0.0785, 0.712), (0.0785, 0.748), (0.0701, 0.76)], segs=32)
    m_iron = mats.painted_metal(name + "_iron", (0.02, 0.02, 0.022), rough=0.4, wear=0.6, rust_amt=0.35,
                                metal_under=(0.3, 0.29, 0.28), extra=[
                                    mats.scratches(color=(0.55, 0.53, 0.5), amount=0.6, scale=3.0, stretch=(1, 1, 18))])
    m_band = mats.smart(name + "_band", (0.62, 0.46, 0.18), 0.35, 1.0, var=0.1,
                        layers=[mats.edge_wear(color=(0.8, 0.62, 0.3), amount=0.5), mats.dirt(amount=0.6, dist=0.03),
                                mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=30, detail=6)[0], 0.5, 0.62),
                                                (0.18, 0.28, 0.2), 0.8, 0.0)])
    core.set_material(body, m_iron)
    core.set_material(band, m_band)
    src = geo.cylinder("colsrc", 0.09, 0.95, 10)
    col = export.col_hull(src, max_faces=24)
    core.delete(src)
    root = kit.standard(name, [body, band], 512, "metal", "street", col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.2))
    return {"root": root, "collider": "mesh",
            "notes": "Cast-iron bollard 0.95 m (dia 0.21 m base) with a brass band, dents and chipped black paint."}


# =========================================================================== concrete planter + shrub
def _shrub(name, cx, cy, z0, rx, rz, n, seed, size=(0.26, 0.38)):
    atlas = trees.citrus_atlas()
    m_leaf = bake.export_material(name + "_leaves", atlas, alpha_mode="MASK", double_sided=True)
    cfg = dict(crown_c=(cx, cy, z0 + rz * 0.85), crown_r=(rx, rx, rz), crown_floor=z0 + 0.02, lumps=0.18, card=size,
               cells=[0, 2, 2, 0])
    return trees._crown_cards(random.Random(seed), cfg, name + "_cards", m_leaf, n, int(n * 0.25)), m_leaf, cfg


@kit.prop("planter_concrete_01", surface="concrete", category="street",
          render=dict(floor="cobble", views=[dict(az=215, elev=16, margin=1.12)]))
def planter_concrete_01():
    name = "planter_concrete_01"
    S, H = 1.0, 0.55
    q = math.sqrt(2) / 2
    outer = geo.lathe("shell", [(0.0, 0.0), (0.44 / q, 0.0), (0.46 / q, 0.015), (0.48 / q, 0.04), (0.5 / q, H - 0.05),
                                (0.5 / q, H - 0.01), (0.49 / q, H), (0.42 / q, H), (0.415 / q, H - 0.02), (0.41 / q, H - 0.06)],
                      segs=4, start=math.pi / 4, smooth_angle=20)
    # bevel the vertical corners a little by squaring the lathe -> real chamfer via bevel modifier
    core.bevel(outer, 0.02, 2, angle=60)
    soil = geo.plane("soil", 0.82, 0.82, (0, 0, H - 0.07), None, nx=6, ny=6)
    for v in soil.data.vertices:
        v.co.z += 0.02 * mnoise.noise(v.co * 5.0)
    m_con = mats.smart(name + "_concrete", (0.62, 0.60, 0.56), 0.88, 0.0, tex="dirty_concrete", tex_mode="color",
                       tex_scale=1.0, bump_tex=0.5, layers=[
                           mats.mask_layer(lambda nb, st: nb.mr(nb.voronoi(scale=90.0)[0], 0.12, 0.06),
                                           (0.40, 0.37, 0.33), 0.9, 0.0, 0.4),
                           mats.edge_wear(color=(0.72, 0.70, 0.66), rough=0.9, metal=0.0, amount=0.5, radius=0.01),
                           mats.streaks(color=(0.26, 0.24, 0.2), amount=0.6, top=H, top_fade=0.5),
                           mats.dirt(amount=0.7, dist=0.08), mats.grime(height=0.2, amount=0.8),
                           mats.dust(amount=0.4)])
    m_soil = trees._soil_mat()
    core.set_material(outer, m_con)
    core.set_material(soil, m_soil)
    outer["texel_weight"] = 1.0
    cards, m_leaf, cfg = _shrub(name, 0.0, 0.0, H - 0.08, 0.46, 0.42, 70, 5)
    # a few woody stems
    m_bark = trees._bark_mat(None)
    stems = []
    rng = random.Random(9)
    for k in range(5):
        a = k * math.tau / 5 + rng.uniform(-0.3, 0.3)
        stems.append(geo.tube("stem", [(0, 0, H - 0.08), (0.12 * math.cos(a), 0.12 * math.sin(a), H + 0.22),
                                       (0.22 * math.cos(a), 0.22 * math.sin(a), H + 0.42)], 0.012, 6, mat=m_bark))
    col = export.col_boxes([((0, 0, H / 2), (1.0, 1.0, H))])
    root = kit.standard(name, [outer, soil] + stems, 1024, "concrete", "street", col=col, lod1_ratio=0.4,
                        extra_parts=[cards], bake_kw=dict(ao_dist=0.3))
    return {"root": root, "collider": "box",
            "notes": "Precast concrete planter 1.0 x 1.0 x 0.55 m with an evergreen shrub (alpha cards, ~1.3 m total). "
                     "COL = planter box only (blocks bullets/movement)."}


# geranium pot (pot_geraniums_01): moved to props/plants.py (vegetation pass, scanned-leaf cards)


@kit.prop("ac_unit_01", surface="metal", category="building",
          render=dict(floor="cobble", kind="wall", lift=1.4, views=[dict(az=215, elev=10, margin=1.25)]))
def ac_unit_01():
    name = "ac_unit_01"
    W, D, H = 0.80, 0.29, 0.56
    yc, zc = -(D / 2 + 0.09), 0.14 + H / 2
    case = geo.box("case", (W, D, H), (0, yc, zc), None, bevel=0.014, seg=3)
    cx, cz, R = -0.09, zc, 0.215
    recess = geo.cylinder("recess", R, 0.03, 40, loc=(0, 0, -0.03), caps=True)
    recess.data.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
    recess.data.transform(Matrix.Translation((cx, yc - D / 2 + 0.03, cz)))
    parts = [case]
    grille = []
    for r in (0.05, 0.09, 0.13, 0.17, 0.205):
        pts = [(cx + r * math.cos(a), yc - D / 2 - 0.006, cz + r * math.sin(a)) for a in [i * math.tau / 36 for i in range(36)]]
        grille.append(geo.tube("gring", pts, 0.0035, 4, closed=True))
    for k in range(6):
        a = k * math.pi / 3 + 0.3
        grille.append(geo.tube("gspoke", [(cx + 0.02 * math.cos(a), yc - D / 2 - 0.006, cz + 0.02 * math.sin(a)),
                                          (cx + 0.212 * math.cos(a), yc - D / 2 - 0.006, cz + 0.212 * math.sin(a))],
                               0.0035, 4))
    hub = geo.cylinder("hub", 0.035, 0.02, 16, loc=(0, 0, 0))
    hub.data.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
    hub.data.transform(Matrix.Translation((cx, yc - D / 2 + 0.005, cz)))
    blades = []
    for k in range(3):
        b = geo.extrude("blade", [(0.03, -0.03), (0.19, -0.07), (0.20, 0.03), (0.04, 0.03)], 0.004, plane="XZ")
        b.data.transform(Matrix.Rotation(k * math.tau / 3, 4, "Y"))
        b.data.transform(Matrix.Translation((cx, yc - D / 2 + 0.02, cz)))
        blades.append(b)
    # brackets
    brk = []
    for s in (-1, 1):
        x = s * 0.30
        poly = [(0.0, 0.0), (0.0, 0.48), (-0.035, 0.48), (-0.035, 0.035), (-0.42, 0.035), (-0.42, 0.0)]
        b = geo.extrude("bracket", [(y, z) for (y, z) in poly], 0.035, plane="YZ", bevel=0.003, seg=1)
        b.data.transform(Matrix.Translation((x - 0.0175, 0.0, 0.10)))
        brace = geo.tube("brace", [(x, -0.02, 0.45), (x, -0.36, 0.14)], 0.009, 4,
                         profile=None)
        brk += [b, brace]
    # pipes into the wall (copper with black insulation) + drain hose
    pipe1 = geo.tube("pipe", [(W / 2 - 0.02, yc + 0.05, zc - 0.12), (W / 2 + 0.06, yc + 0.05, zc - 0.12),
                              (W / 2 + 0.08, -0.04, zc - 0.10), (W / 2 + 0.08, 0.0, zc - 0.10)], 0.014, 8)
    pipe2 = geo.tube("pipe", [(W / 2 - 0.02, yc + 0.0, zc - 0.17), (W / 2 + 0.03, yc + 0.0, zc - 0.17),
                              (W / 2 + 0.05, -0.04, zc - 0.15), (W / 2 + 0.05, 0.0, zc - 0.15)], 0.01, 8)
    drain = geo.tube("drain", [(0.3, yc, 0.14), (0.31, yc, 0.08), (0.30, yc + 0.02, 0.0)], 0.008, 6)
    label = text2d.graphic(name + "_label", 512, 128, [
        {"rect": (0, 0, 512, 128), "color": (0.85, 0.85, 0.83), "radius": 10},
        {"text": "FRESKAIR", "font": "sans_bold_italic", "size": 80, "x": 256, "y": 30, "color": (0.1, 0.25, 0.55)}])
    m_case = mats.smart(name + "_case", (0.80, 0.80, 0.78), 0.42, 0.0, var=0.04, var_scale=4.0, micro=0.0003,
                        micro_scale=200.0, layers=[
                            mats.decal(label, mats.vec_plane("X", "Z", 0.20, 0.36, 0.18, 0.22), opacity=0.95,
                                       mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], yc - D / 2 + 0.02, yc - D / 2 + 0.01)),
                            mats.mask_layer(lambda nb, st: nb.mul(nb.mr(nb.sep(nb.P())[0], W / 2 - 0.02, W / 2 - 0.01),
                                                                  nb.mr(nb.math("ABSOLUTE", nb.math("SINE", nb.mul(nb.sep(nb.P())[2], 160.0))), 0.3, 0.0)),
                                            (0.15, 0.15, 0.14), 0.7, 0.0, -0.5),
                            mats.fade(amount=0.4, z0=0.4, z1=0.8),
                            mats.chips(color=(0.45, 0.43, 0.4), amount=0.15, metal=0.6),
                            mats.rust(amount=0.25, scale=6, bottom=0.25, tex="rust_coarse_01", tint=(0.8, 0.65, 0.55)),
                            mats.streaks(color=(0.32, 0.2, 0.12), amount=0.6, top=0.7, top_fade=0.5),
                            mats.dirt(amount=0.7, dist=0.06), mats.grime(height=0.3, amount=0.6, z0=0.14),
                            mats.dust(amount=0.7, color=(0.45, 0.42, 0.36))])
    m_dark = mats.smart(name + "_dark", (0.03, 0.03, 0.032), 0.6, 0.0, layers=[mats.dust(amount=0.5)])
    m_grille = mats.smart(name + "_grille", (0.05, 0.05, 0.055), 0.5, 0.0, bevel=0.0, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=30.0, detail=4)[0], 0.6, 0.7), (0.35, 0.2, 0.12), 0.8),
        mats.dust(amount=0.6)])
    m_fan = mats.smart(name + "_fan", (0.12, 0.12, 0.13), 0.5, 0.0, layers=[mats.dust(amount=0.6)])
    m_brk = galv_mat(name + "_bracket", rust=0.55)
    m_pipe = mats.smart(name + "_pipe", (0.02, 0.02, 0.02), 0.8, 0.0, layers=[mats.dust(amount=0.6), mats.dirt()])
    m_drain = mats.smart(name + "_drain", (0.55, 0.55, 0.52), 0.6, 0.0, layers=[mats.dirt(amount=0.8)])
    core.set_material(case, m_case)
    core.set_material(recess, m_dark)
    for o in grille:
        core.set_material(o, m_grille)
    for o in blades + [hub]:
        core.set_material(o, m_fan)
    for o in brk:
        core.set_material(o, m_brk)
    for o in (pipe1, pipe2):
        core.set_material(o, m_pipe)
    core.set_material(drain, m_drain)
    case["texel_weight"] = 1.0
    allp = parts + [recess, hub] + grille + blades + brk + [pipe1, pipe2, drain]
    col = export.col_boxes([((0, yc, zc), (W, D, H))])
    root = kit.standard(name, allp, 1024, "metal", "building", col=col, lod1_ratio=0.35, pivot="wall",
                        bake_kw=dict(ao_dist=0.15, ground=False))
    return {"root": root, "collider": "box",
            "notes": "Outdoor AC condenser (fictional brand FRESKAIR) on wall brackets, 0.88 x 0.66 x 0.42 m. "
                     "Pivot 'wall': back face at z=0 (glTF), bottom of the brackets at y=0; unit faces +Z."}


# =========================================================================== TV antenna (rooftop)
@kit.prop("tv_antenna_01", surface="metal", category="building",
          render=dict(floor="concrete", views=[dict(az=215, elev=12, margin=1.08)]))
def tv_antenna_01():
    name = "tv_antenna_01"
    m_alu = galv_mat(name + "_alu", rust=0.2)
    m_mast = galv_mat(name + "_mast", rust=0.6)
    m_box = mats.smart(name + "_box", (0.62, 0.62, 0.60), 0.6, 0.0, layers=[mats.dirt(amount=0.6), mats.dust(amount=0.5)])
    m_cable = mats.smart(name + "_cable", (0.02, 0.02, 0.02), 0.6, 0.0)
    parts = []
    Hm = 2.3
    parts.append(geo.cylinder("mast", 0.02, Hm, 12, loc=(0, 0, 0.0), mat=m_mast))
    parts.append(geo.box("plate", (0.22, 0.22, 0.012), (0, 0, 0), m_mast, bevel=0.004, seg=1, origin="bottom"))
    for k in range(3):
        a = k * math.tau / 3
        parts.append(geo.tube("leg", [(0.0, 0.0, 0.55), (0.42 * math.cos(a), 0.42 * math.sin(a), 0.01)], 0.009, 6,
                              mat=m_mast))
        parts.append(geo.box("foot", (0.07, 0.07, 0.01), (0.42 * math.cos(a), 0.42 * math.sin(a), 0.0), m_mast,
                             origin="bottom"))
    # UHF yagi on top (boom along Y)
    zb = Hm - 0.06
    parts.append(geo.tube("boom", [(0, 0.35, zb), (0, -0.85, zb)], 0.009, 6, mat=m_alu))
    for k in range(13):
        y = 0.1 - k * 0.075
        L = 0.24 - 0.004 * k
        parts.append(geo.tube("dir", [(-L / 2, y, zb + 0.012), (L / 2, y, zb + 0.012)], 0.0035, 4, mat=m_alu))
    for dz in (-0.18, -0.09, 0.09, 0.18):
        parts.append(geo.tube("refl", [(-0.16, 0.32, zb + dz), (0.16, 0.32, zb + dz)], 0.003, 4, mat=m_alu))
    parts.append(geo.tube("reflbar", [(0, 0.32, zb - 0.2), (0, 0.32, zb + 0.2)], 0.006, 4, mat=m_alu))
    parts.append(geo.box("dipolebox", (0.06, 0.05, 0.08), (0, 0.18, zb - 0.02), m_box, bevel=0.008, seg=2))
    parts.append(geo.tube("dipole", [(-0.14, 0.18, zb + 0.03), (0.14, 0.18, zb + 0.03)], 0.005, 6, mat=m_alu))
    parts.append(geo.box("clamp", (0.05, 0.08, 0.05), (0, 0.0, zb), m_mast, bevel=0.006, seg=1))
    # VHF dipole lower on the mast
    zv = Hm - 0.62
    parts.append(geo.tube("vhfboom", [(0, 0.2, zv), (0, -0.35, zv)], 0.008, 6, mat=m_alu))
    for y, L in ((0.18, 1.3), (-0.05, 1.15), (-0.3, 1.0)):
        parts.append(geo.tube("vhf", [(-L / 2, y, zv + 0.01), (L / 2, y, zv + 0.01)], 0.005, 5, mat=m_alu))
    # coax cable spiralling down the mast
    pts = [(0.03 * math.cos(t * 1.3), 0.03 * math.sin(t * 1.3), zb - 0.05 - t * (zb - 0.3) / 14) for t in range(15)]
    pts += [(0.15, 0.1, 0.05), (0.5, 0.2, 0.01)]
    parts.append(geo.tube("coax", pts, 0.004, 5, mat=m_cable))
    col = export.col_boxes([((0, 0, 1.0), (0.1, 0.1, 2.0))])
    root = kit.standard(name, parts, 512, "metal", "building", col=col, lod1_ratio=0.4, bake_kw=dict(ao_dist=0.15))
    return {"root": root, "collider": "box",
            "notes": "Rooftop TV antenna: 2.3 m galvanised mast on a tripod, UHF yagi + VHF dipole, coax cable."}


# =========================================================================== satellite dish (wall)
@kit.prop("satellite_dish_01", surface="metal", category="building",
          render=dict(floor="cobble", kind="wall", lift=1.5, views=[dict(az=210, elev=10, margin=1.2)]))
def satellite_dish_01():
    name = "satellite_dish_01"
    R, f = 0.40, 0.34
    prof = [(R * t, (R * t) ** 2 / (4 * f)) for t in [i / 10 for i in range(11)]]
    dish = geo.lathe("dish", prof, segs=40, smooth_angle=60)
    mod = dish.modifiers.new("s", "SOLIDIFY")
    mod.thickness = 0.004
    core.apply_modifiers(dish)
    rim = geo.tube("rim", [(R * math.cos(a), R * math.sin(a), R * R / (4 * f)) for a in [i * math.tau / 40 for i in range(40)]],
                   0.006, 5, closed=True)
    hubp = geo.cylinder("hubplate", 0.07, 0.03, 16, loc=(0, 0, -0.03))
    # LNB arm from the lower rim to the focus
    arm = geo.tube("lnbarm", [(0, -R * 0.85, (R * 0.85) ** 2 / (4 * f)), (0, -0.12, f * 0.75), (0, -0.03, f - 0.07)], 0.011, 6)
    lnb = geo.cylinder("lnb", 0.03, 0.12, 16, loc=(0, 0, f - 0.09), bevel=0.006)
    horn = geo.lathe("horn", [(0.02, f + 0.03), (0.045, f + 0.06), (0.042, f + 0.065), (0.0, f + 0.06)], segs=16)
    dparts = [dish, rim, hubp, arm, lnb, horn]
    # orient: dish axis (local +Z) -> facing forward (-Y) and up 28 deg
    rot = Matrix.Rotation(math.radians(90 - 28), 4, "X")
    for p in dparts:
        p.data.transform(rot)
        p.data.transform(Matrix.Translation((0, -0.45, 0.30)))
    # wall mount: plate + arm tube + elbow
    plate = geo.box("wallplate", (0.16, 0.012, 0.22), (0, -0.006, 0.30), None, bevel=0.004, seg=1)
    marm = geo.tube("mountarm", [(0, -0.01, 0.30), (0, -0.30, 0.30), (0, -0.40, 0.26)], 0.022, 10)
    parts = dparts + [plate, marm]
    m_dish = mats.smart(name + "_dish", (0.74, 0.74, 0.72), 0.45, 0.0, var=0.05, layers=[
        mats.fade(amount=0.3, z0=0.1, z1=0.7), mats.streaks(color=(0.3, 0.27, 0.22), amount=0.6, top=0.8, top_fade=0.5),
        mats.dirt(amount=0.6, dist=0.05), mats.dust(amount=0.5), mats.mask_layer(
            lambda nb, st: nb.mr(nb.voronoi(scale=18.0)[0], 0.05, 0.02), (0.85, 0.85, 0.8), 0.8)])
    m_metal = galv_mat(name + "_mount", rust=0.5)
    m_lnb = mats.smart(name + "_lnb", (0.12, 0.12, 0.13), 0.5, 0.0, layers=[mats.dust(amount=0.4)])
    for p in parts:
        nm = p.name.split(".")[0]
        core.set_material(p, m_dish if nm in ("dish", "rim") else (m_lnb if nm in ("lnb", "horn") else m_metal))
    dish["texel_weight"] = 1.0
    col = export.col_boxes([((0, -0.4, 0.33), (0.82, 0.55, 0.82))])
    root = kit.standard(name, parts, 512, "metal", "building", col=col, lod1_ratio=0.35, pivot="wall",
                        bake_kw=dict(ao_dist=0.15, ground=False))
    return {"root": root, "collider": "box",
            "notes": "Wall-mounted satellite dish (dia 0.8 m) with LNB arm. Pivot 'wall' (back at z=0, faces +Z)."}


# =========================================================================== rooftop water tank (fibre cement)
@kit.prop("water_tank_roof_01", surface="concrete", category="building",
          render=dict(floor="concrete", views=[dict(az=215, elev=14, margin=1.12)]))
def water_tank_roof_01():
    name = "water_tank_roof_01"
    z0 = 0.20
    prof = [(0.0, z0), (0.46, z0), (0.49, z0 + 0.02), (0.5, z0 + 0.06), (0.505, z0 + 0.35), (0.512, z0 + 0.37),
            (0.512, z0 + 0.40), (0.506, z0 + 0.42), (0.51, z0 + 0.95), (0.522, z0 + 0.97), (0.522, z0 + 1.02),
            (0.50, z0 + 1.03)]
    body = geo.lathe("body", prof, segs=40, smooth_angle=35)
    lid = geo.lathe("lid", [(0.535, z0 + 1.02), (0.535, z0 + 1.06), (0.47, z0 + 1.10), (0.25, z0 + 1.15), (0.0, z0 + 1.165)],
                    segs=40, smooth_angle=40)
    knob = geo.cylinder("knob", 0.05, 0.03, 14, loc=(0, 0, z0 + 1.16), bevel=0.01)
    blocks = [geo.box("block", (0.20, 1.05, z0), (x, 0, 0), None, bevel=0.01, seg=1, origin="bottom") for x in (-0.26, 0.26)]
    pin = geo.tube("pipe", [(0.48, 0.0, z0 + 0.92), (0.70, 0.0, z0 + 0.92), (0.72, 0.0, z0 + 0.9), (0.72, 0.0, 0.05),
                            (0.72, 0.4, 0.04)], 0.016, 8)
    pout = geo.tube("pipe", [(0.0, -0.49, z0 + 0.1), (0.0, -0.66, z0 + 0.1), (0.0, -0.68, z0 + 0.08), (0.0, -0.68, 0.03)],
                    0.02, 8)
    valve = geo.cylinder("valve", 0.03, 0.07, 12, loc=(0.0, -0.6, z0 + 0.065), bevel=0.006)
    lever = geo.box("lever", (0.12, 0.015, 0.012), (0.05, -0.6, z0 + 0.15), None, bevel=0.003, seg=1)
    m_fc = mats.smart(name + "_fc", (0.56, 0.56, 0.53), 0.9, 0.0, tex="concrete_wall_003", tex_mode="tint",
                      tex_scale=1.0, bump_tex=0.4, var=0.12, layers=[
                          mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=9.0, detail=8)[0], 0.58, 0.66),
                                          (0.34, 0.36, 0.26), 0.95, 0.0, 0.1),          # lichen
                          mats.mask_layer(lambda nb, st: nb.mul(nb.up(0.4, 0.9), nb.mr(nb.voronoi(scale=12.0)[0], 0.12, 0.05)),
                                          (0.72, 0.70, 0.62), 0.95),                     # lichen rosettes
                          mats.streaks(color=(0.12, 0.12, 0.11), amount=0.85, top=z0 + 1.1, top_fade=0.6),
                          mats.dirt(amount=0.7, dist=0.08), mats.grime(height=0.4, amount=0.6),
                          mats.dust(amount=0.4)])
    m_block = mats.smart(name + "_block", (0.5, 0.48, 0.45), 0.92, 0.0, tex="rough_concrete", tex_mode="color",
                         tex_scale=1.0, bump_tex=0.5, layers=[mats.dirt(amount=0.7), mats.grime(height=0.15)])
    m_pipe = galv_mat(name + "_pipe", rust=0.55)
    m_brass = mats.smart(name + "_brass", (0.55, 0.40, 0.16), 0.4, 1.0, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=25.0)[0], 0.45, 0.6), (0.2, 0.32, 0.25), 0.8, 0.0)])
    m_lever = mats.smart(name + "_lever", (0.55, 0.05, 0.03), 0.5, 0.0, layers=[mats.chips(amount=0.4)])
    for p, m in ((body, m_fc), (lid, m_fc), (knob, m_fc), (pin, m_pipe), (pout, m_pipe), (valve, m_brass),
                 (lever, m_lever)):
        core.set_material(p, m)
    for b in blocks:
        core.set_material(b, m_block)
    body["texel_weight"] = 1.0
    src = geo.cylinder("colsrc", 0.52, z0 + 1.15, 12)
    col = export.col_hull(src, max_faces=40)
    core.delete(src)
    root = kit.standard(name, [body, lid, knob, pin, pout, valve, lever] + blocks, 1024, "concrete", "building",
                        col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.3))
    return {"root": root, "collider": "mesh",
            "notes": "Rooftop fibre-cement water tank (~1000 l, dia 1.05 x 1.37 m) on concrete blocks, galvanised pipes."}


# =========================================================================== butane bottle (12.5 kg)
@kit.prop("butane_bottle_01", surface="metal", category="building",
          render=dict(floor="cobble", views=[dict(az=215, elev=16, margin=1.3)]))
def butane_bottle_01():
    name = "butane_bottle_01"
    prof = [(0.0, 0.0), (0.13, 0.0), (0.135, 0.005), (0.135, 0.045), (0.128, 0.05), (0.14, 0.07), (0.15, 0.11),
            (0.152, 0.40), (0.145, 0.46), (0.12, 0.50), (0.08, 0.525), (0.035, 0.535), (0.0, 0.537)]
    body = geo.lathe("body", prof, segs=36, smooth_angle=35)
    collar = geo.lathe("collar", [(0.085, 0.50), (0.09, 0.50), (0.092, 0.60), (0.085, 0.60), (0.083, 0.53)], segs=36,
                       smooth_angle=30)
    # three hand openings in the collar
    for k in range(3):
        a = k * math.tau / 3
        hole = geo.box("hole", (0.09, 0.06, 0.045), (0.09 * math.cos(a), 0.09 * math.sin(a), 0.565), None)
        hole.data.transform(Matrix.Translation((0, 0, 0)))
        hole.rotation_euler = (0, 0, a + math.pi / 2)
        core.apply_transform(hole)
        core.boolean(collar, hole, "DIFFERENCE")
    valve = geo.cylinder("valve", 0.022, 0.05, 14, loc=(0, 0, 0.53), bevel=0.004)
    reg = geo.cylinder("regulator", 0.036, 0.04, 16, loc=(0, 0, 0.575), bevel=0.008)
    txt = text2d.graphic(name + "_label", 512, 256, [
        {"text": "BUTANO", "font": "dejavu_cond_bold", "size": 110, "x": 256, "y": 120, "color": (0.98, 0.95, 0.9)},
        {"text": "12,5 kg  ·  GASUR", "font": "dejavu_cond_bold", "size": 52, "x": 256, "y": 40,
         "color": (0.98, 0.95, 0.9)}])
    m_or = mats.smart(name + "_paint", (0.86, 0.27, 0.015), 0.4, 0.0, var=0.05, layers=[
        mats.decal(txt, mats.vec_cyl(-2.2, -0.9, 0.24, 0.36), opacity=0.92, rough=0.5, wear=0.3, wear_scale=40),
        mats.fade(amount=0.3, z0=0.2, z1=0.55),
        mats.chips(color=(0.35, 0.34, 0.32), amount=0.3, metal=0.8, scale=10, edge_boost=0.7),
        mats.scratches(color=(0.95, 0.6, 0.35), amount=0.5, scale=2.5),
        mats.rust(amount=0.3, scale=6, bottom=0.08, tex="rust_coarse_01", tex_scale=0.4, tint=(0.8, 0.6, 0.5)),
        mats.dirt(amount=0.6, dist=0.04), mats.grime(height=0.12, amount=0.7), mats.dust(amount=0.4)])
    m_valve = mats.smart(name + "_valve", (0.55, 0.42, 0.18), 0.35, 1.0, layers=[mats.dirt(amount=0.5)])
    m_reg = mats.smart(name + "_reg", (0.05, 0.05, 0.055), 0.45, 0.0, layers=[mats.dust(amount=0.4)])
    for p, m in ((body, m_or), (collar, m_or), (valve, m_valve), (reg, m_reg)):
        core.set_material(p, m)
    body["texel_weight"] = 1.0
    src = geo.cylinder("colsrc", 0.152, 0.6, 10)
    col = export.col_hull(src, max_faces=24)
    core.delete(src)
    root = kit.standard(name, [body, collar, valve, reg], 512, "metal", "building", col=col, lod1_ratio=0.35,
                        bake_kw=dict(ao_dist=0.12))
    return {"root": root, "collider": "mesh",
            "notes": "Orange 12.5 kg butane bottle (generic 'GASUR' marking), dia 0.3 x 0.6 m. Typical on balconies."}
