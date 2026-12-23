"""
frag.py - PIÑA-5 fragmentation hand grenade (Battle de Barrio). Original design.

    blender -b --factory-startup -P frag.py -- [--preview] [--quick] [--norender] [--posetest]

Egg-shaped steel body: lower two thirds pre-fragmented (10 x 4 raised segments), smooth upper shoulder with
a yellow HE band and a black stencil, screw fill plug underneath; phosphated striker fuze with a hex collar,
a twin-lug pin block on the left, an olive safety lever (spoon) hooked into the lug block, running over the
striker and down the right side, and a zinc-plated split pin with eye and pull ring.

Design frame (grenade): body axis = +Z (bottom at z=0), spoon on the +X side (right), pin/ring on the -X side
(left), front +Y. At the end everything is shifted so the right-hand grip point (palm centre on the spoon
side) is the origin of the root node 'frag'; the grenade stays upright and axis-aligned in that frame.

Animatable nodes: Pin (pin + eye + ring, pull along -X), Spoon (lever, hinge at the lug hook, axis Y in
Blender = glTF Z), Arms -> Arm_R (holding hand), Arm_L (index through the ring).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdb_lib as L
from bdb_lib import F, fillet, rrect, extrude, lathe, box, cyl, boolean, bevel, join, V
import bpy, bmesh, json, math, time
from math import radians, sin, cos, tan, pi, sqrt, atan2
from mathutils import Vector, Matrix, Euler

WID = 'frag'
ARGS = L.script_args()
QUICK = '--quick' in ARGS
PREVIEW = '--preview' in ARGS
NORENDER = '--norender' in ARGS
POSETEST = '--posetest' in ARGS

# ------------------------------------------------------------------ key dimensions (grenade frame)
R_EQ = 0.0295                    # reference radius for the segment pattern
N_COL = 10                       # segment columns
ROW_Z = [0.0060, 0.0165, 0.0270, 0.0375, 0.0480]    # groove rings of the segmented band
G_IN, G_OUT, G_DEPTH = 0.0007, 0.0017, 0.0013       # groove half-width (bottom / top edge), depth
BAND_Z = (0.0525, 0.0560)        # yellow HE band
NECK_Z = 0.0745                  # top of the threaded collar
FUZE_Z1 = 0.0925                 # top of the fuze cylinder
PIN_Z = 0.0865                   # pin axis height (along X)
LUG_X = (-0.0128, -0.0113, -0.0178, -0.0163)        # inner lug x0,x1 / outer lug x0,x1
HOOK_X = -0.0145                 # spoon hook between the lugs (hinge)
HINGE = Vector((HOOK_X, 0.0, 0.0905))
PIN_END_X = -0.0080               # inner end of the split pin (pull travel to clear both lugs ~0.0105 m)
EYE_C = Vector((-0.0221, 0.0, PIN_Z))               # pin eye (horizontal loop)
RING_R, RING_W = 0.0130, 0.0012
# pull ring tilted so its hole faces down-left-back: the left index hooks it from below-left (up-right-forward)
# and the left hand stays under the grenade instead of covering it in first person
RING_N = Vector((-0.45, -0.55, -0.70)).normalized()            # ring plane normal (hole axis)
_hang = Vector((-1.0, 0.0, -0.6))
RING_C = EYE_C + (_hang - RING_N * _hang.dot(RING_N)).normalized() * RING_R
SPOON_GAP = 0.0030
GP_F = Vector((0.0345, -0.0060, 0.0330))            # right palm centre (root origin)

BODY_PROF = [(0.0000, 0.0000), (0.0003, 0.0060), (0.0010, 0.0115), (0.0022, 0.0162), (0.0040, 0.0205),
             (0.0060, 0.0236), (0.0100, 0.0264), (0.0160, 0.0283), (0.0220, 0.0292), (0.0280, 0.0296),
             (0.0340, 0.0295), (0.0400, 0.0289), (0.0460, 0.0278), (0.0520, 0.0261), (0.0580, 0.0236),
             (0.0630, 0.0208), (0.0670, 0.0181), (0.0695, 0.0163), (0.0706, 0.0151), (0.0713, 0.0139),
             (0.0745, 0.0134)]

L.FINISH.update({
    'paint_od': L.surf(base=L.hexcol('#4d5535'), base_var=0.07, mottle=0.07, rough=0.60, rough_var=0.08,
                       metal=0.0, wear=0.60, wear_col=L.hexcol('#3e3e3b'), wear_metal=1.0, wear_rough=0.34,
                       edge_lighten=0.6, scratch=0.45, grime=0.55, grime_col=(0.04, 0.035, 0.025), dust=0.35,
                       smudge=0.3),
    'paint_yellow': L.surf(base=L.hexcol('#c79b24'), base_var=0.06, mottle=0.06, rough=0.55, rough_var=0.08,
                           metal=0.0, wear=0.55, wear_col=L.hexcol('#3e3e3b'), wear_metal=1.0, wear_rough=0.34,
                           scratch=0.4, grime=0.5, dust=0.3, smudge=0.3),
    'zinc': L.surf(base=L.hexcol('#b4b2a8'), base_var=0.06, mottle=0.07, rough=0.30, rough_var=0.10,
                   metal=1.0, wear=0.2, wear_col=L.hexcol('#d0cfc8'), wear_metal=1.0, wear_rough=0.2,
                   scratch=0.5, grime=0.35, dust=0.15, smudge=0.35),
})


def sm(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def interp(x, tab):
    """C1 cubic Hermite through (x, y) knots (non-uniform)."""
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


def r0(z):
    return interp(z, BODY_PROF)


# ------------------------------------------------------------------ body (segmented egg)
def body_angles():
    per = 2 * pi / N_COL
    offs = [0.0, 0.0007, 0.0017, 0.0037, 0.0062]
    half = per * R_EQ / 2
    arcs = offs + [half] + [2 * half - o for o in reversed(offs[1:])]
    out = []
    for k in range(N_COL):
        for a in arcs:
            out.append(k * per + a / R_EQ)
    return out


def body_zs():
    zs = [0.0003, 0.0010, 0.0022, 0.0035, 0.0048]
    for i, zg in enumerate(ROW_Z):
        zs += [zg - 0.0017, zg - 0.0007, zg, zg + 0.0007, zg + 0.0017]
        if i < len(ROW_Z) - 1:
            zs += [zg + 0.0036, zg + 0.00525, zg + 0.0069]
    zs += [0.0503, BAND_Z[0], 0.0542, BAND_Z[1], 0.0590, 0.0620, 0.0648, 0.0672, 0.0692, 0.0703, 0.0711,
           0.0716, 0.0730, NECK_Z]
    zs = sorted(set(round(z, 6) for z in zs))
    return zs


def groove(theta, z):
    per = 2 * pi / N_COL
    d = abs(((theta + per / 2) % per) - per / 2) * R_EQ
    inside = ROW_Z[0] - 0.0001 <= z <= ROW_Z[-1] + 0.0001
    gt = (1.0 - sm(G_IN, G_OUT, d)) if inside else 0.0
    dz = min(abs(z - zg) for zg in ROW_Z)
    gz = 1.0 - sm(G_IN, G_OUT, dz)
    g = max(gt, gz)
    dome = sm(G_OUT, 0.0050, min(d, dz)) if inside else 0.0
    return g, dome


def body_shell():
    angs = body_angles()
    zs = body_zs()
    bm = bmesh.new()
    pole = bm.verts.new((0, 0, 0))
    rings = []
    for z in zs:
        ring = []
        for t in angs:
            g, dome = groove(t, z)
            r = r0(z) + 0.00030 * dome - G_DEPTH * g * sm(0.0, 0.0060, z)
            ring.append(bm.verts.new((r * cos(t), r * sin(t), z)))
        rings.append(ring)
    n = len(angs)
    yellow = []
    for i in range(n):
        bm.faces.new((pole, rings[0][(i + 1) % n], rings[0][i]))
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        zmid = (zs[k] + zs[k + 1]) / 2
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            if BAND_Z[0] < zmid < BAND_Z[1]:
                f.material_index = 1
    top = bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = L.obj_from_bm('Shell', bm, F('paint_od'))
    ob.data.materials.append(F('paint_yellow'))
    L.smooth_sharp(ob, 48.0)
    return ob


def fill_plug():
    ob = lathe('plug', [(-0.0007, 0.0), (-0.0007, 0.0062), (-0.0002, 0.0070), (0.0006, 0.0070), (0.0006, 0.0)],
               segs=32, axis='Z', mat=F('steel_park'))
    slot = box('slot', (0.0110, 0.0012, 0.0012), center=(0, 0, -0.0009))
    boolean(ob, slot, solver='MANIFOLD')
    bevel(ob, 0.0002, segs=1, angle=40)
    L.smooth_sharp(ob, 35)
    return ob


# ------------------------------------------------------------------ fuze
def fuze():
    parts = []
    hexn = extrude('hexnut', L.circle2d(0.0136, 6, phase=pi / 6), NECK_Z - 0.0004, 0.0790, axis='Z',
                   mat=F('steel_park'))
    bevel(hexn, 0.0005, segs=2, angle=35)
    L.smooth_sharp(hexn, 35)
    parts.append(hexn)
    body = lathe('fuze', [(0.0788, 0.0), (0.0788, 0.0104), (0.0800, 0.0106), (FUZE_Z1, 0.0106),
                          (FUZE_Z1 + 0.0018, 0.0099), (FUZE_Z1 + 0.0034, 0.0083), (FUZE_Z1 + 0.0043, 0.0058),
                          (FUZE_Z1 + 0.0046, 0.0)], segs=40, axis='Z', mat=F('steel_park'))
    # thread relief groove + striker housing seam
    for zz in (0.0812, 0.0905):
        g = L.torus('fz_g', 0.0108, 0.00045, center=(0, 0, zz), axis='Z', seg_major=40, seg_minor=6)
        boolean(body, g, solver='MANIFOLD')
    L.smooth_sharp(body, 35)
    parts.append(body)
    # twin lug block (left) with pin holes
    for x0, x1 in ((LUG_X[0], LUG_X[1]), (LUG_X[2], LUG_X[3])):
        pr = fillet([(-0.0046, 0.0795), (0.0046, 0.0795), (0.0046, 0.0915), (-0.0046, 0.0915)],
                    [0.0, 0.0, 0.0028, 0.0028], segs=4)
        lug = extrude('lug', [(p[0], p[1]) for p in pr], x0, x1, axis='X', mat=F('steel_park'))
        hole = cyl('lughole', 0.0011, 0.01, center=(0.5 * (x0 + x1), 0, PIN_Z), axis='X', segs=16)
        boolean(lug, hole, solver='MANIFOLD')
        bevel(lug, 0.0003, segs=1, angle=35)
        L.smooth_sharp(lug, 35)
        parts.append(lug)
    bridge = box('lugbridge', (LUG_X[1] - LUG_X[2] + 0.0022, 0.0092, 0.0020),
                 center=(0.5 * (LUG_X[1] + LUG_X[2]) + 0.0011, 0, 0.0805), mat=F('steel_park'))
    bevel(bridge, 0.0003, segs=1, angle=35)
    L.smooth_sharp(bridge, 35)
    parts.append(bridge)
    # striker housing boss on the spoon side (under the lever's top)
    boss = cyl('boss', 0.0042, 0.0060, center=(0.0098, 0, 0.0880), axis='X', segs=20, mat=F('steel_park'))
    bevel(boss, 0.0004, segs=1, angle=35)
    L.smooth_sharp(boss, 35)
    parts.append(boss)
    return parts


# ------------------------------------------------------------------ spoon (safety lever)
def spoon_path():
    top = [(HOOK_X, 0.0822), (HOOK_X, 0.0870), (HOOK_X + 0.0001, 0.0912), (-0.0136, 0.0950), (-0.0112, 0.0983),
           (-0.0062, 0.1002), (0.0000, 0.1008), (0.0062, 0.1002), (0.0110, 0.0984), (0.0137, 0.0951),
           (0.0148, 0.0905), (0.0152, 0.0850), (0.0157, 0.0800), (0.0167, 0.0768)]
    arm = []
    z = 0.0742
    while z > 0.0175:
        arm.append((r0(z) + SPOON_GAP + 0.0016 * sm(0.030, 0.018, z), z))
        z -= 0.0030
    pts = [Vector((x, 0.0, z)) for (x, z) in top + arm]
    # resample to ~1.2 mm with a light smoothing pass
    dense = []
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int((b - a).length / 0.0006))
        for i in range(n):
            dense.append(a.lerp(b, i / n))
    dense.append(pts[-1])
    for _ in range(4):
        dense = [dense[0]] + [(dense[i - 1] + dense[i] * 2 + dense[i + 1]) / 4 for i in range(1, len(dense) - 1)] + \
                [dense[-1]]
    L_tot = sum((b - a).length for a, b in zip(dense[:-1], dense[1:]))
    out, acc, target, step = [dense[0]], 0.0, 0.0012, 0.0012
    for a, b in zip(dense[:-1], dense[1:]):
        seg = (b - a).length
        while acc + seg >= target and seg > 0:
            out.append(a.lerp(b, (target - acc) / seg))
            target += step
        acc += seg
    if (out[-1] - dense[-1]).length > 0.0003:
        out.append(dense[-1])
    return out, L_tot


def spoon():
    path, L_tot = spoon_path()
    centers, frames, rings = [], [], []
    c0 = Vector((0, 0, 0.060))
    s = 0.0
    T = 0.0008
    for i, p in enumerate(path):
        if i:
            s += (p - path[i - 1]).length
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, len(path) - 1)]
        t = (b - a).normalized()
        n = Vector((t.z, 0.0, -t.x))
        if n.dot(p - c0) < 0:
            n = -n
        u = Vector((0, 1, 0))
        z = p.z
        on_arm = p.x > 0.0130
        w = 0.0050 if p.x < -0.0120 else (0.0090 if not on_arm or z > 0.0900 else 0.0130)
        if on_arm and z <= 0.0900:
            w = 0.0090 + 0.0040 * sm(0.0880, 0.0790, z)
        w *= (1.0 - 0.22 * sm(L_tot - 0.0030, L_tot, s))
        fl = T + 0.0001 + 0.0017 * sm(0.0800, 0.0740, z) * (1.0 - 0.5 * sm(L_tot - 0.008, L_tot, s))
        hw = w / 2
        ring = [(-hw, T / 2), (hw, T / 2), (hw, T / 2 - fl), (hw - T, T / 2 - fl), (hw - T, -T / 2),
                (-hw + T, -T / 2), (-hw + T, T / 2 - fl), (-hw, T / 2 - fl)]
        centers.append(p)
        frames.append((u, n))
        rings.append(ring)
    ob = L.loft_along('Spoon', centers, frames, rings, mat=F('paint_od'))
    L.smooth_sharp(ob, 40)
    return ob


# ------------------------------------------------------------------ pin + pull ring
def pin_ring():
    parts = []
    x0, x1 = EYE_C.x + 0.0024, PIN_END_X
    p = cyl('pin', 0.0010, x1 - x0, axis='X', segs=12, center=(0.5 * (x0 + x1), 0, PIN_Z), mat=F('zinc'))
    parts.append(p)
    eye = L.torus('eye', 0.0024, 0.00072, center=tuple(EYE_C), axis='Z', seg_major=20, seg_minor=8, mat=F('zinc'))
    parts.append(eye)
    ring = L.torus('ring', RING_R, RING_W, center=(0, 0, 0), axis='Z', seg_major=40, seg_minor=10, mat=F('zinc'))
    ring.data.transform(Matrix.Translation(RING_C) @
                        Vector((0, 0, 1)).rotation_difference(RING_N).to_matrix().to_4x4())
    parts.append(ring)
    for o in parts:                  # thin polished wire: must be smooth-shaded or every facet mirrors
        L.smooth_sharp(o, 45)
    return join(parts, 'Pin')


def build():
    L.reset_scene()
    body = [body_shell(), fill_plug()] + fuze()
    Body = join(body, 'Body')
    return dict(Body=Body, Spoon=spoon(), Pin=pin_ring())


def Q(x, y, z):
    return Vector((x, y, z)) - GP_F


# ------------------------------------------------------------------ markings
def decals():
    D = os.path.join(L.BUILD, WID, 'decals')
    Wc = [255, 255, 255, 255]
    specs = [
        {'name': 'stencil', 'w': 1024, 'h': 320, 'items': [
            {'t': 'text', 'text': 'PIÑA-5', 'font': 'mono_bold', 'size': 150, 'xy': [512, 104], 'fill': Wc,
             'spacing': 18},
            {'t': 'text', 'text': 'GR. MANO  FRAG  ·  LOTE BdB-26-114', 'font': 'mono_bold', 'size': 54,
             'xy': [512, 250], 'fill': Wc}]},
        {'name': 'spoon', 'w': 1024, 'h': 256, 'items': [
            {'t': 'text', 'text': 'BdB', 'font': 'sans_bold', 'size': 120, 'xy': [512, 80], 'fill': Wc,
             'spacing': 8},
            {'t': 'text', 'text': 'PIÑA-5  26-114', 'font': 'mono_bold', 'size': 70, 'xy': [512, 196],
             'fill': Wc}]},
    ]
    paths = L.render_decal_images(specs, D)
    th = radians(232.0)
    z = 0.0610
    r = r0(z)
    sl = (r0(z + 0.001) - r0(z - 0.001)) / 0.002
    nrm = Vector((cos(th), sin(th), -sl)).normalized()
    c = Vector((r * cos(th), r * sin(th), z)) - GP_F
    L.add_decal('stencil', paths['stencil'], tuple(c), tuple(nrm), (0, 0, 1), 0.0220, 0.0069, kind='paint',
                color=(0.018, 0.018, 0.016), depth=0.004)
    zs = 0.0470
    c2 = Vector((r0(zs) + SPOON_GAP + 0.0004, 0.0, zs)) - GP_F
    L.add_decal('spoon', paths['spoon'], tuple(c2), (1, 0, 0), (0, 0, 1), 0.0110, 0.0028 * 2.0, kind='engrave',
                fill=None, depth=0.0012)


# ------------------------------------------------------------------ first-person arms (origin = right palm)
def left_hand_frame(ring_c, fwd=tuple(-RING_N), back=(-0.55, -0.45, 0.70), depth=0.040):
    """Left hand placed from its index finger: the index MCP sits `depth` behind the ring centre along the
    finger direction, so the proximal phalanx runs through the ring hole. Returns (middle MCP, fwd, back)."""
    import bdb_arms as A
    fwd = Vector(fwd).normalized()
    back = Vector(back)
    back = (back - fwd * back.dot(fwd)).normalized()
    X = fwd.cross(back).normalized()
    R = Matrix((X, fwd, back)).transposed()
    idx, mid = Vector(A.FINGERS[0][1]), Vector(A.FINGERS[1][1])
    idx_l, mid_l = Vector((-idx.x, idx.y, idx.z)), Vector((-mid.x, mid.y, mid.z))
    p_idx = ring_c - fwd * depth
    return p_idx + R @ (mid_l - idx_l), fwd, back


def arm_pose():
    ring_c = RING_C - GP_F
    kn, fw, bk = left_hand_frame(ring_c)
    return {
        'R': {
            'search': {'axis': (0.0, 0.0, -1.0), 'front': (0.0, 1.0, 0.0), 'center': tuple(Q(0, 0, 0.0330)),
                       'phi': [25, 35, 45], 'psi': [-20, -10, 0, 10, 20],
                       's': [-0.004, 0.002, 0.008], 'u': [0.028, 0.036, 0.044], 'x': [0.042, 0.050, 0.058],
                       'wrist_free': 40.0, 'wrap': ('index', 'middle', 'ring', 'pinky'),
                       'palm_target': (0.0, 0.0, 0.0), 'palm_w': 40.0},
            'approach': False,
            'fingers': {},
            'max_wrist': 55.0,
            'thumb': {'mode': 'reach', 'target': tuple(Q(0.0215, -0.0080, 0.0700)), 'pad_t': 0.6,
                      'roll': (-90, 60, 16)},
            'elbow': (0.13, -0.24, -0.20),
        },
        'L': {
            # left hand from the lower left, fingers forward, back of the hand up-left; the index goes through
            # the ring hole from behind and hooks the lower wire on the far side
            'knuckle': tuple(kn),
            'fwd': tuple(fw),
            'back': tuple(bk),
            'approach': False,
            'fingers': {'index': {'mode': 'reach', 'target': tuple(ring_c + 0.009 * (-RING_N) + Vector((0, 0, -0.004))),
                                  'pad_t': 0.5, 'ranges': [(-10, 80), (0, 105), (0, 90)], 'abd': (-15, 15, 7)},
                        'middle': [74, 92, 52], 'ring': [80, 94, 52], 'pinky': [84, 90, 48]},
            'thumb': [22, 26, 16],
            'max_wrist': 50.0,
            'elbow': (-0.20, -0.25, -0.18),
        },
    }


FP = {'offset': [0.130, -0.100, 0.280], 'rot': [12.0, 0.0, 0.0], 'fov': 55, 'env_rot': 200, 'env_strength': 1.0}


def pose_renders(root):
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
    c = Q(0.0, 0.0, 0.050)
    rc = RING_C - GP_F
    for nm, d, lens in (('rr', (0.26, -0.06, 0.08), 50), ('rl', (-0.26, -0.02, 0.10), 50),
                        ('top', (-0.02, -0.10, 0.30), 50), ('front', (0.02, 0.28, 0.06), 50),
                        ('wide', (0.10, -0.60, 0.30), 30), ('ringb', (-0.05, -0.16, 0.10), 50),
                        ('ringt', (-0.02, 0.01, 0.17), 50), ('ringf', (-0.06, 0.15, 0.03), 50)):
        L.make_world('studio', rot_z=60)
        tg = c if nm != 'wide' else c + Vector((0.0, -0.10, -0.08))
        if nm.startswith('ring'):
            tg = rc
        L.make_camera('Cam_' + nm, tg + Vector(d), tg, lens=lens)
        L.render_still(os.path.join(out, 'pose_%s.png' % nm), res=(960, 540), samples=24)


def main():
    t0 = time.time()
    objs = build()
    for o in objs.values():
        o.data.transform(Matrix.Translation(-GP_F))
    for o in objs.values():
        L.log('%-15s tris %6d' % (o.name, L.tri_count(o)))
    L.log('total tris %d' % sum(L.tri_count(o) for o in objs.values()))
    if PREVIEW:
        L.clay_preview([o for o in objs.values()], os.path.join(L.BUILD, WID, 'clay'),
                       views=('side', '34', 'top', 'front'))
        return
    L.set_origin(objs['Spoon'], HINGE - GP_F)
    L.set_origin(objs['Pin'], Vector((LUG_X[2], 0.0, PIN_Z)) - GP_F)
    pts = {'LeftHand': RING_C - GP_F + Vector((-0.04, -0.04, -0.01))}
    if POSETEST:
        import bdb_arms
        root = L.empty(WID)
        for o in objs.values():
            L.parent_keep(o, root)
        arms = bdb_arms.attach_arms(WID, objs, pts, pose=arm_pose())
        L.parent_keep(arms, root)
        pose_renders(root)
        return
    decals()
    bake_objs = [objs[k] for k in ('Body', 'Spoon', 'Pin')]
    weights = {'Body': 1.0, 'Spoon': 1.3, 'Pin': 1.2}
    eye = Vector((-FP['offset'][0], -FP['offset'][2], -FP['offset'][1]))
    mat, paths = L.bake_weapon_textures(bake_objs, WID, res=2048, quick=QUICK, weights=weights,
                                        island_weight=L.fp_island_weight(eye))
    for d in list(L.DECALS):
        L.delete(d['empty'])
    root = L.empty(WID)
    for k in ('Body', 'Spoon', 'Pin'):
        L.parent_keep(objs[k], root)
    e = L.empty('Ring', RING_C - GP_F, size=0.01)
    L.parent_keep(e, objs['Pin'])
    lh = L.empty('LeftHand', pts['LeftHand'], size=0.01)
    L.parent_keep(lh, root)
    import bdb_arms
    arms = bdb_arms.attach_arms(WID, objs, pts, pose=arm_pose())
    L.parent_keep(arms, root)
    out = os.path.join(L.OUT_DIR, WID + '.glb')
    L.export_glb(root, out)
    meta = {
        'display_name': 'PIÑA-5',
        'required_nodes': ['Body', 'Spoon', 'Pin', 'Ring', 'LeftHand', 'Arms', 'Arm_R', 'Arm_L'],
        'sight_objects': [],
        'textures': {'atlas': '2048 base/normal/ORM (webp)' if not QUICK else '1024 (quick)',
                     'arms': 'shared: arms.glb'},
        'notes': ('Fragmentation hand grenade held upright in the right hand (spoon under the palm), left index '
                  'through the pull ring. Root origin = right palm centre. Pin = split pin + eye + pull ring, '
                  'origin where the pin leaves the outer lug; pull along local -X (glTF), 0.011 m clears both lugs, '
                  'then it follows the left hand (Ring = ring centre, child of Pin). Spoon = safety lever, origin '
                  'at its hinge hook in the lug block; release = rotation about local +Z (glTF), positive angle '
                  'swings the lever up and out to the right, then over the top. LeftHand = left palm centre '
                  '(= Arm_L origin).'),
        'manifest_extra': {'kind': 'throwable'},
        'render': {
            'dir34': [-1.0, -0.85, 0.55],
            'detail': {'target': list(Q(-0.010, 0.0, 0.088)), 'offset': [-0.13, -0.07, 0.07], 'lens': 50},
            'detail_r': {'target': list(Q(0.010, 0.0, 0.055)), 'offset': [0.13, -0.06, 0.06], 'lens': 50},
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
