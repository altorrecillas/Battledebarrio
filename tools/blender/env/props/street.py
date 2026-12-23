"""Street furniture: municipal waste containers (1100 l, 4 casters) and a construction skip (cuba)."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils import noise as mnoise

from lib import core, export, geo, kit, mats, text2d

WHITE = (0.93, 0.93, 0.91)
INK = (0.08, 0.08, 0.09)


def rr_ring(w, d, r, z, seg=4, cx=0.0, cy=0.0):
    return [(x + cx, y + cy, z) for (x, y) in geo.rounded_rect_pts(w, d, r, seg)]


# =========================================================================== graphics
def tag_graphic(name, text, fill, outline=(0.03, 0.03, 0.04), w=1024, h=384, size=250, rot=5):
    """Graffiti 'throw-up': rounded bold letters, thick dark outline, light inner highlight, drop shadow."""
    cx, cy = w // 2, 85
    common = {"font": "quicksand_bold", "size": size, "rot": rot, "scale_x": 1.12, "spacing": 0.92}
    items = [dict(common, text=text, x=cx - 12, y=cy - 14, color=(0.0, 0.0, 0.0))]
    for k in range(16):
        a = k * math.tau / 16
        items.append(dict(common, text=text, x=cx + 9 * math.cos(a), y=cy + 9 * math.sin(a), color=outline))
    items.append(dict(common, text=text, x=cx, y=cy, color=fill))
    hl = tuple(min(1.0, c * 0.5 + 0.5) for c in fill)
    items.append(dict(common, text=text, x=cx - 3, y=cy + 5, color=hl, size=size * 0.98))
    items.append(dict(common, text=text, x=cx, y=cy, color=fill, size=size * 0.97))
    return text2d.graphic(name, w, h, items)


def bin_sticker(name, kind, band):
    """Front sticker of a waste container (fictional municipality)."""
    W, H = 640, 480
    title = {"resto": "RESTO", "envases": "ENVASES", "papel": "PAPEL Y CARTÓN"}[kind]
    items = [
        {"rect": (0, 0, W, H), "color": (0.94, 0.94, 0.92), "radius": 28},
        {"rect": (0, H - 120, W, H), "color": band, "radius": 28},
        {"rect": (0, H - 120, W, H - 60), "color": band},
        {"text": title, "font": "dejavu_cond_bold", "size": 84 if len(title) < 10 else 66, "x": W // 2, "y": H - 98,
         "color": WHITE},
        {"text": "AYTO. DE LAS FLORES", "font": "dejavu_cond_bold", "size": 34, "x": W // 2, "y": 22, "color": INK},
    ]
    g = (0.25, 0.25, 0.27)
    if kind == "resto":
        items += [{"poly": [(250, 90), (390, 90), (420, 170), (400, 260), (345, 300), (295, 300), (240, 260), (220, 170)],
                   "color": g},
                  {"poly": [(300, 300), (340, 300), (370, 345), (320, 325), (270, 345)], "color": g}]
    elif kind == "envases":
        items += [{"rect": (150, 90, 230, 250), "color": g, "radius": 18}, {"rect": (172, 250, 208, 320), "color": g},
                  {"rect": (166, 318, 214, 334), "color": g},
                  {"rect": (280, 90, 370, 260), "color": g, "radius": 10}, {"rect": (286, 250, 364, 268), "color": g},
                  {"poly": [(420, 90), (500, 90), (500, 250), (470, 285), (440, 285), (420, 250)], "color": g}]
    else:
        items += [{"rect": (150, 90, 330, 250), "color": g}, {"poly": [(150, 250), (240, 300), (330, 250)], "color": g},
                  {"rect": (370, 90, 500, 290), "color": g}]
        for k in range(6):
            items.append({"rect": (385, 110 + k * 28, 485, 120 + k * 28), "color": (0.94, 0.94, 0.92)})
    return text2d.graphic(name, W, H, items)


# =========================================================================== waste container 1100 l
def _caster(x, y, mat_w, mat_f):
    parts = []
    plate = geo.box("cplate", (0.13, 0.13, 0.012), (x, y, 0.205), mat_f, bevel=0.003, seg=1)
    fork = geo.box("cfork", (0.07, 0.035, 0.085), (x, y, 0.155), mat_f, bevel=0.006, seg=1)
    wheel = geo.cylinder("cwheel", 0.075, 0.045, 18, loc=(0, 0, -0.0225), bevel=0.01)
    wheel.data.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
    wheel.data.transform(Matrix.Translation((x, y + 0.05, 0.075)))
    core.set_material(wheel, mat_w)
    wheel["uv_share"] = "cwheel"
    for p in (plate, fork):
        p["uv_share"] = p.name
    return [plate, fork, wheel]


def build_bin(name, kind, color, lid_color, tag_text, tag_color, seed=1):
    rng = random.Random(seed)
    # body loft (front = -Y)
    rings = []
    prof = [(0.20, 0.0), (0.50, 0.0), (0.503, 0.012), (0.58, 0.012), (0.583, 0.0), (1.20, 0.0), (1.205, 0.035),
            (1.30, 0.035), (1.302, 0.018)]
    for z, out in prof:
        t = (z - 0.20) / 1.10
        w = 1.16 + 0.10 * t + 2 * out
        d = 0.92 + 0.10 * t + 2 * out
        rings.append(rr_ring(w, d, 0.075 + 0.02 * t + out, z, 4))
    body = geo.loft("body", rings, cap_start=True, cap_end=True, smooth_angle=50)
    parts = [body]
    # lid (slightly domed) + front lip + hinges
    lid = geo.box("lid", (1.34, 1.12, 0.05), (0, 0.0, 1.302), None, bevel=0.022, seg=3, origin="bottom")
    for v in lid.data.vertices:
        if v.co.z > 1.33:
            v.co.z += 0.03 * (1 - (2 * v.co.x / 1.34) ** 2) * (1 - (2 * v.co.y / 1.12) ** 2)
    lip = geo.box("liplip", (0.62, 0.05, 0.035), (0, -0.585, 1.318), None, bevel=0.012, seg=2)
    hinges = [geo.cylinder("hinge", 0.025, 0.16, 12, loc=(0, 0, 0), bevel=0.005) for _ in range(2)]
    for h_, xx in zip(hinges, (-0.38, 0.38)):
        h_.data.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
        h_.data.transform(Matrix.Translation((xx - 0.08, 0.57, 1.31)))
    parts += [lid, lip] + hinges
    # front lifting comb + side trunnions
    comb = geo.box("comb", (0.98, 0.07, 0.08), (0, -0.56, 1.13), None, bevel=0.015, seg=2)
    parts.append(comb)
    for s in (1, -1):
        tr = geo.cylinder("trunnion", 0.035, 0.07, 14, bevel=0.006)
        tr.data.transform(Matrix.Rotation(math.pi / 2 * s, 4, "Y"))
        tr.data.transform(Matrix.Translation((s * 0.665, 0.0, 0.98)))
        pl = geo.box("tplate", (0.02, 0.16, 0.16), (s * 0.655, 0.0, 0.98), None, bevel=0.01, seg=2)
        parts += [tr, pl]
    # foot pedal
    ped = geo.box("pedal", (0.26, 0.10, 0.025), (0.30, -0.53, 0.21), None, bevel=0.006, seg=1)
    parts.append(ped)
    if kind == "papel":
        slot = geo.box("slot", (0.72, 0.09, 0.012), (0, -0.18, 1.378), None, bevel=0.004, seg=1)
        parts.append(slot)

    sticker = bin_sticker(name + "_sticker", kind, lid_color)
    tag = tag_graphic(name + "_tag", tag_text, tag_color)
    side = text2d.graphic(name + "_side", 1024, 160, [
        {"text": "LIMPIEZA VIARIA  ·  Nº %04d" % (300 + seed * 47), "font": "dejavu_cond_bold", "size": 88,
         "x": 512, "y": 40, "color": WHITE}])
    plastic_layers = [
        mats.fade(amount=0.5, lighten=0.18, desat=0.3, z0=0.6, z1=1.4),
        mats.decal(sticker, mats.vec_plane("X", "Z", -0.31, 0.31, 0.62, 1.085), opacity=0.97, rough=0.45, wear=0.25,
                   wear_scale=25, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[1], -0.3, -0.4)),
        mats.decal(side, mats.vec_plane("Y", "Z", -0.40, 0.40, 0.90, 1.025), opacity=0.9, rough=0.5, wear=0.35,
                   wear_scale=30, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], 0.4, 0.5)),
        mats.decal(tag, mats.vec_plane("-Y", "Z", -0.47 + rng.uniform(-0.03, 0.03), 0.47, 0.22, 0.575), opacity=0.92,
                   rough=0.4, wear=0.3, wear_scale=40, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], -0.4, -0.5)),
        mats.scratches(color=tuple(min(1, c * 1.6 + 0.12) for c in color), amount=0.55, rough=0.7, metal=0.0, scale=2.0,
                       stretch=(1, 1, 30)),
        mats.chips(color=tuple(c * 0.6 for c in color), amount=0.12, rough=0.8, metal=0.0, scale=12),
        mats.streaks(color=(0.16, 0.14, 0.10), amount=0.75, rough=0.7, top=1.25, top_fade=0.5),
        mats.streaks(color=(0.30, 0.27, 0.20), amount=0.35, rough=0.6, top=0.9, top_fade=0.4, scale=1.6),
        mats.dirt(amount=0.75, dist=0.1, color=(0.09, 0.08, 0.06)),
        mats.grime(height=0.45, amount=0.85, color=(0.15, 0.13, 0.10), scale=5),
        mats.dust(amount=0.45),
    ]
    m_body = mats.smart(name + "_plastic", color, 0.55, 0.0, var=0.06, var_scale=2.0, micro=0.0006, micro_scale=160,
                        bevel=0.006, layers=plastic_layers)
    m_lid = mats.smart(name + "_lid", lid_color, 0.5, 0.0, var=0.06, micro=0.0006, micro_scale=160, bevel=0.006,
                       layers=[mats.fade(amount=0.65, lighten=0.22, desat=0.35, z0=1.2, z1=1.45),
                               mats.scratches(color=tuple(min(1, c * 1.6 + 0.12) for c in lid_color), amount=0.5,
                                              rough=0.7, metal=0.0, scale=2.0),
                               mats.dirt(amount=0.6, dist=0.05), mats.dust(amount=0.7, lo=0.3)])
    m_metal = mats.painted_metal(name + "_metal", (0.10, 0.10, 0.10), rough=0.55, wear=0.6, rust_amt=0.35)
    m_rubber = mats.smart(name + "_rubber", (0.03, 0.03, 0.03), 0.85, 0.0,
                          layers=[mats.dirt(amount=0.8, dist=0.03), mats.dust(amount=0.5)])
    m_slot = mats.smart(name + "_slot", (0.015, 0.015, 0.015), 0.9, 0.0)
    for p in parts:
        nm = p.name.split(".")[0]
        if nm in ("lid", "liplip"):
            core.set_material(p, m_lid)
        elif nm in ("hinge", "trunnion", "tplate", "comb", "pedal"):
            core.set_material(p, m_metal if nm in ("trunnion", "pedal") else m_body)
        elif nm == "slot":
            core.set_material(p, m_slot)
        else:
            core.set_material(p, m_body)
    for (x, y) in ((0.46, 0.34), (-0.46, 0.34), (0.46, -0.34), (-0.46, -0.34)):
        parts += _caster(x, y, m_rubber, m_metal)
    body["texel_weight"] = 1.0
    lid["texel_weight"] = 1.0
    col = export.col_boxes([((0, 0, 0.72), (1.30, 1.10, 1.44))])
    root = kit.standard(name, parts, 1024, "plastic", "street", col=col, lod1_ratio=0.35,
                        bake_kw=dict(ao_dist=0.35), margin=0.003)
    return {"root": root, "collider": "box",
            "notes": f"Municipal 1100 l waste container ({kind}), 4 casters, lid closed. ~1.38 x 1.44 x 1.12 m. "
                     "Front (sticker) faces +Z. COL = box."}


BIN_REND = dict(floor="asphalt", views=[dict(az=215, elev=14, margin=1.1)])


@kit.prop("bin_container_green", surface="plastic", category="street", render=BIN_REND)
def bin_container_green():
    return build_bin("bin_container_green", "resto", (0.035, 0.16, 0.07), (0.03, 0.20, 0.08), "Kosmo",
                     (0.95, 0.35, 0.65), seed=1)


@kit.prop("bin_container_yellow", surface="plastic", category="street", render=BIN_REND)
def bin_container_yellow():
    return build_bin("bin_container_yellow", "envases", (0.78, 0.55, 0.02), (0.80, 0.58, 0.03), "Sapo",
                     (0.15, 0.55, 0.95), seed=2)


@kit.prop("bin_container_blue", surface="plastic", category="street", render=BIN_REND)
def bin_container_blue():
    return build_bin("bin_container_blue", "papel", (0.025, 0.12, 0.40), (0.03, 0.14, 0.45), "Nuke",
                     (0.98, 0.78, 0.10), seed=3)


# =========================================================================== construction skip (cuba)
def build_skip(name="skip_rubble_01", seed=7):
    rng = random.Random(seed)
    Lb, Lt, Wb, Wt, H, z0 = 2.80, 3.86, 1.52, 1.66, 1.12, 0.10
    t = 0.02

    def ring(L, W, z, r=0.04):
        return rr_ring(W, L, r, z, 2)

    outer = geo.loft("shell", [ring(Lb, Wb, z0), ring(Lt, Wt, z0 + H)], cap_start=True, smooth_angle=30)
    inner = geo.loft("shell_in", [ring(Lb - 2 * t, Wb - 2 * t, z0 + t), ring(Lt - 2 * t, Wt - 2 * t, z0 + H)],
                     cap_start=True, smooth_angle=30, flip=True)
    # top rim: square tube around the mouth
    rim_pts = [(x, y, z0 + H + 0.02) for (x, y) in geo.rounded_rect_pts(Wt + 0.03, Lt + 0.03, 0.06, 2)]
    rim = geo.tube("rim", rim_pts, 1.0, 4, closed=True, profile=geo.rounded_rect_pts(0.07, 0.06, 0.012, 1),
                   up_hint=(0, 0, 1))
    parts = [outer, inner, rim]
    # skids
    for s in (1, -1):
        parts.append(geo.box("skid", (0.14, Lb + 0.3, 0.10), (s * 0.48, 0, 0.0), None, bevel=0.01, seg=1,
                             origin="bottom"))
    # vertical ribs on the long sides (follow the flare), trapezoid end ribs
    for s in (1, -1):
        for k in range(6):
            yy = -1.2 + 2.4 * k / 5
            p0 = Vector((s * (Wb / 2 + 0.018), yy * (Lb / 3.0), z0 + 0.02))
            p1 = Vector((s * (Wt / 2 + 0.018), yy * (Lt / 3.0) * 0.98, z0 + H - 0.03))
            rib = geo.tube("rib", [p0, p1], 1.0, 4, profile=geo.rounded_rect_pts(0.05, 0.07, 0.008, 1),
                           up_hint=(s, 0, 0))
            parts.append(rib)
        for xx in (-0.45, 0.45):
            p0 = Vector((xx * (Wb / Wt), s * (Lb / 2 + 0.018), z0 + 0.02))
            p1 = Vector((xx, s * (Lt / 2 + 0.018), z0 + H - 0.03))
            parts.append(geo.tube("rib", [p0, p1], 1.0, 4, profile=geo.rounded_rect_pts(0.07, 0.05, 0.008, 1),
                                  up_hint=(0, s, 0)))
        # lifting trunnions near the ends
        for yy in (-1.25, 1.25):
            tr = geo.cylinder("lug", 0.05, 0.10, 14, bevel=0.01)
            tr.data.transform(Matrix.Rotation(math.pi / 2 * s, 4, "Y"))
            tr.data.transform(Matrix.Translation((s * (Wb / 2 + 0.09), yy, z0 + 0.85)))
            gp = geo.box("lugplate", (0.03, 0.26, 0.24), (s * (Wb / 2 + 0.06), yy, z0 + 0.85), None, bevel=0.01, seg=1)
            parts += [tr, gp]
    # rubble heap inside
    heap = geo.plane("heap", Wt - 0.08, Lt - 0.10, (0, 0, 0), None, nx=24, ny=56)
    for v in heap.data.vertices:
        u, w = v.co.x / ((Wt - 0.08) / 2), v.co.y / ((Lt - 0.1) / 2)
        r = min(1.0, math.sqrt((u * 0.9) ** 2 + (w * 1.0) ** 2))
        hgt = (z0 + 0.86 + 0.42 * (1 - r ** 2) + 0.09 * mnoise.noise(Vector((v.co.x * 2.2, v.co.y * 2.2, 1.3)))
               + 0.035 * mnoise.noise(Vector((v.co.x * 7, v.co.y * 7, 4.1))))
        edge = max(abs(u), abs(w))
        if edge > 0.93:
            hgt = min(hgt, z0 + H - 0.05)
        v.co.z = hgt
    parts.append(heap)
    debris = []
    for k in range(64):
        a, b = rng.uniform(-0.85, 0.85), rng.uniform(-0.88, 0.88)
        x, y = a * (Wt / 2 - 0.12), b * (Lt / 2 - 0.15)
        r = min(1.0, math.sqrt((a * 0.9) ** 2 + b ** 2))
        z = z0 + 0.86 + 0.42 * (1 - r ** 2)
        kind = rng.random()
        if kind < 0.45:   # brick halves
            o = geo.box("brick", (0.115, 0.24 * rng.uniform(0.45, 1.0), 0.07), (0, 0, 0), None, bevel=0.008, seg=1)
            geo.displace_noise(o, 0.006, 12.0, seed=k)
            o["part"] = "brick"
        elif kind < 0.75:   # tile / concrete chunks
            o = geo.box("chunk", (rng.uniform(0.12, 0.3), rng.uniform(0.1, 0.25), rng.uniform(0.03, 0.08)), (0, 0, 0),
                        None, bevel=0.01, seg=1)
            geo.displace_noise(o, 0.015, 8.0, seed=k)
            o["part"] = "chunk"
        elif kind < 0.9:   # plank
            o = geo.box("plank", (0.09, rng.uniform(0.6, 1.2), 0.022), (0, 0, 0), None, bevel=0.004, seg=1)
            o["part"] = "plank"
        else:   # pipe
            o = geo.cylinder("pipe", 0.04, rng.uniform(0.5, 0.9), 10, loc=(0, 0, -0.3), caps=False)
            o.data.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
            o["part"] = "pipe"
        o.data.transform(Matrix.Rotation(rng.uniform(-0.5, 0.5), 4, "X") @ Matrix.Rotation(rng.uniform(-0.5, 0.5), 4, "Y")
                         @ Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z"))
        o.data.transform(Matrix.Translation((x, y, z + 0.01)))
        debris.append(o)
    # cement sack slumped on top
    sack = geo.box("sack", (0.40, 0.62, 0.14), (0.15, 0.6, z0 + 1.30), None, bevel=0.06, seg=3)
    geo.displace_noise(sack, 0.02, 5.0, seed=3)
    sack.data.transform(Matrix.Rotation(0.25, 4, "Z"))
    debris.append(sack)

    stencil = text2d.graphic(name + "_stencil", 1024, 256, [
        {"text": "CONTENEDORES HNOS. ROCA", "font": "dejavu_cond_bold", "size": 96, "x": 512, "y": 130, "color": INK},
        {"text": "Nº 112  ·  ESCOMBROS", "font": "dejavu_cond_bold", "size": 70, "x": 512, "y": 28, "color": INK}])
    chevron = text2d.graphic(name + "_chev", 256, 256, [{"rect": (0, 0, 256, 256), "color": (0.92, 0.92, 0.9)}] + [
        {"poly": [(x0, 0), (x0 + 50, 0), (x0 + 50 + 256, 256), (x0 + 256, 256)], "color": (0.75, 0.04, 0.03)}
        for x0 in range(-256, 256, 100)])
    tag = tag_graphic(name + "_tag", "Rufo", (0.2, 0.85, 0.35))
    ylw = (0.72, 0.47, 0.02)
    paint_layers = [
        mats.fade(amount=0.5, lighten=0.15, desat=0.4, z0=0.4, z1=1.3),
        mats.decal(stencil, mats.vec_plane("Y", "Z", -1.0, 1.0, 0.62, 1.0), opacity=0.9, rough=0.6, wear=0.4,
                   wear_scale=25, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], 0.6, 0.7)),
        mats.decal(tag, mats.vec_plane("-Y", "Z", -1.2, 0.2, 0.22, 0.72), opacity=0.9, rough=0.45, wear=0.35,
                   wear_scale=35, mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], -0.6, -0.7)),
        mats.decal(chevron, mats.vec_plane("X", "Z", 0.35, 0.72, 0.70, 1.07), opacity=0.95, rough=0.35, wear=0.25,
                   wear_scale=30, mask_fn=lambda nb: nb.mul(nb.mr(nb.math("ABSOLUTE", nb.sep(nb.P())[1]), 1.5, 1.6),
                                                            nb.inv(nb.mr(nb.math("ABSOLUTE", nb.sep(nb.P())[0]), 0.73, 0.74)))),
        mats.decal(chevron, mats.vec_plane("X", "Z", -0.72, -0.35, 0.70, 1.07), opacity=0.95, rough=0.35, wear=0.25,
                   wear_scale=30, mask_fn=lambda nb: nb.mul(nb.mr(nb.math("ABSOLUTE", nb.sep(nb.P())[1]), 1.5, 1.6),
                                                            nb.inv(nb.mr(nb.math("ABSOLUTE", nb.sep(nb.P())[0]), 0.73, 0.74)))),
        mats.chips(color=mats.RUST_DARK, amount=0.45, metal=0.3, scale=6, edge_boost=0.8),
        mats.edge_wear(color=(0.35, 0.33, 0.3), amount=0.7, metal=0.8, radius=0.012),
        mats.scratches(color=(0.40, 0.38, 0.35), amount=0.6, scale=1.5, stretch=(1, 1, 25)),
        mats.rust(amount=0.5, scale=3.5, bottom=0.35, edge_boost=0.8, tex="rust_coarse_01", tex_scale=0.5,
                  tint=(0.75, 0.6, 0.5)),
        mats.streaks(color=(0.26, 0.12, 0.05), amount=0.6, top=1.2, top_fade=0.8),
        mats.dirt(amount=0.8, dist=0.12),
        mats.grime(height=0.5, amount=0.8, color=(0.2, 0.17, 0.13)),
        mats.dust(amount=0.7, color=(0.55, 0.52, 0.47)),
    ]
    m_paint = mats.smart(name + "_paint", ylw, 0.55, 0.0, tex="painted_metal_shutter", tex_mode="tint", tex_scale=0.7,
                         bump_tex=0.15, var=0.1, layers=paint_layers, bevel=0.006)
    m_inner = mats.smart(name + "_in", (0.25, 0.16, 0.08), 0.85, 0.3, tex="rust_coarse_01", tex_mode="color",
                         tex_scale=0.5, bump_tex=0.4, layers=[mats.dust(amount=0.8, color=(0.5, 0.47, 0.42), lo=0.2)])
    m_heap = mats.smart(name + "_heap", (0.42, 0.39, 0.35), 0.95, 0.0, tex="worn_rock_natural_01", tex_mode="color",
                        tex_scale=3.0, bump_tex=1.0, var=0.3, var_scale=4.0,
                        layers=[mats.dirt(amount=0.8, dist=0.1, color=(0.15, 0.13, 0.11)),
                                mats.dust(amount=0.8, color=(0.62, 0.59, 0.54), lo=0.2)])
    m_brick = mats.smart(name + "_brick", (0.46, 0.22, 0.13), 0.9, 0.0, var=0.25, micro=0.002, micro_scale=60,
                         layers=[mats.dust(amount=0.9, color=(0.6, 0.56, 0.5), lo=0.1), mats.dirt(amount=0.5)])
    m_chunk = mats.smart(name + "_chunk", (0.58, 0.56, 0.52), 0.9, 0.0, tex="dirty_concrete", tex_mode="color",
                         tex_scale=1.0, bump_tex=0.5, layers=[mats.dust(amount=0.8, lo=0.1)])
    m_wood = mats.smart(name + "_wood", (0.42, 0.32, 0.2), 0.85, 0.0, tex="weathered_planks", tex_mode="color",
                        tex_scale=1.0, layers=[mats.dust(amount=0.8, color=(0.58, 0.55, 0.5), lo=0.1)])
    m_pipe = mats.smart(name + "_pipe", (0.50, 0.20, 0.09), 0.6, 0.0, layers=[mats.dust(amount=0.8, lo=0.1)])
    m_sack = mats.smart(name + "_sack", (0.62, 0.60, 0.55), 0.95, 0.0, tex="hessian_230", tex_mode="tint",
                        tex_scale=2.0, bump_tex=0.5, layers=[mats.dust(amount=0.9, color=(0.7, 0.68, 0.64), lo=0.0)])
    for p in parts:
        nm = p.name.split(".")[0]
        core.set_material(p, {"shell_in": m_inner, "heap": m_heap, "skid": m_inner}.get(nm, m_paint))
    for o in debris:
        core.set_material(o, {"brick": m_brick, "chunk": m_chunk, "plank": m_wood, "pipe": m_pipe}.get(o.get("part"),
                                                                                                    m_sack))
        o["texel_weight"] = 0.6
    outer["texel_weight"] = 1.0
    heap["texel_weight"] = 0.6
    col = export.col_hull([outer], max_faces=40)
    root = kit.standard(name, parts + debris, 1024, "metal", "street", col=col, lod1_ratio=0.3,
                        bake_kw=dict(ao_dist=0.5), margin=0.003)
    return {"root": root, "collider": "mesh",
            "notes": "Steel builder's skip (cuba de escombros) full of rubble, ~3.9 x 1.25 x 1.7 m, reflective "
                     "chevrons at both ends. Long axis = Z. COL = convex hull."}


@kit.prop("skip_rubble_01", surface="metal", category="street",
          render=dict(floor="asphalt", views=[dict(az=225, elev=18, margin=1.06)]))
def skip_rubble_01():
    return build_skip()
