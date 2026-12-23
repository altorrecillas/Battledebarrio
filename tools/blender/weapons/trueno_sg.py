"""
trueno_sg.py - TRUENO-12 pump-action shotgun (Battle de Barrio). Original design.

    blender -b --factory-startup -P trueno_sg.py -- [--preview] [--quick] [--noarms] [--norender]

12-gauge pump: black anodised receiver with a short top rail and a ghost-ring rear sight, parkerised
barrel and under-barrel tube magazine, walnut pump forend (ring-grooved) and walnut pistol-grip stock
with a pyrographed bull, rubber recoil pad, left side-saddle carrying four red shells (the front one is
the separate node 'Shell' for reload animation), fibre-optic front sight (emissive 'SightDots').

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

WID = 'trueno_sg'
ARGS = L.script_args()
QUICK = '--quick' in ARGS
PREVIEW = '--preview' in ARGS
NOARMS = '--noarms' in ARGS
NORENDER = '--norender' in ARGS

# ------------------------------------------------------------------ key dimensions
RC_Y0, RC_Y1 = -0.0900, 0.1100       # receiver
RC_ZB, RC_ZT = -0.0340, 0.0240
RC_HW = 0.0150
RAIL_Z = RC_ZT
RAIL_TOP = RAIL_Z + 0.0094
BAR_R = 0.0102
BAR_Y1 = 0.5750
TUBE_Z, TUBE_R = -0.0250, 0.0110
PUMP_Y0, PUMP_Y1 = 0.2400, 0.4000
PUMP_ZC = -0.0310
SIGHT_Z = 0.0380
GR_Y = -0.0720                       # ghost-ring aperture
FS_Y = 0.5540                        # front fibre rear end
TRIG_DY = -0.0400                    # trigger group sits at the rear of the receiver (classic stock)
WR_C = Vector((0, -0.1250, -0.0380))  # wrist (semi-pistol grip) centre = right-hand grip point
WR_ANG = radians(50.0)
W_AX = Vector((0, -sin(WR_ANG), -cos(WR_ANG)))   # along the wrist, down-back
U_AX = Vector((0, cos(WR_ANG), -sin(WR_ANG)))    # wrist 'front' (where the fingers wrap)
X_AX = Vector((1, 0, 0))
SHELL_YS = (-0.0400, -0.0160, 0.0080, 0.0320)
SHELL_X = -0.0285

L.FINISH.update({
    'shell_red': L.surf(base=L.hexcol('#8e1a16'), base_var=0.06, mottle=0.05, rough=0.42, rough_var=0.08, metal=0.0,
                        wear=0.3, wear_col=L.hexcol('#b8463a'), wear_metal=0.0, wear_rough=0.5, edge_lighten=1.0,
                        scratch=0.25, grime=0.45, dust=0.25, smudge=0.3),
})




# ------------------------------------------------------------------ receiver
def receiver():
    A = F('anod_black')
    side = fillet([(RC_Y0, RC_ZB + 0.004), (RC_Y0 + 0.006, RC_ZB), (RC_Y1, RC_ZB), (RC_Y1, RC_ZT),
                   (RC_Y0 + 0.010, RC_ZT), (RC_Y0, RC_ZT - 0.006)], [0.002, 0.003, 0.0012, 0.0012, 0.004, 0.003], 3)
    r = extrude('receiver', side, -RC_HW, RC_HW, 'X', mat=A)
    front = fillet([(-RC_HW, RC_ZB), (RC_HW, RC_ZB), (RC_HW, 0.0150), (0.0110, RC_ZT + 0.0004),
                    (-0.0110, RC_ZT + 0.0004), (-RC_HW, 0.0150)], [0.002, 0.002, 0.005, 0.002, 0.002, 0.005], 3)
    boolean(r, extrude('rc_f', front, -0.3, 0.3, 'Y'), op='INTERSECT', solver='MANIFOLD')
    cuts = [extrude('eport', fillet([(0.0150, -0.0100), (0.0800, -0.0100), (0.0800, 0.0150), (0.0150, 0.0150)],
                                    0.003, 3), 0.0040, 0.03, 'X'),
            extrude('lport', fillet([(-0.0110, 0.0200), (0.0110, 0.0200), (0.0110, 0.0960), (-0.0110, 0.0960)],
                                    0.004, 3), RC_ZB - 0.01, -0.0170, 'Z'),
            cyl('bore_in', BAR_R + 0.0002, 0.06, (0, RC_Y1, 0), 'Y', segs=32),
            cyl('tube_in', TUBE_R + 0.0002, 0.06, (0, RC_Y1, TUBE_Z), 'Y', segs=28)]
    for sx in (-1, 1):       # shallow lightening flutes along the receiver sides
        x0, x1 = sorted((sx * (RC_HW - 0.0006), sx * 0.04))
        for z in (0.0185, -0.0270):
            cuts.append(extrude('flute', fillet([(-0.0700, z - 0.0018), (0.0980, z - 0.0018), (0.0980, z + 0.0018),
                                                  (-0.0700, z + 0.0018)], 0.0016, 2), x0, x1, 'X'))
    boolean(r, cuts, solver='MANIFOLD')
    bevel(r, 0.0007, 2)
    rail = L.pic_rail('rc_rail', -0.0300, 0.0950, RAIL_Z, A, first=-0.0260)
    bevel(rail, 0.0004, 1)
    boolean(r, rail, op='UNION', solver='MANIFOLD')
    parts = [r]
    # elevator visible in the loading port
    el = box('elevator', (0.0190, 0.0700, 0.0016), (0, 0.0580, -0.0190), mat=F('steel_park'))
    bevel(el, 0.0004, 1)
    parts.append(el)
    # trigger-group plate + guard + cross-bolt safety
    tg = extrude('tg_plate', fillet([(-0.0900, RC_ZB + 0.001), (-0.0140, RC_ZB + 0.001), (-0.0140, RC_ZB - 0.0050),
                                     (-0.0900, RC_ZB - 0.0050)], 0.0015, 2), -0.0110, 0.0110, 'X', mat=F('poly_black'))
    g = extrude('tguard', fillet([(-0.0180, -0.0360), (-0.0180, -0.0600), (-0.0250, -0.0690), (-0.0700, -0.0690),
                                  (-0.0820, -0.0580), (-0.0900, -0.0400), (-0.0900, -0.0360)],
                                 [0.0, 0.003, 0.006, 0.008, 0.008, 0.003, 0.0], 4),
                -0.0055, 0.0055, 'X', mat=F('poly_black'))
    boolean(g, extrude('tgh', fillet([(-0.0740, -0.0635), (-0.0245, -0.0635), (-0.0245, -0.0350), (-0.0800, -0.0350),
                                      (-0.0800, -0.0560)], [0.006, 0.004, 0.0, 0.0, 0.005], 4), -0.02, 0.02, 'X'),
            solver='MANIFOLD')
    boolean(tg, g, op='UNION', solver='MANIFOLD')
    bevel(tg, 0.0006, 2)
    parts.append(tg)
    saf = cyl('safety', 0.0030, 0.0150, (0, -0.0212, -0.0470), 'X', segs=20, mat=F('steel_park'))
    bevel(saf, 0.0004, 1)
    ring = cyl('safety_red', 0.0031, 0.0010, (-0.0071, -0.0212, -0.0470), 'X', segs=20, mat=F('paint_red'))
    rel = extrude('slide_rel', rrect(0.0070, 0.0040, 0.0015, 3, -0.0125, -0.0290), -RC_HW - 0.0014, -RC_HW + 0.0004,
                  'X', mat=F('steel_park'))
    bevel(rel, 0.0004, 2)
    parts.append(rel)
    parts += [saf, ring]
    # pins
    for (y, z) in ((-0.0780, -0.0280), (-0.0300, -0.0280)):
        for sx in (-1, 1):
            parts.append(L.pin_head('pin', (sx * RC_HW, y, z), (sx, 0, 0), r=0.0024, h=0.0006, mat=F('steel_park')))
    return parts


def ghost_ring():
    A = F('steel_park')
    base = extrude('gr_base', fillet([(-0.0880, RC_ZT - 0.001), (-0.0580, RC_ZT - 0.001), (-0.0600, RC_ZT + 0.0075),
                                      (-0.0880, RC_ZT + 0.0075)], [0.0, 0.0, 0.002, 0.002], 2), -0.0110, 0.0110, 'X',
                   mat=A)
    bevel(base, 0.0005, 2)
    parts = [base]
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.0078, sx * 0.0108))
        ear = extrude('gr_ear', fillet([(-0.0800, RC_ZT + 0.006), (-0.0640, RC_ZT + 0.006), (-0.0640, SIGHT_Z + 0.004),
                                        (-0.0700, SIGHT_Z + 0.0085), (-0.0800, SIGHT_Z + 0.0085)],
                                       [0.0, 0.0, 0.002, 0.003, 0.002], 3), x0, x1, 'X', mat=A)
        bevel(ear, 0.0004, 2)
        parts.append(ear)
    post = extrude('gr_post', fillet([(GR_Y - 0.0030, RC_ZT + 0.006), (GR_Y + 0.0030, RC_ZT + 0.006),
                                      (GR_Y + 0.0018, SIGHT_Z - 0.0040), (GR_Y - 0.0018, SIGHT_Z - 0.0040)], 0.0005, 1),
                   -0.0016, 0.0016, 'X', mat=A)
    parts.append(post)
    rg = L.torus('gr_ring', 0.0043, 0.0013, (0, GR_Y, SIGHT_Z), 'Y', seg_major=28, seg_minor=8, mat=A)
    parts.append(rg)
    parts.append(L.hex_screw('gr_screw', (0.0, -0.0835, RC_ZT + 0.0075), (0, 0, 1), r=0.0018, h=0.0005, mat=A))
    return parts


# ------------------------------------------------------------------ barrel, tube, front sight
def barrel_tube():
    S = F('steel_park')
    parts = []
    bar = lathe('barrel', [(0.0900, 0), (0.0900, BAR_R), (BAR_Y1 - 0.0008, BAR_R), (BAR_Y1, BAR_R - 0.0006),
                           (BAR_Y1, 0.0094), (BAR_Y1 - 0.0004, 0.0093), (BAR_Y1 - 0.0300, 0.0093),
                           (BAR_Y1 - 0.0300, 0)], segs=40, axis='Y', mat=S)
    parts.append(bar)
    tube = lathe('magtube', [(0.1050, 0), (0.1050, TUBE_R), (0.5300, TUBE_R), (0.5300, 0)], segs=32, axis='Y', mat=S,
                 center=(0, 0, TUBE_Z))
    parts.append(tube)
    cap = L.knurl_cyl('tube_cap', 0.0121, 0.0200, (0, 0.5400, TUBE_Z), 'Y', segs=40, mat=S, depth=0.0004)
    bevel(cap, 0.0004, 1)
    parts.append(cap)
    ce = lathe('cap_end', [(0.5500, 0), (0.5500, 0.0118), (0.5530, 0.0108), (0.5545, 0.0060), (0.5545, 0)], segs=32,
               axis='Y', mat=S, center=(0, 0, TUBE_Z))
    parts.append(ce)
    sl = L.torus('sling_loop', 0.0070, 0.0017, (0, 0.5400, TUBE_Z - 0.0185), 'Y', seg_major=20, seg_minor=6,
                 mat=F('steel_bare'))
    parts.append(sl)
    # barrel band
    band = extrude('band', fillet([(-0.0095, TUBE_Z - 0.0060), (0.0095, TUBE_Z - 0.0060), (0.0095, 0.0050),
                                   (-0.0095, 0.0050)], [0.006, 0.006, 0.005, 0.005], 3), 0.4950, 0.5130, 'Y', mat=S)
    boolean(band, [cyl('bb_b', BAR_R + 0.0001, 0.05, (0, 0.504, 0), 'Y', segs=32),
                   cyl('bb_t', TUBE_R + 0.0001, 0.05, (0, 0.504, TUBE_Z), 'Y', segs=32)], solver='MANIFOLD')
    band2 = join([band, cyl('bb_b2', BAR_R + 0.0012, 0.0180, (0, 0.5040, 0), 'Y', segs=32, mat=S),
                  cyl('bb_t2', TUBE_R + 0.0012, 0.0180, (0, 0.5040, TUBE_Z), 'Y', segs=32, mat=S)], 'band')
    bevel(band2, 0.0005, 1)
    parts.append(band2)
    parts.append(L.hex_screw('band_screw', (0.0095, 0.5040, -0.0100), (1, 0, 0), r=0.0022, h=0.0008, mat=S))
    # front sight: ramp base clamped on the barrel, protective wings, post with the fibre on top
    zb = BAR_R
    fb = extrude('fs_base', fillet([(0.5400, zb - 0.0030), (0.5700, zb - 0.0030), (0.5700, zb + 0.0085),
                                    (0.5520, zb + 0.0060), (0.5400, zb + 0.0012)], [0.001, 0.001, 0.0015, 0.004, 0.002],
                                   3), -0.0062, 0.0062, 'X', mat=S)
    fbf = fillet([(-0.0062, -0.004), (0.0062, -0.004), (0.0062, zb + 0.0040), (0.0040, zb + 0.0090),
                  (-0.0040, zb + 0.0090), (-0.0062, zb + 0.0040)], [0.002, 0.002, 0.003, 0.0015, 0.0015, 0.003], 3)
    boolean(fb, extrude('fs_bf', fbf, 0.50, 0.60, 'Y'), op='INTERSECT', solver='MANIFOLD')
    boolean(fb, cyl('fs_bore', BAR_R + 0.0001, 0.05, (0, 0.555, 0), 'Y', segs=32), solver='MANIFOLD')
    bevel(fb, 0.0004, 2)
    parts.append(fb)
    parts.append(L.hex_screw('fs_screw', (0.0062, 0.5620, zb + 0.0010), (1, 0, 0), r=0.0016, h=0.0005, mat=S))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.0040, sx * 0.0058))
        wing = extrude('fs_wing', fillet([(0.5500, zb + 0.0050), (0.5690, zb + 0.0070), (0.5690, SIGHT_Z + 0.0010),
                                          (0.5640, SIGHT_Z + 0.0045), (0.5560, SIGHT_Z + 0.0045),
                                          (0.5530, SIGHT_Z - 0.0010)], [0.0, 0.0, 0.002, 0.002, 0.002, 0.003], 3),
                       x0, x1, 'X', mat=S)
        boolean(wing, cyl('fs_wh', 0.0022, 0.02, (sx * 0.005, 0.5610, zb + 0.0170), 'X', segs=14), solver='MANIFOLD')
        bevel(wing, 0.0003, 1)
        parts.append(wing)
    blade = extrude('fs_blade', fillet([(FS_Y - 0.0010, zb + 0.0060), (0.5670, zb + 0.0060),
                                        (0.5670, SIGHT_Z + 0.0005), (0.5640, SIGHT_Z + 0.0019),
                                        (FS_Y - 0.0010, SIGHT_Z + 0.0019)], [0.0, 0.0, 0.0015, 0.0008, 0.0004], 2),
                    -0.0015, 0.0015, 'X', mat=S)
    boolean(blade, cyl('fs_fib_h', 0.0011, 0.03, (0, 0.5600, SIGHT_Z), 'Y', segs=12), solver='MANIFOLD')
    bevel(blade, 0.0002, 1)
    parts.append(blade)
    return parts


def fiber():
    return cyl('SightDots', 0.0010, 0.0130, (0, FS_Y + 0.0060, SIGHT_Z), 'Y', segs=12)


# ------------------------------------------------------------------ pump (walnut forend + action bars)
def pump():
    Wd = F('wood_walnut')
    rings, centers, frames = [], [], []
    ys = [PUMP_Y0, PUMP_Y0 + 0.003, PUMP_Y0 + 0.010]
    grooves = [0.2700 + k * 0.0118 for k in range(9)]
    for gy in grooves:
        ys += [gy - 0.0012, gy - 0.0006, gy + 0.0006, gy + 0.0012]
    ys += [PUMP_Y1 - 0.010, PUMP_Y1 - 0.003, PUMP_Y1]
    ys = sorted(set(round(y, 5) for y in ys))
    for y in ys:
        a = 0.0200          # half height
        b = 0.0232          # half width
        e = min(y - PUMP_Y0, PUMP_Y1 - y)
        k = 1.0
        if e < 0.010:
            k = 1.0 - 0.10 * (1 - e / 0.010) ** 2
        g = 0.0
        for gy in grooves:
            d = abs(y - gy)
            if d < 0.00061:
                g = 1.0
        k -= 0.055 * g
        ring = []
        for i in range(36):
            th = 2 * pi * i / 36
            c, s = cos(th), sin(th)
            n = 2.3
            u = a * k * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
            v = b * k * (abs(s) ** (2 / n)) * (1 if s >= 0 else -1)
            ring.append((v, u))
        rings.append(ring)
        centers.append(Vector((0, y, PUMP_ZC)))
        frames.append((Vector((1, 0, 0)), Vector((0, 0, 1))))
    p = L.loft_along('pump', centers, frames, rings, mat=Wd)
    cuts = [box('pump_top', (0.08, 0.30, 0.03), (0, 0.32, -0.0112 + 0.015)),
            cyl('pump_tube', TUBE_R + 0.0004, 0.30, (0, 0.32, TUBE_Z), 'Y', segs=28)]
    boolean(p, cuts, solver='MANIFOLD')
    bevel(p, 0.0006, 1, angle=40)
    parts = [p]
    S = F('steel_park')
    for sx in (-1, 1):
        bar = box('action_bar', (0.0016, 0.1400, 0.0060), (sx * (TUBE_R + 0.0010), 0.1750, TUBE_Z - 0.0020), mat=S)
        bevel(bar, 0.0003, 1)
        parts.append(bar)
    ring = lathe('pump_ring', [(PUMP_Y0 - 0.0040, TUBE_R + 0.0002), (PUMP_Y0 - 0.0040, TUBE_R + 0.0030),
                               (PUMP_Y0 + 0.0010, TUBE_R + 0.0030), (PUMP_Y0 + 0.0010, TUBE_R + 0.0002)],
                 segs=28, axis='Y', mat=S, center=(0, 0, TUBE_Z), closed=True)
    parts.append(ring)
    return join(parts, 'Pump')


def bolt():
    b = box('Bolt', (0.0110, 0.0600, 0.0230), (0.0075, 0.0470, 0.0025), mat=F('steel_bare'))
    boolean(b, [box('b_relief', (0.004, 0.045, 0.006), (0.0130, 0.0470, 0.0060))], solver='MANIFOLD')
    bevel(b, 0.0005, 2)
    ext = box('extractor', (0.0016, 0.0140, 0.0040), (0.0132, 0.0720, -0.0030), mat=F('steel_bare'))
    bevel(ext, 0.0003, 1)
    return join([b, ext], 'Bolt')


def trigger():
    prof = [(-0.0050, -0.0350), (-0.0040, -0.0440), (-0.0026, -0.0510), (-0.0022, -0.0560), (-0.0034, -0.0606),
            (-0.0062, -0.0628), (-0.0084, -0.0622), (-0.0076, -0.0590), (-0.0084, -0.0530), (-0.0108, -0.0470),
            (-0.0148, -0.0400), (-0.0168, -0.0350)]
    prof = [(y + TRIG_DY, z) for (y, z) in prof]
    prof = fillet(prof, [0.0, 0.003, 0.004, 0.003, 0.002, 0.0012, 0.0010, 0.003, 0.004, 0.004, 0.003, 0.0], 3)
    t = extrude('Trigger', prof, -0.0026, 0.0026, 'X', mat=F('steel_park'))
    bevel(t, 0.0004, 2)
    return t


# ------------------------------------------------------------------ classic walnut stock (semi-pistol grip), recoil pad
ST_TOP = [(-0.0860, 0.0232), (-0.0960, 0.0170), (-0.1060, 0.0065), (-0.1180, 0.0005), (-0.1350, -0.0005),
          (-0.1550, 0.0012), (-0.1750, 0.0022), (-0.2500, -0.0070), (-0.3500, -0.0230)]
ST_BOT = [(-0.0860, -0.0332), (-0.0980, -0.0440), (-0.1120, -0.0600), (-0.1280, -0.0780), (-0.1420, -0.0900),
          (-0.1560, -0.0940), (-0.1700, -0.0920), (-0.1900, -0.0920), (-0.2300, -0.1020), (-0.2900, -0.1180),
          (-0.3500, -0.1360)]
ST_W = [(-0.0860, 0.0150), (-0.1100, 0.0158), (-0.1300, 0.0165), (-0.1600, 0.0172), (-0.2200, 0.0190),
        (-0.3500, 0.0205)]
ST_END = -0.3500


def _interp(tab, y):
    for (y0, v0), (y1, v1) in zip(tab[:-1], tab[1:]):
        if y1 <= y <= y0:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3 - 2 * t) * 0.5 + t * 0.5        # soften the polyline kinks
            return v0 + (v1 - v0) * t
    return tab[-1][1] if y < tab[-1][0] else tab[0][1]


def stock_ring(y, grow=0.0, seg=44):
    zt, zb, w = _interp(ST_TOP, y) + grow, _interp(ST_BOT, y) - grow, _interp(ST_W, y) + grow
    a = (zt - zb) / 2
    n = 2.15 + 0.45 * min(1.0, max(0.0, (-y - 0.16) / 0.15))     # oval wrist -> fuller butt
    ring = []
    for i in range(seg):
        th = 2 * pi * i / seg
        c, s = cos(th), sin(th)
        u = a * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
        v = w * (abs(s) ** (2 / n)) * (1 if s >= 0 else -1)
        v *= 0.90 - 0.12 * (u / a)              # egg section: rounded narrow comb, fuller belly
        ring.append((v, u))
    return ring, (zt + zb) / 2


def stock():
    Wd = F('wood_walnut', grip=1)
    ys = [-0.0860, -0.0920, -0.0980, -0.1040, -0.1100, -0.1160, -0.1220, -0.1280, -0.1340, -0.1400, -0.1460,
          -0.1520, -0.1580, -0.1650, -0.1750, -0.1900, -0.2100, -0.2350, -0.2650, -0.2950, -0.3200, -0.3400,
          -0.3480, ST_END]
    rings, centers, frames = [], [], []
    for y in ys:
        ring, zc = stock_ring(y)
        rings.append(ring)
        centers.append(Vector((0, y, zc)))
        frames.append((Vector((1, 0, 0)), Vector((0, 0, 1))))
    st = L.loft_along('stock', centers, frames, rings, mat=Wd)
    bevel(st, 0.0010, 2, angle=35)
    # butt: black spacer + ventilated rubber recoil pad following the stock section
    sp_r, sp_c = stock_ring(ST_END, grow=0.0004)
    spacer = L.loft_along('spacer', [Vector((0, ST_END + 0.0002, sp_c)), Vector((0, ST_END - 0.0028, sp_c))],
                          [(Vector((1, 0, 0)), Vector((0, 0, 1)))] * 2, [sp_r, sp_r], mat=F('poly_black'))
    pr, pc = stock_ring(ST_END, grow=0.0008)
    pr2, _ = stock_ring(ST_END, grow=-0.0010)
    pad = L.loft_along('pad', [Vector((0, ST_END - 0.0026, pc)), Vector((0, ST_END - 0.0200, pc)),
                               Vector((0, ST_END - 0.0230, pc))],
                       [(Vector((1, 0, 0)), Vector((0, 0, 1)))] * 3, [pr, pr, pr2], mat=F('rubber'))
    zt, zb = _interp(ST_TOP, ST_END), _interp(ST_BOT, ST_END)
    vents = []
    for k in range(5):
        z = zb + 0.024 + k * 0.019
        vents.append(extrude('pvent', rrect(0.0170, 0.0060, 0.0028, 3, ST_END - 0.0120, z), -0.06, 0.06, 'X'))
    boolean(pad, vents, solver='MANIFOLD')
    bevel(pad, 0.0008, 2, angle=35)
    stud = L.qd_socket('stud', (0, -0.3000, _interp(ST_BOT, -0.300) + 0.0010), Vector((0, -0.22, -1)).normalized(),
                       r=0.0055, h=0.0030, mat=F('steel_park'))
    # rear tang of the receiver running over the wrist + tang screw
    tang = extrude('tang', fillet([(-0.0950, 0.0120), (-0.0860, 0.0150), (-0.0860, 0.0250), (-0.0960, 0.0195),
                                   (-0.1000, 0.0130)], [0.001, 0.0, 0.0, 0.004, 0.002], 3), -0.0065, 0.0065, 'X',
                   mat=F('anod_black'))
    bevel(tang, 0.0005, 2)
    ts = L.hex_screw('tang_screw', (0, -0.0920, 0.0215), Vector((0, -0.45, 1)).normalized(), r=0.0020, h=0.0005,
                     mat=F('steel_park'))
    return [st, spacer, pad, stud, tang, ts]


# ------------------------------------------------------------------ side saddle + shells
def shell(name, y):
    hull = lathe(name + '_hull', [(-0.0280, 0), (-0.0280, 0.0098), (-0.0272, 0.0103), (0.0260, 0.0103),
                                  (0.0260, 0)], segs=40, axis='Z', mat=F('shell_red'))
    # brass head: rolled lower edge, extraction groove, rounded rim, base with the primer set in its pocket
    head = lathe(name + '_head', [(0.0252, 0), (0.0252, 0.0103), (0.0256, 0.01062), (0.0263, 0.0107), (0.0361, 0.0107),
                                  (0.0367, 0.0104), (0.0371, 0.0105), (0.0374, 0.0111), (0.0379, 0.01135),
                                  (0.0384, 0.0112), (0.0387, 0.0107), (0.03875, 0.0098), (0.03855, 0.0068),
                                  (0.03855, 0.0041), (0.0383, 0.00385), (0.0383, 0)], segs=40, axis='Z', mat=F('brass'))
    primer = lathe(name + '_primer', [(0.0380, 0), (0.0380, 0.00335), (0.0384, 0.0032), (0.03855, 0.0028),
                                      (0.03855, 0)], segs=28, axis='Z', mat=F('steel_bare'))
    sh = join([hull, head, primer], name)
    sh.data.transform(Matrix.Translation((SHELL_X, y, -0.0060)))
    return sh


def side_saddle():
    pb = F('poly_black')
    c = extrude('saddle', fillet([(-0.0545, -0.0060), (0.0465, -0.0060), (0.0465, 0.0150), (-0.0545, 0.0150)],
                                 0.003, 3), -0.0405, -0.0145, 'X', mat=pb)
    holes = [cyl('sh_hole', 0.0106, 0.06, (SHELL_X, y, 0.0), 'Z', segs=40) for y in SHELL_YS]
    boolean(c, holes, solver='MANIFOLD')
    bevel(c, 0.0008, 2)
    parts = [c]
    for y in (-0.0480, 0.0400):
        parts.append(L.hex_screw('ss_screw', (-0.0405, y, 0.0045), (-1, 0, 0), r=0.0020, h=0.0006,
                                 mat=F('steel_park')))
    shells = [shell('shell%d' % k, y) for k, y in enumerate(SHELL_YS[:-1])]
    return parts + shells


def build():
    L.reset_scene()
    body = []
    body += receiver()
    body += ghost_ring()
    body += barrel_tube()
    body += stock()
    body += side_saddle()
    Body = join(body, 'Body')
    objs = dict(Body=Body, Pump=pump(), Bolt=bolt(), Trigger=trigger(), Shell=shell('Shell', SHELL_YS[-1]),
                SightDots=fiber())
    return objs


def grip_point():
    return WR_C.copy()


GP = grip_point()


def Q(x, y, z):
    return Vector((x, y, z)) - GP


# ------------------------------------------------------------------ markings
def decals(shift):
    D = os.path.join(L.BUILD, WID, 'decals')
    Wc = [255, 255, 255, 255]
    specs = [
        {'name': 'rc_left', 'w': 1536, 'h': 320, 'items': [
            {'t': 'text', 'text': 'TRUENO-12', 'font': 'sans_bold', 'size': 170, 'xy': [930, 120], 'fill': Wc,
             'spacing': 20},
            {'t': 'text', 'text': 'BATTLE DE BARRIO  ·  12 GA  ·  BdB-12-00412', 'font': 'mono_bold', 'size': 54,
             'xy': [930, 262], 'fill': Wc}] + L.bull_logo_items(30, 20, 2.8)},
        {'name': 'rc_right', 'w': 1024, 'h': 192, 'items': [
            {'t': 'text', 'text': 'HECHO EN EL BARRIO', 'font': 'sans_bold', 'size': 74, 'xy': [512, 96],
             'fill': Wc, 'spacing': 6}]},
        {'name': 'bull_burn', 'w': 512, 'h': 512, 'items': L.bull_logo_items(56, 30, 4.0) + [
            {'t': 'text', 'text': 'TRUENO', 'font': 'sans_bold', 'size': 76, 'xy': [256, 470], 'fill': Wc,
             'spacing': 8}]},
        {'name': 'pad', 'w': 512, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BdB', 'font': 'sans_bold', 'size': 160, 'xy': [256, 128], 'fill': Wc,
             'spacing': 10}]},
        {'name': 'barrel', 'w': 1536, 'h': 160, 'items': [
            {'t': 'text', 'text': '12 GA  ·  3"  ·  CYL', 'font': 'mono_bold', 'size': 100, 'xy': [768, 80],
             'fill': Wc}]},
    ]
    paths = L.render_decal_images(specs, D)
    s = shift

    def c(x, y, z):
        return (x - s.x, y - s.y, z - s.z)
    fill = (0.80, 0.80, 0.76)
    L.add_decal('rc_left', paths['rc_left'], c(-RC_HW, -0.0700, -0.0115), (-1, 0, 0), (0, 0, 1), 0.040, 0.0084,
                kind='engrave', fill=fill, fill_amt=0.8)
    L.add_decal('rc_right', paths['rc_right'], c(RC_HW, -0.0350, -0.0115), (1, 0, 0), (0, 0, 1), 0.034, 0.0064,
                kind='engrave', fill=fill, fill_amt=0.6)
    L.add_decal('bull_burn', paths['bull_burn'], c(-0.0172, -0.2550, -0.0520), (-1, 0, 0), (0, 0, 1), 0.040, 0.040,
                kind='paint', color=(0.09, 0.045, 0.02), depth=0.006)
    L.add_decal('pad', paths['pad'], c(0.0, -0.3735, -0.0790), (0, -1, 0), (0, 0, 1), 0.024, 0.012, kind='engrave',
                fill=(0.10, 0.10, 0.10), fill_amt=0.3)
    L.add_decal('barrel', paths['barrel'], c(-BAR_R, 0.1500, 0.0), (-1, 0, 0), (0, 0, 1), 0.040, 0.0042,
                kind='engrave', fill=fill, fill_amt=0.6, depth=0.003)


def extra_fns():
    """Hand-cut diamond checkering on both sides and the belly of the walnut wrist (finish flagged grip=1)."""
    def checker(nb, ch):
        P = ch['P']
        dot = lambda a, v: nb.vmath('DOT_PRODUCT', a, tuple(v))
        fract = lambda a: nb.math('FRACT', a)
        c0 = WR_C - GP
        rel = nb.vmath('SUBTRACT', P, tuple(c0))
        ta = dot(rel, W_AX)                    # along the wrist
        zz = dot(rel, (0.0, 0.0, 1.0))
        m = nb.mul(nb.mul(nb.smooth(-0.034, -0.028, ta), nb.smooth(0.030, 0.024, ta)), nb.smooth(0.026, 0.021, zz))
        d1 = (W_AX * 0.83 + U_AX * 0.56).normalized()
        d2 = (W_AX * 0.83 - U_AX * 0.56).normalized()
        x = dot(P, (1.0, 0.0, 0.0))
        a = nb.add(dot(P, d1), nb.mul(x, 0.6))
        b = nb.sub(dot(P, d2), nb.mul(x, 0.6))
        la = nb.absf(nb.sub(fract(nb.mul(a, 780.0)), 0.5))
        lb = nb.absf(nb.sub(fract(nb.mul(b, 780.0)), 0.5))
        pyr = nb.mul(nb.mul(la, lb), 4.0)       # 0 in the grooves, 1 on the diamond tops
        ch['height'] = nb.add(ch['height'], nb.mul(nb.mul(pyr, m), 0.00011))
        groove = nb.mul(nb.sub(1.0, nb.smooth(0.03, 0.16, pyr)), m)
        ch['col'] = nb.mixc(nb.mul(groove, 0.65), ch['col'], (0.05, 0.028, 0.014))
        ch['rough'] = nb.add(ch['rough'], nb.mul(groove, 0.12))
    return {k: checker for k, p in L.FIN_REG.items() if p.get('grip')}


# ------------------------------------------------------------------ first-person arms pose (origin = grip point)
# right forearm: lower, more vertical elbow so that in ADS the sleeve covers less of the lower-right quarter of the
# screen (gameplay request). The wrist cap is raised to 75 deg for this hand only (60 deg kept the forearm almost
# where it was). Measured on the game-like ADS view (eye 0.24 m behind ADS, vertical FOV 50.4): arm coverage of
# the lower-right quarter 50 % -> 37 %; forearm 15 -> 28 deg below horizontal. Was (0.17, -0.20, -0.22) at 60 deg.
ELBOW_R = (0.16, -0.10, -0.32)
WRIST_R = 75.0


def arm_pose():
    W, U = W_AX, U_AX
    trig = Q(0.0, -0.0426, -0.0540)
    return {
        'R': {
            # the hand holds the semi-pistol bulge more upright than the wrist line (35 deg vs 50 deg)
            'search': {'axis': (0.0, -sin(radians(20)), -cos(radians(20))),
                       'front': (0.0, cos(radians(20)), -sin(radians(20))), 'center': (0.0, -0.0120, -0.0120),
                       'phi': [0, 10, 20, 30], 'psi': [-12, -6, 0, 6],
                       's': [-0.016, -0.008, 0.0, 0.008], 'u': [-0.020, -0.010, 0.0, 0.010],
                       'x': [0.026, 0.032, 0.038], 'wrist_free': 40.0,
                       'wrap': ('middle', 'ring', 'pinky'), 'index_target': tuple(trig),
                       'web': tuple(Q(0.0030, -0.1100, 0.0060)),
                       'elbow': (0.17, -0.20, -0.22)},       # grip solved as before (same hand)...
            'approach': False,
            'fingers': {'index': {'mode': 'reach', 'target': tuple(trig), 'pad_t': 0.55,
                                  'ranges': [(-15, 70), (0, 100), (0, 75)], 'abd': (-12, 12, 5)}},
            'spread': {'middle': 0.0, 'ring': 0.0, 'pinky': -2.0},
            'max_wrist': WRIST_R,
            'thumb': {'mode': 'reach', 'target': tuple(Q(-0.0150, -0.1060, -0.0010)), 'pad_t': 0.6,
                      'roll': (-110, 30, 15)},
            # ...but the forearm drops to a lower elbow, more vertical under the hand, so that in ADS it covers
            # less of the lower-right quarter of the screen (gameplay request; was (0.17, -0.20, -0.22))
            'elbow': ELBOW_R,
        },
        'L': {
            'search': {'axis': (0.0, 1.0, 0.0), 'front': (0.0, 0.0, -1.0),
                       'center': tuple(Q(0.0, 0.3200, PUMP_ZC)),
                       'phi': [-80, -65, -50, -35], 'psi': [-12, 0, 12],
                       's': [-0.020, -0.005, 0.010], 'u': [0.010, 0.020, 0.030], 'x': [0.020, 0.028, 0.036],
                       'wrist_free': 40.0, 'wrap': ('index', 'middle', 'ring', 'pinky'),
                       'palm_target': tuple(Q(-0.0100, 0.3150, PUMP_ZC - 0.0200))},
            'max_wrist': 60.0,
            'approach': False,
            'fingers': {},
            'thumb': {'mode': 'reach', 'target': tuple(Q(-0.0245, 0.3650, PUMP_ZC + 0.0060)), 'pad_t': 0.6},
            'elbow': (-0.13, 0.24, -0.20),
        },
    }


def main():
    t0 = time.time()
    objs = build()
    gp = GP
    for o in objs.values():
        o.data.transform(Matrix.Translation(-gp))
    for o in objs.values():
        L.log('%-15s tris %6d' % (o.name, L.tri_count(o)))
    L.log('total tris %d' % sum(L.tri_count(o) for o in objs.values()))
    if PREVIEW:
        L.clay_preview([o for o in objs.values()], os.path.join(L.BUILD, WID, 'clay'),
                       views=('side', '34', 'top', 'front'))
        return

    def P(x, y, z):
        return Vector((x, y, z)) - gp
    L.set_origin(objs['Pump'], P(0, 0.3200, TUBE_Z))
    L.set_origin(objs['Bolt'], P(0, 0.0470, 0.0025))
    L.set_origin(objs['Trigger'], P(0, -0.0110, -0.0360))
    L.set_origin(objs['Shell'], P(SHELL_X, SHELL_YS[-1], -0.0060))
    L.set_origin(objs['SightDots'], P(0, FS_Y, SIGHT_Z))
    decals(gp)
    bake_objs = [objs[k] for k in ('Body', 'Pump', 'Bolt', 'Trigger', 'Shell')]
    weights = {'Body': 1.0, 'Pump': 1.15, 'Bolt': 0.5, 'Trigger': 1.0, 'Shell': 1.0}
    eye = P(-0.050, -0.200, SIGHT_Z + 0.040)
    mat, paths = L.bake_weapon_textures(bake_objs, WID, res=4096, quick=QUICK, hide=[objs['SightDots']],
                                        weights=weights, extra_fns=extra_fns(),
                                        island_weight=L.fp_island_weight(eye))
    L.assign_mat(objs['SightDots'], L.make_emissive_material('M_SightDots', color=(1.0, 0.16, 0.04), strength=4.0))
    for d in list(L.DECALS):
        L.delete(d['empty'])
    root = L.empty(WID)
    for k in ('Body', 'Pump', 'Bolt', 'Trigger', 'Shell', 'SightDots'):
        L.parent_keep(objs[k], root)
    pts = {
        'Muzzle': P(0, BAR_Y1, 0.0),
        'ADS': P(0, GR_Y - 0.0800, SIGHT_Z),
        'Eject': P(0.0150, 0.0480, 0.0020),
        'LeftHand': P(0, 0.3200, PUMP_ZC - 0.0200),
    }
    for k, v in pts.items():
        e = L.empty(k, v, size=0.01)
        L.parent_keep(e, root)
    if not NOARMS:
        import bdb_arms
        arms = bdb_arms.attach_arms(WID, objs, pts, pose=arm_pose())
        L.parent_keep(arms, root)
    out = os.path.join(L.OUT_DIR, WID + '.glb')
    L.export_glb(root, out)
    meta = {
        'display_name': 'TRUENO-12',
        'required_nodes': ['Muzzle', 'ADS', 'Eject', 'LeftHand', 'Body', 'Pump', 'Bolt', 'Trigger', 'Shell',
                           'SightDots'] + ([] if NOARMS else ['Arms', 'Arm_R', 'Arm_L']),
        'sight_objects': [],
        'sight_points': {'front_fibre': list(P(0, FS_Y, SIGHT_Z))},
        'textures': {'atlas': '4096 base/normal/ORM (webp)' if not QUICK else '1024 (quick)',
                     'arms': 'shared: arms.glb'},
        'notes': ('Pump shotgun. Pump = walnut forend + action bars (cycle: translate +Z glTF 0.085 m and back); '
                  'Bolt moves with it (same offset). Shell = loose red shell in the side-saddle (front slot) for '
                  'the reload animation (move it into the loading port under the receiver, ~0.18 m ahead of the '
                  'grip point). Right hand holds the semi-pistol-grip wrist of the classic stock (= origin). '
                  'Trigger pivot at its pin. SightDots = emissive fibre-optic front sight; ADS 8 cm behind '
                  'the ghost ring, fibre centred in the aperture. No detachable magazine (tube).'),
        'render': {
            'detail': {'target': list(P(0, -0.010, -0.010)), 'offset': [-0.30, 0.10, 0.12], 'lens': 50},
            'detail_r': {'target': list(P(0, 0.030, 0.000)), 'offset': [0.28, 0.06, 0.08], 'lens': 50},
            'fp': {'offset': [0.145, -0.185, 0.320], 'rot': [2.0, -3.0, -4.0], 'fov': 56, 'env_rot': 200,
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


if __name__ == '__main__':
    main()
