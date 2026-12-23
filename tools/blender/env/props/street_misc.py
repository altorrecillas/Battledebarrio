"""More street furniture: traffic signs, litter bin, manhole cover, glass recycling igloo, phone booth."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils import noise as mnoise

from lib import core, export, geo, kit, mats, text2d
from props.dressing import galv_mat
from props.street import tag_graphic

WHITE = (0.93, 0.93, 0.91)
SIGN_RED = (0.62, 0.035, 0.04)
SIGN_BLUE = (0.03, 0.20, 0.50)
INK = (0.06, 0.06, 0.07)


# =========================================================================== traffic signs
def _poly_px(kind, r):
    """Outline of a sign face in a 512px image (centre 256,256), r = circumradius in px."""
    if kind == "octagon":
        return [(256 + r * math.cos(math.radians(22.5 + 45 * k)), 256 + r * math.sin(math.radians(22.5 + 45 * k)))
                for k in range(8)]
    if kind == "circle":
        return [(256 + r * math.cos(k * math.tau / 64), 256 + r * math.sin(k * math.tau / 64)) for k in range(64)]
    return [(256 + x, 256 + y) for (x, y) in geo.rounded_rect_pts(2 * r, 2 * r, r * 0.12, 6)]


def sign_graphic(name, kind):
    if kind == "stop":
        items = [{"poly": _poly_px("octagon", 256), "color": SIGN_RED},
                 {"poly": _poly_px("octagon", 241), "color": WHITE},
                 {"poly": _poly_px("octagon", 226), "color": SIGN_RED},
                 {"text": "STOP", "font": "dejavu_cond_bold", "size": 178, "x": 256, "y": 194, "color": WHITE,
                  "scale_x": 1.02}]
    elif kind == "no_entry":
        items = [{"poly": _poly_px("circle", 256), "color": WHITE},
                 {"poly": _poly_px("circle", 246), "color": SIGN_RED},
                 {"rect": (70, 206, 442, 306), "color": WHITE}]
    else:  # one way
        items = [{"poly": _poly_px("square", 256), "color": WHITE},
                 {"poly": [(256 + x, 256 + y) for (x, y) in geo.rounded_rect_pts(492, 492, 24, 6)], "color": SIGN_BLUE},
                 {"rect": (220, 70, 292, 330), "color": WHITE},
                 {"poly": [(150, 318), (362, 318), (256, 452)], "color": WHITE}]
    return text2d.graphic(name, 512, 512, items)


def build_sign(name, kind, seed):
    rng = random.Random(seed)
    zc, R = 2.42, 0.30
    yb, th = -0.036, 0.012           # plate back / thickness (plate face toward -Y)
    yf = yb - th
    if kind == "stop":
        poly = [(R * math.cos(math.radians(22.5 + 45 * k)), R * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    elif kind == "no_entry":
        poly = [(R * math.cos(k * math.tau / 40), R * math.sin(k * math.tau / 40)) for k in range(40)]
    else:
        poly = geo.rounded_rect_pts(2 * R, 2 * R, R * 0.12, 4)
    plate = geo.extrude("plate", [(x, z + zc) for (x, z) in poly], th, plane="XZ", offset=yb)
    rim = geo.tube("rim", [(x, yb - th * 0.5, z + zc) for (x, z) in poly], 0.0075, 6, closed=True, smooth_angle=50)
    post = geo.cylinder("post", 0.03, 2.86, 16)
    cap = geo.lathe("cap", [(0.032, 2.85), (0.034, 2.87), (0.026, 2.895), (0.0, 2.9)], segs=16)
    parts = [plate, rim, post, cap]
    for dz in (-0.17, 0.17):
        parts.append(geo.tube("clamp", [(0.036 * math.cos(a), 0.036 * math.sin(a), zc + dz)
                                         for a in [i * math.tau / 16 for i in range(16)]], 0.007, 5, closed=True))
        parts.append(geo.box("clampbar", (0.05, 0.03, 0.03), (0, -0.03, zc + dz), None, bevel=0.004, seg=1))
        parts.append(geo.box("bolt", (0.07, 0.02, 0.014), (0, 0.035, zc + dz), None, bevel=0.003, seg=1))
    face = sign_graphic(name + "_face", kind)
    sticker = text2d.graphic(name + "_sticker", 256, 160, [
        {"rect": (0, 0, 256, 160), "color": (0.95, 0.92, 0.3), "radius": 14},
        {"text": "¡FIESTAS!", "font": "dejavu_cond_bold", "size": 52, "x": 128, "y": 86, "color": INK},
        {"text": "LAS FLORES 2026", "font": "dejavu_cond_bold", "size": 30, "x": 128, "y": 34, "color": INK}])
    tag = tag_graphic(name + "_tag", rng.choice(["Rufo", "Kosmo", "Bulla"]), (0.9, 0.9, 0.92), w=1024, h=384)

    def front(nb):
        return nb.mr(nb.sep(nb.P())[1], yf + 0.0035, yf - 0.0005)

    def back(nb):
        return nb.mr(nb.sep(nb.P())[1], yb - 0.003, yb + 0.0005)
    m_plate = mats.smart(name + "_plate", (0.62, 0.63, 0.62), 0.45, 1.0, tex="metal_plate", tex_mode="tint",
                         tex_scale=1.2, var=0.08, layers=[
                             mats.decal(face, mats.vec_plane("X", "Z", -R, R, zc - R, zc + R), opacity=1.0, rough=0.32,
                                        metal=0.0, mask_fn=front),
                             mats.decal(sticker, mats.vec_plane("X", "Z", 0.10, 0.20, zc - 0.25, zc - 0.187),
                                        opacity=0.95, rough=0.6, metal=0.0, wear=0.35, wear_scale=60, mask_fn=front),
                             mats.decal(tag, mats.vec_plane("-X", "Z", -0.26, 0.26, zc - 0.12, zc + 0.08), opacity=0.92,
                                        rough=0.55, metal=0.0, wear=0.2, wear_scale=30, mask_fn=back),
                             mats.fade(amount=0.25, lighten=0.12, desat=0.2, z0=zc - 0.3, z1=zc + 0.3),
                             mats.scratches(color=(0.75, 0.75, 0.74), amount=0.45, rough=0.4, metal=0.8, scale=4.0,
                                            stretch=(1, 1, 14)),
                             mats.chips(color=(0.55, 0.56, 0.55), amount=0.12, metal=0.9, scale=14),
                             mats.streaks(color=(0.22, 0.2, 0.17), amount=0.45, top=zc + 0.3, top_fade=0.4),
                             mats.dirt(amount=0.6, dist=0.03), mats.dust(amount=0.35)])
    m_post = galv_mat(name + "_post", rust=0.4)
    m_cap = mats.smart(name + "_cap", (0.03, 0.03, 0.03), 0.6, 0.0, layers=[mats.dust(amount=0.5)])
    for p in parts:
        nm = p.name.split(".")[0]
        core.set_material(p, m_plate if nm in ("plate", "rim") else (m_cap if nm == "cap" else m_post))
    plate["texel_weight"] = 2.5
    rim["texel_weight"] = 1.5
    col = export.col_boxes([((0, 0, 1.45), (0.07, 0.07, 2.9))])
    root = kit.standard(name, parts, 512, "metal", "street", col=col, lod1_ratio=0.45, bake_kw=dict(ao_dist=0.1))
    return root


SIGN_RENDER = dict(floor="cobble", views=[dict(az=205, elev=8, margin=1.05),
                                          dict(suffix="_face", az=258, elev=4, target=(0, 0, 2.42), dist=1.9)])


@kit.prop("sign_stop_01", surface="metal", category="street", render=SIGN_RENDER)
def sign_stop_01():
    return {"root": build_sign("sign_stop_01", "stop", 1), "collider": "box",
            "notes": "STOP sign (octagon 0.6 m) on a 2.9 m galvanised post; face toward +Z, sticker on the face, tag on the back."}


@kit.prop("sign_no_entry_01", surface="metal", category="street", render=SIGN_RENDER)
def sign_no_entry_01():
    return {"root": build_sign("sign_no_entry_01", "no_entry", 2), "collider": "box",
            "notes": "No-entry sign (dia 0.6 m) on a 2.9 m galvanised post; face toward +Z."}


@kit.prop("sign_one_way_01", surface="metal", category="street", render=SIGN_RENDER)
def sign_one_way_01():
    return {"root": build_sign("sign_one_way_01", "one_way", 3), "collider": "box",
            "notes": "One-way street sign (blue square 0.6 m, arrow up) on a 2.9 m galvanised post; face toward +Z."}


# =========================================================================== litter bin on a post
@kit.prop("litter_bin_01", surface="metal", category="street",
          render=dict(floor="cobble", views=[dict(az=210, elev=16, margin=1.2)]))
def litter_bin_01():
    name = "litter_bin_01"
    zb, yc = 0.34, -0.235
    prof = [(0.0, zb), (0.17, zb), (0.185, zb + 0.015), (0.19, zb + 0.05), (0.195, zb + 0.52), (0.205, zb + 0.53),
            (0.208, zb + 0.545), (0.2, zb + 0.556), (0.188, zb + 0.55), (0.186, zb + 0.53), (0.181, zb + 0.06),
            (0.17, zb + 0.045), (0.0, zb + 0.045)]
    body = geo.lathe("body", prof, segs=40, smooth_angle=40)
    body.data.transform(Matrix.Translation((0, yc, 0)))
    # black bin-bag folded over the rim
    bag_prof = [(0.183, zb + 0.30), (0.183, zb + 0.54), (0.19, zb + 0.565), (0.211, zb + 0.56), (0.212, zb + 0.53),
                (0.207, zb + 0.44)]
    bag = geo.lathe("bag", bag_prof, segs=40, smooth_angle=70)
    for v in bag.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        if v.co.z < zb + 0.5 and math.hypot(v.co.x, v.co.y) > 0.2:
            v.co.z += 0.05 * mnoise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, 0.0))) + 0.03 * math.sin(a * 7)
        k = 1 + 0.02 * mnoise.noise(v.co * 25.0)
        v.co.x *= k
        v.co.y *= k
    bag.data.transform(Matrix.Translation((0, yc, 0)))
    trash = []
    rng = random.Random(4)
    for k in range(5):
        s = geo.sphere("paper", rng.uniform(0.035, 0.05), 7, 5)
        geo.displace_noise(s, 0.012, 30.0, seed=k)
        s.location = (rng.uniform(-0.09, 0.09), yc + rng.uniform(-0.09, 0.09), zb + 0.47 + rng.uniform(0, 0.04))
        trash.append(s)
    can = geo.cylinder("can", 0.033, 0.115, 12, loc=(0.0, 0.0, 0.0), bevel=0.004)
    can.data.transform(Matrix.Rotation(1.2, 4, "X"))
    can.data.transform(Matrix.Translation((0.06, yc - 0.05, zb + 0.5)))
    post = geo.cylinder("post", 0.03, 1.02, 16)
    cap = geo.lathe("cap", [(0.032, 1.01), (0.034, 1.025), (0.025, 1.05), (0.0, 1.055)], segs=16)
    flange = geo.cylinder("flange", 0.075, 0.012, 20, bevel=0.003)
    bolts = [geo.cylinder("bolt", 0.009, 0.016, 6, loc=(0.052 * math.cos(a), 0.052 * math.sin(a), 0.01))
             for a in [k * math.tau / 4 + 0.785 for k in range(4)]]
    hoop = geo.tube("hoop", [(0.205 * math.cos(a), yc + 0.205 * math.sin(a), zb + 0.40)
                             for a in [i * math.tau / 32 for i in range(32)]], 0.008, 6, closed=True)
    arms = [geo.box("arm", (0.05, 0.06, 0.035), (0, -0.045, zb + 0.40), None, bevel=0.005, seg=1),
            geo.box("arm2", (0.04, 0.05, 0.03), (0, -0.04, zb + 0.12), None, bevel=0.005, seg=1),
            geo.tube("pin", [(-0.215, yc, zb + 0.40), (0.215, yc, zb + 0.40)], 0.011, 8)]
    logo = text2d.graphic(name + "_logo", 512, 256, [
        {"rect": (0, 0, 512, 256), "color": (0.93, 0.92, 0.88), "radius": 20},
        {"circle": (90, 128, 58), "color": (0.85, 0.35, 0.45)}, {"circle": (90, 128, 24), "color": (0.98, 0.8, 0.2)},
        {"text": "LAS FLORES", "font": "dejavu_cond_bold", "size": 66, "x": 320, "y": 132, "color": (0.1, 0.3, 0.18)},
        {"text": "BARRIO LIMPIO", "font": "dejavu_cond_bold", "size": 40, "x": 320, "y": 70, "color": INK}])

    def holes(nb, st):
        x, y, z = nb.sep(nb.P())
        a = nb.math("ARCTAN2", nb.sub(y, yc), x)
        zz = nb.mul(nb.sub(z, zb), 1 / 0.034)
        row = nb.math("FLOOR", zz)
        odd = nb.math("MODULO", row, 2.0)
        u = nb.sub(nb.math("FRACT", nb.add(nb.mul(a, 30 / math.tau), nb.mul(odd, 0.5))), 0.5)
        v = nb.sub(nb.math("FRACT", zz), 0.5)
        d = nb.math("SQRT", nb.add(nb.mul(u, u), nb.mul(v, v)))
        r = nb.math("SQRT", nb.add(nb.mul(x, x), nb.mul(nb.sub(y, yc), nb.sub(y, yc))))
        band = nb.mul(nb.mr(z, zb + 0.07, zb + 0.08), nb.mr(z, zb + 0.47, zb + 0.46))
        logo_hole = nb.inv(nb.mul(nb.mr(a, -2.05, -2.0), nb.mr(a, -1.1, -1.15)))
        m = nb.mul(nb.mul(nb.mr(d, 0.3, 0.24), band), nb.mul(nb.mr(r, 0.188, 0.19), logo_hole))
        mats._apply(nb, st, m, (0.012, 0.012, 0.012), 0.9, 0.0, -1.2)
    m_bin = mats.smart(name + "_paint", (0.07, 0.17, 0.11), 0.45, 0.0, tex="painted_metal_shutter", tex_mode="tint",
                       tex_scale=1.0, bump_tex=0.1, layers=[
                           mats.custom(holes),
                           mats.decal(logo, mats.vec_cyl(-2.0, -1.15, zb + 0.30, zb + 0.43), opacity=0.95, rough=0.5,
                                      wear=0.3, wear_scale=40,
                                      mask_fn=lambda nb: nb.mr(nb.math("SQRT", nb.add(nb.mul(nb.sep(nb.P())[0], nb.sep(nb.P())[0]),
                                                                                       nb.mul(nb.sub(nb.sep(nb.P())[1], yc), nb.sub(nb.sep(nb.P())[1], yc)))), 0.188, 0.19)),
                           mats.chips(color=(0.32, 0.31, 0.3), amount=0.25, metal=0.8, scale=9),
                           mats.edge_wear(color=(0.35, 0.34, 0.33), amount=0.5, metal=0.9),
                           mats.rust(amount=0.3, scale=5, bottom=zb + 0.1, tex="rust_coarse_01", tex_scale=0.5,
                                     tint=(0.8, 0.65, 0.55)),
                           mats.streaks(color=(0.18, 0.12, 0.08), amount=0.5),
                           mats.dirt(amount=0.7, dist=0.05), mats.dust(amount=0.4)])
    m_bag = mats.smart(name + "_bag", (0.012, 0.012, 0.014), 0.3, 0.0, var=0.05, micro=0.001, micro_scale=40,
                       layers=[mats.dust(amount=0.3)])
    m_paper = mats.smart(name + "_paper", (0.85, 0.83, 0.78), 0.9, 0.0, var=0.25, var_scale=20)
    m_can = mats.smart(name + "_can", (0.6, 0.08, 0.06), 0.35, 0.8, layers=[
        mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=40.0)[0], 0.5, 0.55), (0.8, 0.8, 0.8), 0.3, 1.0)])
    m_post = galv_mat(name + "_post", rust=0.35)
    for p in (body, hoop):
        core.set_material(p, m_bin)
    core.set_material(bag, m_bag)
    for p in trash:
        core.set_material(p, m_paper)
    core.set_material(can, m_can)
    for p in [post, cap, flange] + bolts + arms:
        core.set_material(p, m_post)
    body["texel_weight"] = 1.5
    parts = [body, bag, can, post, cap, flange, hoop] + bolts + arms + trash
    col = export.col_boxes([((0, 0, 0.52), (0.07, 0.07, 1.04)), ((0, yc, zb + 0.28), (0.42, 0.42, 0.56))])
    root = kit.standard(name, parts, 1024, "metal", "street", col=col, lod1_ratio=0.4, bake_kw=dict(ao_dist=0.15))
    return {"root": root, "collider": "box",
            "notes": "Perforated steel litter bin (dia 0.4 m) hung on a 1.05 m post, black bag over the rim, some trash. "
                     "Pivot = post base; the bin hangs toward +Z."}


# =========================================================================== manhole cover
def manhole_graphic(name):
    S, c = 1024, 512
    hi = (0.30, 0.29, 0.27)
    items = [{"circle": (c, c, 508), "color": hi, "ring": 26}, {"circle": (c, c, 340), "color": hi, "ring": 16}]
    for ring_r, n, w, h in ((420, 40, 34, 64), (380, 0, 0, 0)):
        for k in range(n):
            a = k * math.tau / n
            ca, sa = math.cos(a), math.sin(a)
            pts = []
            for (dx, dy) in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
                # dx tangential, dy radial
                px = c + (ring_r + dy) * ca - dx * sa
                py = c + (ring_r + dy) * sa + dx * ca
                pts.append((px, py))
            items.append({"poly": pts, "color": hi})
    for i in range(-6, 7):
        for j in range(-6, 7):
            x, y = c + i * 46, c + j * 46
            if (x - c) ** 2 + (y - c) ** 2 > 300 ** 2 or abs(y - c) < 92:
                continue
            items.append({"poly": [(x, y - 17), (x + 17, y), (x, y + 17), (x - 17, y)], "color": hi})
    items += [{"rect": (196, 432, 828, 440), "color": hi}, {"rect": (196, 584, 828, 592), "color": hi},
              {"text": "SANEAMIENTO", "font": "dejavu_cond_bold", "size": 92, "x": c, "y": 516, "color": hi},
              {"text": "LAS FLORES  ·  D400", "font": "dejavu_cond_bold", "size": 50, "x": c, "y": 452, "color": hi}]
    return text2d.graphic(name, S, S, items)


@kit.prop("manhole_cover_01", surface="metal", category="street",
          render=dict(floor="asphalt", views=[dict(az=200, elev=55, margin=1.6)]))
def manhole_cover_01():
    name = "manhole_cover_01"
    R = 0.30
    frame = geo.lathe("frame", [(R + 0.004, 0.009), (R + 0.004, 0.012), (R + 0.06, 0.012), (R + 0.075, 0.006),
                                (R + 0.078, 0.0), (R + 0.004, 0.0)], segs=48, smooth_angle=30)
    cover = geo.lathe("cover", [(0.0, 0.0), (R, 0.0), (R, 0.009), (R - 0.004, 0.0115), (0.0, 0.0115)], segs=48,
                      smooth_angle=30)
    g = manhole_graphic(name + "_relief")

    def is_cover(nb):
        x, y, _ = nb.sep(nb.P())
        return nb.mr(nb.math("SQRT", nb.add(nb.mul(x, x), nb.mul(y, y))), R + 0.002, R - 0.002)
    m = mats.smart(name + "_iron", (0.075, 0.07, 0.065), 0.72, 0.55, var=0.15, var_scale=6.0, micro=0.0006,
                   micro_scale=120.0, layers=[
                       mats.decal(g, mats.vec_plane("X", "Y", -R, R, -R, R), opacity=1.0, rough=0.32, metal=0.95,
                                  dh=1.0, mask_fn=is_cover),
                       mats.mask_layer(lambda nb, st: nb.mul(nb.inv(is_cover(nb)),
                                                             nb.mr(nb.noise(scale=30.0, detail=6)[0], 0.4, 0.6)),
                                       (0.22, 0.21, 0.2), 0.45, 0.9),
                       mats.rust(amount=0.35, scale=8, tex="rust_coarse_01", tex_scale=0.4, edge_boost=0.2,
                                 tint=(0.75, 0.6, 0.5)),
                       mats.dirt(amount=0.9, dist=0.02, color=(0.06, 0.055, 0.05)),
                       mats.mask_layer(lambda nb, st: nb.mr(nb.noise(scale=3.0, detail=6)[0], 0.55, 0.68),
                                       (0.32, 0.30, 0.27), 0.9, 0.0),   # dried mud / asphalt dust
                       mats.dust(amount=0.4, color=(0.35, 0.33, 0.3))])
    for p in (frame, cover):
        core.set_material(p, m)
    cover["texel_weight"] = 3.0
    root = kit.standard(name, [frame, cover], 1024, "metal", "street", col=None, lod1_ratio=0.5,
                        bake_kw=dict(ao_dist=0.05))
    return {"root": root, "collider": None,
            "notes": "Cast-iron sewer manhole cover with frame, dia 0.76 m, 12 mm high (sits on the road, no z-fight). "
                     "No collider."}


# =========================================================================== glass recycling igloo
@kit.prop("igloo_glass_01", surface="plastic", category="street",
          render=dict(floor="asphalt", views=[dict(az=210, elev=12, margin=1.12)]))
def igloo_glass_01():
    name = "igloo_glass_01"
    prof = [(0.0, 0.06), (0.70, 0.06), (0.74, 0.08), (0.77, 0.12), (0.78, 0.22), (0.775, 0.45), (0.75, 0.75),
            (0.69, 1.02), (0.58, 1.26), (0.42, 1.43), (0.22, 1.53), (0.08, 1.565), (0.0, 1.57)]
    shell = geo.lathe("shell", prof, segs=48, smooth_angle=50)
    for v in shell.data.vertices:
        if 0.15 < v.co.z < 1.45:
            a = math.atan2(v.co.y, v.co.x)
            k = 1 + 0.012 * math.cos(a * 12) * min(1.0, (v.co.z - 0.15) / 0.2)
            v.co.x *= k
            v.co.y *= k
    base = geo.lathe("base", [(0.0, 0.0), (0.70, 0.0), (0.72, 0.01), (0.72, 0.07), (0.69, 0.08), (0.0, 0.08)], segs=48)
    # two openings (front -Y and back +Y) with rubber flaps
    parts = [shell, base]
    flaps = []
    for s in (-1, 1):
        zc = 1.05
        rr = 0.665
        tilt = math.radians(38)
        n = Vector((0, s * math.cos(tilt), math.sin(tilt)))
        c = Vector((0, s * rr, zc)) + n * 0.01
        ring = geo.lathe("collar", [(0.12, 0.0), (0.155, 0.0), (0.16, 0.012), (0.15, 0.03), (0.125, 0.032),
                                    (0.118, 0.02)], segs=24, smooth_angle=50)
        flap = geo.cylinder("flap", 0.122, 0.006, 24, loc=(0, 0, 0.012))
        for o in (ring, flap):
            o.data.transform(Matrix.Translation(c) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4())
        parts.append(ring)
        flaps.append(flap)
    hook_base = geo.lathe("hookbase", [(0.0, 1.565), (0.14, 1.565), (0.13, 1.6), (0.06, 1.63), (0.0, 1.635)], segs=20)
    hook = geo.tube("hook", [(0.0, 0.11 * math.cos(a), 1.72 + 0.09 * math.sin(a)) for a in
                             [i * math.tau / 20 for i in range(20)]], 0.018, 8, closed=True)
    stem = geo.cylinder("hookstem", 0.03, 0.06, 10, loc=(0, 0, 1.6))
    parts += [hook_base, hook, stem]
    sticker = text2d.graphic(name + "_sticker", 640, 640, [
        {"circle": (320, 320, 318), "color": (0.95, 0.95, 0.92)},
        {"circle": (320, 320, 300), "color": (0.12, 0.45, 0.2), "ring": 10},
        {"text": "VIDRIO", "font": "dejavu_cond_bold", "size": 120, "x": 320, "y": 400, "color": (0.12, 0.45, 0.2)},
        {"rect": (200, 170, 250, 330), "color": (0.12, 0.45, 0.2), "radius": 14},
        {"rect": (213, 330, 237, 380), "color": (0.12, 0.45, 0.2)},
        {"rect": (290, 170, 350, 300), "color": (0.12, 0.45, 0.2), "radius": 22},
        {"rect": (390, 170, 440, 280), "color": (0.12, 0.45, 0.2), "radius": 10},
        {"rect": (402, 280, 428, 330), "color": (0.12, 0.45, 0.2)},
        {"text": "AYTO. DE LAS FLORES", "font": "dejavu_cond_bold", "size": 40, "x": 320, "y": 96, "color": INK}])
    tag = tag_graphic(name + "_tag", "Nuke", (0.96, 0.85, 0.2))
    m_shell = mats.smart(name + "_grp", (0.06, 0.33, 0.14), 0.5, 0.0, var=0.08, var_scale=2.0, micro=0.0004,
                         micro_scale=40.0, layers=[
                             mats.decal(sticker, mats.vec_cyl(-1.93, -1.21, 0.42, 0.86), opacity=0.95, rough=0.5,
                                        wear=0.3, wear_scale=30),
                             mats.decal(tag, mats.vec_cyl(-0.55, 0.75, 0.25, 0.63), opacity=0.9, rough=0.55, wear=0.25,
                                        wear_scale=25),
                             mats.fade(amount=0.65, lighten=0.22, desat=0.35, z0=0.4, z1=1.5),
                             mats.scratches(color=(0.4, 0.55, 0.42), amount=0.5, rough=0.7, metal=0.0, scale=2.0,
                                            stretch=(1, 1, 10)),
                             mats.streaks(color=(0.12, 0.13, 0.1), amount=0.6, top=1.5, top_fade=0.6),
                             mats.dirt(amount=0.6, dist=0.08), mats.grime(height=0.45, amount=0.85),
                             mats.dust(amount=0.35)])
    m_dark = mats.smart(name + "_rubber", (0.025, 0.025, 0.027), 0.75, 0.0, layers=[mats.dust(amount=0.5)])
    m_flap = mats.smart(name + "_flap", (0.02, 0.02, 0.022), 0.7, 0.0, layers=[mats.custom(
        lambda nb, st: mats._apply(nb, st, nb.mr(nb.math("ABSOLUTE", nb.math("SINE", nb.mul(
            nb.math("ARCTAN2", nb.sep(nb.P())[1], nb.sep(nb.P())[0]), 4.0))), 0.04, 0.0), (0.0, 0.0, 0.0), 0.9, 0.0,
            -1.0))])
    m_steel = galv_mat(name + "_steel", rust=0.5)
    for p in parts:
        nm = p.name.split(".")[0]
        core.set_material(p, m_shell if nm in ("shell", "hookbase") else (m_steel if nm in ("hook", "hookstem")
                                                                           else m_dark))
    for f in flaps:
        core.set_material(f, m_flap)
    shell["texel_weight"] = 1.0
    col = export.col_hull(shell, max_faces=60)
    root = kit.standard(name, parts + flaps, 1024, "plastic", "street", col=col, lod1_ratio=0.4,
                        bake_kw=dict(ao_dist=0.3))
    return {"root": root, "collider": "mesh",
            "notes": "Green fibreglass glass-recycling igloo (dia 1.56 x 1.81 m incl. lifting hook), 'VIDRIO' sticker, tag. "
                     "Good waist-high-plus cover."}


# =========================================================================== phone booth
def phone_face(name):
    W, H = 512, 768
    k = (0.85, 0.86, 0.85)
    items = [{"rect": (0, 0, W, H), "color": (0.55, 0.57, 0.58)},
             {"rect": (60, 520, 452, 700), "color": (0.04, 0.06, 0.07), "radius": 12},       # screen
             {"text": "INSERTE TARJETA", "font": "dejavu_mono_bold", "size": 30, "x": 256, "y": 620,
              "color": (0.45, 0.75, 0.55)},
             {"text": "O MONEDAS", "font": "dejavu_mono_bold", "size": 30, "x": 256, "y": 575,
              "color": (0.45, 0.75, 0.55)},
             {"rect": (330, 430, 460, 470), "color": (0.08, 0.08, 0.08), "radius": 6},         # card slot
             {"rect": (360, 360, 430, 410), "color": (0.08, 0.08, 0.08), "radius": 10},        # coin slot
             {"text": "TELÉFONO PÚBLICO", "font": "dejavu_cond_bold", "size": 34, "x": 256, "y": 722,
              "color": (0.95, 0.95, 0.95)},
             {"rect": (330, 60, 470, 140), "color": (0.12, 0.12, 0.12), "radius": 10},         # coin return
             {"text": "112  EMERGENCIAS", "font": "dejavu_cond_bold", "size": 26, "x": 256, "y": 20,
              "color": (0.85, 0.15, 0.1)}]
    labels = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
    for i, lab in enumerate(labels):
        cx = 100 + (i % 3) * 70
        cy = 440 - (i // 3) * 72
        items.append({"rect": (cx - 28, cy - 28, cx + 28, cy + 28), "color": k, "radius": 8})
        items.append({"text": lab, "font": "dejavu_bold", "size": 34, "x": cx, "y": cy - 13, "color": INK})
    return text2d.graphic(name, W, H, items)


@kit.prop("phone_booth_01", surface="metal", category="street",
          render=dict(floor="cobble", views=[dict(az=205, elev=8, margin=1.08)]))
def phone_booth_01():
    name = "phone_booth_01"
    W, D, Ht = 0.92, 0.68, 2.28
    parts = []
    plinth = geo.box("plinth", (W + 0.04, D, 0.05), (0, 0.0, 0), None, bevel=0.008, seg=1, origin="bottom")
    back = geo.box("back", (W, 0.09, 2.1), (0, D / 2 - 0.045, 0.05), None, bevel=0.012, seg=2, origin="bottom")
    roof = geo.box("roof", (W + 0.06, D + 0.08, 0.07), (0, 0.0, Ht - 0.12), None, bevel=0.015, seg=2, origin="bottom")
    sign = geo.box("signbox", (W - 0.06, 0.05, 0.16), (0, -D / 2 - 0.02, Ht - 0.30), None, bevel=0.01, seg=2,
                   origin="bottom")
    signb = geo.box("signbox", (W - 0.06, 0.05, 0.16), (0, D / 2 + 0.0, Ht - 0.30), None, bevel=0.01, seg=2,
                    origin="bottom")
    unit = geo.box("unit", (0.36, 0.15, 0.56), (0.0, D / 2 - 0.09 - 0.075, 1.05), None, bevel=0.02, seg=3,
                   origin="bottom")
    hood = geo.box("hood", (0.42, 0.20, 0.03), (0.0, D / 2 - 0.09 - 0.10, 1.63), None, bevel=0.01, seg=2)
    shelf = geo.box("shelf", (0.40, 0.18, 0.025), (0.0, D / 2 - 0.09 - 0.09, 0.98), None, bevel=0.008, seg=2)
    handset = geo.box("handset", (0.05, 0.06, 0.22), (-0.205, D / 2 - 0.09 - 0.10, 1.25), None, bevel=0.022, seg=3)
    for v in handset.data.vertices:
        if abs(v.co.z - 1.25) > 0.07:
            v.co.y -= 0.018
    cord = geo.tube("cord", [(-0.205 + 0.012 * math.cos(t * 2.2), D / 2 - 0.09 - 0.10 + 0.012 * math.sin(t * 2.2),
                              1.14 - t * 0.012) for t in range(14)] + [(-0.17, D / 2 - 0.13, 1.08)], 0.004, 5)
    parts += [plinth, back, roof, sign, signb, unit, hood, shelf, handset, cord]
    # side glass wind-breaks with frames
    glass = []
    for s in (-1, 1):
        x = s * (W / 2 - 0.02)
        frame = [(x, D / 2 - 0.09, 0.62), (x, -D / 2 + 0.06, 0.62), (x, -D / 2 + 0.06, Ht - 0.13),
                 (x, D / 2 - 0.09, Ht - 0.13)]
        parts.append(geo.tube("gframe", frame, 0.016, 8, closed=True))
        parts.append(geo.tube("leg", [(x, -D / 2 + 0.06, 0.05), (x, -D / 2 + 0.06, 0.62)], 0.022, 8))
        g = geo.box("glass", (0.012, D - 0.17, Ht - 0.77), (x, -0.015, 0.62 + (Ht - 0.75) / 2), None)
        glass.append(g)
    face = phone_face(name + "_face")
    sign_g = text2d.graphic(name + "_sign", 1024, 192, [
        {"rect": (0, 0, 1024, 192), "color": (0.06, 0.32, 0.55)},
        {"rect": (60, 40, 170, 150), "color": (0.95, 0.95, 0.95), "radius": 22},
        {"rect": (85, 62, 145, 128), "color": (0.06, 0.32, 0.55), "radius": 14},
        {"text": "TELÉFONO", "font": "dejavu_cond_bold", "size": 120, "x": 590, "y": 52, "color": (0.97, 0.97, 0.97)}])
    poster = text2d.graphic(name + "_poster", 512, 256, [
        {"rect": (0, 0, 512, 256), "color": (0.95, 0.85, 0.2)},
        {"text": "CONCIERTO", "font": "dejavu_cond_bold", "size": 72, "x": 256, "y": 150, "color": (0.6, 0.1, 0.25)},
        {"text": "PLAZA DE LAS FLORES · SÁBADO", "font": "dejavu_cond_bold", "size": 30, "x": 256, "y": 70,
         "color": INK}])
    tag = tag_graphic(name + "_tag", "Rufo", (0.4, 0.85, 0.95))
    yfu = D / 2 - 0.09 - 0.15

    def front_of_unit(nb):
        return nb.mr(nb.sep(nb.P())[1], yfu + 0.004, yfu - 0.001)

    def back_face(nb):
        return nb.mr(nb.sep(nb.P())[1], D / 2 - 0.004, D / 2 + 0.0005)
    m_body = mats.smart(name + "_body", (0.42, 0.44, 0.45), 0.4, 0.6, tex="metal_plate", tex_mode="tint",
                        tex_scale=1.0, var=0.06, layers=[
                            mats.decal(face, mats.vec_plane("X", "Z", -0.17, 0.17, 1.07, 1.58), opacity=1.0, rough=0.4,
                                       metal=0.3, mask_fn=front_of_unit),
                            mats.decal(poster, mats.vec_plane("-X", "Z", -0.34, 0.20, 1.0, 1.27), opacity=0.95,
                                       rough=0.7, metal=0.0, wear=0.35, wear_scale=25, mask_fn=back_face),
                            mats.decal(tag, mats.vec_plane("-X", "Z", -0.42, 0.40, 0.25, 0.55), opacity=0.92,
                                       rough=0.55, metal=0.0, wear=0.15, wear_scale=30, mask_fn=back_face),
                            mats.scratches(color=(0.7, 0.7, 0.7), amount=0.5, rough=0.3, metal=1.0, scale=3.0),
                            mats.edge_wear(color=(0.7, 0.7, 0.7), amount=0.4, metal=1.0),
                            mats.streaks(color=(0.2, 0.18, 0.15), amount=0.5),
                            mats.dirt(amount=0.6, dist=0.08), mats.grime(height=0.5, amount=0.7),
                            mats.dust(amount=0.35)])
    m_sign = mats.smart(name + "_signm", (0.06, 0.32, 0.55), 0.4, 0.0, layers=[
        mats.decal(sign_g, mats.vec_plane("X", "Z", -(W - 0.06) / 2, (W - 0.06) / 2, Ht - 0.30, Ht - 0.14), opacity=1.0,
                   mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -D / 2 + 0.01, -D / 2 - 0.02)),
        mats.decal(sign_g, mats.vec_plane("-X", "Z", -(W - 0.06) / 2, (W - 0.06) / 2, Ht - 0.30, Ht - 0.14),
                   opacity=1.0, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], D / 2 - 0.01, D / 2 + 0.02)),
        mats.fade(amount=0.4, z0=1.9, z1=2.3), mats.dirt(amount=0.5), mats.dust(amount=0.3)])
    m_dark = mats.smart(name + "_dark", (0.03, 0.03, 0.035), 0.45, 0.0, layers=[
        mats.scratches(color=(0.2, 0.2, 0.2), amount=0.4, metal=0.0), mats.dust(amount=0.3)])
    m_frame = galv_mat(name + "_frame", rust=0.3)
    m_glass = mats.glass(name + "_glass", (0.08, 0.10, 0.10), alpha=0.35, rough=0.12)
    for p in parts:
        nm = p.name.split(".")[0]
        if nm in ("signbox",):
            core.set_material(p, m_sign)
        elif nm in ("handset", "cord", "hood", "shelf"):
            core.set_material(p, m_dark)
        elif nm in ("gframe", "leg"):
            core.set_material(p, m_frame)
        else:
            core.set_material(p, m_body)
    for g in glass:
        core.set_material(g, m_glass)
    unit["texel_weight"] = 2.0
    back["texel_weight"] = 1.2
    col = export.col_boxes([((0, D / 2 - 0.045, 1.1), (W, 0.09, 2.1)), ((0, 0, Ht - 0.085), (W + 0.06, D + 0.08, 0.07)),
                            ((-(W / 2 - 0.02), -0.015, 1.3), (0.04, D - 0.12, 1.6)),
                            ((W / 2 - 0.02, -0.015, 1.3), (0.04, D - 0.12, 1.6))])
    root = kit.standard(name, parts, 1024, "metal", "street", col=col, lod1_ratio=0.45,
                        extra_parts=glass, bake_kw=dict(ao_dist=0.25))
    return {"root": root, "collider": "box",
            "notes": "Public phone booth (0.98 x 2.28 x 0.76 m): back panel with phone unit, glass side wind-breaks, roof "
                     "with 'TELÉFONO' sign. Open toward +Z. Glass is a separate transparent material."}
