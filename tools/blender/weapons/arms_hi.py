"""
arms_hi.py - brazos en primera persona: tela y guante de alta resolución, malla del juego y cambio de brazos en los GLB.

Solo numpy (y Pillow para leer y guardar imágenes); lo llama bdb_arms.py en este orden y también se puede usar suelto:
    python3 arms_hi.py sim       simula la manga (cuadrícula de 601x512) y las arrugas del guante  (unos 8 min, 2 hilos)
    python3 arms_hi.py prep      deja hi_glove.npz / hi_sleeve.npz para que Blender las diezme (bdb_arms.decimate_hi)
    python3 arms_hi.py compose [--res 4096]     malla de reposo (rest.npz) y texturas (tex/arms_*.png)
    python3 arms_hi.py pack [--a carpeta]       arms.glb y arms_b.glb
    python3 arms_hi.py swap [arma,arma…] [--desde carpeta] [--a carpeta]     cambia SOLO las mallas de brazo de cada
                                                arma con la pose guardada en poses.json; el resto del GLB no se toca

Todo vive en _build/arms/hi (BDB_ARMS_DIR lo cambia). Ejes de Blender: mano derecha en reposo, muñeca en el origen, dedos
hacia +Y, dorso +Z; la manga va hacia -Y y «s» es la distancia a la muñeca.

  1. Manga (Tela, simular_manga): tubo comprimido y retorcido sobre el antebrazo cuyas longitudes de reposo crecen
     hasta las del patrón: la holgura pandea sola en diamantes junto al puño y en espiral hacia el codo.
  2. Guante (arrugas_guante): la piel crece por zonas (articulaciones, palma, muñeca, base del pulgar) sobre la mano
     rígida y pandea hacia fuera; por eso las arrugas también cambian la silueta.
  3. compose: reproyecta las UV, monta manga + puño + forro, traslada el protector a la piel arrugada y pinta.
  4. pose_mesh: coloca la malla con cuaterniones duales, alisa las articulaciones conservando el detalle y ciñe el
     protector de los nudillos. Es la misma función para bdb_arms.attach_arms y para «swap».
"""
import io
import json
import math
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'characters', 'blender'))
import arms_paint as AP
from arms_paint import f4, gauss, log, noise, sst

AQUI = os.path.dirname(os.path.abspath(__file__))
ARMS_DIR = os.environ.get('BDB_ARMS_DIR') or os.path.join(AQUI, '_build', 'arms')
HI = os.path.join(ARMS_DIR, 'hi')
TEX = os.path.join(ARMS_DIR, 'tex')
GLB_DIR = os.path.abspath(os.path.join(AQUI, '..', '..', '..', 'public', 'assets', 'weapons'))
POSES = os.path.join(HI, 'poses.json')
ARMAS = ('toro_ar', 'bravo_pistol', 'chispa_smg', 'trueno_sg', 'halcon_sr', 'knife', 'frag')
HUESOS = ('hand', 'forearm', 'index_01', 'index_02', 'index_03', 'middle_01', 'middle_02', 'middle_03', 'ring_01',
          'ring_02', 'ring_03', 'pinky_01', 'pinky_02', 'pinky_03', 'thumb_01', 'thumb_02', 'thumb_03')
PALMA_L = np.array([0.0, 0.050, -0.0175, 1.0])          # bdb_arms.PALM_C
hp = lambda f: os.path.join(HI, f)


# ------------------------------------------------------------------------------------------------ manga simulada
XS = np.array([0.050, 0.096, 0.112, 0.150, 0.230, 0.320, 0.420])
RX = np.array([0.0368, 0.0368, 0.0405, 0.0430, 0.0480, 0.0498, 0.0494])
RZ = np.array([0.0298, 0.0298, 0.0338, 0.0370, 0.0430, 0.0456, 0.0454])


def radii(s):
    f = lambda Y: sum(np.interp(s + 0.008 * (2.0 * i / 6 - 1), XS, Y) for i in range(7)) / 7
    return f(RX), f(RZ), -0.0030 * sst(0.10, 0.24, s), 0.0015 + 0.0015 * sst(0.10, 0.26, s)


SEAM = math.radians(-62)
S0, S1 = 0.0950, 0.4000


class Tela:
    def __init__(self, nt, ns, p):
        self.p, self.nt, self.ns = p, nt, ns
        self.fr = np.arange(nt) / nt
        self.v = np.linspace(0, 1, ns + 1)
        self.rest()

    def rest(self):
        p, nt, ns = self.p, self.nt, self.ns
        ss = S0 + (S1 - S0) * self.v
        rx, rz, _, _ = radii(np.maximum(ss, p['gath']))
        C = 2 * np.pi * np.sqrt((rx**2 + rz**2) / 2) * p['ease']
        self.lu = (C / nt)[:, None].astype(f4)
        sm = 0.5 * (ss[1:] + ss[:-1])[:, None]
        thm = (SEAM + 2 * np.pi * (self.fr + 0.5 / nt))[None]
        # holgura: más junto al puño y hacia el codo, y desigual alrededor del brazo
        rg = np.random.default_rng(p['seed'] + 100)
        nz = 0
        for m in range(12):
            nz = nz + np.sin(rg.integers(1, 4) * thm + rg.uniform(8, 45) * sm + rg.uniform(0, 6.28)) / np.sqrt(12)
        sl = p['slack'] * (1 - sst(0.13, 0.20, sm) * p['mid'] + sst(0.24, 0.33,
                sm) * p['codo']) * (1 + p['var'] * nz) * (1 + 0.25 * np.cos(thm - p['bag']))
        sl = np.clip(sl, -0.01, 0.6)
        lv = (S1 - S0) / ns * (1 + sl) * np.ones((1, nt))
        # costura: fruncido, 7 % más corta
        self.slack = sl
        d = np.minimum(self.fr, 1 - self.fr) * C.mean()
        lv *= 1 - p['pucker'] * np.exp(-(d / 0.0035) ** 2)[None]
        self.lv = lv.astype(f4)
        self.dl = None

    def tube(self, send, twist, tilt, noise, rng):
        v = self.v[:, None]
        th = (SEAM + 2 * np.pi * self.fr)[None]
        ss = S0 + (S1 - S0) * v
        rx, rz, cx, cz = (a[:, None] for a in radii(ss[:, 0]))
        k = sst(0, 0.06, v)
        e = self.p['ease']
        r1 = 0.0368 * (1 - k) + rx * e * k
        r2 = 0.0298 * (1 - k) + rz * e * k
        a = th + twist * v
        s = S0 + (send - S0) * v + tilt * np.cos(a - self.p['tilt_dir']) * v ** 2
        n = 0
        if noise:
            for m in range(16):
                n = n + np.sin(rng.integers(1, 10) * th + rng.uniform(5, 70) * ss + rng.uniform(0, 6.28)) / 16
            n = noise * n * k
        return np.stack([cx + (r1 + n) * np.cos(a), -s, cz + (r2 + n) * np.sin(a)], -1).astype(f4)

    def body(self, X):
        """empuja fuera del antebrazo"""
        s = -X[..., 1]
        tab = self._tab
        i = np.clip((s - 0.05) / 0.0005, 0, len(tab[0]) - 1).astype(np.int32)
        rx, rz, cx, cz = (t[i] for t in tab)
        x, z = X[..., 0] - cx, X[..., 2] - cz
        q = np.sqrt((x / rx) ** 2 + (z / rz) ** 2) + 1e-9
        inside = q < 1
        k = np.where(inside, 1 / q, 1).astype(f4)
        X[..., 0] = cx + x * k
        X[..., 2] = cz + z * k
        return inside

    def make_body(self):
        s = 0.05 + 0.0005 * np.arange(1200)
        rx, rz, cx, cz = radii(np.minimum(s, 0.42))
        b = self.p['body']
        bk = b + (0.96 - b) * (1 - sst(0.096, 0.130, s))
        self._tab = [a.astype(f4) for a in (rx * bk, rz * bk, cx, cz)]


def step_dist(X, sa, sb, l, w, only=None):
    a, b = X[sa], X[sb]
    d = b - a
    n = np.sqrt(np.einsum('...i,...i->...', d, d)) + 1e-9
    e = (n - l) / n
    if only == 'min':
        e = np.minimum(e, 0)
    if only == 'max':
        e = np.maximum(e, 0)
    c = (0.5 * w * e)[..., None] * d
    X[sa] = a + c
    X[sb] = b - c


def self_pairs(X, h, gap):
    ns, nt = X.shape[:2]
    P = X.reshape(-1, 3)
    q = np.floor(P / h).astype(np.int64)
    q -= q.min(0) - 1
    dim = q.max(0) + 3
    key = (q[:, 0] * dim[1] + q[:, 1]) * dim[2] + q[:, 2]
    o = np.argsort(key, kind='stable')
    ks = key[o]
    I, J = [], []
    offs = [(0, 0, 0)] + [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)
                          if (a, b, c) > (0, 0, 0)]
    for a, b, c in offs:
        k2 = key + (a * dim[1] + b) * dim[2] + c
        lo = np.searchsorted(ks, k2, 'left')
        hi = np.searchsorted(ks, k2, 'right')
        cnt = hi - lo
        tot = int(cnt.sum())
        if not tot:
            continue
        i = np.repeat(np.arange(len(P)), cnt)
        st = np.repeat(lo - np.concatenate([[0], np.cumsum(cnt)[:-1]]), cnt)
        j = o[st + np.arange(tot)]
        if (a, b, c) == (0, 0, 0):
            m = i < j
            i, j = i[m], j[m]
        ri, ci = np.divmod(i, nt)
        rj, cj = np.divmod(j, nt)
        dc = np.abs(ci - cj)
        dc = np.minimum(dc, nt - dc)
        m = (np.maximum(np.abs(ri - rj), dc) > gap)
        i, j = i[m], j[m]
        d = P[j] - P[i]
        m = (d * d).sum(1) < h * h
        I.append(i[m])
        J.append(j[m])
    return np.concatenate(I), np.concatenate(J)


def lens(X):
    f = lambda d: np.sqrt((d * d).sum(-1)).astype(f4)
    return [f(np.roll(X, -1, 1) - X), f(X[1:] - X[:-1]), f(np.roll(X[1:], -1, 1) - X[:-1]),
        f(np.roll(X[1:], 1, 1) - X[:-1])]


def run(c, X, steps, X0=None, dt=1 / 240., nombre=''):
    """X0: forma de partida sin tensión; el reposo crece desde ella hasta el panel real (la holgura pandea sola)."""
    p = c.p
    ns, nt = c.ns, c.nt
    dgr = np.sqrt((0.5 * (c.lu[1:] + c.lu[:-1])) ** 2 + c.lv ** 2).astype(f4)
    R1 = [np.broadcast_to(c.lu, (ns + 1, nt)).astype(f4), c.lv, dgr, dgr]
    R0 = R1 if X0 is None else lens(X0)
    tgt0, tgt1 = X[0].copy(), X[-1].copy()
    V = np.zeros_like(X)
    c.make_body()
    g = np.array(p['g'], f4)
    t0 = time.time()
    S = np.s_
    ev, od = S[:, 0::2], S[:, 1::2]
    h_self = p['selfd']
    gap = max(3, int(math.ceil(h_self * 1.6 / float(c.lv.mean()))))
    pairs = None
    bu, bv = p['bend'], p['bend']
    half = p.get('min_bend_ratio', 0.0)
    for it in range(steps):
        k = min(1.0, it / (steps * p['pushfrac']))
        k = k * k * (3 - 2 * k)
        lum, lv, dga, dgb = [a * (1 - k) + b * k for a, b in zip(R0, R1)]
        lum = np.concatenate([lum, lum[:, :1]], 1)
        Xp = X.copy()
        V *= p['damp']
        X = X + V * dt + g * (dt * dt)
        X[0] = tgt0
        X[-1] = tgt1
        for _ in range(p['iters']):
            # trama (circunferencia)
            Y = X
            a = Y[:, 0::2]
            b = Y[:, 1::2]
            for (sa, sb) in (((S[:], S[0::2]), (S[:], S[1::2])),):
                step_dist(Y, (sa[0], sa[1]), (sb[0], sb[1]), lum[:, 0:-1:2], p['ku'])
            R = np.roll(Y, -1, 1)
            step_dist(R, (S[:], S[0::2]), (S[:], S[1::2]), lum[:, 1::2], p['ku'])
            Y = np.roll(R, 1, 1)
            # urdimbre
            step_dist(Y, (S[0:-1:2],), (S[1::2],), lv[0::2][:len(Y[1::2])], p['kv'])
            step_dist(Y, (S[1:-1:2],), (S[2::2],), lv[1::2][:len(Y[2::2])], p['kv'])
            # cizalla: dos diagonales, por filas pares e impares
            for sh in (1, -1):
                R = np.roll(Y, -sh, 1)
                for q in (0, 1):
                    A = Y[q:-1:2]
                    B = np.roll(Y[q + 1::2], -sh, 1)
                    n_ = min(len(A), len(B))
                    A, B = A[:n_], B[:n_]
                    d = B - A
                    n = np.sqrt(np.einsum('...i,...i->...', d, d)) + 1e-9
                    cc = (0.5 * p['ks'] * (n - (dga if sh == 1 else dgb)[q::2][:n_]) / n)[..., None] * d
                    Y[q:-1:2][:n_] += cc
                    Y[q + 1::2][:n_] -= np.roll(cc, sh, 1)
            # flexión: laplaciano por direcciones (suaviza curvatura), más fuerte cuanto más cerrada la curva
            if bu > 0:
                Lp = np.roll(Y, 1, 1) + np.roll(Y, -1, 1) - 2 * Y
                corr = bu * 0.25 * Lp
                Y += corr
                Y -= 0.5 * (np.roll(corr, 1, 1) + np.roll(corr, -1, 1))
                Lp = np.zeros_like(Y)
                Lp[1:-1] = Y[2:] + Y[:-2] - 2 * Y[1:-1]
                corr = bv * 0.25 * Lp
                Y += corr
                Y[1:] -= 0.5 * corr[:-1]
                Y[:-1] -= 0.5 * corr[1:]
            X = Y
            X[0] = tgt0
            X[-1] = tgt1
        # choque consigo misma
        if it % p['selfevery'] == 0:
            pairs = self_pairs(X, h_self * 1.25, gap)
        if pairs is not None and len(pairs[0]):
            I, J = pairs
            P = X.reshape(-1, 3)
            d = P[J] - P[I]
            n = np.sqrt((d * d).sum(1)) + 1e-9
            m = n < h_self
            I_, J_ = I[m], J[m]
            corr = (0.5 * 0.6 * (h_self - n[m]) / n[m])[:, None] * d[m]
            cnt = np.bincount(I_, minlength=len(P)) + np.bincount(J_, minlength=len(P))
            w = 1 / np.maximum(cnt, 1)
            acc = np.zeros_like(P)
            for ax in range(3):
                acc[:, ax] = np.bincount(J_, corr[:, ax], len(P)) - np.bincount(I_, corr[:, ax], len(P))
            P += (acc * np.minimum(1, w * 1.6)[:, None]).astype(f4)
        ins = c.body(X)
        # rozamiento con el brazo
        D = X - Xp
        X -= (D * (p['fric'] * ins[..., None])).astype(f4)
        X[0] = tgt0
        X[-1] = tgt1
        V = (X - Xp) / dt
        sp = np.sqrt((V * V).sum(-1, keepdims=True))
        V *= np.minimum(1, 0.6 / (sp + 1e-9)).astype(f4)
        if it % 200 == 0:
            log(nombre, it, round(time.time() - t0, 1), 'pares', 0 if pairs is None else len(pairs[0]), 'vmax',
                float(sp.max()))
    return X


def fft_noise(shape, wl, rng, aniso=1.0):
    """ruido suave periódico de longitud de onda wl (en celdas), varianza 1"""
    ky = np.fft.fftfreq(shape[0])[:, None]
    kx = np.fft.rfftfreq(shape[1])[None]
    k = np.sqrt((ky * aniso) ** 2 + kx ** 2)
    H = np.exp(-((k * wl - 1) / 0.45) ** 2)
    n = np.fft.irfft2(np.fft.rfft2(rng.normal(size=shape)) * H, s=shape)
    return (n / n.std()).astype(f4)


def micro(X, amp, rng):
    sh = X.shape[:2]
    n = fft_noise(sh, 10, rng) * 0.6 + fft_noise(sh, 18, rng) * 0.6
    m = np.clip(0.5 + 0.5 * fft_noise(sh, 90, rng), 0, 1.6)
    env = sst(0, 0.03, np.linspace(0, 1, sh[0]))[:, None]
    env = env * env[::-1]
    return (X + AP.grid_normals(X) * (amp * n * m * env)[..., None]).astype(f4), m


def up2(X):
    """duplica la resolución (Catmull-Rom periódico en u, abierto en v)"""
    a = np.roll(X, 1, 1)
    b = np.roll(X, -1, 1)
    c_ = np.roll(X, -2, 1)
    m = (-a + 9 * X + 9 * b - c_) / 16
    Y = np.empty((X.shape[0], X.shape[1] * 2, 3), f4)
    Y[:, 0::2] = X
    Y[:, 1::2] = m
    P = np.concatenate([2 * Y[:1] - Y[1:2], Y, 2 * Y[-1:] - Y[-2:-1]])
    m = (-P[:-3] + 9 * P[1:-2] + 9 * P[2:-1] - P[3:]) / 16
    Z = np.empty((X.shape[0] * 2 - 1, Y.shape[1], 3), f4)
    Z[0::2] = Y
    Z[1::2] = m
    return Z

MANGA = dict(ease=1.02, slack=0.18, twist=32.0, tilt=0.012, tilt_dir=2.6, body=0.87, pucker=0.07, g=(0, 0, 0),
    selfd=0.0016, bend=0.015,
             bend2=0.02, bend3=0.016, ku=0.9, kv=0.9, ks=0.25, iters=6, damp=0.97, pushfrac=0.7, selfevery=4, fric=0.25, noise=0.005,
             seed=8, nt=128, ns=150, steps=900, steps2=250, steps3=130, nfin=0.0007, mic=0.055, gath=0.135, mid=0.45, codo=0.35,
             var=0.6, bag=0.4)


def simular_manga(p=MANGA):
    """pandeo de la manga en tres niveles (151x128, 301x256 y 601x512); guarda manga.npy y los parámetros"""
    rng = np.random.default_rng(p['seed'])
    c = Tela(p['nt'], p['ns'], p)
    tw = math.radians(p['twist'])
    X0 = c.tube(S1, tw, p['tilt'], 0, rng)
    X = run(c, c.tube(S1, tw, p['tilt'], p['noise'], rng), p['steps'], X0, nombre='manga 1')
    for n in range(2):
        X = up2(X)
        c = Tela(X.shape[1], X.shape[0] - 1, dict(p, bend=(p['bend2'], p['bend3'])[n]))
        # arrugas finas: algo más de tela por zonas y un ruido corto que las siembra
        X, m = micro(X, p['nfin'] / (n + 1), rng)
        c.lv = (c.lv * (1 + p['mic'] * m[:-1])).astype(f4)
        c.lu = (c.lu * (1 + p['mic'] * 0.6 * m)).astype(f4)
        X = run(c, X, (p['steps2'], p['steps3'])[n], nombre='manga %d' % (n + 2))
    np.save(hp('manga.npy'), X)
    json.dump(p, open(hp('manga.json'), 'w'))


# ------------------------------------------------------------------------------------------------ arrugas del guante


def edges_of(Q):
    e = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])
    e.sort(1)
    e = np.unique(e, axis=0)
    d = np.concatenate([Q[:, [0, 2]], Q[:, [1, 3]]])
    return e, d


class Acc:
    """suma por vértice de contribuciones por arista, ordenada una vez"""
    def __init__(self, I, J, n):
        k = np.concatenate([I, J])
        self.o = np.argsort(k, kind='stable')
        ks = k[self.o]
        self.st = np.flatnonzero(np.r_[True, ks[1:] != ks[:-1]])
        self.v = ks[self.st]
        self.n = n

    def __call__(self, ci, cj):
        c = np.concatenate([ci, cj])[self.o]
        r = np.zeros((self.n, 3), f4)
        r[self.v] = np.add.reduceat(c, self.st, axis=0)
        return r


def growth(P, N, at, E):
    """crecimiento de cada arista según su dirección y la zona"""
    i, j = E[:, 0], E[:, 1]
    M = 0.5 * (P[i] + P[j])
    D = P[j] - P[i]
    L = np.linalg.norm(D, axis=1)
    d = D / L[:, None]
    a = {k: 0.5 * (v[i] + v[j]) for k, v in at.items()}
    x, y, z = M.T
    ft, fs, fc, jd, tp, cuff = (a[k] for k in ('ft', 'fs', 'fc', 'jd', 'tp', 'cuff'))
    isf = sst(-0.05, 0.03, ft)
    tip = sst(0.30, 0.45, tp) * isf
    mano = 1 - isf
    dj = np.abs(at['jd'][j] - at['jd'][i])
    cl = np.where((dj < 1.2 * L), np.minimum(dj / L, 1), 0) ** 2      # a lo largo del dedo
    n1 = noise(M, 42, 301, 2)
    n2 = noise(M, 75, 302, 2)
    n3 = noise(M, 30, 303)
    trozos = np.clip(0.55 + 1.5 * n1, 0, 2.2)
    trozos2 = np.clip(0.45 + 1.6 * n2, 0, 2.2)      # arrugas por zonas, no anillos enteros
    # dirección de compresión en el plano de la mano

    def dir2(ang):
        return (d[:, 0] * np.sin(ang) + d[:, 1] * np.cos(ang)) ** 2 + 0.35 * d[:, 2] ** 2
    cor = sst(0.0095, 0.0050, np.abs(jd))
    g = isf * (1 - tip) * cl * (sst(0.45, -0.35, fs) * (0.30 * gauss(jd, 0.0058) * (0.75 + 0.5 * n2) + 0.030 * trozos2)
                                + sst(0.1, 0.7, fs) * (0.05 * cor + 0.020 * trozos2) + 0.045 * trozos2 * gauss(fs, 0.6))
    g += isf * (1 - tip) * (1 - cl) * 0.012 * trozos2
    g += isf * cl * sst(0.10, 0.02, ft) * 0.07
    cy = dir2(0.55 * n3)
    mun = gauss(y - 0.001, 0.0145)
    g += cy * mun * 0.115 * (0.35 + 0.8 * trozos)
    pun = sst(0.4, 0.6, cuff) * (1 - mun) * sst(0.0100, 0.0150, np.abs(y + 0.0505))
    g += dir2(0.5 * n2) * pun * 0.085 * (0.2 + trozos)
    kd = mano * (1 - sst(0.4, 0.6, cuff))
    dor = kd * sst(0.0, 0.5, fs)
    pul = gauss(np.hypot(x + 0.026, y - 0.032), 0.024)
    g += dor * dir2(0.75 + 0.7 * n3) * (0.045 * trozos + 0.085 * pul * (0.4 + 0.7 * trozos2))
    g += dor * dir2(-0.9 + 0.6 * n1) * 0.030 * trozos2
    # entre los nudillos la tela se frunce hacia la muñeca
    vn = np.minimum.reduce([np.abs(x - v * (0.70 + 3.2 * y)) for v in (-0.0199, 0.0005, 0.0197)])
    g += dor * gauss(vn, 0.0035) * sst(0.050, 0.075, y) * d[:, 0] ** 2 * 0.10
    r = np.sqrt((x + 0.036) ** 2 + (y - 0.045) ** 2 + (z + 0.004) ** 2)
    g += (1 - tip) * gauss(r, 0.019) * (0.030 + 0.075 * dir2(0.9)) * (0.4 + 0.7 * trozos)
    pal = kd * sst(-0.2, -0.6, fs)
    g += pal * (dir2(0.35 + 0.6 * n3) * 0.075 * (0.3 + trozos) + 0.02 * trozos2)
    return np.clip(g, 0, 0.35)


def arrugas_guante(P, N, at, Q, steps=450, bend=0.16, lim=(-0.00018, 0.0015), amp=0.00025, kE=0.35):
    E, Dg = edges_of(Q)
    n = len(P)
    A = np.concatenate([E, Dg])
    I, J = A[:, 0], A[:, 1]
    L0 = np.linalg.norm(P[J] - P[I], axis=1).astype(f4)
    g = growth(P, N, at, A).astype(f4)
    acc, ace = Acc(I, J, n), Acc(E[:, 0], E[:, 1], n)
    val = np.bincount(np.concatenate([I, J]), minlength=n)[:, None].astype(f4).clip(1)
    vale = np.bincount(E.ravel(), minlength=n)[:, None].astype(f4).clip(1)
    gv = np.bincount(np.concatenate([I, J]), np.concatenate([g, g]), n) / val[:, 0]
    act = sst(0.004, 0.03, gv)[:, None].astype(f4)
    D = N * (amp * (noise(P, 210, 311) * 0.6 + noise(P, 330, 312) * 0.6))[:, None] * act
    V = np.zeros_like(D)
    t0 = time.time()
    for it in range(steps):
        k = min(1, it / (0.75 * steps))
        k = k * k * (3 - 2 * k)
        L = L0 * (1 + g * k)
        D0 = D
        D = D + V * 0.92
        for _ in range(2):
            X = P + D
            d = X[J] - X[I]
            l = np.sqrt(np.einsum('ij,ij->i', d, d)) + 1e-9
            c = d * (0.5 * (l - L) / l)[:, None]
            D = D + acc(c, -c) * (2.2 * kE * 4 / val) * 0.5
            s = ace(D[E[:, 1]], D[E[:, 0]]) / vale - D
            s2 = ace(s[E[:, 1]], s[E[:, 0]]) / vale - s
            D = D - s2 * bend
        h = np.einsum('ij,ij->i', D, N)
        hc = np.clip(h, lim[0], None)
        hc = np.where(hc > lim[1] * 0.6, lim[1] * 0.6 + (hc - lim[1] * 0.6) * 0.8, hc)
        T = D - N * h[:, None]
        D = (N * hc[:, None] + T * 0.985) * (0.35 + 0.65 * np.minimum(1, act * 3))
        V = D - D0
        if it % 100 == 0:
            log('guante', it, round(time.time() - t0, 1), 'h mm', np.round(np.percentile(h * 1e3, [1, 50, 99]), 3))
    return D


ATR = ('ft', 'fs', 'fc', 'jd', 'tp', 'cuff')


def simular_guante():
    G = np.load(hp('geo.npz'))
    np.save(hp('guante.npy'),
        arrugas_guante(G['Glove.co'], G['Glove.n'], {a: G['Glove.@' + a] for a in ATR}, G['Glove.lv'].reshape(-1, 4)))


def prep():
    """mallas finas con su mapa de importancia, listas para diezmar en Blender"""
    g = np.load(hp('geo.npz'))
    D = np.load(hp('guante.npy'))
    K = 'Glove'
    P = g[K + '.co']
    # el dorso junto a la muñeca, más tenso que el resto
    calma = gauss(P[:, 0] - 0.012, 0.022) * gauss(P[:, 1] - 0.024, 0.020) * (g[K + '.@fs'] > 0)
    co = P + D * (1 - 0.45 * calma)[:, None]
    Fq = g['Glove.lv'].reshape(-1, 4)
    E = np.concatenate([Fq[:, [0, 1]], Fq[:, [1, 2]], Fq[:, [2, 3]], Fq[:, [3, 0]]])
    val = np.bincount(E.ravel(), minlength=len(P)).clip(1)[:, None]

    def lap(X):
        return np.stack([np.bincount(E.ravel(), X[E[:, ::-1].ravel(), k], len(X)) for k in range(3)], 1) / val

    def pliegues(X):
        n = np.cross(X[Fq[:, 2]] - X[Fq[:, 0]], X[Fq[:, 3]] - X[Fq[:, 1]])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-20
        v = np.zeros_like(X)
        for k in range(4):
            for q in range(3):
                v[:, q] += np.bincount(Fq[:, k], n[:, q], len(X))
        v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-20
        return np.einsum('ij,ikj->ik', n, v[Fq]).min(1)
    # horquillas de los dedos: la jaula hace ahí un pliegue vivo; se suaviza para que el diezmado no lo cruce
    co = co.astype(float)
    foc = co[Fq[pliegues(co) < .45]].reshape(-1, 3)
    dm = np.concatenate([np.sqrt(((co[a:a + 4000, None] - foc[None]) ** 2).sum(-1)).min(1) for a in range(0, len(co),
            4000)])
    ww = AP.sst(.0065, .0015, dm)[:, None]
    for _ in range(60):
        co += ww * .6 * (lap(co) - co)
    log('pliegues finos tras suavizar', int((pliegues(co) < .3).sum()), 'vértices tocados', int((ww > .01).sum()))
    web = np.exp(-(dm / .006) ** 2)
    jd = g[K + '.@jd']
    y = P[:, 1]
    imp = 0.75 - 0.6 * AP.sst(-0.052, -0.064, y) + 0.25 * AP.gauss(jd, 0.007) + 0.6 * web
    np.savez(hp('hi_glove.npz'), co=co, F=Fq, uv=g[K + '.UVMap'], w=g[K + '.w'], imp=np.clip(imp, 0, 1) * 0.9, fac=5e-5)
    X = np.load(hp('manga.npy'))
    ns, nt = X.shape[:2]
    idx = np.arange(ns * nt).reshape(ns, nt)
    a, c = idx[:-1], idx[1:]
    F = np.stack([a, np.roll(a, -1, 1), np.roll(c, -1, 1), c], -1).reshape(-1, 4)
    uv = np.zeros((ns - 1, nt, 4, 2))
    f = np.arange(nt) / nt
    v = np.linspace(0, 1, ns)
    uv[..., 0, 0] = uv[..., 3, 0] = f
    uv[..., 1, 0] = uv[..., 2, 0] = f + 1 / nt
    uv[..., 0, 1] = uv[..., 1, 1] = v[:-1, None]
    uv[..., 2, 1] = uv[..., 3, 1] = v[1:, None]
    w = np.zeros((ns * nt, 1))
    w[:] = 1
    imp = (1 - 0.7 * AP.sst(0.70, 0.95, v))[:, None] * np.ones((1, nt))
    th = -62 + 360 * f
    imp = imp * (0.55 + 0.45 * (0.5 + 0.5 * np.cos(np.radians(th - 130))))[None]
    np.savez(hp('hi_sleeve.npz'), co=X.reshape(-1, 3), F=F, uv=uv.reshape(-1, 2), w=w, imp=imp.ravel() * 0.9, fac=5e-5)


# ------------------------------------------------------------------------------------------------ malla de reposo y texturas
TAB_TH = math.radians(178.0)


def circ(s):
    a = radii(np.atleast_1d(s))
    return (2 * np.pi * np.sqrt((a[0] ** 2 + a[1] ** 2) / 2)).reshape(np.shape(s))
UVM = (1.65907401, 0.253239986, -0.0549698003)
BAND_T = 0.0009


def band_point(th, s, h):
    rx, rz, cx, cz = radii(s)
    nx, nz = np.cos(th) / rx, np.sin(th) / rz
    k = 1 / np.sqrt(nx * nx + nz * nz)
    base = BAND_T + 0.0006 * sst(0.0600, 0.0575, s)
    return np.stack([cx + rx * np.cos(th) + nx * k * (h + base), -s, cz + rz * np.sin(th) + nz * k * (h + base)], -1)


def cloth_uv(cu, cv):
    return np.stack([UVM[0] * cu + UVM[1], UVM[0] * cv + UVM[2]], -1)


def smooth_ids(co, lv, tri, ang):
    """grupos de suavizado: esquinas del mismo vértice cuyas caras forman menos de ang grados"""
    T = lv[tri]
    n = np.cross(co[T[:, 1]] - co[T[:, 0]], co[T[:, 2]] - co[T[:, 0]])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-20
    if ang >= 180:
        return lv.copy()
    corner_face = np.zeros(len(lv), int)
    for k in range(3):
        corner_face[tri[:, k]] = np.arange(len(tri))
    # polígonos cuádruples: la esquina repetida en dos triángulos usa uno cualquiera (son coplanarios)
    out = np.zeros(len(lv), np.int64)
    nxt = 0
    o = np.argsort(lv, kind='stable')
    s = np.flatnonzero(np.r_[True, lv[o][1:] != lv[o][:-1]])
    e = np.r_[s[1:], len(o)]
    c = math.cos(math.radians(ang))
    for a, b in zip(s, e):
        cs = o[a:b]
        N = n[corner_face[cs]]
        lab = -np.ones(len(cs), int)
        for i in range(len(cs)):
            if lab[i] >= 0:
                continue
            st = [i]
            lab[i] = nxt
            while st:
                q = st.pop()
                for r in np.flatnonzero((lab < 0) & (N @ N[q] > c)):
                    lab[r] = nxt
                    st.append(r)
            nxt += 1
        out[cs] = lab
    return out


def corner_normals(co, lv, tri, sid):
    """normales por esquina, ponderadas por ángulo dentro de cada grupo de suavizado"""
    P = co[lv[tri]]
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-20)
    A = np.zeros((sid.max() + 1, 3))
    for k in range(3):
        a = P[:, (k + 1) % 3] - P[:, k]
        b = P[:, (k + 2) % 3] - P[:, k]
        w = np.arccos(np.clip(np.einsum('ij,ij->i', a,
                b) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) + 1e-20), -1, 1))
        for x in range(3):
            A[:, x] += np.bincount(sid[tri[:, k]], n[:, x] * w, len(A))
    A /= np.linalg.norm(A, axis=1, keepdims=True) + 1e-20
    return A[sid].astype(f4)


class Piece:
    def __init__(s, co, lv, tri, uv, w, ang=180, mat=None, attr=None):
        s.co, s.lv, s.tri, s.uv, s.w = np.asarray(co, f4), lv, tri, np.asarray(uv, f4), w
        s.sid = smooth_ids(s.co, lv, tri, ang)
        s.mat, s.attr = mat, attr or {}

    def normals(s):
        return corner_normals(s.co.astype(float), s.lv, s.tri, s.sid)


def relax_uv(uv, lv, it=60):
    """endereza los triángulos que el diezmado deja vueltos en UV moviendo sus vértices interiores"""
    uv = uv.copy()
    T = np.arange(len(lv)).reshape(-1, 3)
    nv = lv.max() + 1
    lo, hi = np.full((nv, 2), 9.), np.full((nv, 2), -9.)
    np.minimum.at(lo, lv, uv)
    np.maximum.at(hi, lv, uv)
    e = np.sort(np.concatenate([lv[T[:, [0, 1]]], lv[T[:, [1, 2]]], lv[T[:, [2, 0]]]]), 1)
    u_, ct = np.unique(e, axis=0, return_counts=True)
    fijo = (hi - lo).max(1) > 1e-5
    fijo[u_[ct == 1].ravel()] = True
    area = lambda: (lambda a, b: a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])(uv[T[:, 1]] - uv[T[:, 0]],
        uv[T[:, 2]] - uv[T[:, 0]])
    n0 = int((area() <= 0).sum())
    for _ in range(it):
        bad = area() < 2e-9
        if not bad.any():
            break
        mv = np.zeros(nv, bool)
        mv[lv[T[bad]]] = True
        mv &= ~fijo
        c = np.zeros(nv)
        S = np.zeros((nv, 2))
        for k in range(3):
            for q in (1, 2):
                np.add.at(c, lv[T[:, k]], 1)
                np.add.at(S, lv[T[:, k]], uv[T[:, (k + q) % 3]])
        m = mv[lv]
        uv[m] = .4 * uv[m] + .6 * (S / c[:, None])[lv][m]
    log('guante, triángulos UV vueltos:', n0, '->', int((area() <= 0).sum()))
    return uv


def islands(F, uv):
    """isla de UV de cada cara de la malla fina"""
    k = np.round(uv * 1e5).astype(np.int64)
    key = (F.ravel().astype(np.int64) << 36) + (k[:, 0] << 18) + k[:, 1]
    _, c = np.unique(key, return_inverse=True)
    c = c.reshape(-1, 4)
    lab = np.arange(c.max() + 1)
    while True:
        m = lab[c].min(1)
        new = lab.copy()
        np.minimum.at(new, c.ravel(), np.repeat(m, 4))
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    _, r = np.unique(lab[c[:, 0]], return_inverse=True)
    return r.ravel()


def reproject_uv(co, lv, uv, hco, F, huv):
    """UV de la malla baja leídas en la fina por posición, isla a isla: sin triángulos vueltos ni tirones en las costuras"""
    isl = islands(F, huv)
    Fuv = huv.reshape(-1, 4, 2)
    P = hco[F]
    cen = P.mean(1).astype(f4)
    e1, e2 = P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]
    G11, G12, G22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
    det = np.maximum(G11 * G22 - G12 ** 2, 1e-24)
    d1, d2 = (e1 * G22[:, None] - e2 * G12[:, None]) / det[:, None], (e2 * G11[:, None] - e1 * G12[:, None]) / det[:,
        None]
    u1, u2 = Fuv[:, 2] - Fuv[:, 0], Fuv[:, 3] - Fuv[:, 1]
    J = d1[:, :, None] * u1[:, None] + d2[:, :, None] * u2[:, None]
    uc = Fuv.mean(1)
    c2 = (cen ** 2).sum(1)
    est = []
    for a in range(0, len(co), 250):
        X = co[a:a + 250].astype(f4)
        D = (X ** 2).sum(1)[:, None] + c2[None] - 2 * X @ cen.T
        K = np.argpartition(D, 60, axis=1)[:, :60]
        for i in range(len(X)):
            k = K[i][np.argsort(D[i, K[i]])]
            _, f = np.unique(isl[k], return_index=True)
            k = k[np.sort(f)]
            dv = X[i] - cen[k]
            est.append({int(isl[q]): uc[q] + v @ J[q] for q, v in zip(k, dv)})
    out = uv.copy()
    T = lv.reshape(-1, 3)
    cambio = 0
    dueno = np.full(len(T), -1)                 # isla de cada triángulo
    for t in range(len(T)):
        E = [est[v] for v in T[t]]
        com = set(E[0]) & set(E[1]) & set(E[2])
        if not com:
            continue
        b = min(com, key=lambda q: sum(np.abs(E[c][q] - uv[3 * t + c]).sum() for c in range(3)))
        if sum(np.abs(E[c][b] - uv[3 * t + c]).max() for c in range(3)) > .02:
            continue
        cambio += 1
        dueno[t] = b
        for c in range(3):
            out[3 * t + c] = E[c][b]
    # corrientes de la misma isla y vértice: ya son idénticas por construcción
    # los que quedan (cruzan una costura o su UV se fue al diezmar) pasan a la isla de sus vecinos: sueltos se ven como
    # parches y jirones en el punto del puño
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1).astype(np.int64)
    k = e[:, 0] * len(co) + e[:, 1]
    o = np.argsort(k, kind='stable')
    vec = [[] for _ in T]
    for a, b in zip(o[:-1], o[1:]):
        if k[a] == k[b]:
            vec[a % len(T)].append(b % len(T))
            vec[b % len(T)].append(a % len(T))
    de_isla = [np.flatnonzero(isl == q) for q in range(isl.max() + 1)]

    def uv_en(v, q):
        if q in est[v]:
            return est[v][q], 0.
        f = de_isla[q]
        d = co[v] - cen[f]
        i = (d ** 2).sum(1).argmin()
        est[v][q] = uc[f[i]] + d[i] @ J[f[i]]
        return est[v][q], float(np.linalg.norm(d[i]))
    A3 = np.linalg.norm(np.cross(co[T[:, 1]] - co[T[:, 0]], co[T[:, 2]] - co[T[:, 0]]), axis=1)
    arU = lambda u: (u[1, 0] - u[0, 0]) * (u[2, 1] - u[0, 1]) - (u[1, 1] - u[0, 1]) * (u[2, 0] - u[0, 0])
    U = out.reshape(-1, 3, 2)
    dens = np.median([arU(U[t]) / A3[t] for t in np.flatnonzero(dueno >= 0) if A3[t] > 1e-9])
    cosidos = 0
    for estricto in (1, 1, 1, 1, 0, 0, 0):
        for t in np.flatnonzero(dueno < 0):
            votos = {}
            for q in vec[t]:
                if dueno[q] >= 0:
                    votos[dueno[q]] = votos.get(dueno[q], 0) + 1
            for q in sorted(votos, key=lambda q: -votos[q]):
                r = [uv_en(v, q) for v in T[t]]
                u = np.array([x[0] for x in r])
                a = arU(u) / max(A3[t], 1e-9) / dens
                if max(x[1] for x in r) < (.002 if estricto else .004) and (.25 if estricto else .02) < a < 4:
                    out[3 * t:3 * t + 3] = u
                    dueno[t] = q
                    cosidos += 1
                    break
    log('UV releídas en', cambio, 'de', len(T), 'triángulos;', isl.max() + 1, 'islas; cosidos a la vecina', cosidos,
        'y sueltos', int((dueno < 0).sum()))
    return out


def islas_malla(uv, lv):
    """isla de UV de cada triángulo de la malla baja (unidos por vértice con la misma UV)"""
    k = np.round(uv * 2e4).astype(np.int64)
    _, c = np.unique((lv.astype(np.int64) << 32) + (k[:, 0] << 16) + k[:, 1], return_inverse=True)
    c = c.reshape(-1, 3)
    lab = np.arange(c.max() + 1)
    while True:
        m = lab[c].min(1)
        new = lab.copy()
        for q in range(3):
            np.minimum.at(new, c[:, q], m)
        new = new[new]
        if (new == lab).all():
            return np.unique(lab[c[:, 0]], return_inverse=True)[1].ravel()
        lab = new


def relax_folds(co, lv, it=80, umbral=.35):
    """deshace las caras plegadas sobre sí mismas (horquillas de los dedos) moviendo sus vértices hacia sus vecinos"""
    co = co.astype(float).copy()
    T = lv.reshape(-1, 3)
    n = len(co)
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    I, J = np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]]
    val = np.bincount(I, minlength=n).clip(1)[:, None]

    def malas():
        f = np.cross(co[T[:, 1]] - co[T[:, 0]], co[T[:, 2]] - co[T[:, 0]])
        v = np.zeros_like(co)
        for k in range(3):
            for q in range(3):
                v[:, q] += np.bincount(T[:, k], f[:, q], n)
        f /= np.linalg.norm(f, axis=1, keepdims=True) + 1e-20
        v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-20
        return np.einsum('ij,ikj->ik', f, v[T]).min(1) < umbral
    a = malas()
    n0 = int(a.sum())
    for _ in range(it):
        if not a.any():
            break
        m = np.unique(T[a])
        co[m] = .5 * co[m] + .5 * (np.stack([np.bincount(I, co[J, q], n) for q in range(3)], 1) / val)[m]
        a = malas()
    return co.astype(f4), n0, int(a.sum())


def onehot(n, b):
    w = np.zeros((n, 17), f4)
    w[:, b] = 1
    return w


def build(sim):
    G = np.load(hp('geo.npz'))
    out = {}
    d = np.load(hp('lo_glove.npz'))
    n = len(d['lv'])
    us, ilv = np.unique(d['lv'], return_inverse=True)
    d = dict(co=d['co'][us], w=d['w'][us], uv=d['uv'], lv=ilv.ravel().astype(np.int32))      # fuera vértices sueltos
    gco, n0, n1 = relax_folds(d['co'], d['lv'])
    log('guante, caras plegadas:', n0, '->', n1)
    hi = np.load(hp('hi_glove.npz'))
    out['Glove'] = Piece(gco, d['lv'], np.arange(n).reshape(-1, 3),
        relax_uv(reproject_uv(gco, d['lv'], d['uv'].astype(float), hi['co'], hi['F'], hi['uv'].astype(float)), d['lv']),
        d['w'])
    suel = np.bincount(islas_malla(out['Glove'].uv, d['lv']))
    assert suel.min() >= 4 and len(suel) <= 24, 'islas de UV sueltas en el guante: %s' % suel.tolist()
    D = hi['co'] - G['Glove.co']
    B = hi['co'] - D
    # el protector y las almohadillas acompañan a las arrugas de debajo
    B0, N0 = G['Glove.co'], G['Glove.n']
    q = N0[:, 2] > .05
    B0, N0 = B0[q], N0[q]

    def suelo(p):
        i = np.argpartition(((p[:, None, :2] - B0[None, :, :2]) ** 2).sum(-1), 8, axis=1)[:, :8]
        m = N0[i].mean(1)
        return B0[i].mean(1), m / np.linalg.norm(m, axis=1, keepdims=True)
    GC = G['Guard.co'].copy()
    z = (G['Guard.w'][:, 0] > .5) & (GC[:, 0] < -.031)
    r_ = ((GC[z][:, None] - G['Glove.co'][None]) ** 2).sum(-1)
    i_ = r_.argmin(1)
    hh = np.clip(np.einsum('ij,ij->i', GC[z] - G['Glove.co'][i_], G['Glove.n'][i_]), 0, .0032)
    q1 = GC[z].copy()
    q1[:, 0] = -.031 + (q1[:, 0] + .031) * .42
    p1, n1_ = suelo(q1)
    p1[:, :2] = q1[:, :2]
    GC[z] = p1 + n1_ * np.maximum(hh, 0)[:, None]
    log('protector: borde recogido', int(z.sum()), 'vértices')
    co = GC.copy()
    GW = G['Guard.w'].copy()
    mano = G['Guard.w'][:, 0] > .5
    for a in range(0, len(co), 200):
        r = ((co[a:a + 200, None] - B[None]) ** 2).sum(-1)
        k = np.argpartition(r, 48, axis=1)[:, :48]
        co[a:a + 200] += D[k].mean(1)
        GW[a:a + 200] = hi['w'][k].mean(1)
    tri = AP.triangulate(G['Guard.fs'], G['Guard.ft'])
    out['Guard'] = Piece(co, G['Guard.lv'], tri, G['Guard.UVMap'], np.where(mano[:, None], GW, G['Guard.w']), 75, None,
        dict(gu=G['Guard.@gu'], gv=G['Guard.@gv'], mano=mano.astype(f4)))
    tri = AP.triangulate(G['Strap.fs'], G['Strap.ft'])
    fm = np.repeat(G['Strap.mi'], G['Strap.ft'])
    out['Strap'] = Piece(G['Strap.co'], G['Strap.lv'], tri, G['Strap.UVMap'], G['Strap.w'], 40, fm,
        dict(gu=G['Strap.@gu'], gv=G['Strap.@gv']))
    # pulsera aplanada y ceñida
    c = G['Bracelet.co'].copy()
    lv = G['Bracelet.lv']
    fm = np.repeat(G['Bracelet.mi'], G['Bracelet.ft'])
    cord = np.zeros(len(c), bool)
    cord[lv[fm == 0]] = True
    a = np.arctan2(c[cord, 2] - .0012, c[cord, 0])
    R = np.stack([.0368 * np.cos(a), .0298 * np.sin(a)], 1)
    r = c[cord][:, [0, 2]] - np.array([0, .0012])
    nn = R / np.linalg.norm(R, axis=1, keepdims=True)
    # normal de la elipse
    ne = np.stack([np.cos(a) / .0368, np.sin(a) / .0298], 1)
    ne /= np.linalg.norm(ne, axis=1, keepdims=True)
    o = np.einsum('ij,ij->i', r - R, ne)
    yy = c[cord, 1] + .0330
    E = np.stack([.0347 * np.cos(a), .0277 * np.sin(a)], 1) + ne * (o * .62)[:, None]
    c[cord] = np.stack([E[:, 0], -.0330 + yy * 1.38, E[:, 1] + .0012], 1)
    c[~cord, 2] += .0021
    out['Bracelet'] = Piece(c, lv, AP.triangulate(G['Bracelet.fs'], G['Bracelet.ft']), G['Bracelet.UVMap'],
        G['Bracelet.w'], 80, fm)
    fm = np.repeat(G['Watch.mi'], G['Watch.ft'])
    out['Watch'] = Piece(G['Watch.co'], G['Watch.lv'], AP.triangulate(G['Watch.fs'], G['Watch.ft']), G['Watch.UVMap'],
        G['Watch.w'], 32, fm)
    # ---- manga
    X = sim['X']
    ns, nt = X.shape[:2]
    d = np.load(hp('lo_sleeve.npz'))
    fr, v = d['uv'][:, 0].astype(float), np.clip(d['uv'][:, 1].astype(float), 0, 1)
    lv = d['lv'].copy()
    nv = len(d['co'])
    # triángulos vueltos en UV: se relajan
    T = np.arange(len(lv)).reshape(-1, 3)
    seam = np.zeros(nv, bool)
    ed = np.zeros(nv, bool)
    fr0 = np.where((fr > .999), 1.0, np.where(fr < .001, 0.0, fr))
    np.logical_or.at(seam, lv, (fr0 == 0) | (fr0 == 1))
    np.logical_or.at(ed, lv, (v < 1e-3) | (v > 1 - 1e-3))
    for it in range(30):
        a = (fr0[T[:, 1]] - fr0[T[:, 0]]) * (v[T[:, 2]] - v[T[:, 0]]) - (fr0[T[:, 2]] - fr0[T[:, 0]]) * (v[T[:,
                1]] - v[T[:, 0]])
        bad = a < 1e-7
        if not bad.any():
            break
        mv = np.zeros(nv, bool)
        mv[lv[T[bad]]] = True
        mv &= ~(seam | ed)
        cnt = np.zeros(nv)
        su, sv = np.zeros(nv), np.zeros(nv)
        for k in range(3):
            for q in (1, 2):
                j = T[:, (k + q) % 3]
                np.add.at(cnt, lv[T[:, k]], 1)
                np.add.at(su, lv[T[:, k]], fr0[j])
                np.add.at(sv, lv[T[:, k]], v[j])
        c_ = mv[lv]
        fr0[c_] = .5 * fr0[c_] + .5 * (su / cnt)[lv][c_]
        v[c_] = .5 * v[c_] + .5 * (sv / cnt)[lv][c_]
    log('triángulos UV vueltos:', int(bad.sum()))
    co = np.zeros((nv, 3), f4)
    co[lv] = AP.catmull(X, fr0 * nt, v * (ns - 1))
    s = .096 + .304 * v
    uv = cloth_uv((fr0 - .5) * circ(s), s)
    # tapa del codo
    e = np.concatenate([lv[T[:, [0, 1]]], lv[T[:, [1, 2]]], lv[T[:, [2, 0]]]])
    ec = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    key = np.sort(e, 1) @ np.array([1 << 24, 1])
    u_, ix, ct = np.unique(key, return_index=True, return_counts=True)
    b = ix[ct == 1]
    b = b[(v[ec[b, 0]] > .9)]
    cen = np.array([co[e[b].ravel(), 0].mean(), -.412, co[e[b].ravel(), 2].mean()])
    ci = nv
    co = np.concatenate([co, cen[None]])
    lv2, uv2 = [], []
    for (p, q), (cp, cq) in zip(e[b], ec[b]):
        lv2 += [q, p, ci]
        uv2 += [uv[cq], uv[cp], cloth_uv(((fr0[cp] + fr0[cq]) / 2 - .5) * circ(np.array(.4)), .412)]
    lv = np.concatenate([lv, lv2])
    uv = np.concatenate([uv, uv2])
    # banda del puño + forro
    nb = 56
    rows = [(.0760, -.0031, .0355), (.0640, -.0031, .0475), (.0572, -.0028, .0545), (.0570, None, None),
        (.0583, None, None), (.0610, None, None), (.0680, None, None), (.0770, None, None),
                     (.0860, None, None), (.0925, None, None), (.0950, -.0001, None), (.0960, -.0007, None), (.0961,
                         -.0022, None)]
    base = len(co)
    cc, cvs = [], []
    th = SEAM + 2 * np.pi * np.arange(nb) / nb
    for (s_, h_, cv_) in rows:
        wv = AP.band_wave(th, np.full(nb, s_))
        cc.append(band_point(th, np.full(nb, s_), wv if h_ is None else (wv * (0 if h_ < -.002 else 1) + h_)))
        cvs.append(cv_ if cv_ is not None else min(s_, .0960))
    lvb, uvb = [], []
    for r in range(len(rows) - 1):
        for m in range(nb):
            q = (m + 1) % nb
            quad = [(r, m, m), (r, q, m + 1), (r + 1, q, m + 1), (r + 1, m, m)]
            for t in ((0, 1, 2), (0, 2, 3)):
                for k in t:
                    rr, mm, fm_ = quad[k]
                    lvb.append(base + rr * nb + mm)
                    cv_ = cvs[rr]
                    uvb.append(cloth_uv((fm_ / nb - .5) * float(circ(np.array(max(cv_, .0545)))), cv_))
    co = np.concatenate([co, np.concatenate(cc)])
    lvb = np.array(lvb).reshape(-1, 3)
    uvb = np.array(uvb).reshape(-1, 3, 2)
    P = co[lvb]
    n_ = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    ce = P.mean(1) * np.array([1, 0, 1])
    fuera = np.repeat(np.arange(len(rows) - 1) >= 3, 2 * nb)
    if np.median(np.einsum('ij,ij->i', n_[fuera], ce[fuera])) < 0:
        lvb, uvb = lvb[:, ::-1], uvb[:, ::-1]
    lv = np.concatenate([lv, lvb.ravel()])
    uv = np.concatenate([uv, uvb.reshape(-1, 2)])
    out['Sleeve'] = Piece(co, lv, np.arange(len(lv)).reshape(-1, 3), uv, onehot(len(co), 1), 180)
    for k, p in out.items():
        log('%-9s tris %d' % (k, len(p.tri)))
    log('derecho', sum(len(out[k].tri) for k in out if k != 'Watch'), 'izquierdo',
        sum(len(out[k].tri) for k in out if k != 'Bracelet'))
    return out, G, hi

PZ = dict(  # 6 = almohadillas de los dedos (rígidas con su hueso)
    Glove=0, Guard=1, Strap=2, Sleeve=3, Bracelet=4, Watch=5)


def save_rest(out):
    r = {}
    for side, ks in (('R', ('Glove', 'Guard', 'Strap', 'Sleeve', 'Bracelet')),
        ('L', ('Glove', 'Guard', 'Strap', 'Sleeve', 'Watch'))):
        C, L, U, WW, S, Z = [], [], [], [], [], []
        nc = ns = 0
        for k in ks:
            p = out[k]
            co = p.co.copy()
            T = p.tri
            if side == 'L' and k != 'Watch':
                co[:, 0] *= -1
                T = T[:, ::-1]
            c = T.ravel()
            C.append(co)
            L.append(p.lv[c] + nc)
            U.append(p.uv[c])
            S.append(p.sid[c] + ns)
            WW.append(p.w / p.w.sum(1, keepdims=True))
            Z.append(np.where(p.attr['mano'] > .5, 1, 6).astype(np.int8) if k == 'Guard' else np.full(len(co), PZ[k],
                    np.int8))
            nc += len(co)
            ns += p.sid.max() + 1
        r.update({side + '_co': np.concatenate(C), side + '_lv': np.concatenate(L), side + '_uv': np.concatenate(U),
                side + '_sid': np.concatenate(S), side + '_w': np.concatenate(WW), side + '_pz': np.concatenate(Z)})
    np.savez(hp('rest.npz'), **r)


def compose(res=4096):
    """malla de reposo de los dos brazos y las cuatro texturas"""
    par = json.load(open(hp('manga.json')))
    X = np.load(hp('manga.npy'))
    c = Tela(X.shape[1], X.shape[0] - 1, par)
    sim = dict(X=X, lu=c.lu[:, 0].astype(float), lv=c.lv.mean(1).astype(float))
    out, G, hi = build(sim)
    save_rest(out)
    if res:
        paint(res, sim, X, out, G, hi)


def paint(RES, sim, X, out, G, hi):
    t0 = time.time()
    at = AP.Atlas(RES)
    K = 'Glove'
    # ---- oclusión
    F = hi['F']
    ftri = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
    hin = np.zeros_like(hi['co'])
    n = np.cross(hi['co'][ftri[:, 1]] - hi['co'][ftri[:, 0]], hi['co'][ftri[:, 2]] - hi['co'][ftri[:, 0]])
    for k in range(3):
        for x in range(3):
            hin[:, x] += np.bincount(ftri[:, k], n[:, x], len(hin)).astype(f4)
    hin /= np.linalg.norm(hin, axis=1, keepdims=True) + 1e-20
    S = AP.Sleeve(sim, circ, UVM, SEAM, band_point,
        float((((TAB_TH - SEAM) / (2 * np.pi)) % 1 - .5) * circ(np.array(.077))))
    acc_pts = {k: AP.sample_tris(out[k].co, out[k].lv, out[k].tri) for k in out}
    bandpts = acc_pts['Sleeve'][-acc_pts['Sleeve'][:, 1] < .0965]
    occ = np.concatenate([hi['co'], X.reshape(-1, 3), bandpts, acc_pts['Guard'], acc_pts['Strap']])
    pts = [hi['co'], X.reshape(-1, 3)] + [out[k].co for k in ('Guard', 'Strap', 'Bracelet', 'Watch')]
    nn = [hin, S.N.reshape(-1, 3)]
    for k in ('Guard', 'Strap', 'Bracelet', 'Watch'):
        q = np.zeros((len(out[k].co), 3), f4)
        q[out[k].lv] = out[k].normals()
        nn.append(q)
    ao = AP.visibility_ao(occ, np.concatenate(pts).astype(f4), np.concatenate(nn).astype(f4), ndir=140)
    ao = np.split(ao, np.cumsum([len(p) for p in pts])[:-1])
    log('oclusión', round(time.time() - t0, 1), 's', [round(float(a.mean()), 3) for a in ao])
    aos = dict(zip(('Glove', 'Sleeve', 'Guard', 'Strap', 'Bracelet', 'Watch'), ao))
    base = {t: np.zeros((RES * RES, 3), f4) for t in 'AB'}
    nor = np.zeros((RES * RES, 3), f4)
    nor[:, 2] = 1
    orm = np.zeros((RES * RES, 3), f4)
    orm[:, 0] = 1
    orm[:, 1] = .8
    cover = np.zeros(RES * RES, bool)
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None

    def old(f):
        im = Image.open(os.path.join(TEX, f)).convert('RGB')
        im = im if im.width == RES else im.resize((RES, RES), Image.BOX)
        return np.asarray(im)[::-1].reshape(-1, 3).astype(f4) / 255

    def base_frame(p):
        t, b = AP.tri_frames(p.co, p.uv, p.lv, p.tri)
        return t.astype(f4), b.astype(f4)

    def put(cov, col, n_ts, a, r, m=None):
        for t in 'AB':
            base[t][cov] = col[t]
        nor[cov] = n_ts
        orm[cov, 0] = 0.12 + 0.88 * a
        orm[cov, 1] = r
        orm[cov, 2] = 0 if m is None else m
        cover[cov] = True

    def geom(p, attrs):
        """ráster de la malla del juego: normal baja, base tangente y atributos"""
        cn = p.normals()
        a = {'n': cn, 'P': p.co[p.lv]}
        a.update({k: v[p.lv] if len(v) == len(p.co) else v for k, v in attrs.items()})
        cov, o, t = at.raster(p.uv, p.tri, a)
        T, B = base_frame(p)
        return cov, o, t, T[t], B[t]
    # ---- guante
    p = out['Glove']
    cov_l, lo, tl, T, B = geom(p, {})
    lvh = F.ravel()
    trh = AP.triangulate(np.arange(len(F)) * 4, np.full(len(F), 4))
    attr = {k: G[K + '.@' + k][lvh] for k in ('ft', 'fs', 'fc', 'jd', 'tp', 'cuff')}
    h0 = np.einsum('ij,ij->i', hi['co'] - G[K + '.co'], G[K + '.n'])
    attr.update(P=G[K + '.co'][lvh], X=hi['co'][lvh], n=hin[lvh], ao=ao[0][lvh], h0=h0[lvh])
    # margen ancho: los triángulos cosidos a la isla vecina se salen un poco de lo que cubre la malla fina
    cov_h, H, th_ = at.raster(hi['uv'], trh, attr, grow=12 * RES / 4096)
    log('ráster guante', round(time.time() - t0, 1), len(cov_h))
    mask = np.zeros(RES * RES, bool)
    mask[cov_h] = True
    A = {k: H[k] for k in ('ft', 'fs', 'fc', 'jd', 'tp', 'cuff')}
    seams = AP.glove_seams(G[K + '.co'], lvh[trh], {k: G[K + '.@' + k] for k in ('ft', 'fs', 'tp', 'cuff')})
    d = AP.paint_glove(H['P'], seams, A, AP.Blur(at, cov_h), H['h0'],
        np.asarray(Image.open(os.path.join(ARMS_DIR, 'decals', 'glove_logo.png')))[..., 3] / 255.)
    Px, Py = at.dif(cov_h, H['X'], mask)
    Hx, Hy = at.dif(cov_h, d['h'], mask)
    nh = AP.bump_normal(AP.norm(H['n']), Px, Py, Hx, Hy)
    pos = np.full(RES * RES, -1, np.int64)
    pos[cov_h] = np.arange(len(cov_h))
    q = pos[cov_l]
    ok = q >= 0
    cl, q = cov_l[ok], q[ok]
    col = {t: AP.glove_color(d, AP.PALETAS[t]['guante'])[q] for t in 'AB'}
    ntx = AP.tangent_space(nh[q], lo['n'][ok], T[ok], B[ok])
    fino = np.clip(1 - 900 * np.maximum(d['cv'], 0), .35, 1)
    aog = H['ao'] * fino
    put(cl, {t: col[t] * (.55 + .45 * aog[q])[:, None] for t in 'AB'}, ntx, aog[q], AP.glove_rough(d)[q])
    log('guante', round(time.time() - t0, 1), 's')
    # ---- piezas con relieve sobre su propia malla

    def simple(k, fn, sel=None):
        p = out[k]
        at_ = {a: v for a, v in p.attr.items()}
        at_['ao'] = aos[k]
        if p.mat is not None:
            at_['mat'] = p.mat.astype(f4)
        cov, o, t, T, B = geom(p, at_)
        m = np.zeros(RES * RES, bool)
        m[cov] = True
        s = np.ones(len(cov), bool) if sel is None else sel(o)
        d, colf, r = fn(o)
        Px, Py = at.dif(cov, o['P'], m)
        Hx, Hy = at.dif(cov, d['h'].astype(f4), m)
        nh = AP.bump_normal(AP.norm(o['n']), Px, Py, Hx, Hy)
        nt_ = AP.tangent_space(nh, o['n'], T, B)
        c = {t: (colf(d, AP.PALETAS[t]['guante']) * (.6 + .4 * o['ao'])[:, None]).astype(f4) for t in 'AB'}
        put(cov[s], {t: c[t][s] for t in 'AB'}, nt_[s], o['ao'][s], r(d)[s])
        return cov, o, s
    simple('Guard', lambda o: (AP.paint_guard(o['P'], o, None), AP.guard_color, AP.guard_rough))
    simple('Strap',
        lambda o: (AP.paint_strap(o['P'], o, np.rint(o['mat']).astype(int)), AP.strap_color, AP.strap_rough))
    ob = {t: AP.lin_img(old('bake_base.png' if t == 'A' else 'bake_b_base.png')) for t in 'AB'}
    on, oo = old('bake_normal.png') * 2 - 1, old('bake_orm.png')

    def viejo(cov, s):
        c = cov[~s]
        for t in 'AB':
            base[t][c] = ob[t][c]
        nor[c] = on[c]
        orm[c] = oo[c]
        cover[c] = True
    cov, o, s = simple('Bracelet',
        lambda o: (AP.paint_cord(o['P']), AP.cord_color, lambda d: np.clip(.80 + .06 * d['man'], .5, .95)),
        lambda o: np.rint(o['mat']) == 0)
    viejo(cov, s)
    cov, o, s = simple('Watch', lambda o: (AP.paint_watch_strap(o['P']), AP.watch_color, AP.strap_rough),
        lambda o: np.rint(o['mat']) == 3)
    viejo(cov, s)
    log('accesorios', round(time.time() - t0, 1), 's')
    # ---- manga
    p = out['Sleeve']
    cov, o, tt, T, B = geom(p, {})
    d = AP.paint_sleeve(S, cov, RES, None, ao[1].reshape(X.shape[:2]))
    m = np.zeros(RES * RES, bool)
    m[cov] = True
    mt = m.copy()
    tapa = d['cv'] > .3994
    mt[cov] = d['tela'] & ~tapa
    mb = m.copy()
    mb[cov] = ~d['tela'] & d['fuera']
    ml = m.copy()
    ml[cov] = ~d['fuera'] | tapa
    nh = np.zeros((len(cov), 3), f4)
    Hx, Hy = at.dif(cov, d['h'], m)
    for mk in (mt, mb, ml):
        z = mk[cov]
        Px, Py = at.dif(cov[z], d['P'][z], mk)
        N0 = AP.norm(np.cross(Px, Py))
        nl = AP.norm(o['n'][z])
        N0 *= np.sign(np.einsum('ij,ij->i', N0, nl))[:, None] if mk is not mt else 1
        nh[z] = AP.bump_normal(N0, Px, Py, Hx[z], Hy[z]) if mk is not ml else nl
    if np.median(np.einsum('ij,ij->i', nh, o['n'])) < 0:
        log('normal de la tela al revés')
    fino = np.clip(1 - .35 * d['sea'], 0, 1)
    put(cov, {t: AP.sleeve_color(d, AP.PALETAS[t]['manga']) for t in 'AB'}, AP.tangent_space(nh, o['n'], T, B),
        d['ao'] * fino, AP.sleeve_rough(d))
    log('manga', round(time.time() - t0, 1), 's')
    # ---- márgenes y guardado
    ix = AP.fill(cover.reshape(RES, RES), 32 if RES > 2048 else 12).ravel()
    far = ix < 0
    ix = np.maximum(ix, 0)

    def save(a, f, mean, enc):
        b = a[ix]
        b[far] = mean
        Image.fromarray((np.clip(enc(b), 0, 1) * 255 + .5).astype(np.uint8).reshape(RES, RES,
                3)[::-1]).save(os.path.join(TEX, f), compress_level=3)
    save(base['A'], 'arms_base.png', base['A'][cover].mean(0), AP.srgb)
    save(base['B'], 'arms_b_base.png', base['B'][cover].mean(0), AP.srgb)
    save(nor, 'arms_normal.png', (0, 0, 1), lambda n: n * .5 + .5)
    save(orm, 'arms_orm.png', orm[cover].mean(0), lambda x: x)
    log('total', round(time.time() - t0, 1), 's')


# ------------------------------------------------------------------------------------------------ pose y GLB
BT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def load(p):
    b = open(p, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    return j, b[28 + n:]


def acc(j, B, i):
    a = j['accessors'][i]
    v = j['bufferViews'][a['bufferView']]
    return np.frombuffer(B, BT[a['componentType']], a['count'] * NC[a['type']],
        v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(a['count'], -1)


def dq(M):
    """matriz 4x4 -> cuaternión dual"""
    m = M[:3, :3]
    t = M[:3, 3]
    K = np.array([[m[0,0]-m[1,1]-m[2,2], 0, 0, 0], [m[0,1]+m[1,0], m[1,1]-m[0,0]-m[2,2], 0, 0],
            [m[0,2]+m[2,0], m[1,2]+m[2,1], m[2,2]-m[0,0]-m[1,1], 0],
                  [m[2,1]-m[1,2], m[0,2]-m[2,0], m[1,0]-m[0,1], m[0,0]+m[1,1]+m[2,2]]]) / 3
    w, V = np.linalg.eigh(K, 'L')
    q = V[[3, 0, 1, 2], np.argmax(w)]
    if q[0] < 0:
        q = -q
    a, b, c, d = q
    x, y, z = t
    e = 0.5 * np.array([-x*b - y*c - z*d, x*a + y*d - z*c, -x*d + y*a + z*b, x*c - y*b + z*a])
    return q, e


def skin(co, w, Ms, n=None):
    """piel con cuaterniones duales, como el modificador de Blender con «preserve volume»"""
    Q = np.array([dq(M) for M in Ms])
    q0, qe = Q[:, 0], Q[:, 1]
    piv = np.argmax(w, 1)
    s = np.sign(np.einsum('vb,vb->vb', q0[piv] @ q0.T, np.ones_like(w)))
    s[s == 0] = 1
    ws = w * s
    a, b = ws @ q0, ws @ qe
    l = np.linalg.norm(a, axis=1, keepdims=True)
    a = a / l
    b = b / l
    r, v = a[:, :1], a[:, 1:]
    er, ev = b[:, :1], b[:, 1:]
    rot = lambda p: p + 2 * np.cross(v, np.cross(v, p) + r * p)
    t = 2 * (r * ev - er * v + np.cross(v, ev))
    return rot(co) + t, (rot(n) if n is not None else None)


def pose_mesh(R, k, Ms, mush=10, guarda=True):
    """vértices del brazo ya colocado: piel de cuaterniones duales, alisado con conservación del detalle en las
    articulaciones y el protector de nudillos ceñido a la piel de debajo"""
    co, w, lv, pz = R[k + '_co'].astype(np.float64), R[k + '_w'].astype(np.float64), R[k + '_lv'], R[k + '_pz']
    X, _ = skin(co, w, Ms)
    g = np.flatnonzero(pz == 0)
    ng = len(g)
    T = lv.reshape(-1, 3)
    T = T[pz[T[:, 0]] == 0]
    assert g[-1] == ng - 1
    if mush:
        E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
        I, J = np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]]
        val = np.bincount(I, minlength=ng).clip(1)[:, None]
        lap = lambda A: np.stack([np.bincount(I, A[J, q], ng) for q in range(3)], 1) / val
        mix = 1 - w[:ng].max(1)
        act = np.clip(mix / .12, 0, 1)
        for _ in range(3):
            act = .5 * act + .5 * np.bincount(I, act[J], ng) / val[:, 0]
        def frame(A):
            f = np.cross(A[T[:, 1]] - A[T[:, 0]], A[T[:, 2]] - A[T[:, 0]])
            n = np.zeros_like(A)
            for c in range(3):
                for q in range(3):
                    n[:, q] += np.bincount(T[:, c], f[:, q], ng)
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-20
            t = A[I[u0]][:, :] * 0 + A[J[u0]] - A[I[u0]]
            t -= n * np.einsum('ij,ij->i', t, n)[:, None]
            t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-20
            return np.stack([t, np.cross(n, t), n], 2)
        o = np.argsort(I, kind='stable')
        u0 = o[np.r_[True, np.diff(I[o]) > 0]]
        assert len(u0) == ng
        a, b = co[:ng].copy(), X[:ng].copy()
        for _ in range(mush):
            a += .6 * (lap(a) - a)
            b += .6 * (lap(b) - b)
        d = np.einsum('ikj,ik->ij', frame(a), co[:ng] - a)
        Y = b + np.einsum('ijk,ik->ij', frame(b), d)
        X[:ng] += act[:, None] * (Y - X[:ng])
    if guarda:
        q = np.flatnonzero(pz == 1)
        A, B = co[:ng], X[:ng]
        D = ((co[q][:, None] - A[None]) ** 2).sum(-1)
        K = np.argpartition(D, 14, axis=1)[:, :14]
        Wk = np.exp(-np.take_along_axis(D, K, 1) / .007 ** 2)
        Wk /= Wk.sum(1, keepdims=True)
        ca, cb = np.einsum('ij,ijk->ik', Wk, A[K]), np.einsum('ij,ijk->ik', Wk, B[K])
        H = np.einsum('ij,ijk,ijl->ikl', Wk, A[K] - ca[:, None], B[K] - cb[:, None])
        U, _, Vt = np.linalg.svd(H)
        s = np.sign(np.linalg.det(np.einsum('ijk,ikl->ijl', U, Vt)))
        Vt = Vt * np.stack([np.ones_like(s), np.ones_like(s), s], 1)[:, :, None]
        Rm = np.einsum('iab,icb->iac', Vt.transpose(0, 2, 1), U)
        X[q] = cb + np.einsum('iab,ib->ia', Rm, co[q] - ca)
    return X


def solido(g, no=('Mag', 'Shell', 'Trigger', 'Lens', 'Reticle', 'SightDots')):
    """triángulos (n, 3, 3) de las piezas que toca la mano, en el espacio del arma y ejes de Blender"""
    out = []

    def baja(i, M):
        nd = g.j['nodes'][i]
        L = np.eye(4)
        if 'matrix' in nd:
            L = np.array(nd['matrix'], float).reshape(4, 4).T
        else:
            x, y, z, w = nd.get('rotation', (0, 0, 0, 1))
            r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            L[:3, :3] = r * np.array(nd.get('scale', (1, 1, 1)))
            L[:3, 3] = nd.get('translation', (0, 0, 0))
        M, n = M @ L, nd.get('name', '')
        if n.startswith('Arm') or n in no:
            return
        if 'mesh' in nd:
            for pr in g.j['meshes'][nd['mesh']]['primitives']:
                v = acc(g.j, g.B, pr['attributes']['POSITION']).astype(np.float64) @ M[:3, :3].T + M[:3, 3]
                out.append(np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)[acc(g.j, g.B, pr['indices']).reshape(-1, 3)])
        for c in nd.get('children', []):
            baja(c, M)
    for i in g.j['scenes'][0]['nodes']:
        baja(i, np.eye(4))
    return np.concatenate(out)


def empuja(X, T, ng, W, hondo=.0042, aire=.0004, paso=.0008, vueltas=7, tope=.0060):
    """saca el guante de lo que se mete poco (< hondo) en el arma: si no, un trozo de la empuñadura asoma por la palma.
    Mira los vértices, los centros y los lados de los triángulos (una arista del arma puede asomar entre tres vértices que
    están fuera). X: vértices colocados, T: triángulos del guante, W: triángulos del arma en el mismo espacio"""
    lo, hi_ = X[:ng].min(0) - .006, X[:ng].max(0) + .006
    W = W[((W.max(1) > lo) & (W.min(1) < hi_)).all(1)]
    N = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
    ar = np.linalg.norm(N, axis=1)
    W, N, ar = W[ar > 1e-12], N[ar > 1e-12], ar[ar > 1e-12]
    N /= ar[:, None]
    # nube de puntos con normal sobre el arma, uno cada `paso`, ordenada por celdas
    rng = np.random.default_rng(3)
    k = np.maximum(1, np.ceil(ar * .5 / paso ** 2 * 1.6)).astype(int)
    t = np.repeat(np.arange(len(W)), k)
    a, b = np.sqrt(rng.random(len(t))), rng.random(len(t))
    S = (W[t] * np.stack([1 - a, a * (1 - b), a * b], 1)[:, :, None]).sum(1)
    q = ((S > lo) & (S < hi_)).all(1)
    S, Ns = S[q], N[t][q]
    r = hondo + paso
    cel = np.floor((S - lo) / r).astype(np.int64)
    dim = cel.max(0) + 3
    ident = lambda c: (c[..., 0] * dim[1] + c[..., 1]) * dim[2] + c[..., 2]
    o = np.argsort(ident(cel), kind='stable')
    S, Ns, ks = S[o], Ns[o], ident(cel)[o]

    def hundido(A):
        """cuánto y hacia dónde hay que mover cada punto para dejarlo fuera"""
        d2, cual = np.full(len(A), r * r), np.full(len(A), -1)
        cv = np.floor((A - lo) / r).astype(np.int64)
        for d in np.ndindex(3, 3, 3):
            c = cv + np.array(d) - 1
            ok = np.flatnonzero(((c >= 0) & (c < dim)).all(1))
            i0, i1 = np.searchsorted(ks, ident(c[ok])), np.searchsorted(ks, ident(c[ok]), 'right')
            n = i1 - i0
            v = np.repeat(ok, n)
            if not len(v):
                continue
            j = np.arange(len(v)) - np.repeat(np.cumsum(n) - n, n) + np.repeat(i0, n)
            e = ((A[v] - S[j]) ** 2).sum(1)
            m = np.lexsort((e, v))
            v, j, e = v[m], j[m], e[m]
            p = np.r_[True, v[1:] != v[:-1]]
            v, j, e = v[p], j[p], e[p]
            p = e < d2[v]
            d2[v[p]], cual[v[p]] = e[p], j[p]
        D = np.zeros((len(A), 3))
        m = cual >= 0
        s = np.einsum('ij,ij->i', A[m] - S[cual[m]], Ns[cual[m]])
        D[m] = Ns[cual[m]] * np.where((s < aire) & (s > -hondo), aire - s, 0)[:, None]
        return D
    B = np.array([(1, 1, 1), (3, 3, 0), (0, 3, 3), (3, 0, 3), (4, 1, 1), (1, 4, 1), (1, 1, 4)], float)
    B /= B.sum(1, keepdims=True)
    X0 = X[:ng].copy()
    fijo = np.zeros(ng, bool)
    for _ in range(vueltas):
        D = hundido(X[:ng])
        L = np.linalg.norm(D, axis=1)
        for b in B:
            E = hundido((X[T] * b[None, :, None]).sum(1))
            l = np.linalg.norm(E, axis=1)
            for c in np.flatnonzero(b > .2):
                m = l > 1e-9
                v, e, le = T[m, c], E[m], l[m]
                o = np.argsort(le)
                v, e, le = v[o], e[o], le[o]
                g = le > L[v]
                D[v[g]], L[v[g]] = e[g], le[g]
        L = np.linalg.norm(D, axis=1)
        if L.max() < 5e-5:
            break
        # tope: lo que da vueltas entre dos caras de una pieza delgada se deja como estaba
        N_ = X[:ng] + D - X0
        ok = (L > 0) & (np.linalg.norm(N_, axis=1) < tope)
        X[:ng][ok] = X0[ok] + N_[ok]
        fijo |= ok
    D = X[:ng] - X0
    # el escalón del borde se reparte entre los vecinos
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    I, J = np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]]
    val = np.bincount(I, minlength=ng).clip(1)[:, None]
    G = D.copy()
    for _ in range(6):
        G = np.stack([np.bincount(I, G[J, q], ng) for q in range(3)], 1) / val * .5 + G * .5
        G[fijo] = D[fijo]
    X[:ng] = X0 + G
    return int(fijo.sum()), float(np.linalg.norm(D, axis=1).max() * 1e3)


def arm_mesh(R, k, Ms=None, arma=None, nota=None, malla=None):
    co, lv, uv, sid, w = (R[k + '_' + q] for q in ('co', 'lv', 'uv', 'sid', 'w'))
    co = co.astype(np.float64)
    if Ms is not None:
        co = pose_mesh(R, k, Ms)
        if arma is not None:
            pz = R[k + '_pz']
            T = lv.reshape(-1, 3)
            T, ng = T[pz[T[:, 0]] == 0], int((pz == 0).sum())
            if malla is not None:              # pose de bdb_manos: su malla de distancias da un ajuste sin arrugas
                import bdb_manos
                m = bdb_manos.saca(malla, co, T, ng)
            else:
                m = empuja(co, T, ng, arma)
            if nota is not None:
                nota.append('%d vért del guante fuera del arma (hasta %.1f mm)' % m)
    tri = np.arange(len(lv)).reshape(-1, 3)
    n = corner_normals(co, lv, tri, sid)
    P = np.stack([co[:, 0], co[:, 2], -co[:, 1]], 1)[lv].astype('<f4')
    N = np.stack([n[:, 0], n[:, 2], -n[:, 1]], 1).astype('<f4')
    U = np.round(np.clip(np.stack([uv[:, 0], 1 - uv[:, 1]], 1), 0, 1) * 65535).astype('<u2')
    # soldar esquinas iguales; triángulos degenerados fuera
    key = np.concatenate([lv[:, None].astype(np.int64), sid[:, None].astype(np.int64), U.astype(np.int64)], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    o = np.argsort(first)
    rk = np.empty(len(o), int)
    rk[o] = np.arange(len(o))
    first = first[o]
    idx = rk[inv].reshape(-1, 3)
    idx = idx[(idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])]
    return P[first], N[first], U[first], idx, co, lv[first]


def elbow(co, palm=np.zeros(3)):
    d = np.linalg.norm(co - palm, axis=1)
    return co[d >= .9 * d.max()].mean(0)


class Glb:
    def __init__(s, p):
        s.j, s.B = load(p)
        s.over = {}

    def swap(s, mesh, P, N, U, idx, piel=None):
        """piel: (huesos, pesos) por vértice (n, 4), si la mano tiene gestos (nodo['extras']['piel'])"""
        pr = s.j['meshes'][mesh]['primitives']
        assert len(pr) == 1
        pr = pr[0]
        for i in list(pr['attributes'].values()) + [pr['indices']]:
            s.over[i] = None
        def add(a, ctype, typ, target, norm=False, mm=False):
            i = len(s.j['accessors'])
            d = dict(bufferView=-1, componentType=ctype, count=len(a) if typ != 'SCALAR' else a.size, type=typ)
            if norm:
                d['normalized'] = True
            if mm:
                d['min'], d['max'] = [float(x) for x in a.min(0)], [float(x) for x in a.max(0)]
            s.j['accessors'].append(d)
            s.over[i] = (a.tobytes(), target)
            return i
        big = len(P) > 65535
        pr['attributes'] = dict(POSITION=add(P, 5126, 'VEC3', 34962, mm=True), NORMAL=add(N, 5126, 'VEC3', 34962),
            TEXCOORD_0=add(U, 5123, 'VEC2', 34962, True))
        pr['indices'] = add(idx.astype('<u4' if big else '<u2'), 5125 if big else 5123, 'SCALAR', 34963)
        if piel:
            pr['attributes'].update(JOINTS_0=add(piel[0].astype('u1'), 5121, 'VEC4', 34962), WEIGHTS_0=add(piel[1].astype('u1'), 5121, 'VEC4', 34962, True))

    def save(s, p):
        """reescribe el binario sin las mallas viejas; el resto de los bytes no cambia"""
        j = s.j
        out = io.BytesIO()
        views = []
        vm = {}
        am = {}
        accs = []
        def put(b, base):
            while out.tell() % 4:
                out.write(b'\0')
            v = dict(base)
            v.update(buffer=0, byteOffset=out.tell(), byteLength=len(b))
            out.write(b)
            views.append(v)
            return len(views) - 1
        def view(i):
            if i not in vm:
                v = j['bufferViews'][i]
                o = v.get('byteOffset', 0)
                vm[i] = put(s.B[o:o + v['byteLength']],
                    {k: x for k, x in v.items() if k in ('byteStride', 'target', 'name')})
            return vm[i]
        for i, a in enumerate(j['accessors']):
            if i in s.over and s.over[i] is None:
                continue
            a = dict(a)
            if i in s.over:
                a['bufferView'] = put(s.over[i][0], {'target': s.over[i][1]})
            else:
                a['bufferView'] = view(a['bufferView'])
            am[i] = len(accs)
            accs.append(a)
        for m in j['meshes']:
            for pr in m['primitives']:
                pr['attributes'] = {k: am[v] for k, v in pr['attributes'].items()}
                if 'indices' in pr:
                    pr['indices'] = am[pr['indices']]
        assert not j.get('animations') and not j.get('skins')
        for im in j.get('images', []):
            if '_bytes' in im:
                im['bufferView'] = put(im.pop('_bytes'), {})
            elif 'bufferView' in im:
                im['bufferView'] = view(im['bufferView'])
        j['accessors'], j['bufferViews'] = accs, views
        while out.tell() % 4:
            out.write(b'\0')
        b = out.getvalue()
        j['buffers'] = [{'byteLength': len(b)}]
        js = json.dumps(j, separators=(',', ':'), ensure_ascii=False).encode()
        js += b' ' * (-len(js) % 4)
        tmp = p + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(struct.pack('<4sIIII', b'glTF', 2, 28 + len(js) + len(b), len(js),
                    0x4E4F534A) + js + struct.pack('<II', len(b), 0x004E4942) + b)
        os.replace(tmp, p)
        return os.path.getsize(p)


def poses_guardar(clave, Ms, malla=None):
    """bdb_arms apunta aquí la pose de cada brazo: {hueso: matriz 4x4 de reposo a espacio del arma, ejes de Blender}"""
    import fcntl
    os.makedirs(HI, exist_ok=True)
    cerrojo = open(POSES + '.lock', 'w')            # dos armas a la vez: leer y escribir sin pisarse
    fcntl.flock(cerrojo, fcntl.LOCK_EX)
    d = json.load(open(POSES)) if os.path.exists(POSES) else {}
    if not malla and 'malla' in d.get(clave, {}):   # hornear un arma entera no pisa la mano resuelta con bdb_manos
        log('%s: se conserva la pose de bdb_manos' % clave)
        return
    d[clave] = {n: [[float(x) for x in f] for f in M] for n, M in zip(HUESOS, Ms)}
    if malla:                                  # malla de distancias con la que se resolvió (bdb_manos), en la misma carpeta
        d[clave]['malla'] = malla
    json.dump(d, open(POSES + '.tmp', 'w'))
    os.replace(POSES + '.tmp', POSES)


PADRE = (-1, 0, 0, 2, 3, 0, 5, 6, 0, 8, 9, 0, 11, 12, 0, 14, 15)
# articulaciones de la mano izquierda en reposo (origen de cada hueso de HUESOS en el esqueleto de arms.blend); la derecha, con x al revés
ARTIC_L = ((0, 0, 0), (0, 0, 0), (.0300, .0950, .0010), (.0262, .1388, .0010), (.0239, .1642, -.0008), (.0098, .0995,
           .0018), (.0089, .1485, .0018), (.0084, .1779, -.0003), (-.0108, .0960, .0010), (-.0076, .1419, .0010),
           (-.0056, .1698, -.0010), (-.0285, .0875, -.0008), (-.0222, .1230, -.0008), (-.0185, .1441, -.0023), (.0215,
           .0200, -.0105), (.0479, .0526, -.0237), (.0659, .0768, -.0372))


def piel_gestos(w, p, gestos, T, lado='L'):
    """Gestos de una mano (la de apoyo: coger el cargador, tirar de la maneta…; la derecha: índice fuera del gatillo): la malla del GLB sigue siendo la mano que sujeta
    el arma, y cuatro pesos por vértice (8 bytes) la dejan pasar a otra postura con un esqueleto que monta el juego. Devuelve
    ((huesos, pesos), extras): extras['piel'] = {centro: articulaciones respecto a la palma, gestos: {nombre: {pos: palma en
    el espacio del arma, giro: cuaternión de la mano, q: giro de cada hueso respecto a su padre}}}, en ejes de glTF y con la
    mano que sujeta como postura cero. La piel lineal desde esa postura se aparta 0,3 mm de media de la malla buena."""
    o = np.argsort(-w, 1, kind='stable')[:, :4]
    v = np.take_along_axis(w, o, 1)
    v = v / v.sum(1, keepdims=True) * 255
    e = np.floor(v).astype(int)
    e[:, 0] += 255 - e.sum(1)
    o = np.where(e > 0, o, 0)
    C = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])
    M = [T @ np.array(p[n]) for n in HUESOS]
    cen = [(m @ np.r_[np.multiply(a, (1 if lado == 'L' else -1, 1, 1)), 1])[:3] for m, a in zip(M, ARTIC_L)]
    f = lambda a, d=5: [round(float(x), d) for x in np.ravel(a)]
    quat = lambda m: f(np.roll(dq(np.block([[C @ m @ C.T, np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]]))[0], -1))
    out = {}
    for n, g in gestos.items():
        A = M[0] @ np.linalg.inv(T @ np.array(g['hand']))
        B = [A @ T @ np.array(g[h]) @ np.linalg.inv(m) for h, m in zip(HUESOS, M)]
        for i in range(1, len(B)):             # cadena rígida: el hijo gira alrededor de su articulación
            assert np.linalg.norm((B[i] - B[PADRE[i]]) @ np.r_[cen[i], 1]) < 2e-4
        out[n] = {'pos': f(C @ (np.array(g['hand']) @ PALMA_L)[:3]), 'giro': quat(A[:3, :3].T),
                  'q': [quat(b[:3, :3] if q < 0 else B[q][:3, :3].T @ b[:3, :3]) for b, q in zip(B, PADRE)]}
    return (o, e), {'piel': {'centro': [f(C @ c) for c in cen], 'gestos': out}}


def swap(armas=ARMAS, desde=GLB_DIR, a=GLB_DIR):
    R, poses = np.load(hp('rest.npz')), json.load(open(POSES))
    os.makedirs(a, exist_ok=True)
    for w in armas:
        g = Glb(os.path.join(desde, w + '.glb'))
        nota, arma = [], solido(g)
        for nd in g.j['nodes']:
            if not nd.get('name', '').startswith('Arm_') or 'mesh' not in nd:
                continue
            assert not nd.get('rotation') and not nd.get('scale')
            k, p = nd['name'][4], poses[w + '/' + nd['name']]
            t = nd.get('translation') or (0, 0, 0)
            if k == 'L':
                # el nodo de la mano de apoyo es el centro de su palma: si la pose ha cambiado, se muda con ella
                c = np.array(p['hand']) @ PALMA_L
                c = [float(c[0]), float(c[2]), float(-c[1])]
                if np.linalg.norm(np.subtract(c, t)) > 5e-5:
                    nota.append('palma movida %.1f mm' % (1e3 * np.linalg.norm(np.subtract(c, t))))
                    for x in g.j['nodes']:
                        if x.get('name') in ('Arm_L', 'LeftHand'):
                            x['translation'] = c
                    t = c
            T = np.eye(4)
            # el nodo lleva la palma: se resta en ejes de Blender
            T[:3, 3] = -t[0], t[2], -t[1]
            Ms = [T @ np.array(p[n]) for n in HUESOS]
            old = acc(g.j, g.B, g.j['meshes'][nd['mesh']]['primitives'][0]['attributes']['POSITION'])
            # las variantes (Arm_R_Bolt) están posadas contra piezas movidas: no se comparan con el arma en reposo
            def malla(p):
                f = hp(p.get('malla', '-'))
                if not os.path.exists(f):
                    return None
                z = np.load(f)
                return dict(lo=z['lo'] + T[:3, 3], h=float(z['h']), D=z['mm'].astype(np.float32) / 1e3)
            P, N, U, idx, _, vi = arm_mesh(R, k, Ms, arma + T[:3, 3] if len(nd['name']) == 5 else None, nota, malla(p))
            piel = None
            nd.pop('extras', None)
            gs = {q.rsplit('.', 1)[1]: poses[q] for q in sorted(poses) if q.startswith(w + '/' + nd['name'] + '.')}
            if gs:
                piel, nd['extras'] = piel_gestos(R[k + '_w'][vi], p, gs, T, k)
                nota.append('gestos ' + ' '.join(gs))
            g.swap(nd['mesh'], P, N, U, idx, piel)
            nota.append('%s %d tris, %d vért, codo a %.1f mm del anterior' % (nd['name'], len(idx), len(P),
                    1e3 * np.linalg.norm(elbow(P) - elbow(old))))
        log('%-13s %.2f MB  %s' % (w, g.save(os.path.join(a, w + '.glb')) / 1e6, ' | '.join(nota)))


def pack(a=GLB_DIR, q=(86, 90, 86)):
    """arms.glb (bando A) y arms_b.glb (bando B): un triángulo mínimo con M_arms y sus texturas; misma normal y ORM,
    cambia el color. q = calidad WebP de base, normal y ORM"""
    from PIL import Image
    from hs_equipo_texturas import afina
    Image.MAX_IMAGE_PIXELS = None
    os.makedirs(a, exist_ok=True)

    def webp(f, c):
        b = io.BytesIO()
        im = Image.open(os.path.join(TEX, f))
        # el color, sin el grano que no cabe a la mitad de tamaño: la gráfica sube entonces la mitad
        im = afina(im.convert('RGB'), 4.1, 8.2) if 'base' in f else im
        im.save(b, 'WEBP', quality=c, method=4)
        return b.getvalue()
    nor, orm = webp('arms_normal.png', q[1]), webp('arms_orm.png', q[2])
    P = np.array([(0, 0, 0), (0.01, 0, 0), (0, 0, -0.01)], '<f4')
    trozos = [P.tobytes(), np.array([(0, 1, 0)] * 3, '<f4').tobytes(), np.array([(0, 1), (0.001, 1), (0, 0.999)], '<f4').tobytes(),
              np.array([0, 1, 2], '<u4').tobytes()]
    o = np.cumsum([0] + [len(t) for t in trozos]).tolist()
    tipos = ((5126, 'VEC3', 3), (5126, 'VEC3', 3), (5126, 'VEC2', 3), (5125, 'SCALAR', 3))
    tex = lambda i: {'extensions': {'EXT_texture_webp': {'source': i}}, 'sampler': 0}
    for f, b in (('arms', 'arms_base.png'), ('arms_b', 'arms_b_base.png')):
        base = webp(b, q[0])
        g = Glb.__new__(Glb)
        g.over, g.B = {}, b''.join(trozos)
        g.j = {
            'asset': {'generator': 'arms_hi.py', 'version': '2.0'}, 'scene': 0, 'scenes': [{'name': 'Scene', 'nodes': [1]}],
            'extensionsUsed': ['EXT_texture_webp'], 'extensionsRequired': ['EXT_texture_webp'],
            'nodes': [{'mesh': 0, 'name': 'ArmsMaterial'}, {'children': [0], 'name': 'ArmsShared'}],
            'materials': [{'name': 'M_arms', 'normalTexture': {'index': 0}, 'occlusionTexture': {'index': 1},
                           'pbrMetallicRoughness': {'baseColorTexture': {'index': 2}, 'metallicRoughnessTexture': {'index': 1}}}],
            'meshes': [{'name': 'ArmsMaterial', 'primitives': [{
                'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'material': 0}]}],
            'textures': [tex(0), tex(1), tex(2)], 'samplers': [{'magFilter': 9729, 'minFilter': 9987}],
            'images': [{'mimeType': 'image/webp', 'name': n, '_bytes': d}
                       for n, d in (('arms_normal', nor), ('arms_orm', orm), ('arms_base', base))],
            'accessors': [dict(bufferView=i, componentType=c, type=t, count=n) for i, (c, t, n) in enumerate(tipos)],
            'bufferViews': [{'buffer': 0, 'byteOffset': o[i], 'byteLength': len(t)} for i, t in enumerate(trozos)]}
        g.j['accessors'][0].update(min=P.min(0).tolist(), max=P.max(0).tolist())
        n = g.save(os.path.join(a, f + '.glb'))
        log('%s.glb %.2f MB: base %.2f, normal %.2f, ORM %.2f' % (f, n / 1e6, len(base) / 1e6, len(nor) / 1e6, len(orm) / 1e6))


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda k, d: A[A.index(k) + 1] if k in A else d
    dest = dict(desde=opt('--desde', GLB_DIR), a=opt('--a', GLB_DIR))
    os.makedirs(HI, exist_ok=True)
    if A[0] == 'sim':
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(2) as ex:
            [f.result() for f in (ex.submit(simular_manga), ex.submit(simular_guante))]
    elif A[0] == 'prep':
        prep()
    elif A[0] == 'compose':
        compose(int(opt('--res', 4096)))
    elif A[0] == 'pack':
        pack(dest['a'])
    elif A[0] == 'swap':
        swap(A[1].split(',') if len(A) > 1 and not A[1].startswith('--') else ARMAS, **dest)
