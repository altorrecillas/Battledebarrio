"""Construction site + market: concrete mixer, market stall with fruit crates."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils import noise as mnoise

from lib import core, export, geo, kit, mats, text2d
from props.combat import _crate_parts
from props.dressing import galv_mat

INK = (0.06, 0.06, 0.07)


def _xf(ob, M):
    ob.data.transform(M)
    return ob


# =========================================================================== concrete mixer
@kit.prop("concrete_mixer_01", surface="metal", category="combat",
          render=dict(floor="asphalt", views=[dict(az=215, elev=14, margin=1.12)]))
def concrete_mixer_01():
    name = "concrete_mixer_01"
    parts = []
    # --- drum (local axis +Z, mouth up) built at origin then tilted and moved
    prof = [(0.0, -0.05), (0.12, -0.04), (0.24, 0.0), (0.31, 0.06), (0.335, 0.14), (0.335, 0.30), (0.31, 0.38),
            (0.24, 0.50), (0.19, 0.58), (0.185, 0.60), (0.20, 0.615), (0.20, 0.63), (0.18, 0.635),
            (0.17, 0.62), (0.23, 0.50), (0.30, 0.38), (0.32, 0.30), (0.32, 0.15), (0.0, 0.10)]
    drum = geo.lathe("drum", prof, segs=40, smooth_angle=40)
    gear = geo.lathe("gear", [(0.336, 0.20), (0.385, 0.205), (0.387, 0.235), (0.385, 0.265), (0.336, 0.27)],
                     segs=40, smooth_angle=30)
    for v in gear.data.vertices:          # teeth
        r = math.hypot(v.co.x, v.co.y)
        if r > 0.36:
            a = math.atan2(v.co.y, v.co.x)
            k = 1 + 0.012 * (1 if math.cos(a * 20) > 0 else -1)
            v.co.x *= k
            v.co.y *= k
    blades = []
    for k in range(3):
        a = k * math.tau / 3
        b = geo.box("blade", (0.18, 0.012, 0.30), (0.20 * math.cos(a), 0.20 * math.sin(a), 0.30), None, bevel=0.003,
                    seg=1)
        b.rotation_euler = (0.3, 0, a)
        core.apply_transform(b)
        blades.append(b)
    tilt = math.radians(38)
    pivot = Vector((0.0, 0.05, 0.98))
    M_drum = Matrix.Translation(pivot) @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Translation((0, 0, -0.18))
    for o in [drum, gear] + blades:
        _xf(o, M_drum)
    # --- yoke: U bracket around the drum bottom + trunnion shaft
    yoke = geo.tube("yoke", [(-0.40, 0.05, 0.98), (-0.40, 0.08, 0.70), (-0.25, 0.14, 0.56), (0.25, 0.14, 0.56),
                             (0.40, 0.08, 0.70), (0.40, 0.05, 0.98)], 0.025, 8)
    shaft = geo.tube("shaft", [(-0.50, 0.05, 0.98), (0.50, 0.05, 0.98)], 0.022, 10)
    # handwheel on +X
    hw_c = Vector((0.56, 0.05, 0.98))
    wheel_rim = geo.tube("hwrim", [(hw_c.x, hw_c.y + 0.2 * math.cos(a), hw_c.z + 0.2 * math.sin(a))
                                   for a in [i * math.tau / 24 for i in range(24)]], 0.013, 6, closed=True)
    spokes = [geo.tube("hwspoke", [(hw_c.x, hw_c.y, hw_c.z), (hw_c.x, hw_c.y + 0.2 * math.cos(a),
                                                               hw_c.z + 0.2 * math.sin(a))], 0.009, 5)
              for a in [k * math.tau / 4 + 0.4 for k in range(4)]]
    knob = geo.cylinder("hwknob", 0.016, 0.09, 8)
    _xf(knob, Matrix.Translation((hw_c.x, hw_c.y + 0.2 * math.cos(0.4 + 0.78), hw_c.z + 0.2 * math.sin(0.4 + 0.78)))
        @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    # --- frame: two A-legs + base rails + wheels + handle
    frame = []
    for s in (-1, 1):
        x = s * 0.45
        frame.append(geo.tube("leg", [(x, -0.45, 0.06), (x, 0.05, 0.98), (x, 0.42, 0.06)], 0.028, 8))
        frame.append(geo.tube("rail", [(x, -0.48, 0.06), (x, 0.45, 0.06)], 0.025, 8))
        frame.append(geo.box("bearing", (0.06, 0.09, 0.09), (x, 0.05, 0.98), None, bevel=0.01, seg=1))
    frame.append(geo.tube("cross", [(-0.45, -0.46, 0.06), (0.45, -0.46, 0.06)], 0.025, 8))
    frame.append(geo.tube("axle", [(-0.56, 0.45, 0.17), (0.56, 0.45, 0.17)], 0.02, 8))
    frame.append(geo.tube("handle", [(-0.45, -0.46, 0.06), (-0.30, -0.80, 0.55), (0.30, -0.80, 0.55),
                                     (0.45, -0.46, 0.06)], 0.022, 8))
    frame.append(geo.box("foot", (0.12, 0.12, 0.012), (-0.45, -0.46, 0.0), None, origin="bottom"))
    frame.append(geo.box("foot", (0.12, 0.12, 0.012), (0.45, -0.46, 0.0), None, origin="bottom"))
    tyres, hubs = [], []
    for s in (-1, 1):
        t = geo.lathe("tyre", [(0.10, -0.045), (0.15, -0.05), (0.168, -0.035), (0.17, 0.0), (0.168, 0.035),
                               (0.15, 0.05), (0.10, 0.045)], segs=24, smooth_angle=50)
        _xf(t, Matrix.Translation((s * 0.62, 0.45, 0.17)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
        h = geo.cylinder("hub", 0.10, 0.07, 16, loc=(0, 0, -0.035), bevel=0.01)
        _xf(h, Matrix.Translation((s * 0.62, 0.45, 0.17)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
        tyres.append(t)
        hubs.append(h)
    # --- motor box under the drum + cable
    motor = geo.box("motor", (0.30, 0.26, 0.24), (-0.05, 0.32, 0.38), None, bevel=0.02, seg=2)
    switch = geo.box("switch", (0.08, 0.05, 0.10), (0.12, 0.17, 0.44), None, bevel=0.01, seg=2)
    cable = geo.tube("cable", [(0.12, 0.2, 0.40), (0.2, 0.35, 0.2), (0.3, 0.5, 0.02), (0.55, 0.75, 0.01),
                               (0.45, 1.0, 0.01), (0.62, 1.1, 0.01)], 0.008, 6)
    label = text2d.graphic(name + "_label", 512, 160, [
        {"rect": (0, 0, 512, 160), "color": (0.95, 0.85, 0.15), "radius": 10},
        {"text": "MEZCLAS PACO", "font": "dejavu_cond_bold", "size": 62, "x": 256, "y": 76, "color": INK},
        {"text": "HM-160  ·  230 V", "font": "dejavu_cond_bold", "size": 36, "x": 256, "y": 24, "color": INK}])

    def splash(nb, st):          # dried concrete splashes on everything
        n, _ = nb.noise(scale=7.0, detail=8, rough=0.7)
        v, _, _ = nb.voronoi(scale=14.0)
        m = nb.mul(nb.mr(n, 0.58, 0.62), nb.mr(v, 0.35, 0.2))
        mats._apply(nb, st, m, (0.55, 0.54, 0.5), 0.95, 0.0, 0.6)
    m_orange = mats.smart(name + "_paint", (0.86, 0.36, 0.03), 0.42, 0.0, var=0.06, var_scale=3.0, micro=0.0003,
                          micro_scale=150.0, layers=[
                              mats.decal(label, mats.vec_plane("X", "Z", -0.16, 0.16, 0.30, 0.40), opacity=0.95,
                                         wear=0.35, wear_scale=40,
                                         mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], 0.205, 0.19)),
                              mats.fade(amount=0.4, z0=0.4, z1=1.3),
                              mats.chips(color=(0.3, 0.29, 0.28), amount=0.4, metal=0.8, scale=8),
                              mats.edge_wear(color=(0.35, 0.34, 0.33), amount=0.6, metal=0.9),
                              mats.rust(amount=0.35, scale=5, tex="rust_coarse_01", tex_scale=0.5,
                                        tint=(0.8, 0.65, 0.55)),
                              mats.custom(splash),
                              mats.dirt(amount=0.7, dist=0.06), mats.grime(height=0.4, amount=0.7),
                              mats.dust(amount=0.6, color=(0.6, 0.58, 0.54))])
    m_inside = mats.smart(name + "_inside", (0.30, 0.29, 0.27), 0.9, 0.0, var=0.25, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=6.0, detail=6)[0], 0.45, 0.6), (0.55, 0.54, 0.5), 0.95,
                        0.0, 0.5), mats.dirt(amount=0.9, dist=0.2)])
    m_frame = mats.painted_metal(name + "_frame", (0.12, 0.14, 0.16), rough=0.5, wear=0.7, rust_amt=0.5,
                                 extra=[mats.custom(splash)])
    m_rubber = mats.smart(name + "_rubber", (0.03, 0.03, 0.03), 0.85, 0.0, layers=[
        mats.dust(amount=0.7, color=(0.5, 0.48, 0.44)), mats.custom(splash)])
    m_cable = mats.smart(name + "_cable", (0.75, 0.42, 0.05), 0.5, 0.0, layers=[mats.dirt(amount=0.6),
                                                                                mats.dust(amount=0.5)])
    # inner faces of the drum get the inside material: split by normal facing toward the axis
    core.set_material(drum, m_orange)
    drum.data.materials.append(m_inside)
    for poly in drum.data.polygons:
        c = poly.center
        loc = M_drum.inverted() @ c
        r = math.hypot(loc.x, loc.y)
        nrm = (M_drum.inverted().to_3x3() @ poly.normal)
        radial = Vector((loc.x, loc.y, 0.0))
        if (r > 1e-4 and nrm.dot(radial.normalized()) < -0.2) or (nrm.z > 0.7 and loc.z < 0.2):
            poly.material_index = 1
    core.set_material(motor, m_orange)
    for o in [gear, yoke, shaft, wheel_rim, knob, switch] + spokes + frame + hubs:
        core.set_material(o, m_frame)
    for o in tyres:
        core.set_material(o, m_rubber)
    core.set_material(cable, m_cable)
    for b in blades:
        core.set_material(b, m_inside)
    drum["texel_weight"] = 1.5
    parts = [drum, gear, yoke, shaft, wheel_rim, knob, motor, switch, cable] + blades + spokes + frame + tyres + hubs
    col = export.col_boxes([((0, 0.0, 0.55), (1.0, 0.95, 1.1)), ((0, 0.45, 0.17), (1.3, 0.35, 0.34))])
    root = kit.standard(name, parts, 1024, "metal", "combat", col=col, lod1_ratio=0.4, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "Site concrete mixer (orange drum tilted 38 deg, A-frame, wheels, handwheel, motor, trailing cable), "
                     "~1.3 x 1.4 x 1.5 m, dried concrete splashes. Fictional brand 'MEZCLAS PACO'."}


# =========================================================================== market stall
FRUIT = {
    "orange": ((0.82, 0.30, 0.012), 0.040, 0.95, 0.40),
    "lemon": ((0.85, 0.70, 0.06), 0.034, 0.85, 0.45),
    "tomato": ((0.65, 0.05, 0.02), 0.038, 0.85, 0.25),
    "apple": ((0.45, 0.62, 0.10), 0.038, 0.92, 0.3),
    "pepper": ((0.62, 0.04, 0.02), 0.040, 1.25, 0.2),
    "potato": ((0.55, 0.42, 0.26), 0.036, 0.8, 0.75),
}


def _fruit_mat(name, kind):
    col, r, sq, rough = FRUIT[kind]
    layers = []
    if kind == "potato":
        layers = [mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=30.0, detail=6)[0], 0.5, 0.62),
                                  (0.38, 0.28, 0.17), 0.85)]
    elif kind in ("orange", "lemon"):
        layers = [mats.custom(lambda nb, st: setattr(st, "h", nb.add(st.h, nb.mul(
            nb.mr(nb.voronoi(scale=160.0)[0], 0.0, 0.3), 0.3))))]
    elif kind == "apple":
        layers = [mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=12.0, detail=4)[0], 0.5, 0.65),
                                  (0.55, 0.12, 0.05), 0.35)]
    return mats.smart(name + "_" + kind, col, rough, 0.0, var=0.18, var_scale=14.0, bevel=0.0, layers=layers)


def _fill_crate(kind, m, rng, cx, cy, cz, rot, tilt, count=(4, 3)):
    """Top layer of fruit in a 0.5 x 0.31 crate + a mound under it. Returns parts (already placed)."""
    col, r, sq, _ = FRUIT[kind]
    out = []
    M = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
    mound = geo.box("mound", (0.46, 0.27, 0.05), (0, 0, 0.17), m, bevel=0.02, seg=2)
    _xf(mound, M)
    out.append(mound)
    nx, ny = count
    for i in range(nx):
        for j in range(ny):
            x = -0.19 + i * (0.38 / max(1, nx - 1)) + rng.uniform(-0.012, 0.012)
            y = -0.09 + j * (0.18 / max(1, ny - 1)) + rng.uniform(-0.012, 0.012)
            rr = r * rng.uniform(0.9, 1.1)
            f = geo.sphere("fruit_" + kind, rr, 7, 5, squash=sq if kind != "pepper" else 1.0)
            if kind == "pepper":
                f.data.transform(Matrix.Scale(1.25, 4, Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)).normalized()))
            if kind == "potato":
                geo.displace_noise(f, 0.006, 40.0, seed=i * 7 + j)
            f.data.transform(Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z"))
            f.data.transform(Matrix.Translation((x, y, 0.21 + rr * 0.6)))
            _xf(f, M)
            f["uv_share"] = "fruit_" + kind
            f["texel_weight"] = 0.5
            out.append(f)
    return out


def price_tag(name, txt, sub):
    return text2d.graphic(name, 256, 160, [
        {"rect": (0, 0, 256, 160), "color": (0.12, 0.12, 0.12)},
        {"text": txt, "font": "dejavu_cond_bold", "size": 64, "x": 128, "y": 64, "color": (0.98, 0.98, 0.95)},
        {"text": sub, "font": "dejavu_cond_bold", "size": 30, "x": 128, "y": 18, "color": (0.98, 0.85, 0.3)}])


@kit.prop("market_stall_01", surface="wood", category="combat",
          render=dict(floor="cobble", views=[dict(az=240, elev=14, margin=1.08)]))
def market_stall_01():
    name = "market_stall_01"
    rng = random.Random(11)
    L, Dp, Ht = 2.4, 1.1, 0.82
    parts = []
    # trestle table: plywood top + 2 folding X-legs
    top = geo.box("top", (L, Dp, 0.025), (0, 0, Ht), None, bevel=0.004, seg=1, origin="bottom")
    legs = []
    for x in (-L / 2 + 0.25, L / 2 - 0.25):
        for s in (-1, 1):
            legs.append(geo.tube("trestle", [(x - 0.03 * s, -Dp / 2 + 0.08, 0.0), (x + 0.03 * s, Dp / 2 - 0.08, Ht)], 0.016, 6))
            legs.append(geo.tube("trestle", [(x - 0.03 * s, Dp / 2 - 0.08, 0.0), (x + 0.03 * s, -Dp / 2 + 0.08, Ht)], 0.016, 6))
        legs.append(geo.tube("tbar", [(x, -Dp / 2 + 0.08, Ht - 0.02), (x, Dp / 2 - 0.08, Ht - 0.02)], 0.014, 6))
    # green "grass" display mat hanging over the front edge
    mat_g = geo.plane("grassmat", L + 0.04, Dp + 0.02, (0, 0, Ht + 0.027), None, nx=1, ny=1)
    front = geo.plane("grassfront", L + 0.04, 0.32, (0, -Dp / 2 - 0.012, Ht + 0.027 - 0.16), None, plane="XZ")
    for v in front.data.vertices:
        v.co.y += 0.008 * math.sin(v.co.x * 9.0)
    # awning: 4 poles + sagging striped canvas + scalloped valance
    poles = []
    Hp_f, Hp_b = 2.15, 2.35
    for x in (-L / 2 - 0.02, L / 2 + 0.02):
        poles.append(geo.tube("pole", [(x, -Dp / 2 - 0.25, 0.0), (x, -Dp / 2 - 0.25, Hp_f)], 0.018, 8))
        poles.append(geo.tube("pole", [(x, Dp / 2 + 0.05, 0.0), (x, Dp / 2 + 0.05, Hp_b)], 0.018, 8))
        poles.append(geo.box("polefoot", (0.16, 0.16, 0.02), (x, -Dp / 2 - 0.25, 0.0), None, origin="bottom"))
        poles.append(geo.box("polefoot", (0.16, 0.16, 0.02), (x, Dp / 2 + 0.05, 0.0), None, origin="bottom"))
    bm = bmesh.new()
    nx, ny = 16, 8
    grid = []
    y0, y1 = -Dp / 2 - 0.35, Dp / 2 + 0.08
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x = -L / 2 - 0.08 + u * (L + 0.16)
            y = y0 + v * (y1 - y0)
            z = Hp_f + 0.02 + v * (Hp_b - Hp_f) - 0.07 * math.sin(u * math.pi) * math.sin(v * math.pi)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new([grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]])
    canopy = core.obj_from_bmesh("canopy", bm)
    core.solidify(canopy, 0.006, offset=0)
    val_pts = []
    nsc = 12
    for i in range(nsc * 6 + 1):
        u = i / (nsc * 6)
        x = -L / 2 - 0.08 + u * (L + 0.16)
        val_pts.append(x)
    bm = bmesh.new()
    tops, bots = [], []
    for x in val_pts:
        k = (x + L / 2 + 0.08) / (L + 0.16) * nsc
        drop = 0.16 + 0.07 * abs(math.sin(k * math.pi))
        tops.append(bm.verts.new((x, y0, Hp_f + 0.02)))
        bots.append(bm.verts.new((x, y0 - 0.004, Hp_f + 0.02 - drop)))
    for i in range(len(val_pts) - 1):
        bm.faces.new([bots[i], bots[i + 1], tops[i + 1], tops[i]])
    valance = core.obj_from_bmesh("valance", bm)
    core.solidify(valance, 0.005, offset=0)
    # crates on the table, tilted toward the customer
    m_wood = mats.smart(name + "_crate", (0.80, 0.68, 0.50), 0.85, 0.0, tex="plywood", tex_mode="tint", tex_scale=1.2,
                        tex_coords="duv", bump_tex=0.3, var=0.15, var_scale=4.0, layers=[
                            mats.edge_wear(color=(0.82, 0.72, 0.55), rough=0.9, metal=0.0, amount=0.3, radius=0.003),
                            mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=10.0, detail=6)[0], 0.58, 0.68),
                                            (0.45, 0.38, 0.28), 0.9, 0.0),
                            mats.dirt(amount=0.7, dist=0.03), mats.dust(amount=0.3)])
    kinds = ["orange", "lemon", "tomato", "apple", "pepper", "potato"]
    fruit_m = {k: _fruit_mat(name, k) for k in kinds}
    crates, fruit = [], []
    tilt = math.radians(12)
    slots = [(-0.82, -0.22), (-0.27, -0.22), (0.27, -0.22), (0.82, -0.22), (-0.55, 0.22), (0.0, 0.22), (0.55, 0.22)]
    order = ["orange", "lemon", "tomato", "apple", "pepper", "orange", "potato"]
    for (cx, cy), kind in zip(slots, order):
        cz = Ht + 0.027 + (0.06 if cy > 0 else 0.0)
        M = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(tilt, 4, "X")
        for p in _crate_parts(m_wood):
            p.data.transform(M)
            crates.append(p)
        fruit += _fill_crate(kind, fruit_m[kind], rng, cx, cy, cz, 0.0, tilt)
    # riser blocks under the back row
    risers = [geo.box("riser", (0.5, 0.3, 0.06), (x, 0.22, Ht + 0.027), None, bevel=0.004, seg=1, origin="bottom")
              for x in (-0.55, 0.0, 0.55)]
    # price tags on sticks
    tags = []
    tag_imgs = []
    prices = [("1,20 €", "NARANJAS KG"), ("1,80 €", "LIMONES KG"), ("2,50 €", "TOMATES KG"), ("1,99 €", "MANZANAS"),
              ("2,90 €", "PIMIENTOS")]
    for k, ((cx, cy), (txt, sub)) in enumerate(zip(slots[:5], prices)):
        img = price_tag(name + "_price%d" % k, txt, sub)
        tag_imgs.append((img, cx))
        stick = geo.tube("stick", [(cx + 0.18, -0.36, Ht + 0.10), (cx + 0.18, -0.36, Ht + 0.36)], 0.003, 4)
        board = geo.box("pricetag", (0.13, 0.004, 0.08), (cx + 0.18, -0.364, Ht + 0.38), None)
        tags += [stick, board]
    # scale on the right corner
    scale_b = geo.box("scale", (0.30, 0.26, 0.10), (L / 2 - 0.22, -0.32, Ht + 0.027), None, bevel=0.02, seg=2,
                      origin="bottom")
    pan = geo.lathe("scalepan", [(0.0, Ht + 0.13), (0.14, Ht + 0.13), (0.15, Ht + 0.15), (0.0, Ht + 0.14)], segs=20)
    _xf(pan, Matrix.Translation((L / 2 - 0.22, -0.32, 0.0)))
    # awning canvas graphic: red/white stripes along Y + name on the valance
    stripes = text2d.graphic(name + "_stripes", 1024, 64, [{"rect": (0, 0, 1024, 64), "color": (0.92, 0.9, 0.84)}] +
                             [{"rect": (i * 128, 0, i * 128 + 64, 64), "color": (0.12, 0.38, 0.2)} for i in range(8)])
    val_txt = text2d.graphic(name + "_val", 1024, 128, [
        {"rect": (0, 0, 1024, 128), "color": (0.95, 0.93, 0.88)},
        {"text": "FRUTAS Y VERDURAS PAQUI", "font": "dejavu_cond_bold", "size": 78, "x": 512, "y": 32,
         "color": (0.1, 0.32, 0.16)}])
    m_canvas = mats.smart(name + "_canvas", (0.9, 0.9, 0.85), 0.85, 0.0, tex="rough_linen", tex_mode="tint",
                          tex_scale=1.5, bump_tex=0.4, layers=[
                              mats.decal(stripes, mats.vec_plane("X", "Y", -L / 2 - 0.08, L / 2 + 0.08, -5, 5), opacity=1.0),
                              mats.decal(val_txt, mats.vec_plane("X", "Z", -0.9, 0.9, Hp_f - 0.205, Hp_f + 0.02),
                                         opacity=0.95, wear=0.2, wear_scale=30,
                                         mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], y0 + 0.001, y0 - 0.003)),
                              mats.fade(amount=0.5, lighten=0.15, desat=0.3, z0=1.9, z1=2.4),
                              mats.streaks(color=(0.3, 0.27, 0.2), amount=0.4),
                              mats.dirt(amount=0.4, dist=0.05), mats.dust(amount=0.3)])
    m_grass = mats.smart(name + "_grass", (0.10, 0.36, 0.10), 0.7, 0.0, var=0.12, micro=0.0015, micro_scale=400.0,
                         layers=[mats.dirt(amount=0.6, dist=0.05), mats.dust(amount=0.25)])
    m_top = mats.smart(name + "_plywood", (0.72, 0.6, 0.44), 0.85, 0.0, tex="plywood", tex_mode="tint",
                       layers=[mats.edge_wear(color=(0.8, 0.7, 0.55), rough=0.9, metal=0.0, amount=0.5),
                               mats.dirt(amount=0.6)])
    m_steel = galv_mat(name + "_steel", rust=0.4)
    m_scale = mats.smart(name + "_scale", (0.85, 0.85, 0.83), 0.35, 0.0, layers=[mats.dirt(amount=0.5)])
    m_pan = mats.smart(name + "_pan", (0.75, 0.75, 0.74), 0.25, 1.0)
    tag_layers = []
    for img, cx in tag_imgs:
        tag_layers.append(mats.decal(img, mats.vec_plane("X", "Z", cx + 0.115, cx + 0.245, Ht + 0.34, Ht + 0.42),
                                     opacity=1.0, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -0.3642, -0.3655)))
    m_tag = mats.smart(name + "_tags", (0.12, 0.12, 0.12), 0.8, 0.0, layers=tag_layers)
    core.set_material(top, m_top)
    for o in legs + poles + [t for t in tags if t.name.startswith("stick")]:
        core.set_material(o, m_steel)
    for o in [t for t in tags if t.name.startswith("pricetag")]:
        core.set_material(o, m_tag)
    for o in (mat_g, front):
        core.set_material(o, m_grass)
    for o in (canopy, valance):
        core.set_material(o, m_canvas)
    for o in risers:
        core.set_material(o, m_wood)
    core.set_material(scale_b, m_scale)
    core.set_material(pan, m_pan)
    canopy["texel_weight"] = 0.8
    valance["texel_weight"] = 1.5
    allp = [top, mat_g, front, canopy, valance, scale_b, pan] + legs + poles + crates + fruit + risers + tags
    col = export.col_boxes([((0, 0, (Ht + 0.3) / 2), (L, Dp, Ht + 0.3))])
    root = kit.standard(name, allp, 1024, "wood", "combat", col=col, lod1_ratio=0.35, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "Street-market fruit & veg stall: trestle table 2.4 x 1.1 m with green display mat, 7 crates of "
                     "fruit (oranges, lemons, tomatoes, apples, peppers, potatoes), price tags, scale, striped awning "
                     "on 4 poles (2.15-2.35 m). COL = table block only (awning is walk-under)."}
