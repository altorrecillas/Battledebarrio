"""Ground surfaces from prioritised rectangular zones.

zones: list of dict(rect=(x0, z0, x1, z1), mat, y=0.0, tint=(r,g,b), prio, surface)
The plane is split on the union grid of all zone edges; each grid cell takes the highest-priority zone
covering it; cells are merged into maximal rectangles per (mat, y, tint). Vertical faces are added where
neighbouring cells have different heights (curbs), using the `curb` material on the raised side.
"""
from . import palette as PAL


def build_ground(B, zones, bounds, curb_mat='curb'):
    x0b, z0b, x1b, z1b = bounds
    xs = {x0b, x1b}
    zs = {z0b, z1b}
    for zn in zones:
        a, b, c, d = zn['rect']
        for v in (a, c):
            if x0b <= v <= x1b:
                xs.add(round(v, 4))
        for v in (b, d):
            if z0b <= v <= z1b:
                zs.add(round(v, 4))
    xs = sorted(xs)
    zs = sorted(zs)
    nx, nz = len(xs) - 1, len(zs) - 1
    order = sorted(range(len(zones)), key=lambda i: zones[i].get('prio', 0))
    grid = [[None] * nx for _ in range(nz)]
    for j in range(nz):
        cz = (zs[j] + zs[j + 1]) * 0.5
        for i in range(nx):
            cx = (xs[i] + xs[i + 1]) * 0.5
            best = None
            for k in order:
                a, b, c, d = zones[k]['rect']
                if a <= cx <= c and b <= cz <= d:
                    best = k
            grid[j][i] = best
    # merge cells with identical zone index into rectangles
    used = [[False] * nx for _ in range(nz)]
    rects = []
    for j in range(nz):
        i = 0
        while i < nx:
            k = grid[j][i]
            if k is None or used[j][i]:
                i += 1
                continue
            i1 = i
            while i1 + 1 < nx and grid[j][i1 + 1] == k and not used[j][i1 + 1]:
                i1 += 1
            j1 = j
            while j1 + 1 < nz and all(grid[j1 + 1][q] == k and not used[j1 + 1][q] for q in range(i, i1 + 1)):
                j1 += 1
            for jj in range(j, j1 + 1):
                for q in range(i, i1 + 1):
                    used[jj][q] = True
            rects.append((k, xs[i], zs[j], xs[i1 + 1], zs[j1 + 1]))
            i = i1 + 1
    for (k, a, b, c, d) in rects:
        zn = zones[k]
        if zn['mat'] is None:
            continue
        y = zn.get('y', 0.0)
        tint = PAL.rgba(zn.get('tint', (1.0, 1.0, 1.0)))
        mode = zn.get('mode', 'lm')
        # split very large rectangles so that lightmap texel density stays even and culling works
        for (sa, sb, sc, sd) in split_rect(a, b, c, d, 18.0):
            B.poly(zn['mat'], [(sa, y, sd), (sc, y, sd), (sc, y, sb), (sa, y, sb)], tint, mode)
    # curbs: vertical faces between cells of different height
    def h_at(j, i):
        k = grid[j][i]
        return None if k is None or zones[k]['mat'] is None else zones[k].get('y', 0.0)
    cc = PAL.rgba((0.95, 0.95, 0.95))
    for j in range(nz):
        for i in range(nx):
            h = h_at(j, i)
            if h is None:
                continue
            # east neighbour
            if i + 1 < nx:
                h2 = h_at(j, i + 1)
                if h2 is not None and abs(h - h2) > 1e-3:
                    x = xs[i + 1]
                    lo, hi = min(h, h2), max(h, h2)
                    if h > h2:   # face looks +X
                        pts = [(x, lo, zs[j + 1]), (x, lo, zs[j]), (x, hi, zs[j]), (x, hi, zs[j + 1])]
                    else:
                        pts = [(x, lo, zs[j]), (x, lo, zs[j + 1]), (x, hi, zs[j + 1]), (x, hi, zs[j])]
                    B.poly(curb_mat, pts, cc, 'lm')
            if j + 1 < nz:
                h2 = h_at(j + 1, i)
                if h2 is not None and abs(h - h2) > 1e-3:
                    z = zs[j + 1]
                    lo, hi = min(h, h2), max(h, h2)
                    if h > h2:   # face looks +Z
                        pts = [(xs[i], lo, z), (xs[i + 1], lo, z), (xs[i + 1], hi, z), (xs[i], hi, z)]
                    else:
                        pts = [(xs[i + 1], lo, z), (xs[i], lo, z), (xs[i], hi, z), (xs[i + 1], hi, z)]
                    B.poly(curb_mat, pts, cc, 'lm')
    return grid, xs, zs


def split_rect(a, b, c, d, maxs):
    nx = max(1, int((c - a) / maxs + 0.999))
    nz = max(1, int((d - b) / maxs + 0.999))
    out = []
    for i in range(nx):
        for j in range(nz):
            out.append((a + (c - a) * i / nx, b + (d - b) * j / nz, a + (c - a) * (i + 1) / nx, b + (d - b) * (j + 1) / nz))
    return out


def curb_zones(rect, width, y, sides='NESW', mat='curb', prio=50):
    """Granite curb strips along the inside edges of a raised rectangle."""
    x0, z0, x1, z1 = rect
    out = []
    if 'N' in sides:
        out.append(dict(rect=(x0, z0, x1, z0 + width), mat=mat, y=y, prio=prio))
    if 'S' in sides:
        out.append(dict(rect=(x0, z1 - width, x1, z1), mat=mat, y=y, prio=prio))
    if 'W' in sides:
        out.append(dict(rect=(x0, z0, x0 + width, z1), mat=mat, y=y, prio=prio))
    if 'E' in sides:
        out.append(dict(rect=(x1 - width, z0, x1, z1), mat=mat, y=y, prio=prio))
    return out
