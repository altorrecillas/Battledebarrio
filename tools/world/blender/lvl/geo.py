"""Geometry accumulation for the level builder (pure Python, no bpy).

All coordinates are GAME coordinates: metres, X east, Y up, Z south (north = -Z).
Geometry is accumulated in Buckets keyed by (material, mode, cell):
  mode 'lm'  -> large surfaces that get their own lightmap UV1 (baked indirect light texture)
  mode 'vc'  -> detail meshes whose indirect light is baked per vertex (attribute _LIGHT)
  mode 'nb'  -> no bake (foliage cards, glass interior...), lit at runtime with the probe/IBL
UV0 is written in metres (the runtime divides by the material tile size).
COLOR_0 is a linear RGBA tint (albedo multiplier; alpha = extra per-material parameter).
"""
import math

LM_MIN_AREA = 0.45     # m2: smaller 'lm' polygons are demoted to per-vertex light ('vc')


def poly_area(pts):
    ax = ay = az = 0.0
    p0 = pts[0]
    for i in range(1, len(pts) - 1):
        a = (pts[i][0] - p0[0], pts[i][1] - p0[1], pts[i][2] - p0[2])
        b = (pts[i + 1][0] - p0[0], pts[i + 1][1] - p0[1], pts[i + 1][2] - p0[2])
        ax += a[1] * b[2] - a[2] * b[1]
        ay += a[2] * b[0] - a[0] * b[2]
        az += a[0] * b[1] - a[1] * b[0]
    return 0.5 * math.sqrt(ax * ax + ay * ay + az * az)

CELL = 1000.0  # spatial chunk size (one chunk: the GPU handles the tris, draw calls matter more)


def cell_of(x, z):
    return (int(math.floor((x + CELL * 0.5) / CELL)), int(math.floor((z + CELL * 0.5) / CELL)))


def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def v_len(a):
    return math.sqrt(v_dot(a, a))


def v_norm(a):
    l = v_len(a)
    return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-12 else (0.0, 1.0, 0.0)


def v_lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def poly_normal(pts):
    # Newell's method
    nx = ny = nz = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0, z0 = pts[i]
        x1, y1, z1 = pts[(i + 1) % n]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    return v_norm((nx, ny, nz))


def corner_normals(verts, polys, smooth):
    """Per-corner normals for a bucket that carries custom normals: a smooth poly takes, at each vertex, the area
    weighted average of the smooth polys sharing that vertex (what Blender does with use_smooth); a flat one its own.
    verts: flat xyz list; polys: tuples of vertex indices; smooth: per poly."""
    acc = {}
    pn = []
    for poly, sm in zip(polys, smooth):
        nx = ny = nz = 0.0
        k = len(poly)
        for t in range(k):
            i, j = poly[t] * 3, poly[(t + 1) % k] * 3
            x0, y0, z0 = verts[i], verts[i + 1], verts[i + 2]
            x1, y1, z1 = verts[j], verts[j + 1], verts[j + 2]
            nx += (y0 - y1) * (z0 + z1)
            ny += (z0 - z1) * (x0 + x1)
            nz += (x0 - x1) * (y0 + y1)
        pn.append((nx, ny, nz))
        if sm:
            for i in poly:
                a = acc.get(i)
                if a is None:
                    acc[i] = [nx, ny, nz]
                else:
                    a[0] += nx
                    a[1] += ny
                    a[2] += nz
    out = []
    for poly, sm, n in zip(polys, smooth, pn):
        fn = v_norm(n)
        for i in poly:
            out.extend(v_norm(acc[i]) if sm and i in acc else fn)
    return out


class Frame:
    """Local frame: origin O, axes U (right), V (up), W (out). p = O + u U + v V + w W."""

    __slots__ = ('O', 'U', 'V', 'W', 'u0')

    def __init__(self, O, U, V=(0.0, 1.0, 0.0), W=None, u0=0.0):
        self.O = O
        self.U = v_norm(U)
        self.V = v_norm(V)
        self.W = v_norm(W) if W is not None else v_norm(v_cross(self.U, self.V))
        self.u0 = u0  # texture offset along U (keeps textures continuous along a street)

    def p(self, u, v, w=0.0):
        O, U, V, W = self.O, self.U, self.V, self.W
        return (O[0] + U[0] * u + V[0] * v + W[0] * w,
                O[1] + U[1] * u + V[1] * v + W[1] * w,
                O[2] + U[2] * u + V[2] * v + W[2] * w)

    def sub(self, u, v=0.0, w=0.0):
        return Frame(self.p(u, v, w), self.U, self.V, self.W, self.u0 + u)

    @staticmethod
    def facade(nx, nz, origin):
        """Frame of a vertical facade with outward normal (nx, 0, nz): U = V x W."""
        W = (nx, 0.0, nz)
        U = (nz, 0.0, -nx)
        return Frame(origin, U, (0.0, 1.0, 0.0), W)


class Bucket:
    __slots__ = ('key', 'verts', 'polys', 'uv', 'col', 'smooth', 'flags', 'npoly', 'nrm', 'isl')

    def __init__(self, key):
        self.key = key
        self.verts = []    # flat xyz
        self.polys = []    # tuples of vertex indices
        self.uv = []       # flat per-corner uv
        self.col = []      # flat per-corner rgba
        self.smooth = []   # per poly
        self.flags = set()
        self.npoly = 0
        self.nrm = None    # optional flat per-corner custom normals (foliage)
        self.isl = None    # optional per-poly lightmap island id (0 = planar islands; >0 = one island unrolled by UV0)

    def nverts(self):
        return len(self.verts) // 3

    def add_poly(self, pts, uvs, color, smooth=False, normals=None, island=0):
        base = len(self.verts) // 3
        if island or self.isl is not None:
            if self.isl is None:
                self.isl = [0] * self.npoly
            self.isl.append(island)
        if normals is not None or self.nrm is not None:
            if self.nrm is None:   # back-fill: geometric normals (smooth where the polys are smooth)
                self.nrm = corner_normals(self.verts, self.polys, self.smooth)
            if normals is None:
                n = poly_normal(pts)
                normals = [n] * len(pts)
            for n in normals:
                self.nrm.extend(n)
        for p in pts:
            self.verts.extend(p)
        self.polys.append(tuple(range(base, base + len(pts))))
        for uv in uvs:
            self.uv.extend(uv)
        c = color if len(color) == 4 else (color[0], color[1], color[2], 1.0)
        for _ in pts:
            self.col.extend(c)
        self.smooth.append(smooth)
        self.npoly += 1

    def add_shared(self, pts, polys, corner_uvs, color, smooth=True):
        """pts: list of xyz shared by polys (tuples of local indices); corner_uvs: per poly list of uv."""
        base = len(self.verts) // 3
        if self.isl is not None:
            self.isl.extend([0] * len(polys))
        if self.nrm is not None:   # smooth shared surfaces stay smooth in a bucket with custom normals
            self.nrm.extend(corner_normals([c for p in pts for c in p], polys, [smooth] * len(polys)))
        for p in pts:
            self.verts.extend(p)
        c = color if len(color) == 4 else (color[0], color[1], color[2], 1.0)
        for poly, uvs in zip(polys, corner_uvs):
            self.polys.append(tuple(base + i for i in poly))
            for uv in uvs:
                self.uv.extend(uv)
            for _ in poly:
                self.col.extend(c)
            self.smooth.append(smooth)
            self.npoly += 1


class Builder:
    """Collects geometry in buckets. `ctx` holds the current default material/mode/tint."""

    def __init__(self):
        self.buckets = {}
        self.colliders = []      # dicts: {kind:'box'|'tris', ...}
        self.markers = []        # arbitrary gameplay markers
        self.probes = []         # (x,y,z) for the light probes
        self.tri_count = 0
        self.kit = {}            # env-kit manifest (id -> entry); set by level.build()
        self.kitprops = []       # kit instances emitted by builders: dict(id, pos, yaw, scale)
        self.wear = []           # weathering features (dict, see lvl/wear.py) -> <map>_wear.webp in the bake
        self.n_islands = 0       # curved surfaces that get one lightmap island each (see new_island)

    def new_island(self):
        """Id for a curved 'lm' surface (vault, column...): its faces become ONE lightmap island laid out by their UV0
        (which must then be an unrolled, metre-scaled parametrisation) instead of one planar island per facet."""
        self.n_islands += 1
        return self.n_islands

    def kitprop(self, pid, pos, yaw=0.0, scale=1.0, **kw):
        """Instance of an env-kit prop (data.props, instanced at runtime). False if the kit lacks the id."""
        if pid not in self.kit:
            return False
        d = dict(id=pid, pos=tuple(pos), yaw=yaw, scale=scale)
        d.update(kw)
        self.kitprops.append(d)
        return True

    def bucket(self, mat, mode='lm', cell=(0, 0)):
        key = (mat, mode, cell)
        b = self.buckets.get(key)
        if b is None:
            b = self.buckets[key] = Bucket(key)
        return b

    # ------------------------------------------------------------------ helpers
    def _bucket_for(self, mat, mode, pts):
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[2] for p in pts) / len(pts)
        return self.bucket(mat, mode, cell_of(cx, cz))

    # ------------------------------------------------------------------ primitives
    def quad_uv(self, mat, pts, uvs, color=(1, 1, 1, 1), mode='lm', cellpt=None, smooth=False, normals=None, island=0):
        if mode == 'lm' and poly_area(pts) < LM_MIN_AREA and not island:
            mode = 'vc'      # small faces: per-vertex light instead of a (wasteful) lightmap island
        b = self._bucket_for(mat, mode, [cellpt] if cellpt else pts)
        b.add_poly(pts, uvs, color, smooth, normals, island if mode == 'lm' else 0)
        self.tri_count += len(pts) - 2

    def poly(self, mat, pts, color=(1, 1, 1, 1), mode='lm', frame=None, uvmode='auto', cellpt=None, uvscale=1.0):
        """Planar polygon with automatic world/frame projected UVs (metres)."""
        n = poly_normal(pts)
        uvs = planar_uvs(pts, n, frame, uvmode, uvscale)
        self.quad_uv(mat, pts, uvs, color, mode, cellpt)

    def box_frame(self, mat, fr, u0, u1, v0, v1, w0, w1, color=(1, 1, 1, 1), mode='lm',
                  faces='all', cellpt=None, uvframe=None):
        """Axis box in a local frame. faces: 'all' or a string subset of 'lrbtfk' (left/right/bottom/top/front/back)."""
        P = fr.p
        c = {
            'f': [P(u0, v0, w1), P(u1, v0, w1), P(u1, v1, w1), P(u0, v1, w1)],   # +W
            'k': [P(u1, v0, w0), P(u0, v0, w0), P(u0, v1, w0), P(u1, v1, w0)],   # -W
            'r': [P(u1, v0, w1), P(u1, v0, w0), P(u1, v1, w0), P(u1, v1, w1)],   # +U
            'l': [P(u0, v0, w0), P(u0, v0, w1), P(u0, v1, w1), P(u0, v1, w0)],   # -U
            't': [P(u0, v1, w1), P(u1, v1, w1), P(u1, v1, w0), P(u0, v1, w0)],   # +V
            'b': [P(u0, v0, w0), P(u1, v0, w0), P(u1, v0, w1), P(u0, v0, w1)],   # -V
        }
        keys = 'fkrltb' if faces == 'all' else faces
        uf = uvframe or fr
        for k in keys:
            pts = c[k]
            self.poly(mat, pts, color, mode, frame=uf, cellpt=cellpt)

    def box(self, mat, mn, mx, color=(1, 1, 1, 1), mode='lm', faces='all', cellpt=None):
        """World axis-aligned box (mn, mx)."""
        fr = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
        self.box_frame(mat, fr, mn[0], mx[0], mn[1], mx[1], mn[2], mx[2], color, mode, faces, cellpt)

    def obox(self, mat, center, size, yaw, color=(1, 1, 1, 1), mode='lm', faces='all', cellpt=None):
        """Box centred at `center` (x, y_bottom, z) rotated by yaw (radians, about +Y)."""
        c, s = math.cos(yaw), math.sin(yaw)
        U = (c, 0.0, -s)
        W = (s, 0.0, c)
        fr = Frame(center, U, (0.0, 1.0, 0.0), W)
        sx, sy, sz = size
        self.box_frame(mat, fr, -sx / 2, sx / 2, 0.0, sy, -sz / 2, sz / 2, color, mode, faces, cellpt)

    def cylinder(self, mat, base, radius, height, seg=10, color=(1, 1, 1, 1), mode='lm', caps=(False, True),
                 radius_top=None, axis=None, smooth=True, uv_scale_u=None, cellpt=None, inner=False):
        """Cylinder along `axis` (default +Y) from base. UV: u around (metres), v along axis (metres)."""
        rt = radius if radius_top is None else radius_top
        ax = v_norm(axis) if axis else (0.0, 1.0, 0.0)
        # orthonormal basis
        tmp = (1.0, 0.0, 0.0) if abs(ax[0]) < 0.9 else (0.0, 0.0, 1.0)
        e1 = v_norm(v_cross(ax, tmp))
        e2 = v_cross(ax, e1)          # ring turns about +axis -> side quads face outward, top cap faces +axis
        top = v_add(base, v_mul(ax, height))
        pts = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            d = v_add(v_mul(e1, math.cos(a)), v_mul(e2, math.sin(a)))
            pts.append(v_add(base, v_mul(d, radius)))
        for i in range(seg):
            a = 2 * math.pi * i / seg
            d = v_add(v_mul(e1, math.cos(a)), v_mul(e2, math.sin(a)))
            pts.append(v_add(top, v_mul(d, rt)))
        polys, uvs = [], []
        circ = 2 * math.pi * max(radius, rt)
        for i in range(seg):
            j = (i + 1) % seg
            polys.append((i, j, seg + j, seg + i))
            u0 = circ * i / seg
            u1 = circ * (i + 1) / seg
            uvs.append([(u0, 0.0), (u1, 0.0), (u1, height), (u0, height)])
        b = self._bucket_for(mat, mode, [cellpt] if cellpt else [base, top])
        b.add_shared(pts, polys, uvs, color, smooth)
        self.tri_count += seg * 2
        if inner:   # open shells (lamp shades, bins, bowls): visible from inside too
            ic = (color[0] * 0.7, color[1] * 0.7, color[2] * 0.7, color[3] if len(color) > 3 else 1.0)
            b.add_shared(pts, [tuple(reversed(p)) for p in polys], [list(reversed(u)) for u in uvs], ic, smooth)
            self.tri_count += seg * 2
        if caps[1] and rt > 0:
            cap = [pts[seg + i] for i in range(seg)]
            self.poly(mat, cap, color, mode, cellpt=cellpt or base)
        if caps[0] and radius > 0:
            cap = [pts[i] for i in reversed(range(seg))]
            self.poly(mat, cap, color, mode, cellpt=cellpt or base)

    def tube(self, mat, path, radius, seg=6, color=(1, 1, 1, 1), mode='vc', smooth=True, cellpt=None):
        """Tube along a polyline (cables, pipes, rails). Parallel-transport frames."""
        n = len(path)
        if n < 2:
            return
        pts, polys, uvs = [], [], []
        prev_e1 = None
        acc = 0.0
        ring_v = []
        for i in range(n):
            if i == 0:
                t = v_norm(v_sub(path[1], path[0]))
            elif i == n - 1:
                t = v_norm(v_sub(path[-1], path[-2]))
            else:
                t = v_norm(v_add(v_norm(v_sub(path[i], path[i - 1])), v_norm(v_sub(path[i + 1], path[i]))))
            if prev_e1 is None:
                tmp = (0.0, 1.0, 0.0) if abs(t[1]) < 0.9 else (1.0, 0.0, 0.0)
                e1 = v_norm(v_cross(t, tmp))
            else:
                e1 = v_norm(v_sub(prev_e1, v_mul(t, v_dot(prev_e1, t))))
            e2 = v_cross(t, e1)
            prev_e1 = e1
            if i > 0:
                acc += v_len(v_sub(path[i], path[i - 1]))
            ring_v.append(acc)
            for k in range(seg):
                a = 2 * math.pi * k / seg
                d = v_add(v_mul(e1, math.cos(a)), v_mul(e2, math.sin(a)))
                pts.append(v_add(path[i], v_mul(d, radius)))
        circ = 2 * math.pi * radius
        for i in range(n - 1):
            for k in range(seg):
                k2 = (k + 1) % seg
                a, b_, c, d = i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k
                polys.append((a, b_, c, d))
                uvs.append([(circ * k / seg, ring_v[i]), (circ * (k + 1) / seg, ring_v[i]),
                            (circ * (k + 1) / seg, ring_v[i + 1]), (circ * k / seg, ring_v[i + 1])])
        b = self._bucket_for(mat, mode, [cellpt] if cellpt else path)
        b.add_shared(pts, polys, uvs, color, smooth)
        self.tri_count += 2 * len(polys)

    def sweep(self, mat, path, profile, color=(1, 1, 1, 1), mode='lm', closed=False, cellpt=None, cap_ends=True):
        """Extrude a 2D profile [(out, up), ...] along a horizontal polyline `path` [(x, y, z)...].
        `out` is measured along the left-hand horizontal normal of the path (for a CCW-from-above
        building perimeter use the outward side). Mitred joints. UV: u = path length, v = profile length."""
        n = len(path)
        if n < 2:
            return
        normals = []
        segs = n if closed else n - 1
        dirs = []
        for i in range(segs):
            a, b_ = path[i], path[(i + 1) % n]
            d = v_norm((b_[0] - a[0], 0.0, b_[2] - a[2]))
            dirs.append(d)
        for i in range(n):
            if closed:
                d0, d1 = dirs[(i - 1) % segs], dirs[i % segs]
            else:
                d0 = dirs[max(0, i - 1)]
                d1 = dirs[min(segs - 1, i)]
            n0 = (d0[2], 0.0, -d0[0])
            n1 = (d1[2], 0.0, -d1[0])
            m = v_norm(v_add(n0, n1))
            cosh = max(0.2, v_dot(m, n1))
            normals.append(v_mul(m, 1.0 / cosh))
        rings = []
        for i in range(n):
            ring = []
            for (o, up) in profile:
                ring.append((path[i][0] + normals[i][0] * o, path[i][1] + up, path[i][2] + normals[i][2] * o))
            rings.append(ring)
        # profile v coordinates
        pv = [0.0]
        for k in range(1, len(profile)):
            pv.append(pv[-1] + math.hypot(profile[k][0] - profile[k - 1][0], profile[k][1] - profile[k - 1][1]))
        acc = 0.0
        for i in range(segs):
            r0, r1 = rings[i], rings[(i + 1) % n]
            L = v_len(v_sub(path[(i + 1) % n], path[i]))
            for k in range(len(profile) - 1):
                # profiles are listed counter-clockwise in the (out, up) plane: this winding faces outward
                pts = [r0[k + 1], r1[k + 1], r1[k], r0[k]]
                uvs = [(acc, pv[k + 1]), (acc + L, pv[k + 1]), (acc + L, pv[k]), (acc, pv[k])]
                if v_len(v_sub(pts[0], pts[3])) < 1e-6 and v_len(v_sub(pts[1], pts[2])) < 1e-6:
                    continue
                self.quad_uv(mat, pts, uvs, color, mode, cellpt or path[i])
            acc += L
        if not closed and cap_ends and len(profile) >= 3:
            for idx, rev in ((0, False), (n - 1, True)):
                ring = rings[idx]
                pts = list(reversed(ring)) if rev else list(ring)
                self.poly(mat, pts, color, mode, cellpt=cellpt or path[idx])

    def prism(self, mat, poly2d, y0, y1, color=(1, 1, 1, 1), mode='lm', top=True, bottom=False, sides=True,
              cellpt=None, side_mat=None, top_mat=None):
        """Vertical prism from a 2D polygon [(x, z)...] (any orientation)."""
        pts = list(poly2d)
        # make it clockwise-on-map (outward = (dz, -dx)) -> signed area in x,z
        area = 0.0
        for i in range(len(pts)):
            x0, z0 = pts[i]
            x1, z1 = pts[(i + 1) % len(pts)]
            area += x0 * z1 - x1 * z0
        if area < 0:
            pts.reverse()
        n = len(pts)
        if sides:
            for i in range(n):
                x0, z0 = pts[i]
                x1, z1 = pts[(i + 1) % n]
                q = [(x1, y0, z1), (x0, y0, z0), (x0, y1, z0), (x1, y1, z1)]     # cara hacia fuera: (dz, -dx)
                self.poly(side_mat or mat, q, color, mode, cellpt=cellpt)
        if top:
            q = [(x, y1, z) for (x, z) in pts]
            q.reverse()
            self.poly(top_mat or mat, q, color, mode, cellpt=cellpt)
        if bottom:
            q = [(x, y0, z) for (x, z) in pts]
            self.poly(mat, q, color, mode, cellpt=cellpt)

    # ------------------------------------------------------------------ gameplay
    def collider_box(self, mn, mx, surface='concrete', yaw=0.0, center=None, solid=True, shoot=False, tag=None):
        self.colliders.append(dict(kind='box', min=list(mn), max=list(mx), yaw=yaw, center=center,
                                   surface=surface, solid=solid, shoot=shoot, tag=tag))

    def collider_obox(self, center, size, yaw, surface='concrete', solid=True, shoot=False, tag=None):
        """center=(x, y_bottom, z), size=(sx, sy, sz) in the local frame rotated by yaw."""
        self.colliders.append(dict(kind='obox', center=list(center), size=list(size), yaw=yaw,
                                   surface=surface, solid=solid, shoot=shoot, tag=tag))

    def collider_tris(self, tris, surface='concrete', solid=True, shoot=False, tag=None):
        self.colliders.append(dict(kind='tris', tris=tris, surface=surface, solid=solid, shoot=shoot, tag=tag))


def planar_uvs(pts, n, frame=None, mode='auto', scale=1.0):
    """Metre UVs. With a frame: project on the frame plane most aligned with the normal."""
    out = []
    if frame is not None:
        du = abs(v_dot(n, frame.U))
        dv = abs(v_dot(n, frame.V))
        dw = abs(v_dot(n, frame.W))
        O = frame.O
        for p in pts:
            r = v_sub(p, O)
            u = v_dot(r, frame.U)
            v = v_dot(r, frame.V)
            w = v_dot(r, frame.W)
            if dw >= du and dw >= dv:      # facing W: (u, v)
                uv = (frame.u0 + u, v)
            elif du >= dv:                  # facing U: (w, v)
                uv = (w, v)
            else:                           # facing V: (u, w)
                uv = (frame.u0 + u, w)
            out.append((uv[0] * scale, uv[1] * scale))
        return out
    ax, ay, az = abs(n[0]), abs(n[1]), abs(n[2])
    for p in pts:
        if ay >= ax and ay >= az:
            uv = (p[0], -p[2])
        elif ax >= az:
            uv = (-p[2] if n[0] > 0 else p[2], p[1])
        else:
            uv = (p[0] if n[2] > 0 else -p[0], p[1])
        out.append((uv[0] * scale, uv[1] * scale))
    return out


def rect_decompose(W, H, holes, eps=1e-4):
    """Split rectangle [0,W]x[0,H] minus axis-aligned `holes` [(u0,v0,u1,v1)] into rectangles.
    Returns list of (u0, v0, u1, v1). Greedy merge of grid cells (rows then columns)."""
    us = {0.0, W}
    vs = {0.0, H}
    for (a, b, c, d) in holes:
        us.update((max(0.0, min(W, a)), max(0.0, min(W, c))))
        vs.update((max(0.0, min(H, b)), max(0.0, min(H, d))))
    us = sorted(us)
    vs = sorted(vs)
    # dedupe close values
    def dedupe(xs):
        out = []
        for x in xs:
            if not out or x - out[-1] > eps:
                out.append(x)
        return out
    us, vs = dedupe(us), dedupe(vs)
    nu, nv = len(us) - 1, len(vs) - 1
    filled = [[True] * nu for _ in range(nv)]
    for j in range(nv):
        cv = (vs[j] + vs[j + 1]) * 0.5
        for i in range(nu):
            cu = (us[i] + us[i + 1]) * 0.5
            for (a, b, c, d) in holes:
                if a < cu < c and b < cv < d:
                    filled[j][i] = False
                    break
    used = [[False] * nu for _ in range(nv)]
    rects = []
    for j in range(nv):
        i = 0
        while i < nu:
            if not filled[j][i] or used[j][i]:
                i += 1
                continue
            i1 = i
            while i1 + 1 < nu and filled[j][i1 + 1] and not used[j][i1 + 1]:
                i1 += 1
            # extend upwards while the whole run is free
            j1 = j
            while j1 + 1 < nv and all(filled[j1 + 1][k] and not used[j1 + 1][k] for k in range(i, i1 + 1)):
                j1 += 1
            for jj in range(j, j1 + 1):
                for k in range(i, i1 + 1):
                    used[jj][k] = True
            rects.append((us[i], vs[j], us[i1 + 1], vs[j1 + 1]))
            i = i1 + 1
    return rects
