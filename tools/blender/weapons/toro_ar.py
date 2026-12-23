"""
toro_ar.py - TORO-7 assault rifle (Battle de Barrio). Original design.

    blender -b --factory-startup -P toro_ar.py -- [--preview] [--quick] [--noarms] [--norender]

--preview : clay renders of the geometry only (fast look-dev), no bake/export
--quick   : 1024 textures, low samples, small renders
--noarms  : export without arms (until build_arms.py has been run)

Design frame: bore axis on z=0, barrel toward +Y, up +Z, right +X (metres).
At the end everything is shifted so the right-hand grip point is the origin.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdb_lib as L
from bdb_lib import F, fillet, rrect, extrude, lathe, box, cyl, boolean, bevel, join, V
import bpy, bmesh, json, math, time
from math import radians, sin, cos, tan, pi
from mathutils import Vector, Matrix

WID = 'toro_ar'
ARGS = L.script_args()
QUICK = '--quick' in ARGS
PREVIEW = '--preview' in ARGS
NOARMS = '--noarms' in ARGS
NORENDER = '--norender' in ARGS

# ------------------------------------------------------------------ key dimensions
RAIL_Z = 0.0240            # rail base height (top of upper & handguard)
RAIL_TOP = RAIL_Z + 0.0094
UP_BOT = -0.0100           # upper/lower parting line
BT_Z = 0.0020              # buffer tube axis
UP_Y0, UP_Y1 = -0.092, 0.088
HG_Y0, HG_Y1 = 0.0895, 0.395
SIGHT_Z = 0.0640           # optic window centre (sight line)
GRIP_TOP = Vector((0, -0.055, -0.036))
GRIP_ANG = radians(17.0)
STOCK_Y0, STOCK_Y1 = -0.1700, -0.2965    # stock body: front of the sleeve, rear face (the pad adds 15 mm)
STOCK_Z0, STOCK_Z1 = -0.0985, 0.0335     # toe / heel of the butt


def upper_receiver():
    side = [(-0.092, 0.0165), (-0.0722, 0.0165), (-0.0722, UP_BOT), (0.088, UP_BOT), (0.088, RAIL_Z),
            (-0.092, RAIL_Z)]
    side = fillet(side, [0.0015, 0.0015, 0.0008, 0.0, 0.0, 0.0], 3)
    a = extrude('upper', side, -0.02, 0.02, 'X', mat=F('anod_black'))
    front = [(-0.0132, UP_BOT), (0.0132, UP_BOT), (0.0132, 0.011), (0.0117, RAIL_Z + 0.0004),
             (-0.0117, RAIL_Z + 0.0004), (-0.0132, 0.011)]
    front = fillet(front, [0.0015, 0.0015, 0.004, 0.0015, 0.0015, 0.004], 3)
    b = extrude('upper_f', front, -0.2, 0.2, 'Y')
    boolean(a, b, op='INTERSECT', solver='MANIFOLD')
    cut = []
    cut.append(cyl('bore_ch', 0.0108, 0.17, (0, -0.005, 0.003), 'Y', segs=28))
    port = extrude('port', fillet([(-0.012, -0.0058), (0.040, -0.0058), (0.040, 0.0115), (-0.012, 0.0115)], 0.002, 2),
                   0.004, 0.03, 'X')
    cut.append(port)
    cut.append(box('ch_notch', (0.0150, 0.022, 0.0068), (0, -0.090, 0.0198)))
    rel = extrude('relief', fillet([(-0.060, -0.0045), (0.072, -0.0045), (0.072, 0.0125), (-0.060, 0.0125)], 0.003, 3),
                  -0.03, -0.0126, 'X')
    cut.append(rel)
    rel2 = extrude('relief2', fillet([(0.048, -0.0045), (0.078, -0.0045), (0.078, 0.0125), (0.048, 0.0125)], 0.003, 3),
                   0.0126, 0.03, 'X')
    cut.append(rel2)
    boolean(a, cut, solver='MANIFOLD')
    bevel(a, 0.0009, 2)
    rail = L.pic_rail('up_rail', -0.0915, 0.0875, RAIL_Z, F('anod_black'), first=-0.0870)
    bevel(rail, 0.0004, 1)
    boolean(a, rail, op='UNION', solver='MANIFOLD')
    parts = [a]
    dfl = extrude('deflector', fillet([(-0.030, 0.0005), (-0.0135, 0.0005), (-0.0135, 0.0060), (-0.0175, 0.0170),
                                       (-0.030, 0.0170)], [0.002, 0.001, 0.002, 0.002, 0.002], 3),
                  0.0115, 0.0185, 'X', mat=F('anod_black'))
    bevel(dfl, 0.0006, 2)
    parts.append(dfl)
    # ejection-port dust cover hanging open from its hinge rod (port lower edge)
    hx, hz = 0.0130, -0.0068
    hinge = cyl('dc_hinge', 0.0012, 0.054, (hx, 0.0145, hz), 'Y', segs=10, mat=F('steel_nitride'))
    dc = box('dustcover', (0.0016, 0.0530, 0.0180), (0.0008, 0.0145, 0.0090), mat=F('anod_black'))
    rib = box('dc_rib', (0.0012, 0.0060, 0.0170), (0.0020, 0.0300, 0.0090), mat=F('anod_black'))
    dc = join([dc, rib], 'dustcover')
    dc.data.transform(Matrix.Translation((hx + 0.0008, 0, hz)) @ Matrix.Rotation(radians(166), 4, 'Y'))
    bevel(dc, 0.0003, 1)
    parts += [hinge, dc]
    return parts

def lower_receiver():
    side = [(-0.092, 0.0160), (-0.0725, 0.0160), (-0.0725, UP_BOT - 0.0004), (0.0885, UP_BOT - 0.0004),
            (0.0935, -0.0165), (0.0935, -0.0760), (0.0905, -0.0838), (0.0150, -0.0838), (0.0150, -0.0362),
            (-0.0700, -0.0362), (-0.0880, -0.0322), (-0.0920, -0.0262)]
    r = [0.0015, 0.0012, 0.0006, 0.0015, 0.002, 0.002, 0.0015, 0.0025, 0.0015, 0.004, 0.003, 0.002]
    side = fillet(side, r, 3)
    lo = extrude('lower', side, -0.0120, 0.0120, 'X', mat=F('anod_black'))
    # integrated trigger guard loop (narrower than the receiver)
    g_out = fillet([(0.0172, -0.0370), (0.0172, -0.0598), (0.0105, -0.0630), (-0.0320, -0.0630),
                    (-0.0428, -0.0528), (-0.0428, -0.0370)], [0.0, 0.003, 0.006, 0.010, 0.006, 0.0], 5)
    guard = extrude('tguard', g_out, -0.0052, 0.0052, 'X', mat=F('anod_black'))
    g_in = extrude('tg_hole', fillet([(-0.0322, -0.0550), (0.0108, -0.0550), (0.0108, -0.0300), (-0.0322, -0.0300)],
                                     [0.007, 0.004, 0.0, 0.0], 5), -0.02, 0.02, 'X')
    boolean(guard, g_in, solver='MANIFOLD')
    boolean(lo, guard, op='UNION', solver='MANIFOLD')
    # magwell flare
    mw_front = [(-0.0145, -0.012), (0.0145, -0.012), (0.0166, -0.0838), (-0.0166, -0.0838)]
    mw = extrude('magwell', fillet(mw_front, [0.001, 0.001, 0.002, 0.002], 2), 0.0152, 0.0933, 'Y',
                 mat=F('anod_black'))
    mw_side = fillet([(0.0152, -0.0838), (0.0905, -0.0838), (0.0935, -0.0760), (0.0935, -0.0165), (0.0152, -0.0165)],
                     [0.0015, 0.0015, 0.002, 0.002, 0.0], 3)
    mws = extrude('mw_side', mw_side, -0.03, 0.03, 'X')
    boolean(mw, mws, op='INTERSECT', solver='MANIFOLD')
    boolean(lo, mw, op='UNION', solver='MANIFOLD')
    # buffer-tube ring at the rear
    ring = cyl('bt_ring', 0.0170, 0.012, (0, -0.0915, BT_Z), 'Y', segs=40)
    boolean(lo, ring, op='UNION', solver='MANIFOLD')
    cuts = []
    # magwell opening + entry chamfer
    cuts.append(extrude('mw_hole', rrect(0.0232, 0.0665, 0.003, 3, 0.0, 0.0553), -0.10, -0.0125, 'Z'))
    ent_lo = [Vector((x, y, -0.0860)) for (x, y) in rrect(0.0292, 0.0735, 0.004, 3, 0.0, 0.0553)]
    ent_hi = [Vector((x, y, -0.0760)) for (x, y) in rrect(0.0232, 0.0665, 0.003, 3, 0.0, 0.0553)]
    cuts.append(L.loft('mw_entry', [ent_lo, ent_hi]))
    # trigger slot in the bottom of the receiver
    cuts.append(box('trig_slot', (0.0055, 0.020, 0.014), (0, -0.0060, -0.0340)))
    # shallow rollmark panels on both magwell sides (follow the flare exactly)
    def surf_x(z):
        return 0.0145 + 0.02925 * (-0.012 - z)
    pan2d = fillet([(0.0225, -0.0390), (0.0870, -0.0390), (0.0870, -0.0730), (0.0225, -0.0730)], 0.003, 3)
    for sx in (-1, 1):
        inner = [Vector((sx * (surf_x(z) - 0.0004), y, z)) for (y, z) in pan2d]
        outer = [Vector((sx * (surf_x(z) + 0.0100), y, z)) for (y, z) in pan2d]
        cuts.append(L.loft('mw_panel', [inner, outer]))
    boolean(lo, cuts, solver='MANIFOLD')
    bevel(lo, 0.0009, 2)
    return [lo]


def pistol_grip():
    """Ergonomic grip lofted along a 17 deg tilted axis (superellipse sections)."""
    W = Vector((0, -sin(GRIP_ANG), -cos(GRIP_ANG)))   # down/back along the grip
    U = Vector((0, cos(GRIP_ANG), -sin(GRIP_ANG)))    # forward
    X = Vector((1, 0, 0))
    length = 0.108
    rings = []
    centers = []
    frames = []
    ts = [-0.10, -0.03, 0.04, 0.12, 0.20, 0.28, 0.36, 0.44, 0.52, 0.60, 0.68, 0.76, 0.84, 0.90, 0.95, 0.985, 1.0]
    for t in ts:
        tt = max(0.0, t)
        a = 0.0228 + 0.0014 * sin(pi * min(1, tt))          # half front-back
        b = 0.0118 + 0.0026 * min(1.0, tt / 0.22) + 0.0008 * sin(pi * tt)   # half width
        if t > 0.9:
            k = (t - 0.9) / 0.1
            a *= 1.0 - 0.10 * k ** 2
            b *= 1.0 - 0.14 * k ** 2
        seg = 40
        ring = []
        for i in range(seg):
            th = 2 * pi * i / seg
            c, s = cos(th), sin(th)
            n = 2.4
            u = a * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
            v = b * (abs(s) ** (2 / n)) * (1 if s >= 0 else -1)
            # front strap: subtle finger ridge between middle and ring finger
            if u > 0:
                bump = 0.0016 * max(0.0, 1 - abs(tt - 0.36) / 0.08) - 0.0006 * max(0, 1 - abs(tt - 0.18) / 0.10)
                u += bump * (u / a) ** 2
            else:
                # back strap palm swell + beavertail hump at the top
                u -= 0.0020 * max(0.0, 1 - abs(tt - 0.04) / 0.10) * (abs(u) / a) ** 3
            ring.append((u, v))
        rings.append(ring)
        centers.append(GRIP_TOP + W * (t * length) + U * (-0.0015))
        frames.append((U, X))
    g = L.loft_along('grip', centers, frames, rings, mat=F('poly_fde'))
    # bottom: shallow recess for the storage cap
    bot = GRIP_TOP + W * length
    cap_cut = L.loft_along('gcap', [bot - W * 0.0015, bot + W * 0.01], [(U, X), (U, X)],
                           [L.superellipse(0.0175, 0.0095, 2.4, 32)] * 2)
    boolean(g, cap_cut, solver='MANIFOLD')
    bevel(g, 0.0008, 2, angle=35)
    return [g]


def trigger():
    prof = [(0.0040, -0.0200), (0.0030, -0.0330), (0.0044, -0.0400), (0.0048, -0.0455), (0.0036, -0.0505),
            (0.0006, -0.0532), (-0.0018, -0.0526), (-0.0008, -0.0490), (-0.0016, -0.0430), (-0.0040, -0.0370),
            (-0.0080, -0.0300), (-0.0100, -0.0200)]
    prof = fillet(prof, [0.0, 0.003, 0.004, 0.003, 0.002, 0.0012, 0.0010, 0.003, 0.004, 0.004, 0.003, 0.0], 3)
    t = extrude('Trigger', prof, -0.0022, 0.0022, 'X', mat=F('steel_nitride'))
    bevel(t, 0.0004, 2)
    return t


def charging_handle():
    top = [(-0.0068, -0.0815), (0.0068, -0.0815), (0.0068, -0.0925), (0.0200, -0.0930), (0.0236, -0.0965),
           (0.0222, -0.1035), (0.0100, -0.1050), (-0.0100, -0.1050), (-0.0222, -0.1035), (-0.0236, -0.0965),
           (-0.0200, -0.0930), (-0.0068, -0.0925)]
    top = fillet(top, [0.0005, 0.0005, 0.0015, 0.002, 0.002, 0.003, 0.004, 0.004, 0.003, 0.002, 0.002, 0.0015], 3)
    ch = extrude('ChargingHandle', top, 0.0170, 0.0229, 'Z', mat=F('anod_black'))
    # finger grooves on the wings
    cuts = []
    for sx in (-1, 1):
        for k in range(3):
            cuts.append(box('chg', (0.0016, 0.004, 0.02), (sx * (0.0145 + k * 0.0028), -0.1048, 0.0200)))
    boolean(ch, cuts, solver='MANIFOLD')
    bevel(ch, 0.0005, 2)
    return ch


def bolt_carrier():
    prof = [(-0.066, 0), (-0.066, 0.0096), (-0.064, 0.0104), (0.034, 0.0104), (0.036, 0.0090), (0.040, 0.0090),
            (0.040, 0.0076), (0.054, 0.0076), (0.056, 0.0066), (0.056, 0)]
    b = lathe('Bolt', prof, segs=32, axis='Y', mat=F('steel_bare'), center=(0, 0, 0.003))
    cuts = [box('bc_flat', (0.01, 0.060, 0.03), (0.0148, -0.005, 0.003)),
            box('bc_slot', (0.006, 0.020, 0.006), (0.0, -0.012, 0.0145))]
    boolean(b, cuts, solver='MANIFOLD')
    bevel(b, 0.0004, 2)
    # cam pin and extractor
    cp = cyl('campin', 0.0028, 0.012, (0.0045, 0.020, 0.006), 'X', segs=12, mat=F('steel_bare'))
    bevel(cp, 0.0003, 1)
    return join([b, cp], 'Bolt')


def buffer_tube_and_stock():
    """Receiver extension (tube + indexing rail with the detent holes) and the adjustable stock: a sleeve with a
    rounded cheek riser around the tube, a skeletonised triangular strut and a ribbed rubber butt pad."""
    parts = []
    tube = lathe('btube', [(-0.0955, 0.0140), (-0.0955, 0.0145), (-0.247, 0.0145), (-0.2510, 0.0125), (-0.2510, 0)],
                 segs=32, axis='Y', mat=F('anod_black'), center=(0, 0, BT_Z))
    bevel(tube, 0.0005, 2)
    parts.append(tube)
    rail = box('bt_rail', (0.0090, 0.1410, 0.0060), (0, -0.1785, BT_Z - 0.0160), mat=F('anod_black'))
    holes = [cyl('bt_hole', 0.0024, 0.012, (0, -0.1200 - 0.0200 * k, BT_Z - 0.0185), 'Z', segs=12) for k in range(6)]
    boolean(rail, holes, solver='MANIFOLD')
    bevel(rail, 0.0005, 2)
    parts.append(rail)
    nut = lathe('castle', [(-0.0955, 0.0146), (-0.0955, 0.0176), (-0.1045, 0.0176), (-0.1060, 0.0162),
                           (-0.1060, 0.0146)], segs=32, axis='Y', mat=F('steel_park'), center=(0, 0, BT_Z), closed=True)
    notches = []
    for k in range(8):
        a = 2 * pi * k / 8 + pi / 8
        c = Vector((cos(a) * 0.0178, -0.103, BT_Z + sin(a) * 0.0178))
        n = box('notch', (0.0042, 0.008, 0.0060), (0, 0, 0))
        n.data.transform(Matrix.Translation(c) @ Matrix.Rotation(-a, 4, 'Y'))
        notches.append(n)
    boolean(nut, notches, solver='MANIFOLD')
    bevel(nut, 0.0004, 1)
    parts.append(nut)
    ep = extrude('endplate', fillet([(-0.0215, BT_Z - 0.0165), (0.0170, BT_Z - 0.0165), (0.0170, BT_Z + 0.0165),
                                     (-0.0215, BT_Z + 0.0165)], [0.006, 0.010, 0.010, 0.006], 4),
                 -0.0955, -0.0925, 'Y', mat=F('steel_park'))
    bevel(ep, 0.0004, 2)
    parts.append(ep)
    parts.append(L.qd_socket('ep_qd', (-0.0213, -0.0940, BT_Z), (-1, 0, 0), r=0.0062, h=0.0035,
                             mat=F('steel_park')))

    # ---- stock body (one position collapsed)
    S0, S1, PAD = STOCK_Y0, STOCK_Y1, 0.0150
    zc = BT_Z
    PF = F('poly_fde', grime=0.75, dust=0.45)      # own finish: see extra_fns (textured panels, parting line)
    sec = fillet([(-0.0120, zc - 0.0240), (0.0120, zc - 0.0240), (0.0205, zc - 0.0095), (0.0205, zc + 0.0100),
                  (0.0160, zc + 0.0300), (-0.0160, zc + 0.0300), (-0.0205, zc + 0.0100), (-0.0205, zc - 0.0095)],
                 [0.004, 0.004, 0.006, 0.006, 0.009, 0.009, 0.006, 0.006], 4)
    body = extrude('stock', sec, S0, S1, 'Y', mat=PF)
    # triangular strut under the sleeve, skeletonised, with a sling slot along the toe line
    web = extrude('stock_web', fillet([(-0.1960, -0.0170), (S1, -0.0170), (S1, STOCK_Z0), (-0.2885, STOCK_Z0),
                                       (-0.2060, -0.0262)], [0.0, 0.0, 0.004, 0.006, 0.010], 4),
                  -0.0100, 0.0100, 'X', mat=PF)
    win = extrude('stock_win', fillet([(-0.2300, -0.0285), (-0.2850, -0.0285), (-0.2850, -0.0770)],
                                      [0.004, 0.005, 0.004], 4), -0.03, 0.03, 'X')
    sc, sd, sn = Vector((-0.2620, -0.0660)), Vector((0.750, 0.661)), Vector((-0.661, 0.750))
    slot = extrude('stock_slot', fillet([tuple(sc + sd * a * 0.0105 + sn * b * 0.0019)
                                         for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 0.0017, 3),
                   -0.03, 0.03, 'X')
    boolean(web, [win, slot], solver='MANIFOLD')
    boolean(body, web, op='UNION', solver='MANIFOLD')
    # butt flange the pad screws onto
    fl = extrude('stock_fl', rrect(0.0400, STOCK_Z1 - STOCK_Z0, 0.0100, 5, 0, (STOCK_Z0 + STOCK_Z1) / 2),
                 S1, S1 + 0.0110, 'Y', mat=PF)
    boolean(body, fl, op='UNION', solver='MANIFOLD')
    cuts = []
    # ramp at the front of the cheek riser
    cuts.append(extrude('stock_ramp', [(S0 + 0.001, 0.060), (S0 + 0.001, zc + 0.0150), (S0 - 0.0220, zc + 0.0320),
                                       (S0 - 0.0220, 0.060)], -0.05, 0.05, 'X'))
    # tube bore and the channel of the indexing rail
    cuts.append(cyl('stock_bore', 0.0148, 0.092, (0, S0 - 0.045, zc), 'Y', segs=32))
    cuts.append(box('stock_chan', (0.0100, 0.092, 0.0080), (0, S0 - 0.045, zc - 0.0165)))
    for sx in (-1, 1):
        # shallow relief panel on each side of the sleeve and thumb grooves behind it
        cuts.append(L.slot_cutter('stock_pk', (sx * 0.0205, -0.2260, zc + 0.0005), (sx, 0, 0), (0, 1, 0),
                                  0.074, 0.0135, depth=0.0032))
        for k in range(5):
            cuts.append(L.slot_cutter('stock_gr', (sx * 0.0205, -0.2720 - 0.0044 * k, zc + 0.0005), (sx, 0, 0),
                                      (0, 0, 1), 0.0140, 0.0017, depth=0.0022))
    boolean(body, cuts, solver='MANIFOLD')
    bevel(body, 0.0010, 2, angle=35)
    parts.append(body)
    lev = extrude('stock_lever', fillet([(-0.1830, -0.0228), (-0.2090, -0.0228), (-0.2130, -0.0290),
                                         (-0.1860, -0.0325)], 0.0018, 2), -0.0065, 0.0065, 'X', mat=F('poly_black'))
    lg = [box('lev_g', (0.02, 0.0012, 0.004), (0, -0.1890 - 0.0040 * k, -0.0318)) for k in range(4)]
    boolean(lev, lg, solver='MANIFOLD')
    bevel(lev, 0.0005, 2)
    parts.append(lev)
    for sx in (-1, 1):
        parts.append(L.qd_socket('st_qd', (sx * 0.0205, -0.2540, zc - 0.0165), (sx, 0, 0), r=0.0052, h=0.0024,
                                 mat=F('steel_park')))
    # ---- rubber butt pad: ribbed face, two recessed screws
    pad = extrude('buttpad', rrect(0.0405, STOCK_Z1 - STOCK_Z0 + 0.0010, 0.0105, 5, 0, (STOCK_Z0 + STOCK_Z1) / 2),
                  S1 - PAD, S1 + 0.0004, 'Y', mat=F('rubber'))
    rz = [STOCK_Z0 + 0.0125 + k * 0.0134 for k in range(9)]
    pc = [box('rib', (0.05, 0.0036, 0.0034), (0, S1 - PAD, z)) for z in rz]
    scr_z = [(rz[1] + rz[2]) / 2, (rz[6] + rz[7]) / 2]
    pc += [cyl('pad_rec', 0.0034, 0.0100, (0, S1 - PAD, z), 'Y', segs=16) for z in scr_z]
    boolean(pad, pc, solver='MANIFOLD')
    bevel(pad, 0.0016, 3, angle=35)
    parts.append(pad)
    for z in scr_z:
        parts.append(L.hex_screw('pad_screw', (0, S1 - PAD + 0.0046, z), (0, -1, 0), r=0.0027, h=0.0012,
                                 mat=F('steel_park')))
    return parts


def rail_panels():
    """Ribbed polymer covers clipped over the rear slots of the handguard sides (behind the support hand)."""
    P = []
    for sx in (-1, 1):
        pan = extrude('hg_panel', fillet([(0.1215, -0.0098), (0.2345, -0.0098), (0.2345, 0.0098), (0.1215, 0.0098)],
                                         0.0030, 3), sx * 0.0213, sx * 0.0240, 'X', mat=F('poly_fde'))
        g = [box('hg_pg', (0.0016, 0.0020, 0.0150), (sx * 0.0240, 0.1310 + 0.0072 * k, 0.0)) for k in range(14)]
        boolean(pan, g, solver='MANIFOLD')
        bevel(pan, 0.0005, 2)
        P.append(pan)
    return P

def handguard():
    outer = [(-0.0215, 0.0120), (-0.0150, RAIL_Z), (0.0150, RAIL_Z), (0.0215, 0.0120), (0.0215, -0.0120),
             (0.0130, -0.0255), (-0.0130, -0.0255), (-0.0215, -0.0120)]
    outer = fillet(outer, 0.0028, 3)
    hg = extrude('handguard', outer, HG_Y0, HG_Y1, 'Y', mat=F('anod_black'))
    inner = [(-0.0190, 0.0108), (-0.0138, 0.0215), (0.0138, 0.0215), (0.0190, 0.0108), (0.0190, -0.0108),
             (0.0118, -0.0230), (-0.0118, -0.0230), (-0.0190, -0.0108)]
    inner = fillet(inner, 0.0020, 2)
    hole = extrude('hg_in', inner, HG_Y0 - 0.01, HG_Y1 + 0.01, 'Y')
    boolean(hg, hole, solver='MANIFOLD')
    cuts = []
    ys = [0.1280 + 0.040 * k for k in range(7)]
    for k, y in enumerate(ys):
        if k < 6:
            for sx in (-1, 1):
                cuts.append(L.slot_cutter('ms', (sx * 0.0215, y, 0.0), (sx, 0, 0), (0, 1, 0), 0.032, 0.0072))
        if k < 6:
            cuts.append(L.slot_cutter('mb', (0, y, -0.0255), (0, 0, -1), (0, 1, 0), 0.032, 0.0072))
    for k in range(6):
        y = ys[k] + 0.020
        if y > HG_Y1 - 0.02:
            continue
        for sx in (-1, 1):
            n = Vector((sx * 0.0255 * 0.5 + sx * 0.0085 * 0.0, 0, -0.5)).normalized()
            n = Vector((sx * 1.0, 0, -1.0)).normalized()
            c = Vector((sx * 0.0172, y, -0.0188))
            cuts.append(L.slot_cutter('ml', c, n, (0, 1, 0), 0.018, 0.0060))
            nu = Vector((sx * 1.0, 0, 1.25)).normalized()
            cu = Vector((sx * 0.0183, y, 0.0181))
            cuts.append(L.slot_cutter('mu', cu, nu, (0, 1, 0), 0.010, 0.0045))
    boolean(hg, cuts, solver='MANIFOLD')
    bevel(hg, 0.0008, 2)
    rail = L.pic_rail('hg_rail', HG_Y0 + 0.0015, HG_Y1, RAIL_Z, F('anod_black'), first=HG_Y0 + 0.0060)
    bevel(rail, 0.0004, 1)
    boolean(hg, rail, op='UNION', solver='MANIFOLD')
    parts = [hg]
    # clamp screws (bottom-rear) and front QD socket
    for sx in (-1, 1):
        n = Vector((sx * 1.0, 0, -1.0)).normalized()
        parts.append(L.hex_screw('hg_screw', (sx * 0.0175, 0.1010, -0.0191), n, r=0.0026, h=0.0012,
                                 mat=F('steel_nitride')))
    parts.append(L.qd_socket('hg_qd', (0, 0.3800, -0.0255), (0, 0, -1), r=0.0062, h=0.0030, mat=F('steel_park')))
    return parts


def barrel_and_brake():
    parts = []
    bar = lathe('barrel', [(0.086, 0), (0.086, 0.0105), (0.2995, 0.0105), (0.3015, 0.0094), (0.4400, 0.0094),
                           (0.4400, 0.0078), (0.4470, 0.0078), (0.4470, 0)], segs=36, axis='Y',
                mat=F('steel_nitride'))
    bevel(bar, 0.0004, 2)
    parts.append(bar)
    gb = extrude('gasblock', fillet([(-0.0122, -0.0120), (0.0122, -0.0120), (0.0122, 0.0150), (-0.0122, 0.0150)],
                                    [0.004, 0.004, 0.003, 0.003], 3), 0.2880, 0.3110, 'Y', mat=F('steel_park'))
    bevel(gb, 0.0005, 2)
    parts.append(gb)
    parts.append(cyl('gastube', 0.0024, 0.200, (0, 0.188, 0.0128), 'Y', segs=10, mat=F('steel_park')))
    # muzzle brake (hollow lathe + ports)
    prof = [(0.4380, 0.0045), (0.4380, 0.0099), (0.4395, 0.0113), (0.5030, 0.0113), (0.5062, 0.0102),
            (0.5062, 0.0058), (0.5040, 0.0046)]
    mb = lathe('brake', prof, segs=32, axis='Y', mat=F('steel_nitride'), closed=True)
    cuts = []
    for y in (0.4545, 0.4710, 0.4875):
        for sx in (-1, 1):
            cuts.append(box('port', (0.010, 0.0090, 0.0150), (sx * 0.0100, y, 0.0)))
    for y in (0.4600, 0.4790):
        cuts.append(cyl('tport', 0.0021, 0.02, (0, y, 0.010), 'Z', segs=14))
    for sx in (-1, 1):
        cuts.append(box('flat', (0.006, 0.0090, 0.03), (sx * (0.0101 + 0.003), 0.4440, 0)))
    boolean(mb, cuts, solver='MANIFOLD')
    bevel(mb, 0.0004, 2)
    parts.append(mb)
    return parts


def small_parts():
    P = []
    st = F('steel_nitride')
    # selector (left, pointing back = R), ambi stub right
    hub = cyl('sel_hub', 0.0050, 0.0022, (-0.0131, -0.0340, -0.0240), 'X', segs=24, mat=F('anod_black'))
    bevel(hub, 0.0004, 2)
    lev = extrude('sel_lever', fillet([(-0.0340, -0.0270), (-0.0520, -0.0262), (-0.0545, -0.0240),
                                       (-0.0520, -0.0218), (-0.0340, -0.0210)], [0.0, 0.002, 0.0015, 0.002, 0.0], 2),
                  -0.0158, -0.0136, 'X', mat=F('anod_black'))
    grooves = [box('sg', (0.004, 0.0008, 0.01), (-0.0160, -0.0470 - 0.0022 * k, -0.024)) for k in range(4)]
    boolean(lev, grooves, solver='MANIFOLD')
    bevel(lev, 0.0004, 2)
    P += [hub, lev]
    hub_r = cyl('sel_hub_r', 0.0042, 0.0018, (0.0129, -0.0340, -0.0240), 'X', segs=20, mat=F('anod_black'))
    lev_r = extrude('sel_lever_r', fillet([(-0.0340, -0.0262), (-0.0455, -0.0256), (-0.0468, -0.0240),
                                           (-0.0455, -0.0224), (-0.0340, -0.0218)], 0.001, 2), 0.0130, 0.0148, 'X',
                    mat=F('anod_black'))
    bevel(hub_r, 0.0004, 2)
    bevel(lev_r, 0.0004, 2)
    P += [hub_r, lev_r]
    # magazine release (right) with fence
    btn = cyl('mag_rel', 0.0050, 0.0030, (0.0130, 0.0092, -0.0372), 'X', segs=24, mat=st)
    bevel(btn, 0.0004, 2)
    fence = lathe('fence', [(-0.002, 0.0062), (-0.002, 0.0078), (0.0016, 0.0078), (0.0016, 0.0062)], segs=28,
                  axis='X', center=(0.0128, 0.0092, -0.0372), closed=True, mat=F('anod_black'))
    fc = box('fence_cut', (0.01, 0.02, 0.012), (0.0128, 0.0092 - 0.012, -0.0372))
    boolean(fence, fc, solver='MANIFOLD')
    bevel(fence, 0.0004, 1)
    P += [btn, fence]
    # bolt catch paddle (left)
    bc = extrude('boltcatch', fillet([(0.0040, -0.0115), (0.0185, -0.0115), (0.0185, -0.0200), (0.0140, -0.0245),
                                      (0.0040, -0.0215)], [0.001, 0.001, 0.002, 0.002, 0.001], 2),
                 -0.0150, -0.0119, 'X', mat=F('anod_black'))
    bevel(bc, 0.0004, 2)
    P.append(bc)
    # pins (both sides)
    for (y, z, x) in ((0.0820, -0.0165, 0.0120), (-0.0810, 0.0040, 0.0120), (-0.0040, -0.0220, 0.0120),
                      (-0.0245, -0.0185, 0.0120)):
        for sx in (-1, 1):
            if sx < 0 and abs(y + 0.0245) < 1e-4:
                continue
            P.append(L.pin_head('pin', (sx * x, y, z), (sx, 0, 0), r=0.0021, h=0.0006, mat=st))
    return P


def magazine():
    """Curved polymer 30-rd magazine. Pivot (origin) at the magwell mouth."""
    top = Vector((0, 0.0553, -0.0160))
    R = 0.52
    rings, centers, frames = [], [], []
    n = 20
    L_straight = 0.055
    L_total = 0.214
    for i in range(n + 1):
        s = L_total * i / n
        if s <= L_straight:
            c = top + Vector((0, 0, -s))
            tang = Vector((0, 0, -1))
        else:
            ang = (s - L_straight) / R
            c0 = top + Vector((0, 0, -L_straight))
            c = c0 + Vector((0, R * (1 - cos(ang)), -R * sin(ang)))
            tang = Vector((0, sin(ang), -cos(ang)))
        fwd = Vector((0, 1, 0))
        fwd = (fwd - tang * fwd.dot(tang)).normalized()
        a = 0.0316
        b = 0.0110 + 0.0002 * (s / L_total)
        ring = [(u, v) for (u, v) in rrect(2 * a, 2 * b, 0.0040, 3)]
        rings.append(ring)
        centers.append(c)
        frames.append((fwd, Vector((1, 0, 0))))
    m = L.loft_along('Mag', centers, frames, rings, mat=F('poly_black'))
    bevel(m, 0.0010, 2, angle=40)
    parts = [m]
    # side ribs (lower half) and front spine
    last_c, last_f = centers[-1], frames[-1][0]
    for k in range(4):
        idx = 11 + k * 2
        c = centers[idx]
        f = frames[idx][0]
        tang = (centers[idx + 1] - centers[idx - 1]).normalized()
        for sx in (-1, 1):
            rb = box('mrib', (0.0016, 0.046, 0.0030), (0, 0, 0), mat=F('poly_black'))
            M = Matrix((Vector((1, 0, 0)), f, -tang)).transposed().to_4x4()
            M.translation = c + Vector((sx * (0.0113 + 0.0006), 0, 0)) - f * 0.004
            rb.data.transform(M)
            bevel(rb, 0.0005, 2)
            parts.append(rb)
    # floor plate: wider, flared
    tang = (centers[-1] - centers[-2]).normalized()
    f = frames[-1][0]
    fp = extrude('floor', rrect(0.0700, 0.0280, 0.006, 4), -0.0045, 0.0015, 'Z', mat=F('poly_black'))
    M = Matrix((Vector((1, 0, 0)), f, -tang)).transposed()
    M = Matrix(((M[0][0], M[0][1], M[0][2]), (M[1][0], M[1][1], M[1][2]), (M[2][0], M[2][1], M[2][2])))
    Mt = Matrix((Vector((0, 0, 0)), Vector((0, 0, 0)), Vector((0, 0, 0))))
    rot = Matrix((Vector((1, 0, 0)), f, -tang)).transposed().to_4x4()
    # local: x=X (width), y=f (fore/aft), z=-tang (up the mag)
    rot2 = Matrix((Vector((0, 1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1)))).to_4x4()
    fpM = Matrix.Translation(last_c + f * 0.0012) @ rot @ rot2
    fp.data.transform(fpM)
    bevel(fp, 0.0012, 3, angle=35)
    parts.append(fp)
    mag = join(parts, 'Mag')
    return mag


def optic():
    """'HX-1' holographic-style sight (original design). Returns (optic, lens, reticle)."""
    O = F('optic_black')
    parts = []
    z0 = RAIL_TOP
    yb0, yb1 = -0.0440, 0.0380
    # base / clamp hugging the rail
    base = extrude('opt_base', fillet([(yb0, z0 - 0.0068), (yb1, z0 - 0.0068), (yb1 + 0.0010, z0 + 0.0058),
                                       (yb0 - 0.0005, z0 + 0.0058)], [0.0015, 0.0015, 0.002, 0.002], 2),
                   -0.0150, 0.0150, 'X', mat=O)
    railv = L.pic_rail('opt_railcut', -0.08, 0.08, RAIL_Z, O, pitch=10, slot_w=0.0001, width_scale=1.03)
    boolean(base, railv, solver='MANIFOLD')
    # recoil lug & clamp bolt bosses
    bevel(base, 0.0006, 2)
    parts.append(base)
    # lower housing: electronics + battery at the front
    hs = [(yb0, z0 + 0.0056), (yb1 + 0.0040, z0 + 0.0056), (yb1 + 0.0040, z0 + 0.0150), (yb1 - 0.0040, z0 + 0.0205),
          (yb0, z0 + 0.0205)]
    hs = fillet(hs, [0.002, 0.003, 0.005, 0.004, 0.003], 3)
    hous = extrude('opt_house', hs, -0.0195, 0.0195, 'X', mat=O)
    hf = extrude('opt_house_t', fillet([(-0.0195, yb0), (0.0195, yb0), (0.0195, yb1 + 0.005), (-0.0195, yb1 + 0.005)],
                                       [0.004, 0.004, 0.009, 0.009], 4), -0.1, 0.2, 'Z')
    boolean(hous, hf, op='INTERSECT', solver='MANIFOLD')
    bevel(hous, 0.0008, 2)
    # its top is the floor of the hood's tunnel: sawtooth steps. The eye only sees their steep side, which faces backwards
    # and is in shadow when the sun is ahead, instead of a smooth deck that mirrors it right under the reticle
    top, saw, y = z0 + 0.0205, [], -0.0326
    while y < 0.0350:                         # past the front glass, until the housing slopes down
        saw += [(y, top - 0.00006), (y + 0.00152, top - 0.00095)]     # under the deck: no sliver of it is left on the crests
        y += 0.0016
    boolean(hous, extrude('opt_saw', saw + [(y, top - 0.00006), (y, top + 0.002), (-0.0326, top + 0.002)],
                          -0.0165, 0.0165, 'X'), solver='MANIFOLD')
    L.face_mat(hous, F('antiglare'), lambda c, n: abs(c.x) < 0.0167 and ((c.z > top - 0.0012 and -0.0335 < c.y < 0.0290)
                                                              or (c.z > top - 0.0036 and 0.0290 <= c.y)))
    parts.append(hous)
    # hood with window tunnel; side "ears" swept forward
    wz0, wz1 = SIGHT_Z - 0.0110, SIGHT_Z + 0.0110
    hood_f = fillet([(-0.0205, z0 + 0.0150), (0.0205, z0 + 0.0150), (0.0205, wz1 + 0.0010), (0.0160, wz1 + 0.0078),
                     (-0.0160, wz1 + 0.0078), (-0.0205, wz1 + 0.0010)], [0.002, 0.002, 0.006, 0.004, 0.004, 0.006], 4)
    hood = extrude('opt_hood', hood_f, -0.0340, 0.0300, 'Y', mat=O)
    hside = fillet([(-0.0340, z0 + 0.0150), (0.0300, z0 + 0.0150), (0.0300, wz1 - 0.0040), (0.0225, wz1 + 0.0082),
                    (-0.0270, wz1 + 0.0082), (-0.0340, wz1 + 0.0020)], [0.0, 0.0, 0.004, 0.004, 0.004, 0.003], 3)
    hs2 = extrude('opt_hside', hside, -0.03, 0.03, 'X')
    boolean(hood, hs2, op='INTERSECT', solver='MANIFOLD')
    wc = (wz0 + wz1) / 2
    win = extrude('opt_win', rrect(0.0300, wz1 - wz0, 0.0025, 3, 0, wc), -0.05, 0.05, 'Y')
    ch_r = L.loft('opt_chr', [[Vector((x, -0.0345, z)) for (x, z) in rrect(0.0345, wz1 - wz0 + 0.0045, 0.0035, 3, 0, wc)],
                              [Vector((x, -0.0305, z)) for (x, z) in rrect(0.0300, wz1 - wz0, 0.0025, 3, 0, wc)]])
    ch_f = L.loft('opt_chf', [[Vector((x, 0.0260, z)) for (x, z) in rrect(0.0300, wz1 - wz0, 0.0025, 3, 0, wc)],
                              [Vector((x, 0.0305, z)) for (x, z) in rrect(0.0345, wz1 - wz0 + 0.0045, 0.0035, 3, 0, wc)]])
    # decorative side flutes on the hood
    flutes = []
    for sx in (-1, 1):
        for k in range(3):
            flutes.append(L.slot_cutter('hfl', (sx * 0.0205, -0.0150 + k * 0.0, wz1 - 0.0028 - k * 0.0052),
                                        (sx, 0, 0), (0, 1, 0), 0.034, 0.0022, depth=0.0016))
    boolean(hood, [win], solver='MANIFOLD')
    boolean(hood, [ch_r], solver='MANIFOLD')
    boolean(hood, [ch_f], solver='MANIFOLD')
    boolean(hood, flutes, solver='MANIFOLD')
    bevel(hood, 0.0006, 2)
    # the same steps on the walls and the ceiling of the tunnel
    rings, y, step, cut = [], -0.0288, 0.0018, 0.0005
    while y + step < 0.0250:
        for yy, g in ((y, 0.00004), (y + step * 0.95, cut)):
            rings.append([Vector((x, yy, z)) for (x, z) in rrect(0.0300 + 2 * g, wz1 - wz0 + 2 * g, 0.0025, 2, 0, wc)])
        y += step
    boolean(hood, L.loft('opt_baffles', rings), solver='MANIFOLD')
    n = L.face_mat(hood, F('antiglare'), lambda c, n: abs(c.x) < 0.0179 and wz0 - 0.0027 < c.z < wz1 + 0.0027
                   and abs(n.y) < 0.97 and n.x * c.x + n.z * (c.z - wc) < 0)
    n += L.face_mat(hood, F('antiglare'), lambda c, n: -0.0290 < c.y < 0.0252 and abs(c.x) < 0.0158
                    and wz0 - 0.0008 < c.z < wz1 + 0.0008)
    L.log('HX-1 baffles: %d matt faces' % n)
    parts.append(hood)
    # battery tube (transverse, front-lower) with knurled cap on the left; its top stays under the floor of the tunnel
    bt = cyl('opt_batt', 0.0088, 0.0400, (0.0, yb1 - 0.0010, z0 + 0.0109), 'X', segs=32, mat=O)
    bevel(bt, 0.0006, 2)
    parts.append(bt)
    capk = L.knurl_cyl('opt_cap', 0.0093, 0.0050, (-0.0225, yb1 - 0.0010, z0 + 0.0109), 'X', segs=48, mat=O,
                       depth=0.00045)
    bevel(capk, 0.0003, 1)
    parts.append(capk)
    capr = cyl('opt_capr', 0.0070, 0.0024, (0.0210, yb1 - 0.0010, z0 + 0.0109), 'X', segs=24, mat=O)
    bevel(capr, 0.0004, 1)
    parts.append(capr)
    # rear buttons + left side button
    for sx in (-1, 1):
        b2 = extrude('opt_btn', rrect(0.0080, 0.0055, 0.0020, 3, sx * 0.0075, z0 + 0.0130), yb0 - 0.0030, yb0 + 0.0005,
                     'Y', mat=F('rubber'))
        bevel(b2, 0.0006, 2)
        parts.append(b2)
    sb = extrude('opt_sbtn', rrect(0.0090, 0.0050, 0.0020, 3, -0.0150, z0 + 0.0130), -0.0222, -0.0190, 'X',
                 mat=F('rubber'))
    bevel(sb, 0.0006, 2)
    parts.append(sb)
    # cross bolt nuts + throw lever (right side)
    for y in (-0.0300, 0.0200):
        nut = cyl('opt_nut', 0.0040, 0.0045, (0.0170, y, RAIL_Z + 0.0060), 'X', segs=6, mat=F('steel_nitride'))
        bevel(nut, 0.0004, 1)
        parts.append(nut)
    # hood screws (top) and the two that close the housing (left side)
    for (x, y) in ((-0.0105, -0.0200), (0.0105, -0.0200), (-0.0105, 0.0150), (0.0105, 0.0150)):
        parts.append(L.hex_screw('opt_scr', (x, y, wz1 + 0.0078), (0, 0, 1), r=0.0019, h=0.0006,
                                 mat=F('steel_nitride')))
    for y in (-0.0340, 0.0050):
        parts.append(L.hex_screw('opt_scr', (-0.0195, y, z0 + 0.0090), (-1, 0, 0), r=0.0019, h=0.0006,
                                 mat=F('steel_nitride')))
    lever = extrude('opt_lever', fillet([(0.0200, RAIL_Z + 0.0032), (-0.0330, RAIL_Z + 0.0048),
                                         (-0.0350, RAIL_Z + 0.0090), (0.0200, RAIL_Z + 0.0098)],
                                        [0.003, 0.002, 0.002, 0.003], 2), 0.0192, 0.0218, 'X', mat=O)
    bevel(lever, 0.0005, 2)
    parts.append(lever)
    opt = join(parts, 'Optic')
    lens_f = box('lens_f', (0.0313, 0.0016, wz1 - wz0 + 0.0011), (0, 0.0215, wc))
    lens_r = box('lens_r', (0.0313, 0.0016, wz1 - wz0 + 0.0011), (0, -0.0265, wc))
    lens = join([lens_f, lens_r], 'Lens')
    ret = reticle_mesh('Reticle', (0, 0.0203, SIGHT_Z))
    return opt, lens, ret

def reticle_mesh(name, c, r_in=0.00205, r_out=0.00245, dot=0.00032, ticks=True):
    bm = bmesh.new()
    cx, cy, cz = c
    n = 48
    outer = [bm.verts.new((cx + r_out * cos(2 * pi * i / n), cy, cz + r_out * sin(2 * pi * i / n))) for i in range(n)]
    inner = [bm.verts.new((cx + r_in * cos(2 * pi * i / n), cy, cz + r_in * sin(2 * pi * i / n))) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((outer[i], outer[j], inner[j], inner[i]))
    m = 16
    ctr = bm.verts.new((cx, cy, cz))
    dv = [bm.verts.new((cx + dot * cos(2 * pi * i / m), cy, cz + dot * sin(2 * pi * i / m))) for i in range(m)]
    for i in range(m):
        bm.faces.new((ctr, dv[i], dv[(i + 1) % m]))
    if ticks:
        for k in range(4):
            a = pi / 2 * k
            d = Vector((cos(a), 0, sin(a)))
            t = Vector((-sin(a), 0, cos(a)))
            p0 = Vector(c) + d * (r_in - 0.0007)
            p1 = Vector(c) + d * (r_in + 0.00005)
            w = 0.00014
            vs = [bm.verts.new(p0 - t * w), bm.verts.new(p1 - t * w), bm.verts.new(p1 + t * w),
                  bm.verts.new(p0 + t * w)]
            bm.faces.new(vs)
    # make all faces point toward -Y (the eye)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    return L.obj_from_bm(name, bm)


def buis():
    parts = []
    O = F('anod_black')
    # rear (folded) on the upper rail
    for (y0, y1, kind) in ((-0.0895, -0.0655, 'rear'), (0.3600, 0.3880, 'front')):
        base = extrude('buis_base', fillet([(y0, RAIL_Z + 0.0030), (y1, RAIL_Z + 0.0030), (y1, RAIL_TOP + 0.0040),
                                            (y0, RAIL_TOP + 0.0040)], [0.001, 0.001, 0.002, 0.002], 2),
                       -0.0128, 0.0128, 'X', mat=O)
        railv = L.pic_rail('buis_railcut', y0 - 0.01, y1 + 0.01, RAIL_Z, O, pitch=10, slot_w=0.0001,
                           width_scale=1.03)
        boolean(base, railv, solver='MANIFOLD')
        bevel(base, 0.0005, 2)
        parts.append(base)
        zt = RAIL_TOP + 0.0040
        if kind == 'rear':
            hinge = cyl('buis_hinge', 0.0026, 0.0200, (0, y0 + 0.0030, zt + 0.0006), 'X', segs=16, mat=O)
            leaf = extrude('buis_leaf', fillet([(-0.0085, y0 + 0.002), (0.0085, y0 + 0.002), (0.0070, y1 - 0.001),
                                                (-0.0070, y1 - 0.001)], [0.001, 0.001, 0.003, 0.003], 2),
                           zt, zt + 0.0028, 'Z', mat=O)
            ap = cyl('buis_ap', 0.0035, 0.0036, (0, y1 - 0.0055, zt + 0.0016), 'Z', segs=20)
            ap_in = cyl('buis_api', 0.0012, 0.01, (0, y1 - 0.0055, zt + 0.0016), 'Z', segs=12)
            boolean(leaf, [ap_in], solver='MANIFOLD')
            L.delete(ap)
            for o in (hinge, leaf):
                bevel(o, 0.0004, 2)
            parts += [hinge, leaf]
        else:
            hinge = cyl('buis_hinge', 0.0026, 0.0200, (0, y1 - 0.0030, zt + 0.0006), 'X', segs=16, mat=O)
            leaf = extrude('buis_leaf', fillet([(-0.0075, y0 + 0.001), (0.0075, y0 + 0.001), (0.0085, y1 - 0.002),
                                                (-0.0085, y1 - 0.002)], [0.003, 0.003, 0.001, 0.001], 2),
                           zt, zt + 0.0028, 'Z', mat=O)
            win = extrude('buis_win', rrect(0.0070, 0.010, 0.0015, 2, 0, y0 + 0.0110), zt - 0.01, zt + 0.01, 'Z')
            boolean(leaf, [win], solver='MANIFOLD')
            post = box('buis_post', (0.0018, 0.0080, 0.0018), (0, y0 + 0.0110, zt + 0.0012), mat=O)
            for o in (hinge, leaf, post):
                bevel(o, 0.0003, 1)
            parts += [hinge, leaf, post]
    return parts


def charm():
    """Barrio touch: split ring + short chain + brass bull medallion on the front QD (bottom)."""
    parts = []
    br = F('brass')
    st = F('steel_bare')
    qy, qz = 0.3800, -0.0255 - 0.0030
    ring = L.torus('ch_ring', 0.0045, 0.0007, (0, qy, qz - 0.0040), axis='X', seg_major=18, seg_minor=6, mat=st)
    parts.append(ring)
    z = qz - 0.0085
    for k in range(4):
        lk = L.torus('ch_link', 0.0022, 0.00048, (0, 0, 0), axis='X' if k % 2 == 0 else 'Y', seg_major=12,
                     seg_minor=5, mat=st)
        lk.data.transform(Matrix.Translation((0, qy, z)) @ Matrix.Diagonal((1, 1, 1.55, 1)))
        parts.append(lk)
        z -= 0.0058
    mc = Vector((0, qy, z - 0.0070))
    med = cyl('medal', 0.0085, 0.0022, mc, 'X', segs=28, mat=br)
    bevel(med, 0.0004, 2)
    loop = L.torus('medal_loop', 0.0018, 0.0005, (0, qy, mc.z + 0.0090), axis='X', seg_major=10, seg_minor=5, mat=br)
    parts += [med, loop]
    return parts, Vector((-0.0011, qy, mc.z))

def build():
    L.reset_scene()
    body = []
    body += upper_receiver()
    body += lower_receiver()
    body += pistol_grip()
    body += buffer_tube_and_stock()
    body += handguard()
    body += rail_panels()
    body += barrel_and_brake()
    body += small_parts()
    body += buis()
    ch_parts, medal_c = charm()
    body += ch_parts
    Body = join(body, 'Body')
    trig = trigger()
    chg = charging_handle()
    bolt = bolt_carrier()
    mag = magazine()
    opt, lens, ret = optic()
    objs = dict(Body=Body, Trigger=trig, ChargingHandle=chg, Bolt=bolt, Mag=mag, Optic=opt, Lens=lens, Reticle=ret)
    marks = dict(medal=medal_c)
    return objs, marks


# ------------------------------------------------------------------ grip origin & empties
def grip_point():
    W = Vector((0, -sin(GRIP_ANG), -cos(GRIP_ANG)))
    U = Vector((0, cos(GRIP_ANG), -sin(GRIP_ANG)))
    return GRIP_TOP + W * 0.044 + U * (-0.002)


def decals(shift):
    """Markings: original text/logos only."""
    D = os.path.join(L.BUILD, WID, 'decals')
    W = [255, 255, 255, 255]
    bull = bull_logo_items(0, 0, 1.0)
    specs = [
        {'name': 'mw_left', 'w': 1024, 'h': 512, 'items': [
            {'t': 'text', 'text': 'TORO-7', 'font': 'sans_bold', 'size': 150, 'xy': [512, 120], 'fill': W,
             'spacing': 14},
            {'t': 'text', 'text': 'BATTLE DE BARRIO', 'font': 'sans_bold', 'size': 62, 'xy': [512, 265], 'fill': W,
             'spacing': 8},
            {'t': 'text', 'text': 'CAL 5,56  ·  BdB-07-04211', 'font': 'mono_bold', 'size': 50, 'xy': [512, 365],
             'fill': W},
            {'t': 'line', 'pts': [[150, 200], [874, 200]], 'fill': W, 'width': 6},
        ]},
        {'name': 'mw_right', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'HECHO EN EL BARRIO', 'font': 'sans_bold', 'size': 70, 'xy': [512, 90], 'fill': W,
             'spacing': 6},
            {'t': 'text', 'text': 'BdB ARMS  ·  NO. 07', 'font': 'mono_bold', 'size': 52, 'xy': [512, 185],
             'fill': W},
        ]},
        {'name': 'sel_S', 'w': 128, 'h': 128, 'items': [
            {'t': 'text', 'text': 'S', 'font': 'sans_bold', 'size': 110, 'xy': [64, 64], 'fill': W}]},
        {'name': 'sel_1', 'w': 128, 'h': 128, 'items': [
            {'t': 'text', 'text': '1', 'font': 'sans_bold', 'size': 110, 'xy': [64, 64], 'fill': W}]},
        {'name': 'sel_R', 'w': 128, 'h': 128, 'items': [
            {'t': 'text', 'text': 'R', 'font': 'sans_bold', 'size': 110, 'xy': [64, 64], 'fill': W}]},
        {'name': 'optic_l', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BdB  HX-1', 'font': 'sans_bold', 'size': 120, 'xy': [600, 128], 'fill': W,
             'spacing': 8}] + bull_logo_items(40, 28, 2.0)},
        {'name': 'hg_logo', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'TORO', 'font': 'sans_bold', 'size': 150, 'xy': [620, 128], 'fill': W,
             'spacing': 30}] + bull_logo_items(60, 28, 2.0)},
        {'name': 'mag_side', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BdB  5,56  ·  30', 'font': 'sans_bold', 'size': 110, 'xy': [512, 128],
             'fill': W, 'spacing': 6}]},
        {'name': 'medal', 'w': 256, 'h': 256, 'items': bull_logo_items(28, 28, 2.0)},
        {'name': 'sticker', 'w': 512, 'h': 512, 'items': sticker_items()},
        # engraved index numbers on every other land of the handguard rail (read from behind the gun)
        {'name': 'rail_nums', 'w': RAIL_NUM_PX[0], 'h': RAIL_NUM_PX[1], 'items': [
            {'t': 'text', 'text': '%02d' % (2 * k + 2), 'font': 'mono_bold', 'size': 40,
             'xy': [RAIL_NUM_PX[0] // 2, round((RAIL_NUM_Y[1] - y) / (RAIL_NUM_Y[1] - RAIL_NUM_Y[0]) * RAIL_NUM_PX[1])],
             'fill': W} for k, y in enumerate(rail_number_lands())]},
        # small print on the left flat of the upper receiver
        {'name': 'up_left', 'w': 1536, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BdB ARMS S.L.  ·  POL. IND. SUR', 'font': 'sans_bold', 'size': 62, 'xy': [40, 76],
             'anchor': 'lm', 'fill': W, 'spacing': 5},
            {'t': 'text', 'text': 'LEA EL MANUAL ANTES DE USAR', 'font': 'mono_bold', 'size': 50, 'xy': [40, 180],
             'anchor': 'lm', 'fill': W, 'spacing': 3},
        ] + data_matrix_items(1290, 28, 200, seed=7)},
        # moulded into the right relief panel of the stock
        {'name': 'stock_r', 'w': 1344, 'h': 216, 'items': [
            {'t': 'text', 'text': 'TORO-7', 'font': 'sans_bold', 'size': 150, 'xy': [40, 112], 'anchor': 'lm',
             'fill': W, 'spacing': 10},
            {'t': 'text', 'text': 'CULATA M2 · 6 POS.', 'font': 'mono_bold', 'size': 62, 'xy': [1304, 70],
             'anchor': 'rm', 'fill': W, 'spacing': 3},
            {'t': 'text', 'text': 'BdB-26 · PA6-GF30', 'font': 'mono_bold', 'size': 62, 'xy': [1304, 154],
             'anchor': 'rm', 'fill': W, 'spacing': 3}]},
        # brightness keys of the sight
        {'name': 'opt_keys', 'w': 512, 'h': 128, 'items': [
            {'t': 'rect', 'box': [62, 56, 130, 72], 'fill': W},
            {'t': 'rect', 'box': [382, 56, 450, 72], 'fill': W},
            {'t': 'rect', 'box': [408, 30, 424, 98], 'fill': W}]},
    ]
    paths = L.render_decal_images(specs, D)
    s = shift
    def c(x, y, z):
        return (x - s.x, y - s.y, z - s.z)
    fill = (0.82, 0.82, 0.78)
    # magwell left (flared face, normal tilted slightly down)
    nl = Vector((-1, 0, 0.0292)).normalized()
    L.add_decal('mw_left', paths['mw_left'], c(-0.0154, 0.0548, -0.0555), nl, (0, 0, 1), 0.058, 0.029,
                kind='engrave', fill=fill, fill_amt=0.85)
    nr = Vector((1, 0, 0.0292)).normalized()
    L.add_decal('mw_right', paths['mw_right'], c(0.0154, 0.0548, -0.0560), nr, (0, 0, 1), 0.050, 0.0125,
                kind='engrave', fill=fill, fill_amt=0.6)
    # selector marks around the left hub (hub at y=-0.034, z=-0.024)
    L.add_decal('sel_S', paths['sel_S'], c(-0.0121, -0.0215, -0.0240), (-1, 0, 0), (0, 0, 1), 0.0042, 0.0042,
                kind='engrave', fill=(0.9, 0.9, 0.88))
    L.add_decal('sel_1', paths['sel_1'], c(-0.0121, -0.0340, -0.0132), (-1, 0, 0), (0, 0, 1), 0.0040, 0.0040,
                kind='engrave', fill=(0.9, 0.9, 0.88))
    L.add_decal('sel_R', paths['sel_R'], c(-0.0121, -0.0458, -0.0300), (-1, 0, 0), (0, 0, 1), 0.0042, 0.0042,
                kind='engrave', fill=(0.75, 0.05, 0.03))
    # optic hood left side
    L.add_decal('optic_l', paths['optic_l'], c(-0.0195, 0.0130, RAIL_TOP + 0.0130), (-1, 0, 0), (0, 0, 1), 0.030, 0.0075,
                kind='engrave', fill=fill, fill_amt=0.7)
    # handguard left, front
    L.add_decal('hg_logo', paths['hg_logo'], c(-0.0215, 0.3700, 0.0), (-1, 0, 0), (0, 0, 1), 0.034, 0.0085,
                kind='engrave', fill=fill, fill_amt=0.5)
    # magazine left side (moulded lettering, no fill)
    L.add_decal('mag_side', paths['mag_side'], c(-0.0112, 0.0700, -0.1500), (-1, 0, 0), (0, 0, 1), 0.040, 0.010,
                kind='engrave', fill=(0.12, 0.12, 0.12), fill_amt=0.5)
    # brass medal: engraved bull
    L.add_decal('medal', paths['medal'], c(*mc_global(s)), (-1, 0, 0), (0, 0, 1), 0.0130, 0.0130,
                kind='engrave', fill=(0.08, 0.05, 0.02), fill_amt=0.8, depth=0.002)
    # vinyl sticker in the relief panel of the stock (left side)
    L.add_decal('sticker', paths['sticker'], c(-0.0190, -0.2470, BT_Z + 0.0005), (-1, 0, 0), (0, 0, 1), 0.0125,
                0.0125, kind='sticker', depth=0.004)
    L.add_decal('stock_r', paths['stock_r'], c(0.0190, -0.2260, BT_Z + 0.0005), (1, 0, 0), (0, 0, 1), 0.0560,
                0.0090, kind='engrave', depth=0.004, fill=(0.10, 0.085, 0.06), fill_amt=0.55)
    # rail index numbers (top of the lands only: the slots are deeper than the projection)
    L.add_decal('rail_nums', paths['rail_nums'], c(0, (RAIL_NUM_Y[0] + RAIL_NUM_Y[1]) / 2, RAIL_TOP), (0, 0, 1),
                (0, 1, 0), 0.0100, RAIL_NUM_Y[1] - RAIL_NUM_Y[0], kind='engrave', depth=0.0010, fill=fill,
                fill_amt=0.75)
    L.add_decal('up_left', paths['up_left'], c(-0.0127, 0.0210, 0.0052), (-1, 0, 0), (0, 0, 1), 0.0600, 0.0100,
                kind='engrave', depth=0.0030, fill=fill, fill_amt=0.7)
    L.add_decal('opt_keys', paths['opt_keys'], c(0, -0.0470, RAIL_TOP + 0.0130), (0, -1, 0), (0, 0, 1), 0.0240,
                0.0060, kind='paint', depth=0.0050, color=(0.72, 0.72, 0.70))


MEDAL_C = [None]
RAIL_NUM_Y = (0.0950, 0.3550)            # span of the numbered lands along the handguard rail
RAIL_NUM_PX = (120, 3120)                # 12 px / mm


def rail_number_lands():
    """Centres (y) of every other land of the handguard rail, between the first slot and the front sight."""
    out = []
    y = HG_Y0 + 0.0060 + 0.0050
    k = 0
    while y < RAIL_NUM_Y[1] - 0.004:
        if k % 2 == 1:
            out.append(y)
        y += 0.0100
        k += 1
    return out


def data_matrix_items(x0, y0, size, n=12, seed=1):
    """Decorative 2D code (random cells with a solid L border): a part-tracking mark, not a real code."""
    import random
    rnd = random.Random(seed)
    W = [255, 255, 255, 255]
    c = size / n
    items = []
    for i in range(n):
        for j in range(n):
            on = i == 0 or j == n - 1 or ((i == n - 1 or j == 0) and (i + j) % 2 == 0) or \
                (0 < i < n - 1 and 0 < j < n - 1 and rnd.random() < 0.5)
            if on:
                items.append({'t': 'rect', 'box': [x0 + i * c, y0 + j * c, x0 + (i + 1) * c, y0 + (j + 1) * c],
                              'fill': W})
    return items


def mc_global(s):
    m = MEDAL_C[0]
    return (m.x, m.y, m.z)


def bull_logo_items(ox, oy, k):
    """Original stylised bull head (polygon set) in a 100x100 box scaled by k at offset."""
    def P(pts):
        return [[ox + x * k, oy + y * k] for (x, y) in pts]
    W = [255, 255, 255, 255]
    T = [0, 0, 0, 0]
    horn_l = [(34, 40), (22, 37), (12, 30), (6, 19), (7, 8), (12, 17), (19, 25), (29, 30), (38, 33)]
    horn_r = [(100 - x, y) for (x, y) in horn_l]
    head = [(30, 32), (70, 32), (75, 44), (68, 66), (60, 86), (40, 86), (32, 66), (25, 44)]
    ear_l = [(27, 42), (13, 46), (26, 53)]
    ear_r = [(100 - x, y) for (x, y) in ear_l]
    eye_l = [(36, 52), (46, 55), (45, 59), (37, 56)]
    eye_r = [(100 - x, y) for (x, y) in eye_l]
    return [{'t': 'poly', 'pts': P(horn_l), 'fill': W}, {'t': 'poly', 'pts': P(horn_r), 'fill': W},
            {'t': 'poly', 'pts': P(ear_l), 'fill': W}, {'t': 'poly', 'pts': P(ear_r), 'fill': W},
            {'t': 'poly', 'pts': P(head), 'fill': W},
            {'t': 'poly', 'pts': P(eye_l), 'fill': T}, {'t': 'poly', 'pts': P(eye_r), 'fill': T},
            {'t': 'ellipse', 'box': [ox + 42 * k, oy + 76 * k, ox + 47 * k, oy + 81 * k], 'fill': T},
            {'t': 'ellipse', 'box': [ox + 53 * k, oy + 76 * k, ox + 58 * k, oy + 81 * k], 'fill': T}]


def sticker_items():
    """Round vinyl sticker: red disc, white ring, black bull, 'BARRIO' arc-ish text."""
    R = [196, 32, 30, 255]
    Wt = [240, 236, 226, 255]
    K = [22, 22, 22, 255]
    items = [{'t': 'ellipse', 'box': [8, 8, 504, 504], 'fill': Wt},
             {'t': 'ellipse', 'box': [26, 26, 486, 486], 'fill': R},
             {'t': 'ellipse', 'box': [60, 60, 452, 452], 'outline': Wt, 'width': 6}]
    for it in bull_logo_items(106, 70, 3.0):
        it = dict(it)
        if it.get('fill') == [255, 255, 255, 255]:
            it['fill'] = K
        elif it.get('fill') == [0, 0, 0, 0]:
            it['fill'] = R
        items.append(it)
    items.append({'t': 'text', 'text': 'BARRIO', 'font': 'sans_bold', 'size': 74, 'xy': [256, 420], 'fill': Wt,
                  'spacing': 4})
    return items


def main():
    t0 = time.time()
    objs, marks = build()
    gp = grip_point()
    MEDAL_C[0] = marks['medal']
    for o in objs.values():
        o.data.transform(Matrix.Translation(-gp))
    for o in objs.values():
        L.log('%-15s tris %6d' % (o.name, L.tri_count(o)))
    L.log('total tris %d' % sum(L.tri_count(o) for o in objs.values()))
    if PREVIEW:
        L.clay_preview([o for o in objs.values()], os.path.join(L.BUILD, WID, 'clay'), views=('side',), samples=24)
        L.make_world('studio', rot_z=60, strength=1.0)
        for nm, tgt, off, lens in (('stock', (0, -0.215, -0.030), (-0.26, -0.24, 0.13), 60),
                                   ('fpv', (0, 0.060, 0.030), (-0.10, -0.42, 0.16), 45)):
            L.make_camera('Cam_' + nm, Vector(tgt) - gp + Vector(off), Vector(tgt) - gp, lens=lens)
            L.render_still(os.path.join(L.BUILD, WID, 'clay_%s.png' % nm), res=(1200, 675), samples=24)
        return

    def P(x, y, z):
        return Vector((x, y, z)) - gp
    # pivots
    L.set_origin(objs['Mag'], P(0, 0.0553, -0.0838))
    L.set_origin(objs['Bolt'], P(0, -0.0050, 0.0030))
    L.set_origin(objs['ChargingHandle'], P(0, -0.0815, 0.0200))
    L.set_origin(objs['Trigger'], P(0, -0.0040, -0.0220))
    for k in ('Optic', 'Lens', 'Reticle'):
        L.set_origin(objs[k], P(0, -0.0030, RAIL_TOP))
    # markings
    decals(gp)
    # textures
    bake_objs = [objs[k] for k in ('Body', 'Optic', 'Mag', 'Bolt', 'ChargingHandle', 'Trigger')]
    weights = {'Optic': 1.15, 'ChargingHandle': 1.1, 'Bolt': 0.45, 'Trigger': 1.0, 'Mag': 0.9, 'Body': 1.0}
    eye = P(-0.045, -0.105, SIGHT_Z + 0.040)
    mat, paths = L.bake_weapon_textures(bake_objs, WID, res=4096, quick=QUICK,
                                        hide=[objs['Lens'], objs['Reticle']], weights=weights,
                                        extra_fns=extra_fns(), island_weight=L.fp_island_weight(eye))
    L.split_lens(objs['Lens'], L.make_lens_materials(WID, coat=(0.34, 0.60, 0.50)))
    L.assign_mat(objs['Reticle'], L.make_emissive_material('M_Reticle', strength=8.0))
    for d in list(L.DECALS):
        L.delete(d['empty'])
    # hierarchy
    root = L.empty(WID)
    for k in ('Body', 'Optic', 'Lens', 'Reticle', 'Mag', 'Bolt', 'ChargingHandle', 'Trigger'):
        L.parent_keep(objs[k], root)
    pts = {
        'Muzzle': P(0, 0.5062, 0.0),
        'ADS': P(0, -0.0265 - 0.0800, SIGHT_Z),
        'Eject': P(0.0135, 0.0140, 0.0030),
        'LeftHand': P(0, 0.2550, -0.0010),
    }
    for k, v in pts.items():
        e = L.empty(k, v, size=0.01)
        L.parent_keep(e, root)
    if not NOARMS:
        import bdb_arms
        arms = bdb_arms.attach_arms(WID, objs, pts, pose=ARM_POSE)
        L.parent_keep(arms, root)
    out = os.path.join(L.OUT_DIR, WID + '.glb')
    L.export_glb(root, out)
    meta = {
        'display_name': 'TORO-7',
        'required_nodes': ['Muzzle', 'ADS', 'Eject', 'LeftHand', 'Body', 'Optic', 'Lens', 'Reticle', 'Mag', 'Bolt',
                           'ChargingHandle', 'Trigger'] + ([] if NOARMS else ['Arms', 'Arm_R', 'Arm_L']),
        'sight_objects': ['Reticle'],
        'textures': {'atlas': '4096 base/normal/ORM (webp)' if not QUICK else '1024 (quick)',
                     'lens': '512 RGBA (webp)', 'arms': 'shared: arms.glb'},
        'notes': ('Assault rifle. Bolt = bolt carrier (visible in ejection port, slides -Z ~0.075 m); '
                  'ChargingHandle = extra animatable part (pull -Z ~0.06 m); Mag pivot at magwell mouth; '
                  'Trigger pivot at trigger pin (rotate about X). Reticle = emissive ring+dot inside the HX-1 '
                  'holographic-style sight; ADS 8 cm behind the rear lens on the sight line. Lens = two '
                  'single-sided panes: M_Lens (eye side, RGBA glass map) and M_LensCoat (front coating).'),
        'render': {
            'detail': {'target': list(P(0, 0.005, 0.010)), 'offset': [-0.26, 0.10, 0.13], 'lens': 50},
            'detail_r': {'target': list(P(0, 0.000, 0.000)), 'offset': [0.26, 0.06, 0.08], 'lens': 50},
            # = vm.hip of WeaponDefs.js: offset (x, y, -z), rot (rx, -rz, ry)
            'fp': {'offset': [0.118, -0.197, 0.26], 'rot': [1.2, -4.0, 5.0], 'fov': 56, 'env_rot': 200,
                   'env_strength': 1.0},
        },
    }
    with open(os.path.join(L.BUILD, WID, 'meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    L.log('build+bake+export %.1fs' % (time.time() - t0))
    if not NORENDER:
        L.run_verify(WID, render=True, quick=QUICK,
                     views='side,34,fp,ads,detail,detail_r' if not NOARMS else 'side,34,ads,detail,detail_r')
    else:
        L.run_verify(WID, render=False)


# First-person arms pose (weapon space: origin = grip point, X right, Y forward, Z up). See bdb_arms.pose_hand.
_W = Vector((0, -sin(GRIP_ANG), -cos(GRIP_ANG)))      # down the grip
_U = Vector((0, cos(GRIP_ANG), -sin(GRIP_ANG)))       # forward, perpendicular to the grip
_PHI = radians(10.0)                                  # back of the hand turned toward the rear
_ZB = Vector((cos(_PHI), 0, 0)) - _U * sin(_PHI)
_FW = _U * cos(_PHI) + Vector((sin(_PHI), 0, 0))
ARM_POSE = {
    'R': {
        'search': {'axis': tuple(_W), 'front': tuple(_U), 'center': (0.0, 0.0, 0.0),
                   'phi': [0, 10, 20, 30], 'psi': [-12, 0, 12],
                   's': [-0.022, -0.014, -0.006], 'u': [-0.030, -0.020, -0.010, 0.0],
                   'x': [0.024, 0.030, 0.036], 'wrist_free': 40.0,
                   'wrap': ('middle', 'ring', 'pinky'), 'index_target': (0.0, 0.0748, 0.0330),
                   'web': tuple(_W * -0.038 + _U * -0.027)},
        'approach': False,
        'fingers': {'index': {'mode': 'reach', 'target': (0.0, 0.0748, 0.0330), 'pad_t': 0.55,
                              'ranges': [(-15, 70), (0, 100), (0, 75)], 'abd': (-12, 12, 5)}},
        'spread': {'middle': 0.0, 'ring': 0.0, 'pinky': -2.0},
        'max_wrist': 60.0,
        'thumb': {'mode': 'reach', 'target': (-0.0128, 0.0330, 0.0470), 'pad_t': 0.6, 'roll': (-110, 30, 15)},
        'elbow': (0.15, -0.28, -0.12),
    },
    'L': {
        'search': {'axis': (0.0, 1.0, 0.0), 'front': (0.0, 0.0, -1.0), 'center': (0.0, 0.3248, 0.0775),
                   'phi': [-80, -65, -50, -35], 'psi': [-12, 0, 12],
                   's': [-0.012, 0.0, 0.012], 'u': [0.010, 0.020, 0.030], 'x': [0.020, 0.028, 0.036],
                   'wrist_free': 40.0, 'wrap': ('index', 'middle', 'ring', 'pinky'),
                   'palm_target': (-0.004, 0.3248, 0.050)},
        'max_wrist': 60.0,
        'approach': False,
        'fingers': {},
        'thumb': {'mode': 'reach', 'target': (-0.0245, 0.3850, 0.0880), 'pad_t': 0.6},
        'elbow': (-0.13, 0.12, -0.21),
    },
}


def extra_fns():
    """Per-finish extra shader layers (grip stippling)."""
    def stipple(nb, ch):
        P = ch['P']
        cells = nb.voronoi(P, 1400.0, feature='F1', rand=0.9)
        bumps = nb.smooth(0.15, 0.55, cells)
        tex = nb.mul(nb.sub(1.0, bumps), 0.00007)
        ch['height'] = nb.add(ch['height'], tex)
        ch['rough'] = nb.add(ch['rough'], nb.mul(bumps, 0.06))
    gp = grip_point()

    def stock_tex(nb, ch):
        """Stock moulding: coarse texture panels (cheek rest and both flanks) inside smooth borders, the mould
        parting line along the top, and darker handling grime where the cheek and the hand rest."""
        P = ch['P']
        x, y, z = nb.sep(P)
        yd, zd = nb.add(y, gp.y), nb.add(z, gp.z)                # design frame (bore axis z = 0)
        ax = nb.absf(x)
        zc = BT_Z

        def band(v, a, b, e=0.0012):
            return nb.mul(nb.smooth(a - e, a + e, v), nb.inv(nb.smooth(b - e, b + e, v)))
        along = band(yd, STOCK_Y1 + 0.0260, STOCK_Y0 - 0.0300)
        cheek = nb.mul(nb.mul(along, nb.smooth(zc + 0.0255, zc + 0.0275, zd)), nb.inv(nb.smooth(0.0118, 0.0136, ax)))
        flank = nb.mul(nb.mul(band(yd, STOCK_Y1 + 0.0100, STOCK_Y0 - 0.0100), band(zd, zc + 0.0125, zc + 0.0235, 0.0008)),
                       nb.smooth(0.0150, 0.0175, ax))
        panel = nb.mx(cheek, flank)
        cells = nb.voronoi(P, 980.0, feature='F1', rand=0.85)
        bumps = nb.inv(nb.smooth(0.12, 0.50, cells))
        fine = nb.inv(nb.smooth(0.15, 0.55, nb.voronoi(P, 1400.0, feature='F1', rand=0.9)))
        part = nb.mul(nb.inv(nb.smooth(0.00025, 0.00055, ax)), nb.smooth(zc + 0.020, zc + 0.026, zd))
        h = ch['height']
        h = nb.add(h, nb.mul(nb.mul(bumps, panel), 0.00009))
        h = nb.add(h, nb.mul(nb.mul(fine, nb.inv(panel)), 0.00004))
        h = nb.sub(h, nb.mul(panel, 0.00010))                    # the panels sit a little below their borders
        h = nb.add(h, nb.mul(part, 0.00009))
        ch['height'] = h
        ch['rough'] = nb.add(ch['rough'], nb.sub(nb.mul(nb.mul(bumps, panel), 0.10), nb.mul(nb.inv(panel), 0.05)))
        soil = nb.smooth(0.42, 0.75, nb.noise(P, 30.0, 4.0, 0.62))
        col = nb.mixc(nb.mul(panel, 0.30), ch['col'], (0.060, 0.047, 0.032))      # dirt held by the texture
        col = nb.mixc(nb.mul(nb.mul(soil, cheek), 0.35), col, (0.035, 0.028, 0.020))
        col = nb.mixc(nb.mul(part, 0.35), col, (0.30, 0.25, 0.18))
        ch['col'] = col
    out = {}
    for k, p in L.FIN_REG.items():
        if k.startswith('F_poly_fde'):
            out[k] = stock_tex if p.get('grime') == 0.75 else stipple
    return out


if __name__ == '__main__':
    main()
