"""Parked vehicles (original generic designs, invented badges and plates).

car_hatch_01     5-door supermini, early-2000s proportions, plastic wheel covers
car_hatch_02     its 3-door body in worse shape (alloys, roof bars, burnt lacquer, other plate)
car_sedan_01     older three-box saloon (see sedan spec)
car_sedan_02     the same saloon on bare steel wheels, sun-burnt and rusty
van_delivery_01  mid-size panel van with the fictional courier livery "REPARTOS EL RAYO"
van_rural_01     the same van without lettering, dusty, with a roof rack (village streets)
car_offroad_01   short boxy 3-door off-roader of the 80s, a dusty farm hack (village streets)

Every car is one subdivided shell carved with scalar fields (props/_vshell, _vcut, _vbody), plus wheels and
exterior parts (_vparts), a cabin (_vinterior), three baked texture sets (_vmat, _vpipe).
Paint is a separate tintable material (<id>_paint): baked NEUTRAL (near white), baseColorFactor 1, so the
per-instance colour of the map is the colour of the car. The alpha of the base colour of paint texels says how
much paint is left under rust / dust / mud (1 = clean), for engines that want to tint only the paint.

Blender space: front = -Y, driver (LHD) = +X, Z up.
"""
import math

import numpy as np

from lib import kit, mats, text2d
from props import _vbody as vb
from props import _vcut as vc
from props import _vpipe
from props import _vshell as vs
from props._vbody import Spec, f_and, f_param, f_plane, m_box, m_side, sym

L = vs.L
R = vs.ring
COL, RING = vc.COL, vc.RING
X_, Y_, Z_ = (1, 0, 0), (0, 1, 0), (0, 0, 1)

# ids whose new builder is finished (the others keep their published GLB until their phase is delivered)
READY = {"car_hatch_01", "van_delivery_01", "car_sedan_01", "car_hatch_02", "van_rural_01", "car_offroad_01", "car_sedan_02"}

RENDER = dict(floor="asphalt", views=[dict(az=305, elev=11), dict(suffix="_rear", az=55, elev=13),
                                      dict(suffix="_wheel", az=335, elev=3, lens=70, target=(0.9, -1.25, 0.34), dist=1.9)])


# ----------------------------------------------------------------------------- shared bits
def dent(side, y, z, r=0.10, depth=0.006):
    """Shallow dent on a body side (sculpted before the panel lines are cut)."""
    def f(X, N):
        d = np.hypot(X[:, 1] - y, X[:, 2] - z)
        w = np.exp(-(d / r) ** 2) * (np.sign(X[:, 0]) == side) * (np.abs(N[:, 0]) > 0.5)
        return -N * (depth * w)[:, None]
    return f


def badge(name, text, font="sans_bold_italic", w=512, h=96, size=70):
    return text2d.graphic(name, w, h, [{"text": text, "font": font, "size": size, "x": w / 2, "y": h * 0.2,
                                        "color": (0.9, 0.9, 0.9), "spacing": 1.08}])


def badge_layer(img, x0, x1, z0, z1, rear=True, ylim=1.5):
    """Chrome lettering stuck on the paint (rear: read from behind)."""
    from props import _vmat as vm
    vec = mats.vec_plane("-X" if rear else "X", "Z", -x1 if rear else x0, -x0 if rear else x1, z0, z1)

    def mask(nb):
        y = nb.sep(nb.P())[1]
        return nb.mr(y, ylim, ylim + 0.01) if rear else nb.mr(y, -ylim, -ylim - 0.01)
    return vm.masked(mats.decal(img, vec, opacity=1.0, rough=0.16, metal=1.0, dh=0.7, mask_fn=mask))


def sticker(name, lines, bg, fg=(0.95, 0.95, 0.95), w=256, h=128, font="sans_bold", radius=14):
    items = [{"rect": (0, 0, w, h), "color": bg, "radius": radius}]
    n = len(lines)
    for i, (t, s) in enumerate(lines):
        items.append({"text": t, "font": font, "size": s, "x": w / 2, "y": h * (1 - (i + 0.82) / n), "color": fg})
    return text2d.graphic(name, w, h, items)


def glass_decal(img, x0, x1, z0, z1, rear=True, ylim=0.0):
    vec = mats.vec_plane("-X" if rear else "X", "Z", -x1 if rear else x0, -x0 if rear else x1, z0, z1)

    def mask(nb):
        y = nb.sep(nb.P())[1]
        return nb.mr(y, ylim, ylim + 0.01) if rear else nb.mr(y, ylim, ylim - 0.01)
    return dict(img=img, vec=vec, mask=mask)


# ----------------------------------------------------------------------------- car_hatch_01
@_vpipe.cpu_gfx()
def hatch_01(name="car_hatch_01", three_door=False):
    sp = Spec(name=name, hw=0.83, wheel_z=0.290, sill_z=0.19, belt_z=0.95)
    base = L(hw=0.83, yf=-1.865, yr=1.88, axf=0.47, ayf=0.36, nf=2.45, axr=0.40, ayr=0.30, nr=2.6, bowf=0.06, bowr=0.03)
    gh = dict(nf=2.2, nr=2.2)
    sp.rings = [
        R(base.inset(0.12, 0.10, 0.10), [(0, 0.225), (0.15, 0.20), (0.85, 0.20), (1, 0.25)], uv="bottom"),
        R(base.inset(0.022, 0.035, 0.035), [(0, 0.225), (0.12, 0.19), (0.5, 0.185), (0.88, 0.20), (1, 0.255)]),
        R(base.inset(0.004, 0.006, 0.01), [(0, 0.335), (0.5, 0.32), (1, 0.37)]),
        R(base, [(0, 0.50), (0.5, 0.50), (1, 0.56)]),
        R(base.inset(0.004, 0.012, 0.006), [(0, 0.655), (0.3, 0.70), (0.7, 0.735), (1, 0.76)]),
        R(base.inset(0.016, 0.055, 0.022), [(0, 0.745), (0.25, 0.845), (0.5, 0.885), (0.8, 0.925), (1, 0.945)], 0.012),
        R(base.inset(0.045, 0.14, 0.05), [(0, 0.775), (0.25, 0.885), (0.5, 0.915), (0.8, 0.955), (1, 0.985)], 0.02, uv="top"),
        R(base.inset(0.06, 0.50, 0.075).but(axf=0.36, ayf=0.30), [(0, 0.875), (0.3, 0.945), (0.7, 0.985), (1, 1.01)], 0.03, uv="top"),
        R(L(hw=0.758, yf=-0.985, yr=1.80, axf=0.26, ayf=0.26, axr=0.24, ayr=0.20, bowf=0.07, bowr=0.045, **gh),
          [(0, 0.93), (0.35, 0.965), (0.75, 1.00), (1, 1.03)], 0.028),
        R(L(hw=0.70, yf=-0.63, yr=1.66, axf=0.20, ayf=0.24, axr=0.20, ayr=0.17, bowf=0.065, bowr=0.04, **gh),
          [(0, 1.165), (0.5, 1.19), (1, 1.20)], 0.03),
        R(L(hw=0.642, yf=-0.33, yr=1.515, axf=0.16, ayf=0.20, axr=0.16, ayr=0.14, bowf=0.06, bowr=0.035, **gh),
          [(0, 1.375), (0.5, 1.405), (1, 1.385)], 0.028),
        R(L(hw=0.58, yf=-0.17, yr=1.40, axf=0.14, ayf=0.16, axr=0.14, ayr=0.12, bowf=0.05, bowr=0.03, **gh),
          [(0, 1.42), (0.45, 1.445), (1, 1.425)], 0.02, uv="top"),
    ]
    yfw, yrw, ra = -1.22, 1.22, 0.345
    sp.arches = [(yfw, ra), (yrw, ra)]
    sp.flare = (0.010, 0.07)
    sp.sculpt = [dent(1.0, 0.55, 0.62, 0.11, 0.006), dent(-1.0, -0.35, 0.70, 0.09, 0.005), dent(-1.0, 1.50, 0.80, 0.07, 0.004)]
    # ---- glass (cage coordinates: columns 0 front centre .. 24 rear centre, rings 8 cowl .. 10 roof edge)
    gm = m_box(rmin=7.6, rmax=10.4)
    yB, yC = (0.40 if three_door else 0.20), 0.975            # 3-door: one long door, one long fixed side pane
    sw = dict(sc=0.10, sr=0.21, rad=0.035)
    sp.windows = [
        dict(name="ws", f=f_param(-5.45, 5.45, 8.12, 9.9, sc=0.12, sr=0.39, rad=0.05), m=gm, mat="glass_ws"),
        dict(name="rw", f=f_param(18.9, 29.1, 8.15, 9.85, sc=0.10, sr=0.23, rad=0.05), m=gm, mat="glass_rw"),
        dict(name="sf", f=f_and(f_param(6.45, 40, 8.1, 9.86, **sw), f_plane(1, yB - 0.035)), m=gm),
    ]
    if three_door:
        sp.windows.append(dict(name="sq", f=f_and(f_param(-10, 16.3, 8.1, 9.86, **sw), f_plane(1, yB + 0.035, -1.0)), m=gm))
    else:
        sp.windows += [
            dict(name="sr", f=f_and(f_param(-10, 40, 8.1, 9.86, **sw), f_plane(1, yB + 0.035, -1.0), f_plane(1, yC - 0.04)), m=gm),
            dict(name="sq", f=f_and(f_param(-10, 16.3, 8.1, 9.86, **sw), f_plane(1, yC + 0.04, -1.0)), m=gm),
        ]
    # ---- lamps
    sp.lamps = [
        dict(name="head", f=sym(f_and(vc.f_poly([(0.36, 0.62), (0.36, 0.725), (0.70, 0.765), (0.95, 0.80), (0.95, 0.63),
                                                 (0.60, 0.60)], X_, Z_, r=0.03), f_plane(1, -1.47))),
             m=m_box(ymax=-1.2, rmin=2.5, rmax=6.2), mat="lens_clear", axis=(0, -1, 0), depth=0.085),
        dict(name="tail", f=sym(f_and(vc.f_poly([(0.50, 0.76), (0.52, 0.965), (0.95, 0.99), (0.95, 0.74)], X_, Z_, r=0.03),
                                      f_plane(1, 1.60, -1.0))),
             m=m_box(ymin=1.3, rmin=3.0, rmax=6.2), mat="lens_red", axis=(0, 1, 0), depth=0.05),
    ]
    sp.tail_bands = [(0.905, 1.0, (0.80, 0.30, 0.03), 0.72), (0.74, 0.795, (0.82, 0.82, 0.80), 0.55)]
    sp.head_bowls = [(0.61, 0.685, 0.058, 0.045, "clear"), (0.45, 0.675, 0.040, 0.035, "clear")]
    sp.tail_bulbs = [(0.66, 0.95, "amber"), (0.66, 0.85, "red"), (0.66, 0.77, "clear")]
    # ---- regions
    fm = m_box(ymax=-1.5, ny=-0.3)
    side = m_side(0.5, 0.5)
    hy = vc.proj
    sp.handles = [(0.25, 0.80)] if three_door else [(0.05, 0.80), (0.84, 0.83)]
    sp.regions = [
        dict(name="grille", f=vc.f_poly([(-0.30, 0.655), (0.30, 0.655), (0.33, 0.722), (-0.33, 0.722)], X_, Z_, r=0.015),
             m=fm, mat="grille", emboss=(-0.02, 0.002)),
        dict(name="intake", f=vc.f_poly([(-0.44, 0.29), (0.44, 0.29), (0.47, 0.41), (-0.47, 0.41)], X_, Z_, r=0.03),
             m=fm, mat="grille", emboss=(-0.03, 0.003)),
        dict(name="cowl", f=f_param(-5.9, 5.9, 7.80, 8.14, sc=0.12, sr=0.3, rad=0.02), m=m_box(rmin=7.5, rmax=8.3, ymax=-0.6),
             mat="trim", emboss=(-0.006, 0.002)),
        dict(name="rub", f=f_and(lambda X: np.abs(X[:, 2] - 0.515) - 0.017, f_plane(1, -0.74, -1.0), f_plane(1, 0.80), k=0.01),
             m=side, mat="trim", emboss=(0.005, 0.002)),
        dict(name="rub_f", f=f_and(lambda X: np.abs(X[:, 2] - 0.475) - 0.02, f_plane(1, -1.60), k=0.01),
             m=m_box(ymax=-1.5), mat="trim", emboss=(0.004, 0.002)),
        dict(name="rub_r", f=f_and(lambda X: np.abs(X[:, 2] - 0.50) - 0.02, f_plane(1, 1.60, -1.0), k=0.01),
             m=m_box(ymin=1.5), mat="trim", emboss=(0.004, 0.002)),
        dict(name="plate_r", f=lambda X: vc.sdf_rrect(hy(X, X_, Z_), 0.0, 0.765, 0.58, 0.15, 0.02),
             m=m_box(ymin=1.5, ny=0.3), emboss=(-0.008, 0.003)),
    ]
    # ---- panel gaps
    door_f = f_and(lambda X: np.minimum(-(X[:, 1] + 0.79), np.maximum((6.12 - X[:, COL]) * 0.10, 0.93 - X[:, 2])),
                   f_plane(1, yB), f_plane(2, 0.215, -1.0), lambda X: (X[:, RING] - 9.975) * 0.21, k=0.025)
    door_r = f_and(f_plane(1, yB, -1.0), f_plane(1, yC), f_plane(2, 0.215, -1.0), lambda X: (X[:, RING] - 9.975) * 0.21,
                   lambda X: (ra + 0.06) - np.hypot(X[:, 1] - yrw, X[:, 2] - sp.wheel_z), k=0.025)
    sm = m_side(0.4, 0.25, zmin=0.19)
    gate = f_and(lambda X: (18.55 - X[:, COL]) * 0.10, lambda X: np.minimum(np.abs(X[:, 0]) - 0.495, 1.0 - X[:, 2]),
                 lambda X: (X[:, RING] - 10.35) * 0.14, f_plane(2, 0.645, -1.0), k=0.03)
    sp.gaps = [dict(f=door_f, m=sm)] + ([] if three_door else [dict(f=door_r, m=sm)]) + [
        dict(f=f_param(-5.3, 5.3, 5.5, 7.80, sc=0.14, sr=0.35, rad=0.04), m=m_box(rmin=5.2, rmax=7.95, ymax=-0.9)),
        dict(f=gate, m=m_box(ymin=1.2)),
        dict(f=lambda X: X[:, 2] - 0.598, m=m_box(ymax=-1.5, rmin=1.5)),
        dict(f=lambda X: X[:, 2] - 0.645, m=m_box(ymin=1.5, rmin=1.5)),
    ]
    sp.fuel_flap = (1.33, 0.84, -1.0)
    # ---- exterior parts
    sp.mirrors = dict(y=-0.80, z=0.985, mat="trim")
    sp.wipers = [((0.47, -1.02, 0.95), (0.17, -0.95, 1.0), 0.50), ((-0.06, -1.05, 0.95), (-0.35, -0.95, 1.0), 0.46)]
    sp.wiper_sweep = [(0.47, -1.02, 0.56), (-0.06, -1.05, 0.52)]
    sp.rear_wiper = ((0.0, 1.79, 1.06), (0.22, 1.77, 1.10), 0.34)
    sp.rear_sweep = [(0.0, 1.79, 0.40)]
    sp.wipers = sp.wipers + [sp.rear_wiper]
    sp.antenna = (0.0, -0.14, 0.20, 0.5)
    sp.plate_f_z, sp.plate_r_z = 0.545, 0.765
    sp.plate_text = "B47 21KD"
    sp.repeaters = [(-0.93, 0.70)]
    sp.exhaust = (-0.42, 1.865, 0.235)
    sp.paint_layers = [badge_layer(badge(name + "_badge", "Jaral 1.2", w=512, h=96, size=64), 0.20, 0.47, 0.875, 0.925)]
    sp.glass_decals = {
        "glass_rw": [glass_decal(sticker(name + "_st1", [("AUTOS", 30), ("LA PLAZA", 34), ("C/ DEL SOL", 22)], (0.75, 0.08, 0.06)),
                                 -0.50, -0.34, 1.09, 1.17, True, 1.3)],
        "glass_ws": [glass_decal(sticker(name + "_st2", [("REVISIÓN", 40), ("08", 74)], (0.10, 0.42, 0.16), w=160, h=160, radius=80),
                                 -0.50, -0.43, 1.25, 1.32, False, -0.2)],
    }
    # ---- wheels: steel wheel + plastic cover with 7 openings
    sp.wheel = dict(W=0.175, R=0.292, Rr=0.178, x=0.705, yf=yfw, yr=yrw, nuts=4,
                    style=dict(kind="cover", n=7, r0=0.088, r1=0.150, w=0.52, rad=0.011, depth=0.010, rib=0.004))
    sp.tyre_size = "175/65 R14 82T"
    # ---- cabin
    cab = Spec(hwi=0.705, floor_z=0.31, belt_z=0.93, belt_id=7.5, dash_y=-0.60, dash_z=0.935, seat_y=0.02, rear_y=0.86,
               shelf=(1.20, 1.66, 0.995), steer_x=0.36, items=[("jacket", -0.30, 0.84), ("papers", -0.36, 0.0), ("bottle", 0.30, 0.80)])
    r8, r9, r10, r11 = (sp.rings[i]["p"] for i in (8, 9, 10, 11))
    ci = dict(axf=0.10, ayf=0.10, nf=2.4, axr=0.12, ayr=0.12, nr=2.4)
    cab.ids = [3.0, 4.0, 6.0, 7.5, 8.0, 9.0, 10.0, 11.0]
    cab.rings = [
        R(L(hw=0.60, yf=-0.98, yr=1.66, **ci), 0.31, uv="bottom"),
        R(L(hw=0.705, yf=-1.05, yr=1.72, **ci), 0.34),
        R(L(hw=0.725, yf=-1.06, yr=1.75, **ci), 0.62),
        R(L(hw=0.725, yf=-1.05, yr=1.765, **ci), [(0, 0.925), (0.5, 0.95), (1, 1.0)]),
        R(r8.inset(0.034), [(0, 0.93), (0.35, 0.965), (0.75, 1.00), (1, 1.03)], 0.028),
        R(r9.inset(0.03), [(0, 1.165), (0.5, 1.19), (1, 1.20)], 0.03),
        R(r10.inset(0.03), [(0, 1.36), (0.5, 1.39), (1, 1.37)], 0.028),
        R(r11.inset(0.03), [(0, 1.395), (0.45, 1.42), (1, 1.40)], 0.02, uv="top"),
    ]
    sp.cab = cab
    sp.tint = (0.62, 0.06, 0.05)
    return sp


# ----------------------------------------------------------------------------- car_sedan_01
def roof_bars(sp, M, body):
    """Two universal roof bars clamped near the roof edges (black steel bar, plastic feet and end caps)."""
    from props import _vparts as vp
    parts = []
    x = sp.roof_bar_x
    for k, y in enumerate(sp.roof_bars):
        tops = []
        for s in (1.0, -1.0):
            loc, _ = body.ray((s * x, y, 3.0), (0, 0, -1))
            if loc is None:
                continue
            parts.append(vp.rbox(f"{sp.name}_barfoot{k}", (0.06, 0.09, 0.07), 0.016, M["trim"],
                                 loc=(loc.x, y, loc.z + 0.029), levels=1))
            tops.append(loc.z + 0.064)
        if len(tops) == 2:
            z = sum(tops) / 2 + 0.008
            parts.append(vp.rbox(f"{sp.name}_bar{k}", (2 * x + 0.10, 0.042, 0.024), 0.008, M["trim"], loc=(0.0, y, z), levels=0))
            for s in (1.0, -1.0):
                parts.append(vp.rbox(f"{sp.name}_barcap{k}", (0.022, 0.048, 0.030), 0.008, M["rubber"],
                                     loc=(s * (x + 0.05), y, z), levels=0))
    return parts


@_vpipe.cpu_gfx()
def hatch_02(name="car_hatch_02"):
    """Same supermini as car_hatch_01 in its 3-door body and in worse shape: long doors, one fixed side pane,
    alloy wheels from a scrapyard, roof bars, more sun damage, dust and rust, other plate and stickers."""
    sp = hatch_01(name, three_door=True)
    sp.plate_text = "H82 54VN"
    sp.paint_layers = [badge_layer(badge(name + "_badge", "Jaral 1.1", w=512, h=96, size=64), 0.20, 0.47, 0.875, 0.925)]
    sp.glass_decals = {
        "glass_rw": [glass_decal(sticker(name + "_st1", [("PEÑA", 30), ("EL BARRIO", 32), ("1987", 26)], (0.08, 0.20, 0.50)),
                                 0.30, 0.46, 1.09, 1.17, True, 1.3)],
        "glass_ws": [glass_decal(sticker(name + "_st2", [("REVISIÓN", 40), ("11", 74)], (0.72, 0.42, 0.05), w=160, h=160, radius=80),
                                 -0.50, -0.43, 1.25, 1.32, False, -0.2)],
    }
    sp.wheel = dict(sp.wheel, style=dict(kind="alloy", n=5, r0=0.060, r1=0.150, w=0.56, rad=0.014, depth=0.010, rib=0.004,
                                         dish=0.018, cap_r=0.030, pcd=0.050))
    sp.alloy_color = (0.60, 0.61, 0.62)
    sp.sculpt = [dent(-1.0, 0.70, 0.60, 0.13, 0.008), dent(1.0, -0.45, 0.68, 0.09, 0.005), dent(1.0, 1.52, 0.78, 0.08, 0.005)]
    sp.clear_fail = 0.55
    sp.dust, sp.mud, sp.rust = 0.75, 0.7, 0.6
    sp.glass_dust = 0.75
    sp.roof_bars, sp.roof_bar_x = (0.10, 0.98), 0.555
    sp.extra_parts = [roof_bars]
    sp.cab.items = [("papers", 0.30, 0.02), ("bottle", -0.30, 0.82), ("jacket", 0.28, 0.86)]
    sp.tint = (0.80, 0.56, 0.08)
    return sp


def door_front(y0, yB, col_a, z_a, zs=0.215, ring_top=9.975):
    """Front door: y0 (behind the front arch) .. yB; above z_a it reaches forward to cage column col_a (A-pillar)."""
    return f_and(lambda X: np.minimum(-(X[:, 1] - y0), np.maximum((col_a - X[:, COL]) * 0.10, z_a - X[:, 2])),
                 f_plane(1, yB), f_plane(2, zs, -1.0), lambda X: (X[:, RING] - ring_top) * 0.21, k=0.025)


def door_rear(yB, yC, col_c, z_b, arch, wheel_z, zs=0.215, ring_top=9.975, y_top=None):
    """Rear door: yB .. yC below the belt z_b, window frame up to cage column col_c above it, cut by the arch.
    y_top: the frame does not reach behind this y (three-box bodies: the top of the rear wing is above the belt
    too, and without it the outline runs along its shoulder all the way to the tail)."""
    yw, ra = arch
    d = 0.02
    yt = 1e9 if y_top is None else y_top
    return f_and(f_plane(1, yB, -1.0),
                 lambda X: np.minimum(np.maximum(X[:, 2] - (z_b + d), X[:, 1] - yC),
                                      np.maximum(np.maximum((z_b - d) - X[:, 2], (X[:, COL] - col_c) * 0.12),
                                                 X[:, 1] - yt)),
                 f_plane(2, zs, -1.0), lambda X: (X[:, RING] - ring_top) * 0.21,
                 lambda X: (ra + 0.06) - np.hypot(X[:, 1] - yw, X[:, 2] - wheel_z), k=0.025)


@_vpipe.cpu_gfx()
def sedan_01(name="car_sedan_01"):
    """Boxy three-box saloon, late 80s / early 90s proportions: black bumpers, rectangular lamps."""
    sp = Spec(name=name, hw=0.85, wheel_z=0.293, sill_z=0.19, belt_z=0.93)
    base = L(hw=0.85, yf=-2.205, yr=2.21, axf=0.34, ayf=0.22, nf=3.3, axr=0.32, ayr=0.20, nr=3.3, bowf=0.032, bowr=0.022)
    gh = dict(nf=2.5, nr=2.5)
    z8 = [(0, 0.915), (0.35, 0.935), (0.75, 0.96), (1, 0.985)]
    z9 = [(0, 1.14), (0.5, 1.16), (1, 1.165)]
    z10 = [(0, 1.335), (0.5, 1.362), (1, 1.345)]
    z11 = [(0, 1.378), (0.45, 1.398), (1, 1.382)]
    r8 = L(hw=0.768, yf=-1.04, yr=1.33, axf=0.22, ayf=0.20, axr=0.22, ayr=0.20, bowf=0.06, bowr=0.05, **gh)
    r9 = L(hw=0.715, yf=-0.73, yr=1.03, axf=0.18, ayf=0.18, axr=0.18, ayr=0.18, bowf=0.055, bowr=0.045, **gh)
    r10 = L(hw=0.66, yf=-0.45, yr=0.76, axf=0.15, ayf=0.16, axr=0.15, ayr=0.15, bowf=0.05, bowr=0.04, **gh)
    r11 = L(hw=0.60, yf=-0.30, yr=0.62, axf=0.13, ayf=0.13, axr=0.13, ayr=0.12, bowf=0.04, bowr=0.03, **gh)
    sp.rings = [
        R(base.inset(0.12, 0.10, 0.10), [(0, 0.235), (0.15, 0.20), (0.85, 0.20), (1, 0.26)], uv="bottom"),
        R(base.inset(0.02, 0.03, 0.03), [(0, 0.235), (0.12, 0.195), (0.5, 0.19), (0.88, 0.20), (1, 0.265)]),
        R(base.inset(0.004, 0.006, 0.008), [(0, 0.345), (0.5, 0.33), (1, 0.375)]),
        R(base, [(0, 0.50), (0.5, 0.50), (1, 0.545)]),
        R(base.inset(0.003, 0.008, 0.005), [(0, 0.635), (0.3, 0.685), (0.7, 0.71), (1, 0.72)]),
        R(base.inset(0.010, 0.035, 0.018), [(0, 0.725), (0.25, 0.815), (0.5, 0.855), (0.8, 0.885), (1, 0.90)], 0.008),
        R(base.inset(0.032, 0.09, 0.06), [(0, 0.765), (0.25, 0.858), (0.5, 0.89), (0.8, 0.92), (1, 0.945)], 0.016, uv="top"),
        R(base.inset(0.048, 0.52, 0.44).but(axf=0.30, ayf=0.22, axr=0.30, ayr=0.20),
          [(0, 0.862), (0.3, 0.912), (0.7, 0.948), (1, 0.975)], 0.026, uv="top"),
        R(r8, z8, 0.024), R(r9, z9, 0.026), R(r10, z10, 0.026), R(r11, z11, 0.018, uv="top"),
    ]
    yfw, yrw, ra = -1.36, 1.20, 0.35
    sp.arches = [(yfw, ra), (yrw, ra)]
    sp.flare = (0.008, 0.06)
    sp.sculpt = [dent(-1.0, 0.45, 0.66, 0.12, 0.007), dent(1.0, 1.75, 0.74, 0.09, 0.006), dent(1.0, -0.4, 0.60, 0.08, 0.004)]
    # ---- glass
    gm = m_box(rmin=7.6, rmax=10.4)
    yB = 0.06
    sw = dict(sc=0.10, sr=0.21, rad=0.03)
    sp.windows = [
        dict(name="ws", f=f_param(-5.45, 5.45, 8.12, 9.9, sc=0.12, sr=0.39, rad=0.04), m=gm, mat="glass_ws"),
        dict(name="rw", f=f_param(18.6, 29.4, 8.15, 9.85, sc=0.10, sr=0.23, rad=0.04), m=gm, mat="glass_rw"),
        dict(name="sf", f=f_and(f_param(6.45, 40, 8.1, 9.86, **sw), f_plane(1, yB - 0.035)), m=gm),
        dict(name="sr", f=f_and(f_param(-10, 15.55, 8.1, 9.86, **sw), f_plane(1, yB + 0.035, -1.0)), m=gm),
    ]
    # ---- lamps: rectangular, wrapping a little around the corners
    sp.lamps = [
        dict(name="head", f=sym(f_and(vc.f_poly([(0.44, 0.605), (0.44, 0.718), (0.95, 0.718), (0.95, 0.605)], X_, Z_, r=0.012),
                                      f_plane(1, -1.93))),
             m=m_box(ymax=-1.6, rmin=2.5, rmax=6.2), mat="lens_clear", axis=(0, -1, 0), depth=0.085),
        dict(name="tail", f=sym(f_and(vc.f_poly([(0.41, 0.725), (0.41, 0.893), (0.95, 0.893), (0.95, 0.725)], X_, Z_, r=0.012),
                                      f_plane(1, 1.95, -1.0))),
             m=m_box(ymin=1.6, rmin=3.0, rmax=6.2), mat="lens_red", axis=(0, 1, 0), depth=0.05),
    ]
    sp.head_amber = 0.745
    sp.tail_bands = [(0.725, 0.765, (0.80, 0.80, 0.78), 0.55)]
    sp.tail_xbands = [(0.70, 0.95, (0.82, 0.32, 0.03), 0.72)]
    sp.head_bowls = [(0.59, 0.662, 0.052, 0.045, "clear")]
    sp.tail_bulbs = [(0.52, 0.83, "red"), (0.62, 0.83, "red"), (0.76, 0.83, "amber")]
    # ---- regions: unpainted bumpers, grille, mouldings
    side = m_side(0.5, 0.5)
    hy = vc.proj
    sp.handles = [(-0.02, 0.79), (0.92, 0.80)]
    bz, bh = 0.452, 0.098
    sp.regions = [
        dict(name="grille", f=vc.f_poly([(-0.405, 0.612), (0.405, 0.612), (0.405, 0.712), (-0.405, 0.712)], X_, Z_, r=0.01),
             m=m_box(ymax=-1.6, ny=-0.3), mat="grille", emboss=(-0.022, 0.002)),
        dict(name="bumper_f", f=f_and(lambda X: np.abs(X[:, 2] - bz) - bh, f_plane(1, -1.62), k=0.012),
             m=m_box(ymax=-1.5, rmin=1.2, rmax=4.6), mat="bumper", emboss=(0.014, 0.005)),
        dict(name="bumper_r", f=f_and(lambda X: np.abs(X[:, 2] - (bz + 0.03)) - bh, f_plane(1, 1.60, -1.0), k=0.012),
             m=m_box(ymin=1.5, rmin=1.2, rmax=4.6), mat="bumper", emboss=(0.014, 0.005)),
        dict(name="cowl", f=f_param(-5.9, 5.9, 7.80, 8.14, sc=0.12, sr=0.3, rad=0.02), m=m_box(rmin=7.5, rmax=8.3, ymax=-0.6),
             mat="trim", emboss=(-0.006, 0.002)),
        dict(name="rub", f=f_and(lambda X: np.abs(X[:, 2] - 0.50) - 0.026, f_plane(1, -0.985, -1.0), f_plane(1, 0.825), k=0.01),
             m=side, mat="trim", emboss=(0.006, 0.002)),
        dict(name="plate_r", f=lambda X: vc.sdf_rrect(hy(X, X_, Z_), 0.0, 0.808, 0.60, 0.15, 0.012),
             m=m_box(ymin=1.6, ny=0.3), mat="trim", emboss=(-0.008, 0.003)),
    ]
    # ---- panel gaps
    sm = m_side(0.4, 0.25, zmin=0.19)
    # boot lid: the deck and a short lip over the tail, down to the top of the lamps (high sill, as on the saloons
    # of the time). Drawn in cage coordinates like the bonnet: in the rear corner sector the columns run almost
    # parallel to x = const, and a metric side edge crosses them at 1 degree (needle faces, spikes in the inset).
    lid = f_param(18.7, 29.3, 5.2, 7.85, sc=0.14, sr=0.35, rad=0.03)
    sp.gaps = [
        dict(f=door_front(-0.875, yB, 6.12, 0.925), m=sm),
        dict(f=door_rear(yB, 1.12, 15.92, 0.955, (yrw, ra), sp.wheel_z, y_top=1.135), m=sm),
        dict(f=f_param(-5.3, 5.3, 5.5, 7.80, sc=0.14, sr=0.35, rad=0.03), m=m_box(rmin=5.2, rmax=7.95, ymax=-0.9)),
        # the mask must hold every cell the outline crosses (iso_cut only cuts edges with both ends inside it, and
        # an uncut cell whose centre falls in the band turns whole into 'gap': black wedges by the rear screen)
        dict(f=lid, m=m_box(ymin=0.9, rmin=4.9, rmax=8.3)),
    ]
    sp.fuel_flap = (1.66, 0.80, -1.0)
    # ---- exterior parts
    sp.mirrors = dict(y=-0.86, z=0.975, mat="trim")
    sp.wipers = [((0.50, -1.08, 0.94), (0.20, -0.99, 1.0), 0.50), ((-0.03, -1.11, 0.94), (-0.33, -0.99, 1.0), 0.47)]
    sp.wiper_sweep = [(0.50, -1.08, 0.56), (-0.03, -1.11, 0.53)]
    sp.antenna = (0.60, -1.30, 0.30, 0.25)
    sp.plate_f_z, sp.plate_r_z = bz, 0.808
    sp.plate_f_lift = 0.018
    sp.plate_text = "K03 77PX"
    sp.bumper_own = True
    sp.repeaters = [(-1.05, 0.66)]
    sp.exhaust = (0.44, 2.215, 0.24)
    sp.paint_layers = [badge_layer(badge(name + "_badge", "Albor GL", w=512, h=96, size=64), 0.07, 0.34, 0.86, 0.905, True, 1.9)]
    sp.glass_decals = {
        "glass_rw": [glass_decal(sticker(name + "_st1", [("TALLERES", 30), ("EL CRUCE", 34)], (0.08, 0.16, 0.42)),
                                 0.30, 0.46, 1.06, 1.14, True, 0.9)],
    }
    sp.wheel = dict(W=0.185, R=0.297, Rr=0.178, x=0.715, yf=yfw, yr=yrw, nuts=4,
                    style=dict(kind="cover", n=12, r0=0.112, r1=0.152, w=0.5, rad=0.007, depth=0.010, rib=0.003, cap_r=0.034))
    sp.tyre_size = "185/65 R14 86H"
    sp.hubcap_color = (0.60, 0.61, 0.62)
    sp.clear_fail = 0.45
    sp.dust, sp.mud, sp.rust = 0.6, 0.6, 0.5
    # ---- cabin
    cab = Spec(hwi=0.72, floor_z=0.31, belt_z=0.92, belt_id=7.5, dash_y=-0.66, dash_z=0.915, seat_y=-0.06, rear_y=0.50,
               shelf=(0.86, 1.22, 0.925), steer_x=0.37, items=[("sunshade", 0.0), ("box", 0.30, 0.46), ("papers", -0.37, -0.08)])
    ci = dict(axf=0.10, ayf=0.10, nf=2.4, axr=0.12, ayr=0.12, nr=2.4)
    cab.ids = [3.0, 4.0, 6.0, 7.5, 8.0, 9.0, 10.0, 11.0]
    lower = lambda z: [(t, v - 0.02) for (t, v) in z]
    cab.rings = [
        R(L(hw=0.62, yf=-1.02, yr=1.10, **ci), 0.31, uv="bottom"),
        R(L(hw=0.72, yf=-1.10, yr=1.20, **ci), 0.34),
        R(L(hw=0.74, yf=-1.11, yr=1.24, **ci), 0.62),
        R(L(hw=0.74, yf=-1.10, yr=1.25, **ci), [(0, 0.90), (0.5, 0.92), (1, 0.93)]),
        R(r8.inset(0.034, 0.034, 0.075), [(0, 0.915), (0.35, 0.935), (0.75, 0.948), (1, 0.948)], 0.012),
        R(r9.inset(0.03), z9, 0.026),
        R(r10.inset(0.03), lower(z10), 0.026),
        R(r11.inset(0.03), lower(z11), 0.018, uv="top"),
    ]
    sp.cab = cab
    sp.seat_color = (0.20, 0.17, 0.13)
    sp.seat_tex = "waffle_pique_cotton"
    sp.dash_color = (0.06, 0.055, 0.05)
    sp.tint = (0.75, 0.6, 0.35)
    return sp


@_vpipe.cpu_gfx()
def sedan_02(name="car_sedan_02"):
    """The same saloon after twenty years in the sun: bare black steel wheels (no covers), burnt lacquer, more rust and
    dust, other plate, badge and stickers, a blanket of dust on the glass."""
    sp = sedan_01(name)
    sp.plate_text = "T61 08RM"
    sp.paint_layers = [badge_layer(badge(name + "_badge", "Albor 1.7 D", w=512, h=96, size=60), 0.07, 0.36, 0.86, 0.905, True, 1.9)]
    sp.glass_decals = {
        "glass_rw": [glass_decal(sticker(name + "_st1", [("RADIO", 30), ("LEVANTE", 36), ("98.4 FM", 26)], (0.80, 0.42, 0.04)),
                                 -0.47, -0.31, 1.06, 1.14, True, 0.9)],
    }
    sp.wheel = dict(sp.wheel, style=dict(kind="alloy", mat="hubcap", n=10, r0=0.100, r1=0.132, w=0.42, rad=0.012, depth=0.006,
                                         rib=0.0, dish=0.022, cap_r=0.036, pcd=0.050))
    sp.hubcap_color = (0.05, 0.05, 0.055)
    sp.sculpt = [dent(1.0, 0.50, 0.64, 0.13, 0.008), dent(-1.0, 1.70, 0.72, 0.10, 0.006), dent(-1.0, -0.5, 0.62, 0.08, 0.005)]
    sp.clear_fail = 0.75
    sp.dust, sp.mud, sp.rust = 0.85, 0.7, 0.75
    sp.glass_dust = 0.8
    sp.cab.items = [("jacket", 0.30, 0.50), ("bottle", -0.28, 0.48), ("papers", -0.37, -0.08)]
    sp.seat_color = (0.13, 0.14, 0.17)
    sp.seat_tex = "cotton_jersey"
    sp.tint = (0.12, 0.20, 0.36)
    return sp


# ----------------------------------------------------------------------------- van_delivery_01
RAYO = (0.93, 0.66, 0.03)          # livery yellow
INK = (0.02, 0.02, 0.022)
BOLT = [(70, 272), (176, 272), (126, 162), (192, 162), (72, 14), (106, 128), (44, 128)]


def vinyl_layer(img, x0, x1, z0, z1, rear=True, ylim=1.5):
    """Cut-vinyl lettering stuck on the paint (dark, so it survives any body tint)."""
    from props import _vmat as vm
    vec = mats.vec_plane("-X" if rear else "X", "Z", -x1 if rear else x0, -x0 if rear else x1, z0, z1)

    def mask(nb):
        y = nb.sep(nb.P())[1]
        return nb.mr(y, ylim, ylim + 0.01) if rear else nb.mr(y, -ylim, -ylim - 0.01)
    return vm.masked(mats.decal(img, vec, opacity=1.0, rough=0.42, metal=0.0, wear=0.25, wear_scale=40, mask_fn=mask))


def livery_rayo(sp, M):
    """Fictional courier 'REPARTOS EL RAYO': yellow vinyl band with black lettering on both sides. It is its own
    untinted material (region 'livery'), so it keeps its colours whatever the body colour of the instance."""
    n = sp.name
    W, H = 2048, 286
    items = [{"poly": BOLT, "color": INK},
             {"text": "REPARTOS EL RAYO", "font": "sans_bold_italic", "size": 158, "x": 1125, "y": 112, "color": INK, "spacing": 1.02},
             {"text": "PAQUETERÍA  ·  MUDANZAS  ·  PORTES", "font": "sans_bold", "size": 56, "x": 1125, "y": 30, "color": INK,
              "spacing": 1.1},
             {"rect": (0, 0, W, 9), "color": INK}, {"rect": (0, H - 9, W, H), "color": INK}]
    img = text2d.graphic(n + "_livery", W, H, items)
    y0, y1, z0, z1 = sp.livery_box
    left = mats.decal(img, mats.vec_plane("Y", "Z", y0, y1, z0, z1), opacity=1.0, rough=0.4,
                      mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], 0.0, 0.01))
    right = mats.decal(img, mats.vec_plane("-Y", "Z", -y1, -y0, z0, z1), opacity=1.0, rough=0.4,
                       mask_fn=lambda nb: nb.mr(nb.sep(nb.P())[0], 0.0, -0.01))
    M["livery"] = mats.smart(n + "_livery", RAYO, 0.34, 0.0, var=0.03, bevel=0.0, layers=[
        left, right, mats.fade(amount=0.25, lighten=0.05, desat=0.15, z0=0.6, z1=1.8),
        mats.scratches(color=(0.78, 0.74, 0.62), amount=0.3, rough=0.6, metal=0.0, stretch=(1, 0.2, 20), scale=3),
        mats.dirt(amount=0.5, dist=0.03, color=(0.10, 0.085, 0.07)), mats.dust(amount=0.35)])


def van_mirrors(sp, M, body):
    """Tall door mirrors on two arms."""
    from lib import geo
    from props import _vparts as vp
    parts = []
    y, z = sp.vmirror
    for s in (1.0, -1.0):
        x0 = body.side_x(y, z, s)
        hx = x0 + 0.185
        tg = "L" if s > 0 else "R"
        parts.append(vp.rbox(f"{sp.name}_vmir{tg}", (0.085, 0.13, 0.27), 0.03, M["trim"], loc=(s * hx, y, z), levels=1))
        g = geo.plane(f"{sp.name}_vmirg{tg}", 0.062, 0.235, (s * hx, y + 0.0665, z), M["mirror"], plane="XZ")
        if g.data.polygons[0].normal.y < 0:
            g.data.flip_normals()
        parts.append(g)
        for dz in (-0.085, 0.085):
            parts.append(vp.tube(f"{sp.name}_vmira{tg}", [(s * (x0 - 0.015), y - 0.03, z + dz * 0.8), (s * (hx - 0.02), y - 0.01, z + dz)],
                                 0.011, 6, M["trim"]))
    return parts


def van_rear_bits(sp, M, body):
    """Barn-door hinges and the handle of the right-hand leaf."""
    from props import _vparts as vp
    parts = []
    for s in (1.0, -1.0):
        for z in sp.hinge_z:
            loc, _ = body.ray((s * sp.hinge_x, 4.0, z), (0, -1, 0))
            if loc is not None:
                parts.append(vp.rbox(f"{sp.name}_hinge", (0.05, 0.024, 0.085), 0.008, M["trim"], loc=(loc.x, loc.y + 0.008, loc.z), levels=0))
    loc, _ = body.ray((-0.105, 4.0, 1.07), (0, -1, 0))
    if loc is not None:
        parts.append(vp.rbox(sp.name + "_rhandle", (0.14, 0.032, 0.045), 0.012, M["trim"], loc=(loc.x, loc.y + 0.012, loc.z), levels=0))
    return parts


@_vpipe.cpu_gfx()
def van_01(name="van_delivery_01", livery=True):
    """Mid-size panel van, semi-bonnet, late-90s proportions: sliding door on the kerb (right) side, barn doors,
    unpainted bumpers, steel wheels. Invented courier livery."""
    sp = Spec(name=name, hw=0.975, wheel_z=0.335, sill_z=0.235, belt_z=1.24)
    base = L(hw=0.975, yf=-2.445, yr=2.475, axf=0.30, ayf=0.26, nf=2.8, axr=0.12, ayr=0.10, nr=3.4, bowf=0.045, bowr=0.012)
    gh = dict(nf=2.4, nr=3.4)
    z8 = [(0, 1.15), (0.22, 1.222), (0.6, 1.235), (1, 1.24)]
    z9 = [(0, 1.60), (0.3, 1.615), (1, 1.62)]
    z10 = [(0, 1.955), (0.3, 1.985), (1, 1.985)]
    z11 = [(0, 2.035), (0.3, 2.058), (1, 2.052)]
    r8 = L(hw=0.963, yf=-1.97, yr=2.467, axf=0.24, ayf=0.22, axr=0.11, ayr=0.09, bowf=0.07, bowr=0.012, **gh)
    r9 = L(hw=0.943, yf=-1.63, yr=2.455, axf=0.21, ayf=0.20, axr=0.11, ayr=0.09, bowf=0.065, bowr=0.012, **gh)
    r10 = L(hw=0.895, yf=-1.37, yr=2.435, axf=0.18, ayf=0.17, axr=0.11, ayr=0.09, bowf=0.06, bowr=0.012, **gh)
    r11 = L(hw=0.80, yf=-1.23, yr=2.37, axf=0.15, ayf=0.14, axr=0.10, ayr=0.08, bowf=0.05, bowr=0.01, **gh)
    sp.rings = [
        R(base.inset(0.12, 0.10, 0.10), [(0, 0.28), (0.12, 0.25), (0.88, 0.25), (1, 0.30)], uv="bottom"),
        R(base.inset(0.022, 0.035, 0.03), [(0, 0.28), (0.10, 0.24), (0.5, 0.235), (0.9, 0.245), (1, 0.305)]),
        R(base.inset(0.004, 0.006, 0.006), [(0, 0.385), (0.5, 0.375), (1, 0.41)]),
        R(base, [(0, 0.56), (0.5, 0.56), (1, 0.59)]),
        R(base.inset(0.002, 0.010, 0.003), [(0, 0.775), (0.25, 0.80), (0.6, 0.812), (1, 0.82)]),
        R(base.inset(0.004, 0.045, 0.004), [(0, 0.955), (0.2, 1.0), (0.6, 1.012), (1, 1.02)], 0.006),
        R(base.inset(0.008, 0.165, 0.005), [(0, 1.025), (0.2, 1.08), (0.6, 1.092), (1, 1.10)], 0.012),
        R(base.inset(0.012, 0.365, 0.006).but(axf=0.27, ayf=0.22), [(0, 1.095), (0.2, 1.155), (0.6, 1.165), (1, 1.17)], 0.018),
        R(r8, z8, 0.02), R(r9, z9, 0.02), R(r10, z10, 0.022), R(r11, z11, 0.024, uv="top"),
    ]
    yfw, yrw, ra = -1.60, 1.36, 0.405
    sp.arches = [(yfw, ra), (yrw, ra)]
    sp.flare = (0.008, 0.06)
    sp.sculpt = [dent(1.0, 0.95, 0.84, 0.17, 0.008), dent(-1.0, 2.0, 0.86, 0.10, 0.006), dent(-1.0, -0.15, 0.50, 0.09, 0.005)]
    # ---- glass: cab only + two small panes in the barn doors
    gm = m_box(rmin=7.6, rmax=10.4)
    yB = -0.80
    sw = dict(sc=0.10, sr=0.38, rad=0.04)
    sp.windows = [
        dict(name="ws", f=f_param(-5.55, 5.55, 8.12, 9.9, sc=0.12, sr=0.45, rad=0.06), m=gm, mat="glass_ws"),
        dict(name="sf", f=f_and(f_param(6.5, 40, 8.14, 9.82, **sw), f_plane(1, yB - 0.05)), m=gm),
        dict(name="rw", f=f_param(20.75, 23.3, 8.75, 9.72, sc=0.2, sr=0.38, rad=0.035), m=m_box(rmin=8.3, rmax=10.0, ymin=2.2),
             mat="glass_rw"),
    ]
    # ---- lamps
    sp.lamps = [
        dict(name="head", f=sym(f_and(vc.f_poly([(0.50, 0.78), (0.50, 0.925), (0.99, 0.94), (0.99, 0.78)], X_, Z_, r=0.018),
                                      f_plane(1, -2.225))),
             m=m_box(ymax=-2.0, rmin=3.6, rmax=5.4), mat="lens_clear", axis=(0, -1, 0), depth=0.09),
        dict(name="tail", f=sym(f_and(vc.f_poly([(0.815, 0.80), (0.815, 1.20), (0.99, 1.20), (0.99, 0.80)], X_, Z_, r=0.018),
                                      f_plane(1, 2.385, -1.0))),
             m=m_box(ymin=2.2, rmin=3.5, rmax=7.8), mat="lens_red", axis=(0, 1, 0), depth=0.05),
    ]
    sp.head_amber = 0.83
    sp.tail_bands = [(1.075, 1.21, (0.80, 0.30, 0.03), 0.72), (0.79, 0.895, (0.82, 0.82, 0.80), 0.55)]
    sp.head_bowls = [(0.655, 0.855, 0.062, 0.05, "clear")]
    sp.tail_bulbs = [(0.895, 1.14, "amber"), (0.895, 0.985, "red"), (0.895, 0.845, "clear")]
    # ---- regions: unpainted bumpers, grille, mouldings, pressed panels, the vinyl band
    side = m_side(0.5, 0.5)
    hy = vc.proj
    sp.handles = [(-0.93, 1.06), (-0.60, 1.06, -1)]        # cab doors (both sides), sliding door (kerb side only)
    bz, bh = 0.47, 0.115
    fm = m_box(ymax=-2.0, ny=-0.3)
    sp.livery_box = (-0.60, 2.12, 1.30, 1.68)
    ly0, ly1, lz0, lz1 = sp.livery_box
    sp.regions = [
        dict(name="grille", f=vc.f_poly([(-0.455, 0.79), (0.455, 0.79), (0.455, 0.918), (-0.455, 0.918)], X_, Z_, r=0.012),
             m=fm, mat="grille", emboss=(-0.022, 0.002)),
        dict(name="bumper_f", f=f_and(lambda X: np.abs(X[:, 2] - bz) - bh, f_plane(1, -1.99), k=0.012),
             m=m_box(ymax=-1.9, rmin=1.2, rmax=4.2), mat="bumper", emboss=(0.014, 0.005)),
        dict(name="bumper_r", f=f_and(lambda X: np.abs(X[:, 2] - (bz + 0.02)) - bh, f_plane(1, 2.315, -1.0), k=0.012),
             m=m_box(ymin=2.2, rmin=1.2, rmax=4.2), mat="bumper", emboss=(0.014, 0.005)),
        dict(name="cowl", f=f_param(-5.9, 5.9, 7.80, 8.14, sc=0.12, sr=0.3, rad=0.02), m=m_box(rmin=7.5, rmax=8.3, ymax=-1.5),
             mat="trim", emboss=(-0.006, 0.002)),
        dict(name="rub", f=f_and(lambda X: np.abs(X[:, 2] - 0.63) - 0.028, f_plane(1, -1.12, -1.0), f_plane(1, 0.88), k=0.01),
             m=side, mat="trim", emboss=(0.006, 0.002)),
        dict(name="rub2", f=f_and(lambda X: np.abs(X[:, 2] - 0.63) - 0.028, f_plane(1, 1.84, -1.0), f_plane(1, 2.36), k=0.01),
             m=side, mat="trim", emboss=(0.006, 0.002)),
        dict(name="rail", f=lambda X: vc.sdf_rrect(hy(X, Y_, Z_), 1.10, 1.115, 1.40, 0.03, 0.012),
             m=m_box(xmax=0.0, absx=False, nx=0.5), mat="gap", emboss=(-0.012, 0.0)),
        dict(name="livery", f=f_and(lambda X: np.abs(X[:, 2] - (lz0 + lz1) / 2) - (lz1 - lz0) / 2, f_plane(1, ly0, -1.0),
                                    f_plane(1, ly1), k=0.0), m=side, mat="livery"),
        dict(name="press", f=lambda X: np.minimum(vc.sdf_rrect(hy(X, Y_, Z_), -0.19, 0.90, 1.00, 0.34, 0.04),
                                                  vc.sdf_rrect(hy(X, Y_, Z_), 1.36, 0.985, 1.80, 0.17, 0.04)),
             m=side, emboss=(-0.0035, 0.008)),
        dict(name="swage", f=f_and(lambda X: np.abs(X[:, 2] - 1.168) - 0.011, f_plane(1, -0.70, -1.0), f_plane(1, 2.30), k=0.006),
             m=side, emboss=(0.003, 0.004)),
    ]
    sp.extra_mats = [livery_rayo]
    if not livery:                       # plain van: no vinyl band, no lettering
        sp.regions = [r for r in sp.regions if r["name"] != "livery"]
        sp.extra_mats = []
    # ---- panel gaps
    top = 9.93
    sm = m_side(0.4, 0.25, zmin=0.22)
    cab_door = f_and(door_front(-1.84, yB, 6.2, 1.20, zs=0.265, ring_top=top),
                     lambda X: (ra + 0.055) - np.hypot(X[:, 1] - yfw, X[:, 2] - sp.wheel_z), k=0.025)
    slide = f_and(f_plane(1, yB + 0.06, -1.0), f_plane(1, 0.36), f_plane(2, 0.265, -1.0), lambda X: (X[:, RING] - top) * 0.3, k=0.03)
    rear_out = f_and(lambda X: np.abs(X[:, 0]) - 0.785, f_plane(2, 0.635, -1.0), lambda X: (X[:, RING] - top) * 0.3, k=0.03)
    rear_mid = lambda X: np.maximum(np.abs(X[:, 0]), np.maximum(0.635 - X[:, 2], (X[:, RING] - top) * 0.3))
    sp.gaps = [
        dict(f=cab_door, m=sm),
        dict(f=slide, m=m_box(xmax=0.0, absx=False, nx=0.25, zmin=0.22)),
        dict(f=f_param(-5.35, 5.35, 5.45, 7.80, sc=0.14, sr=0.2, rad=0.035), m=m_box(rmin=5.2, rmax=7.95, ymax=-1.6)),
        dict(f=rear_out, m=m_box(ymin=2.3, ny=0.3)),
        dict(f=rear_mid, m=m_box(ymin=2.3, ny=0.3)),
    ]
    sp.fuel_flap = (-0.50, 0.47, 1.0)
    # ---- exterior parts
    sp.vmirror = (-1.62, 1.46)
    sp.hinge_x, sp.hinge_z = 0.795, (0.705, 1.32, 1.85)
    sp.extra_parts = [van_mirrors, van_rear_bits]
    sp.wipers = [((0.52, -2.0, 1.17), (0.20, -1.93, 1.23), 0.55), ((-0.08, -2.04, 1.17), (-0.40, -1.93, 1.23), 0.52)]
    sp.wiper_sweep = [(0.52, -2.0, 0.62), (-0.08, -2.04, 0.58)]
    sp.antenna = (0.80, -1.93, 0.45, 0.35)
    sp.plate_f_z, sp.plate_r_z = bz, bz + 0.02
    sp.plate_f_lift = sp.plate_r_lift = 0.018
    sp.plate_text = "R62 08TM"
    sp.bumper_own = True
    sp.repeaters = [(-1.95, 0.86)]
    sp.exhaust = (-0.55, 2.48, 0.27)
    logo = text2d.graphic(name + "_rearlogo", 640, 150, [
        {"poly": [(x * 0.5, y * 0.5 + 4) for (x, y) in BOLT], "color": INK},
        {"text": "EL RAYO", "font": "sans_bold_italic", "size": 118, "x": 372, "y": 30, "color": INK, "spacing": 1.02}])
    sp.paint_layers = [
        vinyl_layer(logo, -0.70, -0.13, 1.285, 1.42, True, 2.3),
        badge_layer(badge(name + "_badge", "Trajín 2.5D", w=512, h=96, size=60), 0.30, 0.60, 0.70, 0.756, True, 2.3),
    ]
    if not livery:
        sp.paint_layers = sp.paint_layers[1:]
    sp.glass_decals = {
        "glass_rw": [glass_decal(sticker(name + "_st1", [("REVISIÓN", 40), ("09", 74)], (0.72, 0.10, 0.08), w=160, h=160, radius=80),
                                 0.50, 0.59, 1.56, 1.65, True, 2.3)],
        "glass_ws": [glass_decal(sticker(name + "_st2", [("ZONA", 44), ("CARGA", 44)], (0.10, 0.25, 0.55), w=200, h=128),
                                 -0.62, -0.50, 1.30, 1.377, False, -1.2)],
    }
    # ---- wheels: painted steel wheels with ventilation holes
    sp.wheel = dict(W=0.195, R=0.335, Rr=0.195, x=0.835, yf=yfw, yr=yrw, nuts=5,
                    style=dict(kind="alloy", mat="hubcap", n=8, r0=0.108, r1=0.148, w=0.40, rad=0.016, depth=0.006, rib=0.0,
                               dish=0.026, cap_r=0.042, pcd=0.072))
    sp.tyre_size = "195/70 R15C 104R"
    sp.hubcap_color = (0.46, 0.47, 0.48)
    sp.clear_fail = 0.3
    sp.dust, sp.mud, sp.rust = 0.65, 0.7, 0.45
    # ---- cab + load bay (one inner shell; a bulkhead behind the seats, parcels in the back)
    cab = Spec(hwi=0.90, floor_z=0.44, belt_z=1.22, belt_id=7.5, dash_y=-1.50, dash_z=1.185, seat_y=-1.02, rear_y=None,
               shelf=None, steer_x=0.42, steer_tilt=38.0, seat_h=0.20, seat_w=0.52, mirror_y=-1.36,
               items=[("bulkhead", -0.42, 1.93), ("papers", -0.42, -1.04), ("stack", 0.45, 2.05, 3, (0.50, 0.42, 0.40)),
                      ("stack", -0.40, 1.95, 4, (0.45, 0.40, 0.34)), ("stack", 0.05, 1.45, 2, (0.60, 0.45, 0.42))])
    ci = dict(axf=0.10, ayf=0.10, nf=2.4, axr=0.08, ayr=0.08, nr=2.6)
    cab.ids = [3.0, 4.0, 6.0, 7.5, 8.0, 9.0, 10.0, 11.0]
    lower = lambda z: [(t, v - 0.02) for (t, v) in z]
    cab.rings = [
        R(L(hw=0.80, yf=-1.86, yr=2.36, **ci), 0.44, uv="bottom"),
        R(L(hw=0.90, yf=-1.93, yr=2.41, **ci), 0.47),
        R(L(hw=0.925, yf=-1.95, yr=2.43, **ci), 0.85),
        R(L(hw=0.93, yf=-1.95, yr=2.44, **ci), [(0, 1.13), (0.22, 1.20), (0.6, 1.21), (1, 1.215)]),
        R(r8.inset(0.034), z8, 0.02),
        R(r9.inset(0.03), z9, 0.02),
        R(r10.inset(0.03), lower(z10), 0.022),
        R(r11.inset(0.03), lower(z11), 0.024, uv="top"),
    ]
    sp.cab = cab
    sp.seat_color = (0.17, 0.18, 0.20)
    sp.tint = (0.90, 0.90, 0.88)
    return sp


def roof_rack(sp, M, body):
    """Tubular work rack on the roof gutters: two side rails, cross bars and a short stop at the front."""
    from props import _vparts as vp
    parts = []
    x, (y0, y1), n = sp.rack_x, sp.rack_y, sp.rack_bars
    zs = []
    for k in range(n):
        y = y0 + (y1 - y0) * k / (n - 1)
        top = []
        for s in (1.0, -1.0):
            loc, _ = body.ray((s * x, y, 4.0), (0, 0, -1))
            if loc is None:
                continue
            parts.append(vp.rbox(f"{sp.name}_rackfoot{k}", (0.05, 0.07, 0.085), 0.014, M["trim"], loc=(loc.x, y, loc.z + 0.036),
                                 levels=0))
            top.append(loc.z + 0.085)
        if len(top) == 2:
            z = sum(top) / 2
            zs.append(z)
            parts.append(vp.tube(f"{sp.name}_rackbar{k}", [(-x - 0.03, y, z), (x + 0.03, y, z)], 0.014, 8, M["trim"]))
    if zs:
        z = max(zs) + 0.012
        for s in (1.0, -1.0):
            parts.append(vp.tube(f"{sp.name}_rackrail", [(s * (x + 0.02), y0 - 0.06, z), (s * (x + 0.02), y1 + 0.06, z)], 0.014, 8,
                                 M["trim"]))
        parts.append(vp.tube(f"{sp.name}_rackstop", [(-x, y0 - 0.06, z + 0.03), (x, y0 - 0.06, z + 0.03)], 0.012, 8, M["trim"]))
    return parts


@_vpipe.cpu_gfx()
def van_rural(name="van_rural_01"):
    """The same panel van as van_delivery_01 without any lettering, as it ends up in a mountain village: a coat of
    track dust all over, dried mud behind the wheels, rust, burnt lacquer, a tubular roof rack, other plate."""
    sp = van_01(name, livery=False)
    sp.plate_text = "M35 92HC"
    sp.paint_layers = [badge_layer(badge(name + "_badge", "Trajín 2.5D", w=512, h=96, size=60), 0.30, 0.60, 0.70, 0.756, True, 2.3)]
    sp.glass_decals = {
        "glass_rw": [glass_decal(sticker(name + "_st1", [("REVISIÓN", 40), ("05", 74)], (0.10, 0.42, 0.16), w=160, h=160, radius=80),
                                 0.50, 0.59, 1.56, 1.65, True, 2.3)],
    }
    sp.sculpt = [dent(-1.0, 0.70, 0.80, 0.20, 0.010), dent(1.0, 1.80, 0.86, 0.13, 0.008), dent(1.0, -0.20, 0.52, 0.09, 0.005)]
    sp.clear_fail = 0.6
    sp.dust, sp.mud, sp.rust = 1.0, 1.0, 0.75
    sp.dust_coat = 0.62          # as published. To try next: 1.0 with sp.dust_coat_color = (0.55, 0.46, 0.33)
    sp.film_top = 0.95
    sp.glass_dust = 1.0
    sp.hubcap_color = (0.30, 0.29, 0.27)
    sp.rack_x, sp.rack_y, sp.rack_bars = 0.76, (-0.75, 2.05), 4
    sp.extra_parts = list(sp.extra_parts) + [roof_rack]
    sp.cab.items = [("bulkhead", -0.42, 1.93), ("papers", -0.42, -1.04), ("jacket", 0.40, -1.02),
                    ("stack", 0.40, 2.0, 2, (0.55, 0.45, 0.30)), ("stack", -0.42, 1.7, 1, (0.50, 0.40, 0.32))]
    sp.tint = (0.86, 0.84, 0.78)
    return sp


# ----------------------------------------------------------------------------- car_offroad_01
def spare_cover(sp, M, body):
    """Spare wheel under a black vinyl cover, on its carrier on the back door."""
    from mathutils import Matrix
    from props import _vparts as vp
    x, z, R_, W_ = sp.spare
    loc, _ = body.ray((x, 4.0, z), (0, -1, 0))
    if loc is None:
        return []
    prof = [(0.0, R_ * 0.55), (0.03, R_ - 0.03), (0.06, R_), (W_ - 0.03, R_), (W_, R_ - 0.035), (W_ + 0.012, R_ * 0.5),
            (W_ + 0.012, 0.0)]
    cov = vp.lathe_x(sp.name + "_spare", prof, 40, M["rubber"], u_ref=R_, smooth=50)
    cov.data.transform(Matrix.Translation((x, loc.y + 0.05, z)) @ Matrix.Rotation(math.radians(90), 4, "Z"))
    arm = vp.rbox(sp.name + "_sparearm", (0.22, 0.08, 0.22), 0.02, M["trim"], loc=(x, loc.y + 0.03, z), levels=0)
    return [cov, arm]


@_vpipe.cpu_gfx()
def offroad_01(name="car_offroad_01"):
    """Short, boxy 3-door off-roader of the 80s: upright screen, flat bonnet, high sills, tall tyres on white steel
    wheels, the spare under a vinyl cover on the side-hinged back door. A farm hack: track dust, dried mud, rust."""
    sp = Spec(name=name, hw=0.82, wheel_z=0.365, sill_z=0.42, belt_z=1.12)
    base = L(hw=0.82, yf=-1.86, yr=1.84, axf=0.15, ayf=0.13, nf=3.0, axr=0.11, ayr=0.09, nr=3.4, bowf=0.02, bowr=0.01)
    gh = dict(nf=2.6, nr=3.2)
    z8 = [(0, 1.10), (0.3, 1.115), (1, 1.12)]
    z9 = [(0, 1.42), (0.5, 1.43), (1, 1.43)]
    z10 = [(0, 1.725), (0.4, 1.745), (1, 1.74)]
    z11 = [(0, 1.775), (0.4, 1.80), (1, 1.79)]
    r8 = L(hw=0.80, yf=-0.70, yr=1.832, axf=0.13, ayf=0.11, axr=0.10, ayr=0.08, bowf=0.035, bowr=0.01, **gh)
    r9 = L(hw=0.775, yf=-0.615, yr=1.822, axf=0.12, ayf=0.10, axr=0.10, ayr=0.08, bowf=0.03, bowr=0.01, **gh)
    r10 = L(hw=0.745, yf=-0.53, yr=1.808, axf=0.11, ayf=0.10, axr=0.10, ayr=0.08, bowf=0.03, bowr=0.01, **gh)
    r11 = L(hw=0.665, yf=-0.44, yr=1.74, axf=0.10, ayf=0.09, axr=0.09, ayr=0.07, bowf=0.025, bowr=0.01, **gh)
    sp.rings = [
        R(base.inset(0.12, 0.10, 0.10), [(0, 0.45), (0.12, 0.42), (0.88, 0.42), (1, 0.46)], uv="bottom"),
        R(base.inset(0.02, 0.03, 0.03), [(0, 0.45), (0.10, 0.41), (0.5, 0.405), (0.9, 0.415), (1, 0.465)]),
        R(base.inset(0.004, 0.006, 0.006), [(0, 0.535), (0.5, 0.525), (1, 0.55)]),
        R(base, [(0, 0.70), (0.5, 0.70), (1, 0.72)]),
        R(base.inset(0.002, 0.006, 0.003), [(0, 0.88), (0.5, 0.89), (1, 0.90)]),
        R(base.inset(0.004, 0.012, 0.004), [(0, 1.005), (0.25, 1.03), (0.6, 1.04), (1, 1.045)], 0.004),
        R(base.inset(0.014, 0.07, 0.006), [(0, 1.05), (0.25, 1.075), (0.6, 1.085), (1, 1.09)], 0.010, uv="top"),
        R(base.inset(0.03, 0.58, 0.008).but(axf=0.14, ayf=0.12), [(0, 1.075), (0.25, 1.095), (0.6, 1.10), (1, 1.105)], 0.016,
          uv="top"),
        R(r8, z8, 0.014), R(r9, z9, 0.016), R(r10, z10, 0.02), R(r11, z11, 0.022, uv="top"),
    ]
    yfw, yrw, ra = -1.17, 1.10, 0.43
    sp.arches = [(yfw, ra), (yrw, ra)]
    sp.flare = (0.018, 0.09)
    sp.sculpt = [dent(1.0, 0.35, 0.80, 0.16, 0.010), dent(-1.0, 1.55, 0.95, 0.11, 0.008), dent(-1.0, -0.3, 0.75, 0.09, 0.006)]
    # ---- glass: upright screen, door glass, long fixed side pane, small back window above the spare
    gm = m_box(rmin=7.6, rmax=10.4)
    yB = 0.33
    sw = dict(sc=0.10, sr=0.31, rad=0.035)
    sp.windows = [
        dict(name="ws", f=f_param(-5.35, 5.35, 8.14, 9.88, sc=0.12, sr=0.31, rad=0.04), m=gm, mat="glass_ws"),
        dict(name="rw", f=f_param(19.3, 28.7, 8.45, 9.84, sc=0.10, sr=0.31, rad=0.04), m=gm, mat="glass_rw"),
        dict(name="sf", f=f_and(f_param(6.5, 40, 8.14, 9.84, **sw), f_plane(1, yB - 0.04)), m=gm),
        dict(name="sq", f=f_and(f_param(-10, 17.3, 8.14, 9.84, **sw), f_plane(1, yB + 0.04, -1.0)), m=gm),
    ]
    # ---- lamps: rectangular units beside the grille, upright tail lamps
    sp.lamps = [
        dict(name="head", f=sym(f_and(vc.f_poly([(0.42, 0.835), (0.42, 0.985), (0.73, 0.985), (0.73, 0.835)], X_, Z_, r=0.02),
                                      f_plane(1, -1.66))),
             m=m_box(ymax=-1.55, rmin=3.2, rmax=5.2), mat="lens_clear", axis=(0, -1, 0), depth=0.08),
        dict(name="tail", f=sym(f_and(vc.f_poly([(0.61, 0.80), (0.61, 1.02), (0.78, 1.02), (0.78, 0.80)], X_, Z_, r=0.015),
                                      f_plane(1, 1.68, -1.0))),
             m=m_box(ymin=1.6, rmin=3.2, rmax=5.4), mat="lens_red", axis=(0, 1, 0), depth=0.045),
    ]
    sp.head_amber = 0.63
    sp.tail_bands = [(0.955, 1.03, (0.80, 0.30, 0.03), 0.72), (0.79, 0.845, (0.82, 0.82, 0.80), 0.55)]
    sp.head_bowls = [(0.535, 0.91, 0.058, 0.045, "clear")]
    sp.tail_bulbs = [(0.695, 0.985, "amber"), (0.695, 0.90, "red"), (0.695, 0.82, "clear")]
    # ---- regions: steel bumpers, grille, cowl, side moulding
    side = m_side(0.5, 0.5)
    fm = m_box(ymax=-1.55, ny=-0.3)
    bz, bh = 0.585, 0.07
    sp.handles = [(0.20, 1.00)]
    sp.regions = [
        dict(name="grille", f=vc.f_poly([(-0.385, 0.835), (0.385, 0.835), (0.385, 0.985), (-0.385, 0.985)], X_, Z_, r=0.012),
             m=fm, mat="grille", emboss=(-0.02, 0.002)),
        dict(name="bumper_f", f=f_and(lambda X: np.abs(X[:, 2] - bz) - bh, f_plane(1, -1.60), k=0.012),
             m=m_box(ymax=-1.5, rmin=1.2, rmax=4.0), mat="bumper", emboss=(0.022, 0.005)),
        dict(name="bumper_r", f=f_and(lambda X: np.abs(X[:, 2] - bz) - bh, f_plane(1, 1.60, -1.0), k=0.012),
             m=m_box(ymin=1.5, rmin=1.2, rmax=4.0), mat="bumper", emboss=(0.022, 0.005)),
        dict(name="cowl", f=f_param(-5.9, 5.9, 7.80, 8.14, sc=0.12, sr=0.3, rad=0.02), m=m_box(rmin=7.5, rmax=8.3, ymax=-0.45),
             mat="trim", emboss=(-0.006, 0.002)),
        dict(name="rub", f=f_and(lambda X: np.abs(X[:, 2] - 0.80) - 0.03, f_plane(1, -0.66, -1.0), f_plane(1, 0.60), k=0.01),
             m=side, mat="trim", emboss=(0.006, 0.002)),
    ]
    # ---- panel gaps: doors, bonnet, side-hinged back door, fuel cap
    top = 9.93
    sm = m_side(0.4, 0.25, zmin=0.40)
    back = f_and(lambda X: np.abs(X[:, 0]) - 0.58, f_plane(2, 0.67, -1.0), lambda X: (X[:, RING] - top) * 0.3, k=0.03)
    sp.gaps = [
        dict(f=door_front(-0.665, yB, 6.25, 1.09, zs=0.455, ring_top=top), m=sm),
        dict(f=f_param(-5.3, 5.3, 5.5, 7.80, sc=0.14, sr=0.2, rad=0.03), m=m_box(rmin=5.2, rmax=7.95, ymax=-0.62)),
        dict(f=back, m=m_box(ymin=1.7, ny=0.3)),
    ]
    sp.fuel_flap = (1.50, 0.93, -1.0, 0.14, 0.13)
    # ---- exterior parts
    sp.mirrors = dict(y=-0.52, z=1.17, mat="trim")
    sp.wipers = [((0.42, -0.735, 1.115), (0.14, -0.68, 1.165), 0.42), ((-0.10, -0.755, 1.115), (-0.38, -0.68, 1.165), 0.40)]
    sp.wiper_sweep = [(0.42, -0.735, 0.48), (-0.10, -0.755, 0.45)]
    sp.antenna = (0.70, -0.95, 0.55, 0.2)
    sp.plate_f_z, sp.plate_r_z = bz, bz
    sp.plate_r_x = -0.40
    sp.plate_f_lift = sp.plate_r_lift = 0.026
    sp.plate_text = "V19 46LS"
    sp.bumper_own = True
    sp.bumper_color = (0.085, 0.085, 0.09)
    sp.repeaters = [(-1.47, 0.93)]
    sp.exhaust = (0.50, 1.845, 0.375)
    sp.spare = (0.10, 1.04, 0.36, 0.21)
    sp.extra_parts = [spare_cover]
    sp.paint_layers = [badge_layer(badge(name + "_badge", "Montaraz 4x4", w=512, h=96, size=58), 0.30, 0.60, 0.70, 0.755, True, 1.6)]
    sp.glass_decals = {
        "glass_rw": [glass_decal(sticker(name + "_st1", [("COTO", 34), ("DE CAZA", 30), ("AL-10.432", 22)], (0.10, 0.36, 0.14)),
                                 -0.56, -0.40, 1.52, 1.60, True, 1.5)],
        "glass_ws": [glass_decal(sticker(name + "_st2", [("REVISIÓN", 40), ("07", 74)], (0.72, 0.42, 0.05), w=160, h=160, radius=80),
                                 -0.50, -0.43, 1.52, 1.59, False, -0.3)],
    }
    # ---- wheels: white steel wheels, tall tyres
    sp.wheel = dict(W=0.215, R=0.365, Rr=0.195, x=0.70, yf=yfw, yr=yrw, nuts=5,
                    style=dict(kind="alloy", mat="hubcap", n=6, r0=0.105, r1=0.150, w=0.42, rad=0.020, depth=0.006, rib=0.0,
                               dish=0.03, cap_r=0.05, pcd=0.07))
    sp.tyre_size = "215/80 R15 102S"
    sp.hubcap_color = (0.70, 0.70, 0.67)
    sp.clear_fail = 0.65
    sp.dust, sp.mud, sp.rust = 1.0, 1.0, 0.8
    sp.dust_coat = 0.55          # as published. To try next: 0.9 with sp.dust_coat_color = (0.55, 0.46, 0.33)
    sp.film_top = 1.0
    sp.glass_dust = 0.95
    # ---- cabin: two seats, a bench, the load floor behind
    cab = Spec(hwi=0.70, floor_z=0.53, belt_z=1.10, belt_id=7.5, dash_y=-0.36, dash_z=1.10, dash_depth=0.33, seat_y=0.22,
               rear_y=1.02, shelf=None, steer_x=0.36, steer_tilt=30.0, seat_h=0.13,
               items=[("box", -0.30, 1.04), ("jacket", -0.34, 0.22), ("bottle", 0.28, 1.0)])
    ci = dict(axf=0.10, ayf=0.10, nf=2.4, axr=0.10, ayr=0.09, nr=2.6)
    cab.ids = [3.0, 4.0, 6.0, 7.5, 8.0, 9.0, 10.0, 11.0]
    lower = lambda z: [(t, v - 0.02) for (t, v) in z]
    cab.rings = [
        R(L(hw=0.60, yf=-0.60, yr=1.64, **ci), 0.53, uv="bottom"),
        R(L(hw=0.70, yf=-0.66, yr=1.70, **ci), 0.56),
        R(L(hw=0.72, yf=-0.67, yr=1.73, **ci), 0.82),
        R(L(hw=0.72, yf=-0.665, yr=1.745, **ci), [(0, 1.08), (0.5, 1.09), (1, 1.10)]),
        R(r8.inset(0.034), z8, 0.014),
        R(r9.inset(0.03), z9, 0.016),
        R(r10.inset(0.03), lower(z10), 0.02),
        R(r11.inset(0.03), lower(z11), 0.022, uv="top"),
    ]
    sp.cab = cab
    sp.seat_color = (0.16, 0.14, 0.11)
    sp.seat_tex = "waffle_pique_cotton"
    sp.dash_color = (0.05, 0.05, 0.05)
    sp.tint = (0.20, 0.27, 0.16)
    return sp


SPECS = {"car_hatch_01": hatch_01, "car_hatch_02": hatch_02, "car_sedan_01": sedan_01, "car_sedan_02": sedan_02,
         "van_delivery_01": van_01, "van_rural_01": van_rural, "car_offroad_01": offroad_01}

TINTS = {"red": [0.62, 0.06, 0.05], "white": [0.86, 0.86, 0.83], "silver": [0.55, 0.57, 0.59], "navy": [0.05, 0.09, 0.20],
         "yellow": [0.80, 0.56, 0.08], "green": [0.10, 0.24, 0.14], "sky": [0.35, 0.55, 0.70], "black": [0.03, 0.03, 0.035]}


def _hide_lod2():
    """Kit preview renders: the far LOD shares the place of LOD0 (the kit only knows how to hide LOD1 and COL)."""
    import bpy
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and o.name.endswith("_LOD2"):
            o.hide_render = True


def _result(sp, notes):
    root = _vpipe.build(sp)
    return {"root": root, "quality": 84, "tint": {"default": list(sp.tint), "suggested": TINTS}, "notes": notes,
            "render": {"extra": _hide_lod2}}


if "car_hatch_01" in READY:
    @kit.prop("car_hatch_01", surface="metal", category="vehicle", render=RENDER)
    def car_hatch_01():
        return _result(hatch_01(), "5-door supermini, front faces +Z. Paint = material 'car_hatch_01_paint' (baked neutral: "
                       "instance colour = car colour; KHR_materials_clearcoat). Glass + lamp lenses = 'car_hatch_01_glass' "
                       "(alpha blend, cabin visible). Wheels 'car_hatch_01_wheel', cabin 'car_hatch_01_int'. "
                       "Extra node car_hatch_01_LOD2 (~3k tris, extras.lod2_dist). COL = convex hull.")


if "car_hatch_02" in READY:
    @kit.prop("car_hatch_02", surface="metal", category="vehicle", render=RENDER)
    def car_hatch_02():
        return _result(hatch_02(), "3-door version of car_hatch_01 in worse shape (sun-burnt lacquer, dust, rust, roof bars, "
                       "alloy wheels, other plate): same footprint and pivot, front faces +Z. Paint = material "
                       "'car_hatch_02_paint' (baked neutral: instance colour = car colour; KHR_materials_clearcoat). Glass + "
                       "lamp lenses = 'car_hatch_02_glass' (alpha blend, cabin visible). Wheels 'car_hatch_02_wheel', cabin "
                       "'car_hatch_02_int'. Extra node car_hatch_02_LOD2 (~3k tris). COL = convex hull.")


if "car_sedan_01" in READY:
    @kit.prop("car_sedan_01", surface="metal", category="vehicle", render=RENDER)
    def car_sedan_01():
        return _result(sedan_01(), "4-door three-box saloon, front faces +Z. Paint = material 'car_sedan_01_paint' (baked "
                       "neutral: instance colour = car colour; KHR_materials_clearcoat). Glass + lamp lenses = "
                       "'car_sedan_01_glass' (alpha blend, cabin visible). Wheels 'car_sedan_01_wheel', cabin "
                       "'car_sedan_01_int'. Extra node car_sedan_01_LOD2 (~3k tris, extras.lod2_dist). COL = convex hull.")


if "car_sedan_02" in READY:
    @kit.prop("car_sedan_02", surface="metal", category="vehicle", render=RENDER)
    def car_sedan_02():
        return _result(sedan_02(), "car_sedan_01 in worse shape (bare black steel wheels, burnt lacquer, rust, dust, other "
                       "plate): same footprint and pivot, front faces +Z. Paint = material 'car_sedan_02_paint' (baked "
                       "neutral: instance colour = car colour; KHR_materials_clearcoat). Glass + lamp lenses = "
                       "'car_sedan_02_glass' (alpha blend, cabin visible). Wheels 'car_sedan_02_wheel', cabin "
                       "'car_sedan_02_int'. Extra node car_sedan_02_LOD2 (~3k tris). COL = convex hull.")


if "car_offroad_01" in READY:
    @kit.prop("car_offroad_01", surface="metal", category="vehicle", render=RENDER)
    def car_offroad_01():
        return _result(offroad_01(), "Short boxy 3-door off-roader of the 80s, a dusty farm hack (spare wheel under a vinyl "
                       "cover on the back door): front faces +Z. Paint = material 'car_offroad_01_paint' (baked neutral: "
                       "instance colour = body colour; KHR_materials_clearcoat). Glass + lamp lenses = "
                       "'car_offroad_01_glass'. Wheels 'car_offroad_01_wheel', cabin 'car_offroad_01_int'. Extra node "
                       "car_offroad_01_LOD2 (~3k tris). COL = convex hull.")


if "van_rural_01" in READY:
    @kit.prop("van_rural_01", surface="metal", category="vehicle", render=RENDER)
    def van_rural_01():
        return _result(van_rural(), "van_delivery_01 without lettering, dusty and rusty, with a tubular roof rack (village "
                       "van): same footprint and pivot (0.11 m taller with the rack), front faces +Z. Paint = material "
                       "'van_rural_01_paint' (baked neutral: instance colour = body colour; use light colours, the dust "
                       "is in the same texture). Glass + lamp lenses = 'van_rural_01_glass'. Wheels "
                       "'van_rural_01_wheel', cab 'van_rural_01_int'. Extra node van_rural_01_LOD2 (~3k tris). COL = "
                       "convex hull.")


if "van_delivery_01" in READY:
    @kit.prop("van_delivery_01", surface="metal", category="vehicle", render=RENDER)
    def van_delivery_01():
        return _result(van_01(), "Panel van with a sliding door on the kerb (right) side and barn doors, front faces +Z. "
                       "Paint = material 'van_delivery_01_paint' (baked neutral: instance colour = van colour; "
                       "KHR_materials_clearcoat). The yellow courier band (invented firm REPARTOS EL RAYO) lives in the "
                       "untinted main material, so it keeps its colour on any body colour. Glass + lamp lenses = "
                       "'van_delivery_01_glass' (alpha blend, cab visible). Wheels 'van_delivery_01_wheel', cab + load "
                       "bulkhead 'van_delivery_01_int'. Extra node van_delivery_01_LOD2 (~3k tris). COL = convex hull.")
