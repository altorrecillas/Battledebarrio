"""Lightmap UV1 generation for architectural meshes (pure numpy, no Blender UV operators).

Faces are grouped into islands = connected regions of coplanar faces (normal within ~3 deg, plane offset
within 2 cm; connectivity by touching bounding rectangles, so T-junctions do not split islands). Each island is
projected onto its plane (axis-aligned basis), optionally scaled by an importance factor, and packed as a
rectangle with a shelf packer. The texel density is uniform (times importance) and found by bisection so the
atlas is ~full.
Curved surfaces (vaults) can opt out: faces with a group id (`grp` > 0, from the 'lm_island' face attribute) form
ONE island per id, laid out by their own unrolled UV0 (`src`, metres) instead of one planar island per facet.
"""
import math

import numpy as np


class UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[b] = a


def plane_basis(n):
    n = n / (np.linalg.norm(n) + 1e-12)
    if abs(n[2]) > 0.9:          # horizontal (blender z up): u = x, v = y
        u = np.array([1.0, 0.0, 0.0])
    else:                        # walls: u horizontal along the wall, v = up
        u = np.cross(np.array([0.0, 0.0, 1.0]), n)
        u /= np.linalg.norm(u) + 1e-12
    v = np.cross(n, u)
    return u, v


def islands_of(co, loops_start, loops_total, loop_vi, normals, max_tile=14.0, skip=None):
    """Returns list of (face_ids, u_axis, v_axis). co: (V,3) blender coords. skip: faces left out (bool per face)."""
    nf = len(loops_start)
    keyn = np.round(normals * 24).astype(np.int64)
    centers = np.zeros((nf, 3))
    for f in range(nf):
        vi = loop_vi[loops_start[f]:loops_start[f] + loops_total[f]]
        centers[f] = co[vi].mean(0)
    d = np.einsum('ij,ij->i', normals, centers)
    keyd = np.round(d / 0.02).astype(np.int64)
    groups = {}
    for f in range(nf):
        if skip is not None and skip[f]:
            continue
        groups.setdefault((keyn[f, 0], keyn[f, 1], keyn[f, 2], keyd[f]), []).append(f)
    out = []
    for key, fs in groups.items():
        n = normals[fs[0]]
        u, v = plane_basis(n)
        # 2D bounding rects of each face
        rects = []
        for f in fs:
            vi = loop_vi[loops_start[f]:loops_start[f] + loops_total[f]]
            p = co[vi]
            pu, pv = p @ u, p @ v
            rects.append((pu.min(), pv.min(), pu.max(), pv.max()))
        rects = np.array(rects)
        uf = UF(len(fs))
        # spatial hash on 2 m cells
        cell = 2.0
        buckets = {}
        for i, (a, b, c, e) in enumerate(rects):
            for gx in range(int(math.floor(a / cell)), int(math.floor(c / cell)) + 1):
                for gy in range(int(math.floor(b / cell)), int(math.floor(e / cell)) + 1):
                    buckets.setdefault((gx, gy), []).append(i)
        tol = 0.01
        for lst in buckets.values():
            for ii in range(len(lst)):
                i = lst[ii]
                a, b, c, e = rects[i]
                for jj in range(ii + 1, len(lst)):
                    j = lst[jj]
                    a2, b2, c2, e2 = rects[j]
                    if a <= c2 + tol and a2 <= c + tol and b <= e2 + tol and b2 <= e + tol:
                        uf.union(i, j)
        comp = {}
        for i in range(len(fs)):
            comp.setdefault(uf.find(i), []).append(i)
        for members in comp.values():
            # split big islands into tiles (by face centre) so packing stays flexible
            r = rects[members]
            w = r[:, 2].max() - r[:, 0].min()
            h = r[:, 3].max() - r[:, 1].min()
            if w > max_tile or h > max_tile:
                tiles = {}
                for i in members:
                    cu = (rects[i, 0] + rects[i, 2]) * 0.5
                    cv = (rects[i, 1] + rects[i, 3]) * 0.5
                    tiles.setdefault((int(cu // max_tile), int(cv // max_tile)), []).append(fs[i])
                for t in tiles.values():
                    out.append((t, u, v))
            else:
                out.append(([fs[i] for i in members], u, v))
    return out


def shelf_pack(sizes, W):
    """sizes: list of (w, h) in texels (ints). Returns positions or None if it does not fit in W x W."""
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], -sizes[i][0]))
    pos = [None] * len(sizes)
    x = y = 0
    row_h = 0
    for i in order:
        w, h = sizes[i]
        if w > W:
            return None
        if x + w > W:
            y += row_h
            x = 0
            row_h = 0
        if y + h > W:
            return None
        pos[i] = (x, y)
        x += w
        row_h = max(row_h, h)
    return pos


def pack(objs_data, size, margin=3, min_tex=3):
    """objs_data: list of dict(co, ls, lt, lvi, nrm, imp(face importance array)).
    Returns (per-object loop UV arrays, texels_per_metre, island count, atlas use, packing cells)."""
    isl = []        # (obj index, faces, u, v, umin, vmin, w_m, h_m, importance); u = None: laid out by od['src']
    for oi, od in enumerate(objs_data):
        grp = od.get('grp')
        skip = (grp > 0) if grp is not None else None
        for (fs, u, v) in islands_of(od['co'], od['ls'], od['lt'], od['lvi'], od['nrm'], skip=skip):
            pts = np.concatenate([od['co'][od['lvi'][od['ls'][f]:od['ls'][f] + od['lt'][f]]] for f in fs])
            pu, pv = pts @ u, pts @ v
            imp = float(np.max(od['imp'][fs]))
            isl.append((oi, fs, u, v, pu.min(), pv.min(), pu.max() - pu.min(), pv.max() - pv.min(), imp))
        if grp is not None:
            # unrolled curved surfaces: one island per id, 2D coords = the faces' own UV0 (metres)
            for g in sorted(set(int(x) for x in grp[grp > 0])):
                fs = [int(f) for f in np.nonzero(grp == g)[0]]
                q = np.concatenate([od['src'][od['ls'][f]:od['ls'][f] + od['lt'][f]] for f in fs])
                imp = float(np.max(od['imp'][fs]))
                isl.append((oi, fs, None, None, q[:, 0].min(), q[:, 1].min(), np.ptp(q[:, 0]), np.ptp(q[:, 1]), imp))

    def sizes_for(s):
        return [(max(min_tex, int(math.ceil(w * s * k))) + 2 * margin, max(min_tex, int(math.ceil(h * s * k))) + 2 * margin)
                for (_, _, _, _, _, _, w, h, k) in isl]

    lo, hi = 0.5, 64.0
    best = None
    for _ in range(22):
        mid = (lo + hi) / 2
        p = shelf_pack(sizes_for(mid), size)
        if p is None:
            hi = mid
        else:
            lo = mid
            best = (mid, p)
    s, pos = best
    szs = sizes_for(s)
    uvs = [np.zeros((len(od['lvi']), 2), np.float32) for od in objs_data]
    for k, (oi, fs, u, v, umin, vmin, w, h, imp) in enumerate(isl):
        od = objs_data[oi]
        x0, y0 = pos[k]
        tw, th = szs[k][0] - 2 * margin, szs[k][1] - 2 * margin
        sx = tw / max(w, 1e-6)
        sy = th / max(h, 1e-6)
        for f in fs:
            a = od['ls'][f]
            b = a + od['lt'][f]
            if u is None:
                q = od['src'][a:b]
                pu, pv = q[:, 0], q[:, 1]
            else:
                p = od['co'][od['lvi'][a:b]]
                pu, pv = p @ u, p @ v
            uu = (pu - umin) * sx + x0 + margin
            vv = (pv - vmin) * sy + y0 + margin
            uvs[oi][a:b, 0] = uu / size
            uvs[oi][a:b, 1] = vv / size
    used = sum(a * b for a, b in szs) / float(size * size)
    # packing cells in texels (x, y, w, h incl. margins; y counts from the bottom row like Blender's pixels):
    # one plane each, used by lmfilter to smooth noise without crossing islands
    cells = [(int(pos[k][0]), int(pos[k][1]), int(szs[k][0]), int(szs[k][1])) for k in range(len(isl))]
    return uvs, s, len(isl), used, cells
