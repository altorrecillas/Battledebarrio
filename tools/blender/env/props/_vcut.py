"""Feature cutting on dense meshes with scalar fields (approximate signed distances, metres).

iso_cut() inserts the curve field == 0 into a bmesh (edge splits + face splits; UVs and vertex layers are
interpolated), so panel gaps, wheel arches, window / lamp outlines... are exact curves that do not depend on
the grid of the body. A field receives the sample array X (n, 5): x, y, z, v_col, v_ring - the last two are
the cage coordinates written by _vshell (column / ring index), so a feature can follow the flow of the body.
"""
import math

import bmesh
import numpy as np

COL, RING = 3, 4


# --------------------------------------------------------------------------- 2D signed distances
def round_poly(pts, r=0.03, n=5):
    """Fillet every corner of a closed polygon (list of (u, v)); r may be a list (one radius per corner)."""
    out = []
    m = len(pts)
    for i in range(m):
        a = np.array(pts[i - 1], float)
        p = np.array(pts[i], float)
        b = np.array(pts[(i + 1) % m], float)
        ri = r[i] if isinstance(r, (list, tuple)) else r
        da, db = a - p, b - p
        la, lb = np.linalg.norm(da), np.linalg.norm(db)
        if ri <= 1e-6 or la < 1e-9 or lb < 1e-9:
            out.append(tuple(p))
            continue
        ang = math.acos(max(-1.0, min(1.0, float(np.dot(da, db) / (la * lb)))))
        t = min(ri / max(math.tan(ang / 2), 1e-6), la * 0.48, lb * 0.48)
        p0 = p + da / la * t
        p1 = p + db / lb * t
        for j in range(n + 1):
            s = j / n
            out.append(tuple(p0 * (1 - s) ** 2 + p * 2 * s * (1 - s) + p1 * s * s))
    return out


def sdf_poly(P, poly):
    """Signed distance (negative inside) from points P (n, 2) to a closed polygon (m, 2)."""
    P = np.asarray(P, float)
    V = np.asarray(poly, float)
    B = np.roll(V, -1, axis=0)
    d2 = np.full(len(P), 1e18)
    inside = np.zeros(len(P), bool)
    for a, b in zip(V, B):
        e = b - a
        w = P - a
        t = np.clip((w @ e) / max(float(e @ e), 1e-18), 0.0, 1.0)
        dx = w - np.outer(t, e)
        d2 = np.minimum(d2, np.einsum("ij,ij->i", dx, dx))
        c1 = (a[1] <= P[:, 1]) != (b[1] <= P[:, 1])
        den = b[1] - a[1]
        xs = a[0] + (P[:, 1] - a[1]) / (den if abs(den) > 1e-18 else 1e-18) * e[0]
        inside ^= c1 & (P[:, 0] < xs)
    d = np.sqrt(d2)
    return np.where(inside, -d, d)


def sdf_polyline(P, pts):
    """Unsigned distance from points P (n, 2) to an open polyline."""
    P = np.asarray(P, float)
    V = np.asarray(pts, float)
    d2 = np.full(len(P), 1e18)
    for a, b in zip(V[:-1], V[1:]):
        e = b - a
        w = P - a
        t = np.clip((w @ e) / max(float(e @ e), 1e-18), 0.0, 1.0)
        dx = w - np.outer(t, e)
        d2 = np.minimum(d2, np.einsum("ij,ij->i", dx, dx))
    return np.sqrt(d2)


def sdf_rrect(P, cx, cy, w, h, r):
    q = np.abs(np.asarray(P, float) - np.array([cx, cy])) - np.array([w / 2 - r, h / 2 - r])
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(np.maximum(q[:, 0], q[:, 1]), 0.0) - r


def smax(a, b, k=0.02):
    """Smooth intersection of two fields (rounds the corner with radius ~k)."""
    h = np.clip(0.5 - 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h + k * h * (1.0 - h)


def smin(a, b, k=0.02):
    return -smax(-a, -b, k)


def proj(X, u, v):
    """(n, 2) coordinates of the samples on the plane spanned by 3D vectors u, v."""
    P = X[:, :3]
    return np.column_stack([P @ np.asarray(u, float), P @ np.asarray(v, float)])


def f_poly(poly, u=(0, 1, 0), v=(0, 0, 1), r=None):
    """Field: signed distance to a polygon drawn on the plane (u, v) (default: side view y, z)."""
    if r is not None:
        poly = round_poly(poly, r)
    return lambda X: sdf_poly(proj(X, u, v), poly)


def f_line(pts, u=(0, 1, 0), v=(0, 0, 1)):
    return lambda X: sdf_polyline(proj(X, u, v), pts)


def f_circle(c, r, u=(0, 1, 0), v=(0, 0, 1)):
    c = np.asarray(c, float)
    return lambda X: np.linalg.norm(proj(X, u, v) - c, axis=1) - r


# --------------------------------------------------------------------------- arrays
def layers(bm):
    lc = bm.verts.layers.float.get("v_col") or bm.verts.layers.float.new("v_col")
    lr = bm.verts.layers.float.get("v_ring") or bm.verts.layers.float.new("v_ring")
    return lc, lr


def arrays(bm):
    """X (n, 5), normals (n, 3). Refreshes vertex indices."""
    lc, lr = layers(bm)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    n = len(bm.verts)
    X = np.empty((n, 5))
    no = np.empty((n, 3))
    for i, v in enumerate(bm.verts):
        c = v.co
        X[i, 0], X[i, 1], X[i, 2], X[i, 3], X[i, 4] = c.x, c.y, c.z, v[lc], v[lr]
        nn = v.normal
        no[i, 0], no[i, 1], no[i, 2] = nn.x, nn.y, nn.z
    return X, no


def face_samples(bm, X=None):
    """Centroid samples (m, 5) and face normals (m, 3)."""
    if X is None:
        X, _ = arrays(bm)
    bm.faces.ensure_lookup_table()
    m = len(bm.faces)
    C = np.empty((m, 5))
    N = np.empty((m, 3))
    for i, f in enumerate(bm.faces):
        C[i] = X[[v.index for v in f.verts]].mean(axis=0)
        nn = f.normal
        N[i, 0], N[i, 1], N[i, 2] = nn.x, nn.y, nn.z
    return C, N


# --------------------------------------------------------------------------- iso cut
def iso_cut(bm, field, mask=None, snap=0.2, snap_max=0.003, refine=2):
    """Insert the curve field == 0. mask(X, normals) -> bool (n,): only edges with both ends inside the mask are
    cut. A vertex closer to the curve than snap * (its shortest edge), capped at snap_max, slides along the
    crossing edge onto the curve instead of creating a sliver. Returns the BMVerts lying on the curve."""
    bm.normal_update()
    lc, lr = layers(bm)
    X, no = arrays(bm)
    f = np.asarray(field(X), float).copy()
    act = np.ones(len(X), bool) if mask is None else np.asarray(mask(X, no), bool)
    bm.edges.ensure_lookup_table()
    ne = len(bm.edges)
    if ne == 0:
        return []
    E = np.empty((ne, 2), dtype=np.int64)
    for i, e in enumerate(bm.edges):
        E[i, 0], E[i, 1] = e.verts[0].index, e.verts[1].index
    a, b = E[:, 0], E[:, 1]
    elen = np.linalg.norm(X[a, :3] - X[b, :3], axis=1)
    vmin = np.full(len(X), 1e9)
    np.minimum.at(vmin, a, elen)
    np.minimum.at(vmin, b, elen)
    thr = np.minimum(vmin * snap, snap_max)
    cross = act[a] & act[b] & (f[a] * f[b] < 0)
    ci = np.nonzero(cross)[0]
    zero_idx = []
    if len(ci):
        fa, fb = f[a[ci]], f[b[ci]]
        t = fa / (fa - fb)
        da = t * elen[ci]                 # distance of the crossing from a / from b
        db = (1 - t) * elen[ci]
        best = {}
        for k in range(len(ci)):
            ia, ib = int(a[ci[k]]), int(b[ci[k]])
            if da[k] < thr[ia] and da[k] <= db[k]:
                if ia not in best or da[k] < best[ia][0]:
                    best[ia] = (da[k], ib, t[k])
            elif db[k] < thr[ib]:
                if ib not in best or db[k] < best[ib][0]:
                    best[ib] = (db[k], ia, 1 - t[k])
        if best:
            Xo = X.copy()
            for i, (_, j, tt) in best.items():
                X[i] = Xo[i] + (Xo[j] - Xo[i]) * tt
                f[i] = 0.0
                v = bm.verts[i]
                v.co = X[i, :3]
                v[lc], v[lr] = X[i, 3], X[i, 4]
                zero_idx.append(i)
    cand = np.nonzero(act[a] & act[b] & (f[a] * f[b] < 0))[0]
    zero = [bm.verts[i] for i in zero_idx]
    onset = np.nonzero(act & (np.abs(f) < 1e-9))[0].tolist()
    zset = set(zero)
    for i in onset:
        zset.add(bm.verts[i])
    if len(cand):
        A, B = X[a[cand]], X[b[cand]]
        va, vb = f[a[cand]].copy(), f[b[cand]].copy()
        ta, tb = np.zeros(len(cand)), np.ones(len(cand))
        t = va / (va - vb)
        for _ in range(refine):
            fp = np.asarray(field(A + (B - A) * t[:, None]), float)
            same = fp * va > 0
            ta = np.where(same, t, ta)
            va = np.where(same, fp, va)
            tb = np.where(same, tb, t)
            vb = np.where(same, vb, fp)
            den = va - vb
            ok = np.abs(den) > 1e-12
            t = np.where(ok, ta + (tb - ta) * va / np.where(ok, den, 1.0), t)
        t = np.clip(t, 0.03, 0.97)
        edges = [bm.edges[i] for i in cand]
        for e, tt in zip(edges, t):
            _, nv = bmesh.utils.edge_split(e, e.verts[0], float(tt))
            zset.add(nv)
    nold = len(f)
    bm.verts.index_update()

    def sgn(v):
        if v in zset:
            return 0
        i = v.index
        if i >= nold:
            return 0
        return 1 if f[i] > 0 else -1

    faces = set()
    for v in zset:
        if v.is_valid:
            faces.update(v.link_faces)
    for face in list(faces):
        if face.is_valid:
            _split_face(face, sgn)
    return [v for v in zset if v.is_valid]


def _split_face(face, sgn, depth=0):
    vs = [lp.vert for lp in face.loops]
    n = len(vs)
    s = [sgn(v) for v in vs]
    zi = [i for i in range(n) if s[i] == 0]
    if len(zi) < 2 or len(zi) == n:
        return
    cr = []
    for i in zi:
        j = (i - 1) % n
        while s[j] == 0 and j != i:
            j = (j - 1) % n
        k = (i + 1) % n
        while s[k] == 0 and k != i:
            k = (k + 1) % n
        if s[j] * s[k] < 0:
            cr.append((i, s[j]))
    if len(cr) < 2:
        return
    start = next((q for q, (i, sp) in enumerate(cr) if sp > 0), 0)
    cr = cr[start:] + cr[:start]
    i0, i1 = cr[0][0], cr[1][0]
    if abs(i0 - i1) in (1, n - 1):
        return
    try:
        res = bmesh.utils.face_split(face, vs[i0], vs[i1])
    except Exception:
        return
    if len(cr) >= 4 and depth < 2 and res and res[0] is not None:
        for fc in (face, res[0]):
            if fc.is_valid:
                _split_face(fc, sgn, depth + 1)


def refine_near(bm, field, band, max_len, mask=None, passes=3):
    """Subdivide edges longer than max_len that lie within |field| < band (keeps curves smooth on coarse grids)."""
    for _ in range(passes):
        bm.normal_update()
        X, no = arrays(bm)
        f = np.asarray(field(X), float)
        act = np.ones(len(X), bool) if mask is None else np.asarray(mask(X, no), bool)
        sel = []
        for e in bm.edges:
            ia, ib = e.verts[0].index, e.verts[1].index
            if not (act[ia] and act[ib]):
                continue
            if (min(abs(f[ia]), abs(f[ib])) < band or f[ia] * f[ib] < 0) and e.calc_length() > max_len:
                sel.append(e)
        if not sel:
            break
        bmesh.ops.subdivide_edges(bm, edges=sel, cuts=1, use_grid_fill=True)
    bm.normal_update()


# --------------------------------------------------------------------------- selections
def faces_where(bm, field, hi=0.0, lo=None, mask=None, samples=None):
    """Faces whose centroid has lo < field < hi (mask(C, N) evaluated on centroids / face normals)."""
    C, N = samples if samples is not None else face_samples(bm)
    if not len(C):
        return []
    fv = np.asarray(field(C), float)
    ok = fv < hi
    if lo is not None:
        ok &= fv > lo
    if mask is not None:
        ok &= np.asarray(mask(C, N), bool)
    return [bm.faces[i] for i in np.nonzero(ok)[0]]


def boundary_edges(faces):
    fs = set(faces)
    out = []
    seen = set()
    for f in faces:
        for e in f.edges:
            if e in seen:
                continue
            seen.add(e)
            if sum(1 for lf in e.link_faces if lf in fs) == 1:
                out.append(e)
    return out


def open_edges(bm, verts=None):
    """Boundary (single-face) edges, optionally only those whose two verts are in `verts`."""
    vs = set(verts) if verts is not None else None
    return [e for e in bm.edges if len(e.link_faces) == 1 and (vs is None or (e.verts[0] in vs and e.verts[1] in vs))]


# --------------------------------------------------------------------------- operations
def cut_region(bm, field, mask=None, **kw):
    """Cut the border of the region field < 0 and return its faces."""
    iso_cut(bm, field, mask, **kw)
    bm.normal_update()
    return faces_where(bm, field, mask=mask)


def cut_band(bm, field, half_w, mask=None):
    """Cut both borders of the band |field| < half_w (faces are selected later with band_faces)."""
    iso_cut(bm, lambda X: field(X) - half_w, mask, snap=0.2, snap_max=half_w * 0.6)
    iso_cut(bm, lambda X: field(X) + half_w, mask, snap=0.2, snap_max=half_w * 0.6)


def band_faces(bm, field, half_w, mask=None, samples=None):
    return faces_where(bm, lambda X: np.abs(field(X)) - half_w, mask=mask, samples=samples)


def _inset(bm, faces, thickness, depth):
    """inset_region with even offset, with the spikes it makes at very acute corners clamped."""
    from mathutils import kdtree
    pre = {v for f in faces for v in f.verts}
    kd = kdtree.KDTree(len(pre))
    for i, v in enumerate(pre):
        kd.insert(v.co, i)
    kd.balance()
    r = bmesh.ops.inset_region(bm, faces=faces, thickness=thickness, depth=depth, use_even_offset=True,
                               use_boundary=True)
    lim = 3.0 * max(thickness, abs(depth), 0.0004)
    seen = set()
    for f in list(faces) + list(r["faces"]):
        if not f.is_valid:
            continue
        for v in f.verts:
            if v in seen:
                continue
            seen.add(v)
            co, _, dist = kd.find(v.co)
            if dist > lim:
                v.co = co + (v.co - co) * (lim / dist)
    return r["faces"]


def uv_side(bm, new_faces, region, delta, copy=False):
    """The faces an inset / edge extrusion makes have zero-area UVs lying exactly ON the outline they hang from,
    i.e. on the seam between two colours of the baked atlas: up close they flicker between both. Slide them
    `delta` (UV units = metres on the cage) into `region`, the faces they hang from (delta > 0: they read its
    texels), or out of it (delta < 0: what surrounds it). copy=True: take the UVs of `region` as they are
    (second band of an extrusion, hanging from a band that was already moved)."""
    from mathutils import Vector
    uvl = bm.loops.layers.uv.active
    if uvl is None or not (delta or copy):
        return
    reg = {f for f in region if f.is_valid}
    new = {f for f in new_faces if f.is_valid}
    for f in new_faces:
        if not f.is_valid:
            continue
        F = e0 = None
        for e in f.edges:
            for g in e.link_faces:
                if g in reg:
                    F, e0 = g, e
                    break
            if F is not None:
                break
        if F is None:
            continue
        uvF = {lp.vert: Vector(lp[uvl].uv) for lp in F.loops}
        a, b_ = uvF[e0.verts[0]], uvF[e0.verts[1]]
        if copy:
            tgt = {e0.verts[0]: a, e0.verts[1]: b_}
        else:
            t = b_ - a
            if t.length < 1e-9:
                continue
            n = Vector((-t.y, t.x)).normalized()
            c = sum(uvF.values(), Vector((0.0, 0.0))) / len(uvF)
            h = (c - (a + b_) / 2).dot(n)
            if h < 0:
                n, h = -n, -h
            if delta > 0:
                d = max(min(delta, 0.45 * h), min(delta, 0.0012))
            else:
                # outwards: only if the face on the other side belongs to the same UV island (same UVs at the
                # shared vertices) - past an island border there are no texels to read
                d = 0.0
                for e in f.edges:
                    if e is e0:
                        continue
                    for g in e.link_faces:
                        if g is f or g in reg or g in new:
                            continue
                        uvG = {lp.vert: Vector(lp[uvl].uv) for lp in g.loops}
                        hit = [v for v in e0.verts if any(o in uvG and (uvG[o] - uvF[v]).length < 1e-6
                                                         for o in [v] + [x.other_vert(v) for x in v.link_edges])]
                        if len(hit) == 2:
                            cg = sum(uvG.values(), Vector((0.0, 0.0))) / len(uvG)
                            hg = -(cg - (a + b_) / 2).dot(n)
                            if hg > 0:
                                d = -min(-delta, 0.45 * hg)
                        break
                    if d:
                        break
                if not d:
                    continue
            tgt = {e0.verts[0]: a + n * d, e0.verts[1]: b_ + n * d}
        fe = set(f.edges)
        for lp in f.loops:
            v = lp.vert
            if v in tgt:
                lp[uvl].uv = tgt[v]
                continue
            for e in v.link_edges:                       # outer vertex: hangs from one end of the shared edge
                o = e.other_vert(v)
                if e in fe and o in tgt:
                    lp[uvl].uv = tgt[o]
                    break


def emboss(bm, faces, depth=-0.012, chamfer=0.0012, mat=None, kind_layer=None, kind=2, floor_kind=None,
           uv_in=0.004, uv_out=0.0025):
    """Sink (depth < 0) or raise (depth > 0) a region: chamfered rim + straight wall + the region as floor / top.
    Returns (rim_faces, wall_faces). New faces get kind_layer = kind (the floor too when depth < 0, unless
    floor_kind is given). Walls read the texels of the region; the rim of a sunk region reads the panel around
    it (a painted edge), the rim of a raised one reads the region (see uv_side)."""
    faces = [f for f in faces if f.is_valid]
    if not faces:
        return [], []
    rim = []
    sgn = -1.0 if depth < 0 else 1.0
    if chamfer > 0:
        rim = _inset(bm, faces, chamfer, sgn * chamfer)
        uv_side(bm, rim, faces, -uv_out if depth < 0 else uv_in)
    d = depth - sgn * chamfer if chamfer > 0 else depth
    walls = _inset(bm, faces, 0.0, d)
    uv_side(bm, walls, faces, uv_in)
    if mat is not None:
        for f in walls + (faces if depth < 0 else []):
            f.material_index = mat
    if kind_layer is not None:
        for f in rim + walls:
            f[kind_layer] = kind
        fk = floor_kind if floor_kind is not None else (kind if depth < 0 else None)
        if fk is not None:
            for f in faces:
                f[kind_layer] = fk
    return rim, walls


def delete_faces(bm, faces):
    faces = [f for f in faces if f.is_valid]
    if faces:
        bmesh.ops.delete(bm, geom=faces, context="FACES")


def extrude_edges(bm, edges, move, mat=None, steps=1, kind_layer=None, kind=2):
    """Extrude open edges `steps` times; move(P (n, 3), N (n, 3) vertex normals of the source, step) -> new P.
    Returns (new_faces, last_edges)."""
    out = []
    edges = [e for e in edges if e.is_valid]
    nrm = None
    for s in range(1, steps + 1):
        if not edges:
            break
        src = []
        seen = set()
        for e in edges:
            for v in e.verts:
                if v not in seen:
                    seen.add(v)
                    src.append(v)
        if nrm is None:
            nrm = {v: np.array(v.normal[:]) for v in src}
        key = {}
        for v in src:
            key[tuple(round(c, 6) for c in v.co)] = v
        r = bmesh.ops.extrude_edge_only(bm, edges=edges)
        nv = [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]
        ne = [g for g in r["geom"] if isinstance(g, bmesh.types.BMEdge)]
        nf = [g for g in r["geom"] if isinstance(g, bmesh.types.BMFace)]
        P = np.array([v.co[:] for v in nv])
        N = np.array([nrm.get(key.get(tuple(round(c, 6) for c in v.co)), np.array((0.0, 0.0, 1.0))) for v in nv])
        Q = move(P, N, s)
        nn = {}
        for v, q, n_ in zip(nv, Q, N):
            v.co = q
            nn[v] = n_
        nrm = nn
        for f in nf:
            if mat is not None:
                f.material_index = mat
            if kind_layer is not None:
                f[kind_layer] = kind
        out += nf
        nvs = set(nv)
        edges = [e for e in ne if e.verts[0] in nvs and e.verts[1] in nvs]
    return out, edges


def fill(bm, edges, mat=None, kind_layer=None, kind=2):
    """Close a loop of open edges with a triangulated cap."""
    edges = [e for e in edges if e.is_valid]
    if len(edges) < 3:
        return []
    r = bmesh.ops.edgeloop_fill(bm, edges=edges)
    fs = r.get("faces", [])
    if fs:
        t = bmesh.ops.triangulate(bm, faces=fs, quad_method="BEAUTY", ngon_method="BEAUTY")
        fs = t["faces"]
    for f in fs:
        if mat is not None:
            f.material_index = mat
        if kind_layer is not None:
            f[kind_layer] = kind
    return fs


def split_off(bm, faces):
    """Move faces into a new bmesh (returned); they are removed from bm."""
    bm2 = copy_faces(bm, faces)
    bmesh.ops.delete(bm, geom=[f for f in faces if f.is_valid], context="FACES")
    return bm2


def copy_faces(bm, faces):
    faces = [f for f in faces if f.is_valid]
    bm.faces.index_update()
    keep = {f.index for f in faces}
    bm2 = bm.copy()
    bm2.faces.ensure_lookup_table()
    drop = [f for f in bm2.faces if f.index not in keep]
    if drop:
        bmesh.ops.delete(bm2, geom=drop, context="FACES")
    return bm2


def displace(bm, fn, mask=None):
    """fn(X, normals) -> offset vectors (n, 3)."""
    bm.normal_update()
    X, no = arrays(bm)
    d = np.asarray(fn(X, no), float)
    if mask is not None:
        d = d * np.asarray(mask(X, no), float)[:, None]
    mv = np.nonzero(np.abs(d).sum(axis=1) > 1e-9)[0]
    for i in mv:
        bm.verts[i].co = X[i, :3] + d[i]
    bm.normal_update()


# --------------------------------------------------------------------------- shading
def store_normals(bm, name="v_n0"):
    """Remember the smooth vertex normals of the clean surface (before grooves / lips / buckets)."""
    bm.normal_update()
    ln = bm.verts.layers.float_vector.get(name) or bm.verts.layers.float_vector.new(name)
    for v in bm.verts:
        v[ln] = v.normal
    return ln


def apply_normals(ob, kind_name="f_kind", normal_name="v_n0"):
    """Custom normals: faces of kind 0 use the stored clean-surface normals; every other face is smoothed only
    with its own kind (rim / wall / lip), so panel edges stay crisp and panels stay smooth."""
    me = ob.data
    nl = len(me.loops)
    if nl == 0:
        return
    npoly = len(me.polygons)
    kind = np.zeros(npoly, dtype=np.int32)
    a = me.attributes.get(kind_name)
    if a is not None:
        a.data.foreach_get("value", kind)
    n0 = np.zeros(len(me.vertices) * 3)
    a = me.attributes.get(normal_name)
    has_n0 = a is not None
    if has_n0:
        a.data.foreach_get("vector", n0)
    n0 = n0.reshape(-1, 3)
    lv = np.empty(nl, dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    lt = np.empty(npoly, dtype=np.int64)
    me.polygons.foreach_get("loop_total", lt)
    lp = np.repeat(np.arange(npoly), lt)
    fn = np.empty(npoly * 3)
    me.polygons.foreach_get("normal", fn)
    fn = fn.reshape(-1, 3)
    fa = np.empty(npoly)
    me.polygons.foreach_get("area", fa)
    lk = kind[lp]
    out = np.zeros((nl, 3))
    nv = len(me.vertices)
    for k in np.unique(kind):
        sel = lk == k
        if k == 0 and has_n0:
            out[sel] = n0[lv[sel]]
            bad = sel & (np.linalg.norm(out, axis=1) < 1e-6)
            if bad.any():
                out[bad] = fn[lp[bad]]
            continue
        acc = np.zeros((nv, 3))
        np.add.at(acc, lv[sel], fn[lp[sel]] * fa[lp[sel]][:, None])
        avg = acc[lv[sel]]
        avg = avg / np.maximum(np.linalg.norm(avg, axis=1), 1e-12)[:, None]
        own = fn[lp[sel]]
        dot = np.einsum("ij,ij->i", avg, own)
        out[sel] = np.where((dot > 0.5)[:, None], avg, own)   # no smoothing across sharp folds (wall / floor)
    out = out / np.maximum(np.linalg.norm(out, axis=1), 1e-12)[:, None]
    me.polygons.foreach_set("use_smooth", [True] * npoly)
    me.normals_split_custom_set([tuple(n) for n in out])
    me.update()
