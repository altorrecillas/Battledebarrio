"""Mapa de desgaste (suciedad, chorretones, humedad, mojado) en el atlas UV1 del lightmap.

Entrada: posición y normal de cada texel del atlas (pasadas POSITION / NORMAL del horneado, guardadas en
_cache/build/<map>/lm0_pos.npy, lm0_nrm.npy, lm0_valid.npy) + los rasgos de lvl/wear.py.
Salida: RGB8 (R suciedad, G chorretones, B humedad en los muros / mojado en el suelo), a la mitad de resolución
que el lightmap (los bordes nítidos los pone el shader con un ruido de alta frecuencia: make_detail.py grunge).

Solo numpy: lo usan bake.py (dentro de Blender) y tools/world/make_wear.py (sin rehornear).
"""
import math

import numpy as np

CELL = 2.0     # rejilla espacial (m) para buscar los texels de cada rasgo


# ------------------------------------------------------------------------------------------- ruido
def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 2246822519
         + int(seed) * 3266489917) & 0xFFFFFFFF
    h = ((h ^ (h >> 15)) * 2246822519) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 3266489917) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float32) / float(0xFFFFFF)


def vnoise3(x, y, z, seed=0):
    """Ruido de valor 3D suave en [0, 1]."""
    xi, yi, zi = np.floor(x), np.floor(y), np.floor(z)
    fx, fy, fz = x - xi, y - yi, z - zi
    fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    xi, yi, zi = xi.astype(np.int64), yi.astype(np.int64), zi.astype(np.int64)
    out = 0.0
    for dx in (0, 1):
        wx = fx if dx else 1 - fx
        for dy in (0, 1):
            wy = fy if dy else 1 - fy
            for dz in (0, 1):
                wz = fz if dz else 1 - fz
                out = out + wx * wy * wz * _hash(xi + dx, yi + dy, zi + dz, seed)
    return out


def fbm3(x, y, z, seed=0, octaves=3):
    a, s, tot, out = 1.0, 1.0, 0.0, 0.0
    for o in range(octaves):
        out = out + a * vnoise3(x * s, y * s, z * s, seed + 17 * o)
        tot += a
        a *= 0.5
        s *= 2.03
    return out / tot


def vnoise1(t, seed=0):
    z = np.zeros_like(t)
    return vnoise3(t, z + 0.5, z + 0.5, seed)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------- índice
class Grid:
    def __init__(self, P):
        self.x0, self.z0 = float(P[:, 0].min()) - 1, float(P[:, 2].min()) - 1
        ix = ((P[:, 0] - self.x0) / CELL).astype(np.int64)
        iz = ((P[:, 2] - self.z0) / CELL).astype(np.int64)
        self.nz = int(iz.max()) + 2
        key = ix * self.nz + iz
        self.order = np.argsort(key, kind='stable')
        self.keys = key[self.order]

    def query(self, x0, z0, x1, z1):
        a0, a1 = int((x0 - self.x0) // CELL), int((x1 - self.x0) // CELL)
        b0, b1 = int((z0 - self.z0) // CELL), int((z1 - self.z0) // CELL)
        parts = []
        for ix in range(max(a0, 0), a1 + 1):
            lo = np.searchsorted(self.keys, ix * self.nz + max(b0, 0), 'left')
            hi = np.searchsorted(self.keys, ix * self.nz + b1, 'right')
            if hi > lo:
                parts.append(self.order[lo:hi])
        return np.concatenate(parts) if parts else np.zeros(0, np.int64)


def _screen(acc, idx, v):
    """acc[idx] = 1 - (1 - acc)(1 - v): rasgos superpuestos se suman sin pasar de 1."""
    acc[idx] = 1.0 - (1.0 - acc[idx]) * (1.0 - np.clip(v, 0.0, 1.0))


def ground_y_fn(zones):
    zs = sorted([z for z in zones], key=lambda z: z.get('prio', 0))

    def gy(x, z):
        y = np.zeros_like(x)
        for zn in zs:
            if zn.get('mat') is None:
                continue
            a, b, c, d = zn['rect']
            m = (x >= a) & (x <= c) & (z >= b) & (z <= d)
            y[m] = zn.get('y', 0.0)
        return y
    return gy


# ------------------------------------------------------------------------------------------- cálculo
def compute(pos, nrm, valid, feats, zones, log=print):
    """pos, nrm: (H, W, 3) en coordenadas de juego; valid: (H, W) bool. Devuelve uint8 (H, W, 3)."""
    H, Wd = valid.shape
    flat = np.flatnonzero(valid.ravel())
    P = pos.reshape(-1, 3)[flat].astype(np.float32)
    N = nrm.reshape(-1, 3)[flat].astype(np.float32)
    n = len(flat)
    R = np.zeros(n, np.float32)
    G = np.zeros(n, np.float32)
    Bc = np.zeros(n, np.float32)
    A = np.zeros(n, np.float32)
    grid = Grid(P)
    wall = np.abs(N[:, 1]) < 0.35
    up = N[:, 1] > 0.75
    gy = ground_y_fn(zones)
    counts = {}

    def near_wall(idx, p0, W2, tol=0.16):
        """texels del muro con la misma orientación y en su plano (no los alféizares ni los balcones)."""
        d = (P[idx, 0] - p0[0]) * W2[0] + (P[idx, 2] - p0[2]) * W2[1]
        facing = N[idx, 0] * W2[0] + N[idx, 2] * W2[1]
        return idx[wall[idx] & (np.abs(d) < tol) & (facing > 0.75)]

    for f in feats:
        t = f['t']
        counts[t] = counts.get(t, 0) + 1
        s = f.get('s', 0)
        if t in ('splash', 'damp', 'foot'):
            p0, U2, W2, L = f['p0'], f['U'], f['W'], f['len']
            ex, ez = p0[0] + U2[0] * L, p0[2] + U2[1] * L
            pad = 0.8
            idx = grid.query(min(p0[0], ex) - pad, min(p0[2], ez) - pad, max(p0[0], ex) + pad, max(p0[2], ez) + pad)
            if not len(idx):
                continue
            if t == 'foot':
                idx = idx[up[idx]]
                if not len(idx):
                    continue
                dx, dz = P[idx, 0] - p0[0], P[idx, 2] - p0[2]
                u = dx * U2[0] + dz * U2[1]
                w = dx * W2[0] + dz * W2[1]
                y0 = gy(P[idx, 0], P[idx, 2])
                keep = (u > -0.1) & (u < L + 0.1) & (w > -0.05) & (w < f['d'] * 1.6) & (np.abs(P[idx, 1] - y0) < 0.25)
                idx, u, w = idx[keep], u[keep], w[keep]
                if not len(idx):
                    continue
                dd = f['d'] * (0.55 + 0.9 * vnoise1(u * 0.9, s))
                v = f['k'] * (1 - smoothstep(0.0, 1.0, w / dd)) ** 1.4 * (0.55 + 0.45 * fbm3(P[idx, 0] * 2.2, 0.0, P[idx, 2] * 2.2, s))
                _screen(R, idx, v)
                continue
            idx = near_wall(idx, p0, W2)
            if not len(idx):
                continue
            dx, dz = P[idx, 0] - p0[0], P[idx, 2] - p0[2]
            u = dx * U2[0] + dz * U2[1]
            keep = (u > -0.15) & (u < L + 0.15)
            idx, u = idx[keep], u[keep]
            if not len(idx):
                continue
            # altura sobre el suelo delante del muro
            hg = P[idx, 1] - gy(P[idx, 0] + W2[0] * 0.35, P[idx, 2] + W2[1] * 0.35)
            hmin, hmax = f['h']
            top = hmin + (hmax - hmin) * fbm3(u * 0.55, 0.0, 0.0, s, 3)
            if t == 'splash':
                v = f['k'] * (1 - smoothstep(top * 0.25, top, hg)) * (hg > -0.05) * (0.6 + 0.4 * fbm3(u * 3.0, hg * 3.0, 0.0, s + 1))
                _screen(R, idx, v)
            else:   # capilaridad: núcleo húmedo, borde superior ondulado (la sal del borde la pinta el shader)
                patch = smoothstep(0.25, 0.55, fbm3(u * 0.22, 0.0, 0.0, s + 5, 2))
                v = f['k'] * (1 - smoothstep(top * 0.7, top, hg)) * (hg > -0.05) * patch
                _screen(Bc, idx, v)
        elif t == 'drip':
            p, U2, W2, w, L = f['p'], f['U'], f['W'], f['w'], f['L']
            r = w * 0.5 + 0.3
            idx = grid.query(p[0] - r, p[2] - r, p[0] + r, p[2] + r)
            if not len(idx):
                continue
            idx = near_wall(idx, p, W2)
            dx, dz = P[idx, 0] - p[0], P[idx, 2] - p[2]
            u = dx * U2[0] + dz * U2[1]
            dy = p[1] - P[idx, 1]
            keep = (np.abs(u) < w * 0.5 + 0.15) & (dy > -0.06) & (dy < L * 1.4)
            idx, u, dy = idx[keep], u[keep], dy[keep]
            if not len(idx):
                continue
            lat = smoothstep(w * 0.5 + 0.1, w * 0.5 - 0.12, np.abs(u))
            col = vnoise1(u * 7.0, s)                      # columnas de distinta longitud
            Lc = L * (0.3 + 0.95 * col)
            vert = (1 - smoothstep(0.0, 1.0, dy / Lc)) ** 1.3 * smoothstep(-0.06, 0.03, dy)
            v = f['k'] * lat * vert * (0.55 + 0.45 * vnoise1(u * 19.0, s + 3))
            _screen(G, idx, v)
        elif t == 'dspot':
            p, U2, W2, w, h = f['p'], f['U'], f['W'], f['w'], f['h']
            r = w + 0.3
            idx = grid.query(p[0] - r, p[2] - r, p[0] + r, p[2] + r)
            if not len(idx):
                continue
            idx = near_wall(idx, p, W2)
            dx, dz = P[idx, 0] - p[0], P[idx, 2] - p[2]
            u = dx * U2[0] + dz * U2[1]
            hg = P[idx, 1] - p[1]
            e = np.sqrt((u / w) ** 2 + (np.maximum(hg, 0) / h) ** 2) + (fbm3(u * 2.5, hg * 2.5, 0, s) - 0.5) * 0.5
            v = f['k'] * (1 - smoothstep(0.55, 1.0, e)) * (hg > -0.05)
            _screen(Bc, idx, v)
        elif t in ('dirt', 'wet'):
            (x, z), (rx, rz), yaw = f['p'], f['r'], f.get('yaw', 0.0)
            r = max(rx, rz) * 1.5
            idx = grid.query(x - r, z - r, x + r, z + r)
            if not len(idx):
                continue
            idx = idx[up[idx]]
            y0 = f.get('y')
            y0 = float(gy(np.array([x]), np.array([z]))[0]) if y0 is None else y0
            idx = idx[np.abs(P[idx, 1] - y0) < 0.3]
            if not len(idx):
                continue
            dx, dz = P[idx, 0] - x, P[idx, 2] - z
            c, sn = math.cos(yaw), math.sin(yaw)
            a = (dx * c - dz * sn) / rx
            b = (dx * sn + dz * c) / rz
            e = np.sqrt(a * a + b * b)
            # borde orgánico: la distancia se deforma con ruido (charcos y manchas sin forma de elipse)
            e = e + (fbm3(P[idx, 0] * 1.6, 0.0, P[idx, 2] * 1.6, s, 3) - 0.5) * 0.75
            if t == 'dirt':
                v = f['k'] * (1 - smoothstep(0.35, 1.0, e)) * (0.6 + 0.4 * fbm3(P[idx, 0] * 4, 0, P[idx, 2] * 4, s + 9))
                _screen(R, idx, v)
            else:
                v = f['k'] * (1 - smoothstep(0.55, 1.0, e))
                _screen(A, idx, v)
        elif t == 'ring':
            (x, z), r0, r1 = f['p'], f['r0'], f['r1']
            idx = grid.query(x - r1 - 0.5, z - r1 - 0.5, x + r1 + 0.5, z + r1 + 0.5)
            idx = idx[up[idx]]
            idx = idx[np.abs(P[idx, 1] - f['y']) < 0.2]
            if not len(idx):
                continue
            dx, dz = P[idx, 0] - x, P[idx, 2] - z
            ang = np.arctan2(dz, dx)
            d = np.sqrt(dx * dx + dz * dz)
            reach = r0 + (r1 - r0) * (0.3 + 0.7 * vnoise1(ang * 2.4 + 10, s))
            v = f['k'] * (1 - smoothstep(r0, reach, d + (fbm3(P[idx, 0] * 1.8, 0, P[idx, 2] * 1.8, s + 2) - 0.5) * 0.9))
            _screen(A, idx, v * (d > r0 - 0.15))
        elif t == 'band':
            (ax, az), (bx, bz), w = f['a'], f['b'], f['w']
            idx = grid.query(min(ax, bx) - w - 0.5, min(az, bz) - w - 0.5, max(ax, bx) + w + 0.5, max(az, bz) + w + 0.5)
            idx = idx[up[idx]]
            idx = idx[np.abs(P[idx, 1] - f['y']) < 0.3]
            if not len(idx):
                continue
            L = math.hypot(bx - ax, bz - az)
            ux, uz = (bx - ax) / L, (bz - az) / L
            dx, dz = P[idx, 0] - ax, P[idx, 2] - az
            along = dx * ux + dz * uz
            d = np.abs(dx * uz - dz * ux)
            on = (along > -0.2) & (along < L + 0.2)
            idx, d, along = idx[on], d[on], along[on]
            ww = w * (0.6 + 0.8 * vnoise1(along * 0.7, s))
            if f['ch'] == 'A':
                pres = smoothstep(0.45, 0.62, vnoise1(along * 0.35, s + 1))    # tramos mojados y secos
                v = f['k'] * (1 - smoothstep(ww * 0.4, ww, d)) * pres
                _screen(A, idx, v)
            else:
                v = f['k'] * (1 - smoothstep(0.0, ww, d)) * (0.5 + 0.5 * fbm3(P[idx, 0] * 3, 0, P[idx, 2] * 3, s))
                _screen(R, idx, v)
    log('wear features: ' + ', '.join(f'{k} {v}' for k, v in sorted(counts.items())))
    # B: humedad en los muros y mojado en el suelo (nunca coinciden en el mismo texel): el archivo es RGB, sin
    # alfa (el navegador puede premultiplicar el alfa al decodificar y perder el RGB donde alfa = 0)
    Bc = np.where(up, A, Bc)
    out = np.zeros((H * Wd, 3), np.uint8)
    out[flat, 0] = np.round(R * 255)
    out[flat, 1] = np.round(G * 255)
    out[flat, 2] = np.round(Bc * 255)
    return out.reshape(H, Wd, 3)


def dilate(img, valid, iters=4):
    """Rellena los texels vacíos del margen de cada isla con la media de sus vecinos válidos (como el lightmap)."""
    img = img.astype(np.float32)
    v = valid.astype(np.float32)
    for _ in range(iters):
        acc = np.zeros_like(img)
        cnt = np.zeros_like(v)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                acc += np.roll(np.roll(img * v[..., None], dy, 0), dx, 1)
                cnt += np.roll(np.roll(v, dy, 0), dx, 1)
        fill = (v == 0) & (cnt > 0)
        img[fill] = acc[fill] / cnt[fill][:, None]
        v = np.maximum(v, fill.astype(np.float32))
    return img


def half(img):
    """2x2 de media: el mapa viaja a la mitad de resolución que el lightmap."""
    h, w = img.shape[:2]
    return img[:h // 2 * 2, :w // 2 * 2].reshape(h // 2, 2, w // 2, 2, -1).mean(axis=(1, 3))


def build(pos, nrm, valid, feats, zones, log=print):
    """→ uint8 (H/2, W/2, 3) listo para guardar (filas en el orden del atlas de Blender, de abajo arriba)."""
    m = compute(pos, nrm, valid, feats, zones, log)
    m = dilate(m, valid, 6)
    return np.clip(np.round(half(m)), 0, 255).astype(np.uint8)
