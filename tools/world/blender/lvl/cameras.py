"""Menu camera clearance check: no foliage within ~3 m of the camera path, no solid geometry within 0.6 m,
and no foliage / parasol in the first metres of the view ray (would fill the screen with cut-out leaves)."""
import math

from . import props as PR


def _box_dist(p, mn, mx):
    dx = max(mn[0] - p[0], 0.0, p[0] - mx[0])
    dy = max(mn[1] - p[1], 0.0, p[1] - mx[1])
    dz = max(mn[2] - p[2], 0.0, p[2] - mx[2])
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def _obox_dist(p, c, size, yaw):
    # local coordinates (yaw about +Y, frame U=(cos,0,-sin), W=(sin,0,cos))
    rx, ry, rz = p[0] - c[0], p[1] - c[1], p[2] - c[2]
    cs, sn = math.cos(yaw), math.sin(yaw)
    lu = rx * cs - rz * sn
    lw = rx * sn + rz * cs
    hx, hz = size[0] / 2, size[2] / 2
    return _box_dist((lu, ry, lw), (-hx, 0.0, -hz), (hx, size[1], hz))


def solids(B, ctx, kit):
    out = []
    for c in B.colliders:
        if not c.get('solid'):
            continue
        if c['kind'] == 'box':
            out.append(('box', c['min'], c['max']))
        elif c['kind'] == 'obox':
            out.append(('obox', c['center'], c['size'], c['yaw']))
    for p in ctx.props:
        if p.get('kind') == 'kit' and p.get('id') in kit:
            s = kit[p['id']].get('size', [2, 1.5, 4])
            out.append(('obox', p['pos'], s, p.get('yaw', 0.0)))
    return out


def dist_solid(p, S):
    best = 1e9
    for s in S:
        d = _box_dist(p, s[1], s[2]) if s[0] == 'box' else _obox_dist(p, s[1], s[2], s[3])
        best = min(best, d)
    return best


def dist_foliage(p):
    best, what = 1e9, None
    for (kind, c, r) in PR.OBSTACLES:
        d = math.dist(p, c) - r
        if d < best:
            best, what = d, (kind, c)
    return best, what


def check(B, ctx, cams, kit, verbose=True):
    S = solids(B, ctx, kit)
    ok = True
    for i, cam in enumerate(cams):
        f, t, g = cam['frm'], cam['to'], cam['target']
        worst_f, worst_s, worst_v = (1e9, None), 1e9, (1e9, None)
        for k in range(41):
            u = k / 40
            p = tuple(f[j] + (t[j] - f[j]) * u for j in range(3))
            worst_f = min(worst_f, dist_foliage(p), key=lambda x: x[0])
            worst_s = min(worst_s, dist_solid(p, S))
            d = [g[j] - p[j] for j in range(3)]
            L = math.sqrt(sum(x * x for x in d))
            for m in range(1, 9):
                q = tuple(p[j] + d[j] / L * m * 0.5 for j in range(3))
                worst_v = min(worst_v, dist_foliage(q), key=lambda x: x[0])
        good = worst_f[0] >= 2.5 and worst_s >= 0.6 and worst_v[0] >= 0.5
        ok = ok and good
        if verbose:
            print(f'[cam {i}] {"ok " if good else "BAD"} foliage {worst_f[0]:.2f} m {worst_f[1]} | solid {worst_s:.2f} m | '
                  f'view-ray foliage {worst_v[0]:.2f} m {worst_v[1]}')
    return ok
