"""
chispa_smg.py - CHISPA-9 submachine gun (Battle de Barrio). Original design.

    blender -b --factory-startup -P chispa_smg.py -- [--preview] [--quick] [--noarms] [--norender]

Compact 9 mm SMG: wolf-grey cerakote aluminium upper + short M-LOK handguard, black polymer lower,
skeletal side-folding stock (shown extended), 3-prong flash hider, vertical foregrip, left side-charging
handle with an orange anodised knob, "CHISPA-DOT" open reflex sight.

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

WID = 'chispa_smg'
ARGS = L.script_args()
QUICK = '--quick' in ARGS
PREVIEW = '--preview' in ARGS
NOARMS = '--noarms' in ARGS
NORENDER = '--norender' in ARGS

# ------------------------------------------------------------------ key dimensions
RAIL_Z = 0.0200
RAIL_TOP = RAIL_Z + 0.0094
UP_BOT = -0.0110
UP_Y0, UP_Y1 = -0.0950, 0.0800
HG_Y0, HG_Y1 = 0.0800, 0.2050
UP_HW = 0.0160
LO_HW = 0.0150
MAG_Y = 0.0290                       # magazine centre (fore/aft)
MW_BOT = -0.0720                     # magwell mouth
SIGHT_Z = 0.0520
GRIP_ANG = radians(14.0)
GRIP_TOP = Vector((0, -0.0520, -0.0300))
GRIP_LEN = 0.0960
W_AX = Vector((0, -sin(GRIP_ANG), -cos(GRIP_ANG)))
U_AX = Vector((0, cos(GRIP_ANG), -sin(GRIP_ANG)))
X_AX = Vector((1, 0, 0))
FG_TOP = Vector((0, 0.1650, -0.0225))          # vertical foregrip top centre
FG_ANG = radians(8.0)
FG_D = Vector((0, sin(FG_ANG), -cos(FG_ANG)))   # down the foregrip
FG_U = Vector((0, cos(FG_ANG), sin(FG_ANG)))    # forward, perpendicular
FG_LEN = 0.0760

L.FINISH.update({
    'anod_orange': L.surf(base=L.hexcol('#c2581b'), base_var=0.07, mottle=0.05, rough=0.38, rough_var=0.08,
                          metal=0.85, wear=0.55, wear_col=L.hexcol('#c9c9c7'), wear_metal=1.0, wear_rough=0.25,
                          scratch=0.55, grime=0.5, dust=0.25, smudge=0.35),
})


def gpt(t, u=0.0, x=0.0):
    return GRIP_TOP + W_AX * (t * GRIP_LEN) + U_AX * u + X_AX * x


def fpt(t, u=0.0, x=0.0):
    return FG_TOP + FG_D * (t * FG_LEN) + FG_U * u + X_AX * x


# ------------------------------------------------------------------ upper receiver
def upper_receiver():
    G = F('cerakote_gray')
    side = fillet([(UP_Y0, UP_BOT), (UP_Y1, UP_BOT), (UP_Y1, RAIL_Z), (UP_Y0 + 0.004, RAIL_Z), (UP_Y0, RAIL_Z - 0.004)],
                  [0.0012, 0.0, 0.0, 0.002, 0.002], 3)
    up = extrude('upper', side, -UP_HW, UP_HW, 'X', mat=G)
    front = fillet([(-UP_HW, UP_BOT), (UP_HW, UP_BOT), (UP_HW, 0.0110), (0.0128, RAIL_Z + 0.0004),
                    (-0.0128, RAIL_Z + 0.0004), (-UP_HW, 0.0110)], [0.0012, 0.0012, 0.004, 0.0015, 0.0015, 0.004], 3)
    boolean(up, extrude('upper_f', front, -0.2, 0.2, 'Y'), op='INTERSECT', solver='MANIFOLD')
    cuts = [cyl('bore_ch', 0.0102, 0.20, (0, -0.010, 0.0010), 'Y', segs=28),
            extrude('port', fillet([(-0.0230, -0.0060), (0.0230, -0.0060), (0.0230, 0.0115), (-0.0230, 0.0115)],
                                   0.002, 2), 0.0040, 0.03, 'X'),
            extrude('ch_slot', fillet([(-0.0450, 0.0030), (0.0660, 0.0030), (0.0660, 0.0098), (-0.0450, 0.0098)],
                                      0.0025, 3), -0.03, -0.0122, 'X')]
    for sx in (-1, 1):       # milled side panels
        x0, x1 = sorted((sx * (UP_HW - 0.0007), sx * 0.03))
        cuts.append(extrude('panel', fillet([(-0.0820, -0.0065), (-0.0560, -0.0065), (-0.0560, 0.0120),
                                             (-0.0820, 0.0120)], 0.0025, 3), x0, x1, 'X'))
    boolean(up, cuts, solver='MANIFOLD')
    bevel(up, 0.0006, 2)
    rail = L.pic_rail('up_rail', UP_Y0 + 0.0030, UP_Y1, RAIL_Z, G, first=UP_Y0 + 0.0080)
    bevel(rail, 0.0004, 1)
    boolean(up, rail, op='UNION', solver='MANIFOLD')
    # forward deflector / brass bump (right, behind the port)
    dfl = extrude('deflector', fillet([(-0.0420, 0.0000), (-0.0240, 0.0000), (-0.0240, 0.0060), (-0.0280, 0.0140),
                                       (-0.0420, 0.0140)], [0.002, 0.001, 0.002, 0.002, 0.002], 3),
                  UP_HW - 0.0005, UP_HW + 0.0055, 'X', mat=G)
    bevel(dfl, 0.0006, 2)
    return [up, dfl]


def bolt():
    b = lathe('Bolt', [(-0.0700, 0), (-0.0700, 0.0094), (-0.0685, 0.0098), (0.0280, 0.0098), (0.0300, 0.0086),
                       (0.0300, 0)], segs=28, axis='Y', mat=F('steel_bare'), center=(0, 0, 0.0010))
    cuts = [box('b_flat', (0.010, 0.050, 0.03), (0.0140, -0.005, 0.0010)),
            box('b_slot', (0.0050, 0.030, 0.005), (-0.0080, -0.0150, 0.0100))]
    boolean(b, cuts, solver='MANIFOLD')
    bevel(b, 0.0004, 2)
    ext = box('extractor', (0.0016, 0.012, 0.0032), (0.0094, 0.0230, 0.0042), mat=F('steel_bare'))
    bevel(ext, 0.0003, 1)
    return join([b, ext], 'Bolt')


def charging_handle():
    O = F('anod_black')
    stem = cyl('ch_stem', 0.0026, 0.0130, (-0.0190, 0.0600, 0.0064), 'X', segs=14, mat=O)
    bevel(stem, 0.0003, 1)
    carrier = box('ch_carrier', (0.0030, 0.0180, 0.0055), (-0.0137, 0.0590, 0.0064), mat=O)
    bevel(carrier, 0.0004, 1)
    knob = extrude('ch_knob', fillet([(0.0520, 0.0010), (0.0680, 0.0010), (0.0700, 0.0064), (0.0680, 0.0118),
                                      (0.0520, 0.0118), (0.0500, 0.0064)], [0.002, 0.002, 0.003, 0.002, 0.002, 0.003],
                                     3), -0.0330, -0.0255, 'X', mat=F('anod_orange'))
    grooves = [box('kg', (0.004, 0.0008, 0.02), (-0.0335, 0.0540 + 0.0025 * k, 0.0064)) for k in range(5)]
    boolean(knob, grooves, solver='MANIFOLD')
    bevel(knob, 0.0006, 2)
    return join([stem, carrier, knob], 'ChargingHandle')


# ------------------------------------------------------------------ lower receiver, grip, trigger
def lower_receiver():
    pb = F('poly_black')
    side = fillet([(-0.0950, UP_BOT - 0.0004), (0.0580, UP_BOT - 0.0004), (0.0600, -0.0200), (0.0600, -0.0660),
                   (0.0580, MW_BOT), (0.0040, MW_BOT), (0.0040, -0.0300), (-0.0800, -0.0300), (-0.0920, -0.0250),
                   (-0.0950, -0.0180)], [0.0012, 0.0015, 0.002, 0.002, 0.0015, 0.0015, 0.004, 0.004, 0.003, 0.002],
                  3)
    lo = extrude('lower', side, -LO_HW, LO_HW, 'X', mat=pb)
    # magwell flare (front profile)
    mwf = [(-LO_HW, -0.0110), (LO_HW, -0.0110), (LO_HW, -0.0300), (LO_HW + 0.0016, MW_BOT),
           (-LO_HW - 0.0016, MW_BOT), (-LO_HW, -0.0300)]
    mw = extrude('mwf', fillet(mwf, [0.001, 0.001, 0.0, 0.002, 0.002, 0.0], 2), 0.0035, 0.0610, 'Y', mat=pb)
    boolean(mw, extrude('mw_side', fillet([(0.0040, MW_BOT), (0.0580, MW_BOT), (0.0600, -0.0660), (0.0600, -0.0200),
                                           (0.0040, -0.0200)], [0.0015, 0.0015, 0.002, 0.002, 0.0], 3),
                                   -0.03, 0.03, 'X'), op='INTERSECT', solver='MANIFOLD')
    boolean(lo, mw, op='UNION', solver='MANIFOLD')
    # trigger guard
    g = extrude('tguard', fillet([(0.0040, -0.0290), (0.0040, -0.0520), (-0.0020, -0.0565), (-0.0350, -0.0565),
                                  (-0.0440, -0.0480), (-0.0440, -0.0290)], [0.0, 0.003, 0.006, 0.008, 0.006, 0.0], 4),
                -0.0052, 0.0052, 'X', mat=pb)
    boolean(g, extrude('tg_hole', fillet([(-0.0350, -0.0515), (-0.0005, -0.0515), (-0.0005, -0.0280),
                                          (-0.0350, -0.0280)], [0.006, 0.004, 0.0, 0.0], 4), -0.02, 0.02, 'X'),
            solver='MANIFOLD')
    boolean(lo, g, op='UNION', solver='MANIFOLD')
    cuts = [extrude('mw_hole', rrect(0.0236, 0.0316, 0.0035, 3, 0.0, MAG_Y), -0.10, -0.0125, 'Z'),
            L.loft('mw_entry', [[Vector((x, y, MW_BOT - 0.002)) for (x, y) in rrect(0.0290, 0.0380, 0.005, 3, 0, MAG_Y)],
                                [Vector((x, y, MW_BOT + 0.008)) for (x, y) in rrect(0.0236, 0.0316, 0.0035, 3, 0, MAG_Y)]]),
            box('trig_slot', (0.0060, 0.0220, 0.016), (0, -0.0170, -0.0300))]
    for sx in (-1, 1):       # shallow panels on the magwell sides (rollmark areas)
        x0, x1 = sorted((sx * (LO_HW - 0.0004), sx * 0.04))
        cuts.append(extrude('mwp', fillet([(0.0110, -0.0340), (0.0530, -0.0340), (0.0530, -0.0640),
                                           (0.0110, -0.0640)], 0.003, 3), x0, x1, 'X'))
    boolean(lo, cuts, solver='MANIFOLD')
    bevel(lo, 0.0007, 2)
    return [lo]


def pistol_grip():
    rings, centers, frames = [], [], []
    ts = [-0.10, -0.03, 0.04, 0.12, 0.20, 0.28, 0.36, 0.44, 0.52, 0.60, 0.68, 0.76, 0.84, 0.90, 0.95, 0.985, 1.0]
    for t in ts:
        tt = max(0.0, t)
        a = 0.0215 + 0.0012 * sin(pi * min(1, tt))
        b = 0.0115 + 0.0022 * min(1.0, tt / 0.22)
        if t > 0.9:
            k = (t - 0.9) / 0.1
            a *= 1.0 + 0.05 * k - 0.15 * k ** 3
            b *= 1.0 + 0.06 * k - 0.18 * k ** 3
        seg = 40
        ring = []
        for i in range(seg):
            th = 2 * pi * i / seg
            c, s = cos(th), sin(th)
            n = 2.5
            u = a * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
            v = b * (abs(s) ** (2 / n)) * (1 if s >= 0 else -1)
            if u > 0:            # two finger ridges on the front strap
                bump = sum(0.0017 * max(0.0, 1 - abs(tt - c0) / 0.06) for c0 in (0.30, 0.56))
                u += bump * (u / a) ** 2
            else:
                u -= 0.0020 * max(0.0, 1 - abs(tt - 0.05) / 0.10) * (abs(u) / a) ** 3
            ring.append((u, v))
        rings.append(ring)
        centers.append(gpt(t, -0.0010))
        frames.append((U_AX, X_AX))
    g = L.loft_along('grip', centers, frames, rings, mat=F('poly_black', stip=1))
    bot = gpt(1.0)
    boolean(g, L.loft_along('gcap', [bot - W_AX * 0.0015, bot + W_AX * 0.01], [(U_AX, X_AX)] * 2,
                            [L.superellipse(0.0160, 0.0090, 2.4, 32)] * 2), solver='MANIFOLD')
    bevel(g, 0.0008, 2, angle=35)
    return [g]


def trigger():
    prof = [(-0.0080, -0.0230), (-0.0068, -0.0330), (-0.0054, -0.0400), (-0.0050, -0.0450), (-0.0062, -0.0498),
            (-0.0092, -0.0522), (-0.0114, -0.0516), (-0.0104, -0.0480), (-0.0112, -0.0420), (-0.0136, -0.0360),
            (-0.0176, -0.0290), (-0.0196, -0.0230)]
    prof = fillet(prof, [0.0, 0.003, 0.004, 0.003, 0.002, 0.0012, 0.0010, 0.003, 0.004, 0.004, 0.003, 0.0], 3)
    t = extrude('Trigger', prof, -0.0022, 0.0022, 'X', mat=F('steel_nitride'))
    bevel(t, 0.0004, 2)
    return t


def small_parts():
    P = []
    O = F('anod_black')
    st = F('steel_nitride')
    for sx in (-1, 1):       # ambidextrous selector (hub + lever pointing back = safe)
        hub = cyl('sel_hub', 0.0048, 0.0022, (sx * (LO_HW + 0.0010), -0.0500, -0.0200), 'X', segs=24, mat=O)
        bevel(hub, 0.0004, 2)
        x0, x1 = sorted((sx * (LO_HW + 0.0004), sx * (LO_HW + 0.0026)))
        lev = extrude('sel_lever', fillet([(-0.0500, -0.0228), (-0.0700, -0.0220), (-0.0722, -0.0200),
                                           (-0.0700, -0.0180), (-0.0500, -0.0172)], [0.0, 0.002, 0.0015, 0.002, 0.0],
                                          2), x0, x1, 'X', mat=O)
        bevel(lev, 0.0004, 2)
        P += [hub, lev]
    # magazine release (right) + bolt catch paddle (left)
    btn = extrude('mag_rel', rrect(0.0090, 0.0070, 0.0025, 3, 0.0005, -0.0215), LO_HW - 0.0004, LO_HW + 0.0022, 'X',
                  mat=F('anod_orange'))
    bevel(btn, 0.0005, 2)
    P.append(btn)
    bc = extrude('boltcatch', fillet([(-0.0020, -0.0130), (0.0110, -0.0130), (0.0110, -0.0200), (0.0070, -0.0235),
                                      (-0.0020, -0.0205)], [0.001, 0.001, 0.002, 0.002, 0.001], 2),
                 -LO_HW - 0.0028, -LO_HW + 0.0003, 'X', mat=O)
    bevel(bc, 0.0004, 2)
    P.append(bc)
    for (y, z) in ((0.0520, -0.0170), (-0.0860, -0.0160), (-0.0220, -0.0240)):
        for sx in (-1, 1):
            P.append(L.pin_head('pin', (sx * LO_HW, y, z), (sx, 0, 0), r=0.0020, h=0.0006, mat=st))
    P.append(L.qd_socket('qd_rear', (-UP_HW, -0.0860, 0.0040), (-1, 0, 0), r=0.0060, h=0.0030, mat=F('steel_park')))
    return P


# ------------------------------------------------------------------ handguard, barrel, foregrip
def handguard():
    G = F('cerakote_gray')
    outer = fillet([(-0.0185, 0.0100), (-0.0130, RAIL_Z), (0.0130, RAIL_Z), (0.0185, 0.0100), (0.0185, -0.0110),
                    (0.0115, -0.0225), (-0.0115, -0.0225), (-0.0185, -0.0110)], 0.0026, 3)
    hg = extrude('handguard', outer, HG_Y0, HG_Y1, 'Y', mat=G)
    inner = fillet([(-0.0162, 0.0090), (-0.0118, 0.0172), (0.0118, 0.0172), (0.0162, 0.0090), (0.0162, -0.0098),
                    (0.0102, -0.0200), (-0.0102, -0.0200), (-0.0162, -0.0098)], 0.0018, 2)
    boolean(hg, extrude('hg_in', inner, HG_Y0 - 0.01, HG_Y1 + 0.01, 'Y'), solver='MANIFOLD')
    cuts = []
    for y in (0.1130, 0.1530):
        for sx in (-1, 1):
            cuts.append(L.slot_cutter('ms', (sx * 0.0185, y, -0.0005), (sx, 0, 0), (0, 1, 0), 0.030, 0.0070))
    cuts.append(L.slot_cutter('mb', (0, 0.1130, -0.0225), (0, 0, -1), (0, 1, 0), 0.030, 0.0070))
    for y in (0.0995, 0.1330, 0.1730, 0.1930):
        for sx in (-1, 1):
            cuts.append(L.slot_cutter('ml', Vector((sx * 0.0152, y, -0.0168)), Vector((sx, 0, -1.0)).normalized(),
                                      (0, 1, 0), 0.012, 0.0050))
            cuts.append(L.slot_cutter('mu', Vector((sx * 0.0160, y, 0.0150)), Vector((sx, 0, 1.2)).normalized(),
                                      (0, 1, 0), 0.008, 0.0040))
    boolean(hg, cuts, solver='MANIFOLD')
    bevel(hg, 0.0006, 2)
    rail = L.pic_rail('hg_rail', HG_Y0 + 0.0015, HG_Y1, RAIL_Z, G, first=HG_Y0 + 0.0060)
    bevel(rail, 0.0004, 1)
    boolean(hg, rail, op='UNION', solver='MANIFOLD')
    # front hand-stop lip
    lip = extrude('hg_lip', fillet([(-0.0195, 0.0100), (-0.0135, RAIL_Z - 0.002), (0.0135, RAIL_Z - 0.002),
                                    (0.0195, 0.0100), (0.0195, -0.0115), (0.0120, -0.0240), (-0.0120, -0.0240),
                                    (-0.0195, -0.0115)], 0.003, 3), HG_Y1 - 0.0060, HG_Y1, 'Y', mat=G)
    boolean(lip, extrude('lip_in', inner, HG_Y1 - 0.02, HG_Y1 + 0.02, 'Y'), solver='MANIFOLD')
    bevel(lip, 0.0006, 2)
    parts = [hg, lip]
    for sx in (-1, 1):
        parts.append(L.hex_screw('hg_screw', (sx * 0.0150, 0.0880, -0.0170), Vector((sx, 0, -1.0)).normalized(),
                                 r=0.0024, h=0.0010, mat=F('steel_nitride')))
    return parts


def barrel_and_hider():
    parts = []
    bar = lathe('barrel', [(0.0800, 0), (0.0800, 0.0080), (0.2260, 0.0080), (0.2260, 0)], segs=32, axis='Y',
                mat=F('steel_nitride'))
    parts.append(bar)
    prof = [(0.2240, 0.0052), (0.2240, 0.0094), (0.2255, 0.0108), (0.2605, 0.0108), (0.2620, 0.0100),
            (0.2620, 0.0078), (0.2600, 0.0066)]
    fh = lathe('hider', prof, segs=36, axis='Y', mat=F('steel_nitride'), closed=True)
    cuts = []
    for k in range(3):
        c = box('prong', (0.0036, 0.0260, 0.0080), (0, 0.2520, 0.0100))
        L.transform(c, rot=(0, k * 120.0, 0), pivot=(0, 0.2520, 0.0))
        cuts.append(c)
    cuts.append(lathe('hgroove', [(0.2300, 0.0100), (0.2300, 0.0120), (0.2315, 0.0120), (0.2315, 0.0100)], segs=36,
                      axis='Y', closed=True))
    boolean(fh, cuts, solver='MANIFOLD')
    bevel(fh, 0.0003, 1)
    parts.append(fh)
    return parts


def foregrip():
    pb = F('poly_black', stip=1)
    rings, centers, frames = [], [], []
    ts = [-0.06, 0.0, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.88, 0.93, 0.97, 1.0]
    for t in ts:
        tt = max(0.0, t)
        a = 0.0150 - 0.0006 * tt
        b = 0.0136 - 0.0006 * tt
        if t > 0.86:
            k = (t - 0.86) / 0.14
            a += 0.0034 * sin(pi * 0.5 * min(1.0, k * 1.6)) - 0.0026 * k ** 3
            b += 0.0030 * sin(pi * 0.5 * min(1.0, k * 1.6)) - 0.0024 * k ** 3
        ring = []
        for i in range(32):
            th = 2 * pi * i / 32
            c, s = cos(th), sin(th)
            n = 2.2
            u = a * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
            v = b * (abs(s) ** (2 / n)) * (1 if s >= 0 else -1)
            if u > 0 and t < 0.86:   # finger grooves on the front
                u -= 0.0014 * (0.5 + 0.5 * cos(2 * pi * (tt - 0.08) / 0.25)) * (u / a) ** 2
            ring.append((u, v))
        rings.append(ring)
        centers.append(fpt(t))
        frames.append((FG_U, X_AX))
    g = L.loft_along('fgrip', centers, frames, rings, mat=pb)
    bevel(g, 0.0006, 1, angle=40)
    clamp = extrude('fg_clamp', fillet([(0.1440, -0.0300), (0.1860, -0.0300), (0.1880, -0.0225), (0.1420, -0.0225)],
                                       [0.002, 0.002, 0.0, 0.0], 3), -0.0105, 0.0105, 'X', mat=F('poly_black'))
    bevel(clamp, 0.0006, 2)
    parts = [g, clamp]
    for y in (0.1500, 0.1800):
        parts.append(L.hex_screw('fg_screw', (0, y, -0.0300), (0, 0, -1), r=0.0022, h=0.0008, mat=F('steel_nitride')))
    return parts


# ------------------------------------------------------------------ folding stock (extended)
def stock():
    A = F('anod_black', rough=0.62)
    parts = []
    hb = extrude('hinge_blk', fillet([(-0.1140, -0.0240), (-0.0948, -0.0240), (-0.0948, 0.0160), (-0.1140, 0.0160)],
                                     [0.003, 0.0, 0.0, 0.003], 3), -0.0150, 0.0150, 'X', mat=A)
    bevel(hb, 0.0008, 2)
    parts.append(hb)
    hp = cyl('hinge_pin', 0.0042, 0.0440, (-0.0150, -0.1080, -0.0040), 'Z', segs=20, mat=F('steel_park'))
    bevel(hp, 0.0005, 1)
    parts.append(hp)
    for (z0, z1, r) in ((0.0080, 0.0140, 0.0058), (-0.0170, -0.0480, 0.0052)):
        path = [Vector((0, -0.1120, z0)), Vector((0, -0.2200, (z0 + z1) / 2 + 0.002)), Vector((0, -0.3320, z1))]
        tube = L.sweep('strut', path, r, segs=32, mat=A)
        parts.append(tube)
    cheek = extrude('cheek', fillet([(-0.3000, 0.0090), (-0.2050, 0.0100), (-0.2050, 0.0230), (-0.2900, 0.0260),
                                     (-0.3060, 0.0200)], [0.004, 0.006, 0.006, 0.006, 0.004], 3), -0.0110, 0.0110, 'X',
                    mat=F('poly_black'))
    bevel(cheek, 0.0010, 2)
    parts.append(cheek)
    bp = extrude('buttplate', rrect(0.0320, 0.0920, 0.0080, 4, 0.0, -0.0180), -0.3460, -0.3300, 'Y', mat=F('poly_black'))
    bevel(bp, 0.0012, 2)
    parts.append(bp)
    pad = extrude('buttpad', rrect(0.0330, 0.0950, 0.0090, 4, 0.0, -0.0180), -0.3600, -0.3450, 'Y', mat=F('rubber'))
    ribs = [box('rib', (0.05, 0.0024, 0.0016), (0, -0.3600, -0.0560 + k * 0.0060)) for k in range(13)]
    boolean(pad, ribs, solver='MANIFOLD')
    bevel(pad, 0.0010, 2)
    parts.append(pad)
    return parts


# ------------------------------------------------------------------ magazine
def magazine():
    top = Vector((0, MAG_Y, -0.0140))
    R = 0.90
    rings, centers, frames = [], [], []
    n = 16
    Ls, Lt = 0.050, 0.170
    for i in range(n + 1):
        s = Lt * i / n
        if s <= Ls:
            c = top + Vector((0, 0, -s))
            tang = Vector((0, 0, -1))
        else:
            ang = (s - Ls) / R
            c = top + Vector((0, 0, -Ls)) + Vector((0, R * (1 - cos(ang)), -R * sin(ang)))
            tang = Vector((0, sin(ang), -cos(ang)))
        fwd = Vector((0, 1, 0))
        fwd = (fwd - tang * fwd.dot(tang)).normalized()
        rings.append(rrect(0.0300, 0.0224, 0.0035, 3))
        centers.append(c)
        frames.append((fwd, Vector((1, 0, 0))))
    m = L.loft_along('Mag', centers, frames, rings, mat=F('poly_black'))
    bevel(m, 0.0008, 2, angle=40)
    parts = [m]
    for k in range(3):
        idx = 9 + k * 2
        c = centers[idx]
        f = frames[idx][0]
        tang = (centers[idx + 1] - centers[idx - 1]).normalized()
        for sx in (-1, 1):
            rb = box('mrib', (0.0014, 0.0220, 0.0026), (0, 0, 0), mat=F('poly_black'))
            M = Matrix((Vector((1, 0, 0)), f, -tang)).transposed().to_4x4()
            M.translation = c + Vector((sx * 0.0115, 0, 0)) - f * 0.002
            rb.data.transform(M)
            bevel(rb, 0.0004, 1)
            parts.append(rb)
    tang = (centers[-1] - centers[-2]).normalized()
    f = frames[-1][0]
    fp = extrude('floor', rrect(0.0280, 0.0380, 0.005, 4), -0.0045, 0.0012, 'Z', mat=F('poly_black'))
    M = Matrix((Vector((1, 0, 0)), f, -tang)).transposed().to_4x4()
    fp.data.transform(Matrix.Translation(centers[-1] + f * 0.0010) @ M)
    bevel(fp, 0.0010, 2, angle=35)
    parts.append(fp)
    # top rounds (9 mm, brass + FMJ) staggered
    for k, (dx, dz) in enumerate(((0.0040, 0.0), (-0.0040, -0.0060))):
        case = lathe('case', [(-0.0095, 0), (-0.0095, 0.0048), (-0.0088, 0.0049), (0.0095, 0.0049), (0.0095, 0)],
                     segs=16, axis='Y', mat=F('brass'))
        bullet = lathe('bullet', [(0.0092, 0), (0.0092, 0.0045), (0.0120, 0.0043), (0.0140, 0.0034), (0.0152, 0.0018),
                                  (0.0156, 0)], segs=16, axis='Y', mat=F('copper'))
        r = join([case, bullet], 'round')
        r.data.transform(Matrix.Translation(top + Vector((dx, -0.0030, 0.0030 + dz))))
        parts.append(r)
    return join(parts, 'Mag')


# ------------------------------------------------------------------ CHISPA-DOT open reflex sight
def optic():
    O = F('optic_black')
    parts = []
    # riser mount clamping the rail
    mount = extrude('opt_mount', fillet([(-0.0330, RAIL_Z - 0.0060), (0.0100, RAIL_Z - 0.0060), (0.0100, 0.0370),
                                         (-0.0330, 0.0370)], [0.0015, 0.0015, 0.002, 0.002], 2),
                    -0.0125, 0.0125, 'X', mat=O)
    boolean(mount, L.pic_rail('opt_railcut', -0.08, 0.08, RAIL_Z, O, pitch=10, slot_w=0.0001, width_scale=1.03),
            solver='MANIFOLD')
    holes = [L.slot_cutter('mnt_win', (sx * 0.0125, -0.0115, 0.0315), (sx, 0, 0), (0, 1, 0), 0.026, 0.0060,
                           depth=0.004) for sx in (-1, 1)]
    boolean(mount, holes, solver='MANIFOLD')
    bevel(mount, 0.0006, 2)
    parts.append(mount)
    for y in (-0.0250, 0.0020):
        nut = cyl('opt_nut', 0.0036, 0.0040, (0.0140, y, RAIL_Z + 0.0050), 'X', segs=6, mat=F('steel_nitride'))
        bevel(nut, 0.0003, 1)
        parts.append(nut)
    # sight body (base with emitter) + window frame
    base = extrude('opt_base', fillet([(-0.0300, 0.0365), (0.0080, 0.0365), (0.0080, 0.0430), (-0.0300, 0.0430)],
                                      [0.002, 0.002, 0.0015, 0.0015], 2), -0.0128, 0.0128, 'X', mat=O)
    bt = extrude('opt_base_t', fillet([(-0.0128, -0.0300), (0.0128, -0.0300), (0.0128, 0.0080), (-0.0128, 0.0080)],
                                      [0.004, 0.004, 0.003, 0.003], 3), 0.0, 0.1, 'Z')
    boolean(base, bt, op='INTERSECT', solver='MANIFOLD')
    bevel(base, 0.0006, 2)
    # deck between the emitter and the window: sawtooth steps facing the eye, matt (it mirrored a low sun)
    saw, y = [], -0.0186
    while y < -0.0064:
        saw += [(y, 0.04296), (y + 0.00115, 0.0426)]
        y += 0.0012
    boolean(base, extrude('opt_saw', saw + [(y, 0.04296), (y, 0.0450), (-0.0186, 0.0450)], -0.0098, 0.0098, 'X'),
            solver='MANIFOLD')
    L.face_mat(base, F('antiglare'), lambda c, n: c.z > 0.0424 and abs(c.x) < 0.0112 and abs(n.x) < 0.9)
    parts.append(base)
    em = extrude('opt_emitter', fillet([(-0.0270, 0.0425), (-0.0190, 0.0425), (-0.0190, 0.0468), (-0.0250, 0.0475),
                                        (-0.0270, 0.0460)], 0.0008, 2), -0.0040, 0.0040, 'X', mat=O)
    bevel(em, 0.0003, 1)
    parts.append(em)
    wz0, wz1 = SIGHT_Z - 0.0090, SIGHT_Z + 0.0090
    frame_o = fillet([(-0.0128, 0.0420), (0.0128, 0.0420), (0.0128, wz1 + 0.0010), (0.0080, wz1 + 0.0046),
                      (-0.0080, wz1 + 0.0046), (-0.0128, wz1 + 0.0010)], [0.0, 0.0, 0.004, 0.003, 0.003, 0.004], 3)
    fr = extrude('opt_frame', frame_o, -0.0050, 0.0080, 'Y', mat=O)
    fside = extrude('opt_fside', fillet([(-0.0050, 0.0420), (0.0080, 0.0420), (0.0080, wz1 + 0.0046),
                                         (0.0010, wz1 + 0.0046), (-0.0050, wz1 - 0.0020)],
                                        [0.0, 0.0, 0.002, 0.002, 0.003], 2), -0.03, 0.03, 'X')
    boolean(fr, fside, op='INTERSECT', solver='MANIFOLD')
    wc = (wz0 + wz1) / 2
    boolean(fr, extrude('opt_win', rrect(0.0206, wz1 - wz0, 0.0030, 3, 0, wc), -0.05, 0.05, 'Y'), solver='MANIFOLD')
    bevel(fr, 0.0005, 2)
    L.face_mat(fr, F('antiglare'), lambda c, n: abs(c.x) < 0.0107 and wz0 - 0.0004 < c.z < wz1 + 0.0004
               and abs(n.y) < 0.9)
    parts.append(fr)
    for sx in (-1, 1):
        b2 = extrude('opt_btn', rrect(0.0070, 0.0042, 0.0016, 3, -0.0150, 0.0398), sx * 0.0128 - 0.0012,
                     sx * 0.0128 + 0.0012, 'X', mat=F('rubber'))
        bevel(b2, 0.0005, 2)
        parts.append(b2)
    tray = extrude('opt_tray', rrect(0.0140, 0.0050, 0.0015, 3, -0.0110, 0.0398), 0.0122, 0.0140, 'X', mat=O)
    bevel(tray, 0.0003, 1)
    parts.append(tray)
    opt = join(parts, 'Optic')
    lens = box('Lens', (0.0210, 0.0012, wz1 - wz0 + 0.0004), (0, 0.0015, wc))
    ret = L.reticle_mesh('Reticle', (0, 0.0003, SIGHT_Z), r_in=0.0021, r_out=0.0025, dot=0.00034, ticks=False)
    return opt, lens, ret


def build():
    L.reset_scene()
    body = []
    body += upper_receiver()
    body += lower_receiver()
    body += pistol_grip()
    body += small_parts()
    body += handguard()
    body += barrel_and_hider()
    body += foregrip()
    body += stock()
    Body = join(body, 'Body')
    opt, lens, ret = optic()
    objs = dict(Body=Body, Bolt=bolt(), ChargingHandle=charging_handle(), Trigger=trigger(), Mag=magazine(),
                Optic=opt, Lens=lens, Reticle=ret)
    return objs


def grip_point():
    return gpt(0.42, -0.0020)


GP = grip_point()


def Q(x, y, z):
    return Vector((x, y, z)) - GP


# ------------------------------------------------------------------ markings
def chispa_sticker_items():
    O = [226, 112, 28, 255]
    Wt = [240, 236, 226, 255]
    K = [24, 24, 24, 255]
    items = [{'t': 'ellipse', 'box': [8, 8, 504, 504], 'fill': K},
             {'t': 'ellipse', 'box': [24, 24, 488, 488], 'fill': O}]
    for it in L.spark_logo_items(96, 52, 3.2, fill=K):
        it = dict(it)
        if it.get('fill') == [0, 0, 0, 0]:
            it['fill'] = Wt
        items.append(it)
    items.append({'t': 'text', 'text': 'LA CHISPA', 'font': 'sans_bold', 'size': 66, 'xy': [256, 428], 'fill': K,
                  'spacing': 3})
    return items


def decals(shift):
    D = os.path.join(L.BUILD, WID, 'decals')
    Wc = [255, 255, 255, 255]
    specs = [
        {'name': 'mw_left', 'w': 1024, 'h': 640, 'items': [
            {'t': 'text', 'text': 'CHISPA-9', 'font': 'sans_bold', 'size': 150, 'xy': [600, 140], 'fill': Wc,
             'spacing': 12},
            {'t': 'line', 'pts': [[220, 250], [980, 250]], 'fill': Wc, 'width': 6},
            {'t': 'text', 'text': 'BATTLE DE BARRIO', 'font': 'sans_bold', 'size': 66, 'xy': [600, 330], 'fill': Wc,
             'spacing': 8},
            {'t': 'text', 'text': 'CAL 9mm  ·  BdB-09-01357', 'font': 'mono_bold', 'size': 52, 'xy': [600, 440],
             'fill': Wc}] + L.spark_logo_items(20, 40, 1.8)},
        {'name': 'up_right', 'w': 1024, 'h': 192, 'items': [
            {'t': 'text', 'text': 'HECHO EN EL BARRIO', 'font': 'sans_bold', 'size': 74, 'xy': [512, 96],
             'fill': Wc, 'spacing': 6}]},
        {'name': 'sel_S', 'w': 128, 'h': 128, 'items': [
            {'t': 'text', 'text': 'S', 'font': 'sans_bold', 'size': 110, 'xy': [64, 64], 'fill': Wc}]},
        {'name': 'sel_1', 'w': 128, 'h': 128, 'items': [
            {'t': 'text', 'text': '1', 'font': 'sans_bold', 'size': 110, 'xy': [64, 64], 'fill': Wc}]},
        {'name': 'sel_R', 'w': 128, 'h': 128, 'items': [
            {'t': 'text', 'text': 'R', 'font': 'sans_bold', 'size': 110, 'xy': [64, 64], 'fill': Wc}]},
        {'name': 'optic_l', 'w': 1024, 'h': 192, 'items': [
            {'t': 'text', 'text': 'CHISPA-DOT', 'font': 'sans_bold', 'size': 120, 'xy': [560, 96], 'fill': Wc,
             'spacing': 8}] + L.spark_logo_items(10, 6, 1.8)},
        {'name': 'hg_logo', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'CHISPA', 'font': 'sans_bold', 'size': 140, 'xy': [600, 128], 'fill': Wc,
             'spacing': 26}] + L.spark_logo_items(40, 28, 2.0)},
        {'name': 'mag_side', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BdB  9mm  ·  30', 'font': 'sans_bold', 'size': 110, 'xy': [512, 128],
             'fill': Wc, 'spacing': 6}]},
        {'name': 'sticker', 'w': 512, 'h': 512, 'items': chispa_sticker_items()},
        {'name': 'stock', 'w': 512, 'h': 256, 'items': L.bull_logo_items(30, 10, 2.3) + [
            {'t': 'text', 'text': 'BdB', 'font': 'sans_bold', 'size': 130, 'xy': [380, 128], 'fill': Wc}]},
    ]
    paths = L.render_decal_images(specs, D)
    s = shift

    def c(x, y, z):
        return (x - s.x, y - s.y, z - s.z)
    fill = (0.80, 0.80, 0.76)
    L.add_decal('mw_left', paths['mw_left'], c(-LO_HW - 0.0002, 0.0320, -0.0490), (-1, 0, 0), (0, 0, 1), 0.040,
                0.025, kind='engrave', fill=fill, fill_amt=0.8)
    L.add_decal('up_right', paths['up_right'], c(UP_HW, -0.0690, 0.0028), (1, 0, 0), (0, 0, 1), 0.024, 0.0045,
                kind='engrave', fill=fill, fill_amt=0.6)
    L.add_decal('sel_S', paths['sel_S'], c(-LO_HW, -0.0605, -0.0200), (-1, 0, 0), (0, 0, 1), 0.0040, 0.0040,
                kind='engrave', fill=(0.9, 0.9, 0.88))
    L.add_decal('sel_1', paths['sel_1'], c(-LO_HW, -0.0500, -0.0098), (-1, 0, 0), (0, 0, 1), 0.0038, 0.0038,
                kind='engrave', fill=(0.9, 0.9, 0.88))
    L.add_decal('sel_R', paths['sel_R'], c(-LO_HW, -0.0395, -0.0200), (-1, 0, 0), (0, 0, 1), 0.0040, 0.0040,
                kind='engrave', fill=(0.85, 0.35, 0.08))
    L.add_decal('optic_l', paths['optic_l'], c(-0.0128, -0.0030, 0.0398), (-1, 0, 0), (0, 0, 1), 0.0152, 0.00285,
                kind='engrave', fill=fill, fill_amt=0.7)
    L.add_decal('hg_logo', paths['hg_logo'], c(-0.0185, 0.1850, -0.0005), (-1, 0, 0), (0, 0, 1), 0.026, 0.0065,
                kind='engrave', fill=fill, fill_amt=0.55)
    L.add_decal('mag_side', paths['mag_side'], c(-0.0112, MAG_Y, -0.0880), (-1, 0, 0), (0, 0, 1), 0.026, 0.0065,
                kind='engrave', fill=(0.12, 0.12, 0.12), fill_amt=0.5)
    L.add_decal('sticker', paths['sticker'], c(-0.0112, MAG_Y + 0.006, -0.1380), (-1, 0, 0), (0, 0, 1), 0.022, 0.022,
                kind='sticker', depth=0.004)
    L.add_decal('stock', paths['stock'], c(-0.0110, -0.2560, 0.0180), (-1, 0, 0), (0, 0, 1), 0.026, 0.013,
                kind='engrave', fill=(0.55, 0.55, 0.52), fill_amt=0.5)


def extra_fns():
    def stipple(nb, ch):
        P = ch['P']
        cells = nb.voronoi(P, 1400.0, feature='F1', rand=0.9)
        bumps = nb.smooth(0.15, 0.55, cells)
        ch['height'] = nb.add(ch['height'], nb.mul(nb.sub(1.0, bumps), 0.00008))
        ch['rough'] = nb.add(ch['rough'], nb.mul(bumps, 0.07))
    return {k: stipple for k, p in L.FIN_REG.items() if p.get('stip')}


# ------------------------------------------------------------------ first-person arms pose (origin = grip point)
def arm_pose():
    W, U = W_AX, U_AX
    trig = Q(0.0, -0.0051, -0.0440)
    fg_c = fpt(0.0) - GP
    return {
        'R': {
            'search': {'axis': tuple(W), 'front': tuple(U), 'center': (0.0, 0.0, 0.0),
                       'phi': [0, 10, 20, 30], 'psi': [-12, 0, 12],
                       's': [-0.024, -0.016, -0.008], 'u': [-0.030, -0.020, -0.010, 0.0],
                       'x': [0.024, 0.030, 0.036], 'wrist_free': 40.0,
                       'wrap': ('middle', 'ring', 'pinky'), 'index_target': tuple(trig),
                       'web': tuple(Q(*gpt(0.116, -0.0282)))},
            'approach': False,
            'fingers': {'index': {'mode': 'reach', 'target': tuple(trig), 'pad_t': 0.55,
                                  'ranges': [(-15, 70), (0, 100), (0, 75)], 'abd': (-12, 12, 5)}},
            'spread': {'middle': 0.0, 'ring': 0.0, 'pinky': -2.0},
            'max_wrist': 60.0,
            'thumb': {'mode': 'reach', 'target': tuple(Q(-0.0215, -0.0400, -0.0110)), 'pad_t': 0.6,
                      'roll': (-110, 30, 15)},
            'elbow': (0.15, -0.28, -0.13),
        },
        'L': {
            'search': {'axis': tuple(-FG_D), 'front': tuple(FG_U), 'center': tuple(fg_c),
                       'phi': [-20, 0, 20, 40], 'psi': [-15, 0, 15],
                       's': [-0.046, -0.036, -0.026], 'u': [-0.004, 0.006, 0.016], 'x': [0.016, 0.022, 0.028],
                       'wrist_free': 40.0, 'wrap': ('index', 'middle', 'ring', 'pinky'),
                       'palm_target': tuple(fpt(0.45, -0.004, -0.0140) - GP)},
            'approach': False,
            'fingers': {},
            'max_wrist': 60.0,
            'thumb': {'mode': 'reach', 'target': tuple(Q(-0.0205, 0.1900, -0.0080)), 'pad_t': 0.6},
            'elbow': (-0.10, 0.00, -0.26),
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
    L.set_origin(objs['Mag'], P(0, MAG_Y, MW_BOT))
    L.set_origin(objs['Bolt'], P(0, -0.0200, 0.0010))
    L.set_origin(objs['ChargingHandle'], P(-0.0137, 0.0590, 0.0064))
    L.set_origin(objs['Trigger'], P(0, -0.0150, -0.0230))
    for k in ('Optic', 'Lens', 'Reticle'):
        L.set_origin(objs[k], P(0, -0.0120, RAIL_TOP))
    decals(gp)
    bake_objs = [objs[k] for k in ('Body', 'Optic', 'Mag', 'Bolt', 'ChargingHandle', 'Trigger')]
    weights = {'Optic': 1.3, 'ChargingHandle': 1.1, 'Bolt': 0.5, 'Trigger': 1.0, 'Mag': 0.85, 'Body': 1.0}
    eye = P(-0.050, -0.140, SIGHT_Z + 0.040)
    mat, paths = L.bake_weapon_textures(bake_objs, WID, res=4096, quick=QUICK,
                                        hide=[objs['Lens'], objs['Reticle']], weights=weights,
                                        extra_fns=extra_fns(), island_weight=L.fp_island_weight(eye))
    L.split_lens(objs['Lens'], L.make_lens_materials(WID, coat=(0.80, 0.36, 0.10), tint=(0.12, 0.15, 0.16)))
    L.assign_mat(objs['Reticle'], L.make_emissive_material('M_Reticle', strength=8.0))
    for d in list(L.DECALS):
        L.delete(d['empty'])
    root = L.empty(WID)
    for k in ('Body', 'Optic', 'Lens', 'Reticle', 'Mag', 'Bolt', 'ChargingHandle', 'Trigger'):
        L.parent_keep(objs[k], root)
    pts = {
        'Muzzle': P(0, 0.2620, 0.0),
        'ADS': P(0, 0.0015 - 0.0800, SIGHT_Z),
        'Eject': P(0.0160, 0.0000, 0.0030),
        'LeftHand': P(-0.0150, 0.1650, -0.0560),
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
        'display_name': 'CHISPA-9',
        'required_nodes': ['Muzzle', 'ADS', 'Eject', 'LeftHand', 'Body', 'Optic', 'Lens', 'Reticle', 'Mag', 'Bolt',
                           'ChargingHandle', 'Trigger'] + ([] if NOARMS else ['Arms', 'Arm_R', 'Arm_L']),
        'sight_objects': ['Reticle'],
        'textures': {'atlas': '4096 base/normal/ORM (webp)' if not QUICK else '1024 (quick)',
                     'lens': '512 RGBA (webp)', 'arms': 'shared: arms.glb'},
        'notes': ('SMG. Bolt visible in the ejection port (blowback, slides +Z glTF ~0.045 m); ChargingHandle = '
                  'left side-charger with orange knob (pull +Z glTF ~0.09 m along its slot); Mag pivot at the '
                  'magwell mouth (drops -Y glTF); Trigger pivot at its pin. Vertical foregrip in Body (left hand). '
                  'Reticle = emissive dot+ring in the CHISPA-DOT open reflex; ADS 8 cm behind its window.'),
        'render': {
            'detail': {'target': list(P(0, -0.010, -0.010)), 'offset': [-0.28, 0.10, 0.12], 'lens': 50},
            'detail_r': {'target': list(P(0, 0.000, 0.000)), 'offset': [0.27, 0.06, 0.08], 'lens': 50},
            'fp': {'offset': [0.120, -0.180, 0.270], 'rot': [1.5, -3.0, -3.0], 'fov': 56, 'env_rot': 200,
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
