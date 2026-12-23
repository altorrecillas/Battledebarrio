"""Vehicle shells: rounded-box subdivision cages (ring stack + Coons caps).

A shell is a stack of closed plan outlines ("rings") joined into a wall, closed on top / bottom by a
regular cap grid (cube topology: 4 valence-3 poles per cap, placed on the flat part of the cap).
The cage is then Catmull-Clark subdivided (real C2 surfaces, no facets). Everything is driven by small
design functions (splines), so one generator makes car bodies, greenhouses, van boxes, bumpers...

Blender space: front of the vehicle at -Y, X = width, Z up, ground z = 0.
"""
import math

import bmesh
import bpy
import numpy as np

from lib import core


# --------------------------------------------------------------------------- design curves
class Spline:
    """C2 natural cubic spline through (x, y) points (clamped outside the range).
    Spline(pts, lin=True) -> piecewise linear."""

    def __init__(self, pts, lin=False):
        pts = sorted(pts)
        self.x = np.array([p[0] for p in pts], dtype=float)
        self.y = np.array([p[1] for p in pts], dtype=float)
        self.lin = lin or len(pts) < 3
        n = len(pts)
        if not self.lin:
            h = np.diff(self.x)
            A = np.zeros((n, n))
            b = np.zeros(n)
            A[0, 0] = A[-1, -1] = 1.0
            for i in range(1, n - 1):
                A[i, i - 1] = h[i - 1]
                A[i, i] = 2 * (h[i - 1] + h[i])
                A[i, i + 1] = h[i]
                b[i] = 3 * ((self.y[i + 1] - self.y[i]) / h[i] - (self.y[i] - self.y[i - 1]) / h[i - 1])
            self.c = np.linalg.solve(A, b)

    def __call__(self, x):
        x = np.asarray(x, dtype=float)
        xc = np.clip(x, self.x[0], self.x[-1])
        if self.lin:
            return np.interp(xc, self.x, self.y)
        i = np.clip(np.searchsorted(self.x, xc, side="right") - 1, 0, len(self.x) - 2)
        h = self.x[i + 1] - self.x[i]
        t = xc - self.x[i]
        c0, c1 = self.c[i], self.c[i + 1]
        b = (self.y[i + 1] - self.y[i]) / h - h * (2 * c0 + c1) / 3
        d = (c1 - c0) / (3 * h)
        return self.y[i] + b * t + c0 * t * t + d * t * t * t


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class L(dict):
    """Outline parameters of one ring (attribute access, .but(**kw) -> modified copy)."""
    __getattr__ = dict.get

    def but(self, **kw):
        d = L(self)
        d.update(kw)
        return d

    def inset(self, side=0.0, front=None, rear=None):
        """Outline offset inwards (the corner extents shrink with it)."""
        front = side if front is None else front
        rear = side if rear is None else rear
        return self.but(hw=self.hw - side, yf=self.yf + front, yr=self.yr - rear,
                        axf=max(self.axf - side, 0.02), ayf=max(self.ayf - front, 0.02),
                        axr=max(self.axr - side, 0.02), ayr=max(self.ayr - rear, 0.02))


def lerpL(a, b, t):
    out = L(a)
    for k, v in a.items():
        if isinstance(v, (int, float)) and k in b:
            out[k] = v + (b[k] - v) * t
    return out


def zfun(z, crown=0.0, cx=None):
    """Ring height function: z = float or [(t, z), ...] with t = 0 at the front edge of the ring .. 1 at the rear;
    crown raises the centreline (x = 0) over the sides; cx(t) optionally modulates the crown along the ring."""
    sp = None if isinstance(z, (int, float)) else Spline(z)

    def f(xy, p):
        t = np.clip((xy[:, 1] - p.yf) / (p.yr - p.yf), 0.0, 1.0)
        zz = np.full(len(xy), float(z)) if sp is None else sp(t)
        if crown:
            c = crown * (1.0 - np.clip(np.abs(xy[:, 0]) / p.hw, 0.0, 1.0) ** 2)
            zz = zz + (c * cx(t) if cx is not None else c)
        return zz
    return f


def ring(p, z, crown=0.0, uv="wall", crease=0.0, cx=None):
    return dict(p=p, z=zfun(z, crown, cx), uv=uv, crease=crease)


# --------------------------------------------------------------------------- perimeter layout
class Cols:
    """Perimeter columns shared by every ring of a shell.
    nxh: segments of half the front / rear edge; nc: segments per corner (even); side: fractions 0..1."""

    def __init__(self, nxh=4, nc=4, side=(0.0, 0.25, 0.5, 0.75, 1.0)):
        assert nc % 2 == 0
        side = list(side)
        half = [("F", i / nxh) for i in range(nxh)]
        half += [("CF", i / nc) for i in range(nc)]
        half += [("S", t) for t in side[:-1]]
        half += [("CR", i / nc) for i in range(nc)]
        half += [("R", i / nxh) for i in range(nxh + 1)]
        self.half = half
        self.nxh, self.nc, self.ns = nxh, nc, len(side) - 1
        self.H = len(half) - 1
        self.N = 2 * self.H
        self.c1 = nxh + nc // 2                       # cube corner columns (right side, x >= 0)
        self.c2 = nxh + nc + self.ns + nc // 2
        self.NA = 2 * self.c1
        self.NB = self.c2 - self.c1

    def outline(self, p):
        """(N, 2) plan points of the ring with parameters p (L)."""
        hl = (p.yr - p.yf) / 2
        ym = (p.yr + p.yf) / 2
        pts = np.zeros((self.H + 1, 2))
        for i, (kind, t) in enumerate(self.half):
            if kind == "F":
                x, y = t * (p.hw - p.axf), p.yf
            elif kind == "CF":
                ph = t * math.pi / 2
                x = (p.hw - p.axf) + p.axf * math.sin(ph) ** (2 / p.nf)
                y = (p.yf + p.ayf) - p.ayf * math.cos(ph) ** (2 / p.nf)
            elif kind == "S":
                x, y = p.hw, (p.yf + p.ayf) + t * ((p.yr - p.ayr) - (p.yf + p.ayf))
            elif kind == "CR":
                ph = t * math.pi / 2
                x = (p.hw - p.axr) + p.axr * math.cos(ph) ** (2 / p.nr)
                y = (p.yr - p.ayr) + p.ayr * math.sin(ph) ** (2 / p.nr)
            else:
                x, y = (1 - t) * (p.hw - p.axr), p.yr
            k = 1 - min(1.0, (x / p.hw)) ** 2
            if kind in ("F", "CF"):
                y -= (p.bowf or 0.0) * k
            elif kind in ("R", "CR"):
                y += (p.bowr or 0.0) * k
            if p.barrel:
                x += p.barrel * max(0.0, 1 - ((y - ym) / hl) ** 2) * (x / p.hw)
            if p.taper:        # plan wedge: narrower toward the front (taper > 0) as a fraction of hw
                x *= 1 - p.taper * (ym - y) / hl * 0.5 - p.taper * 0.5
            pts[i] = (x, y)
        full = np.zeros((self.N, 2))
        full[: self.H + 1] = pts
        for i in range(1, self.H):
            full[self.N - i] = (-pts[i, 0], pts[i, 1])
        return full


# --------------------------------------------------------------------------- shell builder
def _cumlen(P):
    d = np.linalg.norm(np.diff(P, axis=0), axis=1)
    return np.concatenate([[0.0], np.cumsum(d)])


def _coons(Fr, Re, Le, Ri):
    """Fr/Re: (NA+1, 3) front/rear edges (left -> right); Le/Ri: (NB+1, 3) left/right edges (front -> rear)."""
    NA, NB = len(Fr) - 1, len(Le) - 1
    u = (_cumlen(Fr) / max(_cumlen(Fr)[-1], 1e-9) + _cumlen(Re) / max(_cumlen(Re)[-1], 1e-9)) / 2
    v = (_cumlen(Le) / max(_cumlen(Le)[-1], 1e-9) + _cumlen(Ri) / max(_cumlen(Ri)[-1], 1e-9)) / 2
    G = np.zeros((NB + 1, NA + 1, 3))
    for j in range(NB + 1):
        for i in range(NA + 1):
            a, b = u[i], v[j]
            G[j, i] = ((1 - b) * Fr[i] + b * Re[i] + (1 - a) * Le[j] + a * Ri[j]
                       - ((1 - a) * (1 - b) * Fr[0] + a * (1 - b) * Fr[-1] + (1 - a) * b * Re[0] + a * b * Re[-1]))
    return G


def build(name, cols, rings, cap_top=None, cap_bottom=None, mat_fn=None, mats=(), levels=1, crease_fn=None,
          wall_uv_w=1.0, ring_ids=None, flip=False, uv_off=(0.0, 0.0), bottom_uv=1.0):
    """rings: list of dicts (bottom -> top):
         p     L outline parameters
         z     callable(xy (N,2), p) -> (N,) heights               (or float; see zfun)
         uv    'wall' | 'top' | 'bottom'   UV island of the band ABOVE this ring (ring k .. k+1)
         crease  float crease weight of the ring's own edges (0..1)
       cap_top / cap_bottom: None or dict(z=callable(x, y) -> z | None for a Coons blend of the ring heights)
       mat_fn(kind, k, p) -> material slot index; kind 'wall' (band k, segment p), 'top' / 'bottom' (cap face i, j)
       Returns the subdivided object (levels Catmull-Clark levels, limit surface)."""
    N = cols.N
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    crl = bm.edges.layers.float.new("crease_edge")
    a_ring = bm.verts.layers.float.new("v_ring")      # ring id (caps: first - 1 / last + 1)
    a_col = bm.verts.layers.float.new("v_col")        # column index, symmetric: 0 front centre .. H rear centre
    R = []
    for k, r in enumerate(rings):
        xy = cols.outline(r["p"])
        z = r["z"](xy, r["p"]) if callable(r["z"]) else np.full(N, float(r["z"]))
        R.append(np.column_stack([xy, z]))
    K = len(R) - 1
    rid = list(ring_ids) if ring_ids is not None else list(range(K + 1))
    # reference perimeter arclength (widest ring)
    ref = max(range(len(R)), key=lambda k: rings[k]["p"].hw)
    closed = np.vstack([R[ref], R[ref][:1]])
    S = _cumlen(closed)
    per_total = S[-1]
    # cumulative column lengths
    V = np.zeros((K + 1, N))
    for k in range(1, K + 1):
        V[k] = V[k - 1] + np.linalg.norm(R[k] - R[k - 1], axis=1)
    verts = [[bm.verts.new(R[k][p]) for p in range(N)] for k in range(K + 1)]
    for k in range(K + 1):
        for p in range(N):
            verts[k][p][a_ring] = rid[k]
            verts[k][p][a_col] = p if p <= cols.H else N - p
    c1, c2 = cols.c1, cols.c2

    def island(p):
        if c1 <= p < c2:
            return 1, S[p] - S[c1], S[p + 1] - S[c1]            # right side
        if c2 <= p < N - c2:
            return 2, S[p] - S[c2], S[p + 1] - S[c2]            # rear
        if N - c2 <= p < N - c1:
            return 3, S[p] - S[N - c2], S[p + 1] - S[N - c2]    # left side
        s0 = S[N - c1]
        a = (S[p] - s0) % per_total
        b = a + (S[p + 1] - S[p])
        return 0, a, b                                           # front (wraps index 0)

    mat_fn = mat_fn or (lambda kind, k, p: 0)
    for k in range(K):
        band_uv = rings[k].get("uv", "wall")
        for p in range(N):
            q = (p + 1) % N
            f = bm.faces.new([verts[k][p], verts[k][q], verts[k + 1][q], verts[k + 1][p]])
            f.material_index = mat_fn("wall", k, p)
            if band_uv == "wall":
                isl, ua, ub = island(p)
                uo = isl * (per_total + 2.0)
                uv = [(uo + ua, V[k][p] * wall_uv_w), (uo + ub, V[k][q] * wall_uv_w),
                      (uo + ub, V[k + 1][q] * wall_uv_w), (uo + ua, V[k + 1][p] * wall_uv_w)]
            else:
                off = (0.0, 20.0) if band_uv == "top" else (10.0, 20.0)
                sx = 1.0 if band_uv == "top" else -bottom_uv
                sy = 1.0 if band_uv == "top" else bottom_uv
                uv = [(off[0] + sx * v.co.x, off[1] + sy * v.co.y) for v in (verts[k][p], verts[k][q], verts[k + 1][q], verts[k + 1][p])]
            for lp, t in zip(f.loops, uv):
                lp[uvl].uv = t
    for k, r in enumerate(rings):
        cw = r.get("crease", 0.0)
        if cw:
            for p in range(N):
                e = bm.edges.get((verts[k][p], verts[k][(p + 1) % N]))
                if e is not None:
                    e[crl] = cw

    def cap(ring_k, spec, kind):
        Rk = R[ring_k]
        vk = verts[ring_k]
        idx_right = list(range(c1, c2 + 1))
        idx_rear = list(range(c2, N - c2 + 1))            # right -> left
        idx_left = list(range(N - c2, N - c1 + 1))        # rear -> front
        idx_front = [(N - c1 + i) % N for i in range(2 * c1 + 1)]   # left -> right
        Fr = Rk[idx_front]
        Re = Rk[idx_rear[::-1]]
        Le = Rk[idx_left[::-1]]
        Ri = Rk[idx_right]
        G = _coons(Fr, Re, Le, Ri)
        NA, NB = cols.NA, cols.NB
        zf = spec.get("z")
        grid = [[None] * (NA + 1) for _ in range(NB + 1)]
        for i in range(NA + 1):
            grid[0][i] = vk[idx_front[i]]
            grid[NB][i] = vk[idx_rear[::-1][i]]
        for j in range(NB + 1):
            grid[j][0] = vk[idx_left[::-1][j]]
            grid[j][NA] = vk[idx_right[j]]
        for j in range(1, NB):
            for i in range(1, NA):
                x, y, z = G[j, i]
                if zf is not None:
                    z = float(zf(np.array([x]), np.array([y]))[0])
                v = bm.verts.new((x, y, z))
                v[a_ring] = rid[0] - 1.0 if kind == "bottom" else rid[-1] + 1.0
                v[a_col] = -1.0
                grid[j][i] = v
        off = (0.0, 20.0) if kind == "top" else (10.0, 20.0)
        sx = 1.0 if kind == "top" else -bottom_uv
        sy = 1.0 if kind == "top" else bottom_uv
        for j in range(NB):
            for i in range(NA):
                vs = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
                try:
                    f = bm.faces.new(vs)
                except ValueError:
                    continue
                f.material_index = mat_fn(kind, i, j)
                for lp in f.loops:
                    lp[uvl].uv = (off[0] + sx * lp.vert.co.x, off[1] + sy * lp.vert.co.y)

    if cap_top is not None:
        cap(K, cap_top, "top")
    if cap_bottom is not None:
        cap(0, cap_bottom, "bottom")
    if crease_fn:
        crease_fn(bm, verts, crl)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # outward check: a wall face on the +X side must point to +X
    best = max((f for f in bm.faces), key=lambda f: f.calc_center_median().x)
    if (best.normal.x < 0) != bool(flip):
        for f in bm.faces:
            f.normal_flip()
    if uv_off[0] or uv_off[1]:
        for f in bm.faces:
            for lp in f.loops:
                lp[uvl].uv = (lp[uvl].uv.x + uv_off[0], lp[uvl].uv.y + uv_off[1])
    ob = core.obj_from_bmesh(name, bm)
    for m in mats:
        ob.data.materials.append(m)
    if levels > 0:
        m = ob.modifiers.new("Sub", "SUBSURF")
        m.levels = levels
        m.render_levels = levels
        m.subdivision_type = "CATMULL_CLARK"
        m.use_limit_surface = True
        m.uv_smooth = "NONE"
        m.use_creases = True
        m.boundary_smooth = "ALL"
        core.apply_modifiers(ob)
    ob.data.shade_smooth()
    ob["uv_mode"] = "own"
    return ob
