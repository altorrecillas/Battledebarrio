"""Polígonos 2D en Python puro para plantas irregulares: triangulación por orejas con agujeros, área, punto dentro,
solape de aristas (medianeras) y recorte por la altura del vecino. Plano (x, z) del juego (z hacia el sur)."""
import math

EPS = 1e-9


def area(r):
    """Área con signo de sum(x0*z1 - x1*z0)/2 (> 0 = horario visto en el mapa, z hacia abajo)."""
    return 0.5 * sum(r[i - 1][0] * r[i][1] - r[i][0] * r[i - 1][1] for i in range(len(r)))


def limpia(r, tol=0.02):
    """Quita vértices repetidos y colineales (tolerancia en metros)."""
    out = [p for i, p in enumerate(r) if math.hypot(p[0] - r[i - 1][0], p[1] - r[i - 1][1]) > tol]
    cambio = True
    while cambio and len(out) > 3:
        cambio = False
        for i in range(len(out)):
            a, b, c = out[i - 1], out[i], out[(i + 1) % len(out)]
            L = math.hypot(c[0] - a[0], c[1] - a[1])
            if L < 1e-6 or abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / L < tol * 0.5:
                out.pop(i)
                cambio = True
                break
    return out


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _dentro_tri(p, a, b, c):
    d1, d2, d3 = _cross(a, b, p), _cross(b, c, p), _cross(c, a, p)
    return (d1 >= -EPS and d2 >= -EPS and d3 >= -EPS)


def triangula(rings):
    """rings[0] = contorno, el resto agujeros. Devuelve (pts, tris) con tris de área positiva (mismo signo que area()>0)."""
    ext = [tuple(p) for p in rings[0]]
    if area(ext) < 0:
        ext.reverse()
    holes = []
    for h in rings[1:]:
        h = [tuple(p) for p in h]
        if area(h) > 0:
            h.reverse()
        holes.append(h)
    # puentes a los agujeros: del vértice más a la derecha del agujero al vértice visible más cercano del contorno
    holes.sort(key=lambda h: -max(p[0] for p in h))
    poly = ext
    for h in holes:
        hi = max(range(len(h)), key=lambda i: h[i][0])
        hp = h[hi]
        best = None
        for i, q in enumerate(poly):
            ok = True
            for ring in [poly] + holes:
                n = len(ring)
                for k in range(n):
                    a, b = ring[k], ring[(k + 1) % n]
                    if hp in (a, b) or q in (a, b):
                        continue
                    if _cross(hp, q, a) * _cross(hp, q, b) < -EPS and _cross(a, b, hp) * _cross(a, b, q) < -EPS:
                        ok = False
                        break
                if not ok:
                    break
            if ok:
                d = math.hypot(q[0] - hp[0], q[1] - hp[1])
                if best is None or d < best[0]:
                    best = (d, i)
        i = best[1]
        poly = poly[:i + 1] + h[hi:] + h[:hi + 1] + poly[i:]
    pts = poly
    idx = list(range(len(pts)))
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        n = len(idx)
        best = None
        for k in range(n):
            ia, ib, ic = idx[k - 1], idx[k], idx[(k + 1) % n]
            a, b, c = pts[ia], pts[ib], pts[ic]
            cr = _cross(a, b, c)
            if cr <= EPS:
                continue
            if any(_dentro_tri(pts[j], a, b, c) for j in idx if j not in (ia, ib, ic) and pts[j] not in (a, b, c)):
                continue
            # calidad: evita astillas (ángulo mínimo mayor)
            la, lb, lc = math.dist(b, c), math.dist(a, c), math.dist(a, b)
            q = cr / (max(la, lb, lc) ** 2)
            if best is None or q > best[0]:
                best = (q, k)
        if best is None:      # degenerado: quita el vértice más plano
            k = min(range(n), key=lambda k: abs(_cross(pts[idx[k - 1]], pts[idx[k]], pts[idx[(k + 1) % n]])))
            idx.pop(k)
            continue
        k = best[1]
        tris.append((idx[k - 1], idx[k], idx[(k + 1) % n]))
        idx.pop(k)
    if len(idx) == 3 and _cross(pts[idx[0]], pts[idx[1]], pts[idx[2]]) > EPS:
        tris.append(tuple(idx))
    return pts, tris


def dentro(p, r):
    x, z = p
    c = False
    for i in range(len(r)):
        (x0, z0), (x1, z1) = r[i - 1], r[i]
        if (z0 > z) != (z1 > z) and x < (x1 - x0) * (z - z0) / (z1 - z0) + x0:
            c = not c
    return c


def solapes(a, b, ring, tol=0.12, ang=0.12):
    """Tramos [(t0, t1)] (metros desde a) del segmento a-b que comparte con alguna arista de `ring` (medianera)."""
    L = math.dist(a, b)
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    out = []
    for i in range(len(ring)):
        p, q = ring[i - 1], ring[i]
        l2 = math.dist(p, q)
        if l2 < 1e-6:
            continue
        v = ((q[0] - p[0]) / l2, (q[1] - p[1]) / l2)
        if abs(u[0] * v[1] - u[1] * v[0]) > ang:
            continue
        dp = (p[0] - a[0]) * -u[1] + (p[1] - a[1]) * u[0]
        dq = (q[0] - a[0]) * -u[1] + (q[1] - a[1]) * u[0]
        if abs(dp + dq) * 0.5 > tol:
            continue
        t0 = (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]
        t1 = (q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1]
        t0, t1 = max(0.0, min(t0, t1)), min(L, max(t0, t1))
        if t1 - t0 > 0.05:
            out.append((t0, t1))
    return out
