"""
arms_paint.py - texturas de los brazos en primera persona, solo con numpy (sin Blender). Lo usa arms_hi.py.

Pinta base / normal / ORM a 4096² para los dos bandos sobre las UV de siempre:
  * manga: normales y oclusión de la tela simulada; tejido, antirrotura, costuras y camuflaje en coordenadas reales
    de la tela, así que los pliegues los deforman; desgaste en crestas y polvo en valles
  * guante y accesorios: relieve H(P) definido en 3D sobre la mano (sin saltos entre islas); las costuras son curvas
    de nivel sobre la malla fina, con distancias y puntadas en metros
Convenio de las matrices: fila 0 = v 0 (abajo); se voltean al guardar.
"""
import math
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

f4 = np.float32
HILOS = 4


def log(*a):
    print('[brazos]', *a, flush=True)


# ------------------------------------------------------------------------------------------------ utilidades


def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def mix(a, b, t):
    return a + (b - a) * t


def mixc(col, c, t):
    """mezcla de color por téxel; c = tupla o matriz (n, 3)"""
    c = np.asarray(c, f4)
    return col + (c - col) * t[..., None]


def gauss(x, w):
    return np.exp(-(x / w) ** 2)


def lin(h):
    """'#rrggbb' -> RGB lineal"""
    c = np.array([int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(f4)


def lin_img(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).astype(f4)


def srgb(a):
    a = np.clip(a, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def _par(fn, n, *arrs):
    """reparte un cálculo por téxel entre hilos (numpy suelta el GIL)"""
    if n < 200000:
        return fn(*arrs)
    k = max(1, min(4 * HILOS, n // 150000))
    b = np.linspace(0, n, k + 1).astype(int)
    with ThreadPoolExecutor(HILOS) as ex:
        r = list(ex.map(lambda i: fn(*[a[b[i]:b[i + 1]] for a in arrs]), range(k)))
    return np.concatenate(r)


_rg = np.random.default_rng(1207)
_PERM = np.concatenate([_rg.permutation(4096)] * 2).astype(np.int32)
_VAL = _rg.uniform(-1, 1, 4096).astype(f4)
_JIT = _rg.uniform(0, 1, (4096, 3)).astype(f4)


def _vnoise(P, seed):
    i = np.floor(P).astype(np.int32)
    f = (P - i).astype(f4)
    f = f * f * f * (f * (f * 6 - 15) + 10)
    x0, y0, z0 = i[:, 0] & 2047, (i[:, 1] + 311 * seed) & 2047, (i[:, 2] + 97 * seed) & 2047
    r = None
    for dz in (0, 1):
        wz = f[:, 2] if dz else 1 - f[:, 2]
        a = _PERM[z0 + dz]
        for dy in (0, 1):
            wy = wz * (f[:, 1] if dy else 1 - f[:, 1])
            b = _PERM[(a + y0 + dy) & 4095]
            v0, v1 = _VAL[_PERM[(b + x0) & 4095]], _VAL[_PERM[(b + x0 + 1) & 4095]]
            t = wy * (v0 + (v1 - v0) * f[:, 0])
            r = t if r is None else r + t
    return r


def noise(P, freq, seed=0, octaves=1, gain=0.5, lac=2.03):
    """ruido de valor 3D, aprox. en -1..1; freq en ciclos por metro (escalar o terna para estirarlo)"""
    Q = (P * np.asarray(freq, f4)).astype(f4)

    def fn(q):
        r, a, s = 0.0, 1.0, 0.0
        for o in range(octaves):
            r = r + a * _vnoise(q * f4(lac ** o) + f4(13.7 * o + 500.0), seed + o)
            s += a * a
            a *= gain
        return (r * f4(1.55 / math.sqrt(s))).astype(f4)
    return _par(fn, len(Q), Q)


def cells(P, freq, seed=0, jitter=0.9):
    """celular 3D: (F1, F2, valor aleatorio de la celda), distancias en celdas"""
    Q = (P * np.asarray(freq, f4)).astype(f4)

    def fn(q):
        i = np.floor(q).astype(np.int32)
        f = q - i
        n = len(q)
        f1, f2, idc = np.full(n, 9.0, f4), np.full(n, 9.0, f4), np.zeros(n, np.int32)
        for dz in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    h = _PERM[(_PERM[(_PERM[(i[:, 2] + dz + 31 * seed) & 4095] + i[:, 1] + dy) & 4095] + i[:,
                            0] + dx) & 4095]
                    d = (_JIT[h] - 0.5) * jitter + 0.5 + np.array([dx, dy, dz], f4) - f
                    d = np.sqrt(np.einsum('ij,ij->i', d, d))
                    m = d < f1
                    f2 = np.where(m, f1, np.minimum(f2, d))
                    idc = np.where(m, h, idc)
                    f1 = np.where(m, d, f1)
        return np.stack([f1, f2, _VAL[idc]], 1)
    r = _par(fn, len(Q), Q)
    return r[:, 0], r[:, 1], r[:, 2]


def ridge(n, p=1.0):
    """pliegue: cresta ancha y surco estrecho a partir de un ruido -1..1 (media aprox. 0)"""
    return np.minimum(np.abs(n) * 2.2, 1.0) ** p - 0.55


def dashes(t, period, duty=0.62, seed=0):
    """puntadas: 1 en el hilo, 0 en el hueco; con largo algo desigual"""
    k = np.floor(t / period)
    fr = t / period - k
    j = _VAL[(k.astype(np.int64) * 7 + 131 * seed) & 4095]
    d = duty * (1 + 0.10 * j)
    return np.sqrt(np.clip(1.0 - ((fr - 0.5) / (0.5 * d)) ** 2, 0.0, 1.0))


def box1(a, r, axis):
    """media móvil de radio r (borde repetido)"""
    n = a.shape[axis]
    r = int(r)
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode='edge').astype(np.float64), axis=axis)
    hi = np.take(c, np.arange(2 * r + 1, n + 2 * r + 1), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(f4)


def blur(a, sigma):
    """desenfoque gaussiano aproximado con tres medias móviles"""
    r = max(1, int(round(math.sqrt(4 * sigma * sigma + 1) / 2 - 0.5)))
    for _ in range(3):
        a = box1(box1(a, r, 0), r, 1)
    return a


def triangulate(fs, ft):
    """índices de esquina (n, 3) de los polígonos (abanico)"""
    out = []
    for k in np.unique(ft):
        s = fs[ft == k]
        for q in range(1, k - 1):
            out.append(np.stack([s, s + q, s + q + 1], 1))
    return np.concatenate(out)


class Atlas:
    """buffers de UV de una pieza: qué téxeles cubre y los atributos interpolados en ellos"""

    def __init__(self, res):
        self.res = res

    def raster(self, uv, tri, attrs, grow=0.75):
        """uv por esquina, tri = esquinas; attrs: {nombre: valores por esquina}. grow = píxeles de más en el borde,
        extrapolados (margen y derivadas limpias). Devuelve (índice plano, {nombre: valores}, triángulo)"""
        res = self.res
        T = uv[tri] * res - 0.5
        idx = np.full(res * res, -1, np.int32)
        bc = np.zeros((res * res, 2), f4)
        own = np.zeros(res * res, bool)
        lo = np.floor(T.min(1) - grow).astype(int)
        hi = np.ceil(T.max(1) + grow).astype(int)
        lo, hi = np.clip(lo, 0, res - 1), np.clip(hi, 0, res - 1)
        for t in range(len(T)):
            (x0, y0), (x1, y1), (x2, y2) = T[t]
            det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(det) < 1e-9:
                continue
            xs = np.arange(lo[t, 0], hi[t, 0] + 1)
            ys = np.arange(lo[t, 1], hi[t, 1] + 1)[:, None]
            a = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / det
            b = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / det
            c = 1 - a - b
            ea = grow * math.hypot(x1 - x2, y1 - y2) / abs(det)
            eb = grow * math.hypot(x2 - x0, y2 - y0) / abs(det)
            ec = grow * math.hypot(x0 - x1, y0 - y1) / abs(det)
            ins = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6)
            near = (a >= -ea) & (b >= -eb) & (c >= -ec)
            if not near.any():
                continue
            f = (ys * res + xs)
            q = near & (ins | (idx[f] < 0)) & ~(own[f] & ~ins)
            fl = f[q]
            idx[fl] = t
            bc[fl, 0], bc[fl, 1] = a[q], b[q]
            own[f[ins]] = True
        cov = np.flatnonzero(idx >= 0)
        t = idx[cov]
        w = np.stack([bc[cov, 0], bc[cov, 1], 1 - bc[cov, 0] - bc[cov, 1]], 1)
        out = {}
        for k, v in attrs.items():
            q = v[tri[t]]
            out[k] = (np.einsum('ij,ij->i', q, w) if v.ndim == 1 else np.einsum('ijk,ij->ik', q, w)).astype(f4)
        return cov, out, t

    def grid(self, cov, val, fill=0.0):
        a = np.full((self.res * self.res,) + val.shape[1:], fill, f4)
        a[cov] = val
        return a.reshape((self.res, self.res) + val.shape[1:])

    def dif(self, cov, val, mask):
        """derivadas por téxel dA/dx, dA/dy (centrales; de un lado en el borde de la isla)"""
        res = self.res
        g = self.grid(cov, val).reshape((res * res,) + val.shape[1:])
        m = mask.ravel()
        out = []
        for step, lim in ((1, cov % res), (res, cov // res)):
            p = np.where((lim < res - 1), cov + step, cov)
            n = np.where((lim > 0), cov - step, cov)
            mp, mn = m[p] & (p != cov), m[n] & (n != cov)
            sh = (len(cov),) + (1,) * (val.ndim - 1)
            a = np.where(mp.reshape(sh), g[p], val)
            b = np.where(mn.reshape(sh), g[n], val)
            out.append(((a - b) / np.maximum(mp.astype(f4) + mn, 1).reshape(sh)).astype(f4))
        return out


def norm(v):
    return v / np.maximum(np.sqrt(np.einsum('ij,ij->i', v, v)), 1e-12)[:, None]


def bump_normal(N, Px, Py, Hx, Hy, k=1.0):
    """normal de la superficie P + N·H a partir de derivadas en píxeles"""
    c1, c2 = np.cross(Py, N), np.cross(N, Px)
    det = np.einsum('ij,ij->i', Px, c1)
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    g = (c1 * Hx[:, None] + c2 * Hy[:, None]) / det[:, None]
    return norm(N - k * g)


def tangent_space(nhi, nlow, tan, bit):
    """normal fina en la base (T, B, N) de la malla del juego"""
    n = norm(nlow)
    t = norm(tan - n * np.einsum('ij,ij->i', tan, n)[:, None])
    b = np.cross(n, t)
    b = b * np.sign(np.einsum('ij,ij->i', b, bit))[:, None]
    r = np.stack([np.einsum('ij,ij->i', nhi, t), np.einsum('ij,ij->i', nhi, b), np.einsum('ij,ij->i', nhi, n)], 1)
    r[:, 2] = np.maximum(r[:, 2], 0.12)
    return norm(r)


def tri_frames(co, uv, lv, tri):
    """tangente y bitangente por triángulo (dP/du, dP/dv)"""
    P, U = co[lv[tri]], uv[tri]
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    d1, d2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
    return (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det, (e2 * d1[:, :1] - e1 * d2[:, :1]) / det


# ------------------------------------------------------------------------------------------------ guante: relieve
MCPX = (-0.0300, -0.0098, 0.0108, 0.0285)
FLEN = 0.092                                     # largo medio de un dedo (m): ft * FLEN ~ metros a lo largo
R_SEAM = 0.013                                   # |fs| -> metros junto a la costura lateral


class Costura:
    """línea de costura sobre la malla fina: curva de nivel f = 0 con su recorrido en metros. Da a cada téxel la
    distancia real (con el signo de f) y la posición a lo largo, sin depender de cómo se estiren las UV"""

    def __init__(self, co, tri, f, paso=0.00025):
        f = np.where(np.abs(f) < 1e-9, 1e-9, f).astype(np.float64)
        T = tri[(np.sign(f[tri]).min(1) < 0) & (np.sign(f[tri]).max(1) > 0)]
        seg = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            i, j = T[:, a], T[:, b]
            c = f[i] * f[j] < 0
            lo, hi = np.minimum(i, j), np.maximum(i, j)
            seg.append(np.where(c, lo.astype(np.int64) * (len(co) + 1) + hi, -1))
        K = np.stack(seg, 1)
        K = np.sort(K, 1)[:, 1:]                                          # las dos aristas cortadas de cada triángulo
        ids, inv = np.unique(K, return_inverse=True)
        inv = inv.reshape(-1, 2)
        i, j = ids // (len(co) + 1), ids % (len(co) + 1)
        t = f[i] / (f[i] - f[j])
        pt = co[i] + (co[j] - co[i]) * t[:, None]
        ady = [[] for _ in ids]
        for a, b in inv:
            ady[a].append(b)
            ady[b].append(a)
        visto = np.zeros(len(ids), bool)
        Ps, Ss, Ts = [], [], []
        orden = sorted(range(len(ids)), key=lambda q: len(ady[q]) != 1)   # primero los extremos abiertos
        s0 = 0.0
        for q in orden:
            if visto[q]:
                continue
            cad = [q]
            visto[q] = True
            while True:
                n = [r for r in ady[cad[-1]] if not visto[r]]
                if not n:
                    break
                visto[n[0]] = True
                cad.append(n[0])
            if len(cad) > 2 and q in ady[cad[-1]]:
                cad.append(q)
            X = pt[cad]
            for _ in range(6):                                            # la curva de nivel viene a escalones
                X[1:-1] = 0.25 * X[:-2] + 0.5 * X[1:-1] + 0.25 * X[2:]
            l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]
            if l[-1] < 0.004:
                continue
            m = max(3, int(l[-1] / paso))
            u = np.linspace(0, l[-1], m)
            Y = np.stack([np.interp(u, l, X[:, k]) for k in range(3)], 1)
            t = np.gradient(Y, axis=0)
            Ps.append(Y)
            Ss.append(u + s0)
            Ts.append(t / (np.linalg.norm(t, axis=1, keepdims=True) + 1e-12))
            s0 += l[-1] + 0.01
        self.P, self.s, self.t = (np.concatenate(q).astype(f4) for q in (Ps, Ss, Ts))
        self.largo = float(s0)

    def cerca(self, P, f, lim=0.0075):
        """(distancia con signo, recorrido); fuera de lim la distancia vale ±lim"""
        d, s = np.full(len(P), lim, f4), np.zeros(len(P), f4)
        # descarte por celdas de lim: solo se miden los téxeles cuya celda o vecinas tocan la curva
        lo = np.minimum(self.P.min(0), P.min(0)) - 2 * lim
        n = np.ceil((np.maximum(self.P.max(0), P.max(0)) + 2 * lim - lo) / lim).astype(int) + 1
        G = np.zeros(n, bool)
        c = np.floor((self.P - lo) / lim).astype(int)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for e in (-1, 0, 1):
                    G[c[:, 0] + a, c[:, 1] + b, c[:, 2] + e] = True
        q = np.floor((P - lo) / lim).astype(int)
        k = np.flatnonzero(G[q[:, 0], q[:, 1], q[:, 2]])

        def trozo(r):
            X = P[r]
            D = -2 * (X @ self.P.T) + (self.P ** 2).sum(1)[None]
            i = D.argmin(1)
            v = X - self.P[i]
            a = np.einsum('ij,ij->i', v, self.t[i])
            w = v - self.t[i] * a[:, None]
            return r, np.sqrt(np.einsum('ij,ij->i', w, w)) + np.maximum(np.abs(a) - 0.001, 0), self.s[i] + a
        with ThreadPoolExecutor(HILOS) as ex:
            for r, a, b in ex.map(trozo, np.array_split(k, max(1, len(k) // 20000))):
                d[r], s[r] = np.minimum(a, lim), b
        return d * np.sign(f), s


def glove_seams(co, tri, at):
    """las costuras del guante como curvas sobre la malla fina en reposo"""
    x, y, z = co.T
    e1 = (np.sqrt(((x + 0.020) / 0.026) ** 2 + ((y - 0.030) / 0.0345) ** 2) - 1) * 0.029
    e2 = (np.sqrt(((x - 0.017) / 0.0165) ** 2 + ((y - 0.024) / 0.0185) ** 2) - 1) * 0.0172
    f = dict(lat=np.abs(at['fs']) - 0.59, yema=at['tp'] - 0.43, puno=at['cuff'] - 0.5,
        canesu=y - (0.0500 + 4.0 * x * x), palma=np.minimum(e1, e2))
    zona = dict(lat=at['cuff'] < 0.7, yema=at['tp'] > 0, puno=y < 0.05, canesu=(at['fs'] > 0.3) & (at['ft'] < 0.2),
        palma=(at['fs'] < -0.3) & (y < 0.08))
    out = {}
    for k in f:
        T = tri[zona[k][tri].all(1)]
        out[k] = Costura(co, T, f[k])
        log('costura', k, 'largo %.0f mm' % (out[k].largo * 1e3), len(out[k].P), 'puntos')
    return out


def glove_masks(P, at):
    """zonas del guante a partir de los atributos de la jaula"""
    ft, fs, fc, jd, tp, cuff = (at[k] for k in ('ft', 'fs', 'fc', 'jd', 'tp', 'cuff'))
    m = {}
    m['isf'] = sst(-0.05, 0.02, ft)
    m['cuff'] = sst(0.40, 0.60, cuff)
    body = 1 - m['cuff']
    afs = np.abs(fs)
    dors, palm = sst(0.565, 0.615, fs), sst(0.565, 0.615, -fs)
    tip = sst(0.415, 0.445, tp) * m['isf']
    m['tip'] = tip
    m['palm'] = palm * body
    m['dors'] = dors * (1 - tip) * body
    m['side'] = (1 - np.maximum(np.maximum(dors, palm), tip)) * body
    m['body'] = body
    # paneles elásticos en acordeón sobre cada articulación (dorso de los dedos)
    m['flex'] = m['dors'] * m['isf'] * (1 - sst(0.0056, 0.0070, np.abs(jd) + 0.0007 * noise(P, 260, 5)))
    m['leather'] = np.maximum(np.maximum(m['palm'], tip * body), m['dors'] * (1 - m['flex']))
    m['knit'] = np.clip(body - m['leather'], 0, 1)
    m['onpalm'] = m['palm'] * (1 - m['isf'])
    m['dseam'] = (afs - 0.59) * R_SEAM                       # distancia a la costura lateral
    m['along'] = np.where(ft > 0.0, 0.10 + ft * FLEN, P[:, 1] - 0.45 * P[:, 0])
    return m


def stitch_row(d, along, period, seed=0, w=0.00030, pull=0.0009, k=1.0):
    """fila de puntadas a distancia d (m): (hilo 0..1, relieve m) — el hilo sobresale en un surco que frunce el borde"""
    t = dashes(along, period, 0.66, seed)
    prof = np.sqrt(np.clip(1 - (d / (1.15 * w)) ** 2, 0, 1))
    hilo = t * prof
    h = k * (0.00020 * hilo - 0.00022 * gauss(d, pull) - 0.00010 * gauss(d,
            2.6 * pull) * np.cos(2 * math.pi * along / period))
    return sst(0.15, 0.55, hilo), h


def leather_grain(P, seed=0):
    """piel sintética: poro y celdilla fina e irregular"""
    q = P + 0.00022 * np.stack([noise(P, 900, seed + 61), noise(P, 900, seed + 62), noise(P, 900, seed + 63)], 1)
    f1, f2, idc = cells(q, 1150.0, seed)
    e = sst(0.02, 0.30, f2 - f1)
    return e * (0.75 + 0.25 * idc), noise(P, 3300, seed + 64)


def paint_glove(P, seams, at, G, h0, logo=None):
    """relieve fino, máscaras de color, rugosidad… del guante. G: funciones de imagen (desenfoque en el atlas)"""
    m = glove_masks(P, at)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ft, fs, fc, jd, tp, cuff = (at[k] for k in ('ft', 'fs', 'fc', 'jd', 'tp', 'cuff'))
    big = h0                                                   # arrugas simuladas (ya están en la malla fina)
    cv = G.blur(big, 7.0) - big                               # > 0 en los surcos
    cv2 = G.blur(big, 20.0) - big
    val = sst(0.00006, 0.00050, cv) * 0.6 + sst(0.0002, 0.0009, cv2) * 0.4
    cre = sst(0.00010, 0.00075, -cv) * 0.6 + sst(0.0003, 0.0011, -cv2) * 0.4
    lea, knit, cuf, flex, isf = m['leather'], m['knit'], m['cuff'], m['flex'], m['isf']
    h = np.zeros(len(P), f4)
    # --- piel sintética
    gr, fino = leather_grain(P)
    est = 1 - 0.55 * cre                                       # el grano se estira en las crestas
    h += lea * est * (0.000034 * gr + 0.000006 * fino)
    cr = np.abs(noise(P + 0.0012 * noise(P, 200, 71)[:, None], (520, 760, 520), 72, 2))
    fis = (1 - sst(0.02, 0.11, cr)) * sst(-0.15, 0.7, noise(P, 95, 73) + 1.1 * val - 0.15)   # grietas finas
    h -= lea * 0.000085 * fis
    # --- tejido elástico (laterales y acordeón): rejilla de celdilla regular definida en 3D, no se estira con las UV
    k3d = 2 * math.pi / 0.00112
    q = (P + 0.00016 * np.stack([noise(P, 260, 81), noise(P, 260, 82), noise(P, 260, 83)], 1)) * k3d
    a_, b_, c_ = q[:, 0] * 0.83 + q[:, 1] * 0.56, q[:, 1] * 0.83 - q[:, 0] * 0.56, q[:, 2]
    ch = (np.sin(a_) * np.cos(b_) + np.sin(b_) * np.cos(c_) + np.sin(c_) * np.cos(a_)) / 1.5
    ma = noise(P, 2300, 84)
    ch = np.clip(ch, -1, 1)
    h += knit * (0.000062 * ch + 0.000012 * ma)
    nerv = 0.5 + 0.5 * np.cos(2 * math.pi * (jd + 0.0004 * noise(P, 300, 82)) / 0.00245)
    h += flex * (0.00052 * nerv ** 0.7 - 0.00030) * (0.70 + 0.35 * noise(P, 160, 83))
    # --- puño de punto: canalé 2x2 que sigue la muñeca
    arc = np.arctan2((z - 0.0008) / 0.0246, x / 0.0320) * 0.0285
    rib = np.cos(2 * math.pi * (arc + 0.0003 * noise(P, 90, 84)) / 0.00175)
    lazo = np.cos(2 * math.pi * y / 0.00078 + 1.4 * np.cos(2 * math.pi * arc / 0.000875))
    h += cuf * (0.000105 * np.sign(rib) * np.abs(rib) ** 0.6 + 0.000030 * lazo)
    ribete = cuf * sst(0.0055, 0.0045, np.abs(y + 0.0265 - 0.0))          # cinta de unión puño-guante
    # --- costuras (distancias y recorridos reales sobre la piel)
    ds, al = seams['lat'].cerca(P, m['dseam'])
    ks = m['body'] * (1 - m['tip'])
    h -= ks * 0.00040 * gauss(ds, 0.00050)                                 # hundimiento
    h += ks * 0.00022 * gauss(ds - 0.0014, 0.0010)                         # labio del borde de piel
    hw = 0.00024                                                           # medio grueso del hilo
    st1, hs = stitch_row(ds - 0.00175, al, 0.0023, 1, w=hw)
    st1 = st1 * ks
    h += ks * hs
    dt, arcf = seams['yema'].cerca(P, tp - 0.43)                           # casquillo de la yema
    kt = isf * (1 - sst(0.565, 0.615, -fs)) * (at['tp'] > 0.001)
    h -= kt * 0.00036 * gauss(dt, 0.00045)
    st2, hs = stitch_row(dt + 0.0016, arcf, 0.0023, 2, w=hw)
    st2 = st2 * kt
    h += kt * hs
    dc, arcp = seams['puno'].cerca(P, cuff - 0.5)                          # unión con el puño
    h -= 0.00055 * gauss(dc, 0.0008) - 0.00030 * gauss(dc + 0.0022, 0.0012)
    st3, hs = stitch_row(dc + 0.0028, arcp, 0.0024, 3, w=hw)
    st4, hs2 = stitch_row(dc + 0.0048, arcp + 0.0012, 0.0024, 4, w=hw)
    h += hs + hs2
    # refuerzos de la palma
    e1 = (np.sqrt(((x + 0.020) / 0.026) ** 2 + ((y - 0.030) / 0.0345) ** 2) - 1) * 0.029
    e2 = (np.sqrt(((x - 0.017) / 0.0165) ** 2 + ((y - 0.024) / 0.0185) ** 2) - 1) * 0.0172
    dp, arcm = seams['palma'].cerca(P, np.minimum(e1, e2))
    pat = sst(0.0004, -0.0004, dp) * m['onpalm']
    st5, hs = stitch_row(dp + 0.0020, arcm, 0.0023, 5, w=hw)
    st5 = st5 * m['onpalm']
    h += m['onpalm'] * (hs - 0.00020 * gauss(dp - 0.0003, 0.0004)) + pat * 0.00035
    # costura del dorso (canesú de los nudillos)
    db, arcd = seams['canesu'].cerca(P, y - (0.0500 + 4.0 * x * x))
    kb = m['dors'] * (1 - isf)
    h += kb * (-0.00038 * gauss(db, 0.0005) + 0.00020 * gauss(db + 0.0013, 0.0010))
    st6, hs = stitch_row(db + 0.0018, arcd, 0.0023, 6, w=hw)
    st7, hs2 = stitch_row(db + 0.0038, arcd + 0.0011, 0.0023, 7, w=hw)
    st6, st7 = st6 * kb, st7 * kb
    h += kb * (hs + hs2)
    # emblema del toro: goma termosellada en el dorso, algo cuarteada
    lg = np.zeros(len(P), f4)
    if logo is not None:
        q = logo.shape[0]
        u, v = ((x - 0.0010) / 0.0190 + 0.5) * q - 0.5, (0.5 - (y - 0.0345) / 0.0190) * q - 0.5
        i, j = np.clip(np.floor(u).astype(int), 0, q - 2), np.clip(np.floor(v).astype(int), 0, q - 2)
        a, b = np.clip(u - i, 0, 1), np.clip(v - j, 0, 1)
        lg = ((logo[j, i] * (1 - a) + logo[j, i + 1] * a) * (1 - b) + (logo[j + 1, i] * (1 - a) + logo[j + 1,
                i + 1] * a) * b).astype(f4)
        lg = sst(0.35, 0.65, lg) * (z > 0) * (np.abs(x - 0.001) < 0.0094) * (np.abs(y - 0.0345) < 0.0094)
        lg = lg * (1 - sst(0.10, 0.03, np.abs(noise(P, 420, 97, 2))) * sst(0.0, 0.6, noise(P, 170, 98)))
    h = h * (1 - 0.75 * lg) + 0.00022 * lg
    sti = np.maximum.reduce([st1, st2, st3, st4, st5, st6, st7])
    sea = np.maximum.reduce([ks * gauss(ds, 0.0006), kt * gauss(dt, 0.0006), gauss(dc, 0.0009), kb * gauss(db, 0.0006),
                             m['onpalm'] * gauss(dp, 0.0006)])
    labio = np.maximum.reduce([ks * gauss(ds - 0.0009, 0.0007), kb * gauss(np.abs(db) - 0.0009, 0.0007),
                               kt * gauss(np.abs(dt) - 0.0009, 0.0007)]) * lea
    # --- desgaste, polvo y suciedad
    manch = noise(P, 48, 91, 4, 0.55)
    fibra = noise(P, 1500, 92, 2)
    roce = np.clip(cre * 0.9 + labio * 0.75 + m['tip'] * 0.45 + gauss(jd, 0.004) * isf * sst(0.3, 0.9, fs) * 0.4, 0,
        1.3)
    gas = lea * sst(0.38, 1.15, roce * (0.75 + 0.45 * noise(P, 130, 94, 2)) + 0.36 * manch + 0.28 * fibra)
    polvo = sst(0.15, 0.95, val + 0.45 * sea + 0.40 * manch) * (0.55 + 0.45 * noise(P, 400, 93))
    entre = isf * sst(0.35, 0.95, np.abs(fc)) * (1 - sst(0.80, 0.95, ft))
    return dict(h=h.astype(f4), m=m, cv=cv, logo=lg, val=val, cre=cre, gr=gr, fis=fis * lea, ch=ch, ma=ma, nerv=nerv,
        rib=rib, sti=sti, sea=sea, gas=gas,
                polvo=np.clip(polvo, 0, 1), entre=entre, pat=pat, manch=manch, fibra=fibra, ribete=ribete, P=P)


def glove_color(d, pal):
    """color (lineal) del guante para un bando"""
    m = d['m']
    n = len(d['h'])
    piel = mixc(np.broadcast_to(lin(pal['piel'][0]), (n, 3)).astype(f4), lin(pal['piel'][1]),
        sst(-0.8, 0.9, d['manch']) * 0.6)
    piel = piel * (1 + 0.10 * (d['gr'] - 0.6))[:, None]
    piel = mixc(piel, lin(pal['palma']), m['palm'] * 0.75)
    piel = mixc(piel, lin(pal['refuerzo']), d['pat'] * 0.8)
    piel = mixc(piel, lin(pal['piel_gastada']), np.clip(d['gas'], 0, 1) * 0.55)
    piel = piel * (1 - 0.40 * d['fis'])[:, None]
    punto = np.broadcast_to(lin(pal['punto'][0]), (n, 3)).astype(f4)
    punto = mixc(punto, lin(pal['punto'][1]), np.clip(0.36 + 0.24 * d['ch'] + 0.14 * d['ma'], 0, 1))
    punto = np.where(m['flex'][:, None] > 0.02,
        mixc(punto, lin(pal['punto'][1]),
            m['flex'] * sst(0.5, 1, d['nerv']) * 0.5) * (0.62 + 0.38 * mix(1.0, d['nerv'], m['flex']))[:, None], punto)
    puno = np.broadcast_to(lin(pal['puno'][0]), (n, 3)).astype(f4)
    puno = mixc(puno, lin(pal['puno'][1]), np.clip(0.38 + 0.17 * d['rib'] + 0.14 * d['fibra'] + 0.10 * d['cre'], 0, 1))
    col = piel * m['leather'][:, None] + punto * m['knit'][:, None] + puno * m['cuff'][:, None]
    col = col * (1 + 0.09 * d['fibra'] + 0.10 * d['manch'])[:, None]
    col = col * (1 - 0.28 * d['val'])[:, None] * (1 - 0.32 * d['entre'])[:, None] * (1 - 0.55 * d['sea'])[:, None]
    col = mixc(col, lin(pal['logo']) * (1 - 0.35 * d['gas'] - 0.2 * d['val'])[:, None], d['logo'] * 0.9)
    hilo = lin(pal['hilo']) * (0.9 + 0.2 * d['fibra'])[:, None]
    col = mix(col, hilo, (d['sti'] * 0.80)[:, None])
    return mixc(col, lin(pal['polvo']), d['polvo'] * 0.34)


def glove_rough(d):
    m = d['m']
    # cuero mate: con 0,60 el sol de frente lo dejaba del color de la piedra
    r = 0.79 + 0.07 * d['manch'] + 0.06 * (1 - d['gr']) - 0.11 * np.clip(d['gas'], 0,
        1) + 0.06 * d['fis'] + 0.06 * d['pat']
    r = r * m['leather'] + 0.93 * m['knit'] + 0.90 * m['cuff']
    r = mix(mix(r, 0.78, d['sti']), 0.62, d['logo'])
    return np.clip(r + 0.20 * d['polvo'] * m['leather'] + 0.10 * d['val'], 0.30, 0.98)


# ------------------------------------------------------------------------------------------------ accesorios


def paint_guard(P, at, G):
    """protector de nudillos y almohadillas de los dedos: piel acolchada con pespunte"""
    es_mano = at['mano'] > 0.5
    wu, wv = np.where(es_mano, 0.082, 0.0128), np.where(es_mano, 0.030, 0.0215)
    gu, gv = at['gu'], at['gv']
    eu, ev = np.minimum(gu, 1 - gu) * wu, np.minimum(gv, 1 - gv) * wv
    e = np.minimum(eu, ev)
    n = len(P)
    manch, fibra = noise(P, 48, 91, 4, 0.55), noise(P, 1500, 92, 2)
    gr, fino = leather_grain(P, 3)
    along = np.where(eu < ev, gv * wv, gu * wu)
    h = 0.000040 * gr + 0.000006 * fino
    st, hs = stitch_row(e - 0.0021, along, 0.0024, 8, w=0.00028)
    h += hs - 0.00030 * gauss(e - 0.0021, 0.0011)
    # acanaladuras de flexión entre los nudillos y a lo ancho de cada almohadilla
    ac = np.where(es_mano, 9.0, np.abs((gv * 3.0) % 1.0 - 0.5) / 3.0 * wv)
    k = sst(0.0026, 0.0034, e)
    can = k * np.where(es_mano, 0, gauss(np.abs(ac) - wv / 6.0, 0.0008))
    h -= 0.00030 * can
    arr = ridge(noise(P + 0.002 * noise(P, 120, 95)[:, None], (210, 460, 210), 96, 2), 0.9) * np.clip(0.35 + 1.1 * manch, 0, 1)
    h += k * 0.00011 * arr
    cre = sst(0.0010, 0.0, e) + 0.5 * sst(0.1, 0.45, arr)
    gas = sst(0.42, 1.15, cre * 0.80 + 0.30 * manch + 0.22 * fibra + 0.05 * k)
    polvo = sst(0.2, 0.9, can * 0.8 + 0.6 * gauss(e - 0.0021, 0.0010) + 0.4 * manch)
    return dict(h=h.astype(f4), gr=gr, st=st, gas=gas, polvo=np.clip(polvo, 0, 1), can=can, manch=manch, fibra=fibra,
        e=e)


def guard_color(d, pal):
    col = np.broadcast_to(lin(pal['prot'][0]),
        (len(d['h']), 3)) * (1 + 0.12 * (d['gr'] - 0.6) + 0.10 * d['manch'] + 0.08 * d['fibra'])[:, None]
    col = mixc(col, lin(pal['prot'][1]), np.clip(d['gas'], 0, 1) * 0.50)
    col = col * (1 - 0.45 * d['can'])[:, None]
    col = mix(col, lin(pal['hilo']), (d['st'] * 0.85)[:, None])
    return mixc(col, lin(pal['polvo']), d['polvo'] * 0.22)


def guard_rough(d):
    return np.clip(0.62 + 0.10 * d['manch'] - 0.16 * np.clip(d['gas'], 0, 1) + 0.16 * d['polvo'] + 0.08 * (1 - d['gr']),
        0.32, 0.95)


def webbing(a, c, half, P, paso=0.00125, ribs=None, seed=0):
    """cincha de nailon: a = a lo largo, c = a lo ancho (0 en el centro), half = medio ancho"""
    e = half - np.abs(c)
    k = np.floor(c / paso)
    fr = c / paso - k - 0.5
    fase = np.where((k.astype(int) % 2) == 0, 1.0, -1.0)
    v = np.cos(2 * math.pi * (a / 0.00165 + fase * fr * 0.55 + 0.25 * fase))            # espiga
    cord = np.sqrt(np.clip(1 - (2 * fr) ** 2, 0, 1))
    h = 0.000075 * cord + 0.000028 * v * cord
    canto = sst(0.0014, 0.0, e)
    h += 0.00010 * gauss(e - 0.0009, 0.0005) - 0.00035 * sst(0.0006, -0.0003, e)
    fib = noise(P, 1700, 101 + seed, 2)
    manch = noise(P, 60, 102 + seed, 3)
    pelo = canto * sst(-0.2, 0.7, fib)
    return h, cord, v, canto, pelo, fib, manch


def paint_strap(P, at, mat):
    """cincha del guante (velcro), tirador de goma y presilla del puño de la manga"""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    n = len(P)
    out = {k: np.zeros(n, f4) for k in ('h', 'claro', 'gas', 'st', 'velcro', 'canto', 'goma', 'polvo', 'fib')}
    ang = np.arctan2(z - 0.0012, x)
    q = mat == 0                                                           # cincha
    if q.any():
        a, c = ang[q] * 0.032, y[q] + 0.0505
        h, cord, v, canto, pelo, fib, man = webbing(a, c, 0.0110, P[q])
        st, hs = np.zeros(q.sum(), f4), 0
        for r in (-0.0082, 0.0082):
            s1, h1 = stitch_row(c - r, a, 0.0026, 11, w=0.00026)
            st = np.maximum(st, s1)
            hs = hs + h1
        # el gancho del velcro asoma en el extremo solapado
        vel = sst(0.0, 0.02, ang[q] - 1.35) * sst(2.55, 2.52, ang[q])
        out['h'][q] = h * (1 - 0.7 * vel) + hs + vel * 0.00020 * noise(P[q], 1500, 103)
        out['claro'][q] = 0.5 * cord + 0.25 * v
        out['gas'][q] = sst(0.35, 1.0, 0.75 * canto + 0.35 * man + 0.35 * pelo + 0.15 * cord)
        out['st'][q], out['velcro'][q], out['canto'][q], out['fib'][q] = st, vel, canto, fib
        out['polvo'][q] = sst(0.1, 0.9, 0.5 * man + 0.5 * (1 - cord) + 0.3 * vel)
    q = mat == 1                                                           # tirador de goma
    if q.any():
        r = np.cos(2 * math.pi * y[q] / 0.0021)
        out['h'][q] = 0.00022 * np.sign(r) * np.abs(r) ** 0.5 + 0.00001 * noise(P[q], 2500, 104)
        out['goma'][q] = 1
        out['claro'][q] = 0.5 + 0.5 * r
        out['gas'][q] = sst(0.3, 1.0, 0.5 * r + 0.5 * noise(P[q], 300, 105, 3))
        out['polvo'][q] = sst(0.3, -0.6, r) * 0.8
    q = mat == 2                                                           # presilla (u = largo, v = ancho)
    if q.any():
        gu, gv = at['gu'][q], at['gv'][q]
        a, c = (gu - 0.5) * 0.0405, (gv - 0.5) * 0.0204
        r0 = np.where(gu > 0.78, np.sqrt(np.clip(1 - ((gu - 0.78) / 0.22) ** 2, 0.0144, 1)), 1.0)
        c = c * r0
        half = 0.0102 * r0
        h, cord, v, canto, pelo, fib, man = webbing(a, c, half, P[q], seed=5)
        bx = np.maximum(np.abs(a + 0.0085) - 0.0070, np.abs(c) - 0.0072)
        s1, h1 = stitch_row(bx, a + c, 0.0023, 12, w=0.00026)
        d1 = np.abs((a + 0.0085) / 0.0070 - c / 0.0072) * 0.0050
        d2 = np.abs((a + 0.0085) / 0.0070 + c / 0.0072) * 0.0050
        s2, h2 = stitch_row(np.minimum(d1, d2), a * 1.4, 0.0023, 13, w=0.00026)
        ib = bx < 0
        s3, h3 = stitch_row(half - np.abs(c) - 0.0019, a, 0.0025, 14, w=0.00026)
        fuera = sst(0.0010, 0.0018, bx)
        out['h'][q] = h + h1 + np.where(ib, h2, 0) + h3 * fuera
        out['st'][q] = np.maximum.reduce([s1, np.where(ib, s2, 0), s3 * fuera])
        out['claro'][q] = 0.5 * cord + 0.25 * v
        out['gas'][q] = sst(0.35, 1.0, 0.8 * canto + 0.35 * man + 0.35 * pelo + 0.15 * cord)
        out['canto'][q], out['fib'][q] = canto, fib
        out['polvo'][q] = sst(0.1, 0.9, 0.5 * man + 0.5 * (1 - cord))
    out['mat'] = mat
    return out


def strap_color(d, pal):
    n = len(d['h'])
    base = np.where((d['mat'] == 2)[:, None], lin(pal['presilla'][0]), lin(pal['cincha'][0])).astype(f4)
    alto = np.where((d['mat'] == 2)[:, None], lin(pal['presilla'][1]), lin(pal['cincha'][1])).astype(f4)
    base = np.where((d['goma'] > 0.5)[:, None], lin(pal['goma']), base)
    col = mix(base * 0.62, base * 1.12, np.clip(0.35 + d['claro'], 0, 1)[:, None]) * (1 + 0.10 * d['fib'])[:, None]
    col = mix(col, alto, (np.clip(d['gas'], 0, 1) * 0.6)[:, None])
    col = col * (1 - 0.45 * d['velcro'])[:, None]
    col = mix(col, lin(pal['hilo']), (d['st'] * 0.8)[:, None])
    return mixc(col, lin(pal['polvo']), np.clip(d['polvo'], 0, 1) * 0.22)


def strap_rough(d):
    return np.clip(np.where(d['goma'] > 0.5, 0.62, 0.86) - 0.08 * d['gas'] + 0.08 * d['polvo'] + 0.08 * d['velcro'],
        0.35, 0.98)


def paint_watch_strap(P):
    """correa de nailon del reloj"""
    a = np.arctan2((P[:, 2] - 0.0015) / 0.0312, P[:, 0] / 0.0382) * 0.0375
    c = P[:, 1] + 0.0780
    h, cord, v, canto, pelo, fib, man = webbing(a, c, 0.0105, P, 0.00118, seed=9)
    s1, h1 = stitch_row(np.abs(c) - 0.0083, a, 0.0026, 15, w=0.00026)
    n = len(P)
    return dict(h=h + h1, claro=0.5 * cord + 0.25 * v,
        gas=sst(0.35, 1.0, 0.8 * canto + 0.35 * man + 0.35 * pelo + 0.15 * cord), st=s1,
                velcro=np.zeros(n, f4), canto=canto, goma=np.zeros(n, f4), fib=fib, polvo=sst(0.1, 0.9,
                    0.5 * man + 0.5 * (1 - cord)), mat=np.zeros(n, int))


def watch_color(d, pal):
    return strap_color(d, dict(pal, cincha=('#222427', '#54585e')))


def paint_cord(P):
    """pulsera de cuerda trenzada (nudo de cobra)"""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    a = np.arctan2(z - 0.0012, x) * 0.0345
    c = y + 0.0330
    p = 0.0060
    lado = np.where(c > 0, 1.0, -1.0)
    ac = np.abs(c)
    t = a / p + lado * 0.25 + 0.55 * (ac / 0.0045) ** 1.3 * lado
    fr = t - np.floor(t)
    lazo = np.sqrt(np.clip(1 - (2 * fr - 1) ** 2, 0, 1))
    tc = a / p * 2
    fc = tc - np.floor(tc)
    cen = np.sqrt(np.clip(1 - (2 * fc - 1) ** 2, 0, 1))
    k = sst(0.0017, 0.0010, ac)
    alt = mix(lazo, 0.55 + 0.45 * cen, k)
    tr = np.cos(2 * math.pi * (a * 0.8 + c * 1.5 * lado) / 0.00105) * np.cos(2 * math.pi * (a * 1.5 - c * 0.8 * lado) / 0.00105)
    h = 0.00095 * alt + 0.000055 * tr - 0.0003 * gauss(ac - 0.0014, 0.0003)
    man, fib = noise(P, 70, 111, 3), noise(P, 1800, 112, 2)
    return dict(h=h.astype(f4), alt=alt, tr=tr, man=man, fib=fib)


def cord_color(d, pal):
    col = mix(lin(pal['cuerda'][1]) * 0.55, lin(pal['cuerda'][0]), sst(0.15, 0.75, d['alt'])[:, None])
    # hebras de color sueltas en la trenza
    col = mix(col, lin(pal['cuerda'][2]), (sst(0.45, 0.8, d['tr']) * 0.45)[:, None])
    col = col * (1 + 0.10 * d['fib'] + 0.10 * d['man'])[:, None]
    return mixc(col, lin(pal['polvo']), np.clip(sst(0.7, 0.1, d['alt']) * 0.35 + 0.12 * d['man'], 0, 1))


# ------------------------------------------------------------------------------------------------ manga


def catmull(X, fx, fy):
    """muestreo bicúbico (Catmull-Rom) de una rejilla periódica en columnas"""
    ns, nt = X.shape[:2]
    i, j = np.floor(fx).astype(np.int32), np.clip(np.floor(fy).astype(np.int32), 0, ns - 2)
    tx, ty = (fx - i).astype(f4), (fy - j).astype(f4)

    def w(t):
        return (-0.5 * t + t * t - 0.5 * t ** 3, 1 - 2.5 * t * t + 1.5 * t ** 3, 0.5 * t + 2 * t * t - 1.5 * t ** 3,
            -0.5 * t * t + 0.5 * t ** 3)
    wx, wy = w(tx), w(ty)
    r = 0
    sh = (-1,) + (1,) * (X.ndim - 2)
    for a in range(4):
        jj = np.clip(j + a - 1, 0, ns - 1)
        s = 0
        for b in range(4):
            s = s + X[jj, (i + b - 1) % nt] * wx[b].reshape(sh)
        r = r + s * wy[a].reshape(sh)
    return r.astype(f4)


def gauss_grid(X, sg):
    """desenfoque de la rejilla de la tela (periódica alrededor del brazo, reflejada a lo largo)"""
    ns, nt = X.shape[:2]
    Y = np.concatenate([X[::-1], X, X[::-1]]).reshape(3 * ns, nt, -1)
    ky, kx = np.fft.fftfreq(3 * ns)[:, None], np.fft.rfftfreq(nt)[None]
    H = np.exp(-2 * (math.pi * sg) ** 2 * (kx * kx + ky * ky))[..., None]
    Z = np.fft.irfft2(np.fft.rfft2(Y, axes=(0, 1)) * H, s=(3 * ns, nt), axes=(0, 1))[ns:2 * ns]
    return Z.reshape(X.shape).astype(f4)


def grid_normals(X):
    du = np.roll(X, -1, 1) - np.roll(X, 1, 1)
    dv = np.gradient(X, axis=0)
    n = np.cross(du, dv)
    return (n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12)).astype(f4)


_CORTES = {}


def _camo_campos(p, q, bando):
    """campos de ruido del estampado de cada bando; semillas distintas: ninguna mancha cae en el mismo sitio"""
    z = np.zeros_like(p)
    k = {'A': 1200, 'B': 1700}[bando]
    P = np.stack([p, q, z], 1).astype(f4)
    # el borde sigue el hilo: un ruido de medio milímetro lo muerde un poco
    P = P + 0.00012 * np.stack([noise(P, 1700, k + 1), noise(P, 1700, k + 2), z], 1)
    if bando == 'A':
        # lascas: celdas grandes tendidas en diagonal, de cantos rectos, que se montan unas sobre otras
        R = np.stack([P[:, 0] * 0.80 + P[:, 1] * 0.60, P[:, 1] * 0.80 - P[:, 0] * 0.60, z], 1).astype(f4)
        R = R + 0.0035 * np.stack([noise(R, 36, k + 3), noise(R, 36, k + 4), z], 1).astype(f4)
        a, b, c = (cells(R + o, fr, k + i)[2] for i, (o, fr) in enumerate(((0.0, (17, 44, 1)), (2.3, (23, 60, 1)),
                                                                          (4.9, (15, 52, 1))), 11))
        return a, b, c
    # curvas de nivel: bandas anchas de un solo relieve; el tono solo pasa al vecino, nunca claro junto a oscuro
    Q = P + np.stack([0.0050 * noise(P, 30, k + 5), 0.0050 * noise(P, 30, k + 6), z], 1).astype(f4)
    R = np.stack([Q[:, 0] * 0.92 - Q[:, 1] * 0.39, Q[:, 1] * 0.92 + Q[:, 0] * 0.39, z], 1).astype(f4)
    return (noise(R, (36, 12, 1), k + 21, 3, 0.36),)


def camo_print(p, q, bando='A'):
    """estampado original en coordenadas de la tela (m). A: lascas en diagonal; B: curvas de nivel. Los cortes se
    calibran para que cada tono cubra siempre lo mismo. Devuelve máscaras (medio, claro, oscuro, negro)"""
    if bando not in _CORTES:
        gp, gq = np.meshgrid(np.linspace(-0.16, 0.16, 320), np.linspace(0.06, 0.42, 360))
        c = _camo_campos(gp.ravel().astype(f4), gq.ravel().astype(f4), bando)
        _CORTES[bando] = ([np.percentile(a, 100 - k) for a, k in zip(c, (42, 26, 24))] + [np.percentile(c[2], 92)]
            if bando == 'A' else [np.percentile(c[0], k) for k in (50, 76, 25, 7)])
    C = _CORTES[bando]
    c = _camo_campos(p, q, bando)

    def corte(n, u, pend=26.0):
        return np.clip((n - u) * pend + 0.5, 0, 1)
    if bando == 'A':
        return corte(c[0], C[0]), corte(c[1], C[1]), corte(c[2], C[2]), corte(c[2], C[3])
    n = c[0]
    return corte(-n, -C[0], 40), corte(n, C[1], 40), corte(-n, -C[2], 40), corte(-n, -C[3], 40)


class Sleeve:
    """geometría de la manga: panel plano (isla de UV), banda del puño y tela simulada"""
    S0, S1, BANDA = 0.0570, 0.4000, 0.0960

    def __init__(self, sim, circ, uvm, seam_th, cx, tab_u, costuras=()):
        """sim: dict(X rejilla fina, lu circunferencia real por fila, lv largo real por fila); circ(s): ancho del
        panel; uvm: (escala, du, dv) de metros a UV; band(th, s, h): punto de la banda"""
        self.X, self.lu, self.lv = sim['X'], sim['lu'], sim['lv']
        self.circ, self.uvm, self.seam_th, self.band = circ, uvm, seam_th, cx
        self.tab_u = tab_u
        self.costuras = costuras
        self.ns, self.nt = self.X.shape[:2]
        self.N = grid_normals(self.X)

    def coords(self, cov, res):
        u = ((cov % res) + 0.5) / res
        v = ((cov // res) + 0.5) / res
        k, du, dv = self.uvm
        cu, cv = (u - du) / k, (v - dv) / k
        C = self.circ(np.clip(cv, 0.05, 0.42))
        return cu, cv, cu / C + 0.5, C


def band_wave(th, s):
    """la banda del puño no es un tubo perfecto: ondas suaves y fruncido junto a las costuras"""
    k = sst(0.0575, 0.066, s) * sst(0.0965, 0.088, s)
    w = 0.00042 * np.sin(5 * th + 60 * s + 1.0) + 0.00030 * np.sin(9 * th - 95 * s + 0.4) + 0.00022 * np.sin(14 * th + 150 * s)
    return w * (0.35 + 0.65 * k)


def paint_sleeve(S, cov, res, G, ao_grid):
    """todo lo de la manga por téxel: posición fina, relieve y máscaras"""
    cu, cv, fr, C = S.coords(cov, res)
    n = len(cov)
    v = np.clip((cv - S.BANDA) / (S.S1 - S.BANDA), 0, 1)
    fx, fy = fr * S.nt, v * (S.ns - 1)
    th = S.seam_th + 2 * math.pi * fr
    tela = cv >= S.BANDA
    fuera = cv >= S.S0
    Pp = catmull(S.X, fx, fy)
    Pb = S.band(th, np.maximum(cv, S.S0), band_wave(th, cv)).astype(f4)
    P = np.where(tela[:, None], Pp, Pb)
    # coordenadas reales de la tela (m): a lo ancho p, a lo largo q
    q_fila = np.concatenate([[0], np.cumsum(S.lv)])
    qf = np.interp(fy, np.arange(S.ns), q_fila) + S.BANDA
    pw = np.interp(fy, np.arange(S.ns), S.lu) * S.nt
    p = np.where(tela, (fr - 0.5) * pw, cu)
    q = np.where(tela, qf, cv)
    # crestas y valles de la malla fina a tres escalas (en celdas de ~0,55 mm)
    cres = []
    for sg in (2.5, 6.0, 14.0):
        D = np.einsum('ijk,ijk->ij', S.X - gauss_grid(S.X, sg), grid_normals(gauss_grid(S.X, sg * 0.5)))
        cres.append(catmull(D[..., None], fx, fy)[:, 0] / (sg * 0.00055))
    k = tela.astype(f4)
    cresta = k * np.clip(sst(0.03, 0.22, cres[0]) * 0.45 + sst(0.05, 0.40, cres[1]) * 0.65, 0, 1)
    valle = k * np.clip(sst(-0.03, -0.25, cres[0]) * 0.35 + sst(-0.05, -0.40, cres[1]) * 0.45 + sst(-0.05, -0.45,
            cres[2]) * 0.4, 0, 1)
    ao = np.where(tela, catmull(ao_grid[..., None], fx, fy)[:, 0], 1.0)
    PQ = np.stack([p, q, np.zeros(n, f4)], 1).astype(f4)
    # ---- tejido: tafetán de hilo irregular y malla antirrotura que se pierde por zonas
    hilo = 0.00056
    wu = p + 0.00010 * noise(PQ, (90, 400, 1), 221)
    wv = q + 0.00010 * noise(PQ, (400, 90, 1), 222)
    tu, tv = np.cos(2 * math.pi * wu / hilo), np.cos(2 * math.pi * wv / hilo)
    par = np.where(((np.floor(wu / hilo) + np.floor(wv / hilo)).astype(np.int64) & 1) == 0, 1.0, -1.0)
    gru_u = _VAL[(np.floor(wu / hilo).astype(np.int64) * 13) & 4095]
    gru_v = _VAL[(np.floor(wv / hilo).astype(np.int64) * 29 + 777) & 4095]
    tej = 0.5 + 0.25 * (tu + tv) * (0.75 + 0.25 * par)
    cela, celb = 0.0061, 0.0054
    iu, iv = np.floor(p / cela + 0.5), np.floor(q / celb + 0.5)
    du = p - iu * cela + 0.00035 * _VAL[(iu.astype(np.int64) * 7) & 4095] + 0.00016 * noise(PQ, (120, 60, 1), 223)
    dv = q - iv * celb + 0.00035 * _VAL[(iv.astype(np.int64) * 11 + 99) & 4095] + 0.00016 * noise(PQ, (60, 120, 1), 224)
    fza = np.clip(0.55 + 0.55 * noise(PQ, 38, 225, 2), 0.10, 1.0)
    rs = np.maximum(gauss(du, 0.00034) * (0.7 + 0.5 * _VAL[(iu.astype(np.int64) * 3 + 5) & 4095]),
                    gauss(dv, 0.00034) * (0.7 + 0.5 * _VAL[(iv.astype(np.int64) * 5 + 8) & 4095])) * fza
    # ---- piezas cosidas
    sd = np.minimum(fr, 1 - fr) * C                                        # costura inferior (borde del panel)
    ct = [(np.abs(((fr - f + 0.5) % 1.0) - 0.5) * C, np.sign(((fr - f + 0.5) % 1.0) - 0.5)) for f in S.costuras]
    h = np.zeros(n, f4)
    st, sea, labio = np.zeros(n, f4), np.zeros(n, f4), np.zeros(n, f4)

    def fila(d, a, per, seed, k=1.0, **kw):
        nonlocal h, st
        s, hs = stitch_row(d, a, per, seed, **kw)
        k = np.asarray(k, f4)
        h = h + hs * k
        st = np.maximum(st, s * k)
    for i, (d, sg) in enumerate([(sd, None)] + ct):                        # costura cargada de dos agujas
        lad = d * (sg if sg is not None else 1)
        h += k * 0.00042 * (sst(0.0050, 0.0040, d) if sg is None else sst(-0.0036, -0.0028, lad) * sst(0.0036, 0.0030,
                lad))
        a = lad - 0.0034 if sg is not None else d - 0.0044
        sea = np.maximum(sea, k * gauss(a, 0.0006))
        labio = np.maximum(labio, k * gauss(lad - 0.0026, 0.0007))
        for r in ((-0.0021, 0.0021) if sg is not None else (0.0014, 0.0036)):
            fila(lad - r, q, 0.0027, 20 + i, k, w=0.00030, pull=0.0008)
        # frunces: ondas cortas perpendiculares a la costura
        fz = gauss(d, 0.0075) * k
        h += fz * 0.00022 * ridge(noise(np.stack([d * 0 + i, q, 0 * q], 1), (1, 210, 1), 230 + i) + 0.5 * noise(PQ,
                (60, 300, 1), 240 + i), 0.9)
    # refuerzo del codo: segunda capa con doble pespunte (misma tela)
    cup = (((math.radians(48.0) - S.seam_th) / (2 * math.pi)) % 1.0 - 0.5) * C
    r = 0.016
    qx, qy = np.abs(cu - cup) - 0.055 + r, (0.2850 - cv) + r
    qd = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - r
    ref = sst(0.0003, -0.0003, qd) * k
    ang = np.arctan2(np.maximum(qy, 0), np.maximum(qx, 1e-9))              # recorrido por el borde: lado, esquina, base
    aq = np.where(qy <= 0, cv, np.where(qx <= 0, np.abs(cu - cup), 0.285 + ang * r))
    h += ref * 0.00050
    for rr, sdn in ((0.0018, 31), (0.0072, 32)):
        fila(qd + rr, aq, 0.0027, sdn, k, w=0.00030)
    sea = np.maximum(sea, k * gauss(qd - 0.0004, 0.0006))
    labio = np.maximum(labio, k * gauss(qd + 0.0006, 0.0006))
    # banda del puño: dobladillo, dos filas por lado y el rizo del velcro
    kb = (fuera & ~tela).astype(f4)
    for c, sdn in ((0.0596, 33), (0.0620, 34), (0.0918, 35), (0.0941, 36)):
        fila(cv - c, cu, 0.0026, sdn, kb, w=0.00030)
    pd = np.maximum(np.abs(cu - S.tab_u) - 0.0345, np.abs(cv - 0.0770) - 0.0128)
    rizo = sst(0.0004, -0.0004, pd) * kb
    fila(pd + 0.0017, np.where(np.abs(cu - S.tab_u) - 0.0345 > np.abs(cv - 0.0770) - 0.0128, cv, cu), 0.0025, 37, kb,
        w=0.00028)
    lz = noise(PQ, 2300, 251, 2)
    h += rizo * (0.00030 + 0.00013 * lz)
    borde = kb * np.maximum(sst(0.0592, 0.0575, cv), sst(0.0946, 0.0958, cv))
    # ---- arrugas marcadas cortas (memoria del tejido), más donde la tela está comprimida
    W = PQ + 0.0016 * np.stack([noise(PQ, 130, 261), noise(PQ, 130, 262), np.zeros(n, f4)], 1)
    m1 = ridge(noise(W, (170, 330, 1), 263, 2, 0.5), 0.8)
    m2 = ridge(noise(np.stack([W[:, 0] * 0.8 + W[:, 1] * 0.6, W[:, 1] * 0.8 - W[:, 0] * 0.6, W[:, 2]], 1),
            (210, 420, 1), 264, 2, 0.5), 0.8)
    zona = np.clip(0.30 + 0.45 * noise(PQ, 42, 265, 2) + 0.40 * valle, 0.05, 1.0)
    h += fuera * (0.000115 * m1 + 0.000085 * m2) * zona * (1 - 0.6 * ref) * (1 - rizo)
    liso = 1 - rizo
    h += liso * (0.000026 * tej + 0.0000045 * (gru_u + gru_v) + 0.000034 * rs)
    h += 0.000005 * noise(PQ, 4200, 266)
    manch = noise(PQ, 20, 271, 4, 0.55)
    fib = noise(PQ, 1300, 272, 2)
    fibl = noise(PQ, (1800, 260, 1), 273) * 0.5 + noise(PQ, (260, 1800, 1), 274) * 0.5
    gas = sst(0.45, 1.25,
        cresta * (0.55 + 0.45 * noise(PQ, 55, 275, 2)) + labio * 0.55 + borde * 0.75 + 0.30 * manch + 0.26 * fibl)
    polvo = np.clip(sst(0.18, 1.0, valle * 0.75 + 0.55 * sea + 0.40 * manch + 0.18 * fib), 0, 1)
    return dict(P=P, cv=cv, h=h.astype(f4), p=p, q=q, tela=tela, fuera=fuera, cresta=cresta, valle=valle, ao=ao,
        tej=tej, gu=gru_u, gv=gru_v,
                rs=rs, st=st, sea=sea, labio=labio, borde=borde, ref=ref, rizo=rizo, lz=lz, gas=gas, polvo=polvo, manch=manch,
                fib=fib, fibl=fibl, camo={t: camo_print(p, q, t) for t in 'AB'}, m1=m1 * zona)


def sleeve_color(d, pal):
    n = len(d['h'])
    medio, claro, oscuro, negro = d['camo'][pal['camo']]
    col = np.broadcast_to(lin(pal['base']), (n, 3)).astype(f4)
    for m, c in ((medio, 'medio'), (claro, 'claro'), (oscuro, 'oscuro'), (negro, 'negro')):
        col = mixc(col, lin(pal[c]), m)
    # tinta comida por el uso: las crestas y los hilos altos dejan ver la tela sin teñir
    des = np.clip(d['gas'], 0, 1)
    col = mixc(col, lin(pal['destenido']), np.clip(des * (0.34 + 0.25 * d['tej']) + 0.05 + 0.06 * d['manch'], 0, 0.7))
    col = col * (1 + 0.05 * (d['gu'] + d['gv']) + 0.09 * (d['tej'] - 0.5) * 2 + 0.05 * d['fib'] + 0.08 * d['manch'])[:,
        None]
    col = col * (1 - 0.10 * d['rs'])[:, None]
    col = mix(col, lin(pal['rizo']) * (0.85 + 0.35 * d['lz'])[:, None], d['rizo'][:, None])
    col = np.where(d['fuera'][:, None], col, lin(pal['forro']))
    col = col * (1 - 0.10 * d['ref'])[:, None]
    col = col * (1 - 0.16 * d['valle'])[:, None] * (0.70 + 0.30 * d['ao'])[:, None] * (1 - 0.45 * d['sea'])[:, None]
    col = mix(col, lin(pal['pespunte']) * (0.9 + 0.2 * d['fib'])[:, None], (d['st'] * 0.85)[:, None])
    return mixc(col, lin(pal['polvo']), d['polvo'] * 0.22)


def sleeve_rough(d):
    r = 0.86 - 0.07 * np.clip(d['gas'], 0,
        1) + 0.05 * d['valle'] + 0.03 * d['manch'] - 0.03 * d['rs'] - 0.03 * (d['tej'] - 0.5)
    r = mix(r, 0.96, d['rizo'])
    return np.clip(mix(r, 0.74, d['st']) + 0.06 * d['polvo'], 0.55, 0.98)


# ------------------------------------------------------------------------------------------------ oclusión


def visibility_ao(occ, pts, nrm, ndir=160, px=0.0009, bias=0.0011, alcance=0.045, seed=4):
    """oclusión ambiental de verdad sin trazar rayos: se mira la nube de puntos `occ` desde ndir direcciones con un
    mapa de profundidad y cada punto acumula las que lo ven, ponderadas por el coseno. Solo ocluye lo que está a
    menos de `alcance` (m)."""
    rng = np.random.default_rng(seed)
    i = np.arange(ndir) + 0.5
    ph = np.arccos(1 - 2 * i / ndir)
    ga = math.pi * (1 + 5 ** 0.5) * i
    D = np.stack([np.cos(ga) * np.sin(ph), np.sin(ga) * np.sin(ph), np.cos(ph)], 1)

    def una(d):
        a = np.cross(d, (0.3, 0.8, 0.52) if abs(d[1]) < 0.9 else (1, 0, 0))
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        ang = rng.uniform(0, 6.28)
        a, b = a * math.cos(ang) + b * math.sin(ang), b * math.cos(ang) - a * math.sin(ang)
        M = np.stack([a, b, d], 1).astype(f4)
        U, V = occ @ M, pts @ M
        lo = np.minimum(U[:, :2].min(0), V[:, :2].min(0)) - 3 * px
        w, h = (np.ceil((np.maximum(U[:, :2].max(0), V[:, :2].max(0)) - lo) / px).astype(int) + 4)
        Z = np.full(w * h, -1e9, f4)
        k = np.floor((U[:, :2] - lo) / px).astype(np.int64)
        o = np.argsort(U[:, 2], kind='stable')
        for ox in (0, 1):
            for oy in (0, 1):
                kk = (k[o, 0] + ox) * h + k[o, 1] + oy
                T = np.full(w * h, -1e9, f4)
                T[kk] = U[o, 2]
                Z = np.maximum(Z, T)
        q = np.floor((V[:, :2] - lo) / px - 0.5).astype(np.int64)
        c = np.maximum(nrm @ d.astype(f4), 0)
        s = np.zeros(len(V), f4)
        for ox in (0, 1):
            for oy in (0, 1):
                g = Z[(q[:, 0] + ox) * h + q[:, 1] + oy] - V[:, 2]
                s += np.where(g > bias + 0.0012 * (1 - c), 1 - sst(alcance * 0.5, alcance, g), 0) * 0.25
        return c * (1 - s), c
    A, C = 0, 0
    with ThreadPoolExecutor(HILOS) as ex:
        for v, c in ex.map(una, D):
            A, C = A + v, C + c
    return np.clip(A / np.maximum(C, 1e-6), 0, 1).astype(f4)


def sample_tris(co, lv, tri, paso=0.0007):
    """puntos repartidos por una malla (para ocluir sin huecos)"""
    P = co[lv[tri]]
    ar = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
    n = np.maximum(1, np.ceil(ar / paso ** 2)).astype(int)
    k = np.repeat(np.arange(len(P)), n)
    r = np.random.default_rng(1).uniform(size=(len(k), 2))
    f = r.sum(1) > 1
    r[f] = 1 - r[f]
    return (P[k, 0] + (P[k, 1] - P[k, 0]) * r[:, :1] + (P[k, 2] - P[k, 0]) * r[:, 1:]).astype(f4)


PALETAS = {
    'A': dict(
        guante=dict(piel=('#2b2c2f', '#35373a'), piel_gastada='#54565a', palma='#333437', refuerzo='#252629',
                    punto=('#1f2124', '#383b41'), puno=('#25272b', '#434750'), logo='#7d828a', hilo='#4b4f56',
                    polvo='#5f594d', prot=('#2a2c30', '#63676d'), cincha=('#2d2f33', '#5e6268'),
                    presilla=('#484c52', '#7b8087'), goma='#222327', cuerda=('#4b5058', '#22252a', '#7d838b')),
        manga=dict(camo='A', base='#596069', medio='#4a5159', claro='#6f7780', oscuro='#3a4047', negro='#2c3036',
                   destenido='#868d96', rizo='#33373c', forro='#5d646c', pespunte='#3a3f45',
                   polvo='#75736c')),
    'B': dict(
        guante=dict(piel=('#5a4a34', '#6e5b41'), piel_gastada='#a08a66', palma='#6b583d', refuerzo='#453828',
                    punto=('#2d261d', '#4a3f31'), puno=('#382f24', '#625541'), logo='#8f8468', hilo='#7a6d51',
                    polvo='#a08f70', prot=('#40372b', '#857557'), cincha=('#3b342a', '#75684f'),
                    presilla=('#65593f', '#96896a'), goma='#2c2720', cuerda=('#6a5e46', '#352e24', '#9d8f70')),
        manga=dict(camo='B', base='#807259', medio='#6e6049', claro='#968768', oscuro='#5b4e3c', negro='#4a3f31',
                   destenido='#ad9f80', rizo='#554a3a', forro='#85785f', pespunte='#574c3b',
                   polvo='#a4936f')),
}


class Blur:
    """desenfoque de valores por téxel en el atlas, sin mezclar islas con el vacío"""

    def __init__(self, atlas, cov):
        self.a, self.cov = atlas, cov
        r = atlas.res
        y, x = cov // r, cov % r
        self.y0, self.x0 = max(0, y.min() - 40), max(0, x.min() - 40)
        self.sh = (min(r, y.max() + 41) - self.y0, min(r, x.max() + 41) - self.x0)
        self.ix = (y - self.y0) * self.sh[1] + (x - self.x0)
        self.m = np.zeros(self.sh, f4).ravel()
        self.m[self.ix] = 1
        self.m = self.m.reshape(self.sh)
        self.c = {}

    def blur(self, v, s):
        g = np.zeros(self.sh, f4).ravel()
        g[self.ix] = v
        if s not in self.c:
            self.c[s] = np.maximum(blur(self.m, s), 1e-4)
        return (blur(g.reshape(self.sh), s) / self.c[s]).ravel()[self.ix]


def fill(cov_mask, iters=40):
    """índice del téxel cubierto más cercano (margen entre islas)"""
    h, w = cov_mask.shape
    idx = np.where(cov_mask, np.arange(h * w, dtype=np.int32).reshape(h, w), np.int32(-1))
    for it in range(iters):
        new = idx.copy()
        for dy, dx in ((0, 1), (0, -1), (1, 0),
            (-1, 0)) + (((1, 1), (1, -1), (-1, 1), (-1, -1)) if it % 2 == 0 else ()):
            sh = np.roll(idx, (dy, dx), axis=(0, 1))
            m = (new < 0) & (sh >= 0)
            new[m] = sh[m]
        idx = new
    return idx
