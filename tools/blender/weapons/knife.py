"""
knife.py - COLMILLO combat knife (Battle de Barrio). Original design.

    blender -b --factory-startup -P knife.py -- [--preview] [--quick] [--norender] [--posetest]

Full-tang fixed blade: 168 mm spear-drop blade (4.8 mm carbon steel, black ceramic coating with a bright
satin edge bevel and sharpened swedge, fuller, jimped thumb ramp, sharpening choil), black steel guard with
a forward-swept lower quillon, coyote G10 scales with a diamond texture and four hex bolts, exposed tang
with a lanyard hole and a glass-breaker pommel.

Design frame (knife): handle axis = Y axis (z=0), blade toward +Y, spine +Z, right flat +X, guard front face
at y=0. The finished knife is turned into the first-person ready pose (KNIFE_YAW/PITCH, about the grip point)
and shifted so the right-hand grip point is the origin of the root node 'knife'. The 'Blade' node keeps
the knife's own axes (glTF: local -Z = blade direction, +Y = spine, +X = right flat).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdb_lib as L
from bdb_lib import F, fillet, extrude, lathe, box, cyl, boolean, bevel, join, V
import bpy, bmesh, json, math, time
from math import radians, sin, cos, tan, pi, sqrt
from mathutils import Vector, Matrix, Euler

WID = 'knife'
ARGS = L.script_args()
QUICK = '--quick' in ARGS
PREVIEW = '--preview' in ARGS
NORENDER = '--norender' in ARGS
POSETEST = '--posetest' in ARGS

# ------------------------------------------------------------------ key dimensions (knife frame)
BL = 0.1680                     # blade length (guard face -> tip)
Z_TIP = 0.0012
T_HALF = 0.0024                 # half stock thickness
GUARD_Y0 = -0.0045              # guard: y in [GUARD_Y0, 0]
SC_Y0, SC_Y1 = -0.0050, -0.1120  # G10 scales
TANG_END = -0.1262
GP_K = Vector((0.0, -0.0520, 0.0))     # right-hand grip point (handle axis under the palm)
# first-person ready pose (about GP_K): blade yawed left / pitched up; the edge faces the fingers' side (the
# forearm's continuation) and the spine faces the wrist, as in a hammer grip with the forearm rising from below
KNIFE_YAW, KNIFE_PITCH = 56.0, 20.0
KNIFE_EDGE_HINT = Vector((0.0, 0.80, 0.60))

L.FINISH.update({
    'blade_coat': L.surf(base=L.hexcol('#2b2c2e'), base_var=0.06, mottle=0.05, rough=0.50, rough_var=0.08,
                         metal=0.0, wear=0.55, wear_col=L.hexcol('#b1b3b5'), wear_metal=1.0, wear_rough=0.24,
                         scratch=0.6, grime=0.35, dust=0.15, smudge=0.45),
    'blade_edge': L.surf(base=L.hexcol('#a9abad'), base_var=0.05, mottle=0.05, rough=0.22, rough_var=0.10,
                         metal=1.0, wear=0.1, wear_col=L.hexcol('#c9cbcd'), wear_metal=1.0, wear_rough=0.18,
                         scratch=0.9, grime=0.12, dust=0.05, smudge=0.25),
    'g10_coyote': L.surf(base=L.hexcol('#86704f'), base_var=0.08, mottle=0.07, rough=0.66, rough_var=0.08,
                         metal=0.0, wear=0.4, wear_col=L.hexcol('#a8926f'), wear_metal=0.0, wear_rough=0.5,
                         edge_lighten=1.0, scratch=0.3, grime=0.6, grime_col=(0.05, 0.04, 0.03), dust=0.3,
                         smudge=0.35),
})


def knife_rot():
    yw, pt = radians(KNIFE_YAW), radians(KNIFE_PITCH)
    bd = Vector((-sin(yw) * cos(pt), cos(yw) * cos(pt), sin(pt)))
    e = KNIFE_EDGE_HINT - bd * KNIFE_EDGE_HINT.dot(bd)
    z = -e.normalized()
    x = bd.cross(z).normalized()
    return Matrix((x, bd, z)).transposed()


RK = knife_rot()
MK = RK.to_4x4() @ Matrix.Translation(-GP_K)       # knife frame -> root frame


def K(x, y, z):
    """knife-frame point -> root frame"""
    return MK @ Vector((x, y, z))


def KD(x, y, z):
    """knife-frame direction -> root frame"""
    return (RK @ Vector((x, y, z))).normalized()


def sm(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def interp(x, tab):
    """C1 cubic Hermite (Catmull-Rom style slopes, non-uniform knots) through a table of (x, y)."""
    xs = [a for a, _ in tab]
    ys = [b for _, b in tab]
    n = len(xs)
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = 0
    while i < n - 2 and x > xs[i + 1]:
        i += 1

    def slope(k):
        if k == 0:
            return (ys[1] - ys[0]) / (xs[1] - xs[0])
        if k == n - 1:
            return (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
        return (ys[k + 1] - ys[k - 1]) / (xs[k + 1] - xs[k - 1])
    h = xs[i + 1] - xs[i]
    t = (x - xs[i]) / h
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * slope(i) + (-2 * t3 + 3 * t2) * ys[i + 1] +
            (t3 - t2) * h * slope(i + 1))


def interp_lin(x, tab):
    if x <= tab[0][0]:
        return tab[0][1]
    for (x0, y0), (x1, y1) in zip(tab[:-1], tab[1:]):
        if x0 <= x <= x1:
            return lerp(y0, y1, (x - x0) / (x1 - x0))
    return tab[-1][1]


# ------------------------------------------------------------------ blade
JIMP = [0.0098 + i * 0.0019 for i in range(8)]       # thumb-ramp jimping notch centres


def spine_z(y):
    if y < 0.0340:
        z = interp(y, [(-0.002, 0.0128), (0.0040, 0.0128), (0.0110, 0.0149), (0.0175, 0.0157),
                       (0.0235, 0.0155), (0.0290, 0.0148), (0.0340, 0.0143)])
    elif y < 0.1050:
        z = lerp(0.0143, 0.0137, (y - 0.0340) / 0.0710)
    else:
        t = min(1.0, (y - 0.1050) / (BL - 0.1050))
        z = 0.0137 - (0.0137 - Z_TIP) * t ** 1.45
    for c in JIMP:
        d = abs(y - c)
        if d < 0.0005:
            z -= 0.00055 * min(1.0, (0.0005 - d) / 0.0002)
    return z


def edge_z(y):
    if y < 0.0030:
        return -0.0140
    if y < 0.0119:                       # sharpening choil (half-round notch)
        yc, r = 0.0075, 0.0045
        return -0.0140 + 0.75 * sqrt(max(0.0, r * r - (y - yc) ** 2))
    if y < 0.1000:
        return interp_lin(y, [(0.0119, -0.0166), (0.0500, -0.0172), (0.1000, -0.0170)])
    t = min(1.0, (y - 0.1000) / (BL - 0.1000))
    return -0.0170 + (Z_TIP + 0.0170) * t ** 1.9


def blade_ring(y):
    """Closed cross-section (x, z) of the blade at station y: right side spine->edge, then left side back."""
    zt, zb = spine_z(y), edge_z(y)
    H = zt - zb
    T = T_HALF - 0.0013 * sm(0.095, BL, y)
    T = min(T, 0.20 * H + 0.00004)
    sharp = y >= 0.0119
    sw = sm(0.112, 0.138, y)
    s_h = min(lerp(0.00045, 0.0042, sw), 0.42 * H)
    t_top = min(lerp(T - 0.00045, 0.00010, sw), 0.9 * T)
    if sharp:
        e_h = min(0.0011, 0.22 * H)
        e_t = min(0.00034, 0.5 * T)
        apex = min(0.00005, 0.4 * e_t)
        zg = zb + max(0.58 * H * sm(0.0118, 0.0215, y), 1.6 * e_h)
    else:
        e_h, e_t, apex = 0.00045, T - 0.0003, T - 0.0006
        zg = zb + 0.0009
    zs = zt - s_h
    zg = min(zg, zs - 0.10 * H)
    # fuller (both sides): 6 points between the top of the flat and the grind line
    k = sm(0.0215, 0.0270, y) * sm(0.0960, 0.0900, y)
    fd = sm(0.0260, 0.0340, y) * sm(0.0920, 0.0840, y)
    zf = zt - 0.0060
    wf = 0.0019 * (0.55 + 0.45 * fd)
    abs_z = [zf + wf + 0.0004, zf + 0.75 * wf, zf + 0.25 * wf, zf - 0.25 * wf, zf - 0.75 * wf, zf - wf - 0.0004]
    rel_z = [zg + f * (zs - zg) for f in (0.86, 0.74, 0.62, 0.50, 0.38, 0.26)]
    zz = [lerp(r, a, k) for r, a in zip(rel_z, abs_z)]
    d = 0.00072 * sqrt(fd)
    dx = [0.0, 0.6 * d, d, d, 0.6 * d, 0.0]
    right = [(t_top, zt), (T, zs)] + [(T - dx[i], zz[i]) for i in range(6)] + \
            [(T, zg), (e_t, zb + e_h), (apex, zb)]
    return right + [(-x, z) for (x, z) in reversed(right)], sharp, sw


def blade_stations():
    ys = [-0.0010, 0.0, 0.0015, 0.0030]
    ys += [0.0030 + i * 0.0008 for i in range(1, 11)] + [0.0118, 0.0121, 0.0132, 0.0146, 0.0162, 0.0180, 0.0200,
                                                          0.0215, 0.0235, 0.0255, 0.0270, 0.0290, 0.0310, 0.0330]
    for c in JIMP:
        ys += [c - 0.0005, c - 0.0003, c + 0.0003, c + 0.0005]
    y = 0.0340
    while y < 0.0950:
        ys.append(y)
        y += 0.0034
    ys += [0.0840, 0.0880, 0.0900, 0.0920, 0.0940, 0.0960]
    y = 0.0960
    while y < BL - 0.0105:
        ys.append(y)
        y += 0.0022
    y = BL - 0.0105
    while y < BL - 0.0008:
        ys.append(y)
        y += 0.0011
    ys += [BL - 0.0004]
    ys = sorted(ys)
    out = []
    for y in ys:
        if not out or y - out[-1] > 0.00015:
            out.append(y)
    return out


def blade():
    ys = blade_stations()
    rings, flags = [], []
    for y in ys:
        ring, sharp, sw = blade_ring(y)
        rings.append([Vector((x, y, z)) for (x, z) in ring])
        flags.append((sharp, sw))
    n = len(rings[0])
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    faces = []
    for s in range(len(vr) - 1):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((vr[s][i], vr[s][j], vr[s + 1][j], vr[s + 1][i]))
            bright = False
            if flags[s][0] and flags[s + 1][0] and i in (9, 10, 11):
                bright = True
            if min(flags[s][1], flags[s + 1][1]) > 0.35 and i in (0, 20, 21):
                bright = True
            f.material_index = 1 if bright else 0
    bm.faces.new(vr[0]).material_index = 0
    bm.faces.new(vr[-1]).material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = L.obj_from_bm('Blade', bm, F('blade_coat'))
    ob.data.materials.append(F('blade_edge'))
    L.smooth_sharp(ob, 28.0)
    # crisp grind / fuller / bevel lines along the blade
    me = ob.data
    lines = {1, 2, 7, 8, 9, 12, 13, 14, 19, 20}
    keys = set()
    for s in range(len(vr) - 1):
        for i in lines:
            a, b = s * n + i, (s + 1) * n + i
            keys.add((min(a, b), max(a, b)))
    for e in me.edges:
        v = tuple(sorted(e.vertices))
        if v in keys:
            e.use_edge_sharp = True
    return ob


# ------------------------------------------------------------------ handle profile
TOP = [(0.0000, 0.0124), (-0.0200, 0.0116), (-0.0420, 0.0119), (-0.0660, 0.0132), (-0.0900, 0.0127),
       (-0.1040, 0.0123), (-0.1120, 0.0129), (-0.1200, 0.0129)]
BOT = [(0.0000, -0.0150), (-0.0120, -0.0128), (-0.0250, -0.0148), (-0.0340, -0.0158), (-0.0500, -0.0143),
       (-0.0640, -0.0151), (-0.0780, -0.0147), (-0.0930, -0.0157), (-0.1060, -0.0180), (-0.1120, -0.0168),
       (-0.1200, -0.0168)]
WID_T = [(0.0000, 0.0106), (-0.0300, 0.0113), (-0.0650, 0.0126), (-0.0950, 0.0118), (-0.1120, 0.0114),
         (-0.1200, 0.0114)]


def rinterp(y, tab):
    """interp over a table given with decreasing y"""
    return interp(-y, [(-a, b) for (a, b) in tab])


def h_top(y):
    return rinterp(y, TOP)


def h_bot(y):
    return rinterp(y, BOT)


def h_w(y):
    return rinterp(y, WID_T)


def scales():
    n_ring = 44
    N_EXP = 2.6
    sections = []

    def ring(y, k=1.0):
        zt, zb, a = h_top(y), h_bot(y), h_w(y)
        zc = (zt + zb) / 2
        b = (zt - zb) / 2
        pts = []
        for i in range(n_ring):
            t = 2 * pi * i / n_ring
            c, s = cos(t), sin(t)
            u = a * k * (abs(c) ** (2 / N_EXP)) * (1 if c >= 0 else -1)
            v = b * k * (abs(s) ** (2 / N_EXP)) * (1 if s >= 0 else -1)
            pts.append(Vector((u, y, zc + v)))
        return pts
    sections.append(ring(SC_Y0, 0.90))
    sections.append(ring(SC_Y0 - 0.0005, 0.975))
    y = SC_Y0 - 0.0013
    while y > SC_Y1 + 0.0016:
        sections.append(ring(y))
        y -= 0.0022
    sections.append(ring(SC_Y1 + 0.0012, 0.985))
    sections.append(ring(SC_Y1 + 0.0005, 0.94))
    sections.append(ring(SC_Y1, 0.84))
    ob = L.loft('Scales', sections, mat=F('g10_coyote', grip=1))
    L.smooth_sharp(ob, 40.0)
    return ob


def tang():
    """Exposed tang: steel stripe along the top/bottom of the handle + pommel with lanyard hole and breaker."""
    top, bot = [], []
    y = -0.0040
    while y > SC_Y1 - 0.0001:
        top.append((y, h_top(y) + 0.00045))
        bot.append((y, h_bot(y) - 0.00045))
        y -= 0.0030
    pommel = [(-0.1150, 0.0124), (-0.1195, 0.0108), (-0.1235, 0.0072), (-0.1258, 0.0028), (-0.1262, -0.0020),
              (-0.1256, -0.0085), (-0.1262, -0.0135), (-0.1276, -0.0172), (-0.1240, -0.0190),
              (-0.1185, -0.0184), (-0.1150, -0.0174)]
    pts = top + pommel + list(reversed(bot))
    rr = [0.0] * len(top) + [0.0010, 0.0025, 0.0030, 0.0030, 0.0025, 0.0020, 0.0010, 0.0004, 0.0010, 0.0015,
                             0.0010] + [0.0] * len(bot)
    pts = fillet(pts, rr, segs=4)
    ob = extrude('Tang', [(p[0], p[1]) for p in pts], -0.0022, 0.0022, axis='X', mat=F('blade_coat'))
    hole = cyl('lanyard', 0.0027, 0.02, center=(0, -0.1190, -0.0002), axis='X', segs=24)
    boolean(ob, hole, solver='MANIFOLD')
    bevel(ob, 0.00035, segs=2, angle=35)
    return ob


def guard():
    pts = [(-0.0105, 0.0196), (0.0105, 0.0196), (0.0122, 0.0150), (0.0125, -0.0060), (0.0112, -0.0180),
           (0.0078, -0.0300), (0.0042, -0.0344), (-0.0042, -0.0344), (-0.0078, -0.0300), (-0.0112, -0.0180),
           (-0.0125, -0.0060), (-0.0122, 0.0150)]
    pts = fillet(pts, [0.0040, 0.0040, 0.0030, 0.0040, 0.0060, 0.0050, 0.0035, 0.0035, 0.0050, 0.0060, 0.0040,
                       0.0030], segs=5)
    ob = extrude('Guard', [(p[0], p[1]) for p in pts], GUARD_Y0, 0.0, axis='Y', mat=F('steel_park'))
    # sweep the lower quillon forward
    for v in ob.data.vertices:
        if v.co.z < -0.016:
            v.co.y += 0.0050 * sm(-0.016, -0.034, v.co.z)
    bevel(ob, 0.0006, segs=2, angle=35)
    return ob


def bolts():
    out = []
    for i, y in enumerate((-0.0300, -0.0860)):
        zc = (h_top(y) + h_bot(y)) / 2
        a = h_w(y)
        for sgn in (1, -1):
            out.append(L.hex_screw('bolt%d%s' % (i, 'r' if sgn > 0 else 'l'), (sgn * (a - 0.00035), y, zc),
                                   (sgn, 0, 0), r=0.0029, h=0.0009, mat=F('steel_nitride'), segs=20))
    return out


def build():
    L.reset_scene()
    parts = [guard(), scales(), tang()] + bolts()
    Body = join(parts, 'Body')
    return dict(Body=Body, Blade=blade())


# ------------------------------------------------------------------ markings
def fang_items(ox, oy, k, fill):
    def P(pts):
        return [[ox + x * k, oy + y * k] for (x, y) in pts]
    ring = {'t': 'ellipse', 'box': [ox + 4 * k, oy + 4 * k, ox + 96 * k, oy + 96 * k], 'outline': fill,
            'width': max(2, int(7 * k))}
    # single curved canine hooking to the right (asymmetric so it never reads as a heart)
    fang = {'t': 'poly', 'pts': P([(29, 19), (30, 33), (33, 47), (38, 60), (45, 72), (53, 82), (61, 89), (60, 79),
                                   (58, 67), (58, 55), (60, 43), (63, 31), (67, 19)]), 'fill': fill}
    gum = {'t': 'rect', 'box': [ox + 24 * k, oy + 13 * k, ox + 72 * k, oy + 20 * k], 'fill': fill}
    return [ring, fang, gum]


def decals():
    D = os.path.join(L.BUILD, WID, 'decals')
    Wc = [255, 255, 255, 255]
    specs = [
        {'name': 'blade_l', 'w': 1024, 'h': 128, 'items': fang_items(6, 6, 1.16, Wc) + [
            {'t': 'text', 'text': 'COLMILLO', 'font': 'sans_bold', 'size': 96, 'xy': [580, 66], 'fill': Wc,
             'spacing': 16}]},
        {'name': 'blade_r', 'w': 1024, 'h': 160, 'items': [
            {'t': 'text', 'text': 'BdB  ·  ACERO 1095', 'font': 'sans_bold', 'size': 66, 'xy': [512, 46],
             'fill': Wc, 'spacing': 6},
            {'t': 'text', 'text': 'CM-0712  ·  HECHO EN EL BARRIO', 'font': 'mono_bold', 'size': 44,
             'xy': [512, 120], 'fill': Wc}]},
        {'name': 'ric_l', 'w': 256, 'h': 256, 'items': fang_items(8, 8, 2.4, Wc)},
    ]
    paths = L.render_decal_images(specs, D)
    fill = (0.78, 0.78, 0.76)
    T = T_HALF
    L.add_decal('blade_l', paths['blade_l'], K(-T - 0.0001, 0.0590, 0.0034), KD(-1, 0, 0), KD(0, 0, 1),
                0.0360, 0.0045, kind='engrave', fill=fill, fill_amt=0.9, depth=0.0015)
    L.add_decal('blade_r', paths['blade_r'], K(T + 0.0001, 0.0570, 0.0034), KD(1, 0, 0), KD(0, 0, 1),
                0.0330, 0.0052, kind='engrave', fill=fill, fill_amt=0.85, depth=0.0015)
    L.add_decal('ric_l', paths['ric_l'], K(-T - 0.0001, 0.0058, 0.0016), KD(-1, 0, 0), KD(0, 0, 1),
                0.0068, 0.0068, kind='engrave', fill=fill, fill_amt=0.9, depth=0.0015)


def extra_fns():
    """Diamond texture milled into the flat sides of the G10 scales (finish flagged grip=1)."""
    def g10(nb, ch):
        P = ch['P']
        dot = lambda a, v: nb.vmath('DOT_PRODUCT', a, tuple(v))
        fract = lambda a: nb.math('FRACT', a)
        ax_x, ax_y, ax_z = RK @ Vector((1, 0, 0)), RK @ Vector((0, 1, 0)), RK @ Vector((0, 0, 1))
        yk = nb.add(dot(P, ax_y), GP_K.y)              # knife-frame coordinates of the shading point
        xk = nb.absf(dot(P, ax_x))
        m = nb.mul(nb.mul(nb.smooth(0.0080, 0.0098, xk), nb.smooth(-0.0090, -0.0130, yk)),
                   nb.smooth(-0.1040, -0.1000, yk))
        d1 = ax_y * 0.80 + ax_z * 0.60
        d2 = ax_y * 0.80 - ax_z * 0.60
        la = nb.absf(nb.sub(fract(nb.mul(dot(P, d1), 640.0)), 0.5))
        lb = nb.absf(nb.sub(fract(nb.mul(dot(P, d2), 640.0)), 0.5))
        pyr = nb.mul(nb.mul(la, lb), 4.0)
        ch['height'] = nb.add(ch['height'], nb.mul(nb.mul(nb.smooth(0.02, 0.30, pyr), m), 0.00012))
        groove = nb.mul(nb.sub(1.0, nb.smooth(0.03, 0.18, pyr)), m)
        ch['col'] = nb.mixc(nb.mul(groove, 0.55), ch['col'], (0.10, 0.08, 0.055))
        ch['rough'] = nb.add(ch['rough'], nb.mul(groove, 0.10))
    return {k: g10 for k, p in L.FIN_REG.items() if p.get('grip')}


# ------------------------------------------------------------------ first-person arm (origin = grip point)
def arm_pose():
    # hammer grip mapped like a pistol grip: guard end = top of the grip (index), edge side = front strap
    # (fingers), spine side = back strap (palm / web), back of the hand toward the right flat at phi = 0
    W = KD(0, -1, 0)                  # along the handle, guard -> pommel (index -> pinky)
    U = KD(0, 0, -1)                  # edge side
    c = K(0.0, -0.0350, 0.0)          # handle axis at the middle finger
    return {
        'R': {
            'search': {'axis': tuple(W), 'front': tuple(U), 'center': tuple(c),
                       'phi': [-30, -15, 0, 15, 30], 'psi': [-20, -10, 0, 10, 20],
                       's': [-0.006, 0.0, 0.006], 'u': [-0.012, -0.004, 0.004], 'x': [0.020, 0.026, 0.032],
                       'wrist_free': 40.0, 'wrap': ('index', 'middle', 'ring', 'pinky')},
            'approach': False,
            'fingers': {},
            'max_wrist': 60.0,
            # hammer grip: the thumb wraps over the index/middle fingers on the left flat
            'thumb': {'mode': 'reach', 'target': tuple(K(-0.0150, -0.0170, 0.0030)), 'pad_t': 0.6,
                      'roll': (-90, 60, 16)},
            'elbow': (0.14, -0.26, -0.16),
        },
        'L': None,
    }


FP = {'offset': [0.115, -0.110, 0.240], 'rot': [0.0, 0.0, 0.0], 'fov': 55, 'env_rot': 200, 'env_strength': 1.0}


def pose_renders(root, objs):
    out = os.path.join(L.BUILD, WID)
    os.makedirs(out, exist_ok=True)
    L.make_world('street', rot_z=FP['env_rot'], strength=1.0, show_env=True)
    off, rot = FP['offset'], FP['rot']
    root.location = (off[0], off[2], off[1])
    root.rotation_euler = Euler([radians(a) for a in rot], 'XYZ')
    cam = L.make_camera('CamFP', (0, 0, 0), (0, 1, 0), fov_v=FP['fov'])
    cam.rotation_euler = Euler((radians(90), 0, 0), 'XYZ')
    L.render_still(os.path.join(out, 'pose_fp.png'), res=(960, 540), samples=24)
    root.location = (0, 0, 0)
    root.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    c = K(0, -0.03, 0)
    for nm, d, lens in (('rr', (0.24, -0.10, 0.06), 50), ('rl', (-0.24, 0.04, 0.08), 50),
                        ('top', (-0.05, -0.08, 0.30), 50), ('under', (0.05, 0.02, -0.28), 50),
                        ('wide', (0.55, 0.25, 0.10), 30), ('wideb', (-0.15, -0.55, 0.35), 30)):
        L.make_world('studio', rot_z=60)
        tg = c if not nm.startswith('wide') else c + Vector((0.07, -0.13, -0.08))
        L.make_camera('Cam_' + nm, tg + Vector(d), tg, lens=lens)
        L.render_still(os.path.join(out, 'pose_%s.png' % nm), res=(960, 540), samples=24)


def set_frame(ob, Mw):
    ob.data.transform(Mw.inverted())
    ob.matrix_world = Mw


def main():
    t0 = time.time()
    objs = build()
    for o in objs.values():
        o.data.transform(MK)
    for o in objs.values():
        L.log('%-15s tris %6d' % (o.name, L.tri_count(o)))
    L.log('total tris %d' % sum(L.tri_count(o) for o in objs.values()))
    if PREVIEW:
        for o in objs.values():
            o.data.transform(MK.inverted())
        L.clay_preview([o for o in objs.values()], os.path.join(L.BUILD, WID, 'clay'),
                       views=('side', '34', 'top', 'front'))
        return
    set_frame(objs['Blade'], Matrix.Translation(K(0, 0, 0)) @ RK.to_4x4())
    tip = K(0.0, BL, Z_TIP)
    if POSETEST:
        import bdb_arms
        root = L.empty(WID)
        for o in objs.values():
            L.parent_keep(o, root)
        arms = bdb_arms.attach_arms(WID, objs, {}, pose=arm_pose())
        L.parent_keep(arms, root)
        pose_renders(root, objs)
        return
    decals()
    bake_objs = [objs['Body'], objs['Blade']]
    weights = {'Blade': 1.45, 'Body': 1.0}
    eye = Vector((-FP['offset'][0], -FP['offset'][2], -FP['offset'][1]))
    mat, paths = L.bake_weapon_textures(bake_objs, WID, res=2048, quick=QUICK, weights=weights,
                                        extra_fns=extra_fns(), island_weight=L.fp_island_weight(eye))
    for d in list(L.DECALS):
        L.delete(d['empty'])
    root = L.empty(WID)
    for k in ('Body', 'Blade'):
        L.parent_keep(objs[k], root)
    e = L.empty('Tip', tip, size=0.01)
    e.matrix_world = Matrix.Translation(tip) @ RK.to_4x4()
    L.parent_keep(e, objs['Blade'])
    import bdb_arms
    arms = bdb_arms.attach_arms(WID, objs, {}, pose=arm_pose())
    L.parent_keep(arms, root)
    out = os.path.join(L.OUT_DIR, WID + '.glb')
    L.export_glb(root, out)
    PR = RK.transposed()
    meta = {
        'display_name': 'COLMILLO',
        'required_nodes': ['Body', 'Blade', 'Tip', 'Arms', 'Arm_R'],
        'sight_objects': [],
        'textures': {'atlas': '2048 base/normal/ORM (webp)' if not QUICK else '1024 (quick)',
                     'arms': 'shared: arms.glb'},
        'notes': ('Combat knife in the first-person ready pose (blade yawed %.0f deg left, pitched %.0f deg up). '
                  'Root origin = right-hand grip point (palm, like the weapons). Blade = blade mesh, origin at the '
                  'guard face on the handle axis, local axes = knife axes (glTF local -Z toward the tip, +Y spine, '
                  '+X right flat); Tip = point of the blade (child of Blade). Arms -> Arm_R only (one-handed).'
                  % (KNIFE_YAW, KNIFE_PITCH)),
        'manifest_extra': {'kind': 'melee'},
        'render': {
            'product_rot': [list(r) for r in PR],
            'detail': {'target': [0.0, 0.052, 0.0], 'offset': [-0.20, 0.03, 0.07], 'lens': 50},
            'detail_r': {'target': [0.0, 0.180, 0.0], 'offset': [0.19, -0.02, 0.05], 'lens': 50},
            'fp': FP,
        },
    }
    with open(os.path.join(L.BUILD, WID, 'meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    L.log('build+bake+export %.1fs' % (time.time() - t0))
    if not NORENDER:
        L.run_verify(WID, render=True, quick=QUICK, views='side,34,fp,detail,detail_r')
    else:
        L.run_verify(WID, render=False)


if __name__ == '__main__':
    main()
