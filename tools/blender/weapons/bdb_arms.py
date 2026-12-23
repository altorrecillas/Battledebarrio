"""
bdb_arms.py - first-person arms for Battle de Barrio weapons.

* build_arms_asset(): builds the rigged rest-pose arms (tactical gloves with a padded knuckle guard, finger pads,
  accordion flex zones and piped seams; velcro wrist strap; combat-shirt sleeves with a cuff band and its velcro
  tab; paracord bracelet on the right wrist, digital watch on the left) and unwraps them here; arms_hi.py simulates
  the cloth and the glove wrinkles, and arms_paint.py paints ONE 4096 texture set shared by both arms (the left arm
  is a mirror). Saves _build/arms/arms.blend + tex/arms_*.png and public/assets/weapons/arms.glb (the shared M_arms
  material with its textures; the weapon files carry M_arms without textures)        (run build_arms.py)
  The cloth and the gloves are those of the player's side (arms_paint.PALETAS): arms.glb is side A and arms_b.glb
  side B, the same set with another base colour
* attach_arms(wid, objs, pts, pose): appends the arms into a weapon scene, places each hand with a
  palm-contact approach, closes the fingers with a contact solver against the weapon (index finger /
  thumb can 'reach' explicit targets such as the trigger face), bends the wrist toward an elbow target,
  bakes the pose (deform_apply) and returns the 'Arms' empty with children 'Arm_R' and 'Arm_L'.

Rest pose (right hand): wrist at origin, fingers toward +Y, back of the hand +Z, palm -Z, thumb on the
-X side.  Flexion (curl) of every finger/thumb bone = rotation about its local -X axis.
The left rig/mesh are mirror images (x -> -x).
"""
import bpy, bmesh, math, os, json, time, random, subprocess, sys
import numpy as np
from math import radians, degrees, sin, cos, pi, sqrt, atan2, exp
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.bvhtree import BVHTree
import bdb_lib as L
from bdb_lib import F, surf, hexcol

ARMS_DIR = os.environ.get('BDB_ARMS_DIR') or os.path.join(L.BUILD, 'arms')   # the override is for look-dev tests
ARMS_BLEND = os.path.join(ARMS_DIR, 'arms.blend')
TEX_DIR = os.path.join(ARMS_DIR, 'tex')
HI_DIR = os.path.join(ARMS_DIR, 'hi')                                        # what arms_hi.py reads and writes

NX, NY, NZ = 8, 4, 2
FINGERS = [
    # name, MCP joint (rest), segment lengths (prox, mid, dist incl. tip), radius, splay (deg about Z)
    ('index', (-0.0300, 0.0950, 0.0010), (0.0440, 0.0255, 0.0225), 0.0102, -5.0),
    ('middle', (-0.0098, 0.0995, 0.0018), (0.0490, 0.0295, 0.0235), 0.0106, -1.0),
    ('ring', (0.0108, 0.0960, 0.0010), (0.0460, 0.0280, 0.0225), 0.0100, 4.0),
    ('pinky', (0.0285, 0.0875, -0.0008), (0.0360, 0.0215, 0.0205), 0.0088, 10.0),
]
FRAD = {f[0]: f[3] for f in FINGERS}
THUMB_CMC = Vector((-0.0215, 0.0200, -0.0105))
THUMB_DIR = Vector((-0.60, 0.74, -0.30)).normalized()
THUMB_UP = Vector((-0.45, 0.0, 1.0)).normalized()     # nail side of the thumb (right hand)
THUMB_LENS = (0.0440, 0.0330, 0.0280)
THUMB_R = 0.0120
FOREARM_LEN = 0.27
PALM_C = Vector((0.0, 0.050, -0.0175))                 # palm contact centre (rest, right hand)


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))  # works for e0 > e1 too (inverted ramp)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def interp(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i])
            return lerp(ys[i], ys[i + 1], t)
    return ys[-1]


def finger_dir(splay):
    return (Matrix.Rotation(radians(splay), 3, 'Z') @ Vector((0, 1, 0))).normalized()


def finger_joints(f):
    name, mcp, lens, r, splay = f
    d = finger_dir(splay)
    pts = [Vector(mcp)]
    dd = d.copy()
    ax = d.cross(Vector((0, 0, 1))).normalized()
    for i, ln in enumerate(lens):
        if i > 0:
            dd = (Matrix.Rotation(radians(-4.0), 3, ax) @ dd).normalized()
        pts.append(pts[-1] + dd * ln)
    return pts  # MCP, PIP, DIP, TIP


def thumb_joints():
    pts = [THUMB_CMC.copy()]
    d = THUMB_DIR.copy()
    b = (THUMB_UP - d * THUMB_UP.dot(d)).normalized()
    ax = d.cross(b).normalized()
    for i, ln in enumerate(THUMB_LENS):
        if i > 0:
            d = (Matrix.Rotation(radians(-7.0), 3, ax) @ d).normalized()
        pts.append(pts[-1] + d * ln)
    return pts  # CMC, MCP, IP, TIP


# ----------------------------------------------------------------------------- cage
def palm_pos(i, j, k):
    u = i / NX
    v = j / NY
    yk = interp(u, [0.0, 0.125, 0.375, 0.625, 0.875, 1.0], [0.0880, 0.0930, 0.0975, 0.0945, 0.0860, 0.0800])
    c2 = 1 - (2 * u - 1) ** 2
    W = lerp(0.0640, 0.0850, smoothstep(0.0, 0.95, v))
    x = (u - 0.5) * W
    y = v * yk + 0.0035 * (1 - v) * c2
    then = exp(-((u - 0.02) / 0.32) ** 2 - ((v - 0.35) / 0.38) ** 2)
    hypo = exp(-((u - 0.95) / 0.30) ** 2 - ((v - 0.40) / 0.45) ** 2)
    T = 0.0250 + 0.0060 * then + 0.0030 * hypo - 0.0020 * smoothstep(0.7, 1.0, v)
    zc = 0.0015 * c2
    if k == NZ:
        z = zc + T / 2 + 0.0045 * c2 * (0.6 + 0.4 * v)
    elif k == 0:
        z = zc - T / 2 - 0.0045 * then + 0.0010 * c2
    else:
        z = zc + 0.0005
    side = (i == 0 or i == NX)
    if side and k == 1:
        x *= 1.07
    elif side:
        x *= 0.97
    if j == NY:
        y += {0: -0.0060, 1: 0.0005, 2: 0.0000}[k]
    if j == 0 and k == 1:
        x *= 1.02
    return Vector((x, y, z))


def build_hand_cage(name='Glove'):
    """Quad cage for the right glove (hand + cuff) with deform weights and shading attributes:
    zone (1 palm leather / 0 back fabric), ft (0..1 along a finger, -1 elsewhere), cuff (1 neoprene),
    fs / fc (sine / cosine of the angle around a finger or the palm: fs +1 dorsal .. -1 palmar, fc lateral),
    jd (signed distance in metres to the nearest finger joint, measured along the finger; 1 elsewhere),
    tp (0..1 along the distal phalanx, 0 elsewhere: the fingertip cap is cut at a fixed fraction of it).
    Panel borders are iso-lines of these attributes: keep every threshold well inside a cell of the subdivided
    cage (the values at its vertices are listed in the shader) or the border turns into a sawtooth."""
    bm = bmesh.new()
    dl = bm.verts.layers.deform.verify()
    zl = bm.verts.layers.float.new('zone')
    tl = bm.verts.layers.float.new('ft')
    cl = bm.verts.layers.float.new('cuff')
    sl = bm.verts.layers.float.new('fs')
    kl = bm.verts.layers.float.new('fc')
    jl = bm.verts.layers.float.new('jd')
    pl = bm.verts.layers.float.new('tp')
    groups = ['hand', 'forearm'] + ['%s_0%d' % (f[0], s) for f in FINGERS for s in (1, 2, 3)] + \
             ['thumb_01', 'thumb_02', 'thumb_03']
    gi = {g: n for n, g in enumerate(groups)}
    WT = {}

    def setw(v, wd):
        WT[v] = dict(wd)

    def addw(v, wd):
        d = WT.setdefault(v, {})
        for g, w in wd.items():
            d[g] = d.get(g, 0.0) + w

    def seta(v, zone, ft=-1.0, cuff=0.0, fs=0.0, fc=0.0, jd=1.0, tp=0.0):
        v[zl] = zone
        v[tl] = ft
        v[cl] = cuff
        v[sl] = fs
        v[kl] = fc
        v[jl] = jd
        v[pl] = tp

    V = {}
    for i in range(NX + 1):
        for j in range(NY + 1):
            for k in range(NZ + 1):
                if i in (0, NX) or j in (0, NY) or k in (0, NZ):
                    v = bm.verts.new(palm_pos(i, j, k))
                    V[(i, j, k)] = v
                    seta(v, {0: 1.0, 1: 0.5, 2: 0.0}[k], fs={0: -1.0, 1: 0.0, 2: 1.0}[k], fc=2.0 * i / NX - 1.0)
                    if j == 0:
                        setw(v, {'hand': 0.55, 'forearm': 0.45})
                    elif j == 1:
                        setw(v, {'hand': 0.9, 'forearm': 0.1})
                    else:
                        setw(v, {'hand': 1.0})
                    if i <= 2 and 1 <= j <= 3 and k <= 1:
                        addw(v, {'thumb_01': 0.22})
    faces = []

    def quad(a, b, c, d):
        faces.append([V[a], V[b], V[c], V[d]])

    for i in range(NX):
        for j in range(NY):
            quad((i, j, NZ), (i + 1, j, NZ), (i + 1, j + 1, NZ), (i, j + 1, NZ))
            quad((i, j, 0), (i, j + 1, 0), (i + 1, j + 1, 0), (i + 1, j, 0))
    thumb_block = {(1, 0), (1, 1), (2, 0), (2, 1)}
    for j in range(NY):
        for k in range(NZ):
            if (j, k) not in thumb_block:
                quad((0, j, k), (0, j + 1, k), (0, j + 1, k + 1), (0, j, k + 1))
            quad((NX, j, k), (NX, j, k + 1), (NX, j + 1, k + 1), (NX, j + 1, k))
    for f in faces:
        bm.faces.new(f)
    WT.pop(V[(0, 2, 1)], None)
    bm.verts.remove(V[(0, 2, 1)])
    for fi in range(4):
        WT.pop(V[(2 * fi + 1, NY, 1)], None)
        bm.verts.remove(V[(2 * fi + 1, NY, 1)])

    def ring_pts(c, a, b, ra, rt, rb, n=8):
        """Ring around a finger: lateral radius ra, dorsal radius rt, palmar radius rb."""
        out = []
        for m in range(n):
            t = 2 * pi * m / n
            st, ct = sin(t), cos(t)
            out.append((c + a * (ra * ct) + b * ((rt if st > 0 else rb) * st), st, ct))
        return out

    def order_ring(verts, c, a, b):
        ang = [(atan2((v.co - c).dot(b), (v.co - c).dot(a)) + 2 * pi) % (2 * pi) for v in verts]
        order = sorted(range(len(verts)), key=lambda q: ang[q])
        ring = [verts[q] for q in order]
        angs = [ang[q] for q in order]
        k0 = min(range(len(ring)), key=lambda q: min(angs[q], 2 * pi - angs[q]))
        return ring[k0:] + ring[:k0]

    def bridge(r0, r1):
        n = len(r0)
        for m in range(n):
            bm.faces.new((r0[m], r0[(m + 1) % n], r1[(m + 1) % n], r1[m]))

    def zone_of(s):
        return 0.0 if s > 0.3 else (1.0 if s < -0.3 else 0.5)

    def tube(base_ring, J, radius, bones, frame_up, stations, flat=0.90):
        """stations: (segment, fraction, weights, lateral k, dorsal k, palmar k). The radii factors shape the
        phalanges: wider knuckles at the joints, pads on the palm side, a rounded pulp at the fingertip."""
        segs = [(J[i + 1] - J[i]) for i in range(3)]
        Lt = sum(s.length for s in segs)
        acc = [0.0, segs[0].length, segs[0].length + segs[1].length]
        prev = base_ring
        for m, v in enumerate(base_ring):
            v[sl] = sin(2 * pi * m / 8)
            v[kl] = cos(2 * pi * m / 8)
            v[jl] = -acc[1]
        for (si, fr, wd, ka, kt, kb) in stations:
            d = segs[si].normalized()
            c = J[si] + segs[si] * fr
            s_len = acc[si] + segs[si].length * fr
            taper = 1.0 - 0.16 * s_len / Lt
            b = (frame_up - d * frame_up.dot(d)).normalized()
            a = d.cross(b).normalized()
            r = radius * taper * 1.08
            jd = min((s_len - acc[1], s_len - acc[2]), key=abs)
            ring = []
            for p, sv, cv_ in ring_pts(c, a, b, r * 1.03 * ka, r * flat * kt, r * flat * kb):
                v = bm.verts.new(p)
                setw(v, wd)
                seta(v, zone_of(sv), s_len / Lt, 0.0, sv, cv_, jd, fr if si == 2 else 0.0)
                ring.append(v)
            bridge(prev, ring)
            prev = ring
        d = segs[2].normalized()
        b = (frame_up - d * frame_up.dot(d)).normalized()
        cv = bm.verts.new(J[3] - d * radius * 0.10 - b * radius * 0.10)
        setw(cv, {bones[2]: 1.0})
        seta(cv, 1.0, 1.0, 0.0, -0.3, 0.0, Lt - acc[2], 1.0)
        for m in (0, 2, 4, 6):
            bm.faces.new((prev[m], prev[(m + 1) % 8], prev[(m + 2) % 8], cv))

    def finger_stations(b0, b1, b2, first=True):
        st = []
        if first:
            st += [(0, 0.30, {b0: 1.0}, 1.00, 0.96, 1.04),
                   (0, 0.62, {b0: 1.0}, 0.97, 0.94, 1.05)]
        st += [(0, 0.86, {b0: 0.82, b1: 0.18}, 1.03, 1.03, 0.97),
               (1, 0.00, {b0: 0.5, b1: 0.5}, 1.08, 1.12, 0.90),
               (1, 0.16, {b0: 0.18, b1: 0.82}, 1.04, 1.04, 0.96),
               (1, 0.50, {b1: 1.0}, 0.97, 0.94, 1.04),
               (1, 0.85, {b1: 0.82, b2: 0.18}, 1.02, 1.01, 0.96),
               (2, 0.00, {b1: 0.5, b2: 0.5}, 1.05, 1.08, 0.90),
               (2, 0.17, {b1: 0.18, b2: 0.82}, 1.03, 1.01, 0.97),
               (2, 0.50, {b2: 1.0}, 1.01, 0.93, 1.08),
               (2, 0.76, {b2: 1.0}, 0.93, 0.85, 1.02),
               (2, 0.92, {b2: 1.0}, 0.66, 0.60, 0.76)]
        return st

    up = Vector((0, 0, 1))
    for fi, f in enumerate(FINGERS):
        fname = f[0]
        J = finger_joints(f)
        d = (J[1] - J[0]).normalized()
        a = d.cross(up).normalized()
        b = a.cross(d).normalized()
        i0 = 2 * fi
        keys = [(i0, NY, 0), (i0 + 1, NY, 0), (i0 + 2, NY, 0), (i0 + 2, NY, 1), (i0 + 2, NY, 2),
                (i0 + 1, NY, 2), (i0, NY, 2), (i0, NY, 1)]
        base = [V[q] for q in keys]
        c0 = sum((v.co for v in base), Vector()) / 8
        base = order_ring(base, c0, a, b)
        bones = ['%s_01' % fname, '%s_02' % fname, '%s_03' % fname]
        for v in base:
            if WT.get(v) == {'hand': 1.0}:
                WT[v] = {}
            addw(v, {'hand': 0.6, bones[0]: 0.4})
            v[tl] = 0.0
        tube(base, J, f[3], bones, up, finger_stations(*bones))
    # thumb
    TJ = thumb_joints()
    d = (TJ[1] - TJ[0]).normalized()
    b = (THUMB_UP - d * THUMB_UP.dot(d)).normalized()
    a = d.cross(b).normalized()
    keys = [(0, 1, 0), (0, 2, 0), (0, 3, 0), (0, 3, 1), (0, 3, 2), (0, 2, 2), (0, 1, 2), (0, 1, 1)]
    base = [V[q] for q in keys]
    for v in base:
        v.co.x -= 0.0025
        v.co.z -= 0.0030
    c0 = sum((v.co for v in base), Vector()) / 8
    base = order_ring(base, c0, a, b)
    for v in base:
        setw(v, {'hand': 0.65, 'thumb_01': 0.35})
        v[tl] = 0.0
    tb = ['thumb_01', 'thumb_02', 'thumb_03']
    tube(base, TJ, THUMB_R, tb, THUMB_UP, finger_stations(*tb, first=False), flat=0.86)

    # cuff (wrist ring j=0 -> back along -Y)
    wr = [V[(i, 0, 0)] for i in range(NX + 1)] + [V[(NX, 0, 1)]] + \
         [V[(i, 0, NZ)] for i in range(NX, -1, -1)] + [V[(0, 0, 1)]]
    c0 = sum((v.co for v in wr), Vector()) / len(wr)
    prev = wr
    stations = [(-0.018, 0.0310, 0.0240, {'forearm': 0.7, 'hand': 0.3}),
                (-0.045, 0.0318, 0.0246, {'forearm': 1.0}),
                (-0.072, 0.0330, 0.0256, {'forearm': 1.0}),
                (-0.088, 0.0336, 0.0262, {'forearm': 1.0})]
    n = len(wr)
    for (y, rx, rz, wd) in stations:
        ring = []
        for v in wr:
            p = v.co - c0
            an = atan2(p.z, p.x)
            nv = bm.verts.new(Vector((c0.x * 0.3 + rx * cos(an), y, c0.z * 0.5 + rz * sin(an))))
            setw(nv, wd)
            seta(nv, 0.5, -1.0, 1.0)
            ring.append(nv)
        bridge(prev, ring)
        prev = ring
    cv = bm.verts.new(Vector((c0.x * 0.3, stations[-1][0] - 0.004, c0.z * 0.5)))
    setw(cv, {'forearm': 1.0})
    seta(cv, 0.5, -1.0, 1.0)
    for m in range(n):
        bm.faces.new((prev[m], prev[(m + 1) % n], cv))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for v, wd in WT.items():
        tot = sum(wd.values())
        for g, w in wd.items():
            if w > 0:
                v[dl][gi[g]] = w / tot
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    L.link(ob)
    for g in groups:
        ob.vertex_groups.new(name=g)
    return ob


# ----------------------------------------------------------------------------- rig
def build_rig(name='Rig_R', mirror=False):
    sx = -1.0 if mirror else 1.0

    def M(v):
        return Vector((v[0] * sx, v[1], v[2]))
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    L.link(ob)
    L.select_only([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    hand = eb.new('hand')
    hand.head = M((0, 0, 0))
    hand.tail = M(FINGERS[1][1])
    hand.align_roll(Vector((0, 0, 1)))
    fa = eb.new('forearm')
    fa.head = M((0, 0, 0))
    fa.tail = M((0, -FOREARM_LEN, 0))
    fa.align_roll(Vector((0, 0, 1)))
    fa.parent = hand
    for f in FINGERS:
        J = finger_joints(f)
        prev = hand
        for s in range(3):
            b = eb.new('%s_0%d' % (f[0], s + 1))
            b.head = M(J[s])
            b.tail = M(J[s + 1])
            b.align_roll(Vector((0, 0, 1)))
            b.parent = prev
            b.use_connect = s > 0
            prev = b
    TJ = thumb_joints()
    prev = hand
    for s in range(3):
        b = eb.new('thumb_0%d' % (s + 1))
        b.head = M(TJ[s])
        b.tail = M(TJ[s + 1])
        b.align_roll(M(THUMB_UP))
        b.parent = prev
        b.use_connect = s > 0
        prev = b
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ob.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    return ob


# ----------------------------------------------------------------------------- accessories
def _shell_from_grid(name, top, bottom, mat):
    """Open shell from two (nv+1)x(nu+1) point grids: the top surface and a rim wall down to the border of the
    bottom grid. The underside lies on the glove / sleeve and is never seen, so it gets no faces."""
    bm = bmesh.new()
    gul, gvl = bm.verts.layers.float.new('gu'), bm.verts.layers.float.new('gv')
    T = [[bm.verts.new(p) for p in row] for row in top]
    nv, nu = len(top) - 1, len(top[0]) - 1
    for jv in range(nv + 1):
        for iu in range(nu + 1):
            T[jv][iu][gul], T[jv][iu][gvl] = iu / nu, jv / nv
    B = {}
    for jv in range(nv + 1):
        for iu in range(nu + 1):
            if jv in (0, nv) or iu in (0, nu):
                b = B[(jv, iu)] = bm.verts.new(bottom[jv][iu])
                b[gul] = iu / nu + (-0.06 if iu == 0 else 0.06 if iu == nu else 0.0)      # canto: fuera de 0..1
                b[gvl] = jv / nv + (-0.06 if jv == 0 else 0.06 if jv == nv else 0.0)
    for jv in range(nv):
        for iu in range(nu):
            bm.faces.new((T[jv][iu], T[jv][iu + 1], T[jv + 1][iu + 1], T[jv + 1][iu]))
    for iu in range(nu):
        bm.faces.new((T[0][iu], B[(0, iu)], B[(0, iu + 1)], T[0][iu + 1]))
        bm.faces.new((T[nv][iu], T[nv][iu + 1], B[(nv, iu + 1)], B[(nv, iu)]))
    for jv in range(nv):
        bm.faces.new((T[jv][0], T[jv + 1][0], B[(jv + 1, 0)], B[(jv, 0)]))
        bm.faces.new((T[jv][nu], B[(jv, nu)], B[(jv + 1, nu)], T[jv + 1][nu]))
    bm.normal_update()
    # orient: the top faces must look away from the bottom grid
    c_top = sum((Vector(p) for row in top for p in row), Vector()) / ((nv + 1) * (nu + 1))
    c_bot = sum((Vector(p) for row in bottom for p in row), Vector()) / ((nv + 1) * (nu + 1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.faces.ensure_lookup_table()
    mid = bm.faces[(nv // 2) * nu + nu // 2]
    if mid.normal.dot(c_top - c_bot) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    ob = L.obj_from_bm(name, bm, mat)
    ob.data.shade_smooth()
    return ob


def knuckle_guard(glove):
    """Moulded TPR knuckle guard conforming to the back of the glove (rigid on 'hand'): four domes over the
    knuckles separated by flex grooves, inside a raised rim."""
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(glove, dg)
    nu, nv = 32, 10
    x0, x1 = -0.0420, 0.0395
    y0, y1 = 0.0625, 0.0935
    mcps = [Vector(f[1]) for f in FINGERS]
    top, bot = [], []
    for jv in range(nv + 1):
        rt, rb = [], []
        for iu in range(nu + 1):
            u = iu / nu
            v = jv / nv
            x = lerp(x0, x1, u)
            yk = interp(u, [0, 0.2, 0.45, 0.7, 1.0], [-0.002, 0.004, 0.006, 0.003, -0.007])
            vv = (v - 0.5) * (1.0 - 0.25 * (2 * u - 1) ** 4)
            y = (y0 + y1) / 2 + vv * (y1 - y0) + yk
            hit = bvh.ray_cast(Vector((x, y, 0.08)), Vector((0, 0, -1)), 0.2)
            p, n = (hit[0], hit[1]) if hit[0] is not None else (Vector((x, y, 0.016)), Vector((0, 0, 1)))
            bump = 0.0
            for m in mcps:
                dx = (x - m.x) / 0.0074
                dy = (y - (m.y - 0.012)) / 0.0105
                bump += 0.0031 * exp(-(dx * dx + dy * dy) ** 1.25)
            for a_, b_ in zip(mcps[:-1], mcps[1:]):           # flex grooves between the knuckles
                xm = (a_.x + b_.x) / 2
                bump -= 0.0009 * exp(-((x - xm) / 0.0019) ** 2)
            edge = min(u, 1 - u, v, 1 - v)
            rim = 0.0007 * exp(-((edge - 0.075) / 0.045) ** 2)
            th = 0.0011 + 0.0013 * smoothstep(0.0, 0.16, edge) + rim
            rt.append(p + n * (0.0004 + max(0.0006, th + bump * smoothstep(0.0, 0.2, edge))))
            rb.append(p + n * 0.0002)
        top.append(rt)
        bot.append(rb)
    g = _shell_from_grid('kguard', top, bot, F('tpr'))
    return [(g, 'hand')]


def finger_pads(glove):
    """TPR pads on the back of the proximal and middle phalanges (rigid on <finger>_01 / _02)."""
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(glove, dg)
    parts = []
    for f in FINGERS:
        J = finger_joints(f)
        for seg, at, ext, wid, hh in ((0, 0.57, 0.50, 1.36, 0.0013), (1, 0.52, 0.56, 1.22, 0.0010)):
            d = (J[seg + 1] - J[seg]).normalized()
            a = d.cross(Vector((0, 0, 1))).normalized()
            ln = f[2][seg]
            c = J[seg] + d * (ln * at)
            nu2, nv2 = 6, 6
            top, bot = [], []
            for jv in range(nv2 + 1):
                rt, rb = [], []
                for iu in range(nu2 + 1):
                    u = iu / nu2 - 0.5
                    v = jv / nv2 - 0.5
                    p0 = c + a * (u * f[3] * wid) + d * (v * ln * ext)
                    hit = bvh.ray_cast(p0 + Vector((0, 0, 0.05)), Vector((0, 0, -1)), 0.2)
                    q, n = (hit[0], hit[1]) if hit[0] is not None else (p0 + Vector((0, 0, f[3])), Vector((0, 0, 1)))
                    prof = (1 - (2 * abs(u)) ** 3) * (1 - (2 * abs(v)) ** 3)
                    rib = 0.80 + 0.20 * cos(2 * pi * v * 3.0)            # three shallow cross ribs
                    rt.append(q + n * (hh * prof * rib + 0.0004))
                    rb.append(q + n * 0.0001)
                top.append(rt)
                bot.append(rb)
            pd = _shell_from_grid('fpad_%s%d' % (f[0], seg), top, bot, F('tpr'))
            parts.append((pd, '%s_0%d' % (f[0], seg + 1)))
    return parts


def cuff_strap():
    """Velcro wrist strap around the glove cuff with a pull tab (rigid on 'forearm')."""
    n = 32
    y = -0.0505
    w = 0.0110
    pts = [(cos(2 * pi * m / n), sin(2 * pi * m / n)) for m in range(n)]
    bm = bmesh.new()

    def ring(dy, rx, rz):
        return [bm.verts.new((rx * c, y + dy, rz * s + 0.0012)) for (c, s) in pts]
    rings = [ring(-w, 0.0329, 0.0258), ring(-w * 0.85, 0.0352, 0.0281), ring(w * 0.85, 0.0352, 0.0281),
             ring(w, 0.0329, 0.0258)]
    inner = [ring(w * 0.9, 0.0322, 0.0251), ring(-w * 0.9, 0.0322, 0.0251)]
    loop = rings + inner
    for k in range(len(loop)):
        A, B = loop[k], loop[(k + 1) % len(loop)]
        for m in range(n):
            q = (m + 1) % n
            bm.faces.new((A[m], A[q], B[q], B[m]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    st = L.obj_from_bm('strap', bm, F('webbing'))
    st.data.shade_smooth()
    tab = L.extrude('tab', L.rrect(0.022, 0.0175, 0.005, 4, 0.0, 0.0), 0.0, 0.0022, 'Z', mat=F('tpr'))
    L.transform(tab, loc=(0.0262, y, 0.0215), rot=(0, 52, 0))
    L.bevel(tab, 0.0007, 2, angle=40)
    return [(st, 'forearm'), (tab, 'forearm')]


# --- sleeve -------------------------------------------------------------------------------------------------
SLEEVE_S0, SLEEVE_S1, CUFF_END = 0.0570, 0.4000, 0.0960
SEAM_TH = radians(-62.0)          # sewing seam (= UV seam): ulnar / palm side, away from the camera
TAB_TH = radians(178.0)           # cuff adjustment tab: thumb side, the one the first-person camera sees
PATCH_TH = radians(48.0)          # elbow reinforcement: back of the forearm
SLEEVE_N = 48
BAND_T = 0.0009                   # double-layer cuff band


def _sm(s, xs, ys, w=0.008, n=7):
    """interp() through a small box filter: no kinks in the sleeve profile."""
    return sum(interp(s + w * (2.0 * i / (n - 1) - 1.0), xs, ys) for i in range(n)) / n


def sleeve_radii(s):
    """Cloth half-axes (x: across the wrist, z: through it) and centre offset at distance s behind the wrist:
    a snug cuff band on a narrow wrist, then the forearm flaring toward the elbow, with the muscle belly on
    the thumb side."""
    xs = [0.050, 0.096, 0.112, 0.150, 0.230, 0.320, 0.420]
    rx = _sm(s, xs, [0.0368, 0.0368, 0.0405, 0.0430, 0.0480, 0.0498, 0.0494])
    rz = _sm(s, xs, [0.0298, 0.0298, 0.0338, 0.0370, 0.0430, 0.0456, 0.0454])
    cx = -0.0030 * smoothstep(0.10, 0.24, s)
    cz = 0.0015 + 0.0015 * smoothstep(0.10, 0.26, s)
    return rx, rz, cx, cz


def sleeve_point(th, s, h=0.0):
    rx, rz, cx, cz = sleeve_radii(s)
    nx, nz = cos(th) / rx, sin(th) / rz
    k = 1.0 / sqrt(nx * nx + nz * nz)
    return Vector((cx + rx * cos(th) + nx * k * h, -s, cz + rz * sin(th) + nz * k * h))


def sleeve_normal(th, s):
    rx, rz, cx, cz = sleeve_radii(s)
    return Vector((cos(th) / rx, 0.0, sin(th) / rz)).normalized()


def sleeve_circ(s):
    rx, rz, _, _ = sleeve_radii(s)
    return 2 * pi * sqrt((rx * rx + rz * rz) / 2)


def cloth_u(th, s):
    """Cloth panel coordinate (m) across the sleeve for the angle th (0 at the panel centre, +-C/2 at the seam)."""
    fr = ((th - SEAM_TH) / (2 * pi)) % 1.0
    return (fr - 0.5) * sleeve_circ(s)


def _ridge(x, p=2.2):
    return (0.5 + 0.5 * cos(x)) ** p


def _vfold(x, p=0.85):
    """Cloth fold profile: rounded crest, sharp crease (zero mean, range about -0.62 .. +0.38)."""
    return abs(sin(x / 2.0)) ** p - 0.62


def sleeve_fold(th, s, ph):
    """Cloth fold height (m, along the outward normal) at angle th and distance s; ph = random phases.
    Returns (height, normalised fold value: > 0 on ridges, < 0 in valleys)."""
    # pleats where the cloth is gathered into the cuff band: narrow tubes that die out along the forearm
    a1 = 0.0058 * smoothstep(CUFF_END - 0.001, CUFF_END + 0.008, s) * exp(-max(0.0, s - 0.104) / 0.046)
    pl = (_ridge(9 * th + 1.3 * sin(2 * th + ph[0]) + ph[1] + 14.0 * s, 1.7) - 0.41) * \
        (0.55 + 0.45 * sin(3 * th + ph[2]))
    # long drape folds spiralling along the forearm (three around the arm, ~7 cm apart) ...
    a2 = 0.0100 * smoothstep(0.100, 0.150, s) * (1.0 - 0.40 * smoothstep(0.290, 0.360, s))
    w1 = 1.6 * sin(1.0 * th + 9.0 * s + ph[5]) + 0.7 * sin(2.0 * th - 23.0 * s + ph[6])
    md = _vfold(3 * th + 60.0 * s + w1 + ph[3]) * (0.72 + 0.28 * sin(th + 13.0 * s + ph[4]))
    # ... crossed by a finer family that fades in and out
    a2b = 0.0042 * smoothstep(0.100, 0.140, s)
    m2 = smoothstep(-0.2, 0.7, sin(2 * th - 19.0 * s + ph[7]))
    md2 = _vfold(5 * th - 92.0 * s + 1.2 * sin(2.3 * th + ph[8]) + ph[9]) * m2
    # compression rings toward the elbow, deeper on the inner side of the joint
    a3 = 0.0080 * smoothstep(0.255, 0.335, s)
    x3 = 2 * pi * s / 0.0290 + 1.5 * sin(th - 4.4) + 0.8 * sin(2 * th + ph[10])
    el = (_ridge(x3, 1.5) - 0.43 - 0.35 * (_ridge(x3 + pi, 6.0) - 0.23)) * (0.60 + 0.40 * cos(th - 4.712))
    # slack of the cloth on the back / little-finger side
    bag = 0.0090 * smoothstep(0.112, 0.220, s) * (0.5 + 0.5 * cos(th - 0.785))
    # stacked wrinkles of a sleeve pushed toward the wrist: short rings every ~2.6 cm that break the outline
    a4 = 0.0038 * smoothstep(0.098, 0.128, s) * (1.0 - smoothstep(0.235, 0.300, s))
    st = _vfold(2 * pi * s / 0.0260 + 1.5 * sin(2 * th + ph[11]) + 0.9 * sin(th + ph[12]), 0.8) * \
        (0.50 + 0.50 * sin(th + 2.0 * sin(7.0 * s) + ph[13]))
    h = a1 * pl + a2 * md + a2b * md2 + a3 * el + a4 * st
    return h + bag, h / 0.0044


def sleeve(name='Sleeve'):
    """Combat-shirt sleeve over an anatomical forearm (rigid on 'forearm'): cuff band with a rolled hem and its
    lining, gathered pleats behind the band, twist folds along the forearm and compression rings at the elbow,
    all in geometry. It is unwrapped as ONE flat cloth panel split at the sewing seam: 'UVMap' (atlas island)
    and 'cloth' (the same panel in metres, read by the shader so weave, print and stitching follow the cloth).
    Vertex attributes: fold (ridge > 0 / valley < 0), seamd (distance to the seam in metres)."""
    bm = bmesh.new()
    n = SLEEVE_N
    fl = bm.verts.layers.float.new('fold')
    sdl = bm.verts.layers.float.new('seamd')
    uvl = bm.loops.layers.uv.new('UVMap')
    cll = bm.loops.layers.uv.new('cloth')
    rnd = random.Random(42)
    ph = [rnd.random() * 2 * pi for _ in range(14)]
    ss = [0.0570, 0.0583, 0.0602, 0.0640, 0.0700, 0.0770, 0.0840, 0.0900, 0.0938, 0.0960, 0.0982, 0.1008,
          0.1040]
    while ss[-1] < SLEEVE_S1 - 0.0055:
        ss.append(ss[-1] + 0.0038)
    ss.append(SLEEVE_S1)
    uvs = {}

    def vert(th_i, s, h, fo, cv=None):
        th = SEAM_TH + 2 * pi * th_i / n
        v = bm.verts.new(sleeve_point(th, s, h))
        v[fl] = fo
        C = sleeve_circ(s)
        v[sdl] = min(th_i, n - th_i) / n * C
        uvs[v] = (C, s if cv is None else cv)
        return v

    rows = []
    for s in ss:
        band = BAND_T * (1.0 - smoothstep(CUFF_END - 0.0012, CUFF_END + 0.0012, s))
        hem = 0.0006 * (1.0 - smoothstep(0.0575, 0.0600, s))
        row = []
        for m in range(n):
            h, fo = sleeve_fold(SEAM_TH + 2 * pi * m / n, s, ph)
            row.append(vert(m, s, h + band + hem, fo))
        rows.append(row)
    lining = []
    for s, cv in ((0.0570, 0.0545), (0.0640, 0.0475), (0.0760, 0.0355)):
        lining.append([vert(m, s, -0.0022, -0.5, cv) for m in range(n)])

    def face(vs, cols):
        f = bm.faces.new(vs)
        for lp, c in zip(f.loops, cols):
            C, cv = uvs[lp.vert]
            uv = ((c / n - 0.5) * C, cv)
            lp[uvl].uv = uv
            lp[cll].uv = uv
        return f

    for r in range(len(rows) - 1):
        for m in range(n):
            q = (m + 1) % n
            face((rows[r][m], rows[r][q], rows[r + 1][q], rows[r + 1][m]), (m, m + 1, m + 1, m))
    for r in range(len(lining) - 1):
        for m in range(n):
            q = (m + 1) % n
            face((lining[r][m], lining[r + 1][m], lining[r + 1][q], lining[r][q]), (m, m, m + 1, m + 1))
    for m in range(n):
        q = (m + 1) % n
        face((rows[0][m], lining[0][m], lining[0][q], rows[0][q]), (m, m, m + 1, m + 1))
    c = sum((v.co for v in rows[-1]), Vector()) / n
    cvt = bm.verts.new(c + Vector((0, -0.012, 0)))
    cvt[fl] = 0.0
    cvt[sdl] = 0.05
    for m in range(n):
        q = (m + 1) % n
        f = bm.faces.new((rows[-1][m], rows[-1][q], cvt))
        C = sleeve_circ(SLEEVE_S1)
        for lp, uv in zip(f.loops, (((m / n - 0.5) * C, SLEEVE_S1), (((m + 1) / n - 0.5) * C, SLEEVE_S1),
                                    (((m + 0.5) / n - 0.5) * C, SLEEVE_S1 + 0.012))):
            lp[uvl].uv = uv
            lp[cll].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = L.obj_from_bm(name, bm, F('camo'))
    ob.data.shade_smooth()
    return ob


def sleeve_tab():
    """Velcro adjustment tab sewn on the cuff band (rigid on 'forearm'): a webbing strap with a rounded free end
    lying on a loop-velcro panel (the panel itself is in the texture)."""
    s0, s1 = 0.0668, 0.0872
    half = 0.56                                   # half angle of the tab around the wrist (rad): ~3.9 cm long
    nu, nv = 14, 6
    top, bot = [], []
    for jv in range(nv + 1):
        v = jv / nv
        rt, rb = [], []
        for iu in range(nu + 1):
            u = iu / nu
            vv = v
            if u > 0.78:                          # rounded free end
                k = sqrt(max(0.0, 1.0 - ((u - 0.78) / 0.22) ** 2))
                vv = 0.5 + (v - 0.5) * max(0.12, k)
            s = lerp(s0, s1, vv)
            th = TAB_TH + lerp(-half, half, u)
            e = min(u * 2 * half * 0.034, (1 - u) * 2 * half * 0.034, vv * (s1 - s0), (1 - vv) * (s1 - s0))
            rise = smoothstep(0.0, 0.0018, e)
            rt.append(sleeve_point(th, s, BAND_T + 0.0009 + 0.0013 * rise))
            rb.append(sleeve_point(th, s, BAND_T - 0.0004))
        top.append(rt)
        bot.append(rb)
    tab = _shell_from_grid('stab', top, bot, F('tabweb'))
    return [(tab, 'forearm')]


def bracelet():
    """Paracord bracelet with a side-release buckle on the right wrist (over the glove cuff)."""
    pts = []
    n = 36
    for m in range(n):
        an = 2 * pi * m / n
        pts.append(Vector((0.0368 * cos(an), -0.0330 + 0.0005 * sin(3 * an), 0.0298 * sin(an) + 0.0012)))
    b = L.sweep('bracelet', pts, 0.0034, segs=8, mat=F('paracord'), closed_path=True, cap=False)
    b.data.shade_smooth()
    buckle = L.box('buckle', (0.0095, 0.0125, 0.0040), (0.0, -0.0330, -0.0300), mat=F('poly_black'))
    L.bevel(buckle, 0.0010, 2)
    return [(b, 'forearm'), (buckle, 'forearm')]


WATCH_Y = -0.0780
WATCH_RX = 0.0368 + BAND_T + 0.0005       # strap rides on the sleeve cuff band (+ clearance)
WATCH_RZ = 0.0298 + BAND_T + 0.0005
WATCH_ZC = 0.0015


def watch():
    """Rugged digital watch (original design). Symmetric about x=0: it is NOT mirrored for the left arm,
    so its display reads correctly."""
    parts = []
    y = WATCH_Y
    rx, rz, zc = WATCH_RX, WATCH_RZ, WATCH_ZC
    z0 = zc + rz + 0.0016
    case_pts = L.fillet([(-0.0200, -0.0215), (0.0200, -0.0215), (0.0232, -0.0118), (0.0232, 0.0118),
                         (0.0200, 0.0215), (-0.0200, 0.0215), (-0.0232, 0.0118), (-0.0232, -0.0118)],
                        [0.004, 0.004, 0.003, 0.003, 0.004, 0.004, 0.003, 0.003], 2)
    case = L.extrude('w_case', case_pts, z0, z0 + 0.0108, 'Z', mat=F('watch_case'))
    L.transform(case, loc=(0, y, 0))
    scr = L.extrude('w_scr', L.rrect(0.0262, 0.0226, 0.003, 2), z0 + 0.0084, z0 + 0.0140, 'Z')
    L.transform(scr, loc=(0, y, 0))
    L.boolean(case, scr, solver='MANIFOLD')
    L.bevel(case, 0.0009, 1)
    parts.append((case, 'forearm'))
    glass = L.extrude('w_glass', L.rrect(0.0264, 0.0228, 0.003, 2), z0 + 0.0076, z0 + 0.0087, 'Z',
                      mat=F('watch_screen'))
    L.transform(glass, loc=(0, y, 0))
    parts.append((glass, 'forearm'))
    for sx in (-1, 1):
        for dy in (-0.0085, 0.0085):
            bt = L.cyl('w_btn', 0.0021, 0.0044, (sx * 0.0241, y + dy, z0 + 0.0055), 'X', segs=10,
                       mat=F('steel_bare'))
            parts.append((bt, 'forearm'))
    n = 40
    bm = bmesh.new()
    w = 0.0105
    th = 0.0024
    rr = []
    for (dy, d) in ((-w, 0.0), (w, 0.0), (w, th), (-w, th)):
        rr.append([bm.verts.new(Vector(((rx + d) * cos(2 * pi * m / n), y + dy,
                                        (rz + d) * sin(2 * pi * m / n) + zc))) for m in range(n)])
    for m in range(n):
        q = (m + 1) % n
        for a_, b_ in ((0, 1), (1, 2), (2, 3), (3, 0)):
            bm.faces.new((rr[a_][m], rr[a_][q], rr[b_][q], rr[b_][m]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    strap = L.obj_from_bm('w_strap', bm, F('watch_strap'))
    strap.data.shade_smooth()
    parts.append((strap, 'forearm'))
    return parts


GROUPS = ['hand', 'forearm'] + ['%s_0%d' % (f[0], s) for f in FINGERS for s in (1, 2, 3)] + \
         ['thumb_01', 'thumb_02', 'thumb_03']


def bind_rigid(ob, bone):
    for g in GROUPS:
        if g not in ob.vertex_groups:
            ob.vertex_groups.new(name=g)
    ob.vertex_groups[bone].add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')


# ----------------------------------------------------------------------------- finishes / shaders
# The gloves and the sleeve are the ones of the player's side: the colours follow the uniforms of the soldiers,
# measured on public/assets/characters/tex/uniform_<A|B>_color.webp (sleeve print tones and glove colour).
#   A: slate urban print, black gloves        B: arid print, brown gloves
# Both colourways share the geometry, the UVs, the normal map and the ORM: only the base colour is baked twice
# (public/assets/weapons/arms.glb = A, the side of the player today; arms_b.glb = B).
# Pairs are (base, worn); 'thread' is (on fabric, on suede); the tuples of 'camo' are linear RGB tints.
PALETTES = {
    'A': dict(
        glove=('#2b2c30', '#474a50'), glove_side='#1b1c1e', suede=('#3b3d42', '#4c4f55'), suede_soil='#232427',
        suede_patch=('#303236', '#242528'), glove_cuff='#202124', thread=('#737981', '#17181a'),
        tpr=('#1f2023', '#42454b'), webbing=('#27292d', '#43464c'), web_edge='#191a1c',
        tabweb=('#4a5058', '#676e77'), tab_edge='#343a40', tab_stitch='#2b2f35',
        paracord=('#3b424c', '#58606b'), cord_dark='#1f2329', logo='#878d95',
        camo=dict(tan='#575e66', sage='#4a5058', sand='#6c737b', brown='#40454b', dark='#32363b', fleck='#848b94',
                  patch='#4d535b', loop='#3c4147', lining='#666d75', thread='#31353a',
                  grid=(0.30, 0.33, 0.37), ridge=(0.32, 0.36, 0.40), soil=(0.22, 0.21, 0.19),
                  shade=(0.030, 0.032, 0.036)),
    ),
    'B': dict(
        glove=('#4a4134', '#665b4a'), glove_side='#2f2a22', suede=('#6f5c41', '#8a7352'), suede_soil='#3a3126',
        suede_patch=('#4d4030', '#33291f'), glove_cuff='#3a3329', thread=('#8d8062', '#2c2a24'),
        tpr=('#37322a', '#5a5346'), webbing=('#3d372c', '#595142'), web_edge='#2b271f',
        tabweb=('#6a5f47', '#857a60'), tab_edge='#4c4433', tab_stitch='#3f3829',
        paracord=('#5a503c', '#746851'), cord_dark='#2f2a20', logo='#a59a7f',
        camo=dict(tan='#807259', sage='#736750', sand='#948569', brown='#665844', dark='#54483a', fleck='#a69879',
                  patch='#6f634d', loop='#5b5040', lining='#8f8268', thread='#54493a',
                  grid=(0.50, 0.46, 0.36), ridge=(0.56, 0.51, 0.40), soil=(0.27, 0.22, 0.15),
                  shade=(0.040, 0.034, 0.026)),
    ),
}
DEFAULT_TEAM = 'A'
PAL = PALETTES[DEFAULT_TEAM]
_PAL_FINISH = {'glove': 'glove', 'tpr': 'tpr', 'webbing': 'webbing', 'tabweb': 'tabweb', 'paracord': 'paracord'}


def set_palette(team):
    """Switch the colourway: the finish table, the placeholders that already exist and what the *_extra shaders
    read (PAL). Call it before build_surfaces()."""
    global PAL
    PAL = PALETTES[team]
    pairs = {k: PAL[v] for k, v in _PAL_FINISH.items()}
    pairs['camo'] = (PAL['camo']['tan'], PAL['camo']['sand'])
    for key, (base, worn) in pairs.items():
        targets = [L.FINISH[key]] if key in L.FINISH else []
        targets += [q for n, q in L.FIN_REG.items() if n == 'F_' + key or n.startswith('F_' + key + '_')]
        for q in targets:
            q['base'] = hexcol(base)
            q['wear_col'] = hexcol(worn)
    for d in L.DECALS:
        if d['name'] == 'glove_logo':
            d['color'] = hexcol(PAL['logo'])


L.FINISH.update({
    'glove': surf(base=hexcol(PAL['glove'][0]), base_var=0.06, mottle=0.05, rough=0.84, rough_var=0.05, metal=0.0,
                  wear=0.30, wear_col=hexcol(PAL['glove'][1]), wear_metal=0.0, wear_rough=0.88, edge_lighten=1.0,
                  scratch=0.0, grime=0.55, grime_col=(0.022, 0.02, 0.016), dust=0.22, smudge=0.0,
                  grain_scale=2600, grain_h=0.000004),
    'tpr': surf(base=hexcol(PAL['tpr'][0]), base_var=0.05, mottle=0.04, rough=0.56, rough_var=0.06, metal=0.0,
                wear=0.40, wear_col=hexcol(PAL['tpr'][1]), wear_metal=0.0, wear_rough=0.48, edge_lighten=1.0,
                scratch=0.30, grime=0.5, dust=0.35, smudge=0.15, grain_scale=1800, grain_h=0.000010),
    'webbing': surf(base=hexcol(PAL['webbing'][0]), base_var=0.06, rough=0.85, metal=0.0, wear=0.2,
                    wear_col=hexcol(PAL['webbing'][1]), wear_metal=0.0, wear_rough=0.9, edge_lighten=1.0, scratch=0.0,
                    grime=0.5, dust=0.3, smudge=0.0, grain_scale=2000, grain_h=0.000004),
    'tabweb': surf(base=hexcol(PAL['tabweb'][0]), base_var=0.06, rough=0.84, metal=0.0, wear=0.25,
                   wear_col=hexcol(PAL['tabweb'][1]), wear_metal=0.0, wear_rough=0.9, edge_lighten=1.0, scratch=0.0,
                   grime=0.5, dust=0.3, smudge=0.0, grain_scale=2000, grain_h=0.000004),
    'camo': surf(base=hexcol(PAL['camo']['tan']), base_var=0.0, mottle=0.0, rough=0.86, rough_var=0.04, metal=0.0,
                 wear=0.0, wear_col=hexcol(PAL['camo']['sand']), wear_metal=0.0, wear_rough=0.9, edge_lighten=1.0,
                 scratch=0.0, grime=0.0, dust=0.0, smudge=0.0, grain_scale=2400, grain_h=0.000002),
    'paracord': surf(base=hexcol(PAL['paracord'][0]), base_var=0.06, rough=0.75, metal=0.0, wear=0.2,
                     wear_col=hexcol(PAL['paracord'][1]), wear_metal=0.0, edge_lighten=1.0, scratch=0.0, grime=0.5,
                     dust=0.2, smudge=0.0),
    'watch_case': surf(base=hexcol('#2b2c2d'), base_var=0.05, rough=0.50, metal=0.0, wear=0.45,
                       wear_col=hexcol('#4a4b4c'), wear_metal=0.0, wear_rough=0.35, edge_lighten=1.0,
                       scratch=0.45, grime=0.5, dust=0.2, smudge=0.35),
    'watch_screen': surf(base=hexcol('#7d8775'), base_var=0.03, rough=0.12, rough_var=0.03, metal=0.0,
                         wear=0.0, scratch=0.35, grime=0.2, dust=0.1, smudge=0.6, grain_h=0.0),
    'watch_strap': surf(base=hexcol('#1f1f1f'), base_var=0.05, rough=0.66, metal=0.0, wear=0.25,
                        wear_col=hexcol('#333333'), wear_metal=0.0, edge_lighten=1.0, scratch=0.2, grime=0.5,
                        dust=0.3, smudge=0.2),
})


def WS(period):
    """Wave-texture scale for a band period in metres (Blender: sin(20 * scale * x))."""
    return 0.314159 / period


def _attr(nb, name):
    nd = nb.n('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name=name)
    return nd.outputs['Fac']


def _line(nb, x, w):
    """1 where |x| < w (soft edge)."""
    return nb.inv(nb.smooth(w * 0.5, w, nb.absf(x)))


def _dashes(nb, coord, period, duty=0.55):
    fr = nb.math('FRACT', nb.div(coord, period))
    return nb.mul(nb.smooth(0.0, 0.12, fr), nb.inv(nb.smooth(duty - 0.12, duty, fr)))


def _ellipse(nb, P, c, r):
    """Signed distance (m, approximate) to an ellipse in the XY plane: centre c, radii r."""
    k = max(r)
    v = nb.vmath('MULTIPLY', nb.vmath('SUBTRACT', P, (c[0], c[1], 0.0)), (k / r[0], k / r[1], 0.0))
    return nb.sub(nb.vmath('LENGTH', v), k)


def glove_extra(nb, ch):
    """Tactical glove: stretch-knit back, mesh fourchettes between the fingers, synthetic-suede palm and
    fingertip caps, reinforcement patches, accordion flex zones over the finger joints, piped seams with
    contrast stitching and a neoprene cuff."""
    P = ch['P']
    x, y, z = nb.sep(P)
    ft = _attr(nb, 'ft')
    cuff = _attr(nb, 'cuff')
    fs = _attr(nb, 'fs')
    fc = _attr(nb, 'fc')
    jd = _attr(nb, 'jd')
    tp = _attr(nb, 'tp')
    # |fs| at the vertices of the subdivided cage: fingers 0 / 0.354 / 0.707 / 0.854 / 1, palm 0 / 0.5 / 1;
    # tp at the rings of the distal phalanx: 0 / 0.085 / 0.17 / 0.335 / 0.5 / 0.63 / 0.76 / 0.84 / 0.92
    isf = nb.smooth(-0.05, 0.02, ft)                      # on a finger / the thumb
    cuffm = nb.smooth(0.40, 0.60, cuff)
    body = nb.inv(cuffm)
    afs = nb.absf(fs)
    dors = nb.smooth(0.565, 0.615, fs)
    palmar = nb.smooth(0.565, 0.615, nb.mul(fs, -1.0))
    tip = nb.mul(nb.smooth(0.415, 0.445, tp), isf)
    leather = nb.mul(nb.mx(palmar, tip), body)
    fabric = nb.mul(nb.mul(dors, nb.inv(tip)), body)
    side = nb.mul(nb.inv(nb.mx(nb.mx(dors, palmar), tip)), body)
    onpalm = nb.mul(palmar, nb.inv(isf))
    # reinforcement patches on the palm: thumb crotch / thenar and the heel of the hand
    d1 = _ellipse(nb, P, (-0.020, 0.030), (0.026, 0.0345))
    d2 = _ellipse(nb, P, (0.017, 0.024), (0.0165, 0.0185))
    dpatch = nb.mn(d1, d2)
    patch = nb.mul(nb.inv(nb.smooth(-0.0005, 0.0005, dpatch)), onpalm)
    # seams (piping): fourchette borders, fingertip caps, cuff, patches, across the back of the hand
    seam_side = nb.mul(_line(nb, nb.sub(afs, 0.59), 0.040), nb.mul(body, nb.inv(tip)))
    seam_tip = nb.mul(_line(nb, nb.sub(tp, 0.43), 0.022), nb.mul(isf, nb.inv(palmar)))
    seam_cuff = _line(nb, nb.sub(cuff, 0.5), 0.10)
    seam_patch = nb.mul(_line(nb, dpatch, 0.0006), onpalm)
    backm = nb.mul(dors, nb.inv(isf))
    seam_back = nb.mul(_line(nb, nb.sub(y, nb.add(0.0500, nb.mul(nb.mul(x, x), 4.0))), 0.0006), nb.mul(backm, body))
    seam = nb.mx(nb.mx(nb.mx(seam_side, seam_tip), nb.mx(seam_cuff, seam_patch)), seam_back)
    # stitch rows beside the seams
    along = nb.add(y, nb.mul(x, -0.45))
    st_side = nb.mul(nb.mul(_line(nb, nb.sub(afs, 0.665), 0.020), nb.mul(body, nb.inv(tip))),
                     _dashes(nb, along, 0.0023))
    st_tip = nb.mul(nb.mul(_line(nb, nb.sub(tp, 0.372), 0.013), nb.mul(isf, nb.inv(palmar))),
                    _dashes(nb, nb.add(x, z), 0.0022))
    ang = nb.math('ARCTAN2', z, x)
    st_cuff = nb.mul(_line(nb, nb.sub(cuff, 0.30), 0.06), _dashes(nb, nb.mul(ang, 0.032), 0.0024))
    st_patch = nb.mul(nb.mul(_line(nb, nb.add(dpatch, 0.0019), 0.00040), onpalm),
                      _dashes(nb, nb.add(x, y), 0.0022))
    st_back = nb.mul(nb.mul(_line(nb, nb.sub(y, nb.add(0.0482, nb.mul(nb.mul(x, x), 4.0))), 0.00035),
                            nb.mul(backm, body)), _dashes(nb, x, 0.0023))
    stitch = nb.mx(nb.mx(nb.mx(st_side, st_tip), nb.mx(st_cuff, st_patch)), st_back)
    # accordion flex zones over the finger joints (back) and creases under them (palm side)
    ajd = nb.absf(jd)
    ribm = nb.mul(nb.mul(dors, isf), nb.mul(nb.inv(nb.smooth(0.0058, 0.0082, ajd)), nb.inv(tip)))
    rib = nb.madd(nb.math('SINE', nb.mul(jd, 2 * pi / 0.0033)), 0.5, 0.5)
    crease = nb.mul(_line(nb, jd, 0.0011), nb.mul(palmar, isf))
    # surface textures
    knit = nb.mul(nb.wave(P, WS(0.00078), wtype='BANDS', direction='X'),
                  nb.add(0.55, nb.mul(nb.wave(P, WS(0.00052), wtype='BANDS', direction='Y'), 0.45)))
    knit2 = nb.noise(P, 3000.0, 2.0, 0.6)
    mesh = nb.voronoi(nb.mapping(P, rot=(0, 0, 45)), 1250.0, feature='F1', metric='MANHATTAN')
    grain = nb.voronoi(P, 1500.0, feature='F1', rand=0.9)
    wr = nb.noise(nb.mapping(P, scale=(1.0, 3.5, 1.0)), 220.0, 3.0, 0.6, dist=0.4)
    wrinkles = nb.mul(nb.smooth(0.52, 0.66, wr), leather)
    neo = nb.voronoi(nb.mapping(P, rot=(0, 0, 45)), 900.0, feature='F1', metric='MANHATTAN')
    # colour
    col = ch['col']
    col = nb.mixc(nb.mul(nb.mul(nb.inv(knit), fabric), 0.22), col, (0.03, 0.032, 0.024))
    col = nb.mixc(side, col, hexcol(PAL['glove_side']))
    lea = nb.mixc(nb.noise(P, 60.0, 3.0, 0.6), hexcol(PAL['suede'][0]), hexcol(PAL['suede'][1]))
    soil = nb.smooth(0.46, 0.74, nb.noise(nb.vmath('ADD', P, (0.7, 0.2, 0.4)), 38.0, 4.0, 0.62))
    lea = nb.mixc(nb.mul(soil, 0.42), lea, hexcol(PAL['suede_soil']))
    lea = nb.mixc(patch, lea, nb.mixc(soil, hexcol(PAL['suede_patch'][0]), hexcol(PAL['suede_patch'][1])))
    col = nb.mixc(leather, col, lea)
    col = nb.mixc(cuffm, col, hexcol(PAL['glove_cuff']))
    between = nb.mul(nb.mul(isf, nb.smooth(0.30, 0.95, nb.absf(fc))), nb.inv(nb.smooth(0.80, 0.95, ft)))
    col = nb.mixc(nb.mul(between, 0.42), col, (0.012, 0.011, 0.009))      # grime where the fingers touch
    col = nb.mixc(nb.mul(nb.mul(ribm, nb.inv(rib)), 0.45), col, (0.015, 0.015, 0.012))
    col = nb.mixc(nb.mul(crease, 0.5), col, (0.02, 0.017, 0.013))
    col = nb.mixc(nb.mul(seam, 0.45), col, (0.016, 0.016, 0.014))
    thread = nb.mixc(leather, hexcol(PAL['thread'][0]), hexcol(PAL['thread'][1]))   # contrast thread on fabric, dark on suede
    col = nb.mixc(nb.mul(stitch, 0.85), col, thread)
    col = nb.mixc(nb.mul(wrinkles, 0.25), col, (0.03, 0.026, 0.02))
    # roughness
    rough = ch['rough']
    rough = nb.mixf(leather, rough, nb.add(0.60, nb.mul(grain, 0.14)))
    rough = nb.mixf(patch, rough, 0.88)
    rough = nb.mixf(side, rough, 0.90)
    rough = nb.mixf(cuffm, rough, 0.78)
    rough = nb.mixf(stitch, rough, 0.7)
    # height
    h = ch['height']
    h = nb.add(h, nb.mul(nb.mul(knit, fabric), 0.000042))
    h = nb.add(h, nb.mul(nb.mul(knit2, fabric), 0.000012))
    h = nb.sub(h, nb.mul(nb.mul(nb.inv(nb.smooth(0.0, 0.35, mesh)), side), 0.000050))
    h = nb.add(h, nb.mul(nb.mul(grain, leather), 0.000026))
    h = nb.sub(h, nb.mul(wrinkles, 0.00007))
    h = nb.sub(h, nb.mul(crease, 0.00030))
    h = nb.add(h, nb.mul(nb.mul(ribm, rib), 0.00030))
    h = nb.add(h, nb.mul(patch, 0.00030))
    h = nb.add(h, nb.mul(nb.mul(neo, cuffm), 0.00004))
    h = nb.add(h, nb.mul(nb.mul(seam, nb.inv(seam_patch)), 0.00028))       # piping stands proud
    h = nb.sub(h, nb.mul(seam_patch, 0.00020))
    h = nb.add(h, nb.mul(stitch, 0.00012))
    ch['col'], ch['rough'], ch['height'] = col, rough, h


def tpr_extra(nb, ch):
    P = ch['P']
    x, y, z = nb.sep(P)
    grooves = _line(nb, nb.sub(nb.math('FRACT', nb.div(nb.add(x, nb.mul(y, 0.25)), 0.0062)), 0.5), 0.06)
    tex = nb.noise(P, 2200.0, 2.0, 0.5)
    dots = nb.voronoi(P, 1100.0, feature='F1', rand=0.2)
    h = nb.sub(ch['height'], nb.mul(grooves, 0.00014))
    h = nb.add(h, nb.mul(tex, 0.000012))
    h = nb.add(h, nb.mul(nb.inv(nb.smooth(0.15, 0.45, dots)), 0.000030))
    ch['height'] = h
    ch['rough'] = nb.add(ch['rough'], nb.mul(grooves, 0.08))
    ch['col'] = nb.mixc(nb.mul(grooves, 0.5), ch['col'], (0.008, 0.008, 0.008))


def camo_extra(nb, ch):
    """Sleeve cloth, evaluated in the flat cloth-panel coordinates of the 'cloth' UV layer (metres), so nothing
    is stretched: an original blotch print at real scale (shapes of 1-8 cm) in the tones of the side's uniform
    (PAL['camo']), ripstop grid + plain weave,
    fine wrinkles, sun-faded ridges and soiled valleys from the geometric folds, cuff band with stitched hem and
    a loop-velcro panel, felled sewing seam and a stitched reinforcement patch toward the elbow."""
    uvn = nb.n('ShaderNodeUVMap')
    uvn.uv_map = 'cloth'
    cu, cv, _ = nb.sep(uvn.outputs['UV'])
    C = nb.comb(cu, cv, 0.0)
    fold = _attr(nb, 'fold')
    seamd = _attr(nb, 'seamd')
    outer = nb.smooth(0.0560, 0.0570, cv)                # 0 on the hem lining (inside of the cuff)
    ridge = nb.smooth(0.25, 1.10, fold)
    valley = nb.smooth(0.15, 0.90, nb.mul(fold, -1.0))
    # ---- printed pattern: thresholded noise layers on a warped domain
    warp = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.noise(C, 6.0, 2.0, 0.5, out='Color'), (0.5, 0.5, 0.5)),
                    scale=0.10)
    W = nb.mapping(nb.vmath('ADD', C, warp), scale=(0.80, 1.20, 1.0))

    def layer(off, scale, detail, thr, soft=0.006, rough=0.5):
        return nb.smooth(thr, thr + soft, nb.noise(nb.vmath('ADD', W, off), scale, detail, rough))
    sage = layer((0.0, 0.0, 0.0), 12.0, 2.5, 0.505)
    sand = layer((3.1, 1.7, 0.4), 17.0, 2.5, 0.590)
    brown = layer((7.3, 2.9, 5.1), 25.0, 3.0, 0.575)
    dark = nb.mul(layer((1.3, 8.9, 2.2), 44.0, 3.0, 0.600, rough=0.55),
                  layer((7.3, 2.9, 5.1), 25.0, 3.0, 0.50, soft=0.06))
    fleck = layer((4.4, 0.3, 9.9), 125.0, 2.0, 0.665, soft=0.010)
    col = nb.mixc(sage, hexcol(PAL['camo']['tan']), hexcol(PAL['camo']['sage']))
    col = nb.mixc(sand, col, hexcol(PAL['camo']['sand']))
    col = nb.mixc(brown, col, hexcol(PAL['camo']['brown']))
    col = nb.mixc(dark, col, hexcol(PAL['camo']['dark']))
    col = nb.mixc(fleck, col, hexcol(PAL['camo']['fleck']))
    # ---- elbow reinforcement patch (rounded box in cloth space) and loop-velcro panel on the cuff band
    cup = cloth_u(PATCH_TH, 0.30)
    r = 0.012
    qx = nb.add(nb.sub(nb.absf(nb.sub(cu, cup)), 0.052), r)
    qy = nb.add(nb.sub(nb.absf(nb.sub(cv, 0.345)), 0.105), r)
    qd = nb.sub(nb.add(nb.vmath('LENGTH', nb.comb(nb.mx(qx, 0.0), nb.mx(qy, 0.0), 0.0)),
                       nb.mn(nb.mx(qx, qy), 0.0)), r)
    patch = nb.inv(nb.smooth(-0.0004, 0.0004, qd))
    patch_st = nb.mul(nb.mx(_line(nb, nb.add(qd, 0.0020), 0.00030), _line(nb, nb.add(qd, 0.0046), 0.00030)),
                      _dashes(nb, nb.add(cu, cv), 0.0026))
    cut = cloth_u(TAB_TH, 0.077)
    pd = nb.mx(nb.sub(nb.absf(nb.sub(cu, cut)), 0.0345), nb.sub(nb.absf(nb.sub(cv, 0.0770)), 0.0128))
    loopv = nb.inv(nb.smooth(-0.0004, 0.0004, pd))
    loop_st = nb.mul(_line(nb, nb.add(pd, 0.0016), 0.00030), _dashes(nb, nb.add(cu, cv), 0.0024))
    col = nb.mixc(patch, col, hexcol(PAL['camo']['patch']))
    col = nb.mixc(loopv, col, hexcol(PAL['camo']['loop']))
    col = nb.mixc(nb.inv(outer), col, hexcol(PAL['camo']['lining']))
    # ---- weave: ripstop grid every 4.8 mm over a plain weave
    cell = 0.0048
    gu = _line(nb, nb.sub(nb.math('FRACT', nb.div(cu, cell)), 0.5), 0.055)
    gv = _line(nb, nb.sub(nb.math('FRACT', nb.div(cv, cell)), 0.5), 0.055)
    grid = nb.mul(nb.mx(gu, gv), nb.inv(nb.mx(patch, loopv)))
    weave = nb.mul(nb.wave(C, WS(0.00060), wtype='BANDS', direction='X'),
                   nb.wave(C, WS(0.00060), wtype='BANDS', direction='Y'))
    cord = nb.mul(nb.wave(C, WS(0.00095), wtype='BANDS', direction='X'),
                  nb.wave(C, WS(0.00095), wtype='BANDS', direction='Y'))
    fuzz = nb.noise(C, 4200.0, 1.0, 0.5)
    loops = nb.noise(C, 1700.0, 2.0, 0.7)
    wr = nb.noise(nb.mapping(C, scale=(0.45, 1.0, 1.0)), 85.0, 3.0, 0.62, dist=0.5)
    # ---- stitching: hem and band rows, the gathered band joint, the felled seam
    def row(c, w=0.00030):
        return _line(nb, nb.sub(cv, c), w)
    rows = nb.mx(nb.mx(row(0.0598), row(0.0622)), nb.mx(row(0.0925), row(0.0947)))
    band_st = nb.mul(nb.mul(rows, _dashes(nb, cu, 0.0026)), outer)
    joint = nb.mul(_line(nb, nb.sub(cv, CUFF_END), 0.0007), outer)
    seam = nb.mul(nb.inv(nb.smooth(0.0042, 0.0050, seamd)), outer)
    seam_st = nb.mul(nb.mul(nb.mx(_line(nb, nb.sub(seamd, 0.0014), 0.00030),
                                  _line(nb, nb.sub(seamd, 0.0040), 0.00030)), _dashes(nb, cv, 0.0026)), outer)
    stitch = nb.mx(nb.mx(band_st, seam_st), nb.mx(patch_st, loop_st))
    # ---- wear and dirt
    lowv = nb.noise(C, 5.0, 2.0, 0.5)
    val = nb.add(1.0, nb.mul(nb.sub(lowv, 0.5), 0.20))
    col = nb.mixc(1.0, col, nb.combc(val, val, val), blend='MULTIPLY')
    col = nb.mixc(nb.mul(grid, 0.10), col, PAL['camo']['grid'])
    col = nb.mixc(nb.mul(nb.inv(weave), 0.07), col, (0.05, 0.045, 0.035))
    col = nb.mixc(nb.mul(ridge, 0.26), col, PAL['camo']['ridge'])                 # sun-faded, abraded ridges
    col = nb.mixc(nb.mul(valley, 0.56), col, PAL['camo']['shade'])               # soiled valleys
    soilp = nb.smooth(0.52, 0.74, nb.noise(nb.vmath('ADD', C, (2.3, 5.1, 0.0)), 9.0, 4.0, 0.62))
    col = nb.mixc(nb.mul(soilp, 0.18), col, PAL['camo']['soil'])
    cav = ch['cavity']
    if isinstance(cav, bpy.types.NodeSocket):
        col = nb.mixc(nb.mul(nb.smooth(0.12, 0.60, cav), 0.30), col, PAL['camo']['shade'])
    col = nb.mixc(nb.mul(joint, 0.45), col, (0.03, 0.027, 0.02))
    col = nb.mixc(nb.mul(seam, 0.12), col, (0.03, 0.027, 0.02))
    col = nb.mixc(nb.mul(stitch, 0.85), col, hexcol(PAL['camo']['thread']))
    # ---- roughness
    rough = nb.add(ch['rough'], nb.mul(grid, 0.03))
    rough = nb.sub(rough, nb.mul(ridge, 0.05))
    rough = nb.mixf(patch, rough, 0.80)
    rough = nb.mixf(loopv, rough, 0.96)
    rough = nb.mixf(stitch, rough, 0.70)
    # ---- height
    h = ch['height']
    h = nb.add(h, nb.mul(grid, 0.000045))
    h = nb.add(h, nb.mul(nb.mul(weave, nb.inv(nb.mx(patch, loopv))), 0.000022))
    h = nb.add(h, nb.mul(nb.mul(cord, patch), 0.000045))
    h = nb.add(h, nb.mul(nb.sub(fuzz, 0.5), 0.000010))
    h = nb.add(h, nb.mul(nb.sub(wr, 0.5), nb.add(0.00010, nb.mul(valley, 0.00024))))
    h = nb.add(h, nb.mul(patch, 0.00045))
    h = nb.add(h, nb.mul(loopv, nb.add(0.00012, nb.mul(loops, 0.00016))))
    h = nb.add(h, nb.mul(seam, 0.00035))
    h = nb.sub(h, nb.mul(joint, 0.00030))
    h = nb.add(h, nb.mul(stitch, 0.00012))
    ch['col'], ch['rough'], ch['height'] = col, rough, h


def webbing_extra(nb, ch):
    P = ch['P']
    x, y, z = nb.sep(P)
    ang = nb.math('ARCTAN2', z, x)
    weave = nb.wave(nb.comb(nb.mul(ang, 0.034), y, 0.0), WS(0.0011), wtype='BANDS', direction='Y')
    hook = nb.noise(P, 2600.0, 2.0, 0.6)
    edge = nb.inv(_line(nb, nb.sub(y, -0.0505), 0.0094))
    ch['height'] = nb.add(ch['height'], nb.add(nb.mul(weave, 0.000040), nb.mul(hook, 0.000012)))
    ch['height'] = nb.add(ch['height'], nb.mul(edge, 0.00008))
    ch['col'] = nb.mixc(nb.mul(edge, 0.4), ch['col'], hexcol(PAL['web_edge']))
    ch['col'] = nb.mixc(nb.mul(nb.inv(weave), 0.25), ch['col'], (0.02, 0.021, 0.016))


def tab_extra(nb, ch):
    """Webbing of the sleeve cuff tab: ribs along the strap, bound edges, a stitched box at the sewn end."""
    P = ch['P']
    x, y, z = nb.sep(P)
    pol = nb.math('ARCTAN2', nb.sub(z, 0.0015), nb.mul(x, -1.0))
    a = nb.mul(nb.sub(pol, pi - TAB_TH), 0.0372)          # arc coordinate along the tab (m), 0 at its centre
    yc = -(0.0668 + 0.0872) / 2
    v = nb.sub(y, yc)
    ribs = nb.wave(P, WS(0.0012), wtype='BANDS', direction='Y')
    cross = nb.wave(nb.comb(a, 0.0, 0.0), WS(0.0006), wtype='BANDS', direction='X')
    edge = nb.smooth(0.0078, 0.0092, nb.absf(v))
    bx = nb.mx(nb.sub(nb.absf(nb.sub(a, 0.0085)), 0.0062), nb.sub(nb.absf(v), 0.0068))
    box = nb.mul(_line(nb, bx, 0.00035), _dashes(nb, nb.add(a, v), 0.0022))
    inbox = nb.inv(nb.smooth(-0.0004, 0.0, bx))
    d1 = nb.absf(nb.sub(nb.div(nb.sub(a, 0.0085), 0.0062), nb.div(v, 0.0068)))
    d2 = nb.absf(nb.add(nb.div(nb.sub(a, 0.0085), 0.0062), nb.div(v, 0.0068)))
    cross_st = nb.mul(nb.mul(nb.inv(nb.smooth(0.03, 0.07, nb.mn(d1, d2))), inbox), _dashes(nb, a, 0.0022))
    stitch = nb.mx(box, cross_st)
    h = ch['height']
    h = nb.add(h, nb.mul(ribs, 0.000050))
    h = nb.add(h, nb.mul(cross, 0.000014))
    h = nb.add(h, nb.mul(edge, 0.00010))
    h = nb.add(h, nb.mul(stitch, 0.00012))
    col = nb.mixc(nb.mul(nb.inv(ribs), 0.28), ch['col'], (0.035, 0.03, 0.022))
    col = nb.mixc(nb.mul(edge, 0.35), col, hexcol(PAL['tab_edge']))
    col = nb.mixc(nb.mul(stitch, 0.85), col, hexcol(PAL['tab_stitch']))
    ch['height'], ch['col'] = h, col


def paracord_extra(nb, ch):
    P = ch['P']
    x, y, z = nb.sep(P)
    ang = nb.math('ARCTAN2', z, x)
    k = nb.wave(nb.comb(nb.mul(ang, 0.037), y, 0.0), 380.0, wtype='BANDS', direction='DIAGONAL')
    k2 = nb.wave(nb.comb(nb.mul(ang, -0.037), y, 0.0), 380.0, wtype='BANDS', direction='DIAGONAL')
    side = nb.smooth(-0.001, 0.001, nb.sub(y, -0.0330))
    knots = nb.mixf(side, k, k2)
    fib = nb.wave(nb.mapping(P, rot=(0, 0, 20)), WS(0.0004), wtype='BANDS', direction='X')
    ch['height'] = nb.add(ch['height'], nb.add(nb.mul(knots, 0.00035), nb.mul(fib, 0.00001)))
    ch['col'] = nb.mixc(nb.mul(nb.smooth(0.3, 0.7, knots), 0.35), ch['col'], hexcol(PAL['cord_dark']))


def arm_extras():
    fns = {}
    for k in L.FIN_REG:
        for pre, fn in (('F_glove', glove_extra), ('F_tpr', tpr_extra), ('F_camo', camo_extra),
                        ('F_webbing', webbing_extra), ('F_tabweb', tab_extra), ('F_paracord', paracord_extra)):
            if k.startswith(pre):
                fns[k] = fn
    return fns


def arm_decals():
    D = os.path.join(ARMS_DIR, 'decals')
    ink = [16, 20, 14, 255]
    specs = [{'name': 'watch_lcd', 'w': 520, 'h': 448, 'bg': [0, 0, 0, 0], 'items': [
        {'t': 'text', 'text': '12:07', 'font': 'mono_bold', 'size': 150, 'xy': [250, 238], 'anchor': 'mm',
         'fill': ink},
        {'t': 'text', 'text': '58', 'font': 'mono_bold', 'size': 62, 'xy': [468, 262], 'anchor': 'mm',
         'fill': ink},
        {'t': 'text', 'text': 'MAR 22', 'font': 'mono_bold', 'size': 56, 'xy': [40, 92], 'anchor': 'lm',
         'fill': ink},
        {'t': 'text', 'text': 'BdB', 'font': 'sans_bold', 'size': 52, 'xy': [480, 92], 'anchor': 'rm',
         'fill': ink},
        {'t': 'rect', 'box': [40, 352, 480, 360], 'fill': [16, 20, 14, 200]},
        {'t': 'text', 'text': 'ALT  TMR  CMP', 'font': 'mono', 'size': 40, 'xy': [260, 396], 'anchor': 'mm',
         'fill': [16, 20, 14, 230]},
    ]}, {'name': 'glove_logo', 'w': 256, 'h': 256, 'bg': [0, 0, 0, 0], 'items': L.bull_logo_items(18, 14, 2.2)}]
    paths = L.render_decal_images(specs, D)
    zt = WATCH_ZC + WATCH_RZ + 0.0016 + 0.0087
    L.add_decal('watch_lcd', paths['watch_lcd'], (0, WATCH_Y, zt), (0, 0, 1), (-1, 0, 0), 0.0262, 0.0226,
                kind='paint', depth=0.0015)
    # heat-transfer brand mark on the back of the hand (a symmetric bull head: the left glove is a mirror)
    L.add_decal('glove_logo', paths['glove_logo'], (0.0010, 0.0345, 0.0200), (0, 0, 1), (0, 1, 0), 0.0190, 0.0190,
                kind='paint', depth=0.0140, color=hexcol(PAL['logo']))


# ----------------------------------------------------------------------------- asset build


def _arr(col, attr, n, t=np.float32):
    a = np.empty(n, t)
    col.foreach_get(attr, a)
    return a


def dump_geo(objs, glove):
    """Rest geometry for arms_hi.py: the glove two subdivision levels up plus the accessories, with UVs, bone weights
    and the shading attributes of the cage."""
    fine = L.duplicate(glove, 'GloveFine')
    for _ in range(3):
        m = fine.modifiers.new('sub', 'SUBSURF')
        m.levels = m.render_levels = 1
        m.uv_smooth = 'NONE'
        L.apply_all(fine)
    out = {}
    for o, k in [(fine, 'Glove')] + [(o, o.name) for o in objs if o.name not in ('Glove', 'Sleeve')]:
        me = o.data
        nv, nl, nf = len(me.vertices), len(me.loops), len(me.polygons)
        out[k + '.co'] = _arr(me.vertices, 'co', nv * 3).reshape(-1, 3)
        out[k + '.n'] = _arr(me.vertex_normals, 'vector', nv * 3).reshape(-1, 3)
        out[k + '.lv'] = _arr(me.loops, 'vertex_index', nl, np.int32)
        out[k + '.fs'] = _arr(me.polygons, 'loop_start', nf, np.int32)
        out[k + '.ft'] = _arr(me.polygons, 'loop_total', nf, np.int32)
        out[k + '.mi'] = _arr(me.polygons, 'material_index', nf, np.int32)
        out[k + '.UVMap'] = _arr(me.uv_layers['UVMap'].data, 'uv', nl * 2).reshape(-1, 2)
        w = np.zeros((nv, len(GROUPS)), np.float32)
        gi = [GROUPS.index(g.name) for g in o.vertex_groups]
        for v in me.vertices:
            for g in v.groups:
                w[v.index, gi[g.group]] = g.weight
        out[k + '.w'] = w
        for a in ('ft', 'cuff', 'fs', 'fc', 'jd', 'tp', 'gu', 'gv'):
            if a in me.attributes and me.attributes[a].domain == 'POINT':
                out[k + '.@' + a] = _arr(me.attributes[a].data, 'value', nv)
    L.delete(fine)
    os.makedirs(HI_DIR, exist_ok=True)
    np.savez(os.path.join(HI_DIR, 'geo.npz'), **out)


def run_hi(*args):
    """arms_hi.py runs with the system python3 (numpy + Pillow)"""
    env = dict(os.environ, BDB_ARMS_DIR=ARMS_DIR)
    env.setdefault('OMP_NUM_THREADS', '2')
    r = subprocess.run(['python3', '-W', 'ignore', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'arms_hi.py')]
                       + [str(a) for a in args], env=env)
    if r.returncode:
        raise RuntimeError('arms_hi.py %s failed' % ' '.join(map(str, args)))


GLOVE_TRIS, SLEEVE_TRIS = 11300, 13500


def decimate_hi():
    """The simulated glove and sleeve down to game density (weighted by the 'imp' map); UVs and bone weights follow."""
    for name, tris in (('glove', GLOVE_TRIS), ('sleeve', SLEEVE_TRIS)):
        d = np.load(os.path.join(HI_DIR, 'hi_%s.npz' % name))
        me = bpy.data.meshes.new('hi_' + name)
        me.from_pydata(d['co'].tolist(), [], d['F'].tolist())
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', d['uv'].astype(np.float32).ravel())
        ob = bpy.data.objects.new('hi_' + name, me)
        L.link(ob)
        nb = d['w'].shape[1]
        for b in range(nb):
            g = ob.vertex_groups.new(name='b%d' % b)
            x = d['w'][:, b]
            for i in np.flatnonzero(x > 1e-4):
                g.add([int(i)], float(x[i]), 'REPLACE')
        g = ob.vertex_groups.new(name='imp')
        q = np.round(d['imp'] * 40).astype(int)
        for k in np.unique(q):
            g.add(np.flatnonzero(q == k).tolist(), max(k / 40, 0.001), 'REPLACE')
        m = ob.modifiers.new('d', 'DECIMATE')
        m.decimate_type = 'COLLAPSE'
        m.ratio = tris / sum(len(p.vertices) - 2 for p in me.polygons)
        m.use_collapse_triangulate = True
        m.vertex_group, m.vertex_group_factor, m.invert_vertex_group = 'imp', float(d['fac']), True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier='d')
        me = ob.data
        nv, nl = len(me.vertices), len(me.loops)
        w = np.zeros((nv, nb), np.float32)
        for v in me.vertices:
            for g in v.groups:
                if g.group < nb:
                    w[v.index, g.group] = g.weight
        np.savez(os.path.join(HI_DIR, 'lo_%s.npz' % name), co=_arr(me.vertices, 'co', nv * 3).reshape(-1, 3), w=w,
                 uv=_arr(me.uv_layers[0].data, 'uv', nl * 2).reshape(-1, 2), lv=_arr(me.loops, 'vertex_index', nl, np.int32))
        L.log('%s decimated to %d tris' % (name, len(me.polygons)))
        L.delete(ob)
    os.remove(os.path.join(HI_DIR, 'hi_sleeve.npz'))


def rest_mesh(R, k, name, mat):
    """ArmR_rest / ArmL_rest from rest.npz (same vertex order: deform_apply relies on it)"""
    co, lv, sid, w = R[k + '_co'], R[k + '_lv'].reshape(-1, 3), R[k + '_sid'].reshape(-1, 3), R[k + '_w']
    me = bpy.data.meshes.new(name)
    me.from_pydata(co.tolist(), [], lv.tolist())
    if len(me.polygons) != len(lv):
        raise RuntimeError('%s: %d faces of %d' % (name, len(me.polygons), len(lv)))
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', R[k + '_uv'].astype(np.float32).ravel())
    me.materials.append(mat)
    me.shade_smooth()
    seen = {}
    for f in range(len(lv)):                                  # hard edge = the smoothing group changes across it
        for c in range(3):
            a, b = int(lv[f, c]), int(lv[f, (c + 1) % 3])
            s = (int(sid[f, c]), int(sid[f, (c + 1) % 3]))
            seen.setdefault((min(a, b), max(a, b)), set()).add(s if a < b else s[::-1])
    sharp = np.zeros(len(me.edges), bool)
    ev = _arr(me.edges, 'vertices', len(me.edges) * 2, np.int32).reshape(-1, 2)
    for i, (a, b) in enumerate(ev.tolist()):
        sharp[i] = len(seen.get((min(a, b), max(a, b)), ())) > 1
    me.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE').data.foreach_set('value', sharp)
    ob = bpy.data.objects.new(name, me)
    L.link(ob)
    for b, n in enumerate(GROUPS):
        g = ob.vertex_groups.new(name=n)
        for i in np.flatnonzero(w[:, b] > 1e-5):
            g.add([int(i)], float(w[i, b]), 'REPLACE')
    return ob


def bake_hardware(objs, brcj, wchj, res, quick):
    """Cycles bake of the whole old-style set (bake_*.png). Only the watch case, screen and buttons and the bracelet
    buckle are taken from it: arms_paint.py paints everything else."""
    L.setup_cycles(samples=16, denoise=False)
    for o in (brcj, wchj):
        o.location.x += 1.0
    L.bake_masks(objs, min(res, 2048), samples=48 if quick else 128)
    for o in (brcj, wchj):
        o.location.x -= 1.0
    slots = [(o, i, s.material.name) for o in objs for i, s in enumerate(o.material_slots)
             if s.material is not None and s.material.name in L.FIN_REG]
    set_palette(DEFAULT_TEAM)
    L.build_surfaces(objs, extra_fns=arm_extras())
    spp = 2 if L.on_cpu() else 4
    L.bake_channels(objs, res, TEX_DIR, 'bake', samples=spp)
    for team in sorted(PALETTES):                     # the other colourway: only the base colour changes
        if team == DEFAULT_TEAM:
            continue
        set_palette(team)
        for o, i, name in slots:
            o.material_slots[i].material = bpy.data.materials[name]
        L.build_surfaces(objs, extra_fns=arm_extras())
        L.bake_color(objs, res, TEX_DIR, 'bake_%s' % team.lower(), samples=spp)
    set_palette(DEFAULT_TEAM)


def build_arms_asset(quick=False, res=4096, preview=False, bake=False, sim=False, swap=None, publish=True, out=None):
    """Cages and UVs (Blender) -> cloth and wrinkles (arms_hi.py sim) -> decimation (Blender) -> textures and rest mesh
    (arms_hi.py compose) -> arms.blend, arms.glb and arms_b.glb. The simulation and the hardware bake are reused when
    their files exist (sim=True / bake=True redo them). swap: weapon ids whose GLBs get the new arms."""
    L.reset_scene()
    t0 = time.time()
    glove = build_hand_cage('Glove')
    glove.data.materials.append(F('glove'))
    L.subsurf(glove, 1)
    glove.data.shade_smooth()
    if 'zone' not in glove.data.attributes or 'jd' not in glove.data.attributes:
        raise RuntimeError('subsurf dropped the shading attributes')
    rigid = knuckle_guard(glove) + finger_pads(glove) + cuff_strap()
    slv = sleeve()                                    # only its UV panel survives: the cloth comes from arms_hi.py
    rigid.append((slv, 'forearm'))
    rigid += sleeve_tab()
    brc, wch = bracelet(), watch()
    rigid += brc + wch
    for ob, bone in rigid:
        bind_rigid(ob, bone)
    g_list = [o for o, b in rigid if o.name.startswith(('kguard', 'fpad'))]
    s_list = [o for o, b in rigid if o.name.startswith(('strap', 'tab', 'stab'))]
    guard, strap = L.join(g_list, 'Guard'), L.join(s_list, 'Strap')
    brcj, wchj = L.join([o for o, b in brc], 'Bracelet'), L.join([o for o, b in wch], 'Watch')
    objs = [glove, guard, strap, slv, brcj, wchj]
    if preview:
        L.clay_preview(objs, os.path.join(ARMS_DIR, 'clay'), views=('34',), samples=32)
        return None
    arm_decals()
    if quick:
        res, publish = min(res, 1024), False
    # do not touch these numbers: every weapon GLB and the texture set share this layout
    weights = {'Glove': 1.22, 'Guard': 1.15, 'Strap': 1.0, 'Sleeve': 1.0, 'Bracelet': 0.85, 'Watch': 1.35}
    L.uv_atlas(objs, res=4096, weights=weights, margin_frac=8 / 2048.0, keep=('Sleeve',))
    dump_geo(objs, glove)
    if bake or not all(os.path.exists(os.path.join(TEX_DIR, 'bake_%s.png' % c)) for c in ('base', 'b_base', 'normal', 'orm')):
        bake_hardware(objs, brcj, wchj, res, quick)
    if sim or not all(os.path.exists(os.path.join(HI_DIR, f)) for f in ('manga.npy', 'manga.json', 'guante.npy')):
        run_hi('sim')
    run_hi('prep')
    decimate_hi()
    run_hi('compose', '--res', res)
    for d in list(L.DECALS):
        L.delete(d['empty'])
    L.DECALS.clear()
    # what the left hand of the pistol closes against: the plain cage, so that the solver does not depend on wrinkles
    contact = L.join([glove, guard, strap, slv, brcj], 'ArmR_contact')
    contact.data.materials.clear()
    for a in [a.name for a in contact.data.attributes if a.domain == 'POINT' and not a.is_internal and a.name != 'position']:
        contact.data.attributes.remove(contact.data.attributes[a])
    while contact.data.uv_layers:
        contact.data.uv_layers.remove(contact.data.uv_layers[0])
    for o in list(bpy.data.objects):
        if o != contact:
            bpy.data.objects.remove(o, do_unlink=True)
    contact.use_fake_user = True
    tex = {c: os.path.join(TEX_DIR, 'arms_%s.png' % c) for c in ('base', 'normal', 'orm')}
    variants = {'B': dict(tex, base=os.path.join(TEX_DIR, 'arms_b_base.png'))}
    mat = L.make_gltf_material('M_arms', tex)
    R = np.load(os.path.join(HI_DIR, 'rest.npz'))
    arm_r, arm_l = rest_mesh(R, 'R', 'ArmR_rest', mat), rest_mesh(R, 'L', 'ArmL_rest', mat)
    rig_r, rig_l = build_rig('Rig_R', mirror=False), build_rig('Rig_L', mirror=True)
    meta = {'tris_right': L.tri_count(arm_r), 'tris_left': L.tri_count(arm_l), 'tex': tex, 'res': res,
            'team': DEFAULT_TEAM, 'tex_variants': variants}
    bpy.ops.wm.save_as_mainfile(filepath=ARMS_BLEND)
    out = out or L.OUT_DIR
    if publish:
        # the shared texture set ships ONCE per side (arms.glb, arms_b.glb); the weapon files only carry an untextured M_arms
        run_hi('pack', '--a', out)
        glb = {t: os.path.join(out, f) for t, f in (('A', 'arms.glb'), ('B', 'arms_b.glb'))}
        meta['glb'], meta['glb_kb'] = glb['A'], round(os.path.getsize(glb['A']) / 1024, 1)
        meta['variants'] = {'B': {'tex': variants['B'], 'glb': glb['B'], 'glb_kb': round(os.path.getsize(glb['B']) / 1024, 1)}}
        if swap is not None:
            run_hi('swap', *([','.join(swap)] if swap else []), '--desde', L.OUT_DIR, '--a', out)
    with open(os.path.join(ARMS_DIR, 'arms_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    L.log('arms asset saved (%.1fs): R %d tris, L %d tris' % (time.time() - t0, meta['tris_right'], meta['tris_left']))
    return arm_r, arm_l, rig_r, rig_l


def flat_arms_materials():
    """In a weapon file M_arms is exported WITHOUT its textures: the 4K set lives once in arms.glb and the game
    (src/weapons/WeaponModels.js) puts it on every mesh whose material is called M_arms."""
    for m in bpy.data.materials:
        if m.name.split('.')[0] != 'M_arms' or m.get('bdb_flat'):
            continue
        nt = m.node_tree
        nt.nodes.clear()
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
        bsdf.inputs['Base Color'].default_value = (0.30, 0.27, 0.20, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.85
        bsdf.inputs['Metallic'].default_value = 0.0
        m['bdb_flat'] = True


# ----------------------------------------------------------------------------- pose solver
class Rig:
    """Pure-python forward kinematics mirroring Blender's pose evaluation (rotation-only pose)."""

    def __init__(self, arm_ob, side):
        self.ob = arm_ob
        self.side = side                       # +1 right, -1 left (mirrored)
        bones = arm_ob.data.bones
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.par = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.blen = {b.name: b.length for b in bones}
        self.rel = {}
        for b in bones:
            p = self.par[b.name]
            self.rel[b.name] = self.rest[b.name] if p is None else self.rest[p].inverted() @ self.rest[b.name]
        self.rot = {b.name: Matrix.Identity(4) for b in bones}
        self.base = Matrix.Identity(4)

    def mat(self, n):
        chain = []
        x = n
        while x is not None:
            chain.append(x)
            x = self.par[x]
        M = self.base
        for b in reversed(chain):
            M = M @ self.rel[b] @ self.rot[b]
        return M

    def point(self, n, t, off_z=0.0, off_x=0.0):
        return self.mat(n) @ Vector((off_x, t * self.blen[n], off_z))

    def set_flex(self, n, flex, abd=0.0, roll=0.0):
        R = Matrix.Rotation(-radians(flex), 4, 'X')
        if roll:
            R = R @ Matrix.Rotation(radians(roll) * self.side, 4, 'Y')
        if abd:
            R = Matrix.Rotation(radians(abd) * self.side, 4, 'Z') @ R
        self.rot[n] = R

    def apply(self):
        for n, R in self.rot.items():
            pb = self.ob.pose.bones[n]
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = R.to_quaternion()
        self.ob.matrix_world = self.base


def weapon_bvh(objs, include_arms=False):
    bpy.context.view_layer.update()
    verts, polys = [], []
    for o in objs:
        if o.type != 'MESH' or o.name in ('Lens', 'Reticle') or (o.name.startswith('Arm') and not include_arms):
            continue
        mw = o.matrix_world
        off = len(verts)
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[off + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def sdist(bvh, p):
    loc, nrm, idx, d = bvh.find_nearest(p, 0.2)
    if loc is None:
        return 0.2
    return d if (p - loc).dot(nrm) >= 0 else -d


def seg_radius(bone):
    f = bone.split('_')[0]
    if f == 'thumb':
        return THUMB_R * {'thumb_01': 1.0, 'thumb_02': 0.92, 'thumb_03': 0.86}[bone]
    return FRAD[f] * {'1': 0.98, '2': 0.90, '3': 0.86}[bone[-1]]


def seg_pen(rig, bvh, bone, squeeze=0.90, ts=(0.25, 0.5, 0.75, 1.0), skip=None, skip_r=0.0):
    """Penetration depth of a finger segment (0 = free)."""
    r = seg_radius(bone)
    pen = 0.0
    for t in ts:
        rr = r * (0.75 if (t >= 1.0 and bone.endswith('3')) else 1.0)
        p = rig.point(bone, t)
        if skip is not None and (p - skip).length < skip_r:
            continue
        sd = sdist(bvh, p)
        pen = max(pen, rr * squeeze - sd)
    return max(0.0, pen)


def curl_finger(rig, bvh, bones, maxang=(95, 100, 80), relax=(22, 30, 18), step=3.0, abd=0.0, log=None,
                refine=6, flags=None):
    angs = []
    for k, b in enumerate(bones):
        ab = abd if k == 0 else 0.0
        a0 = -6.0 if k == 0 else 0.0
        rig.set_flex(b, a0, ab)
        if seg_pen(rig, bvh, b) > 0:
            a = a0
            while a > -30 and seg_pen(rig, bvh, b) > 0:
                a -= 3.0
                rig.set_flex(b, a, ab)
            angs.append(a)
            if flags is not None:
                flags.append('neg')
            continue
        prev, hit, a = a0, None, a0
        while a <= maxang[k]:
            rig.set_flex(b, a, ab)
            if seg_pen(rig, bvh, b) > 0:
                hit = a
                break
            prev = a
            a += step
        if hit is None:
            a = min(relax[k], maxang[k])
            rig.set_flex(b, a, ab)
            angs.append(a)
            if flags is not None:
                flags.append('free')
            continue
        lo, hi = prev, hit
        for _ in range(refine):
            mid = (lo + hi) / 2
            rig.set_flex(b, mid, ab)
            if seg_pen(rig, bvh, b) > 0:
                hi = mid
            else:
                lo = mid
        rig.set_flex(b, lo, ab)
        angs.append(lo)
        if flags is not None:
            flags.append('hit')
    if log:
        L.log('  curl %-8s %s' % (bones[0][:-3], ' '.join('%5.1f' % a for a in angs)))
    return angs


def hand_frame(spec, phi, psi, off):
    """Frame for the grip search: spec['axis'] = grip axis (down), spec['front'] = forward perpendicular
    to it; phi rotates the back of the hand from +X toward the rear, psi tilts the knuckle line."""
    W = Vector(spec['axis']).normalized()
    U = Vector(spec['front']).normalized()
    Xr = U.cross(W).normalized() * -1.0          # right-hand side direction (≈ +X)
    back = (Xr * cos(radians(phi)) - U * sin(radians(phi))).normalized()
    fwd = (U * cos(radians(phi)) + Xr * sin(radians(phi))).normalized()
    if psi:
        R = Matrix.Rotation(radians(psi), 3, back)
        fwd = R @ fwd
    k = Vector(spec['center']) + W * off[0] + U * off[1] + Xr * off[2]
    return {'knuckle': tuple(k), 'fwd': tuple(fwd), 'back': tuple(back)}


def grip_cost(rig, bvh, spec, side, detail=False):
    pts = palm_points(side)
    for f in FINGERS:
        m = Vector(f[1])
        pts.append(Vector((m.x * side, m.y - 0.004, m.z - f[3] * 0.9)))      # MCP heads (palm side)
    sds = [sdist(bvh, rig.base @ p) for p in pts]
    pen = sum(max(0.0, -0.0010 - sd) for sd in sds)
    gap = max(0.0, min(sds) - 0.0020)
    fq = 0.0
    info = {}
    for name in spec.get('wrap', ('middle', 'ring', 'pinky')):
        bones = ['%s_0%d' % (name, k) for k in (1, 2, 3)]
        fl = []
        angs = curl_finger(rig, bvh, bones, step=5.0, refine=3, flags=fl,
                           abd=spec.get('spread', {}).get(name, 0.0))
        info[name] = (angs, fl)
        for k in range(3):
            if fl[k] == 'free':
                fq += 0.6 if k < 2 else 0.3
            elif fl[k] == 'neg':
                fq += 1.5
        fq += max(0.0, angs[0] - 85) / 30 + max(0.0, 15 - angs[0]) / 30
    cost = 400.0 * pen + 60.0 * gap + fq
    tgt = spec.get('index_target')
    if tgt is not None:
        mcp = rig.point('index_01', 0.0)
        d = (mcp - Vector(tgt)).length
        cost += max(0.0, d - 0.080) * 40 + max(0.0, 0.055 - d) * 40
    el = spec.get('elbow')
    if el is not None:
        wr = rig.base.translation
        fa = -(rig.base.to_3x3() @ Vector((0, 1, 0)))
        ang = degrees(fa.angle((Vector(el) - wr).normalized()))
        cost += max(0.0, ang - spec.get('wrist_free', 30.0)) / 25.0 * spec.get('elbow_w', 1.0)
    web = spec.get('web')
    if web is not None:
        wp = rig.base @ Vector((-0.030 * side, 0.066, -0.004))
        cost += (wp - Vector(web)).length * spec.get('web_w', 60.0)
    pt = spec.get('palm_target')
    if pt is not None:
        pc = rig.base @ Vector((PALM_C.x * side, PALM_C.y, PALM_C.z))
        cost += (pc - Vector(pt)).length * spec.get('palm_w', 30.0)
    if detail:
        return cost, dict(pen=pen, gap=gap, fq=fq, fingers=info)
    return cost


def search_grip(rig, bvh, spec, side):
    s = dict(spec['search'])
    if 'elbow' in spec and 'elbow' not in s:
        s['elbow'] = spec['elbow']
    best = None
    t0 = time.time()
    n = 0
    for phi in s['phi']:
        for psi in s.get('psi', [0.0]):
            for o0 in s['s']:
                for o1 in s['u']:
                    for o2 in s['x']:
                        fr = hand_frame(s, phi, psi, (o0, o1, o2))
                        place_hand(rig, fr)
                        c = grip_cost(rig, bvh, dict(s, **{k: spec[k] for k in ('spread',) if k in spec}), side)
                        n += 1
                        if best is None or c < best[0]:
                            best = (c, phi, psi, (o0, o1, o2), fr)
    c, phi, psi, off, fr = best
    # local refinement
    step = [s.get('dphi', 5.0), s.get('dpsi', 4.0), 0.003]
    for it in range(3):
        improved = True
        while improved:
            improved = False
            cand = []
            for dphi in (-step[0], step[0]):
                cand.append((phi + dphi, psi, off))
            for dpsi in (-step[1], step[1]):
                cand.append((phi, psi + dpsi, off))
            for k in range(3):
                for sg in (-1, 1):
                    o = list(off)
                    o[k] += sg * step[2]
                    cand.append((phi, psi, tuple(o)))
            for (ph, ps, of) in cand:
                fr2 = hand_frame(s, ph, ps, of)
                place_hand(rig, fr2)
                c2 = grip_cost(rig, bvh, s, side)
                n += 1
                if c2 < c - 1e-6:
                    c, phi, psi, off, fr = c2, ph, ps, of, fr2
                    improved = True
        step = [x / 2 for x in step]
    place_hand(rig, fr)
    c, det = grip_cost(rig, bvh, s, side, detail=True)
    L.log('  grip search: %d evals %.1fs  phi %.1f psi %.1f off %s  cost %.3f pen %.2fmm gap %.2fmm fq %.2f' %
          (n, time.time() - t0, phi, psi, tuple(round(x, 4) for x in off), c, det['pen'] * 1000,
           det['gap'] * 1000, det['fq']))
    return fr


def reach(rig, bvh, bones, target, pad_t=0.55, ranges=None, abd_range=(0, 0, 1), skip_r=0.009,
          reg=0.00002, log=None, roll_range=(0, 0, 1), surf_w=0.0):
    """Grid + refine search so that the pad of the last segment touches `target` without penetration.
    Parameters: three flexion angles, abduction and axial roll of the first segment."""
    target = Vector(target)
    ranges = ranges or [(-10, 80), (0, 105), (0, 80)]
    last = bones[-1]
    r_last = seg_radius(last)

    def setp(a, ab, ro):
        for k, b in enumerate(bones):
            rig.set_flex(b, a[k], ab if k == 0 else 0.0, ro if k == 0 else 0.0)

    def evaluate(a, ab, ro):
        setp(a, ab, ro)
        return (rig.point(last, pad_t, off_z=-r_last) - target).length

    def cost(a, ab, ro):
        d = evaluate(a, ab, ro)
        pen = sum(seg_pen(rig, bvh, b, skip=target, skip_r=skip_r) for b in bones)
        c = d + 4.0 * pen + reg * sum(x * x for x in a) / 100.0 + reg * ro * ro / 100.0
        if surf_w:       # keep the middle segment close to the surface (thumb lying along the receiver)
            sd = sdist(bvh, rig.point(bones[1], 0.6))
            c += surf_w * max(0.0, sd - seg_radius(bones[1]) - 0.002)
        return c, d, pen

    def lin(rg):
        return ([rg[0] + i * (rg[1] - rg[0]) / (rg[2] - 1) for i in range(rg[2])] if rg[2] > 1 else [rg[0]])

    abds, rolls = lin(abd_range), lin(roll_range)
    steps = [6.0, 6.0, 8.0]
    grids = []
    for k in range(3):
        lo, hi = ranges[k]
        grids.append([lo + i * steps[k] for i in range(int((hi - lo) / steps[k]) + 1)])
    cands = []
    for ro in rolls:
        for ab in abds:
            for a0 in grids[0]:
                for a1 in grids[1]:
                    for a2 in grids[2]:
                        cands.append((evaluate((a0, a1, a2), ab, ro), (a0, a1, a2), ab, ro))
    cands.sort(key=lambda c: c[0])
    best = None
    for d, a, ab, ro in cands[:200]:
        c = cost(a, ab, ro)
        if best is None or c[0] < best[0]:
            best = (c[0], list(a), ab, ro, c[1], c[2])
    stepr = 3.0
    for it in range(4):
        improved = True
        while improved:
            improved = False
            trial = []
            for k in range(3):
                for sgn in (-1, 1):
                    a = list(best[1])
                    a[k] = max(ranges[k][0], min(ranges[k][1], a[k] + sgn * stepr))
                    trial.append((a, best[2], best[3]))
            for sgn in (-1, 1):
                if abd_range[2] > 1:
                    trial.append((best[1], max(abd_range[0], min(abd_range[1], best[2] + sgn * stepr)), best[3]))
                if roll_range[2] > 1:
                    trial.append((best[1], best[2], max(roll_range[0], min(roll_range[1], best[3] + sgn * stepr))))
            for a, ab, ro in trial:
                c = cost(a, ab, ro)
                if c[0] < best[0] - 1e-7:
                    best = (c[0], list(a), ab, ro, c[1], c[2])
                    improved = True
        stepr /= 2
    evaluate(best[1], best[2], best[3])
    if log:
        L.log('  reach %-8s angles %s abd %.1f roll %.1f  dist %.1f mm  pen %.2f mm' %
              (bones[0][:-3], ' '.join('%5.1f' % a for a in best[1]), best[2], best[3], best[4] * 1000,
               best[5] * 1000))
    return best


def palm_points(side):
    pts = []
    for i in range(1, NX):
        for j in range(1, NY):
            p = palm_pos(i, j, 0) + Vector((0, 0, 0.0012))
            pts.append(Vector((p.x * side, p.y, p.z)))
    return pts


def place_hand(rig, spec):
    """Hand frame: fwd = wrist->knuckles, back = back-of-hand normal; palm centre placed at spec['palm']."""
    Y = Vector(spec['fwd']).normalized()
    Z = Vector(spec['back'])
    Z = (Z - Y * Z.dot(Y)).normalized()
    X = Y.cross(Z).normalized()
    R = Matrix((X, Y, Z)).transposed()
    M = R.to_4x4()
    if 'knuckle' in spec:      # anchor: middle-finger MCP joint
        mc = Vector(FINGERS[1][1])
        M.translation = Vector(spec['knuckle']) - R @ Vector((mc.x * rig.side, mc.y, mc.z))
    else:                      # anchor: palm contact centre
        pc = Vector((PALM_C.x * rig.side, PALM_C.y, PALM_C.z))
        M.translation = Vector(spec['palm']) - R @ pc
    rig.base = M


def approach(rig, bvh, side, gap=-0.0008, rng=(-0.03, 0.03)):
    n = rig.base.to_3x3() @ Vector((0, 0, -1))
    base0 = rig.base.copy()
    pts = palm_points(side)

    def msd(dl):
        B = Matrix.Translation(n * dl) @ base0
        return min(sdist(bvh, B @ p) for p in pts)
    lo, hi = rng
    if msd(lo) < gap:
        L.log('  approach: palm penetrates even when retracted')
        rig.base = Matrix.Translation(n * lo) @ base0
        return lo
    if msd(hi) > gap:
        rig.base = Matrix.Translation(n * hi) @ base0
        L.log('  approach: no contact within range')
        return hi
    for _ in range(24):
        mid = (lo + hi) / 2
        if msd(mid) > gap:
            lo = mid
        else:
            hi = mid
    rig.base = Matrix.Translation(n * lo) @ base0
    return lo


def aim_forearm(rig, elbow, max_bend=55.0):
    rig.rot['forearm'] = Matrix.Identity(4)
    Mf = rig.mat('forearm')
    head = Mf.translation
    cur = (Mf.to_3x3() @ Vector((0, 1, 0))).normalized()
    want = (Vector(elbow) - head).normalized()
    ang = cur.angle(want)
    if ang < 1e-4:
        return 0.0
    axis = cur.cross(want).normalized()
    ang = min(ang, radians(max_bend))
    Qw = Matrix.Rotation(ang, 3, axis)
    M3 = Mf.to_3x3().normalized()
    rig.rot['forearm'] = (M3.inverted() @ Qw @ M3).to_4x4()
    return degrees(ang)


def pose_hand(rig, bvh, spec, side):
    if 'search' in spec:
        fr = search_grip(rig, bvh, spec, side)
        spec = dict(spec, **fr)
    place_hand(rig, spec)
    if spec.get('approach', True):
        dl = approach(rig, bvh, side, gap=spec.get('gap', -0.0008), rng=tuple(spec.get('approach_rng', (-0.03, 0.03))))
        L.log('  palm approach %.1f mm' % (dl * 1000))
    wr = rig.base.translation
    L.log('  wrist %s  index MCP %s  pinky MCP %s' % (tuple(round(c, 4) for c in wr),
          tuple(round(c, 4) for c in rig.point('index_01', 0.0)), tuple(round(c, 4) for c in rig.point('pinky_01', 0.0))))
    fingers = spec.get('fingers', {})
    for f in FINGERS:
        name = f[0]
        bones = ['%s_0%d' % (name, k) for k in (1, 2, 3)]
        fs = fingers.get(name, 'curl')
        if isinstance(fs, dict) and fs.get('mode') == 'reach':
            reach(rig, bvh, bones, fs['target'], pad_t=fs.get('pad_t', 0.55), ranges=fs.get('ranges'),
                  abd_range=tuple(fs.get('abd', (0, 0, 1))), log=True)
        elif isinstance(fs, (list, tuple)):
            for k, b in enumerate(bones):
                rig.set_flex(b, fs[k], fs[3] if (k == 0 and len(fs) > 3) else 0.0)
        else:
            sp = spec.get('spread', {}).get(name, 0.0)
            curl_finger(rig, bvh, bones, abd=sp, maxang=spec.get('maxang', (95, 100, 80)),
                        relax=tuple(spec.get('relax', (22, 30, 18))), log=True)
    th = spec.get('thumb')
    tb = ['thumb_01', 'thumb_02', 'thumb_03']
    if isinstance(th, dict) and th.get('mode') == 'reach':
        reach(rig, bvh, tb, th['target'], pad_t=th.get('pad_t', 0.6),
              ranges=th.get('ranges', [(-30, 50), (-10, 70), (-5, 80)]),
              abd_range=tuple(th.get('abd', (-40, 40, 9))), roll_range=tuple(th.get('roll', (-75, 75, 11))),
              surf_w=th.get('surf_w', 2.0), log=True)
    elif isinstance(th, (list, tuple)):
        for k, b in enumerate(tb):
            rig.set_flex(b, th[k], th[3] if (k == 0 and len(th) > 3) else 0.0)
    else:
        curl_finger(rig, bvh, tb, maxang=(30, 60, 70), relax=(0, 15, 15), log=True)
    fv = lambda v: '(%.3f %.3f %.3f)' % tuple(v)
    L.log('  thumb CMC %s  MCP %s  IP %s  tip %s  web %s' % (
        fv(rig.point('thumb_01', 0.0)), fv(rig.point('thumb_02', 0.0)), fv(rig.point('thumb_03', 0.0)),
        fv(rig.point('thumb_03', 1.0)), fv(rig.base @ Vector((-0.030 * side, 0.066, -0.004)))))
    if 'elbow' in spec:
        a = aim_forearm(rig, spec['elbow'], spec.get('max_wrist', 55.0))
        L.log('  wrist bend %.1f deg' % a)


def append_arms(flat=True):
    names = ['ArmR_rest', 'ArmL_rest', 'ArmR_contact', 'Rig_R', 'Rig_L']
    with bpy.data.libraries.load(ARMS_BLEND, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    out = {}
    for o in dst.objects:
        L.link(o)
        out[o.name] = o
    if flat:
        flat_arms_materials()
    return out


def cage_apply(mesh, rig_ob):
    """Plain armature deformation, for the contact cage only"""
    bpy.context.view_layer.update()
    mesh.parent = None
    mesh.matrix_world = rig_ob.matrix_world.copy()
    m = mesh.modifiers.new('arm', 'ARMATURE')
    m.object = rig_ob
    m.use_vertex_groups = True
    m.use_deform_preserve_volume = True
    L.apply_all(mesh)
    mesh.data.transform(mesh.matrix_world)
    mesh.matrix_world = Matrix.Identity(4)


def deform_apply(mesh, rig_ob, key=None):
    """Bake the pose into the mesh with arms_hi.pose_mesh (dual quaternions, joint smoothing, knuckle guard fitted to the
    skin): the same function 'arms_hi.py swap' uses. key ('<weapon>/<Arm_x>') stores the pose for later swaps."""
    import arms_hi
    bpy.context.view_layer.update()
    Ms = [np.array(rig_ob.matrix_world @ rig_ob.pose.bones[n].matrix @ rig_ob.data.bones[n].matrix_local.inverted())
          for n in GROUPS]
    R = np.load(os.path.join(HI_DIR, 'rest.npz'))
    k = 'R' if mesh.name.startswith('ArmR') else 'L'
    if len(R[k + '_co']) != len(mesh.data.vertices):
        raise RuntimeError('arms.blend and hi/rest.npz do not match - run build_arms.py')
    mesh.parent = None
    mesh.matrix_world = Matrix.Identity(4)
    mesh.data.vertices.foreach_set('co', arms_hi.pose_mesh(R, k, Ms).astype(np.float32).ravel())
    mesh.data.update()
    mesh.vertex_groups.clear()
    if key:
        arms_hi.poses_guardar(key, Ms)
    return mesh


def attach_arms(wid, objs, pts, pose, flat=True):
    """objs: dict name->object (weapon parts, world space = weapon space), pts: named points (Vectors).
    pose: {'R': spec, 'L': spec} (see pose_hand). Returns the 'Arms' empty.
    flat: export M_arms without textures (they ship once, in arms.glb); False keeps them for look-dev renders."""
    t0 = time.time()
    if not os.path.exists(ARMS_BLEND):
        raise RuntimeError('arms asset missing - run build_arms.py first')
    A = append_arms(flat)
    bvh = weapon_bvh(list(objs.values()) if isinstance(objs, dict) else objs)
    out = {}
    for side_key, side, rest, rig_name, out_name in (('R', 1, 'ArmR_rest', 'Rig_R', 'Arm_R'),
                                                    ('L', -1, 'ArmL_rest', 'Rig_L', 'Arm_L')):
        if not pose.get(side_key):        # one-handed item (knife): drop the unused arm
            bpy.data.objects.remove(A[rest], do_unlink=True)
            continue
        L.log('pose %s hand' % side_key)
        rig = Rig(A[rig_name], side)
        if side_key == 'L' and pose['L'].get('contact_arm_R') and 'R' in out:
            # support hand wraps the shooting hand (pistol): collide with the posed right arm too
            parts = (list(objs.values()) if isinstance(objs, dict) else list(objs)) + [A['ArmR_contact']]
            bvh = weapon_bvh(parts, include_arms=True)
        pose_hand(rig, bvh, pose[side_key], side)
        if side_key == 'L' and pose['L'].get('move_lefthand', True):
            pc = rig.base @ Vector((PALM_C.x * side, PALM_C.y, PALM_C.z))
            pts['LeftHand'] = pc.copy()
            e = bpy.data.objects.get('LeftHand')
            if e is not None:
                M = e.matrix_world.copy()
                M.translation = pc
                e.matrix_world = M
            L.log('  LeftHand point moved to palm centre %s' % (tuple(round(c, 4) for c in pc),))
        rig.apply()
        if side_key == 'R':
            cage_apply(A['ArmR_contact'], A[rig_name])
        mesh = deform_apply(A[rest], A[rig_name], '%s/%s' % (wid, out_name))
        mesh.name = out_name
        mesh.data.name = out_name
        out[side_key] = mesh
        pen = 0
        vs = mesh.data.vertices
        for i in range(0, len(vs), 5):
            if sdist(bvh, vs[i].co) < -0.0015:
                pen += 1
        L.log('  %s: %d tris, sampled verts >1.5mm inside weapon: %d' % (out_name, L.tri_count(mesh), pen))
    for k in ('Rig_R', 'Rig_L', 'ArmR_contact'):
        bpy.data.objects.remove(A[k], do_unlink=True)
    if 'LeftHand' in pts and 'L' in out:
        L.set_origin(out['L'], pts['LeftHand'])
    arms = L.empty('Arms', (0, 0, 0), size=0.05)
    for k in ('R', 'L'):
        if k in out:
            L.parent_keep(out[k], arms)
    L.log('arms attached in %.1fs' % (time.time() - t0))
    return arms


def move_stored_pose(key, M):
    """Compose M (4x4, Blender axes) on top of a pose saved by deform_apply, for meshes moved after posing."""
    import arms_hi
    with open(arms_hi.POSES) as f:
        p = json.load(f)[key]
    arms_hi.poses_guardar(key, [np.array(M) @ np.array(p[n]) for n in arms_hi.HUESOS])


def pose_extra_arm(objs, spec, side_key='R', out_name='Arm_R_Bolt'):
    """Pose one more copy of an arm (a hand variant such as Arm_R_Bolt) against objs (weapon parts in world space).
    Returns (mesh in world space, palm centre). The copy shares the arms material/texture set already in the file."""
    names = ('ArmR_rest', 'Rig_R') if side_key == 'R' else ('ArmL_rest', 'Rig_L')
    with bpy.data.libraries.load(ARMS_BLEND, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    got = {}
    for o in dst.objects:
        L.link(o)
        got[o.name.split('.')[0]] = o
    flat_arms_materials()
    side = 1 if side_key == 'R' else -1
    bvh = weapon_bvh(objs)
    L.log('pose %s hand (variant %s)' % (side_key, out_name))
    rig = Rig(got[names[1]], side)
    pose_hand(rig, bvh, spec, side)
    palm = rig.base @ Vector((PALM_C.x * side, PALM_C.y, PALM_C.z))
    rig.apply()
    wid = sys._getframe(1).f_globals.get('WID')         # the weapon script that calls
    mesh = deform_apply(got[names[0]], got[names[1]], '%s/%s' % (wid, out_name) if wid else None)
    mesh.name = out_name
    mesh.data.name = out_name
    bpy.data.objects.remove(got[names[1]], do_unlink=True)
    for i, m in enumerate(mesh.data.materials):          # reuse M_arms (no duplicated textures in the GLB)
        if m is not None and '.' in m.name and m.name.rsplit('.', 1)[0] in bpy.data.materials:
            mesh.data.materials[i] = bpy.data.materials[m.name.rsplit('.', 1)[0]]
    vs = mesh.data.vertices
    pen = sum(1 for i in range(0, len(vs), 5) if sdist(bvh, vs[i].co) < -0.0015)
    L.log('  %s: %d tris, sampled verts >1.5mm inside weapon: %d' % (out_name, L.tri_count(mesh), pen))
    return mesh, palm


def mesh_elbow(ob, origin=(0.0, 0.0, 0.0)):
    """Same 'elbow' the game computes (WeaponModels.bakedArmRig): centroid of the vertices at >= 90 % of the
    largest distance from the node origin (palm), in world space."""
    o = Vector(origin)
    mw = ob.matrix_world
    pts = [mw @ v.co for v in ob.data.vertices]
    ds = [(p - o).length for p in pts]
    mx = max(ds)
    sel = [p for p, d in zip(pts, ds) if d >= 0.9 * mx]
    return sum(sel, Vector()) / len(sel)


def knuckle_palm(spec, side=1):
    """Palm contact centre that place_hand() gives for an explicit 'knuckle' / 'fwd' / 'back' frame (no posing)."""
    Y = Vector(spec['fwd']).normalized()
    Z = Vector(spec['back'])
    Z = (Z - Y * Z.dot(Y)).normalized()
    X = Y.cross(Z).normalized()
    R = Matrix((X, Y, Z)).transposed()
    mc = Vector(FINGERS[1][1])
    base_t = Vector(spec['knuckle']) - R @ Vector((mc.x * side, mc.y, mc.z))
    return base_t + R @ Vector((PALM_C.x * side, PALM_C.y, PALM_C.z))


def game_arm_rot(elbow, off, hip_rot=(0.0, 0.0, 0.0), gun_rot=(0.0, 0.0, 0.0), gun_pos=(0.0, 0.0, 0.0),
                 follow=0.45, anchor=0.55):
    """Rotation the game gives a baked arm about its palm (src/weapons/Viewmodel.js _poseArm with the elbow anchor
    of _elbowAnchors, hip pose, ads 0) when the palm is moved by `off` while the gun is turned by `gun_rot` and
    moved by `gun_pos` on top of the hip pose `hip_rot`.
    elbow: the arm's mesh elbow (WeaponModels.bakedArmRig) relative to its palm at rest; off: palm displacement;
    both in Blender axes, root space. Angles in degrees as in WeaponDefs (three.js Euler 'YXZ' on glTF axes, i.e.
    Blender Euler order 'ZXY'); gun_pos in glTF axes.
    Returns (Quaternion in Blender axes, the game's elbow target relative to the palm at rest, Blender axes)."""
    def gl(v):
        return Vector((v[0], v[2], -v[1]))

    def bl(v):
        return Vector((v[0], -v[2], v[1]))

    def eul(r):
        return Euler([radians(c) for c in r], 'ZXY').to_quaternion()
    e, o = gl(elbow), gl(off)
    qb = eul(hip_rot)
    qc = eul([h + g for h, g in zip(hip_rot, gun_rot)])
    anc = qc.inverted() @ ((qb @ e) - Vector(gun_pos))      # base-pose elbow seen from the turned gun
    te = e.lerp(anc, anchor) + o * follow
    q = (-e).normalized().rotation_difference((o - te).normalized())
    C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))          # Blender -> glTF axes
    return (C.transposed() @ q.to_matrix() @ C).to_quaternion(), bl(te)
