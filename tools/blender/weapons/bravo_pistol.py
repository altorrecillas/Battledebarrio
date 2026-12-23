"""
bravo_pistol.py - BRAVO-45 pistol (Battle de Barrio). Original design.

    blender -b --factory-startup -P bravo_pistol.py -- [--preview] [--quick] [--noarms] [--norender]

Full-size .45 striker-fired service pistol: polymer frame with stippled grip and brass grip
medallions, black-nitride steel slide with angled serrations, TiN-gold barrel, three-dot
night sights (emissive 'SightDots', child of the slide), accessory rail.

Design frame: bore axis on z=0, barrel toward +Y, up +Z, right +X (metres).
At the end everything is shifted so the right-hand grip point is the origin.
Animatable: Bolt (= slide, recoils toward -Y Blender / +Z glTF ~0.030 m), Mag (drops along the grip
axis), Trigger (rotates about X at its pin).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdb_lib as L
from bdb_lib import F, fillet, rrect, extrude, lathe, box, cyl, boolean, bevel, join, V
import bpy, bmesh, json, math, time
from math import radians, sin, cos, tan, pi
from mathutils import Vector, Matrix

WID = 'bravo_pistol'
ARGS = L.script_args()
QUICK = '--quick' in ARGS
PREVIEW = '--preview' in ARGS
NOARMS = '--noarms' in ARGS
NORENDER = '--norender' in ARGS

# ------------------------------------------------------------------ key dimensions
SL_Y0, SL_Y1 = -0.0900, 0.1080     # slide rear / front face
SL_HW = 0.0127                      # slide half width
SL_ZT = 0.0175                      # slide top flat
SL_ZB_R, SL_ZB_F = -0.0105, -0.0160  # slide bottom (rear / front section)
SL_STEP_Y = 0.0400
FR_HW = 0.0112                      # frame half width
GRIP_ANG = radians(18.0)
GRIP_TOP = Vector((0, -0.0330, -0.0220))
GRIP_LEN = 0.0920
SIGHT_Z = 0.0226                    # front-dot centre = sight line
RS_Y0, RS_Y1 = -0.0815, -0.0680     # rear sight block (rear face / front face)
FS_Y0 = 0.0900                      # front sight post rear face
W_AX = Vector((0, -sin(GRIP_ANG), -cos(GRIP_ANG)))   # down the grip
U_AX = Vector((0, cos(GRIP_ANG), -sin(GRIP_ANG)))    # forward, perpendicular to the grip
X_AX = Vector((1, 0, 0))
MAG_U = 0.0025                                        # magazine offset toward the front strap

L.FINISH.update({
    # black nitrided slide steel
    'steel_black': L.surf(base=L.hexcol('#34363a'), base_var=0.08, mottle=0.07, rough=0.40, rough_var=0.10,
                          metal=0.88, wear=0.55, wear_col=L.hexcol('#b6b7b8'), wear_metal=1.0, wear_rough=0.22,
                          scratch=0.6, grime=0.55, dust=0.2, smudge=0.45, grain_scale=1500, grain_h=0.000004),
    # titanium-nitride barrel (gold), wears to bright steel
    'tin_gold': L.surf(base=L.hexcol('#a98a4a'), base_var=0.07, mottle=0.06, rough=0.28, rough_var=0.10,
                       metal=1.0, wear=0.4, wear_col=L.hexcol('#c8c6c0'), wear_metal=1.0, wear_rough=0.2,
                       scratch=0.45, grime=0.75, grime_col=(0.025, 0.02, 0.015), dust=0.08, smudge=0.4,
                       grain_scale=1500, grain_h=0.000004),
})


def gpt(t, u=0.0, x=0.0):
    """Point on the grip frame: t = fraction down the grip axis, u forward, x right."""
    return GRIP_TOP + W_AX * (t * GRIP_LEN) + U_AX * u + X_AX * x


# ------------------------------------------------------------------ slide (Bolt)
def slide():
    st = F('steel_black')
    front = fillet([(-SL_HW, SL_ZB_F), (SL_HW, SL_ZB_F), (SL_HW, 0.0098), (0.0086, SL_ZT), (-0.0086, SL_ZT),
                    (-SL_HW, 0.0098)], [0.0005, 0.0005, 0.0016, 0.0010, 0.0010, 0.0016], 3)
    s = extrude('slide', front, SL_Y0, SL_Y1, 'Y', mat=st)
    side = fillet([(SL_Y0, SL_ZB_R), (SL_STEP_Y, SL_ZB_R), (SL_STEP_Y + 0.004, SL_ZB_F), (SL_Y1 - 0.003, SL_ZB_F),
                   (SL_Y1, SL_ZB_F + 0.003), (SL_Y1, SL_ZT - 0.0052), (SL_Y1 - 0.0095, SL_ZT),
                   (SL_Y0 + 0.0015, SL_ZT), (SL_Y0, SL_ZT - 0.0015)],
                  [0.0006, 0.0015, 0.0015, 0.0008, 0.0008, 0.002, 0.004, 0.0008, 0.0008], 3)
    boolean(s, extrude('sl_side', side, -0.03, 0.03, 'X'), op='INTERSECT', solver='MANIFOLD')
    top = [(-SL_HW - 0.001, SL_Y0 - 0.001), (SL_HW + 0.001, SL_Y0 - 0.001), (SL_HW + 0.001, SL_Y1 - 0.018),
           (0.0106, SL_Y1 + 0.001), (-0.0106, SL_Y1 + 0.001), (-SL_HW - 0.001, SL_Y1 - 0.018)]
    boolean(s, extrude('sl_top', top, -0.05, 0.05, 'Z'), op='INTERSECT', solver='MANIFOLD')
    cuts = [cyl('bore_h', 0.0077, 0.090, (0, SL_Y1, 0), 'Y', segs=36),
            cyl('guide_h', 0.0044, 0.070, (0, SL_Y1, -0.0112), 'Y', segs=20),
            box('port', (0.0240, 0.0440, 0.0300), (0.0105, 0.0180, 0.0165))]
    # angled cocking serrations (rear 8, front 5), both sides
    for sx in (-1, 1):
        for k in range(8):
            y = -0.0838 + k * 0.0033
            c = box('ser', (0.0030, 0.0014, 0.0210), (sx * (SL_HW + 0.0008), y, 0.0010))
            L.transform(c, rot=(-9, 0, 0), pivot=(sx * (SL_HW + 0.0008), y, 0.0010))
            cuts.append(c)
        for k in range(5):
            y = 0.0640 + k * 0.0033
            c = box('ser', (0.0030, 0.0014, 0.0225), (sx * (SL_HW + 0.0008), y, -0.0020))
            L.transform(c, rot=(-9, 0, 0), pivot=(sx * (SL_HW + 0.0008), y, -0.0020))
            cuts.append(c)
    boolean(s, cuts, solver='MANIFOLD')
    bevel(s, 0.0005, 2, angle=35)
    parts = [s]
    # rear sight: dovetailed block, U notch, two dots on the rear face
    rs = extrude('rsight', fillet([(RS_Y0, 0.0160), (RS_Y1, 0.0160), (RS_Y1, 0.0230), (RS_Y0 + 0.0012, 0.0230),
                                   (RS_Y0, 0.0218)], [0, 0, 0.0005, 0.0008, 0.0004], 2),
                 -0.0082, 0.0082, 'X', mat=F('steel_park'))
    # one cutter at a time: overlapping cutters in a single boolean left the notch closed at the top and at the front
    boolean(rs, box('notch', (0.0046, 0.030, 0.0060), (0, -0.075, 0.0222 + 0.0030)), solver='MANIFOLD')
    boolean(rs, cyl('notch_b', 0.0023, 0.030, (0, -0.075, 0.0222), 'Y', segs=24), solver='MANIFOLD')
    ch = []
    for sx in (-1, 1):       # chamfered outer top edges
        c = box('rs_ch', (0.004, 0.03, 0.004), (sx * 0.0090, -0.075, 0.0236))
        L.transform(c, rot=(0, 45, 0), pivot=(sx * 0.0090, -0.075, 0.0236))
        ch.append(c)
    boolean(rs, ch, solver='MANIFOLD')
    bevel(rs, 0.0003, 2)
    parts.append(rs)
    screw = L.hex_screw('rs_screw', (0.0050, -0.0748, 0.0230), (0, 0, 1), r=0.0014, h=0.0004, mat=F('steel_park'))
    parts.append(screw)
    # front sight post on a dovetail base
    fs = extrude('fsight', fillet([(FS_Y0, 0.0165), (0.0975, 0.0165), (0.0975, 0.0214), (0.0952, 0.0245),
                                   (FS_Y0, 0.0245)], [0, 0, 0.0008, 0.0006, 0.0003], 2),
                 -0.0020, 0.0020, 'X', mat=F('steel_park'))
    bevel(fs, 0.0002, 1)
    fb = extrude('fs_base', fillet([(-0.0046, 0.0168), (0.0046, 0.0168), (0.0034, 0.0184), (-0.0034, 0.0184)],
                                   0.0003, 1), 0.0895, 0.0985, 'Y', mat=F('steel_park'))
    parts += [fs, fb]
    # extractor (right, behind the port) + loaded-chamber bump
    ex = extrude('extractor', fillet([(-0.0215, 0.0040), (-0.0030, 0.0040), (-0.0030, 0.0075), (-0.0200, 0.0075)],
                                     0.0008, 2), SL_HW - 0.0005, SL_HW + 0.0007, 'X', mat=F('steel_black'))
    bevel(ex, 0.0003, 1)
    parts.append(ex)
    # striker cover plate (rear face)
    bp = extrude('backplate', rrect(0.0150, 0.0165, 0.0025, 3, cy=0.0032), SL_Y0 - 0.0004, SL_Y0 + 0.002, 'Y',
                 mat=F('poly_black'))
    bevel(bp, 0.0003, 1)
    parts.append(bp)
    return join(parts, 'Bolt')


def sight_dots():
    d = [cyl('dot_f', 0.00145, 0.0004, (0, FS_Y0 - 0.0001, SIGHT_Z), 'Y', segs=24)]
    for sx in (-1, 1):
        d.append(cyl('dot_r', 0.0009, 0.0004, (sx * 0.0050, RS_Y0 - 0.0001, 0.0206), 'Y', segs=20))
    return join(d, 'SightDots')


# ------------------------------------------------------------------ barrel, guide rod
def barrel():
    tin = F('tin_gold')
    hood = box('hood', (0.0150, 0.0500, 0.0128), (0, 0.0170, 0.0024), mat=tin)
    lci = box('lci', (0.0030, 0.0040, 0.003), (0, -0.0070, 0.0088))      # loaded-chamber notch
    boolean(hood, lci, solver='MANIFOLD')
    bevel(hood, 0.0006, 2)
    tube = lathe('barrel', [(0.0380, 0), (0.0380, 0.0072), (SL_Y1 + 0.0002, 0.0072), (SL_Y1 + 0.0007, 0.0067),
                            (SL_Y1 + 0.0007, 0.0061), (SL_Y1 + 0.0003, 0.0057), (SL_Y1 - 0.0150, 0.0057),
                            (SL_Y1 - 0.0150, 0)], segs=36, axis='Y', mat=tin)
    gr = lathe('guide', [(0.0600, 0), (0.0600, 0.0031), (SL_Y1 - 0.0010, 0.0031), (SL_Y1 - 0.0004, 0.0026),
                         (SL_Y1 - 0.0004, 0)], segs=18, axis='Y', mat=F('steel_bare'), center=(0, 0, -0.0112))
    # recoil spring coils visible around the rod
    spr = []
    for k in range(5):
        y = SL_Y1 - 0.0030 - k * 0.0034
        spr.append(L.torus('coil', 0.0037, 0.0005, (0, y, -0.0112), 'Y', seg_major=18, seg_minor=6,
                           mat=F('steel_carbon')))
    return [hood, tube, gr] + spr


# ------------------------------------------------------------------ frame, grip, controls
def frame():
    pb = F('poly_black')
    side = [(-0.0920, -0.0108), (SL_STEP_Y, -0.0108), (SL_STEP_Y + 0.004, SL_ZB_F - 0.0003),
            (0.1022, SL_ZB_F - 0.0003), (0.1030, -0.0185), (0.1030, -0.0300), (0.1000, -0.0312), (0.0560, -0.0312),
            (0.0500, -0.0262), (0.0040, -0.0242), (-0.0090, -0.0262), (-0.0200, -0.0340), (-0.0480, -0.0260),
            (-0.0575, -0.0160), (-0.0690, -0.0140), (-0.0830, -0.0136), (-0.0920, -0.0124)]
    # (thin tail: the web of the shooting hand sits right under it and a deeper one came out through the glove)
    side = fillet(side, [0.0008, 0.0010, 0.0010, 0.0008, 0.0010, 0.0010, 0.0010, 0.0015, 0.0020, 0.0015, 0.0010,
                         0.0, 0.0, 0.0030, 0.0030, 0.0030, 0.0012], 3)
    f = extrude('frame', side, -FR_HW, FR_HW, 'X', mat=pb)
    # trigger guard loop
    g = extrude('guard', fillet([(0.0570, -0.0250), (0.0570, -0.0440), (0.0520, -0.0505), (-0.0010, -0.0505),
                                 (-0.0110, -0.0420), (-0.0110, -0.0280)], [0, 0.004, 0.002, 0.004, 0.006, 0], 3),
                -0.0058, 0.0058, 'X', mat=pb)
    gh = extrude('guard_h', fillet([(-0.0040, -0.0470), (0.0505, -0.0470), (0.0505, -0.0235), (-0.0040, -0.0235)],
                                   [0.006, 0.004, 0.0, 0.0], 3), -0.02, 0.02, 'X')
    boolean(g, gh, solver='MANIFOLD')
    # full-width web where guard meets grip (carries the magazine release)
    web = extrude('gweb', fillet([(-0.0125, -0.0240), (-0.0010, -0.0240), (-0.0010, -0.0290), (-0.0045, -0.0372),
                                  (-0.0110, -0.0420), (-0.0140, -0.0330)], [0, 0, 0.002, 0.003, 0.004, 0], 3),
                  -FR_HW, FR_HW, 'X', mat=pb)
    boolean(f, [g, web], op='UNION', solver='MANIFOLD')
    cuts = []
    for y in (0.0700, 0.0860):                                      # rail cross slots
        cuts.append(box('rslot', (0.030, 0.0040, 0.0040), (0, y, -0.0312)))
    for sx in (-1, 1):                                              # rail side grooves
        cuts.append(box('rlip', (0.0024, 0.0500, 0.0016), (sx * FR_HW, 0.0800, -0.0272)))
        cuts.append(box('tgcut', (0.0020, 0.0300, 0.0050), (sx * (FR_HW + 0.0004), 0.0260, -0.0200)))  # thumb shelf
    boolean(f, cuts, solver='MANIFOLD')
    bevel(f, 0.0006, 2, angle=35)
    return [f]


def grip():
    rings, centers, frames = [], [], []
    ts = [-0.040, -0.015, 0.03, 0.09, 0.16, 0.24, 0.32, 0.40, 0.48, 0.56, 0.64, 0.72, 0.80, 0.86, 0.91, 0.95,
          0.975, 0.99, 1.0]
    for t in ts:
        tt = max(0.0, t)
        a = 0.0240 + 0.0010 * sin(pi * min(1.0, tt))
        kb = min(1.0, max(0.0, (t + 0.015) / 0.265))
        b = 0.0108 + 0.0044 * kb * kb * (3 - 2 * kb)
        k = min(1.0, max(0.0, (t - 0.04) / 0.26))
        nexp = 4.0 - 1.4 * k * k * (3 - 2 * k)
        if t > 0.84:                                                # magwell flare
            k = (t - 0.84) / 0.16
            a += 0.0012 * k
            b += 0.0013 * k
        if t > 0.975:
            k = (t - 0.975) / 0.025
            a -= 0.0010 * k * k
            b -= 0.0010 * k * k
        ring = []
        seg = 44
        for i in range(seg):
            th = 2 * pi * i / seg
            c, s = cos(th), sin(th)
            n = nexp
            u = a * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
            v = b * (abs(s) ** (2 / n)) * (1 if s >= 0 else -1)
            if u < 0:   # palm swell on the backstrap
                u -= 0.0016 * max(0.0, 1 - abs(tt - 0.40) / 0.28) * (abs(u) / a) ** 3
            ring.append((u, v))
        rings.append(ring)
        centers.append(gpt(t))
        frames.append((U_AX, X_AX))
    g = L.loft_along('grip', centers, frames, rings, mat=F('poly_black', stip=1))
    # magazine well opening at the bottom
    mw = L.loft_along('mwell', [gpt(0.70, MAG_U), gpt(1.08, MAG_U)], [(U_AX, X_AX)] * 2,
                      [rrect(0.0356, 0.0226, 0.0045, 3)] * 2)
    cuts = [mw]
    meds = []
    for sx in (-1, 1):       # medallion bezels
        c = gpt(0.33, -0.003, sx * 0.0152)
        bz = cyl('med_bz', 0.0076, 0.0040, c, 'X', segs=36)
        cuts.append(bz)
        md = cyl('medal', 0.0068, 0.0016, c - X_AX * sx * 0.0004, 'X', segs=36, mat=F('brass'))
        bevel(md, 0.0004, 2, angle=40)
        meds.append(md)
    # backstrap insert seam
    for sx in (-1, 1):
        sm = L.loft_along('seam', [gpt(0.08, -0.0175, sx * 0.0150), gpt(0.97, -0.0175, sx * 0.0165)],
                          [(U_AX, X_AX)] * 2, [rrect(0.0008, 0.0016, 0.0, 1)] * 2)
        cuts.append(sm)
    boolean(g, cuts, solver='MANIFOLD')
    bevel(g, 0.0006, 2, angle=35)
    return [g] + meds


def controls():
    P = []
    sp = F('steel_park')
    pb = F('poly_black')
    # slide stop (left)
    ss = fillet([(-0.0120, -0.0112), (0.0240, -0.0112), (0.0262, -0.0126), (0.0240, -0.0142), (-0.0010, -0.0146),
                 (-0.0040, -0.0182), (-0.0130, -0.0186), (-0.0150, -0.0150)],
                [0.001, 0.001, 0.0015, 0.001, 0.002, 0.0015, 0.0015, 0.002], 2)
    lev = extrude('slidestop', ss, -FR_HW - 0.0015, -FR_HW + 0.0003, 'X', mat=sp)
    gro = [box('ssg', (0.004, 0.0007, 0.006), (-FR_HW - 0.0016, -0.0120 + k * 0.0017, -0.0165)) for k in range(4)]
    boolean(lev, gro, solver='MANIFOLD')
    bevel(lev, 0.0004, 2)
    P.append(lev)
    P.append(L.pin_head('ss_pin', (-FR_HW - 0.0015, 0.0240, -0.0126), (-1, 0, 0), r=0.0016, h=0.0005, mat=sp))
    # takedown lever (both sides)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (FR_HW - 0.0004), sx * (FR_HW + 0.0010)))
        tk = extrude('takedown', fillet([(0.0330, -0.0116), (0.0392, -0.0116), (0.0392, -0.0178), (0.0336, -0.0188)],
                                        0.0008, 2), x0, x1, 'X', mat=sp)
        bevel(tk, 0.0003, 1)
        P.append(tk)
    # magazine release (left, guard web)
    mr = extrude('magrel', fillet([(-0.0098, -0.0266), (-0.0030, -0.0266), (-0.0030, -0.0336), (-0.0098, -0.0336)],
                                  0.0020, 3), -FR_HW - 0.0014, -FR_HW + 0.0004, 'X', mat=pb)
    bevel(mr, 0.0004, 2)
    P.append(mr)
    # pins (both sides)
    for (y, z) in ((0.0140, -0.0205), (0.0440, -0.0132), (-0.0700, -0.0136)):
        for sx in (-1, 1):
            if sx < 0 and abs(y - 0.0140) < 1e-4:
                continue
            P.append(L.pin_head('pin', (sx * FR_HW, y, z), (sx, 0, 0), r=0.0016, h=0.0005, mat=sp))
    return P


def trigger():
    prof = [(0.0170, -0.0195), (0.0208, -0.0265), (0.0236, -0.0335), (0.0250, -0.0392), (0.0240, -0.0414),
            (0.0216, -0.0412), (0.0200, -0.0372), (0.0172, -0.0305), (0.0128, -0.0238), (0.0112, -0.0195)]
    prof = fillet(prof, [0, 0.003, 0.004, 0.0015, 0.001, 0.001, 0.003, 0.004, 0.003, 0], 3)
    t = extrude('Trigger', prof, -0.0030, 0.0030, 'X', mat=F('poly_black'))
    slot = extrude('tslot', fillet([(0.0195, -0.0285), (0.0275, -0.0300), (0.0275, -0.0402), (0.0195, -0.0402)],
                                   0.0005, 2), -0.0011, 0.0011, 'X')
    boolean(t, slot, solver='MANIFOLD')
    bevel(t, 0.0004, 2)
    blade = extrude('safety_blade', fillet([(0.0210, -0.0292), (0.0246, -0.0312), (0.0262, -0.0376), (0.0252, -0.0396),
                                            (0.0226, -0.0380), (0.0204, -0.0322)], 0.0006, 2),
                    -0.0009, 0.0009, 'X', mat=F('steel_park'))
    bevel(blade, 0.0002, 1)
    return join([t, blade], 'Trigger')


# ------------------------------------------------------------------ magazine
def magazine():
    rings, centers, frames = [], [], []
    for t in (-0.07, 0.30, 0.70, 0.985):
        rings.append(rrect(0.0340, 0.0215, 0.0040, 3))
        centers.append(gpt(t, MAG_U))
        frames.append((U_AX, X_AX))
    body = L.loft_along('mag_body', centers, frames, rings, mat=F('steel_carbon'))
    bevel(body, 0.0006, 1, angle=40)
    # base pad (extended, finger lip at the front)
    pr, pc, pf = [], [], []
    for s, (au, bv, du) in zip((0.0, 0.004, 0.009, 0.0115, 0.0125),
                               ((0.0202, 0.0128, 0.0), (0.0206, 0.0132, 0.0003), (0.0206, 0.0132, 0.0008),
                                (0.0198, 0.0124, 0.0008), (0.0186, 0.0112, 0.0006))):
        pr.append(rrect(2 * au, 2 * bv, 0.0048, 3))
        pc.append(gpt(0.985, MAG_U + du) + W_AX * s)
        pf.append((U_AX, X_AX))
    pad = L.loft_along('mag_pad', pc, pf, pr, mat=F('poly_black'))
    bevel(pad, 0.0006, 2, angle=35)
    # top round (brass case + FMJ round nose), perpendicular to the mag axis
    top = gpt(-0.07, MAG_U) - W_AX * 0.0062 + X_AX * 0.0025
    case = lathe('case', [(-0.0114, 0), (-0.0114, 0.0058), (-0.0105, 0.0060), (0.0114, 0.0060), (0.0114, 0)],
                 segs=20, axis='Y', mat=F('brass'))
    bullet = lathe('bullet', [(0.0110, 0), (0.0110, 0.0057), (0.0150, 0.0055), (0.0175, 0.0045), (0.0192, 0.0028),
                              (0.0198, 0)], segs=20, axis='Y', mat=F('copper'))
    rnd = join([case, bullet], 'round')
    M = Matrix((X_AX, U_AX, -W_AX)).transposed().to_4x4()
    M.translation = top
    rnd.data.transform(M)
    return join([body, pad, rnd], 'Mag')


def build():
    L.reset_scene()
    body = []
    body += frame()
    body += grip()
    body += controls()
    body += barrel()
    Body = join(body, 'Body')
    objs = dict(Body=Body, Bolt=slide(), Mag=magazine(), Trigger=trigger(), SightDots=sight_dots())
    return objs


def grip_point():
    return gpt(0.40, -0.002)


GP = grip_point()


def Q(x, y, z):
    return Vector((x, y, z)) - GP


# ------------------------------------------------------------------ markings
def ring_items(size=128, width=14):
    return [{'t': 'ellipse', 'box': [6, 6, size - 6, size - 6], 'outline': [255, 255, 255, 255], 'width': width}]


def decals(shift):
    D = os.path.join(L.BUILD, WID, 'decals')
    Wc = [255, 255, 255, 255]
    specs = [
        {'name': 'slide_l', 'w': 1536, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BRAVO-45', 'font': 'sans_bold', 'size': 168, 'xy': [860, 128], 'fill': Wc,
             'spacing': 22}] + L.bull_logo_items(40, 12, 2.3)},
        {'name': 'slide_r', 'w': 1536, 'h': 192, 'items': [
            {'t': 'text', 'text': 'BdB ARMS  ·  CAL .45 AUTO', 'font': 'sans_bold', 'size': 104, 'xy': [768, 96],
             'fill': Wc, 'spacing': 6}]},
        {'name': 'hood', 'w': 1024, 'h': 224, 'items': [
            {'t': 'text', 'text': '.45 AUTO', 'font': 'sans_bold', 'size': 160, 'xy': [512, 112], 'fill': Wc,
             'spacing': 10}]},
        {'name': 'frame_r', 'w': 1536, 'h': 192, 'items': [
            {'t': 'text', 'text': 'HECHO EN EL BARRIO', 'font': 'sans_bold', 'size': 112, 'xy': [768, 96],
             'fill': Wc, 'spacing': 8}]},
        {'name': 'serial', 'w': 1024, 'h': 160, 'items': [
            {'t': 'text', 'text': 'BdB-45-00721', 'font': 'mono_bold', 'size': 112, 'xy': [512, 80], 'fill': Wc}]},
        {'name': 'medal', 'w': 256, 'h': 256, 'items': L.bull_logo_items(28, 28, 2.0)},
        {'name': 'plate', 'w': 256, 'h': 256, 'items': L.bull_logo_items(28, 28, 2.0)},
        {'name': 'ring', 'w': 128, 'h': 128, 'items': ring_items()},
        {'name': 'magpad', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BdB  .45', 'font': 'sans_bold', 'size': 150, 'xy': [512, 128], 'fill': Wc,
             'spacing': 12}]},
    ]
    paths = L.render_decal_images(specs, D)
    s = shift

    def c(p):
        p = Vector(p)
        return (p.x - s.x, p.y - s.y, p.z - s.z)
    fill = (0.80, 0.80, 0.77)
    L.add_decal('slide_l', paths['slide_l'], c((-SL_HW, -0.0300, 0.0026)), (-1, 0, 0), (0, 0, 1), 0.0480, 0.0080,
                kind='engrave', fill=fill, fill_amt=0.8)
    L.add_decal('slide_r', paths['slide_r'], c((SL_HW, -0.0335, -0.0040)), (1, 0, 0), (0, 0, 1), 0.0320, 0.0040,
                kind='engrave', fill=fill, fill_amt=0.6)
    L.add_decal('hood', paths['hood'], c((0.0075, 0.0225, 0.0052)), (1, 0, 0), (0, 0, 1), 0.0150, 0.0033,
                kind='engrave', fill=(0.20, 0.15, 0.07), fill_amt=0.7)
    L.add_decal('frame_r', paths['frame_r'], c((FR_HW, 0.0790, -0.0216)), (1, 0, 0), (0, 0, 1), 0.0300, 0.0038,
                kind='engrave', fill=(0.07, 0.07, 0.07), fill_amt=0.3)
    L.add_decal('serial', paths['serial'], c((-FR_HW, 0.0790, -0.0216)), (-1, 0, 0), (0, 0, 1), 0.0240, 0.0038,
                kind='engrave', fill=(0.75, 0.75, 0.72), fill_amt=0.6)
    for sx in (-1, 1):
        mc = gpt(0.33, -0.003, sx * 0.0152) + X_AX * sx * 0.0004
        L.add_decal('medal_%d' % (sx + 1), paths['medal'], c(mc), (sx, 0, 0), tuple(-W_AX), 0.0118, 0.0118,
                    kind='engrave', fill=(0.09, 0.06, 0.02), fill_amt=0.8, depth=0.002)
    L.add_decal('plate', paths['plate'], c((0, SL_Y0 - 0.0004, 0.0032)), (0, -1, 0), (0, 0, 1), 0.0092, 0.0092,
                kind='engrave', fill=(0.55, 0.55, 0.52), fill_amt=0.6, depth=0.002)
    L.add_decal('ring_f', paths['ring'], c((0, FS_Y0, SIGHT_Z)), (0, -1, 0), (0, 0, 1), 0.0039, 0.0039,
                kind='paint', color=(0.92, 0.92, 0.88), depth=0.0015)
    for sx in (-1, 1):
        L.add_decal('ring_r%d' % (sx + 1), paths['ring'], c((sx * 0.0050, RS_Y0, 0.0206)), (0, -1, 0), (0, 0, 1),
                    0.0028, 0.0028, kind='paint', color=(0.92, 0.92, 0.88), depth=0.0015)
    pc = gpt(0.985, MAG_U + 0.0006) + W_AX * 0.0125
    L.add_decal('magpad', paths['magpad'], c(pc), tuple(W_AX), tuple(U_AX), 0.026, 0.0065, kind='engrave',
                fill=(0.12, 0.12, 0.12), fill_amt=0.4)


def extra_fns():
    """Aggressive stipple on the grip (finish flagged stip=1)."""
    def stipple(nb, ch):
        P = ch['P']
        cells = nb.voronoi(P, 1500.0, feature='F1', rand=0.9)
        bumps = nb.smooth(0.12, 0.50, cells)
        tex = nb.mul(nb.sub(1.0, bumps), 0.00009)
        ch['height'] = nb.add(ch['height'], tex)
        ch['rough'] = nb.add(ch['rough'], nb.mul(bumps, 0.08))
    out = {}
    for k, p in L.FIN_REG.items():
        if p.get('stip'):
            out[k] = stipple
    return out


# ------------------------------------------------------------------ first-person arms pose (weapon space, origin = grip point)
def arm_pose():
    W, U = W_AX, U_AX
    return {
        'R': {
            'search': {'axis': tuple(W), 'front': tuple(U), 'center': (0.0, 0.0, 0.0),
                       'phi': [0, 10, 20, 30], 'psi': [-12, 0, 12],
                       's': [-0.024, -0.016, -0.008], 'u': [-0.030, -0.020, -0.010, 0.0],
                       'x': [0.024, 0.030, 0.036], 'wrist_free': 40.0,
                       'wrap': ('middle', 'ring', 'pinky'), 'index_target': tuple(Q(0.0, 0.0246, -0.0365)),
                       'web': tuple(Q(*gpt(-0.01, -0.0265)))},
            'approach': False,
            'fingers': {'index': {'mode': 'reach', 'target': tuple(Q(0.0, 0.0246, -0.0365)), 'pad_t': 0.55,
                                  'ranges': [(-15, 70), (0, 100), (0, 75)], 'abd': (-12, 12, 5)}},
            'spread': {'middle': 0.0, 'ring': 0.0, 'pinky': -2.0},
            'max_wrist': 55.0,
            'thumb': {'mode': 'reach', 'target': tuple(Q(-0.0190, 0.0280, -0.0120)), 'pad_t': 0.6,
                      'roll': (-110, 30, 15)},
            'elbow': (0.10, -0.30, -0.20),
        },
        'L': {
            'contact_arm_R': True,
            'search': {'axis': tuple(-W), 'front': tuple(U), 'center': (0.0, 0.0, 0.0),
                       'phi': [-20, -5, 10, 25], 'psi': [-45, -30, -15, 0, 15],
                       's': [-0.035, -0.020, -0.005], 'u': [0.020, 0.035, 0.050], 'x': [0.020, 0.030, 0.040],
                       'wrist_free': 40.0, 'wrap': ('index', 'middle', 'ring', 'pinky'),
                       'palm_target': (-0.0170, 0.004, -0.006)},
            'approach': False,
            'fingers': {},
            'max_wrist': 55.0,
            'thumb': {'mode': 'reach', 'target': tuple(Q(-0.0128, 0.0450, -0.0215)), 'pad_t': 0.6},
            'elbow': (-0.16, -0.27, -0.21),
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
    mouth = gpt(1.0, MAG_U)
    L.set_origin(objs['Mag'], mouth - gp)
    L.set_origin(objs['Bolt'], P(0, SL_Y0, 0))
    L.set_origin(objs['SightDots'], P(0, SL_Y0, 0))
    L.set_origin(objs['Trigger'], P(0, 0.0140, -0.0205))
    decals(gp)
    bake_objs = [objs[k] for k in ('Body', 'Bolt', 'Mag', 'Trigger')]
    weights = {'Bolt': 1.3, 'Body': 1.0, 'Mag': 0.65, 'Trigger': 1.0}
    eye = Vector((-0.06, -0.34, 0.12))
    mat, paths = L.bake_weapon_textures(bake_objs, WID, res=2048, quick=QUICK, hide=[objs['SightDots']],
                                        weights=weights, extra_fns=extra_fns(),
                                        island_weight=L.fp_island_weight(eye))
    L.assign_mat(objs['SightDots'], L.make_emissive_material('M_SightDots', color=(0.42, 1.0, 0.28), strength=3.0))
    for d in list(L.DECALS):
        L.delete(d['empty'])
    root = L.empty(WID)
    for k in ('Body', 'Bolt', 'Mag', 'Trigger'):
        L.parent_keep(objs[k], root)
    L.parent_keep(objs['SightDots'], objs['Bolt'])
    pts = {
        'Muzzle': P(0, SL_Y1 + 0.0007, 0.0),
        'ADS': P(0, RS_Y0 - 0.0800, SIGHT_Z),
        'Eject': P(0.0135, 0.0180, 0.0060),
        'LeftHand': P(-0.0200, -0.0300, -0.0600),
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
    drop = -W_AX
    meta = {
        'display_name': 'BRAVO-45',
        'required_nodes': ['Muzzle', 'ADS', 'Eject', 'LeftHand', 'Body', 'Bolt', 'Mag', 'Trigger', 'SightDots']
                          + ([] if NOARMS else ['Arms', 'Arm_R', 'Arm_L']),
        'sight_objects': [],
        'sight_points': {'front_dot': list(P(0, FS_Y0, SIGHT_Z))},
        'textures': {'atlas': '2048 base/normal/ORM (webp)' if not QUICK else '1024 (quick)',
                     'arms': 'shared: arms.glb'},
        'notes': ('Pistol. Bolt = slide (recoil: translate +Z glTF ~0.030 m, child SightDots moves with it); '
                  'barrel stays in Body. Mag pivot at the magwell mouth, drops along the grip axis '
                  '(glTF dir (0, %.3f, %.3f)). Trigger pivot at its pin (rotate about X). SightDots = emissive '
                  'three-dot night sights (front dot on the sight line). No optic: ADS 8 cm behind the rear '
                  'sight, front dot centred.' % (drop.z, -drop.y)),
        'render': {
            'detail': {'target': list(P(0, 0.000, -0.010)), 'offset': [-0.22, 0.06, 0.10], 'lens': 50},
            'detail_r': {'target': list(P(0, 0.010, -0.005)), 'offset': [0.21, 0.05, 0.08], 'lens': 50},
            'fp': {'offset': [0.072, -0.100, 0.225], 'rot': [3.0, -3.0, 8.0], 'fov': 55, 'env_rot': 200,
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
