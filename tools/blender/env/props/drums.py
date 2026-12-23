"""Steel oil drums (208 l): painted, worn, dented. Combat dressing."""
import math

from lib import core, export, geo, kit, mats, text2d
from mathutils import Vector

R = 0.286
H = 0.88


def _drum_profile():
    p = [(0.0, 0.012), (0.27, 0.012), (0.283, 0.006), (0.289, 0.0), (0.2965, 0.004), (0.2975, 0.013),
         (0.293, 0.022), (R, 0.032)]
    for zc in (0.293, 0.587):                       # rolling hoops
        p += [(R, zc - 0.022), (R + 0.006, zc - 0.011), (R + 0.0105, zc), (R + 0.006, zc + 0.011), (R, zc + 0.022)]
    p += [(R, H - 0.032), (0.293, H - 0.022), (0.2975, H - 0.013), (0.2965, H - 0.004), (0.289, H),
          (0.283, H - 0.006), (0.27, H - 0.014), (0.0, H - 0.014)]
    return p


def build_drum(name, color, seed=1, rust_amt=0.3, wear=0.55, dents=0.008, stencil=("LUBRICANTES SUR", "208 L")):
    body = geo.lathe(name + "_body", _drum_profile(), segs=36, smooth_angle=50)
    # dents: push the shell inward with smooth noise (not the chimes)
    from mathutils import noise
    off = Vector((seed * 3.1, seed * 1.7, seed * 0.9))
    for v in body.data.vertices:
        r = math.hypot(v.co.x, v.co.y)
        if 0.04 < v.co.z < H - 0.04 and r > 0.2:
            n = noise.noise(v.co * 4.0 + off)
            d = max(0.0, n) * dents * 2.2
            v.co.x -= v.co.x / r * d
            v.co.y -= v.co.y / r * d
    # bungs
    b1 = geo.cylinder(name + "_bung1", 0.034, 0.012, 16, loc=(0.17, 0.02, H - 0.016), bevel=0.003)
    b1h = geo.cylinder(name + "_bung1h", 0.02, 0.008, 6, loc=(0.17, 0.02, H - 0.006), bevel=0.0015)
    b2 = geo.cylinder(name + "_bung2", 0.018, 0.010, 12, loc=(-0.18, -0.06, H - 0.016), bevel=0.002)
    lid_ring = geo.lathe(name + "_ring", [(0.205, H - 0.014), (0.209, H - 0.009), (0.214, H - 0.014)], segs=36)
    parts = [body, b1, b1h, b2, lid_ring]

    stencil_img = None
    if stencil:
        W = (0.92, 0.90, 0.82)
        stencil_img = text2d.graphic(f"{name}_stencil", 512, 256, [
            {"text": stencil[0], "font": "dejavu_cond_bold", "size": 72, "x": 256, "y": 150, "color": W, "spacing": 1.1},
            {"text": stencil[1], "font": "dejavu_cond_bold", "size": 56, "x": 200, "y": 62, "color": W},
            {"poly": [(400, 40), (450, 90), (400, 140), (350, 90)], "color": (0.95, 0.45, 0.05)},
            {"poly": [(400, 54), (436, 90), (400, 126), (364, 90)], "color": (0.08, 0.08, 0.08)},
            {"text": "3", "font": "dejavu_bold", "size": 40, "x": 400, "y": 74, "color": (0.95, 0.45, 0.05)},
        ])

    layers = [
        mats.fade(amount=0.45, z0=0.2, z1=H),
        mats.chips(color=mats.STEEL, amount=0.22, metal=0.8, scale=9),
        mats.scratches(color=(0.45, 0.45, 0.44), amount=0.5, scale=2.5),
        mats.edge_wear(color=(0.5, 0.49, 0.47), amount=wear, metal=0.85, radius=0.01),
        mats.decal(stencil_img, mats.vec_cyl(-2.45, -1.0, 0.36, 0.56), opacity=0.88, rough=0.6, wear=0.3,
                   wear_scale=35) if stencil else None,
        mats.rust(amount=rust_amt, scale=5.0, bottom=0.07, edge_boost=0.6, tex="rust_coarse_01", tex_scale=0.5,
                  tint=(0.75, 0.62, 0.52)),
        mats.streaks(color=(0.24, 0.12, 0.06), amount=0.4, top=H, top_fade=0.7),
        mats.dirt(amount=0.7, dist=0.08),
        mats.grime(height=0.3, amount=0.55, color=(0.17, 0.14, 0.11)),
        mats.dust(amount=0.55),
    ]
    m = mats.smart(name + "_mat", color, 0.45, 0.0, tex="green_metal_rust", tex_mode="tint", tex_scale=1.0,
                   bump_tex=0.08, layers=layers, bevel=0.004, var=0.08)
    for p in parts:
        core.set_material(p, m)
    src = geo.cylinder("colsrc", 0.298, H, 12)
    col = export.col_hull(src)
    core.delete(src)
    root = kit.standard(name, parts, 512, "metal", "combat", col=col, lod1_ratio=0.35,
                        bake_kw=dict(ao_dist=0.25))
    return {"root": root, "notes": "208 l steel drum, 0.6 m dia x 0.88 m. Stackable cover, blocks bullets (thin steel - level agent may choose penetrable)."}


REND = dict(views=[dict(az=235, elev=16, margin=1.15)])


@kit.prop("barrel_oil_01", surface="metal", category="combat", render=REND)
def barrel_oil_01():
    return build_drum("barrel_oil_01", (0.035, 0.11, 0.30), seed=1)


@kit.prop("barrel_oil_02", surface="metal", category="combat", render=REND)
def barrel_oil_02():
    return build_drum("barrel_oil_02", (0.42, 0.06, 0.03), seed=2, rust_amt=0.45, wear=0.7, dents=0.012,
                      stencil=("ACEITE MOTOR", "LOTE 47"))


@kit.prop("barrel_oil_03", surface="metal", category="combat", render=REND)
def barrel_oil_03():
    return build_drum("barrel_oil_03", (0.06, 0.16, 0.07), seed=3, rust_amt=0.55, wear=0.6, stencil=False)
