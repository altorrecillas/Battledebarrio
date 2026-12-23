"""
halcon_sr.py - HALCON-338 bolt-action precision rifle (Battle de Barrio). Original design.

    blender -b --factory-startup -P halcon_sr.py -- [--preview] [--quick] [--noarms] [--norender] [--nobolthand]
                                                    [--bolttest]

.338-class bolt action in a flat-dark-earth aluminium chassis: round steel action with a scope rail,
free-float hexagonal forend with M-LOK slots + ARCA rail, long fluted barrel, 3-port muzzle brake,
folding skeleton buttstock ("falcon wing" cut-outs) with adjustable cheek riser, folded bipod,
10-round box magazine, hollow 5-25x56 scope (34 mm tube) on a cantilever mount: see-through Lens
(ocular + objective) and an illuminated crosshair Reticle inside the tube.

Design frame: bore axis on z=0, barrel toward +Y, up +Z, right +X (metres).
At the end everything is shifted so the right-hand grip point is the origin.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdb_lib as L
from bdb_lib import F, fillet, rrect, extrude, lathe, box, cyl, boolean, bevel, join, V
import bpy, bmesh, json, math, time
from math import radians, sin, cos, tan, pi
from mathutils import Vector, Matrix, Quaternion

WID = 'halcon_sr'
ARGS = L.script_args()
QUICK = '--quick' in ARGS
PREVIEW = '--preview' in ARGS
NOARMS = '--noarms' in ARGS
NORENDER = '--norender' in ARGS
NOBOLTHAND = '--nobolthand' in ARGS
BOLTTEST = '--bolttest' in ARGS

# ------------------------------------------------------------------ key dimensions
RC_R = 0.0175
RC_Y0, RC_Y1 = -0.1100, 0.0950
RAIL_Z = 0.0150
RAIL_TOP = RAIL_Z + 0.0094
SCOPE_Z = 0.0600
CH_HW = 0.0215
CH_Y0, CH_Y1 = -0.1300, 0.1120
CH_ZB = -0.0500
MAG_Y = 0.0500
MW_BOT = -0.0700
HG_Y0, HG_Y1 = 0.1120, 0.4400
BAR_Y1 = 0.7000
BRK_Y1 = 0.7760
BUTT_Y = -0.3720
EYE_Y = -0.1420                       # ocular rear face
RET_Y = -0.0300                       # reticle plane (inside the tube)
GRIP_ANG = radians(12.0)
GRIP_TOP = Vector((0, -0.0940, -0.0480))
GRIP_LEN = 0.0950
W_AX = Vector((0, -sin(GRIP_ANG), -cos(GRIP_ANG)))
U_AX = Vector((0, cos(GRIP_ANG), -sin(GRIP_ANG)))
X_AX = Vector((1, 0, 0))
TRIG_Y = -0.0400                      # trigger face

L.FINISH.update({
    'cerakote_fde': L.surf(base=L.hexcol('#7d6a52'), base_var=0.07, mottle=0.07, rough=0.52, rough_var=0.08,
                           metal=0.0, wear=0.55, wear_col=L.hexcol('#8f9295'), wear_metal=0.9, wear_rough=0.3,
                           wear_depth=0.00002, scratch=0.5, grime=0.65, dust=0.45, smudge=0.35),
    'blued_bolt': L.surf(base=L.hexcol('#8c8f92'), base_var=0.05, mottle=0.04, rough=0.26, rough_var=0.08,
                         metal=1.0, wear=0.35, wear_col=L.hexcol('#b9bcbf'), wear_metal=1.0, wear_rough=0.18,
                         scratch=0.6, grime=0.5, dust=0.2, smudge=0.4, brushed=1),
})


def gpt(t, u=0.0, x=0.0):
    return GRIP_TOP + W_AX * (t * GRIP_LEN) + U_AX * u + X_AX * x


def hexa(name, sections, mat=None):
    """Closed loft through 4-point sections (prism-like cutters / parts)."""
    return L.loft(name, [[Vector(p) for p in s] for s in sections], mat=mat)


# ------------------------------------------------------------------ action
def receiver():
    S = F('steel_nitride')
    prof = [(RC_Y0, 0), (RC_Y0, RC_R - 0.0015), (RC_Y0 + 0.0015, RC_R), (RC_Y1 - 0.0080, RC_R),
            (RC_Y1 - 0.0080, RC_R + 0.0020), (RC_Y1, RC_R + 0.0020), (RC_Y1, 0)]
    r = lathe('receiver', prof, segs=40, axis='Y', mat=S)
    cuts = [extrude('port', fillet([(-0.0050, -0.0030), (0.0650, -0.0030), (0.0650, 0.0135), (-0.0050, 0.0135)],
                                   0.003, 3), 0.0040, 0.03, 'X'),
            extrude('h_notch', fillet([(-0.1000, -0.0040), (-0.0860, -0.0040), (-0.0860, 0.0060),
                                       (-0.1000, 0.0060)], 0.002, 2), 0.0060, 0.03, 'X'),
            cyl('raceway', 0.0101, 0.30, (0, 0.0, 0.0), 'Y', segs=28)]
    boolean(r, cuts, solver='MANIFOLD')
    bevel(r, 0.0005, 2)
    rail = L.pic_rail('rc_rail', -0.1050, 0.0900, RAIL_Z, S, first=-0.1000)
    bevel(rail, 0.0004, 1)
    boolean(r, rail, op='UNION', solver='MANIFOLD')
    parts = [r]
    # tang safety (right, behind the bolt handle) + bolt release (left)
    saf = extrude('safety', fillet([(-0.1240, 0.0040), (-0.1120, 0.0060), (-0.1100, 0.0120), (-0.1250, 0.0110)],
                                   [0.001, 0.001, 0.0015, 0.002], 2), RC_R - 0.0040, RC_R + 0.0020, 'X',
                  mat=F('steel_park'))
    bevel(saf, 0.0004, 1)
    rel = extrude('bolt_rel', rrect(0.0100, 0.0050, 0.0020, 3, -0.0980, 0.0030), -RC_R - 0.0020, -RC_R + 0.0030,
                  'X', mat=F('steel_park'))
    bevel(rel, 0.0004, 2)
    parts += [saf, rel]
    return parts


def bolt():
    B = F('blued_bolt')
    body = lathe('Bolt', [(-0.1120, 0), (-0.1120, 0.0098), (0.0780, 0.0098), (0.0800, 0.0090), (0.0800, 0)],
                 segs=48, axis='Y', mat=B)
    fl = [hexa('flute', [[(-0.0035, y, 0.0088), (0.0035, y, 0.0088), (0.0035, y, 0.02), (-0.0035, y, 0.02)]
                         for y in (-0.0600, 0.0500)])]
    for k in (1, 2):
        c = L.duplicate(fl[0], 'flute')
        L.transform(c, rot=(0, k * 120.0, 0))
        fl.append(c)
    boolean(body, fl, solver='MANIFOLD')
    bevel(body, 0.0003, 1)
    shroud = lathe('shroud', [(-0.1420, 0), (-0.1420, 0.0060), (-0.1390, 0.0120), (-0.1250, 0.0145),
                              (-0.1120, 0.0140), (-0.1100, 0.0120), (-0.1100, 0)], segs=32, axis='Y',
                   mat=F('steel_nitride'))
    bevel(shroud, 0.0004, 1)
    cock = cyl('cock_ind', 0.0024, 0.0060, (0, -0.1440, 0.0), 'Y', segs=14, mat=F('paint_red'))
    # handle: stem out to the right and down, tapered tactical knob
    d = Vector((cos(radians(-28)), -0.10, sin(radians(-28)))).normalized()
    p0 = Vector((0.0060, -0.0930, 0.0010))
    p1 = p0 + d * 0.040
    stem = L.sweep('stem', [p0, p0 + d * 0.02, p1], 0.0042, segs=28, mat=B, radii=[0.0050, 0.0042, 0.0040])
    knob = lathe('knob', [(0.0, 0), (0.0, 0.0050), (0.0040, 0.0085), (0.0160, 0.0100), (0.0200, 0.0095),
                          (0.0220, 0.0070), (0.0228, 0)], segs=40, axis='X', mat=F('poly_black', stip=1))
    grooves = [lathe('kg', [(0.0060 + 0.0030 * k, 0.0120), (0.0060 + 0.0030 * k, 0.0089 + 0.0001 * k),
                            (0.0072 + 0.0030 * k, 0.0089 + 0.0001 * k), (0.0072 + 0.0030 * k, 0.0120)],
                     segs=40, axis='X', closed=True) for k in range(3)]
    boolean(knob, grooves, solver='MANIFOLD')
    bevel(knob, 0.0004, 1, angle=40)
    ang = math.degrees(math.atan2(-d.z, d.x))
    L.transform(knob, rot=(0, ang, 0))
    yaw = math.degrees(math.atan2(d.y, math.hypot(d.x, d.z)))
    L.transform(knob, rot=(0, 0, yaw))
    L.transform(knob, loc=tuple(p1 - d * 0.002))
    return join([body, shroud, cock, stem, knob], 'Bolt')


# ------------------------------------------------------------------ chassis centre, trigger, grip, magazine
def chassis():
    C = F('cerakote_fde')
    side = fillet([(CH_Y0, 0.0000), (CH_Y1, 0.0000), (CH_Y1, CH_ZB + 0.0040), (CH_Y1 - 0.0040, CH_ZB),
                   (0.1040, CH_ZB), (0.1040, MW_BOT), (-0.0040, MW_BOT), (-0.0040, CH_ZB), (CH_Y0, CH_ZB)],
                  [0.0015, 0.0010, 0.0020, 0.0020, 0.0010, 0.0030, 0.0030, 0.0010, 0.0030], 3)
    ch = extrude('chassis', side, -CH_HW, CH_HW, 'X', mat=C)
    front = fillet([(-CH_HW, MW_BOT - 0.01), (CH_HW, MW_BOT - 0.01), (CH_HW, -0.0010), (CH_HW - 0.0020, 0.0005),
                    (-CH_HW + 0.0020, 0.0005), (-CH_HW, -0.0010)], [0.0, 0.0, 0.0015, 0.0006, 0.0006, 0.0015], 2)
    boolean(ch, extrude('ch_f', front, -0.4, 0.4, 'Y'), op='INTERSECT', solver='MANIFOLD')
    cuts = [cyl('ch_action', RC_R + 0.0002, 0.40, (0, 0.0, 0.0), 'Y', segs=40),
            extrude('mw_hole', rrect(0.0270, 0.0985, 0.0030, 3, 0.0, MAG_Y), MW_BOT - 0.02, -0.0300, 'Z'),
            L.loft('mw_entry', [[Vector((x, y, MW_BOT - 0.002)) for (x, y) in rrect(0.0330, 0.1040, 0.005, 3, 0,
                                                                                         MAG_Y)],
                                [Vector((x, y, MW_BOT + 0.007)) for (x, y) in rrect(0.0270, 0.0985, 0.003, 3, 0,
                                                                                         MAG_Y)]]),
            box('trig_slot', (0.0080, 0.0300, 0.02), (0, TRIG_Y - 0.0040, CH_ZB))]
    for sx in (-1, 1):       # lightening pockets on the magwell + receiver sides
        x0, x1 = sorted((sx * (CH_HW - 0.0012), sx * 0.05))
        cuts.append(extrude('pock', fillet([(0.0080, -0.0560), (0.0960, -0.0560), (0.0960, -0.0640),
                                            (0.0080, -0.0640)], 0.0035, 3), x0, x1, 'X'))
        cuts.append(extrude('pock2', fillet([(-0.1200, -0.0100), (-0.0480, -0.0100), (-0.0480, -0.0380),
                                             (-0.1200, -0.0380)], 0.0040, 3), x0, x1, 'X'))
    boolean(ch, cuts, solver='MANIFOLD')
    bevel(ch, 0.0007, 2)
    parts = [ch]
    # trigger guard
    g = extrude('tguard', fillet([(-0.0160, CH_ZB + 0.002), (-0.0160, -0.0680), (-0.0240, -0.0770),
                                  (-0.0680, -0.0770), (-0.0780, -0.0660), (-0.0800, CH_ZB + 0.002)],
                                 [0.0, 0.003, 0.007, 0.008, 0.006, 0.0], 4), -0.0075, 0.0075, 'X', mat=C)
    boolean(g, extrude('tgh', fillet([(-0.0210, -0.0440), (-0.0210, -0.0660), (-0.0270, -0.0720),
                                      (-0.0660, -0.0720), (-0.0740, -0.0630), (-0.0740, -0.0440)],
                                     [0.0, 0.003, 0.005, 0.006, 0.005, 0.0], 4), -0.02, 0.02, 'X'), solver='MANIFOLD')
    bevel(g, 0.0006, 2)
    parts.append(g)
    # mag release paddle (in front of the guard)
    pad = extrude('mag_rel', fillet([(-0.0110, CH_ZB + 0.001), (-0.0040, CH_ZB + 0.001), (-0.0060, -0.0640),
                                     (-0.0120, -0.0660)], [0.0, 0.0, 0.0015, 0.0015], 2), -0.0060, 0.0060, 'X',
                  mat=F('anod_black'))
    bevel(pad, 0.0004, 2)
    parts.append(pad)
    # action screws + QD sockets + hinge block
    for y in (-0.0900, 0.0700):
        parts.append(L.hex_screw('act_screw', (0, y, MW_BOT if y > 0 else CH_ZB), (0, 0, -1), r=0.0026, h=0.0008,
                                 mat=F('steel_nitride')))
    for sx in (-1, 1):
        parts.append(L.qd_socket('qd', (sx * CH_HW, 0.0980, -0.0300), (sx, 0, 0), r=0.0060, h=0.0030,
                                 mat=F('steel_park')))
    return parts


def trigger():
    prof = [(TRIG_Y, -0.0480), (TRIG_Y - 0.0004, -0.0690), (TRIG_Y - 0.0030, -0.0712), (TRIG_Y - 0.0068, -0.0708),
            (TRIG_Y - 0.0062, -0.0660), (TRIG_Y - 0.0080, -0.0480)]
    prof = fillet(prof, [0.0, 0.0015, 0.0015, 0.0012, 0.002, 0.0], 3)
    t = extrude('Trigger', prof, -0.0032, 0.0032, 'X', mat=F('steel_nitride'))
    bevel(t, 0.0004, 2)
    return t


def pistol_grip():
    rings, centers, frames = [], [], []
    ts = [-0.06, 0.0, 0.06, 0.14, 0.22, 0.30, 0.38, 0.46, 0.54, 0.62, 0.70, 0.78, 0.86, 0.92, 0.96, 0.99, 1.0]
    for t in ts:
        tt = max(0.0, t)
        a = 0.0215 + 0.0014 * sin(pi * min(1, tt))
        b = 0.0118 + 0.0024 * min(1.0, tt / 0.25)
        if t > 0.9:
            k = (t - 0.9) / 0.1
            a *= 1.0 + 0.06 * k - 0.16 * k ** 3
            b *= 1.0 + 0.07 * k - 0.20 * k ** 3
        ring = []
        for i in range(40):
            th = 2 * pi * i / 40
            c, s = cos(th), sin(th)
            n = 2.4
            u = a * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
            v = b * (abs(s) ** (2 / n)) * (1 if s >= 0 else -1)
            if u > 0:
                bump = sum(0.0015 * max(0.0, 1 - abs(tt - c0) / 0.07) for c0 in (0.28, 0.54, 0.78))
                u += bump * (u / a) ** 2
            else:
                u -= 0.0026 * max(0.0, 1 - abs(tt - 0.42) / 0.36) * (abs(u) / a) ** 3     # palm swell
            if v > 0 and tt < 0.25:      # thumb shelf on the left side? keep right side smooth
                pass
            ring.append((u, v))
        rings.append(ring)
        centers.append(gpt(t, -0.0010))
        frames.append((U_AX, X_AX))
    g = L.loft_along('grip', centers, frames, rings, mat=F('poly_black', stip=1))
    bot = gpt(1.0)
    boolean(g, L.loft_along('gcap', [bot - W_AX * 0.0015, bot + W_AX * 0.01], [(U_AX, X_AX)] * 2,
                            [L.superellipse(0.0165, 0.0095, 2.4, 32)] * 2), solver='MANIFOLD')
    bevel(g, 0.0008, 2, angle=35)
    return [g]


def magazine():
    S = F('steel_park')
    m = extrude('Mag', rrect(0.0256, 0.0950, 0.0030, 3, 0.0, MAG_Y), -0.1060, -0.0300, 'Z', mat=S)
    bevel(m, 0.0006, 2)
    parts = [m]
    for sx in (-1, 1):
        for z in (-0.0840, -0.0960):
            rb = box('mrib', (0.0012, 0.0800, 0.0028), (sx * 0.0130, MAG_Y, z), mat=S)
            bevel(rb, 0.0004, 1)
            parts.append(rb)
    bp = extrude('mag_base', rrect(0.0300, 0.1010, 0.0050, 4, 0.0, MAG_Y), -0.1140, -0.1052, 'Z',
                 mat=F('poly_black'))
    bevel(bp, 0.0012, 2)
    parts.append(bp)
    return join(parts, 'Mag')


# ------------------------------------------------------------------ forend, barrel, brake, bipod
def forend():
    C = F('cerakote_fde')
    outer = fillet([(-0.0200, 0.0170), (-0.0140, 0.0240), (0.0140, 0.0240), (0.0200, 0.0170), (0.0240, -0.0040),
                    (0.0240, -0.0240), (0.0160, -0.0400), (-0.0160, -0.0400), (-0.0240, -0.0240),
                    (-0.0240, -0.0040)], 0.0030, 3)
    inner = L.offset_poly(outer, -0.0024)
    hg = extrude('forend', outer, HG_Y0, HG_Y1, 'Y', mat=C)
    boolean(hg, extrude('fe_in', inner, HG_Y0 - 0.01, HG_Y1 + 0.01, 'Y'), solver='MANIFOLD')
    cuts = []
    for y in (0.1700, 0.2300, 0.2900, 0.3500):
        for sx in (-1, 1):
            cuts.append(L.slot_cutter('ms', (sx * 0.0240, y, -0.0140), (sx, 0, 0), (0, 1, 0), 0.0320, 0.0070))
    for y in (0.1450, 0.2000, 0.2600, 0.3200, 0.3800, 0.4150):
        for sx in (-1, 1):
            n = Vector((sx * 0.0070, 0, 0.0210)).normalized()
            cuts.append(L.slot_cutter('mu', Vector((sx * 0.0180, y, 0.0200)), n, (0, 1, 0), 0.0200, 0.0055))
            n2 = Vector((sx * 0.0160, 0, -0.0080)).normalized()
            cuts.append(L.slot_cutter('ml', Vector((sx * 0.0200, y + 0.0280, -0.0320)), n2, (0, 1, 0), 0.0140,
                                      0.0050))
    boolean(hg, cuts, solver='MANIFOLD')
    bevel(hg, 0.0006, 2)
    parts = [hg]
    # ARCA dovetail along the bottom
    arca = extrude('arca', [(-0.0170, -0.0395), (0.0170, -0.0395), (0.0190, -0.0430), (0.0170, -0.0470),
                            (-0.0170, -0.0470), (-0.0190, -0.0430)], 0.1400, 0.4300, 'Y', mat=F('anod_black'))
    stops = [box('arca_n', (0.05, 0.0030, 0.0020), (0, 0.1500 + 0.0250 * k, -0.0470)) for k in range(11)]
    boolean(arca, stops, solver='MANIFOLD')
    bevel(arca, 0.0004, 1)
    parts.append(arca)
    # short top rail at the front (clip-on optics) + front cap ring
    rail = L.pic_rail('fe_rail', 0.3350, 0.4350, 0.0236, C, first=0.3390)
    bevel(rail, 0.0004, 1)
    parts.append(rail)
    for sx in (-1, 1):
        parts.append(L.hex_screw('fe_screw', (sx * 0.0240, 0.1220, -0.0140), (sx, 0, 0), r=0.0024, h=0.0008,
                                 mat=F('steel_nitride')))
    return parts


def barrel():
    S = F('steel_nitride')
    prof = [(0.0900, 0), (0.0900, 0.0150), (0.1600, 0.0150), (0.2000, 0.0128), (0.4600, 0.0112), (BAR_Y1, 0.0098),
            (BAR_Y1, 0)]
    b = lathe('barrel', prof, segs=40, axis='Y', mat=S)

    def r_at(y):
        return 0.0112 + (0.0098 - 0.0112) * (y - 0.46) / (BAR_Y1 - 0.46)
    cuts = []
    for k in range(6):
        a = radians(30 + 60 * k)
        n = Vector((cos(a), 0, sin(a)))
        t = Vector((-sin(a), 0, cos(a)))
        w = 0.0019
        secs = []
        for (y, dep) in ((0.4680, -0.0004), (0.4800, 0.0016), (0.6700, 0.0016), (0.6820, -0.0004)):
            ri = r_at(y) - dep
            c = Vector((0, y, 0))
            secs.append([c + n * ri - t * w, c + n * ri + t * w, c + n * 0.020 + t * w, c + n * 0.020 - t * w])
        cuts.append(hexa('flute', secs))
    boolean(b, cuts, solver='MANIFOLD')
    parts = [b]
    # brake: rounded-square body, three side ports each side, top vents, lock collar
    brk = extrude('brake', rrect(0.0280, 0.0260, 0.0070, 4, 0.0, 0.0), BAR_Y1 + 0.0060, BRK_Y1, 'Y', mat=S)
    cuts = [box('bport', (0.06, 0.0090, 0.0150), (0, BAR_Y1 + 0.0200 + 0.0170 * k, 0.0)) for k in range(3)]
    cuts += [cyl('bvent', 0.0018, 0.03, (sx * 0.0050, BAR_Y1 + 0.0140, 0.0100), 'Z', segs=12) for sx in (-1, 1)]
    cuts.append(cyl('bbore', 0.0058, 0.2, (0, BRK_Y1, 0), 'Y', segs=24))
    boolean(brk, cuts, solver='MANIFOLD')
    bevel(brk, 0.0006, 2)
    collar = lathe('collar', [(BAR_Y1 - 0.0020, 0.0098), (BAR_Y1 - 0.0020, 0.0135), (BAR_Y1 + 0.0065, 0.0135),
                              (BAR_Y1 + 0.0065, 0.0098)], segs=32, axis='Y', mat=S, closed=True)
    parts += [brk, collar]
    return parts


def bipod():
    A = F('anod_black')
    parts = []
    clamp = extrude('bp_clamp', fillet([(0.3950, -0.0470), (0.4300, -0.0470), (0.4300, -0.0580), (0.3950, -0.0580)],
                                       0.0020, 2), -0.0180, 0.0180, 'X', mat=A)
    bevel(clamp, 0.0005, 2)
    knob = L.knurl_cyl('bp_knob', 0.0065, 0.0080, (-0.0220, 0.4125, -0.0525), 'X', segs=24, mat=A, depth=0.0005)
    yoke = extrude('bp_yoke', fillet([(0.4020, -0.0580), (0.4250, -0.0580), (0.4230, -0.0680), (0.4040, -0.0680)],
                                     0.0020, 2), -0.0210, 0.0210, 'X', mat=A)
    bevel(yoke, 0.0005, 2)
    parts += [clamp, knob, yoke]
    for sx in (-1, 1):
        pin = cyl('bp_pin', 0.0030, 0.0060, (sx * 0.0230, 0.4130, -0.0640), 'X', segs=14, mat=F('steel_park'))
        up = L.sweep('bp_leg', [Vector((sx * 0.0160, 0.4130, -0.0640)), Vector((sx * 0.0135, 0.5650, -0.0620))],
                     0.0060, segs=16, mat=A)
        lo = L.sweep('bp_ext', [Vector((sx * 0.0135, 0.5600, -0.0620)), Vector((sx * 0.0125, 0.6180, -0.0618))],
                     0.0048, segs=14, mat=F('steel_park'))
        ring = L.torus('bp_ring', 0.0062, 0.0012, (sx * 0.0135, 0.5640, -0.0620), 'Y', seg_major=16, seg_minor=6,
                       mat=A)
        foot = lathe('bp_foot', [(0.6160, 0), (0.6160, 0.0068), (0.6250, 0.0075), (0.6320, 0.0060), (0.6345, 0)],
                     segs=16, axis='Y', mat=F('rubber'), center=(sx * 0.0125, 0, -0.0618))
        parts += [pin, up, lo, ring, foot]
    return parts


# ------------------------------------------------------------------ folding skeleton buttstock
def buttstock():
    C = F('cerakote_fde')
    parts = []
    hinge = extrude('hinge', fillet([(-0.1460, 0.0000), (CH_Y0 + 0.0010, 0.0000), (CH_Y0 + 0.0010, CH_ZB),
                                     (-0.1460, CH_ZB)], [0.002, 0.0, 0.0, 0.002], 2), -CH_HW, CH_HW, 'X',
                     mat=F('anod_black'))
    bevel(hinge, 0.0008, 2)
    parts.append(hinge)
    for z in (-0.0080, -0.0420):
        parts.append(cyl('hk', 0.0050, 0.0120, (-CH_HW - 0.0010, -0.1380, z), 'Z', segs=20, mat=F('steel_park')))
    side = fillet([(-0.1460, 0.0060), (-0.2000, 0.0060), (-0.3600, 0.0040), (BUTT_Y, 0.0100), (BUTT_Y, -0.1060),
                   (-0.3300, -0.1060), (-0.2300, -0.0810), (-0.1600, -0.0580), (-0.1460, -0.0500)],
                  [0.002, 0.04, 0.006, 0.004, 0.004, 0.006, 0.05, 0.010, 0.002], 4)
    st = extrude('stock', side, -0.0160, 0.0160, 'X', mat=C)
    front = fillet([(-0.0160, -0.2), (0.0160, -0.2), (0.0160, 0.1), (-0.0160, 0.1)], 0.0, 1)
    cutA = fillet([(-0.1720, -0.0110), (-0.2580, -0.0110), (-0.2200, -0.0680), (-0.1720, -0.0520)],
                  [0.006, 0.006, 0.006, 0.006], 4)
    cutB = fillet([(-0.2760, -0.0110), (-0.3380, -0.0100), (-0.3380, -0.0900), (-0.2400, -0.0720)],
                  [0.006, 0.008, 0.008, 0.006], 4)
    boolean(st, [extrude('cA', cutA, -0.05, 0.05, 'X'), extrude('cB', cutB, -0.05, 0.05, 'X')], solver='MANIFOLD')
    bevel(st, 0.0028, 3, angle=40)
    parts.append(st)
    # adjustable cheek riser on two posts + knobs (left)
    riser = extrude('riser', fillet([(-0.2000, 0.0100), (-0.3420, 0.0100), (-0.3420, 0.0215), (-0.3300, 0.0240),
                                     (-0.2150, 0.0240), (-0.2000, 0.0190)], [0.003, 0.003, 0.004, 0.012, 0.010, 0.004],
                                    4), -0.0165, 0.0165, 'X', mat=F('poly_black'))
    rf = fillet([(-0.0165, 0.0080), (0.0165, 0.0080), (0.0165, 0.0170), (0.0090, 0.0250), (-0.0090, 0.0250),
                 (-0.0165, 0.0170)], [0.001, 0.001, 0.006, 0.004, 0.004, 0.006], 3)
    boolean(riser, extrude('rf', rf, -0.5, 0.0, 'Y'), op='INTERSECT', solver='MANIFOLD')
    bevel(riser, 0.0008, 2)
    parts.append(riser)
    for y in (-0.2300, -0.3150):
        parts.append(cyl('post', 0.0042, 0.0070, (0, y, 0.0075), 'Z', segs=16, mat=F('steel_park')))
        parts.append(L.knurl_cyl('rknob', 0.0068, 0.0070, (-0.0200, y, 0.0000), 'X', segs=24, mat=F('anod_black'),
                                 depth=0.0005))
    # butt: aluminium adapter plate with adjustment slot + rubber pad
    plate = extrude('bplate', rrect(0.0340, 0.1200, 0.0060, 4, 0.0, -0.0480), BUTT_Y - 0.0060, BUTT_Y + 0.0010, 'Y',
                    mat=F('anod_black'))
    boolean(plate, extrude('bslot', rrect(0.0060, 0.0500, 0.0029, 3, 0.0, -0.0480), BUTT_Y - 0.0040, BUTT_Y + 0.01,
                           'Y'), solver='MANIFOLD')
    bevel(plate, 0.0006, 2)
    pad = extrude('bpad', rrect(0.0360, 0.1260, 0.0100, 4, 0.0, -0.0480), BUTT_Y - 0.0200, BUTT_Y - 0.0058, 'Y',
                  mat=F('rubber'))
    ribs = [box('prib', (0.06, 0.0022, 0.0016), (0, BUTT_Y - 0.0200, -0.1000 + k * 0.0065)) for k in range(17)]
    boolean(pad, ribs, solver='MANIFOLD')
    bevel(pad, 0.0012, 2)
    parts += [plate, pad]
    parts.append(L.qd_socket('qd_butt', (0, -0.3500, -0.1060), (0, 0, -1), r=0.0060, h=0.0030, mat=F('steel_park')))
    return parts


# ------------------------------------------------------------------ 5-25x56 scope + cantilever mount
def scope():
    O = F('optic_black')
    outer = [(EYE_Y, 0.0186), (EYE_Y, 0.0205), (EYE_Y + 0.0030, 0.0215), (-0.1020, 0.0215), (-0.0980, 0.0206),
             (-0.0840, 0.0206), (-0.0800, 0.0193), (-0.0620, 0.0193), (-0.0560, 0.0172), (-0.0500, 0.0170),
             (0.1950, 0.0170), (0.2400, 0.0290), (0.2460, 0.0300), (0.3000, 0.0300), (0.3030, 0.0290),
             (0.3030, 0.0272)]
    inner = [(0.2980, 0.0266), (0.2460, 0.0266), (0.2350, 0.0240), (0.2000, 0.0150), (-0.0500, 0.0150),
             (-0.0600, 0.0166), (EYE_Y + 0.0060, 0.0180)]
    tube = lathe('scope', outer + inner, segs=80, axis='Y', mat=O, center=(0, 0, SCOPE_Z), closed=True)
    grooves = [lathe('sg', [(y, 0.0230), (y, 0.0201), (y + 0.0012, 0.0201), (y + 0.0012, 0.0230)], segs=80, axis='Y',
                     center=(0, 0, SCOPE_Z), closed=True) for y in (-0.0960, -0.0930, -0.0900, -0.0870)]
    grooves += [lathe('sg2', [(y, 0.0320), (y, 0.0292), (y + 0.0015, 0.0292), (y + 0.0015, 0.0320)], segs=80,
                      axis='Y', center=(0, 0, SCOPE_Z), closed=True) for y in (0.2620, 0.2660, 0.2700)]
    boolean(tube, grooves, solver='MANIFOLD')
    parts = [tube]
    lever = box('throw', (0.0040, 0.0080, 0.0140), (0.0110, -0.0710, SCOPE_Z + 0.0210), mat=O)
    L.transform(lever, rot=(0, 40, 0), pivot=(0, -0.0710, SCOPE_Z))
    bevel(lever, 0.0010, 2)
    parts.append(lever)
    # turret saddle + turrets
    sad = extrude('saddle', rrect(0.0400, 0.0400, 0.0110, 4, 0.0, SCOPE_Z), 0.0150, 0.0850, 'Y', mat=O)
    boolean(sad, cyl('sad_in', 0.0150, 0.2, (0, 0.05, SCOPE_Z), 'Y', segs=40), solver='MANIFOLD')
    bevel(sad, 0.0010, 2)
    parts.append(sad)
    TZ = SCOPE_Z + 0.0200
    parts.append(cyl('el_base', 0.0105, 0.0080, (0, 0.0500, TZ + 0.0020), 'Z', segs=32, mat=O))
    el = L.knurl_cyl('el_cap', 0.0135, 0.0160, (0, 0.0500, TZ + 0.0140), 'Z', segs=56, mat=F('anod_black'),
                     depth=0.0005)
    top = lathe('el_top', [(TZ + 0.0220, 0), (TZ + 0.0220, 0.0126), (TZ + 0.0212, 0.0135), (TZ + 0.0205, 0.0135),
                           (TZ + 0.0205, 0)], segs=48, axis='Z', mat=F('anod_black'), center=(0, 0.0500, 0))
    parts += [el, top]
    parts.append(cyl('wd_base', 0.0100, 0.0070, (0.0225, 0.0500, SCOPE_Z), 'X', segs=32, mat=O))
    parts.append(L.knurl_cyl('wd_cap', 0.0120, 0.0120, (0.0320, 0.0500, SCOPE_Z), 'X', segs=48, mat=F('anod_black'),
                             depth=0.0005))
    parts.append(cyl('px_base', 0.0100, 0.0070, (-0.0225, 0.0500, SCOPE_Z), 'X', segs=32, mat=O))
    parts.append(L.knurl_cyl('px_cap', 0.0140, 0.0100, (-0.0305, 0.0500, SCOPE_Z), 'X', segs=48, mat=O,
                             depth=0.0005))
    parts.append(cyl('illum', 0.0046, 0.0040, (-0.0375, 0.0500, SCOPE_Z), 'X', segs=20, mat=F('anod_orange')
                     if 'anod_orange' in L.FINISH else F('paint_red')))
    # cantilever one-piece mount: rail clamp base + two rings
    base = extrude('mount', fillet([(-0.0500, RAIL_TOP - 0.0040), (0.1220, RAIL_TOP - 0.0040), (0.1220, 0.0300),
                                    (-0.0500, 0.0300)], [0.002, 0.002, 0.002, 0.002], 2), -0.0120, 0.0120, 'X', mat=O)
    boolean(base, L.pic_rail('m_railcut', -0.20, 0.20, RAIL_Z, O, pitch=10, slot_w=0.0001, width_scale=1.03),
            solver='MANIFOLD')
    boolean(base, [L.slot_cutter('mwin', (sx * 0.0120, 0.0350, 0.0270), (sx, 0, 0), (0, 1, 0), 0.0700, 0.0050,
                                 depth=0.004) for sx in (-1, 1)], solver='MANIFOLD')
    bevel(base, 0.0006, 2)
    parts.append(base)
    for y in (-0.0350, 0.1100):
        ring = lathe('ring', [(y - 0.0085, 0.0171), (y - 0.0085, 0.0225), (y + 0.0085, 0.0225), (y + 0.0085, 0.0171)],
                     segs=64, axis='Y', mat=O, center=(0, 0, SCOPE_Z), closed=True)
        split = box('rsplit', (0.06, 0.03, 0.0008), (0, y, SCOPE_Z + 0.0040))
        boolean(ring, split, solver='MANIFOLD')
        stem = extrude('rstem', fillet([(y - 0.0085, 0.0280), (y + 0.0085, 0.0280), (y + 0.0085, SCOPE_Z - 0.0150),
                                        (y - 0.0085, SCOPE_Z - 0.0150)], 0.0010, 1), -0.0110, 0.0110, 'X', mat=O)
        boolean(stem, cyl('rs_in', 0.0172, 0.04, (0, y, SCOPE_Z), 'Y', segs=40), solver='MANIFOLD')
        bevel(ring, 0.0005, 1)
        bevel(stem, 0.0006, 2)
        parts += [ring, stem]
        for sx in (-1, 1):
            parts.append(L.hex_screw('rscrew', (sx * 0.0225, y, SCOPE_Z + 0.0065), (sx, 0, 0), r=0.0021, h=0.0007,
                                     mat=F('steel_nitride')))
    for y in (-0.0100, 0.0600):
        parts.append(cyl('mnut', 0.0042, 0.0040, (0.0140, y, RAIL_TOP + 0.0010), 'X', segs=6, mat=F('steel_nitride')))
    opt = join(parts, 'Optic')
    l1 = cyl('lens_o', 0.0267, 0.0010, (0, 0.2965, SCOPE_Z), 'Y', segs=48)
    l2 = cyl('lens_e', 0.0181, 0.0010, (0, EYE_Y + 0.0045, SCOPE_Z), 'Y', segs=40)
    lens = join([l1, l2], 'Lens')
    return opt, lens, reticle()


def reticle():
    """Illuminated mil-dot crosshair in the XZ plane at RET_Y, facing the eye (-Y)."""
    bm = bmesh.new()
    cz = SCOPE_Z

    def quad(x0, x1, z0, z1):
        vs = [bm.verts.new((x0, RET_Y, cz + z0)), bm.verts.new((x1, RET_Y, cz + z0)),
              bm.verts.new((x1, RET_Y, cz + z1)), bm.verts.new((x0, RET_Y, cz + z1))]
        bm.faces.new(vs)

    def disc(x, z, r, n=12):
        c = bm.verts.new((x, RET_Y, cz + z))
        vs = [bm.verts.new((x + r * cos(2 * pi * i / n), RET_Y, cz + z + r * sin(2 * pi * i / n))) for i in range(n)]
        for i in range(n):
            bm.faces.new((c, vs[i], vs[(i + 1) % n]))
    R0, R1, Rm = 0.0006, 0.0146, 0.0085
    th, tk = 0.00016, 0.00070
    for sgn in (-1, 1):
        quad(*sorted((sgn * R0, sgn * Rm)), -th, th)            # thin horizontal
        quad(*sorted((sgn * Rm, sgn * R1)), -tk, tk)            # heavy posts
        quad(-th, th, *sorted((sgn * R0, sgn * Rm)))
        quad(-tk, tk, *sorted((sgn * Rm, sgn * R1)))
        for k in range(1, 5):
            disc(sgn * 0.0018 * k, 0.0, 0.00034)
            disc(0.0, sgn * 0.0018 * k, 0.00034)
    disc(0.0, 0.0, 0.00030, 16)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    return L.obj_from_bm('Reticle', bm)


def build():
    L.reset_scene()
    body = []
    body += receiver()
    body += chassis()
    body += pistol_grip()
    body += forend()
    body += barrel()
    body += bipod()
    body += buttstock()
    Body = join(body, 'Body')
    opt, lens, ret = scope()
    return dict(Body=Body, Bolt=bolt(), Trigger=trigger(), Mag=magazine(), Optic=opt, Lens=lens, Reticle=ret)


def grip_point():
    return gpt(0.40, -0.0020)


GP = grip_point()


def Q(x, y, z):
    return Vector((x, y, z)) - GP


# ------------------------------------------------------------------ markings
def falcon_logo_items(ox, oy, k, fill=(255, 255, 255, 255)):
    """Original 'halcon' mark: stylised falcon head with three swept wing feathers, 100x100 box."""
    def P(pts):
        return [[ox + x * k, oy + y * k] for (x, y) in pts]
    W = list(fill)
    head = [(56, 8), (74, 6), (90, 14), (98, 26), (90, 26), (84, 32), (76, 30), (70, 38), (58, 34), (52, 22)]
    eye = [(76, 14), (82, 15), (81, 19), (75, 18)]
    f1 = [(52, 30), (64, 40), (40, 74), (6, 92), (28, 62)]
    f2 = [(64, 44), (72, 54), (52, 84), (20, 98), (42, 70)]
    f3 = [(72, 58), (78, 68), (64, 90), (40, 100), (56, 80)]
    return [{'t': 'poly', 'pts': P(head), 'fill': W}, {'t': 'poly', 'pts': P(eye), 'fill': [0, 0, 0, 0]},
            {'t': 'poly', 'pts': P(f1), 'fill': W}, {'t': 'poly', 'pts': P(f2), 'fill': W},
            {'t': 'poly', 'pts': P(f3), 'fill': W}]


def decals(shift):
    D = os.path.join(L.BUILD, WID, 'decals')
    Wc = [255, 255, 255, 255]
    specs = [
        {'name': 'ch_left', 'w': 1536, 'h': 384, 'items': falcon_logo_items(20, 40, 3.0) + [
            {'t': 'text', 'text': 'HALCÓN-338', 'font': 'sans_bold', 'size': 155, 'xy': [925, 130], 'fill': Wc,
             'spacing': 14},
            {'t': 'text', 'text': 'BATTLE DE BARRIO  ·  PRECISION', 'font': 'sans_bold', 'size': 60,
             'xy': [925, 285], 'fill': Wc, 'spacing': 5}]},
        {'name': 'ch_right', 'w': 1536, 'h': 256, 'items': [
            {'t': 'text', 'text': '.338 LM  ·  BdB-338-00077', 'font': 'mono_bold', 'size': 96, 'xy': [768, 80],
             'fill': Wc},
            {'t': 'text', 'text': 'HECHO EN EL BARRIO', 'font': 'sans_bold', 'size': 70, 'xy': [768, 196],
             'fill': Wc, 'spacing': 8}]},
        {'name': 'saf', 'w': 256, 'h': 128, 'items': [
            {'t': 'text', 'text': 'S', 'font': 'sans_bold', 'size': 96, 'xy': [60, 64], 'fill': Wc},
            {'t': 'text', 'text': 'F', 'font': 'sans_bold', 'size': 96, 'xy': [196, 64], 'fill': [220, 60, 40, 255]}]},
        {'name': 'scope_r', 'w': 2048, 'h': 160, 'items': [
            {'t': 'text', 'text': 'HALCÓN OPTICS   5-25×56   FFP  MRAD', 'font': 'sans_bold', 'size': 104,
             'xy': [1024, 80], 'fill': Wc, 'spacing': 6}]},
        {'name': 'turret', 'w': 256, 'h': 256, 'items': [
            {'t': 'poly', 'pts': [[128, 34], [168, 104], [88, 104]], 'fill': Wc},
            {'t': 'text', 'text': 'UP', 'font': 'sans_bold', 'size': 70, 'xy': [128, 160], 'fill': Wc},
            {'t': 'text', 'text': '0.1', 'font': 'mono_bold', 'size': 46, 'xy': [128, 222], 'fill': Wc}]},
        {'name': 'riser', 'w': 1024, 'h': 256, 'items': falcon_logo_items(10, 20, 2.1) + [
            {'t': 'text', 'text': 'HALCÓN', 'font': 'sans_bold', 'size': 150, 'xy': [620, 128], 'fill': Wc,
             'spacing': 20}]},
        {'name': 'mag', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BdB  .338  ·  10', 'font': 'sans_bold', 'size': 110, 'xy': [512, 128],
             'fill': Wc, 'spacing': 6}]},
        {'name': 'brake', 'w': 512, 'h': 160, 'items': [
            {'t': 'text', 'text': 'BdB', 'font': 'sans_bold', 'size': 120, 'xy': [256, 80], 'fill': Wc,
             'spacing': 12}]},
    ]
    paths = L.render_decal_images(specs, D)
    s = shift

    def c(x, y, z):
        return (x - s.x, y - s.y, z - s.z)
    fill = (0.86, 0.84, 0.78)
    L.add_decal('ch_left', paths['ch_left'], c(-CH_HW, 0.0500, -0.0300), (-1, 0, 0), (0, 0, 1), 0.070, 0.0175,
                kind='engrave', fill=fill, fill_amt=0.8)
    L.add_decal('ch_right', paths['ch_right'], c(CH_HW, 0.0500, -0.0300), (1, 0, 0), (0, 0, 1), 0.060, 0.0100,
                kind='engrave', fill=fill, fill_amt=0.7)
    L.add_decal('saf', paths['saf'], c(CH_HW, -0.1180, -0.0050), (1, 0, 0), (0, 0, 1), 0.0100, 0.0050,
                kind='engrave', fill=(0.9, 0.9, 0.88))
    L.add_decal('scope_r', paths['scope_r'], c(0.0170, 0.1550, SCOPE_Z), (1, 0, 0), (0, 0, 1), 0.062, 0.0048,
                kind='paint', color=(0.85, 0.85, 0.82), depth=0.004)
    L.add_decal('turret', paths['turret'], c(0, 0.0500, SCOPE_Z + 0.0420), (0, 0, 1), (0, 1, 0), 0.0170, 0.0170,
                kind='engrave', fill=(0.92, 0.92, 0.90), depth=0.003)
    L.add_decal('riser', paths['riser'], c(-0.0165, -0.2700, 0.0165), (-1, 0, 0), (0, 0, 1), 0.040, 0.010,
                kind='paint', color=(0.62, 0.52, 0.38), depth=0.004)
    L.add_decal('mag', paths['mag'], c(-0.0128, MAG_Y, -0.0900), (-1, 0, 0), (0, 0, 1), 0.040, 0.010,
                kind='engrave', fill=(0.85, 0.85, 0.82), fill_amt=0.6)
    L.add_decal('brake', paths['brake'], c(0, 0.7600, 0.0130), (0, 0, 1), (0, 1, 0), 0.0120, 0.0040,
                kind='engrave', fill=(0.8, 0.8, 0.78), fill_amt=0.5, depth=0.003)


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
    trig = Q(0.0, TRIG_Y - 0.0002, -0.0600)
    return {
        'R': {
            'search': {'axis': tuple(W), 'front': tuple(U), 'center': (0.0, 0.0, 0.0),
                       'phi': [0, 10, 20, 30], 'psi': [-12, 0, 12],
                       's': [-0.024, -0.016, -0.008], 'u': [-0.030, -0.020, -0.010, 0.0],
                       'x': [0.024, 0.030, 0.036], 'wrist_free': 40.0,
                       'wrap': ('middle', 'ring', 'pinky'), 'index_target': tuple(trig),
                       'web': tuple(Q(*gpt(-0.04, -0.0265)))},
            'approach': False,
            'fingers': {'index': {'mode': 'reach', 'target': tuple(trig), 'pad_t': 0.55,
                                  'ranges': [(-15, 70), (0, 100), (0, 75)], 'abd': (-12, 12, 5)}},
            'spread': {'middle': 0.0, 'ring': 0.0, 'pinky': -2.0},
            'max_wrist': 60.0,
            'thumb': {'mode': 'reach', 'target': tuple(Q(0.0245, -0.0550, -0.0400)), 'pad_t': 0.6,
                      'roll': (-110, 30, 15)},
            'elbow': (0.15, -0.28, -0.12),
        },
        'L': {
            'search': {'axis': (0.0, 1.0, 0.0), 'front': (0.0, 0.0, -1.0), 'center': tuple(Q(0.0, 0.2900, -0.0080)),
                       'phi': [-110, -95, -80, -65, -50], 'psi': [-12, 0, 12],
                       's': [-0.012, 0.0, 0.012], 'u': [0.022, 0.032, 0.042], 'x': [0.020, 0.028, 0.036],
                       'wrist_free': 35.0, 'elbow_w': 4.0, 'wrap': ('index', 'middle', 'ring', 'pinky'),
                       'palm_target': tuple(Q(-0.0100, 0.2900, -0.0520))},
            'max_wrist': 60.0,
            'approach': False,
            'fingers': {},
            'thumb': {'mode': 'reach', 'target': tuple(Q(-0.0255, 0.3300, 0.0040)), 'pad_t': 0.6},
            'elbow': (-0.14, 0.17, -0.24),
        },
    }


# ------------------------------------------------------------------ Arm_R_Bolt (closed hand on the bolt knob)
BOLT_LIFT, BOLT_TRAVEL = 65.0, 0.095          # = WeaponDefs vm.parts boltLift / boltTravel: the variant's design state
BOLT_PHI = -30.0                              # fist roll about the knob axis (0 = back of the hand toward the shooter)
KNOB_D = Vector((cos(radians(-28)), -0.10, sin(radians(-28)))).normalized()   # knob axis at rest (see bolt())
# The game shows Arm_R_Bolt with Arm_R's transform from Viewmodel._poseArm: palm moved to knob + knobGrip, arm turned
# about the palm toward an elbow that follows the hand by `follow` and stays anchored by `anchor` to the hip-pose
# elbow while the gun is rolled by boltPose. The variant is baked pre-rotated by the inverse of that turn (at the
# design state), so the fist sits exactly on the knob in game. Values = src/weapons/WeaponDefs.js halcon_sr.vm when
# baked: hip.rot, parts.boltPose (rot at mid-hold: +0..1 deg drift over the hold), parts.Arm_R.
GAME_HIP_ROT = (2.0, -3.0, 3.5)
GAME_HIP_POS = (0.125, -0.24, -0.28)
GAME_BOLT_ROT = (-8.0, 2.5, 28.5)
GAME_BOLT_POS = (0.0, 0.035, -0.09)
GAME_FOLLOW, GAME_ANCHOR = 0.6, 0.4


def code_knob(bolt_ob):
    """The point WeaponModels.boltKnob() uses: centroid of the Bolt vertices within 12 mm of its +X extreme,
    in Bolt-local space (glTF and Blender share the X axis)."""
    vs = [v.co.copy() for v in bolt_ob.data.vertices]
    mx = max(v.x for v in vs)
    sel = [v for v in vs if v.x >= mx - 0.012]
    return sum(sel, Vector()) / len(sel)


def bolt_cycle_matrix(bolt_ob, lift=BOLT_LIFT, travel=BOLT_TRAVEL):
    """Bolt world matrix in the cycle state: handle lifted `lift` deg about the bore axis (glTF +Z = Blender -Y,
    so +lift in glTF is -lift about Blender +Y) and pulled back `travel` m."""
    O = bolt_ob.matrix_world.translation.copy()
    return Matrix.Translation(O + Vector((0.0, -travel, 0.0))) @ Matrix.Rotation(radians(-lift), 4, 'Y')


def bolt_hand(objs, arm_r):
    """Arm_R_Bolt: the right arm with the hand closed on the bolt knob, posed against a copy of the Bolt in the
    cycle state, forearm leaving the palm toward the same elbow as Arm_R (so the game's elbow rig fits both), then
    shifted so that its palm centre is the shared Arm_R origin (the grip point). Returns (mesh, info)."""
    import bdb_arms
    bolt = objs['Bolt']
    Mc = bolt_cycle_matrix(bolt)
    ghost = L.duplicate(bolt, 'BoltCycle')
    ghost.parent = None
    ghost.matrix_world = Mc
    kb = Mc @ code_knob(bolt)
    d_l = (Mc.to_3x3() @ KNOB_D).normalized()          # knob axis in the cycle state (right and up)
    # fist round the knob: knob axis = index->pinky (stem on the index side, ring/pinky close beyond the knob
    # end), fingers pointing up-left and wrapping round its front, back of the hand toward the shooter
    W = d_l
    U = Vector((-d_l.z, 0.0, d_l.x))
    U = (U - W * U.dot(W)).normalized()
    hand0 = arm_r.matrix_world.translation.copy()        # Arm_R palm at rest (= root origin)
    e_rel = bdb_arms.mesh_elbow(arm_r, hand0) - hand0     # the elbow the game's rig computes for Arm_R
    # virtual grip cylinder (knob radius) along the knob axis, from the stem end of the knob to 4 cm past its
    # end: gives all four fingers something to close on, so the fist forms round the real knob
    cap = cyl('KnobGrip', 0.0105, 0.070, center=(0, 0, 0), axis='Z', segs=24)
    cap.data.transform(Matrix.Translation(kb) @ Vector((0, 0, 1)).rotation_difference(d_l).to_matrix().to_4x4())
    Xr = W.cross(U).normalized()                         # back of the hand at phi = 0 (toward the shooter)
    # explicit fist: hand +X (index->pinky) along the knob axis, the fist's 'tunnel' (axis of a held 21 mm
    # cylinder, ~(0, 0.078, -0.030) in the hand rest frame, i.e. 21.5 mm distal / 31.8 mm palmar of the middle
    # MCP) through the knob point; BOLT_PHI turns the hand about the knob axis
    R = Matrix.Rotation(radians(BOLT_PHI), 3, W)
    fwd, back = R @ U, R @ Xr
    spec = {
        'knuckle': tuple(kb + fwd * 0.0215 + back * 0.0318), 'fwd': tuple(fwd), 'back': tuple(back),
        'approach': False,
        'fingers': {},
        'relax': (70, 85, 45),
        'thumb': {'mode': 'reach', 'target': tuple(kb - W * 0.016 + back * 0.009), 'pad_t': 0.6},
        'max_wrist': 60.0,
    }
    # where the game puts the palm and how it turns the arm there; the forearm is aimed at the game's elbow target
    palm_est = bdb_arms.knuckle_palm(spec, 1)
    q_game, te = bdb_arms.game_arm_rot(e_rel, palm_est - hand0, GAME_HIP_ROT, GAME_BOLT_ROT, GAME_BOLT_POS,
                                       GAME_FOLLOW, GAME_ANCHOR)
    spec['elbow'] = tuple(hand0 + te)
    # the fist is solved against the bolt + grip cylinder only (the comb of the cheek riser sits just up-left of
    # the pulled-back knob and would otherwise catch the fingers); clearance to Body/Optic is reported after
    mesh, palm = bdb_arms.pose_extra_arm([ghost, cap], spec, 'R', 'Arm_R_Bolt')
    vs = mesh.data.vertices
    for nm, ob in (('Body', objs['Body']), ('Optic', objs['Optic']), ('Bolt', ghost)):
        bvh = bdb_arms.weapon_bvh([ob])
        ins = [(bdb_arms.sdist(bvh, vs[i].co), i) for i in range(0, len(vs), 3)]
        deep = min(ins)
        L.log('  Arm_R_Bolt vs %s: sampled verts >1.5mm inside %d, >4mm inside %d, deepest %.1f mm at %s' % (
            nm, sum(1 for d, _ in ins if d < -0.0015), sum(1 for d, _ in ins if d < -0.004), -deep[0] * 1000,
            tuple(round(c, 3) for c in vs[deep[1]].co)))
    L.delete([ghost, cap])
    if (palm - palm_est).length > 1e-4:
        L.log('  WARNING Arm_R_Bolt palm %s differs from the frame estimate %s' % (tuple(palm), tuple(palm_est)))
    if (palm - palm_est).length > 1e-5:                 # re-evaluate the turn for the palm actually reached
        q_game, te = bdb_arms.game_arm_rot(e_rel, palm - hand0, GAME_HIP_ROT, GAME_BOLT_ROT, GAME_BOLT_POS,
                                           GAME_FOLLOW, GAME_ANCHOR)
    # palm centre -> shared origin (= Arm_R origin), then undo the game's turn so that game(turn) o bake = posed fist
    e_posed = bdb_arms.mesh_elbow(mesh, palm) - palm
    move = q_game.inverted().to_matrix().to_4x4() @ Matrix.Translation(-palm)
    mesh.data.transform(move)
    # the stored pose must include this move (the node ends up at Arm_R's origin), or 'arms_hi.py swap' undoes it
    bdb_arms.move_stored_pose('%s/Arm_R_Bolt' % WID, Matrix.Translation(hand0) @ move)
    g = palm - kb                                       # palm relative to the knob point (Blender axes)
    grip_gl = [round(g.x, 4), round(g.z, 4), round(-g.y, 4)]
    e_var = bdb_arms.mesh_elbow(mesh)
    from math import degrees
    L.log('  Arm_R_Bolt: knob(cycle) %s palm %s -> knobGrip (glTF) %s ; game arm turn %.1f deg ; elbow rel Arm_R %s '
          '/ variant (rest) %s, %.1f deg apart ; forearm vs game elbow target %.1f deg' % (
              tuple(round(c, 4) for c in kb), tuple(round(c, 4) for c in palm), grip_gl, degrees(q_game.angle),
              tuple(round(c, 3) for c in e_rel), tuple(round(c, 3) for c in e_var), degrees(e_rel.angle(e_var)),
              degrees(e_posed.angle(te - (palm - hand0)))))
    return mesh, {'knob_cycle': list(kb), 'palm_cycle': list(palm), 'grip_blender': list(g), 'knobGrip': grip_gl,
                  'elbow_arm_r': list(e_rel), 'elbow_variant': list(e_var), 'game_rot': list(q_game),
                  'game_rot_deg': degrees(q_game.angle)}


def bolt_test_renders(objs, arm_r, var, info):
    """Quick look at the variant at the knob in the cycle state (clay, no bake)."""
    out = os.path.join(L.BUILD, WID)
    os.makedirs(out, exist_ok=True)
    objs['Bolt'].matrix_world = bolt_cycle_matrix(objs['Bolt'])
    var.matrix_world = Matrix.Translation(Vector(info['palm_cycle'])) @ Quaternion(info['game_rot']).to_matrix().to_4x4()
    arm_r.hide_render = True
    kb = Vector(info['knob_cycle'])
    for nm, d, lens in (('bt_fp', (-0.10, -0.30, 0.12), 35), ('bt_r', (0.24, -0.02, 0.05), 50),
                        ('bt_rb', (0.14, -0.20, 0.10), 50), ('bt_top', (0.03, -0.05, 0.26), 50),
                        ('bt_front', (0.10, 0.22, 0.04), 50)):
        L.make_world('studio', rot_z=60)
        L.make_camera('Cam_' + nm, kb + Vector(d), kb, lens=lens)
        L.render_still(os.path.join(out, 'pose_%s.png' % nm), res=(960, 540), samples=24)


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
    L.set_origin(objs['Bolt'], P(0, -0.0930, 0.0))
    L.set_origin(objs['Trigger'], P(0, TRIG_Y - 0.0040, -0.0480))
    for k in ('Optic', 'Lens', 'Reticle'):
        L.set_origin(objs[k], P(0, 0.0360, RAIL_TOP))
    if BOLTTEST:
        import bdb_arms
        root = L.empty(WID)
        for k in ('Body', 'Optic', 'Lens', 'Reticle', 'Mag', 'Bolt', 'Trigger'):
            L.parent_keep(objs[k], root)
        pts = {'LeftHand': P(0, 0.2900, -0.0500)}
        bdb_arms.attach_arms(WID, objs, pts, pose=arm_pose())
        var, info = bolt_hand(objs, bpy.data.objects['Arm_R'])
        bolt_test_renders(objs, bpy.data.objects['Arm_R'], var, info)
        return
    decals(gp)
    bake_objs = [objs[k] for k in ('Body', 'Optic', 'Mag', 'Bolt', 'Trigger')]
    weights = {'Body': 1.0, 'Optic': 1.25, 'Mag': 0.8, 'Bolt': 1.2, 'Trigger': 1.0}
    eye = P(-0.050, -0.260, SCOPE_Z + 0.050)
    mat, paths = L.bake_weapon_textures(bake_objs, WID, res=4096, quick=QUICK,
                                        hide=[objs['Lens'], objs['Reticle']], weights=weights,
                                        extra_fns=extra_fns(), island_weight=L.fp_island_weight(eye))
    L.split_lens(objs['Lens'], L.make_lens_materials(WID, coat=(0.24, 0.22, 0.66), tint=(0.09, 0.12, 0.17),
                                                     clear=0.10, round_=True))
    L.assign_mat(objs['Reticle'], L.make_emissive_material('M_Reticle', strength=6.0))
    for d in list(L.DECALS):
        L.delete(d['empty'])
    root = L.empty(WID)
    for k in ('Body', 'Optic', 'Lens', 'Reticle', 'Mag', 'Bolt', 'Trigger'):
        L.parent_keep(objs[k], root)
    pts = {
        'Muzzle': P(0, BRK_Y1, 0.0),
        'ADS': P(0, EYE_Y - 0.0800, SCOPE_Z),
        'Eject': P(0.0175, 0.0300, 0.0050),
        'LeftHand': P(0, 0.2900, -0.0500),
    }
    for k, v in pts.items():
        e = L.empty(k, v, size=0.01)
        L.parent_keep(e, root)
    bolt_info = None
    if not NOARMS:
        import bdb_arms
        arms = bdb_arms.attach_arms(WID, objs, pts, pose=arm_pose())
        if not NOBOLTHAND:
            var, bolt_info = bolt_hand(objs, bpy.data.objects['Arm_R'])
            L.parent_keep(var, arms)
        L.parent_keep(arms, root)
    out = os.path.join(L.OUT_DIR, WID + '.glb')
    L.export_glb(root, out)
    meta = {
        'display_name': 'HALCÓN-338',
        'required_nodes': ['Muzzle', 'ADS', 'Eject', 'LeftHand', 'Body', 'Optic', 'Lens', 'Reticle', 'Mag', 'Bolt',
                           'Trigger'] + ([] if NOARMS else ['Arms', 'Arm_R', 'Arm_L']),
        'sight_objects': ['Reticle'],
        'textures': {'atlas': '4096 base/normal/ORM (webp)' if not QUICK else '1024 (quick)',
                     'lens': '512 RGBA (webp)', 'arms': 'shared: arms.glb'},
        'notes': ('Bolt-action. Bolt = bolt body + shroud + handle, pivot on the bore axis: cycle = rotate the handle '
                  'up ~65 deg about local Z (glTF bore axis), translate +Z 0.095 m, then reverse. Mag pivot at the '
                  'magwell mouth (drops -Y glTF). Trigger pivot at its top. Optic = 5-25x56 scope on a cantilever '
                  'mount; the tube is hollow: Lens = ocular + objective glass, Reticle = illuminated mil-dot '
                  'crosshair inside the tube 11 cm ahead of the ocular; ADS 8 cm behind the ocular. Bipod folded '
                  '(in Body).'),
        'render': {
            'detail': {'target': list(P(0, 0.000, -0.020)), 'offset': [-0.34, 0.10, 0.13], 'lens': 50},
            'detail_r': {'target': list(P(0, -0.070, 0.015)), 'offset': [0.28, 0.05, 0.11], 'lens': 50},
            'fp': {'offset': [0.125, -0.240, 0.280], 'rot': [2.0, -3.5, -3.0], 'fov': 56, 'env_rot': 200,
                   'env_strength': 1.0},
        },
    }
    if bolt_info:
        meta['required_nodes'].append('Arm_R_Bolt')
        meta['arm_variants'] = ['Arm_R_Bolt']
        meta['notes'] += (' Arm_R_Bolt = right-arm variant with the hand closed on the bolt knob (designed for the '
                          'handle lifted %d deg and pulled %.3f m), same origin as Arm_R (palm centre at the grip '
                          'point, identical rest transform): hide it at load and show it instead of Arm_R while the '
                          'hand is on the knob; with vm.parts.knobGrip = %s the palm lands where this fist closes on '
                          'the knob.' % (BOLT_LIFT, BOLT_TRAVEL, bolt_info['knobGrip']))
        meta['render']['bolt'] = {'variant': 'Arm_R_Bolt', 'lift': BOLT_LIFT, 'travel': BOLT_TRAVEL,
                                  'grip': bolt_info['grip_blender'], 'follow': GAME_FOLLOW, 'anchor': GAME_ANCHOR,
                                  'game': {'hip_pos': list(GAME_HIP_POS), 'hip_rot': list(GAME_HIP_ROT),
                                           'gun_rot': list(GAME_BOLT_ROT), 'gun_pos': list(GAME_BOLT_POS),
                                           'fov': 56}}
        meta['manifest_extra'] = {'armVariants': {'Arm_R_Bolt': {
            'replaces': 'Arm_R', 'use': 'bolt cycle (hand on the knob)', 'knobGrip': bolt_info['knobGrip'],
            'designLift': BOLT_LIFT, 'designTravel': BOLT_TRAVEL,
            'bakedFor': {'transform': 'same as Arm_R from _poseArm', 'follow': GAME_FOLLOW, 'anchor': GAME_ANCHOR,
                         'boltPoseRot': list(GAME_BOLT_ROT), 'boltPosePos': list(GAME_BOLT_POS),
                         'hipRot': list(GAME_HIP_ROT), 'armTurnDeg': round(bolt_info['game_rot_deg'], 1)}}}}
    with open(os.path.join(L.BUILD, WID, 'meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    L.log('build+bake+export %.1fs' % (time.time() - t0))
    if not NORENDER:
        views = 'side,34,fp,ads,detail,detail_r' if not NOARMS else 'side,34,ads,detail,detail_r'
        if bolt_info:
            views += ',bolt'
        L.run_verify(WID, render=True, quick=QUICK, views=views)
    else:
        L.run_verify(WID, render=False)


if __name__ == '__main__':
    main()
