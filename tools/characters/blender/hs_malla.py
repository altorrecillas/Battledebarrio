# Battle de Barrio - utilidades de malla en numpy puro para cabezas y manos (sin bpy: sirve con python3 -I y en Blender):
# subdivisión de Catmull-Clark como operador reutilizable (misma topología → posiciones, UV, pesos, máscaras…),
# normales, vecindad, desplegado UV «tan rígido como sea posible» con densidad por zona y rasterizado vectorizado.
import numpy as np


# ------------------------------------------------------------------------------------------------ topología
class Topo:
    """Malla de cuadriláteros (F,4). Un triángulo se da repitiendo el último vértice."""

    def __init__(self, faces, nv):
        self.f = np.asarray(faces, dtype=np.int64)
        self.nv = int(nv)
        f = self.f
        a = f.reshape(-1)
        b = np.roll(f, -1, axis=1).reshape(-1)
        face = np.repeat(np.arange(len(f)), 4)
        ok = a != b
        self.he_ok = ok
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        key = lo * nv + hi
        key[~ok] = -1
        uq, inv = np.unique(key, return_inverse=True)
        base = 1 if uq[0] == -1 else 0
        self.edges = np.stack([uq[base:] // nv, uq[base:] % nv], 1)
        self.he_edge = inv - base                      # arista de cada media arista (-1 = degenerada)
        self.he_face = face
        self.ecount = np.bincount(self.he_edge[ok], minlength=len(self.edges))
        self.boundary = self.ecount == 1

    def subdiv(self):
        """Operador de un nivel. Devuelve (Topo fina, función que lleva un atributo por vértice (nv, C) al nivel fino)."""
        f, nv, E = self.f, self.nv, self.edges
        nf, ne = len(f), len(E)
        ok = self.he_ok
        tri = ~ok.reshape(-1, 4).all(axis=1)
        val = np.zeros(nv)
        np.add.at(val, E.reshape(-1), 1.0)
        fcnt = np.zeros(nv)
        for k in range(4):
            keep = np.ones(nf, bool) if k < 3 else ~tri
            np.add.at(fcnt, f[keep, k], 1.0)
        bv = np.zeros(nv, bool)
        bv[E[self.boundary].reshape(-1)] = True
        bval = np.zeros(nv)
        np.add.at(bval, E[self.boundary].reshape(-1), 1.0)

        def lift(X, liso=True):
            X = np.asarray(X, dtype=np.float64)
            flat = X.ndim == 1
            if flat:
                X = X[:, None]
            C = X.shape[1]
            fp = X[f].sum(axis=1)
            fp[tri] -= X[f[tri, 3]]
            fp /= np.where(tri, 3.0, 4.0)[:, None]
            mid = X[E].mean(axis=1)
            if liso:
                acc = np.zeros((ne, C))
                h = np.nonzero(ok)[0]
                np.add.at(acc, self.he_edge[h], fp[self.he_face[h]])
                ep = np.where(self.boundary[:, None], mid, 0.5 * mid + 0.25 * acc)
                # vértices
                F = np.zeros((nv, C))
                for k in range(4):
                    keep = np.ones(nf, bool) if k < 3 else ~tri
                    np.add.at(F, f[keep, k], fp[keep])
                F /= np.maximum(fcnt, 1)[:, None]
                R = np.zeros((nv, C))
                np.add.at(R, E[:, 0], mid)
                np.add.at(R, E[:, 1], mid)
                R /= np.maximum(val, 1)[:, None]
                n = np.maximum(val, 1)[:, None]
                vp = (F + 2 * R + (n - 3) * X) / n
                B = np.zeros((nv, C))
                be = E[self.boundary]
                np.add.at(B, be[:, 0], X[be[:, 1]])
                np.add.at(B, be[:, 1], X[be[:, 0]])
                vb = 0.75 * X + 0.25 * B / np.maximum(bval, 1)[:, None]
                vp = np.where((bv & (bval == 2))[:, None], vb, np.where(bv[:, None], X, vp))
            else:
                ep, vp = mid, X
            out = np.concatenate([vp, ep, fp])
            return out[:, 0] if flat else out
        # caras nuevas
        he = self.he_edge.reshape(-1, 4) + nv
        fc = np.arange(nf) + nv + ne
        q = []
        for k in range(4):
            keep = np.ones(nf, bool) if k < 3 else ~tri
            prev = he[:, (k + 3) % 4].copy()
            if k == 0:
                prev[tri] = he[tri, 2]
            q.append(np.stack([f[:, k], he[:, k], fc, prev], 1)[keep])
        order = np.concatenate([np.nonzero(np.ones(nf, bool) if k < 3 else ~tri)[0] for k in range(4)])
        nfaces = np.concatenate(q)
        T = Topo(nfaces, nv + ne + nf)
        T.parent = order
        return T, lift

    def tris(self):
        """Triángulos (los degenerados se quitan) y cara de cada uno."""
        f = self.f
        t = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])
        p = np.concatenate([np.arange(len(f))] * 2)
        k = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
        return t[k], p[k]


def vnormals(P, tris):
    n = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
    out = np.zeros_like(P)
    for k in range(3):
        for c in range(3):
            out[:, c] += np.bincount(tris[:, k], n[:, c], minlength=len(P))
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-20)


def smooth_attr(X, edges, iters=1, k=0.5, w=None):
    X = np.asarray(X, dtype=np.float64)
    flat = X.ndim == 1
    if flat:
        X = X[:, None]
    n = len(X)
    deg = np.bincount(edges.reshape(-1), minlength=n)[:, None]
    for _ in range(iters):
        acc = np.stack([np.bincount(edges[:, 0], X[edges[:, 1], c], minlength=n) +
                        np.bincount(edges[:, 1], X[edges[:, 0], c], minlength=n) for c in range(X.shape[1])], 1)
        d = (acc / np.maximum(deg, 1) - X) * k
        X = X + (d if w is None else d * w[:, None])
    return X[:, 0] if flat else X


# ------------------------------------------------------------------------------------------------ desplegado UV
def arap_uv(P, tris, uv0, scale, iters=30, reg=1e-9, weld=None):
    """Desplegado ARAP: cada triángulo busca su forma 3D escalada por scale (por triángulo). uv0: arranque (nv,2).
    Matriz densa (hasta ~6000 vértices). weld: índice del vértice que manda sobre cada uno (membranas de los agujeros)."""
    nv = len(P)
    p0, p1, p2 = P[tris[:, 0]], P[tris[:, 1]], P[tris[:, 2]]
    e1, e2 = p1 - p0, p2 - p0
    l1 = np.linalg.norm(e1, axis=1)
    x = e1 / np.maximum(l1, 1e-12)[:, None]
    nrm = np.cross(e1, e2)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-20)
    y = np.cross(nrm, x)
    L = np.zeros((len(tris), 3, 2))
    L[:, 1, 0] = l1
    L[:, 2, 0] = (e2 * x).sum(1)
    L[:, 2, 1] = (e2 * y).sum(1)
    L *= np.asarray(scale)[:, None, None]
    # cotangentes (de la forma local)
    cot = np.zeros((len(tris), 3))
    for k in range(3):
        a = L[:, (k + 1) % 3] - L[:, k]
        b = L[:, (k + 2) % 3] - L[:, k]
        cr = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
        cot[:, k] = np.clip((a * b).sum(1) / np.maximum(cr, 1e-14), 0.02, 12.0)
    if weld is not None:
        used, idx = np.unique(weld, return_inverse=True)
        tris = idx[tris]
        U_all, uv0, nv = uv0, uv0[used], len(used)
    A = np.zeros((nv, nv), dtype=np.float64)
    for k in range(3):                                 # la arista (i,j) opuesta al vértice k
        i, j = tris[:, (k + 1) % 3], tris[:, (k + 2) % 3]
        w = cot[:, k]
        np.add.at(A, (i, i), w)
        np.add.at(A, (j, j), w)
        np.add.at(A, (i, j), -w)
        np.add.at(A, (j, i), -w)
    A[np.arange(nv), np.arange(nv)] += reg + 1e-7 * np.trace(A) / nv
    Ainv = np.linalg.inv(A)
    U = uv0.copy()
    for it in range(iters):
        S = np.zeros((len(tris), 2, 2))
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            dl = L[:, i] - L[:, j]
            du = U[tris[:, i]] - U[tris[:, j]]
            S += cot[:, k][:, None, None] * du[:, :, None] * dl[:, None, :]
        # rotación 2D más cercana (sin reflejar)
        c = S[:, 0, 0] + S[:, 1, 1]
        s = S[:, 1, 0] - S[:, 0, 1]
        n = np.maximum(np.hypot(c, s), 1e-20)
        c, s = c / n, s / n
        R = np.stack([np.stack([c, -s], 1), np.stack([s, c], 1)], 1)
        rhs = np.zeros((nv, 2))
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            d = cot[:, k][:, None] * np.einsum('tab,tb->ta', R, L[:, i] - L[:, j])
            np.add.at(rhs, tris[:, i], d)
            np.add.at(rhs, tris[:, j], -d)
        rhs += (1e-7 * np.trace(A) / nv) * U
        U = Ainv @ rhs
    return U if weld is None else U[idx]


def cruz(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def flips(U, tris):
    a, b = U[tris[:, 1]] - U[tris[:, 0]], U[tris[:, 2]] - U[tris[:, 0]]
    return (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) <= 0


# ------------------------------------------------------------------------------------------------ rasterizado
def raster(uv, W, H, chunk=60000):
    """uv (T,3,2) en [0,1]² → tid (H,W) y bary (H,W,3); fila 0 = v 1. Vectorizado por tamaños de caja."""
    X = uv[:, :, 0] * W - 0.5
    Y = (1.0 - uv[:, :, 1]) * H - 0.5
    x0 = np.clip(np.floor(X.min(1)), 0, W - 1).astype(np.int64)
    x1 = np.clip(np.ceil(X.max(1)), 0, W - 1).astype(np.int64)
    y0 = np.clip(np.floor(Y.min(1)), 0, H - 1).astype(np.int64)
    y1 = np.clip(np.ceil(Y.max(1)), 0, H - 1).astype(np.int64)
    tid = np.full(W * H, -1, dtype=np.int32)
    bary = np.zeros((W * H, 3), dtype=np.float32)
    den = (Y[:, 1] - Y[:, 2]) * (X[:, 0] - X[:, 2]) + (X[:, 2] - X[:, 1]) * (Y[:, 0] - Y[:, 2])
    good = np.abs(den) > 1e-12
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    cls = np.maximum(bw, bh)
    lim = [2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192]
    lo = 0
    for hi in lim:
        ids = np.nonzero(good & (cls > lo) & (cls <= hi))[0]
        lo = hi
        n = hi * hi
        step = max(1, chunk * 64 // n)
        gx, gy = np.meshgrid(np.arange(hi), np.arange(hi))
        gx, gy = gx.reshape(-1), gy.reshape(-1)
        for s in range(0, len(ids), step):
            t = ids[s:s + step]
            px = x0[t][:, None] + gx[None]
            py = y0[t][:, None] + gy[None]
            ax, ay, bx, by, cx, cy = (X[t, 0], Y[t, 0], X[t, 1], Y[t, 1], X[t, 2], Y[t, 2])
            d = den[t][:, None]
            l0 = ((by - cy)[:, None] * (px - cx[:, None]) + (cx - bx)[:, None] * (py - cy[:, None])) / d
            l1 = ((cy - ay)[:, None] * (px - cx[:, None]) + (ax - cx)[:, None] * (py - cy[:, None])) / d
            l2 = 1 - l0 - l1
            e = -1e-4
            ins = (l0 >= e) & (l1 >= e) & (l2 >= e) & (px < W) & (py < H)
            r, c = np.nonzero(ins)
            k = py[r, c] * W + px[r, c]
            tid[k] = t[r]
            bary[k, 0] = l0[r, c]
            bary[k, 1] = l1[r, c]
            bary[k, 2] = l2[r, c]
    return tid.reshape(H, W), bary.reshape(H, W, 3)


def rellena(tid, bary, uv, W, H, rings=2):
    """Anillos de borde (como hs_tex.conservative_fill, no cuadrado) con baricéntricas recortadas al triángulo."""
    for _ in range(rings):
        empty = tid < 0
        nb = np.full(tid.shape, -1, dtype=np.int32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(np.roll(tid, dy, 0), dx, 1)
            take = empty & (nb < 0) & (sh >= 0)
            nb[take] = sh[take]
        ys, xs = np.nonzero(empty & (nb >= 0))
        if len(ys) == 0:
            break
        t = nb[ys, xs]
        X = uv[t][:, :, 0] * W - 0.5
        Y = (1 - uv[t][:, :, 1]) * H - 0.5
        den = (Y[:, 1] - Y[:, 2]) * (X[:, 0] - X[:, 2]) + (X[:, 2] - X[:, 1]) * (Y[:, 0] - Y[:, 2])
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        l0 = ((Y[:, 1] - Y[:, 2]) * (xs - X[:, 2]) + (X[:, 2] - X[:, 1]) * (ys - Y[:, 2])) / den
        l1 = ((Y[:, 2] - Y[:, 0]) * (xs - X[:, 2]) + (X[:, 0] - X[:, 2]) * (ys - Y[:, 2])) / den
        L = np.clip(np.stack([l0, l1, 1 - l0 - l1], 1), 0, None)
        L /= np.maximum(L.sum(1, keepdims=True), 1e-9)
        tid[ys, xs] = t
        bary[ys, xs] = L
    return tid, bary


def interp_v(vals, tris, tid, bary, m=None):
    """Atributo por vértice (nv,C) → (n,C) en los téxeles cubiertos (m = tid >= 0)."""
    m = tid >= 0 if m is None else m
    t, b = tid[m], bary[m]
    vals = np.asarray(vals)
    if vals.ndim == 1:
        return (vals[tris[t]] * b).sum(1)
    return np.einsum('nkc,nk->nc', vals[tris[t]].astype(np.float32), b)


def bordes(T):
    """Bucles de borde de una Topo: lista de arrays de vértices en orden."""
    E = T.edges[T.boundary]
    nb = {}
    for a, b in E:
        nb.setdefault(int(a), []).append(int(b))
        nb.setdefault(int(b), []).append(int(a))
    vis, out = set(), []
    for s in nb:
        if s in vis:
            continue
        loop, prev, cur = [s], None, s
        vis.add(s)
        while True:
            nx = [v for v in nb[cur] if v != prev and v not in vis]
            if not nx:
                break
            prev, cur = cur, nx[0]
            vis.add(cur)
            loop.append(cur)
        out.append(np.array(loop))
    return sorted(out, key=lambda a: -len(a))


def arap_membranas(P, T, tris, uv0, scale, forma=None, iters=60, k=1.0):
    """arap_uv con los agujeros (ojos, boca…) tapados por membranas elípticas que los mantienen abiertos, sin solapes.
    forma(loop) → relación alto/ancho del agujero (1 = círculo)."""
    loops = bordes(T)[1:]
    Pn, Un, tn, sn = [P], [uv0], [tris], [np.asarray(scale)]
    nv = len(P)
    esc = np.zeros(nv)
    cnt = np.zeros(nv)
    for c in range(3):
        np.add.at(esc, tris[:, c], scale)
        np.add.at(cnt, tris[:, c], 1)
    esc /= np.maximum(cnt, 1)
    for lp in loops:
        e = np.linalg.norm(P[lp] - P[np.roll(lp, -1)], axis=1) * 0.5 * (esc[lp] + esc[np.roll(lp, -1)])
        s = np.concatenate([[0], np.cumsum(e)[:-1]]) / e.sum()
        # elipse con el perímetro del bucle: posiciones por longitud de arco, orientada como el arranque
        U = uv0[lp] - uv0[lp].mean(0)
        w, V = np.linalg.eigh(U.T @ U)
        ang0 = np.arctan2(U[0] @ V[:, 0], U[0] @ V[:, 1])
        giro = np.sign(cruz(U, np.roll(U, -1, axis=0)).sum())
        r = forma(lp) if forma else 1.0
        th = np.linspace(0, 2 * np.pi, 2001)
        ex, ey = np.cos(th), r * np.sin(th)
        L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ex), np.diff(ey)))])
        a = np.interp((np.interp(ang0 % (2 * np.pi), th, L) / L[-1] + (1 if np.linalg.det(V[:, ::-1]) > 0 else -1) * giro * s) % 1.0, L / L[-1], th)
        R = e.sum() / L[-1]
        el = np.stack([R * np.cos(a), R * r * np.sin(a)], 1)
        base = sum(len(p) for p in Pn)
        # la membrana se da ya escalada (scale = 1): puntos 3D planos
        Pn.append(np.concatenate([np.c_[el, np.zeros(len(lp))], [[0, 0, 0]]]))
        cen = uv0[lp].mean(0)
        Un.append(np.concatenate([uv0[lp], [cen]]))
        n = len(lp)
        i = np.arange(n)
        t = np.stack([base + i, base + (i + 1) % n, np.full(n, base + n)], 1)
        ref = np.concatenate(Un)
        A, B, Cc = ref[t[:, 0]], ref[t[:, 1]], ref[t[:, 2]]
        if cruz(B - A, Cc - A).sum() < 0:
            t = t[:, [1, 0, 2]]
        tn.append(t)
        sn.append(np.ones(n))
    # los vértices de borde de la membrana son los mismos que los de la malla: se sueldan en la matriz
    X, U0, Tt, Sc = np.concatenate(Pn), np.concatenate(Un), np.concatenate(tn), np.concatenate(sn)
    weld = np.arange(len(X))
    base = nv
    for lp in loops:
        weld[base:base + len(lp)] = lp
        base += len(lp) + 1
    U = arap_uv(X, Tt, U0, Sc, iters=iters, weld=weld)
    return U[:nv], loops
