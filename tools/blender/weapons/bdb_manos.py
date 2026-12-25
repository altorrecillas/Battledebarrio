"""
bdb_manos.py - anatomical grip solver of the first-person hands (numpy only; Blender is used just for the distance grid).

The whole arm is solved at once: hand frame, wrist (flexion and deviation kept apart), forearm roll, elbow and shoulder,
four fingers and thumb. Every term is a residual of one least-squares problem (Levenberg-Marquardt, many starts in
parallel), so that nothing is fixed first and patched later:
  * the skin is the real glove mesh (about 600 of its vertices, skinned), against the signed distance of the weapon
  * contact: palm, finger pads and thumb pad rest on the surface; nothing goes inside
  * joints: natural angle + cost that grows with the distance to it, and a steep wall at the anatomical limit
  * cascade: from the index to the little finger each one closes a little more; neighbours stay together
  * arm: the elbow comes out of wrist flexion + deviation; the upper arm must reach it from the shoulder

Signs (both hands): flexion > 0 closes toward the palm (< 0 is extension); deviation > 0 is ulnar (toward the little
finger); supination > 0 turns the palm up (0 = thumb up).
"""
import hashlib
import os
import time

import numpy as np

NOMBRES = ('hand', 'forearm', 'index_01', 'index_02', 'index_03', 'middle_01', 'middle_02', 'middle_03', 'ring_01',
           'ring_02', 'ring_03', 'pinky_01', 'pinky_02', 'pinky_03', 'thumb_01', 'thumb_02', 'thumb_03')
PADRE = (-1, 0, 0, 2, 3, 0, 5, 6, 0, 8, 9, 0, 11, 12, 0, 14, 15)
DEDOS = ('index', 'middle', 'ring', 'pinky')
RADIO = np.array([.0102, .0106, .0100, .0088])          # same radii as bdb_arms.FINGERS
R_PULGAR = .0112
ANTEBRAZO = 0.27
NP = 29            # 0:3 position, 3:6 rotation, 6 flexion, 7 deviation, 8:24 fingers (MCP PIP DIP abd), 24:29 thumb
#                    thumb: CMC flexion, CMC abduction, CMC roll, MCP flexion, IP flexion
ESC = np.r_[[.01] * 3, [.15] * 3, [8., 5.], [10., 12., 9., 3.] * 4, [8., 8., 10., 10., 10.]]

# what a relaxed support hand looks like around a handguard. Any of it can be changed from the pose of a weapon.
NATURAL = {
    # joint: (natural, spread, min, max)
    'mcp': (45., 22., 21., 72.), 'pip': (45., 22., 15., 92.), 'dip': (24., 12., 6., 52.),
    'abd': (0., 3., -8., 8.),
    'pulgar': ((4., 12., -14., 30.), (0., 12., -28., 28.), (0., 14., -40., 40.), (16., 6., 4., 45.), (22., 7., 6., 55.)),
    'flex': (-12., 14., -33., 33.),          # wrist flexion (+) / extension (-)
    'flex_libre': 22.,                       # beyond this it costs a lot
    'desv': (0., 6., -17., 17.), 'desv_libre': 8.,
    'giro': (55., 35., -70., 92.),           # supination
    'cascada': (4., 5., 6.),                 # MCP / PIP / DIP: how much more each finger closes than the previous one
}
HOMBRO_L = (-0.30, -0.29, -0.02)             # weapon space, from the hip pose of the TORO-7
CODO_L = (-0.17, 0.00, -0.14)


# ------------------------------------------------------------------------------------------------ distance grid
def malla_dist(T, lo, hi, h=.002, cierre=.0042, cache=None, ejes_libres=(0, 2)):
    """signed distance (m) of the triangles T (n, 3, 3) on a grid. Slots and holes narrower than 2*cierre count as solid
    and so does what cannot be reached moving along `ejes_libres`: across the weapon by default, so that the inside of a
    handguard open at the front is solid too. Needs mathutils unless it is in the cache."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    clave = hashlib.sha1(np.round(T, 6).tobytes() + np.r_[lo, hi, h, cierre, ejes_libres, 3].tobytes()).hexdigest()[:16]
    f = os.path.join(cache, 'dist_%s.npz' % clave) if cache else None
    if f and os.path.exists(f):
        z = np.load(f)
        return dict(lo=z['lo'], h=float(z['h']), D=z['mm'].astype(np.float32) / 1e3, f=f)
    from mathutils.bvhtree import BVHTree
    t0 = time.time()
    m = ((T.max(1) > lo - .04) & (T.min(1) < hi + .04)).all(1)
    V = T[m].reshape(-1, 3)
    bvh = BVHTree.FromPolygons(V.tolist(), np.arange(len(V)).reshape(-1, 3).tolist())
    dist = lambda P: np.array([(bvh.find_nearest(p, .25)[3] or .25) for p in P.tolist()])
    n = np.ceil((hi - lo) / h).astype(int) + 1
    ejes = [lo[i] + h * np.arange(n[i]) for i in range(3)]
    # far from the surface a coarse grid is enough
    H = 4 * h
    N = np.ceil((hi - lo) / H).astype(int) + 2
    G = np.stack(np.meshgrid(*[lo[i] + H * np.arange(N[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    C = dict(lo=lo, h=H, D=dist(G).reshape(N).astype(np.float32))
    P = np.stack(np.meshgrid(*ejes, indexing='ij'), -1).reshape(-1, 3)
    U = muestra(C, P)[0]
    c = U < .016
    U[c] = dist(P[c])
    U = U.reshape(n)
    # outside = reachable by a ball of radius `cierre` that comes from the border
    libre = U > cierre
    fuera = np.zeros_like(libre)
    for a in ejes_libres:
        for b in (0, -1):
            s = [slice(None)] * 3
            s[a] = b
            fuera[tuple(s)] = libre[tuple(s)]
    while True:
        k = fuera.sum()
        for a in ejes_libres:                    # sweeps along the axes, both ways
            for d in (1, -1):
                L, F = np.moveaxis(libre, a, 0)[::d], np.moveaxis(fuera, a, 0)[::d]
                for i in range(1, len(F)):
                    F[i] |= F[i - 1] & L[i]
        if fuera.sum() == k:
            break
    # ... swollen back by the same radius
    tope = 13
    E = edt(fuera, h, tope)
    dentro = E > cierre + .25 * h
    prof = edt(~dentro, h, tope)                 # depth inside the solid, by voxels
    # U is exact but knows nothing of the closed slots: over them the distance to their lid (by voxels) takes over
    tapa = edt(dentro, h, tope)
    D = np.where(dentro, -np.where(U > prof, prof - .5 * h, np.maximum(U, prof - h)), np.where((U - tapa > h) & (tapa < 5 * h), tapa - .5 * h, U)).astype(np.float32)
    print('[manos] distance grid %s, %.1f s' % ('x'.join(map(str, n)), time.time() - t0), flush=True)
    if f:
        os.makedirs(cache, exist_ok=True)
        np.savez_compressed(f, lo=lo, h=h, mm=np.round(D * 1e3, 2).astype(np.float16))
    return dict(lo=lo, h=h, D=D, f=f)


def edt(m, h, tope):
    """distance to the nearest True voxel, up to `tope` voxels"""
    I = np.where(m, 0, 1e6).astype(np.float32)
    for a in range(3):
        A = np.moveaxis(I, a, 0)
        B = A.copy()
        for k in range(1, tope + 1):
            np.minimum(B[k:], A[:-k] + k * k, out=B[k:])
            np.minimum(B[:-k], A[k:] + k * k, out=B[:-k])
        I = np.moveaxis(B, 0, a)
    return np.sqrt(np.minimum(I, tope * tope)) * h


def muestra(g, P, grad=False):
    """trilinear value (and gradient) at P (..., 3)"""
    D, h = g['D'], g['h']
    n = np.array(D.shape)
    q = (P - g['lo']) / h
    q = np.clip(q, 0, n - 1.001)
    i = q.astype(np.int64)
    f = q - i
    k = (i[..., 0] * n[1] + i[..., 1]) * n[2] + i[..., 2]
    F = D.ravel()
    sx, sy = n[1] * n[2], n[2]
    c = [F[k + a * sx + b * sy + e] for a in (0, 1) for b in (0, 1) for e in (0, 1)]
    x, y, z = f[..., 0], f[..., 1], f[..., 2]
    c00, c01 = c[0] * (1 - z) + c[1] * z, c[2] * (1 - z) + c[3] * z
    c10, c11 = c[4] * (1 - z) + c[5] * z, c[6] * (1 - z) + c[7] * z
    c0, c1 = c00 * (1 - y) + c01 * y, c10 * (1 - y) + c11 * y
    v = c0 * (1 - x) + c1 * x
    if not grad:
        return v, None
    gx = (c1 - c0) / h
    gy = ((c01 - c00) * (1 - x) + (c11 - c10) * x) / h
    gz = (((c[1] - c[0]) * (1 - y) + (c[3] - c[2]) * y) * (1 - x) + ((c[5] - c[4]) * (1 - y) + (c[7] - c[6]) * y) * x) / h
    return v, np.stack([gx, gy, gz], -1)


# ------------------------------------------------------------------------------------------------ hand model
def rotv(v):
    """rotation vectors (..., 3) -> matrices"""
    t = np.linalg.norm(v, axis=-1)[..., None, None] + 1e-12
    k = v / t[..., 0]
    K = np.zeros(v.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 0] = -k[..., 2], k[..., 1], k[..., 2]
    K[..., 1, 2], K[..., 2, 0], K[..., 2, 1] = -k[..., 0], -k[..., 1], k[..., 0]
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)


def Rx(a):
    c, s, o, u = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
    return np.stack([u, o, o, o, c, -s, o, s, c], -1).reshape(a.shape + (3, 3))


def Ry(a):
    c, s, o, u = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
    return np.stack([c, o, s, o, u, o, -s, o, c], -1).reshape(a.shape + (3, 3))


def Rz(a):
    c, s, o, u = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
    return np.stack([c, -s, o, s, c, o, o, o, u], -1).reshape(a.shape + (3, 3))


class Mano:
    """bones and skin of one hand. lado: +1 right, -1 left"""

    def __init__(s, rest, largo, lado, piel, n=620, semilla=1):
        s.lado, s.rest, s.largo = lado, np.asarray(rest, float), np.asarray(largo, float)
        s.inv = np.linalg.inv(s.rest)
        s.rel = [s.rest[i] if p < 0 else s.inv[p] @ s.rest[i] for i, p in enumerate(PADRE)]
        k = 'R' if lado > 0 else 'L'
        co, w, pz = piel[k + '_co'].astype(float), piel[k + '_w'].astype(float), piel[k + '_pz']
        lv = piel[k + '_lv'].reshape(-1, 3)
        T = lv[pz[lv[:, 0]] == 0]
        N = np.zeros_like(co)
        f = np.cross(co[T[:, 1]] - co[T[:, 0]], co[T[:, 2]] - co[T[:, 0]])
        for c in range(3):
            np.add.at(N, T[:, c], f)
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-20
        hueso = w.argmax(1)
        loc = np.einsum('vij,vj->vi', s.inv[hueso][:, :3, :3], co) + s.inv[hueso][:, :3, 3]
        nz = np.einsum('vij,vj->vi', s.inv[hueso][:, :3, :3], N)[:, 2]
        # candidates: the glove without its cuff nor the back of the hand
        ok = (pz == 0) & (hueso != 1) & ((nz < .35) | (hueso >= 14)) & (co[:, 1] > .004)
        c = np.flatnonzero(ok)
        rng = np.random.default_rng(semilla)
        d, sel = np.full(len(c), 1e9), [rng.integers(len(c))]
        for _ in range(min(n, len(c)) - 1):      # farthest points
            d = np.minimum(d, ((co[c] - co[c[sel[-1]]]) ** 2).sum(1))
            sel.append(int(d.argmax()))
        v = c[sel]
        s.v, s.w, s.hueso = v, w[v] / w[v].sum(1, keepdims=True), hueso[v]
        s.P = np.c_[co[v], np.ones(len(v))]
        s.loc, s.nz = loc[v], nz[v]
        t = s.loc[:, 1] / s.largo[s.hueso]
        # pads: palm side of each segment (the tip pad is the front half of the last one)
        s.yema = np.array([(s.hueso == 4 + 3 * i) & (nz[v] < -.55) & (t > .25) & (t < .95) for i in range(5)])
        s.medio = np.array([(s.hueso == 3 + 3 * i) & (nz[v] < -.6) for i in range(5)])
        s.base = np.array([(s.hueso == 2 + 3 * i) & (nz[v] < -.6) for i in range(5)])
        s.palma = (s.hueso == 0) & (nz[v] < -.5)
        # thenar: the pad at the base of the thumb, toward the palm and the web
        s.tenar = ((s.hueso == 14) | (s.hueso == 15) & (t < .3)) & (nz[v] < .1)
        # sparse skinning: 3 strongest bones
        o = np.argsort(-s.w, 1)[:, :3]
        s.bi, s.bw = o, np.take_along_axis(s.w, o, 1)
        s.bw /= s.bw.sum(1, keepdims=True)
        s.bp = np.einsum('vkij,vj->vki', s.inv[o], s.P)       # position in each bone frame

    def huesos(s, q, T0):
        """q (B, NP), T0 (B, 4, 4) -> bone matrices (B, 17, 4, 4) in weapon space"""
        B = len(q)
        M = np.zeros((B, 17, 4, 4))
        base = np.zeros((B, 4, 4))
        base[:, 3, 3] = 1
        base[:, :3, :3] = rotv(q[:, 3:6]) @ T0[:, :3, :3]
        base[:, :3, 3] = T0[:, :3, 3] + q[:, :3]
        r = np.radians(q)
        L = s.lado
        rot = {1: s.giro_antebrazo(q)}
        for i in range(4):
            a = 8 + 4 * i
            rot[2 + 3 * i] = Rz(L * r[:, a + 3]) @ Rx(-r[:, a])
            rot[3 + 3 * i] = Rx(-r[:, a + 1])
            rot[4 + 3 * i] = Rx(-r[:, a + 2])
        rot[14] = Rz(L * r[:, 25]) @ Rx(-r[:, 24]) @ Ry(L * r[:, 26])
        rot[15] = Rx(-r[:, 27])
        rot[16] = Rx(-r[:, 28])
        for b, p in enumerate(PADRE):
            A = (base if p < 0 else M[:, p]) @ s.rel[b]
            if b in rot:
                A = A.copy()
                A[:, :3, :3] = A[:, :3, :3] @ rot[b]
            M[:, b] = A
        return base, M

    def u_antebrazo(s, q):
        """elbow -> wrist direction in the hand frame"""
        f, d = np.radians(q[:, 6]), np.radians(q[:, 7])
        return np.stack([-s.lado * np.sin(d), np.cos(d) * np.cos(f), np.cos(d) * np.sin(f)], -1)

    def giro_antebrazo(s, q):
        """local rotation of the forearm bone: the smallest one that points it at the elbow (the roll goes with the hand)"""
        A = s.rest[1][:3, :3]
        a = np.array([0, 1., 0])                               # rest: forearm along -Y of the hand
        b = s.u_antebrazo(q)
        v = np.cross(np.broadcast_to(a, b.shape), b)
        c = b @ a
        K = np.zeros(b.shape[:-1] + (3, 3))
        K[..., 0, 1], K[..., 0, 2], K[..., 1, 0] = -v[..., 2], v[..., 1], v[..., 2]
        K[..., 1, 2], K[..., 2, 0], K[..., 2, 1] = -v[..., 0], -v[..., 1], v[..., 0]
        R = np.eye(3) + K + K @ K / (1 + c)[..., None, None]
        return A.T @ R @ A

    def puntos(s, M):
        A = M[:, s.bi]                                         # (B, V, 3, 4, 4)
        return np.einsum('vk,bvkij,vkj->bvi', s.bw, A[..., :3, :], s.bp, optimize=True)

    def eje(s, M, b, t, x=0., z=0.):
        """point of the axis of bone b at t (0..1)"""
        return M[:, b, :3, 3] + M[:, b, :3, 1] * (t * s.largo[b]) + M[:, b, :3, 0] * x + M[:, b, :3, 2] * z


def angulo(a, b):
    return np.degrees(np.arccos(np.clip((a * b).sum(-1), -1, 1)))


def segseg(p1, q1, p2, q2):
    """distance between segments (batched, sampled on one of them: enough for fingers)"""
    d = q2 - p2
    L = (d * d).sum(-1)[..., None] + 1e-12
    best = None
    for t in (0., .25, .5, .75, 1.):
        a = p1 + (q1 - p1) * t
        u = np.clip(((a - p2) * d).sum(-1)[..., None] / L, 0, 1)
        e = np.linalg.norm(a - p2 - d * u, axis=-1)
        best = e if best is None else np.minimum(best, e)
    return best


def brazo(s, q, base, hombro, codo=None):
    """elbow, supination and upper arm length that follow from the wrist"""
    R = base[:, :3, :3]
    u = np.einsum('bij,bj->bi', R, s.u_antebrazo(q))
    W = base[:, :3, 3]
    E = W - ANTEBRAZO * u
    S = np.asarray(hombro, float)
    a = E - S
    n = np.cross(a, u)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    v = np.cross(n, u)
    p = -R[:, :, 2]
    p = p - u * (p * u).sum(1, keepdims=True)
    # neutral: the palm looks at the other arm (left hand: +n, right hand: -n); supinated, it looks to v (up)
    giro = np.degrees(np.arctan2((p * v).sum(1), -s.lado * (p * n).sum(1)))
    return E, u, giro, np.linalg.norm(a, axis=1)


# ------------------------------------------------------------------------------------------------ problem
class Agarre:
    def __init__(s, mano, g, spec, estorbo=None):
        s.m, s.g, s.o, s.g2 = mano, g, dict(spec), estorbo
        s.N = dict(NATURAL, **spec.get('natural', {}))
        s.hombro = np.array(spec.get('hombro', HOMBRO_L), float)
        s.codo = np.array(spec.get('codo', CODO_L), float)
        s.detalle = False

    def residuos(s, q, T0):
        m, N, o = s.m, s.N, s.o
        base, M = m.huesos(q, T0)
        R = []
        nom = []

        def pon(n, r, w=1.):
            r = r if r.ndim == 2 else r[:, None]
            R.append(r * w)
            nom.append((n, r.shape[1]))
        bis = lambda x: np.maximum(x, 0)
        P = m.puntos(M)
        d = muestra(s.g, P)[0] * 1e3                              # mm
        blando = o.get('blando', .7)                              # what leather and skin give in
        pon('penetra', bis(-blando - d), .9)
        if s.g2 is not None:                                      # the rest of the weapon: only gets in the way
            pon('estorbo', bis(-blando - muestra(s.g2, P)[0] * 1e3), .9 * o.get('estorbo_w', 1.))
        # ---- contact: the closest point of each pad (smooth minimum)
        def cerca(mask, k=1.2, tope=30.):
            e = np.minimum(d[:, mask], tope)
            w = np.exp(-(e - e.min(1, keepdims=True)) / k)
            return (w * e).sum(1) / w.sum(1)
        y = np.stack([cerca(m.yema[i]) for i in range(5)], 1)
        me = np.stack([cerca(m.medio[i]) for i in range(5)], 1)
        ba = np.stack([cerca(m.base[i]) for i in range(5)], 1)
        c = o.get('contacto', {})
        wy = np.array([c.get(n, 1.) for n in DEDOS + ('thumb',)])
        pon('yemas', np.tanh((y + .2) / 12) * 12 * wy, 1.1)
        pon('medios', np.tanh(bis(me - 1.0) / 14) * 14 * wy * np.array([1, 1, 1, .8, 1.6]), .30)
        pon('tenar', np.tanh(bis(cerca(m.tenar, 2.) - 1.) / 14) * 14, .5 * c.get('tenar', 1.))
        pon('bases', np.tanh(bis(ba[:, :4] - 2.5) / 14) * 14, .14 * c.get('bases', 1.))
        pon('palma', np.tanh((cerca(m.palma, 2.) + .2) / 14) * 14, 1.2 * c.get('palma', 1.))
        e = np.sort(d[:, m.palma], 1)
        pon('palma_ancha', bis(e[:, :int(m.palma.sum() * .35)].mean(1) - 1.5), .35 * c.get('palma', 1.))
        # ---- joints
        A = q[:, 8:24].reshape(-1, 4, 4)
        nat = o.get('dedos', {})
        pref = np.array([[nat.get(n, {}).get(k, N[k][0] + (N['cascada'][j] * (i - 1.5) if j < 3 else 0))
                          for j, k in enumerate(('mcp', 'pip', 'dip', 'abd'))] for i, n in enumerate(DEDOS)])
        sig = np.array([N[k][1] for k in ('mcp', 'pip', 'dip', 'abd')])
        lo, hi = np.array([N[k][2] for k in ('mcp', 'pip', 'dip', 'abd')]), np.array([N[k][3] for k in ('mcp', 'pip', 'dip', 'abd')])
        pon('dedos', ((A - pref) / sig).reshape(len(q), -1), .55)
        pon('limites', (bis(A - hi) + bis(lo - A)).reshape(len(q), -1), .8)
        pon('dip_pip', (A[:, :, 2] - .55 * A[:, :, 1]) / 11, .6)
        dA = A[:, 1:, :3] - A[:, :-1, :3]
        cw = np.array(o.get('cascada_w', (1., 1., 1.)))            # per pair: 0 frees the index (on a trigger)
        pon('cascada', ((dA - np.array(N['cascada'])) / np.array([7., 9., 9.]) * cw[:, None]).reshape(len(q), -1), .8)
        pon('orden', bis(-dA[:, :, :2].sum(2) + 1.) / 3 * cw, .8)
        t = q[:, 24:29]
        Tn = np.array(o.get('pulgar', N['pulgar']), float)
        pon('pulgar', (t - Tn[:, 0]) / Tn[:, 1], 1.2)
        pon('pulgar_lim', bis(t - Tn[:, 3]) + bis(Tn[:, 2] - t), .8)
        # ---- fingers together, without going through each other
        ej = lambda b, t: m.eje(M, b, t)
        for i in range(3):
            for k in range(3):
                a, b = 2 + 3 * i + k, 5 + 3 * i + k
                rr = (RADIO[i] + RADIO[i + 1]) * (.98 if k < 2 else .92)
                e = (segseg(ej(a, .3), ej(a, 1.), ej(b, .3), ej(b, 1.)) - rr) * 1e3
                pon('juntos', bis(-e - .3), .7)
                pon('separados', bis(e - 1.0), (.10, .22, .30)[k] * cw[i])
        for a in (15, 16):
            for b in (2, 3, 4):
                e = (segseg(ej(a, .1), ej(a, 1.), ej(b, 0.), ej(b, 1.)) - RADIO[0] - R_PULGAR * .95) * 1e3
                pon('pulgar_indice', bis(-e), .8)
        # ---- wrist and arm
        f, dv = q[:, 6], q[:, 7]
        pon('muneca', np.stack([(f - N['flex'][0]) / N['flex'][1], (dv - N['desv'][0]) / N['desv'][1]], 1), .8)
        pon('muneca_lim', np.stack([bis(abs(f) - N['flex_libre']) / 4, bis(abs(dv) - N['desv_libre']) / 3,
                                    bis(f - N['flex'][3]) + bis(N['flex'][2] - f), bis(dv - N['desv'][3]) + bis(N['desv'][2] - dv)], 1))
        E, u, giro, br = brazo(m, q, base, s.hombro)
        pon('giro', np.stack([(giro - N['giro'][0]) / N['giro'][1], (bis(giro - N['giro'][3]) + bis(N['giro'][2] - giro)) / 5], 1), .5)
        # the elbow target is a direction seen from the wrist (the real distance is always the forearm)
        w_ = base[:, :3, 3] - s.codo
        dE = angulo(u, w_ / np.linalg.norm(w_, axis=1, keepdims=True))
        pon('codo', bis(dE - o.get('codo_libre', 5.)) / 6., o.get('codo_w', 1.))
        pon('brazo', np.stack([bis(br - .335), bis(.25 - br)], 1) * 100, .35)
        # the sleeve must clear the weapon (magazine, trigger guard, right hand)
        for t_ in (.45, .7, .95):
            p = base[:, :3, 3] - u * (t_ * ANTEBRAZO)
            pon('manga', bis(o.get('manga_r', .046) * 1e3 - muestra(s.g2 or s.g, p)[0] * 1e3), .12)
        # ---- how the weapon is held
        pc = np.einsum('bij,j->bi', base[:, :3, :3], np.array([0, .050, -.0175])) + base[:, :3, 3]
        s.pc = pc
        if 'palma' in o:
            pon('sitio', (pc - np.array(o['palma'])) * 1e3 / np.array(o.get('palma_sigma', (12., 14., 14.))), 1.)
        n = -base[:, :3, 2]
        if 'normal' in o:                                          # where the palm looks
            pon('normal', angulo(n, unit(o['normal'])) / o.get('normal_sigma', 18.), 1.)
        if 'dir' in o:                                             # wrist -> knuckles
            pon('dir', angulo(base[:, :3, 1], unit(o['dir'])) / o.get('dir_sigma', 18.), 1.)
        if 'pulgar_dir' in o:                                      # the thumb lies along this direction
            v = m.eje(M, 16, 1.) - m.eje(M, 15, 0.)
            v /= np.linalg.norm(v, axis=1, keepdims=True)
            pon('pulgar_dir', angulo(v, unit(o['pulgar_dir'])) / o.get('pulgar_dir_sigma', 14.), 1.)
        if 'pulgar_en' in o:                                       # its pad near this point
            v = m.eje(M, 16, .55, z=-R_PULGAR * .8)
            pon('pulgar_en', (v - np.array(o['pulgar_en'])) * 1e3 / np.array(o.get('pulgar_en_sigma', (14., 14., 9.))), 1.)
        for n_, p_ in o.get('yema_en', {}).items():                # finger pads that must be at a point: (x, y, z, sigma mm)
            v = m.eje(M, 4 + 3 * DEDOS.index(n_), .55, z=-.0085)
            pon('yema_en', (v - np.array(p_[:3])) * 1e3 / p_[3], 1.)
        for b_, t_, z_, p_, g_ in o.get('punto_en', ()):           # (bone, t, z, (x, y, z), sigma mm): a point of a bone axis
            pon('punto_en', (m.eje(M, NOMBRES.index(b_), t_, z=z_) - np.array(p_)) * 1e3 / g_, 1.)
        r = np.concatenate(R, 1)
        if s.detalle:
            s.info = dict(d=d, yemas=y, medios=me, bases=ba, giro=giro, codo=E, brazo=br, base=base, M=M, nom=nom, r=r, P=P)
        return r

    def resuelve(s, q, T0, it=70, traza=False):
        """Levenberg-Marquardt over all the starts at once (numeric Jacobian)"""
        B = len(q)
        lam = np.full(B, 1e-1)
        r = s.residuos(q, T0)
        c = (r * r).sum(1)
        I = np.eye(NP)
        for k in range(it):
            Q = np.concatenate([q + ESC * 2e-3 * I[j] for j in range(NP)])
            J = ((s.residuos(Q, np.tile(T0, (NP, 1, 1))).reshape(NP, B, -1) - r[None]) / 2e-3).transpose(1, 2, 0)
            H = np.einsum('brj,brk->bjk', J, J)
            gr = np.einsum('brj,br->bj', J, r)
            for _ in range(4):
                D = H + lam[:, None, None] * (I * (np.einsum('bjj->bj', H)[:, :, None] + .05))
                p = -np.linalg.solve(D, gr[..., None])[..., 0]
                p = np.clip(p, -2.5, 2.5)
                q2 = q + p * ESC
                r2 = s.residuos(q2, T0)
                c2 = (r2 * r2).sum(1)
                ok = c2 < c
                q, r, c = np.where(ok[:, None], q2, q), np.where(ok[:, None], r2, r), np.where(ok, c2, c)
                lam = np.where(ok, np.maximum(lam * .35, 1e-5), np.minimum(lam * 4, 1e6))
                if ok.mean() > .6:
                    break
            if traza and k % 10 == 0:
                print('   it %3d  best %.2f  median %.2f' % (k, c.min(), np.median(c)), flush=True)
        return q, c

    def informe(s, q, T0):
        s.detalle = True
        s.residuos(q[None], T0[None])
        s.detalle = False
        return s.info


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def marco(fwd, normal, palma):
    """hand frame: fwd = wrist -> knuckles, normal = where the palm looks, palma = palm centre"""
    y = unit(fwd)
    z = -np.asarray(normal, float)
    z = unit(z - y * (z @ y))
    x = np.cross(y, z)
    M = np.eye(4)
    M[:3, :3] = np.stack([x, y, z], 1)
    M[:3, 3] = np.asarray(palma, float) - M[:3, :3] @ np.array([0, .050, -.0175])
    return M


def arranques(spec, n=36, semilla=2):
    """starts around the wanted hold: turned about the palm normal and about the weapon axis"""
    rng = np.random.default_rng(semilla)
    f0, n0, p0 = unit(spec['dir']), unit(spec['normal']), np.array(spec['palma'], float)
    T, q = [], []
    a0 = np.radians(spec.get('abanico', (28., 28., 16.)))
    for i in range(n):
        e = rng.uniform(-1, 1, 3) if i else np.zeros(3)
        R = rotv(n0 * e[0] * a0[0]) @ rotv(np.array([0, 1., 0]) * e[1] * a0[1]) @ rotv(np.array([1., 0, 0]) * e[2] * a0[2])
        T.append(marco(R @ f0, R @ n0, p0 - n0 * .012 + rng.uniform(-.008, .008, 3) * (i > 0)))
        x = np.zeros(NP)
        x[6], x[7] = NATURAL['flex'][0], 0
        k = rng.uniform(.5, 1.0)
        for j in range(4):
            x[8 + 4 * j:11 + 4 * j] = np.array([42., 40., 20.]) * k + np.array([3., 4., 2.]) * j
        x[24:29] = [p[0] for p in spec.get('pulgar', NATURAL['pulgar'])]
        q.append(x)
    return np.array(q), np.array(T)


def resuelve(mano, g, spec, n=48, it=30, traza=False, semilla=2, estorbo=None):
    """-> (matrices of the bones {name: 4x4}, angles, report). spec: see NATURAL and the ARM_POSE of the weapons"""
    t0 = time.time()
    A = Agarre(mano, g, spec, estorbo)
    q, T0 = arranques(spec, n, semilla)
    if 'q0' in spec:
        q[: n // 3, 6:] = np.array(spec['q0'])[6:]
    q, c = A.resuelve(q, T0, 26)
    k = np.argsort(c)[:max(4, n // 6)]
    q, T0 = q[k], T0[k]
    q, c = A.resuelve(q, T0, it, traza)
    b = int(c.argmin())
    inf = A.informe(q[b], T0[b])
    inf.update(q=q[b], T0=T0[b], coste=float(c[b]), costes=np.sort(c), t=time.time() - t0)
    return inf


def saca(g, X, T, ng, aire=.0002, tope=.0045):
    """takes the glove (vertices 0..ng of X, triangles T) out of the weapon along the gradient of the distance grid and
    spreads the step over the neighbours: smooth where arms_hi.empuja, which sees every slot, wrinkles the skin"""
    X0 = X[:ng].copy()
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    I, J = np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]]
    val = np.bincount(I, minlength=ng).clip(1)[:, None]
    lap = lambda A: np.stack([np.bincount(I, A[J, q], ng) for q in range(3)], 1) / val
    for _ in range(6):
        # vertices and triangle centres: an edge of the weapon can show between three vertices that are outside
        d, n = muestra(g, X[:ng], True)
        c, nc = muestra(g, X[T].mean(1), True)
        paso = np.maximum(aire - d, 0)
        dire = n.copy()
        for q in range(3):
            m = np.maximum(aire - c, 0)
            o = np.argsort(m)
            v = T[o, q]
            mayor = m[o] > paso[v]
            paso[v[mayor]], dire[v[mayor]] = m[o][mayor], nc[o][mayor]
        if paso.max() < 5e-5:
            break
        X[:ng] += dire / (np.linalg.norm(dire, axis=1, keepdims=True) + 1e-9) * paso[:, None]
        D = X[:ng] - X0
        G = D.copy()
        for _ in range(4):                               # the step fades out over the neighbours
            G = np.where((paso > 0)[:, None], D, .5 * G + .5 * lap(G))
        L = np.linalg.norm(G, axis=1, keepdims=True)
        X[:ng] = X0 + G * np.minimum(1, tope / (L + 1e-12))
    L = np.linalg.norm(X[:ng] - X0, axis=1)
    return int((L > 1e-4).sum()), float(L.max() * 1e3)


def hundido(g, piel, k, Ms):
    """how much of the real posed glove is inside the weapon: (cm2 deeper than 1.5 mm, cm2 deeper than 3 mm, deepest mm)"""
    import arms_hi
    X = arms_hi.pose_mesh(piel, k, Ms)
    T = piel[k + '_lv'].reshape(-1, 3)
    T = T[np.isin(piel[k + '_pz'][T[:, 0]], (0, 1, 6))]
    ar = np.linalg.norm(np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]]), axis=1) * .5e4
    d = muestra(g, X[T].mean(1))[0] * 1e3
    return ar[d < -1.5].sum(), ar[d < -3].sum(), -d.min(), X


def imprime(inf, log=print):
    q = inf['q']
    log('  cost %.2f (%s)  %.1f s' % (inf['coste'], ' '.join('%.1f' % x for x in inf['costes'][:4]), inf['t']))
    log('  wrist: %s %.1f  deviation %.1f  supination %.0f   elbow (%.3f %.3f %.3f)  upper arm %.3f' % (
        'flexion' if q[6] > 0 else 'extension', abs(q[6]), q[7], inf['giro'][0], *inf['codo'][0], inf['brazo'][0]))
    for i, n in enumerate(DEDOS):
        a = 8 + 4 * i
        log('  %-7s MCP %5.1f PIP %5.1f DIP %5.1f abd %5.1f   pad %.1f mid %.1f base %.1f mm' % (
            n, *q[a:a + 4], inf['yemas'][0, i], inf['medios'][0, i], inf['bases'][0, i]))
    log('  thumb   CMC %5.1f abd %5.1f roll %5.1f MCP %5.1f IP %5.1f   pad %.1f mid %.1f mm' % (
        *q[24:29], inf['yemas'][0, 4], inf['medios'][0, 4]))
    log('  deepest %.1f mm; palm centre (%.3f %.3f %.3f)' % ((inf['d'].min(),) + tuple((inf['base'][0] @ np.array([0, .05, -.0175, 1]))[:3])))
    j, t = 0, {}
    for n, k in inf['nom']:
        t[n] = t.get(n, 0) + float((inf['r'][0, j:j + k] ** 2).sum())
        j += k
    log('  ' + ' '.join('%s %.2f' % x for x in sorted(t.items(), key=lambda x: -x[1]) if x[1] > .05))
