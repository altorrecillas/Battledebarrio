"""Street furniture: classic cast-iron lamp post, wall lantern, park bench, bar-terrace set."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib import core, export, geo, kit, mats, text2d

IRON = (0.022, 0.022, 0.024)
LAMP_LIGHT = (1.0, 0.72, 0.40)


def iron_mat(name, rust=0.3, wear=0.45):
    return mats.painted_metal(name, IRON, rough=0.42, wear=wear, rust_amt=rust, dirt_amt=0.6, dust_amt=0.35,
                              grime_h=0.5, metal_under=(0.30, 0.29, 0.28))


def flute(ob, z0, z1, n=12, depth=0.07):
    """Vertical flutes on a lathe column between z0 and z1."""
    for v in ob.data.vertices:
        if z0 < v.co.z < z1:
            r = math.hypot(v.co.x, v.co.y)
            if r < 1e-5:
                continue
            a = math.atan2(v.co.y, v.co.x)
            k = 1 - depth * max(0.0, math.cos(n * a)) ** 2
            v.co.x *= k
            v.co.y *= k


def lantern(prefix, z0, w0, w1, h, m_iron, m_glass, m_bulb, roof=0.07, finial=True, base_h=0.06):
    """Four-sided tapered lantern sitting at z0 (square section via 4-segment lathes)."""
    q = math.sqrt(2) / 2           # half-diagonal factor: lathe radius r gives a square of side r*sqrt2
    parts = []
    base = geo.lathe(prefix + "lbase", [(0.0, z0), (w0 * 0.35 / q, z0), (w0 * 0.62 / q, z0 + base_h * 0.7),
                                        (w0 * 0.58 / q, z0 + base_h)], segs=4, start=math.pi / 4, cap_bottom=False,
                     smooth_angle=10, mat=m_iron)
    zb, zt = z0 + base_h, z0 + base_h + h
    pane = geo.lathe(prefix + "pane", [(w0 * 0.5 / q, zb), (w1 * 0.5 / q, zt)], segs=4, start=math.pi / 4,
                     smooth_angle=10, mat=m_glass)
    parts += [base, pane]
    # corner posts + rings
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        p0 = Vector((math.cos(a) * w0 * 0.5 / q * 1.02, math.sin(a) * w0 * 0.5 / q * 1.02, zb))
        p1 = Vector((math.cos(a) * w1 * 0.5 / q * 1.02, math.sin(a) * w1 * 0.5 / q * 1.02, zt))
        parts.append(geo.tube(prefix + "post", [p0, p1], 0.009, 6, mat=m_iron))
    for z_, w_ in ((zb + 0.006, w0), (zt - 0.006, w1)):
        pts = [(math.cos(math.pi / 4 + k * math.pi / 2) * w_ * 0.5 / q * 1.03,
                math.sin(math.pi / 4 + k * math.pi / 2) * w_ * 0.5 / q * 1.03, z_) for k in range(4)]
        parts.append(geo.tube(prefix + "ring", pts, 0.008, 4, closed=True, mat=m_iron))
    # roof: flared pyramid + crown
    rw = w1 * 1.18
    rf = geo.lathe(prefix + "roof", [(w1 * 0.52 / q, zt), (rw * 0.5 / q, zt + 0.012), (rw * 0.5 / q, zt + 0.03),
                                     (w1 * 0.30 / q, zt + roof), (w1 * 0.12 / q, zt + roof * 1.35), (0.0, zt + roof * 1.4)],
                   segs=4, start=math.pi / 4, smooth_angle=10, mat=m_iron)
    parts.append(rf)
    ztop = zt + roof * 1.4
    if finial:
        fn = geo.lathe(prefix + "finial", [(0.0, ztop - 0.005), (0.018, ztop), (0.012, ztop + 0.03), (0.026, ztop + 0.05),
                                           (0.012, ztop + 0.075), (0.0, ztop + 0.11)], segs=12, mat=m_iron)
        parts.append(fn)
        ztop += 0.11
    bulb = geo.sphere(prefix + "bulb", min(w0, w1) * 0.22, 12, 8, loc=(0, 0, zb + h * 0.42), mat=m_bulb, squash=1.4)
    parts.append(bulb)
    return parts, ztop, (zb + h * 0.45)


def wall_iron_mat(name):
    """Iron for objects modelled around z=0 (height-driven rust/grime would cover everything)."""
    under = (0.30, 0.29, 0.28)
    return mats.smart(name, IRON, 0.42, 0.0, tex="painted_metal_shutter", tex_mode="tint", bump_tex=0.15, layers=[
        mats.chips(color=under, amount=0.2, metal=0.7),
        mats.edge_wear(color=under, amount=0.3, metal=0.9),
        mats.rust(amount=0.12, tex="rust_coarse_01", tex_scale=0.5, edge_boost=0.3, tint=(0.75, 0.6, 0.5)),
        mats.streaks(color=(0.2, 0.12, 0.07), amount=0.2),
        mats.dirt(amount=0.6), mats.dust(amount=0.35)])


def lamp_mats(name, rust=0.3, wear=0.45, wall=False):
    m_iron = wall_iron_mat(name + "_iron") if wall else iron_mat(name + "_iron", rust=rust, wear=wear)
    m_glass = mats.simple(name + "_glass", (0.80, 0.76, 0.66), 0.25, 0.0, "emit", emit=LAMP_LIGHT, emit_strength=2.5)
    m_bulb = mats.emissive(name + "_bulb", LAMP_LIGHT, 12.0, base=(1.0, 0.9, 0.75))
    return m_iron, m_glass, m_bulb


@kit.prop("street_lamp_01", surface="metal", category="street",
          render=dict(floor="cobble", views=[dict(az=215, elev=6, margin=1.05),
                                             dict(suffix="_top", az=215, elev=12, target=(0, 0, 3.4), dist=2.3)]))
def street_lamp_01():
    name = "street_lamp_01"
    m_iron, m_glass, m_bulb = lamp_mats(name)
    prof = [(0.0, 0.0), (0.21, 0.0), (0.21, 0.035), (0.185, 0.05), (0.185, 0.07), (0.165, 0.09), (0.172, 0.16),
            (0.16, 0.26), (0.13, 0.38), (0.105, 0.46), (0.112, 0.48), (0.112, 0.52), (0.09, 0.54), (0.082, 0.58),
            (0.080, 1.0), (0.074, 1.9), (0.066, 2.75), (0.08, 2.78), (0.08, 2.82), (0.066, 2.84), (0.062, 2.92),
            (0.09, 2.98), (0.105, 3.02), (0.105, 3.05), (0.06, 3.07)]
    post = geo.lathe("post", prof, segs=40, smooth_angle=35, mat=m_iron)
    flute(post, 0.6, 2.72, n=12, depth=0.08)
    collar = geo.lathe("collar", [(0.081, 1.18), (0.092, 1.2), (0.092, 1.25), (0.081, 1.27)], segs=40, mat=m_iron)
    # scroll brackets under the lantern
    parts = [post, collar]
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        c, s = math.cos(a), math.sin(a)
        pts = []
        for j in range(9):
            t = j / 8
            rr = 0.06 + 0.10 * math.sin(t * math.pi * 0.5)
            zz = 2.86 + 0.20 * t - 0.05 * math.sin(t * math.pi)
            pts.append((c * rr, s * rr, zz))
        curl = [(c * (0.16 + 0.025 * math.cos(u)), s * (0.16 + 0.025 * math.cos(u)), 3.06 - 0.025 + 0.025 * math.sin(u))
                for u in [math.pi * 0.5 + i * 0.6 for i in range(1, 9)]]
        parts.append(geo.tube("scroll", pts + curl, 0.008, 6, mat=m_iron))
    lp, ztop, zlight = lantern("l_", 3.07, 0.22, 0.34, 0.46, m_iron, m_glass, m_bulb, roof=0.10)
    parts += lp
    for p in parts:
        p["texel_weight"] = 1.0
    src = geo.cylinder("colsrc", 0.2, 3.1, 8)
    col = export.col_hull(src, max_faces=30)
    core.delete(src)
    root = kit.standard(name, parts, 1024, "metal", "street", col=col, lod1_ratio=0.3, bake_kw=dict(ao_dist=0.3))
    return {"root": root, "collider": "mesh",
            "lights": [{"type": "point", "pos": [0.0, round(zlight, 3), 0.0], "color": list(LAMP_LIGHT),
                        "intensity": 30.0, "distance": 14.0}],
            "notes": "Classic black cast-iron street lamp (~4.1 m) with fluted shaft and 4-sided lantern. "
                     "Lantern panes = emissive material (*_glass, KHR_materials_emissive_strength) - scale "
                     "emissiveIntensity for day/night. 'lights' = suggested point light (glTF coords)."}


@kit.prop("wall_lantern_01", surface="metal", category="building",
          render=dict(floor="cobble", kind="wall", lift=2.2, views=[dict(az=215, elev=8, margin=1.25)]))
def wall_lantern_01():
    name = "wall_lantern_01"
    m_iron, m_glass, m_bulb = lamp_mats(name, wall=True)
    parts = []
    plate = geo.lathe("plate", [(0.0, -0.016), (0.07, -0.016), (0.075, -0.008), (0.07, 0.0), (0.0, 0.0)], segs=24,
                      mat=m_iron)
    plate.data.transform(Matrix.Diagonal((1.0, 1.0, 1.0, 1)) @ Matrix.Rotation(-math.pi / 2, 4, "X"))
    plate.data.transform(Matrix.Diagonal((1.0, 1.0, 2.2, 1)))
    plate.data.transform(Matrix.Translation((0, 0, 0.0)))
    parts.append(plate)
    # arm: straight bar out from the wall with a scroll strut below
    L = 0.55
    arm = geo.tube("arm", [(0, -0.01, 0.06), (0, -L * 0.5, 0.075), (0, -L, 0.06)], 0.014, 8, mat=m_iron)
    parts.append(arm)
    sc = []
    for j in range(15):
        t = j / 14
        y = -0.01 - t * L * 0.72
        z = -0.12 + 0.17 * math.sin(t * math.pi * 0.5)
        sc.append((0, y, z))
    curl = [(0, -L * 0.72 - 0.035 * math.sin(u), 0.05 - 0.035 * math.cos(u) - 0.0) for u in
            [i * 0.55 for i in range(1, 10)]]
    parts.append(geo.tube("strut", sc + curl, 0.009, 6, mat=m_iron))
    parts.append(geo.tube("hook", [(0, -L, 0.06), (0, -L - 0.01, 0.02), (0, -L, -0.01)], 0.008, 6, mat=m_iron))
    # pendant lantern under the arm end
    lp, ztop, zl = lantern("w_", -0.50, 0.16, 0.24, 0.30, m_iron, m_glass, m_bulb, roof=0.07, finial=False)
    for p in lp:
        p.data.transform(Matrix.Translation((0, -L, 0)))
    # hanging ring from roof top to the hook
    parts.append(geo.tube("chain", [(0, -L, ztop - 0.01), (0, -L, -0.01)], 0.006, 6, mat=m_iron))
    drop = geo.lathe("drop", [(0.0, -0.56), (0.02, -0.545), (0.035, -0.52), (0.04, -0.5)], segs=4, start=math.pi / 4,
                     mat=m_iron)
    drop.data.transform(Matrix.Translation((0, -L, 0)))
    parts += lp + [drop]
    for p in parts:
        p["texel_weight"] = 1.0
    col = export.col_boxes([((0, -L / 2, -0.15), (0.3, L + 0.05, 0.8))])
    root = kit.standard(name, parts, 512, "metal", "building", col=col, lod1_ratio=0.35, pivot="origin",
                        bake_kw=dict(ao_dist=0.2, ground=False))
    return {"root": root, "collider": "box",
            "lights": [{"type": "point", "pos": [0.0, round(zl, 3), round(L, 3)], "color": list(LAMP_LIGHT),
                        "intensity": 12.0, "distance": 8.0}],
            "notes": "Wall-mounted lantern hanging from a scroll arm (0.6 m projection, 0.75 m tall). Pivot = centre "
                     "of the wall plate (back face at z=0, arm points to +Z): mount at ~3 m on a facade."}


# =========================================================================== bench
@kit.prop("bench_park_01", surface="wood", category="street",
          render=dict(floor="cobble", views=[dict(az=210, elev=16, margin=1.08)]))
def bench_park_01():
    name = "bench_park_01"
    m_iron = iron_mat(name + "_iron", rust=0.4, wear=0.55)
    m_wood = mats.smart(name + "_wood", (0.40, 0.29, 0.18), 0.75, 0.0, tex="weathered_planks", tex_mode="color",
                        tex_scale=1.0, tex_coords="duv", bump_tex=0.5, var=0.12, layers=[
                            mats.fade(amount=0.55, lighten=0.18, desat=0.5, z0=0.3, z1=0.9),
                            mats.scratches(color=(0.62, 0.55, 0.45), amount=0.5, rough=0.8, metal=0.0, scale=3.0,
                                           stretch=(1, 30, 1)),
                            mats.edge_wear(color=(0.55, 0.47, 0.36), rough=0.8, metal=0.0, amount=0.5, radius=0.006),
                            mats.dirt(amount=0.6, dist=0.04), mats.grime(height=0.5, amount=0.4),
                            mats.dust(amount=0.4)])
    parts = []
    prof = geo.rounded_rect_pts(0.05, 0.03, 0.008, 1)
    for x in (-0.80, 0.0, 0.80):
        th = 0.024 if x == 0.0 else 0.03

        def P(y, z):
            return (x, y, z)
        frame = [
            [P(-0.27, 0.0), P(-0.255, 0.2), P(-0.245, 0.42)],                      # front leg
            [P(-0.30, 0.42), P(-0.05, 0.415), P(0.17, 0.40)],                       # seat rail
            [P(0.25, 0.0), P(0.20, 0.22), P(0.17, 0.40), P(0.22, 0.62), P(0.29, 0.86)],    # back leg + back
        ]
        if x != 0.0:
            frame.append([P(-0.29, 0.43), P(-0.30, 0.55), P(-0.27, 0.64), P(-0.1, 0.665), P(0.08, 0.66), P(0.22, 0.65)])
        for pts in frame:
            parts.append(geo.tube("frame", pts, 1.0, 4, profile=geo.rounded_rect_pts(th, 0.05, 0.008, 1),
                                  up_hint=(1, 0, 0), mat=m_iron))
        for (y, z) in ((-0.27, 0.0), (0.25, 0.0)):
            parts.append(geo.box("foot", (th + 0.03, 0.09, 0.018), (x, y, z), m_iron, bevel=0.005, seg=1,
                                 origin="bottom"))
    # seat slats (follow the rail) + back slats
    L = 1.84
    for k, (y, z) in enumerate(((-0.25, 0.445), (-0.15, 0.442), (-0.05, 0.438), (0.05, 0.433), (0.14, 0.428))):
        parts.append(geo.box("slat", (L, 0.085, 0.032), (0, y, z), m_wood, bevel=0.008, seg=2))
    for k, (y, z) in enumerate(((0.205, 0.56), (0.232, 0.66), (0.26, 0.76), (0.285, 0.85))):
        s = geo.box("slat", (L, 0.075, 0.028), (0, 0, 0), m_wood, bevel=0.008, seg=2)
        s.data.transform(Matrix.Rotation(math.radians(-72), 4, "X"))
        s.data.transform(Matrix.Translation((0, y + 0.02, z)))
        parts.append(s)
    for p in parts:
        p["texel_weight"] = 1.0
    col = export.col_boxes([((0, -0.04, 0.23), (1.86, 0.58, 0.46)), ((0, 0.25, 0.66), (1.86, 0.12, 0.42))])
    root = kit.standard(name, parts, 1024, "wood", "street", col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.3))
    return {"root": root, "collider": "box",
            "notes": "Park bench, cast-iron frames + weathered wooden slats, 1.86 x 0.88 x 0.6 m. Seat faces +Z. "
                     "COL = 2 boxes (seat + backrest)."}


# =========================================================================== bar terrace
ALU = (0.70, 0.71, 0.72)


def alu_mat(name):
    return mats.smart(name, (0.86, 0.87, 0.88), 0.42, 1.0, tex=None, var=0.06, var_scale=4.0, micro=0.0004,
                      micro_scale=200,
                      layers=[mats.scratches(color=(0.82, 0.82, 0.83), amount=0.55, rough=0.25, metal=1.0, scale=4.0),
                              mats.dirt(amount=0.6, dist=0.04, color=(0.2, 0.19, 0.17)),
                              mats.grime(height=0.25, amount=0.6), mats.dust(amount=0.3)])


@kit.prop("terrace_table_01", surface="metal", category="street",
          render=dict(floor="cobble", views=[dict(az=210, elev=24, margin=1.15)]))
def terrace_table_01():
    name = "terrace_table_01"
    m = alu_mat(name + "_alu")
    top = geo.lathe("top", [(0.0, 0.72), (0.27, 0.72), (0.285, 0.718), (0.30, 0.71), (0.30, 0.69), (0.285, 0.688),
                            (0.27, 0.70), (0.0, 0.70)], segs=48, smooth_angle=30, mat=m)
    # pressed concentric rings on the top surface
    rings = [geo.lathe("ridge", [(r - 0.006, 0.7201), (r, 0.7235), (r + 0.006, 0.7201)], segs=48, mat=m)
             for r in (0.10, 0.17, 0.235)]
    col_ = geo.lathe("column", [(0.03, 0.06), (0.032, 0.10), (0.026, 0.14), (0.026, 0.66), (0.06, 0.70)], segs=16, mat=m)
    parts = [top, col_] + rings
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        c, s = math.cos(a), math.sin(a)
        parts.append(geo.tube("foot", [(c * 0.02, s * 0.02, 0.09), (c * 0.2, s * 0.2, 0.035), (c * 0.27, s * 0.27, 0.018)],
                              1.0, 4, profile=geo.rounded_rect_pts(0.03, 0.025, 0.006, 1), up_hint=(0, 0, 1), mat=m))
        parts.append(geo.cylinder("pad", 0.018, 0.018, 10, loc=(c * 0.27, s * 0.27, 0.0), mat=m))
    for p in parts:
        p["texel_weight"] = 1.0
    col = export.col_boxes([((0, 0, 0.36), (0.6, 0.6, 0.72))])
    root = kit.standard(name, parts, 512, "metal", "street", col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box", "notes": "Round aluminium bar-terrace table, dia 0.6 m x 0.72 m."}


@kit.prop("terrace_chair_01", surface="metal", category="street",
          render=dict(floor="cobble", views=[dict(az=215, elev=18, margin=1.15)]))
def terrace_chair_01():
    name = "terrace_chair_01"
    m = alu_mat(name + "_alu")
    parts = []
    r = 0.011
    W, D = 0.44, 0.44
    for s in (1, -1):
        x = s * W / 2
        # front leg -> armrest -> back leg (one continuous tube per side, typical stackable alu chair)
        side = [(x, -D / 2, 0.0), (x, -D / 2 + 0.01, 0.44), (x, -D / 2 + 0.02, 0.62), (x, -D / 2 + 0.06, 0.66),
                (x, D / 2 - 0.05, 0.66), (x, D / 2 + 0.01, 0.62)]
        parts.append(geo.tube("side", side, r, 8, mat=m))
        back = [(x * 0.98, D / 2 + 0.06, 0.0), (x, D / 2, 0.43), (x, D / 2 + 0.06, 0.62), (x * 0.98, D / 2 + 0.11, 0.86)]
        parts.append(geo.tube("backleg", back, r, 8, mat=m))
        parts.append(geo.tube("seatrail", [(x, -D / 2 + 0.01, 0.43), (x, D / 2, 0.43)], r * 0.9, 8, mat=m))
        for (y_, z_) in ((-D / 2, 0.0), (D / 2 + 0.06, 0.0)):
            parts.append(geo.cylinder("cap", r * 1.2, 0.012, 8, loc=(x * (0.98 if y_ > 0 else 1.0), y_, 0.0)))
    parts.append(geo.tube("rail", [(-W / 2, -D / 2 + 0.01, 0.43), (W / 2, -D / 2 + 0.01, 0.43)], r * 0.9, 8, mat=m))
    parts.append(geo.tube("rail", [(-W / 2, D / 2, 0.43), (W / 2, D / 2, 0.43)], r * 0.9, 8, mat=m))
    parts.append(geo.tube("rail", [(-W / 2 * 0.98, D / 2 + 0.11, 0.86), (W / 2 * 0.98, D / 2 + 0.11, 0.86)], r, 8,
                          mat=m))
    parts.append(geo.tube("rail", [(-W / 2 * 0.98, D / 2 + 0.03, 0.12), (W / 2 * 0.98, D / 2 + 0.03, 0.12)], r * 0.8, 8,
                          mat=m))
    # seat slats
    for k in range(6):
        y = -D / 2 + 0.035 + k * (D - 0.05) / 5.5
        parts.append(geo.box("seatslat", (W - 0.004, 0.055, 0.012), (0, y, 0.445), m, bevel=0.004, seg=1))
    # backrest slats (inclined)
    for k in range(4):
        t = (k + 0.5) / 4
        z = 0.55 + t * 0.28
        y = D / 2 + 0.035 + t * 0.07
        sl = geo.box("backslat", (W - 0.01, 0.012, 0.05), (0, 0, 0), m, bevel=0.004, seg=1)
        sl.data.transform(Matrix.Rotation(math.radians(14), 4, "X"))
        sl.data.transform(Matrix.Translation((0, y, z)))
        parts.append(sl)
    for p in parts:
        if not p.data.materials:
            core.set_material(p, m)
        p["texel_weight"] = 1.0
    col = export.col_boxes([((0, 0.02, 0.33), (0.48, 0.56, 0.66)), ((0, 0.28, 0.74), (0.46, 0.06, 0.26))])
    root = kit.standard(name, parts, 512, "metal", "street", col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.2))
    return {"root": root, "collider": "box",
            "notes": "Stackable aluminium bar-terrace chair with slatted seat/back, 0.46 x 0.86 x 0.56 m. Seat faces +Z."}


def parra_graphics(name):
    red, cream, green, purple = (0.62, 0.05, 0.04), (0.95, 0.91, 0.80), (0.18, 0.42, 0.12), (0.36, 0.10, 0.30)
    leaf = [(128, 30), (100, 70), (60, 80), (80, 120), (50, 160), (95, 160), (110, 215), (128, 175), (146, 215),
            (161, 160), (206, 160), (176, 120), (196, 80), (156, 70)]
    logo = [{"circle": (128, 128, 120), "color": cream}, {"circle": (128, 128, 120), "color": red, "ring": 10},
            {"poly": [(x, 256 - y) for (x, y) in leaf], "color": green}]
    for (cx, cy) in ((118, 70), (140, 70), (129, 50), (107, 52), (151, 52), (129, 30)):
        logo.append({"circle": (cx, cy, 11), "color": purple})
    val = text2d.graphic(name + "_valance", 1024, 128, [
        {"rect": (0, 0, 1024, 128), "color": red},
        {"rect": (0, 10, 1024, 16), "color": cream}, {"rect": (0, 112, 1024, 118), "color": cream},
        {"text": "CERVEZAS LA PARRA", "font": "serif_bold", "size": 70, "x": 512, "y": 38, "color": cream,
         "spacing": 1.05}])
    panel = text2d.graphic(name + "_logo", 256, 256, logo)
    return val, panel


@kit.prop("parasol_01", surface="fabric", category="street",
          render=dict(floor="cobble", views=[dict(az=210, elev=10, margin=1.05)]))
def parasol_01():
    name = "parasol_01"
    val_img, logo_img = parra_graphics(name)
    R, zr, za = 1.45, 2.18, 2.62
    n = 8
    # canopy: 8 flat-ish panels (lathe with 8 segments) slightly sagging between ribs
    prof = [(0.0, za + 0.02), (0.06, za), (R * 0.5, za - (za - zr) * 0.52), (R, zr)]
    can = geo.lathe("canopy", prof, segs=n, smooth_angle=60, start=math.pi / n)
    bm = bmesh.new()
    bm.from_mesh(can.data)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges], cuts=3, use_grid_fill=True)
    bm.to_mesh(can.data)
    bm.free()
    for v in can.data.vertices:
        r = math.hypot(v.co.x, v.co.y)
        if r < 1e-4:
            continue
        a = math.atan2(v.co.y, v.co.x)
        k = abs(math.sin(n * a / 2))     # 0 on ribs, 1 mid panel
        v.co.z -= 0.035 * k * (r / R)
    # valance: 8 flat panels hanging from the rim
    ring = [(math.cos(math.pi / n + k * math.tau / n) * R, math.sin(math.pi / n + k * math.tau / n) * R) for k in range(n)]
    bmv = bmesh.new()
    uvl = bmv.loops.layers.uv.new("UVMap")
    for k in range(n):
        (x0, y0), (x1, y1) = ring[k], ring[(k + 1) % n]
        vs = [bmv.verts.new((x0, y0, zr)), bmv.verts.new((x1, y1, zr)), bmv.verts.new((x1, y1, zr - 0.2)),
              bmv.verts.new((x0, y0, zr - 0.2))]
        f = bmv.faces.new(vs)
        for lp, uv in zip(f.loops, ((0, 1), (1, 1), (1, 0), (0, 0))):
            lp[uvl].uv = uv
        # scalloped hem
    me = bpy.data.meshes.new("valance")
    bmv.to_mesh(me)
    bmv.free()
    val = bpy.data.objects.new("valance", me)
    core.link(val)
    val["uv_mode"] = "own"
    for o in (can, val):
        mod = o.modifiers.new("solid", "SOLIDIFY")
        mod.thickness = 0.006
        mod.offset = 0.0
        core.apply_modifiers(o)
    # ribs, pole, crown, base
    m_alu = alu_mat(name + "_alu")
    parts = [can, val]
    for k in range(n):
        a = math.pi / n + k * math.tau / n
        c, s = math.cos(a), math.sin(a)
        rib = [(c * 0.05, s * 0.05, za - 0.02), (c * R * 0.5, s * R * 0.5, za - (za - zr) * 0.52 - 0.012),
               (c * R * 0.99, s * R * 0.99, zr - 0.008)]
        parts.append(geo.tube("rib", rib, 0.007, 5, mat=m_alu))
        strut = [(c * 0.03, s * 0.03, 1.95), (c * R * 0.55, s * R * 0.55, za - (za - zr) * 0.55 - 0.02)]
        parts.append(geo.tube("strut", strut, 0.005, 5, mat=m_alu))
    parts.append(geo.cylinder("pole", 0.024, za + 0.02, 14, loc=(0, 0, 0.06), mat=m_alu))
    parts.append(geo.lathe("hub", [(0.0, 1.92), (0.04, 1.92), (0.045, 1.98), (0.03, 2.0), (0.0, 2.0)], segs=14,
                           mat=m_alu))
    parts.append(geo.lathe("crown", [(0.0, za + 0.03), (0.09, za + 0.02), (0.07, za + 0.05), (0.02, za + 0.09),
                                     (0.0, za + 0.12)], segs=n, start=math.pi / n, mat=m_alu))
    m_base = mats.smart(name + "_base", (0.08, 0.08, 0.085), 0.6, 0.0, var=0.08, micro=0.0008, micro_scale=120,
                        layers=[mats.scratches(color=(0.3, 0.3, 0.3), amount=0.5, metal=0.0, scale=3),
                                mats.dirt(amount=0.7, dist=0.06), mats.dust(amount=0.6)])
    base = geo.box("base", (0.50, 0.50, 0.075), (0, 0, 0), m_base, bevel=0.02, seg=3, origin="bottom")
    parts.append(base)
    parts.append(geo.cylinder("socket", 0.05, 0.12, 16, loc=(0, 0, 0.07), mat=m_base, bevel=0.01))
    # fabric material: red canvas, cream logo panels on 4 of the 8 panels, valance lettering
    def panel_vec(nb):
        x, y, z = nb.sep(nb.P())
        a = nb.math("ARCTAN2", y, x)
        k = nb.math("FLOOR", nb.mul(nb.sub(a, math.pi / n), n / math.tau))
        ac = nb.add(nb.mul(nb.add(k, 0.5), math.tau / n), math.pi / n)
        r = nb.math("SQRT", nb.add(nb.mul(x, x), nb.mul(y, y)))
        u = nb.mul(nb.sub(a, ac), r)
        return nb.comb(nb.add(nb.mul(u, 1 / 0.9), 0.5), nb.mr(r, R * 0.30, R * 0.90), 0.0)

    def val_vec(nb):
        x, y, z = nb.sep(nb.P())
        a = nb.math("ARCTAN2", y, x)
        u = nb.math("FRACT", nb.mul(nb.sub(a, math.pi / n), n / math.tau))
        return nb.comb(u, nb.mr(z, zr - 0.2, zr), 0.0)

    m_fab = mats.smart(name + "_canvas", (0.55, 0.045, 0.035), 0.9, 0.0, tex="rough_linen", tex_mode="tint",
                       tex_scale=1.5, bump_tex=0.3, var=0.08, layers=[
                           mats.decal(logo_img, panel_vec, opacity=0.95, rough=0.85,
                                      mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[2], zr - 0.005, zr + 0.005)),
                           mats.decal(val_img, val_vec, opacity=1.0, rough=0.85,
                                      mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[2], zr + 0.004, zr - 0.004)),
                           mats.fade(amount=0.7, lighten=0.25, desat=0.4, z0=1.8, z1=2.7),
                           mats.mask_layer(lambda nb, st: nb.mul(nb.down(-0.3, -0.8), 0.35), (0.25, 0.03, 0.02), 0.9),
                           mats.streaks(color=(0.3, 0.25, 0.2), amount=0.3, top=2.6, top_fade=0.4),
                           mats.dirt(amount=0.5, dist=0.08), mats.dust(amount=0.35)])
    core.set_material(can, m_fab)
    core.set_material(val, m_fab)
    can["texel_weight"] = 1.0
    val["texel_weight"] = 1.2
    for p in parts:
        if not p.data.materials:
            core.set_material(p, m_alu)
    col = export.col_boxes([((0, 0, 1.1), (0.12, 0.12, 2.2)), ((0, 0, 0.04), (0.5, 0.5, 0.08))])
    root = kit.standard(name, parts, 1024, "fabric", "street", col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.4))
    return {"root": root, "collider": "box",
            "notes": "Bar-terrace parasol (dia 2.9 m, 2.7 m high) with the fictional brand 'CERVEZAS LA PARRA' on the "
                     "valance and logo panels. Weighted base 0.5 m. COL = pole + base only (canopy not solid)."}
