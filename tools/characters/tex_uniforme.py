#!/usr/bin/env python3
# Battle de Barrio - texturas del uniforme y las botas a partir de la tela simulada (blender/hs_prenda.py).
#
#   python3 tools/characters/tex_uniforme.py --dir DIR_TELA --out SALIDA [--media] [--solo A] [--guarda | --color]
#       --guarda deja además DIR/color/ (lo que hace falta para pintar, 0,8 GB); con eso, --color rehace solo los colores en medio minuto
#   python3 tools/characters/tex_uniforme.py --une SALIDA/uniforme_normal.webp cabezas_normal.webp body_normal.webp   (y lo mismo con el orm)
#
# Lee DIR/prenda.npz y DIR/horno.npz. Escribe en SALIDA:
#   uniforme_A.webp / uniforme_B.webp   color 4096 x 3072 (cada bando, su tela y su estampado: BANDOS; encima, desgaste, sudor y polvo)
#   uniforme_normal.webp                4096 x 4096: arriba (v > 0,25) normales de los pliegues + costuras; abajo a la izquierda, la
#                                       diferencia de pendientes hacia la pose flexionada (1/3 de resolución); a la derecha, los tejidos
#   uniforme_orm.webp                   2048 x 2048 con el mismo reparto (r oclusión, g rugosidad, b metal; en los tejidos, b = tono del hilo)
#   uniforme.json                       medidas que necesita el material (telaMaterial.js)
# Las tres se pegan en la mitad izquierda de body_normal / body_orm (une_atlas()).
#
# Convenio de normales: +X = +u, +Y = +v de Blender (hacia arriba en la imagen) → normalMap(texel, vec2(1, -1)) en three.
import ctypes, json, math, os, subprocess, sys, time
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, 'blender'))
from PIL import Image
from hs_equipo_texturas import afina
Image.MAX_IMAGE_PIXELS = None

ARG = sys.argv[1:]


def arg(n, d=None):
    return ARG[ARG.index(n) + 1] if n in ARG else d


DIR = arg('--dir', os.path.join(AQUI, '_cache', 'tela'))
OUT = arg('--out', os.path.join(AQUI, '_cache', 'uniforme'))
MEDIA = 2 if '--media' in ARG else 1
W, H = 4096 // MEDIA, 3072 // MEDIA
PLIEGUE = 1.3                     # los pliegues, algo más marcados que en la simulación (la tela del juego es más lisa a contraluz)
RANGO = 1.6                       # pendiente máxima de la zona «flexionada»
# segundo y tercer juego de arrugas: (x, y) de su recuadro en la franja de abajo; 608 x 456 cada uno (el atlas del uniforme a 1/6,7)
JUEGOS = {'honda': (3488, 0), 'atras': (3488, 512)}
JW, JH = 608, 456
T0 = time.time()


def di(*a):
    print(f'[{time.time() - T0:6.1f}]', *a, flush=True)


# ------------------------------------------------------------------ C
def lib():
    src, so = os.path.join(AQUI, 'tex_uniforme.c'), os.path.join(DIR, 'tex.so')
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        tmp = so + f'.{os.getpid()}.tmp~'
        subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', src, '-o', tmp, '-lm'])
        os.replace(tmp, so)
    return ctypes.CDLL(so)


L = lib() if '--une' not in ARG else None
_p = lambda a: a.ctypes.data_as(ctypes.c_void_p)


def raster(tri, w, h):
    t = np.ascontiguousarray(tri, dtype=np.float64)
    i, a, b = np.empty((h, w), np.int32), np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    L.raster(len(t), _p(t), w, h, _p(i), _p(a), _p(b))
    return i, a, b


def edt(sem):
    h, w = sem.shape
    s = np.ascontiguousarray(sem, dtype=np.uint8)
    d, i = np.empty((h, w), np.float32), np.empty((h, w), np.int32)
    L.edt(w, h, _p(s), _p(d), _p(i))
    return d, i


def ruido(P, f, oct=4, sem=0, gan=0.5):
    P = np.ascontiguousarray(P, dtype=np.float32)
    f = (f, f, f) if np.isscalar(f) else f
    o = np.empty(len(P), np.float32)
    L.ruido(len(P), _p(P), *[ctypes.c_float(x) for x in f], oct, sem, ctypes.c_float(gan), _p(o))
    return o


def polilinea(Q, linea):
    Q = np.ascontiguousarray(Q, dtype=np.float32)
    l = np.ascontiguousarray(linea, dtype=np.float64)
    d, r, s = (np.empty(len(Q), np.float32) for _ in range(3))
    L.polilinea(len(Q), _p(Q), len(l), _p(l), _p(d), _p(r), _p(s))
    return d, r, s


def oclusion(P, N, F, rayos=64, largo=0.06):
    P, N, F = (np.ascontiguousarray(a, dtype=t) for a, t in ((P, np.float32), (N, np.float32), (F, np.int32)))
    o = np.empty(len(P), np.float32)
    L.oclusion(len(P), _p(P), _p(N), len(F), _p(F), rayos, ctypes.c_float(largo), ctypes.c_float(0.006), _p(o))
    return o


def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def gau(x, c, s):
    return np.exp(-((x - c) / s) ** 2)


def lin(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-8), 1 / 2.4) - 0.055)


def guarda(ruta, a, q=92, sinperdida=False, detalle=None):
    im = Image.fromarray(a[::-1])                                    # v hacia arriba -> fila 0 arriba
    if detalle:                                                      # que la gráfica pueda subirla a la mitad sin que se note
        im = afina(im, *detalle)
    tmp = ruta + '.tmp~'
    im.save(tmp, 'WEBP', quality=q, method=4, lossless=sinperdida, exact=True)
    os.replace(tmp, ruta)
    di(os.path.basename(ruta), a.shape, round(os.path.getsize(ruta) / 1e6, 2), 'MB')


# ------------------------------------------------------------------ datos
def normales(P, F):
    q = P[F]
    if F.shape[1] == 4:
        n = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
    else:
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    N = np.stack([sum(np.bincount(F[:, c], n[:, k], len(P)) for c in range(F.shape[1])) for k in range(3)], 1)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-20)


def mats(W_, S):
    return np.tensordot(W_, S[:, :3, :], axes=(1, 0))


class Datos:
    def __init__(self):
        g, h = np.load(os.path.join(DIR, 'prenda.npz')), np.load(os.path.join(DIR, 'horno.npz'))
        self.g, self.h = g, h
        self.nom = [str(x) for x in g['nombres']]
        self.esc, self.dens, self.pos = float(g['esc']), g['dens'], g['pos']
        # malla baja entera: prenda + añadidos + bota izquierda
        nU, nB = len(g['u0_P']), len(g['b0_P']) // 2
        bF = g['b0_F'][:len(g['b0_F']) // 2]
        self.F = np.concatenate([g['u0_F'], bF + nU])
        self.uv = np.concatenate([g['u0_uv'], g['b0_uv'][:len(bF)]])
        self.pz = np.concatenate([g['u0_pz'], g['b0_pz'][:len(bF)]])
        self.quad = np.concatenate([g['u0_quad'], np.full(len(bF), -1)])
        self.esq = np.concatenate([g['u0_esq'], np.zeros((len(bF), 3), int)])
        M = mats(g['u0_W'], h['S_pie'])
        P = np.einsum('nij,nj->ni', M[:, :, :3], g['u0_P']) + M[:, :, 3]
        N = np.einsum('nij,nj->ni', M[:, :, :3], g['u0_N'])
        self.P = np.concatenate([P, g['b0_P'][:nB]])                 # posada de pie
        self.N = np.concatenate([N, g['b0_N'][:nB]])
        # flexionada: posición con el desplazamiento y normal tal como la calcula el juego (la de pie, girada)
        pan = np.isin(g['u0_pz'], [i for i, n in enumerate(self.nom) if n.startswith(('pant', 'pretina', 'cargo', 'trabilla'))])
        vp = np.zeros(nU, bool)
        vp[g['u0_F'][pan].ravel()] = True
        Mf = np.where(vp[:, None, None], mats(g['u0_W'], h['S_sen']), mats(g['u0_W'], h['S_fus']))
        self.Pf = np.concatenate([np.einsum('nij,nj->ni', Mf[:, :, :3], g['u0_P'] + g['u0_D']) + Mf[:, :, 3], g['b0_P'][:nB]])
        self.Nf = np.concatenate([np.einsum('nij,nj->ni', Mf[:, :, :3], g['u0_N']), g['b0_N'][:nB]])
        self.Pr = np.concatenate([g['u0_P'], g['b0_P'][:nB]])
        # tangente de cada esquina, en reposo y llevada a las poses como la lleva el juego
        T, self.w = tangentes(self.Pr, np.concatenate([g['u0_N'], g['b0_N'][:nB]]), self.F, self.uv, self.pz)
        G = lambda m: np.concatenate([m[:, :, :3], np.tile(np.eye(3), (nB, 1, 1))])
        self.T, self.Tf = (np.einsum('ncij,ncj->nci', G(m)[self.F], T) for m in (M, Mf))
        # los otros dos juegos de arrugas: posición, normal y tangente tal como quedan en el juego en esas posturas
        self.mas = {}
        fl = g['u0_flex']
        for q in JUEGOS:
            m = np.where(vp[:, None, None], mats(g['u0_W'], h['Sp_' + q]), mats(g['u0_W'], h['Sc_' + q]))
            k = h['k_' + q]
            K = np.maximum(fl, 0) @ k[:4] + np.maximum(-fl, 0) @ k[4:]
            Pq = np.concatenate([np.einsum('nij,nj->ni', m[:, :, :3], g['u0_P'] + g['u0_D'] * K[:, None]) + m[:, :, 3], g['b0_P'][:nB]])
            Nq = np.concatenate([np.einsum('nij,nj->ni', m[:, :, :3], g['u0_N']), g['b0_N'][:nB]])
            self.mas[q] = dict(X=h['X_' + q], L=h['L_' + q], P=Pq, N=Nq, T=np.einsum('ncij,ncj->nci', G(m)[self.F], T), K=np.append(K, np.zeros(nB)))


def tangentes(P, N, F, uv, pz):
    """Tangente por esquina (nf, 3, 3) y signo (nf, 3), sumando entre los triángulos que comparten vértice, UV y pieza: la misma cuenta que
    BufferGeometry.computeTangents(), que es la que usa el juego (completaTela en telaMaterial.js). Con el marco por triángulo de las derivadas
    se veían las facetas de la malla en cuanto el pliegue era hondo."""
    q = np.round(uv.reshape(-1, 2) * (4096 * 8, 3072 * 8)).astype(np.int64)
    _, inv = np.unique(np.c_[F.reshape(-1), q, np.repeat(pz, 3)], axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    X = P[F]
    e1, e2 = X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]
    a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    d = a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]
    r = np.where(np.abs(d) > 1e-20, 1 / np.where(d == 0, 1, d), 0)[:, None]
    su, sv = (e1 * b[:, 1:] - e2 * a[:, 1:]) * r, (e2 * a[:, :1] - e1 * b[:, :1]) * r
    acc = [np.stack([np.bincount(inv, np.repeat(k[:, j], 3)) for j in range(3)], 1)[inv] for k in (su, sv)]
    n = N[F.reshape(-1)]
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    t = acc[0] - n * (n * acc[0]).sum(1, keepdims=True)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    w = np.where((np.cross(n, acc[0]) * acc[1]).sum(1) < 0, -1.0, 1.0)
    return t.reshape(-1, 3, 3), w.reshape(-1, 3)


def marco_suave(N, T, w, F, K, B):
    """Marco (t, b hacia +v) en cada téxel, interpolado como lo hace la gráfica."""
    u = lambda x: x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)
    n, t = u(N[F]), u(T)
    b = np.cross(n, t) * w[..., None]
    return tuple(u(np.einsum('ni,nij->nj', B, x[K])) for x in (t, b))


def marco(P, N, F, uv):
    """Por triángulo: gradientes de u y v sobre la superficie (sin normalizar)."""
    q = P[F]
    e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    a, b, c = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
    d = np.maximum(a * c - b * b, 1e-24)
    i11, i12, i22 = c / d, -b / d, a / d
    du1, du2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    out = []
    for k in (0, 1):
        x, y = i11 * du1[:, k] + i12 * du2[:, k], i12 * du1[:, k] + i22 * du2[:, k]
        out.append(e1 * x[:, None] + e2 * y[:, None])
    return out


def pendientes(Nd, Ni, gu, gv):
    """Normal densa -> pendientes (x/z, y/z) en el marco del vértice (normal, tangente y bitangente interpoladas)."""
    Ni = Ni / np.linalg.norm(Ni, axis=1, keepdims=True)
    t = gu - Ni * (gu * Ni).sum(1, keepdims=True)
    b = gv - Ni * (gv * Ni).sum(1, keepdims=True)
    m = np.sqrt(np.maximum((t * t).sum(1), (b * b).sum(1)))[:, None]
    t, b = t / m, b / m
    z = np.maximum((Nd * Ni).sum(1), 0.22)
    p, q = (Nd * t).sum(1), (Nd * b).sum(1)
    tt, tb, bb = (t * t).sum(1), (t * b).sum(1), (b * b).sum(1)
    d = np.maximum(tt * bb - tb * tb, 1e-6)
    x, y = (bb * p - tb * q) / d, (tt * q - tb * p) / d
    return np.stack([x / z, y / z], 1).astype(np.float32)


def lee_densa(D, quad, st, X):
    """Interpola X (por vértice denso) en el cuadro bajo `quad` y las coordenadas (s, t)."""
    s, t = np.clip(st[:, 0] * 4, 0, 3.99999), np.clip(st[:, 1] * 4, 0, 3.99999)
    i, j = s.astype(np.int64), t.astype(np.int64)
    a, b = (s - i)[:, None], (t - j)[:, None]
    dq = quad * 16 + ((i >> 1) * 2 + (j >> 1)) * 4 + (i & 1) * 2 + (j & 1)
    f = D.h['FD'][dq] if not hasattr(D, 'FD') else D.FD[dq]
    return X[f[:, 0]] * (1 - a) * (1 - b) + X[f[:, 1]] * a * (1 - b) + X[f[:, 2]] * a * b + X[f[:, 3]] * (1 - a) * b


# ------------------------------------------------------------------ tejidos (teselas): pendientes, cavidad y tono del hilo
def _tesela(lado, borde, metros, f):
    """f(x, y) -> (altura en m, tono) con x, y en metros y periodo `metros`. Devuelve pendientes, cavidad y tono con margen repetido."""
    u = lado - 2 * borde
    s = (np.arange(u) + 0.5) / u * metros
    X, Y = np.meshgrid(s, s)
    h, tono = f(X, Y)
    e = metros / u
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * e), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * e)
    rg = max(np.quantile(h, .98) - np.quantile(h, .02), 1e-9)
    cav = np.clip((h - np.quantile(h, .02)) / rg, 0, 1)
    p = lambda a: np.pad(a, borde, mode='wrap')
    return p(gx), p(gy), p(cav), p(tono)


def hilos(X, Y, paso, n_rip=0, ratio=0.86, sarga=0, sem=1):
    """Tejido de dos hilos: urdimbre (vertical) y trama. n_rip: cada cuántos hilos va el cordoncillo del ripstop."""
    i, j = np.floor(X / paso).astype(int), np.floor(Y / paso).astype(int)
    u, v = X / paso - i - .5, Y / paso - j - .5
    gi = 1.0 + (0.42 * ((i % n_rip) < 2) if n_rip else 0)
    gj = 1.0 + (0.42 * ((j % n_rip) < 2) if n_rip else 0)
    n = int(round(X.max() / paso + 0.5))
    rg = np.random.default_rng(sem)
    ti, tj = rg.normal(0, 1, n + 2)[i % n], rg.normal(0, 1, n + 2)[j % n]
    if sarga:
        over = ((i + j) % 3) != 0                                   # sarga 2/1: diagonal
        fa = np.cos(2 * np.pi * ((i + j) + v + .5) / 3.0)
        a, b = 0.35 + 0.5 * fa, 0.35 - 0.5 * fa
    else:
        fa = np.cos(np.pi * (v + (i + j) % 2))                      # la urdimbre pasa por encima y por debajo
        fb = -np.cos(np.pi * (u + (i + j) % 2))
        a, b = 0.42 * fa, 0.42 * fb
    pu = np.sqrt(np.clip(1 - (u / .5 * ratio) ** 2, 0, 1))
    pv = np.sqrt(np.clip(1 - (v / .5 * ratio) ** 2, 0, 1))
    hu, hv = (a + pu * 0.75) * gi, (b + pv * 0.75) * gj
    # torsión del hilo: rayitas en diagonal
    tw = 0.05 * np.sin(2 * np.pi * (Y / paso * 2.0 + u * 1.3)) * (hu > hv) + 0.05 * np.sin(2 * np.pi * (X / paso * 2.0 + v * 1.3)) * (hv >= hu)
    h = np.maximum(hu, hv) + tw
    tono = np.where(hu > hv, 1.0 + 0.055 * ti, 0.965 + 0.055 * tj)
    return h * paso * 0.5, tono


def ripstop(X, Y):
    """Ripstop: tejido liso con un cordoncillo cada 5,5 mm; entre cordoncillos la tela se abomba un poco y se ve la cuadrícula a medio metro."""
    p = 0.0220 / 72
    h, tono = hilos(X, Y, p, 18, sem=3)
    c = 18 * p
    u, v = (X - p) / c, (Y - p) / c                                  # 0 en el centro del cordoncillo
    d = np.minimum(np.abs(u - np.round(u)), np.abs(v - np.round(v))) * c
    h = h + 0.00005 * np.exp(-(d / 0.00042) ** 2) - 0.00002 * np.exp(-((d - 0.0008) / 0.0005) ** 2) + 0.00004 * sst(0.0008, 0.0026, d)
    n = _periodico(X, Y, 0.0220, 24, 15)
    return h, tono * (1 + 0.02 * np.exp(-(d / 0.00045) ** 2) - 0.03 * np.exp(-((d - 0.0009) / 0.0005) ** 2) + 0.05 * n)


def punto_jersey(X, Y, w, c):
    """Punto liso: columnas de uves."""
    i = np.floor(X / w)
    u = X / w - i - .5
    y = Y / c + 0.62 * np.abs(u) * 2
    j = np.floor(y)
    v = y - j - .5
    lado = np.abs(np.abs(u) - 0.25)
    h = np.sqrt(np.clip(1 - (lado / 0.27) ** 2, 0, 1)) * (0.55 + 0.45 * np.cos(2 * np.pi * v)) + 0.12 * np.cos(4 * np.pi * v)
    return h * w * 0.26, 1.0 + 0.05 * np.sin(j * 12.9898 + i * 78.233) * np.cos(i * 3.7)


def celulas(X, Y, metros, n, sem):
    """Grano de cuero: distancia a los bordes de un Voronoi periódico."""
    rg = np.random.default_rng(sem)
    cx, cy = (np.arange(n) + .5) / n, (np.arange(n) + .5) / n
    G = np.stack(np.meshgrid(cx, cy), -1) + rg.uniform(-.42, .42, (n, n, 2)) / n
    x, y = X / metros, Y / metros
    a, b = np.floor(x * n).astype(int), np.floor(y * n).astype(int)
    d1, d2 = np.full(X.shape, 9.0), np.full(X.shape, 9.0)
    for dj in (-1, 0, 1):
        for di_ in (-1, 0, 1):
            g = G[(b + dj) % n, (a + di_) % n]
            px, py = g[..., 0] + (a + di_ - (a + di_) % n) / n, g[..., 1] + (b + dj - (b + dj) % n) / n
            d = np.hypot(x - px, y - py) * n
            d2 = np.where(d < d1, d1, np.minimum(d2, d))
            d1 = np.minimum(d1, d)
    return d2 - d1


TEJIDOS = {
    # nombre: (id, x, y, lado, margen, metros que ocupa, ganancia de la pendiente)
    'ripstop': (1, 1376, 0, 1024, 32, 0.0220, 0.42),
    'sarga': (2, 2432, 0, 512, 24, 0.0108, 0.45),
    'jersey': (3, 2432, 512, 512, 24, 0.0099, 0.50),
    'cuero': (4, 2976, 0, 512, 24, 0.0260, 0.70),
    'goma': (5, 2976, 512, 512, 24, 0.0300, 0.60),
}
TEJIDO_DE = {}


def tejidos():
    """Imagen (1024, 4096, 2) de pendientes y (1024, 4096, 2) de (cavidad, tono) con todas las teselas en su sitio."""
    pend, ex = np.zeros((1024, 4096, 2), np.float32), np.ones((1024, 4096, 2), np.float32)
    ex[..., 0] = 1
    fs = {
        'ripstop': ripstop,
        'sarga': lambda X, Y: hilos(X, Y, 0.0108 / 24, 0, 0.9, 1, sem=5),
        'jersey': lambda X, Y: punto_jersey(X, Y, 0.0099 / 11, 0.0099 / 14),
        'cuero': lambda X, Y: ((lambda c, c2: ((np.sqrt(np.clip(c, 0, .5) / .5) * 0.7 + np.sqrt(np.clip(c2, 0, .5) / .5) * 0.3) * 1.6e-4, 0.94 + 0.10 * np.clip(c, 0, .6)))
                               (celulas(X, Y, 0.026, 26, 7), celulas(X, Y, 0.026, 58, 8))),
        'goma': lambda X, Y: ((celulas(X, Y, 0.03, 44, 9) * 0.0 + _periodico(X, Y, 0.03, 40, 11)) * 1.2e-4, 1 + 0.06 * _periodico(X, Y, 0.03, 90, 12)),
    }
    for n, (i, x, y, l, b, m, g) in TEJIDOS.items():
        a, c, cav, tono = _tesela(l, b, m, fs[n])
        pend[y:y + l, x:x + l, 0], pend[y:y + l, x:x + l, 1] = a * g, c * g
        ex[y:y + l, x:x + l, 0], ex[y:y + l, x:x + l, 1] = cav, tono
    return pend, ex


def _periodico(X, Y, metros, n, sem):
    """Ruido suave periódico (bicúbico barato) en [-1, 1]."""
    rg = np.random.default_rng(sem)
    G = rg.uniform(-1, 1, (n, n))
    x, y = X / metros * n, Y / metros * n
    a, b = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = x - a, y - b
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    g = lambda j, i: G[(b + j) % n, (a + i) % n]
    return (g(0, 0) * (1 - u) + g(0, 1) * u) * (1 - v) + (g(1, 0) * (1 - u) + g(1, 1) * u) * v


# ------------------------------------------------------------------ detalle cosido, en metros del patrón
class Pieza:
    """Téxeles de una isla: coordenadas del patrón (m), distancia al borde y acumuladores de altura, tinte de hilo y cavidad."""

    def __init__(self, i, nom, Q, d, ds):
        self.i, self.nom, self.Q, self.d, self.s = i, nom, Q, d, ds
        n = len(i)
        self.h, self.hilo, self.cav, self.roce, self.ref = (np.zeros(n, np.float32) for _ in range(5))
        self.r = ruido(np.c_[Q, np.zeros(n)], 55.0, 3, 5)

    def puntada(self, d, s, d0, largo=0.0034, hueco=0.0009, hondo=0.00030, m=1.0):
        """Fila de puntadas a d0 de la línea; s = recorrido."""
        per = largo + hueco
        f = np.abs((s / per) % 1.0 - 0.5) * per
        t = np.exp(-((d - d0) / 0.00042) ** 2) * sst(largo * 0.5 + 0.0003, largo * 0.5 - 0.0004, f) * m
        surco = np.exp(-((d - d0) / 0.0011) ** 2) * m
        self.h += -hondo * surco + 0.00034 * t
        self.hilo = np.maximum(self.hilo, t)
        self.cav += 0.16 * surco

    def frunce(self, d, s, amp=0.0006, lon=0.0085, ancho=0.013):
        """La costura encoge la tela: arruguitas perpendiculares."""
        n = ruido(np.c_[s / lon, d / 0.05, np.zeros(len(d))], 1.0, 2, 77)
        self.h += amp * n * np.exp(-d / ancho)

    def costura(self, m=1.0, ancho=0.0095, dobles=True, alto=0.0007):
        """Borde de la pieza: costura cargada (dos capas, dos filas de puntadas) y tela fruncida."""
        d, s = self.d, self.s
        self.h += m * (alto * sst(ancho + 0.0012, ancho - 0.0006, d) - 0.0013 * np.exp(-(d / 0.0011) ** 2))
        self.cav += m * 0.42 * np.exp(-(d / 0.0013) ** 2) + m * 0.10 * np.exp(-((d - ancho - 0.0008) / 0.0012) ** 2)
        self.roce = np.maximum(self.roce, m * np.exp(-((d - 0.0022) / 0.0014) ** 2))
        self.puntada(d, s, 0.0021, m=m)
        if dobles:
            self.puntada(d, s, ancho - 0.0018, m=m)
        self.frunce(d, s, 0.00055 * m)

    def linea(self, pts, tipo='doble', m=1.0, **k):
        d, s, l = polilinea(self.Q, pts)
        if tipo == 'doble':
            self.puntada(d, s, 0.0, m=m)
            self.puntada(d, s, 0.0062, m=m)
        elif tipo == 'simple':
            self.puntada(d, s, 0.0, m=m)
        elif tipo == 'pliegue':
            m = m * sst(1.0, 0.25, s / max(float(np.linalg.norm(np.diff(np.asarray(pts), axis=0), axis=1).sum()), 1e-6))     # la pinza muere hacia dentro
            self.h += -0.0009 * np.exp(-(d / 0.0012) ** 2) * m + 0.0006 * np.exp(-((d - 0.0035) / 0.003) ** 2) * m
            self.cav += 0.35 * np.exp(-(d / 0.0014) ** 2) * m
        elif tipo == 'borde':                                       # borde de una capa que queda del lado positivo
            x = d * l * k.get('sentido', 1)
            self.h += k.get('alto', 0.0010) * sst(-0.0004, 0.0010, x) * sst(0.060, 0.010, d) * m
            self.cav += 0.42 * np.exp(-((x + 0.0007) / 0.0012) ** 2) * m
            self.roce = np.maximum(self.roce, np.exp(-((x - 0.0014) / 0.0014) ** 2) * m)
            self.puntada(np.where(x > 0, x, 1), s, 0.0030, m=m)
            self.puntada(np.where(x > 0, x, 1), s, 0.0092, m=m)
        if tipo != 'pliegue':
            self.frunce(d, s, 0.00035 * m)
        return d, s, l

    def refuerzo(self, *a, **k):
        """Una capa cosida que además lleva la tela de los refuerzos (rodillera, culera y codera)."""
        x = self.capa(*a, **k)
        self.ref = np.maximum(self.ref, sst(-0.0003, 0.0010, x))
        return x

    def capa(self, pol, alto=0.0009, radio=0.0, puntadas=(0.0026, 0.0088), m=1.0):
        """Refuerzo o bolsillo plano cosido encima: polígono cerrado (m)."""
        P = np.asarray(pol, float)
        if radio:
            P = redondea(P, radio)
        P = np.concatenate([P, P[:1]])
        d, s, _ = polilinea(self.Q, P)
        x, y = self.Q[:, 0], self.Q[:, 1]
        den = np.zeros(len(x), bool)
        for (ax, ay), (bx, by) in zip(P[:-1], P[1:]):
            c = (ay > y) != (by > y)
            if ay != by:
                den ^= c & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
        x = np.where(den, d, -d)
        self.h += alto * sst(-0.0003, 0.0010, x) * m
        self.cav += 0.45 * np.exp(-((x + 0.0007) / 0.0012) ** 2) * m
        self.roce = np.maximum(self.roce, np.exp(-((x - 0.0014) / 0.0015) ** 2) * m)
        for p in puntadas:
            self.puntada(np.where(den, d, 1), s, p, m=m)
        self.frunce(d, s, 0.00045 * m, ancho=0.010)
        return x


def redondea(P, r, n=5):
    out = []
    for i in range(len(P)):
        a, b, c = P[i - 1], P[i], P[(i + 1) % len(P)]
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        p, q = b + u * r, b + v * r
        for t in np.linspace(0, 1, n):
            out.append((1 - t) ** 2 * p + 2 * t * (1 - t) * b + t * t * q)
    return np.array(out)


class Patron:
    """De coordenadas de rejilla (nombre, fila, columna) a metros del patrón de una isla."""
    IDS = {k: i for i, k in enumerate(('cadera', 'pierna_l', 'pierna_r', 'tronco', 'manga_l', 'manga_r', 'cuello'))}

    def __init__(self, D):
        q = np.load(os.path.join(DIR, 'patron.npz'))
        self.UV, self.pz, self.rc = q['UV'], q['pieza'], D.h['rc'].astype(float)
        self.t = {}

    def _tabla(self, isla, rej):
        k = (isla, rej)
        if k not in self.t:
            i = np.flatnonzero((self.pz == isla) & (self.rc[:, 0, 0] == self.IDS[rej]))
            self.t[k] = i, self.rc[i, :, 1].min(1), self.rc[i, :, 1].max(1), self.rc[i, :, 2].min(1), self.rc[i, :, 2].max(1)
        return self.t[k]

    def __call__(self, isla, rej, r, c):
        """Punto del patrón bajo (fila, columna); fuera de la pieza, prolonga el cuadro más cercano."""
        i, r0, r1, c0, c1 = self._tabla(isla, rej)
        C = dict(cadera=64, tronco=56, cuello=56).get(rej, 0)
        mejor = None
        for cc in ((c, c + C, c - C) if C else (c,)):
            d = np.maximum(np.maximum(r0 - r, r - r1), 0) + np.maximum(np.maximum(c0 - cc, cc - c1), 0)
            j = int(d.argmin())
            if mejor is None or d[j] < mejor[0]:
                mejor = d[j], j, cc
        _, j, cc = mejor
        R = self.rc[i[j]]
        a, b = r - r0[j], cc - c0[j]
        w = np.where(R[:, 1] == r0[j], 1 - a, a) * np.where(R[:, 2] == c0[j], 1 - b, b)
        return (self.UV[i[j]] * w[:, None]).sum(0)


def suave_linea(pts, n=8):
    """Curva de Catmull-Rom por los puntos dados."""
    P = np.asarray(pts, float)
    P = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    out = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = P[i - 1:i + 3]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [P[-2]])


def sentido(pts, ref):
    d, r, l = polilinea(np.asarray(ref, float)[None], pts)
    return 1.0 if l[0] >= 0 else -1.0


def presilla(z, p, dir_, largo=0.011, ancho=0.0024):
    """Remate: puntadas apretadas en un rectángulo pequeño."""
    p, u = np.asarray(p), np.asarray(dir_, float) / np.linalg.norm(dir_)
    q = z.Q - p
    a, b = q @ u, q @ np.array([-u[1], u[0]])
    m = sst(largo / 2 + .0003, largo / 2 - .0003, np.abs(a)) * sst(ancho / 2 + .0003, ancho / 2 - .0003, np.abs(b))
    z.h += m * (0.00045 + 0.00018 * np.cos(2 * np.pi * a / 0.0011))
    z.hilo = np.maximum(z.hilo, m * 0.95)
    z.cav += 0.18 * np.exp(-((np.abs(b) - ancho / 2 - .0005) / .0006) ** 2) * (np.abs(a) < largo / 2)


def ceniza(Q, sem):                                                    # pelillo del velcro
    q = np.c_[Q, np.zeros(len(Q))]
    return ruido(q, 700.0, 2, sem) * 0.6 + ruido(q, 330.0, 2, sem + 1) * 0.4


def velcro(z, pol, sem=90):
    x = z.capa(pol, 0.0011, 0.003, puntadas=(0.0022,))
    m = sst(0.0030, 0.0042, x)
    z.h += m * (0.0006 + 0.00040 * ceniza(z.Q, sem))
    z.mat = np.where(x > 0.0001, 6, z.mat)
    z.cav += m * 0.10
    return x


def detalla(z, k, pat, D):
    n, Q = z.nom, z.Q
    if n.startswith('pant'):
        izq = n.endswith('_l')
        pi, z.metal = ('pierna_l' if izq else 'pierna_r'), None
        def L(r, c):
            """Fila negativa: cadera (la 0 es el tiro); columna 0 delante, 16 costura de fuera, 32 detrás."""
            return pat(k, pi, r, c) if r >= 0 else pat(k, 'cadera', 16 + r, c if izq else 64 - c)
        z.costura(1.0)
        bajo = suave_linea([L(46.4, c) for c in (range(0, 17, 2) if '_del_' in n else range(16, 33, 2))])
        z.linea(bajo, 'simple')
        if '_del_' in n:
            # bolsillo de la mano: boca sesgada de la pretina a la costura de fuera; el paño delantero queda encima
            b = suave_linea([L(-12.2, 9.3), L(-10, 10.4), L(-7.5, 12.2), L(-5.6, 14.2), L(-4.9, 16.3)])
            z.linea(b, 'borde', sentido=sentido(b, L(-7, 7)), alto=0.0013)
            presilla(z, L(-11.4, 9.8), L(-11.4, 11) - L(-11.4, 9.8))
            presilla(z, L(-5.2, 15.2), L(-4, 15.2) - L(-5.2, 15.2))
            # bragueta: pespunte en jota
            if izq:
                j = suave_linea([L(-12.2, 2.7), L(-9, 2.6), L(-6, 2.5), L(-3.6, 1.7), L(-2.6, 0.2)])
                z.linea(j, 'doble')
                presilla(z, L(-3.2, 1.3), L(-3.2, 2.3) - L(-2.4, .6))
            # rodillera doble, cosida en todo su contorno, con pinzas a los lados
            r = [L(11.2, 4.2), L(11.2, 13.6), L(17, 14.6), L(25, 13.8), L(27.4, 12), L(27.4, 5), L(25, 3.4), L(17, 3.0)]
            z.refuerzo(r, 0.0010, 0.022)
            for f in (15.2, 18.0, 20.8):
                for c0, c1 in ((14.7, 11.9), (2.9, 5.6)):
                    p = np.array([L(f, c0), L(f + 0.1, (c0 + c1) / 2), L(f + .05, c1)])
                    z.linea(suave_linea(p), 'pliegue', 0.9)
            z.linea(suave_linea([L(19.6, c) for c in (3.3, 6, 9, 12, 14.2)]), 'doble', 0.8)
        else:
            # culera doble y bolsillo trasero con solapa
            z.refuerzo([L(-9.6, 20.2), L(-10.2, 31.9), L(-1.0, 33.0), L(5.5, 32.0), L(7.2, 26), L(4.5, 20.5), L(-3, 18.6)], 0.0009, 0.035, m=0.9)
            z.capa([L(-10.6, 20.0), L(-10.6, 28.2), L(-4.6, 28.0), L(-3.9, 24.0), L(-4.6, 20.2)], 0.0011, 0.006)
            z.capa([L(-11.6, 19.6), L(-11.6, 28.6), L(-9.2, 28.6), L(-8.5, 24.1), L(-9.2, 19.6)], 0.0016, 0.004)
            for c in (20.2, 28.0):
                presilla(z, L(-10.4, c), L(-9.4, c) - L(-10.4, c))
            # tablas de la corva
            for f in (17.0, 19.4, 21.8):
                for c0, c1 in ((16.2, 18.8), (33.4, 30.8)):
                    z.linea(np.array([L(f, c0), L(f, c1)]), 'pliegue', 0.9)
    elif n.startswith('manga'):
        ma = 'manga_' + n[-1]
        L = lambda r, c: pat(k, ma, r, c)
        z.costura(1.0)
        if '_sup_' in n:
            # codera doble acolchada
            r = [L(12.6, 18.6), L(12.6, 27.0), L(19, 27.6), L(26.4, 26.8), L(27.2, 23), L(26.4, 18.8), L(19, 17.8)]
            x = z.refuerzo(r, 0.0013, 0.016)
            q = np.array([L(19, 18.5), L(19, 27)])
            u = (q[1] - q[0]) / np.linalg.norm(q[1] - q[0])
            v = (Q - q[0]) @ np.array([-u[1], u[0]])
            z.h += 0.0005 * sst(0.012, 0.018, x) * np.cos(2 * np.pi * v / 0.021)              # acolchado en franjas
            for t in np.arange(-3, 4) * 0.021 + 0.0105:
                z.puntada(np.abs(v - t), (Q - q[0]) @ u, 0.0, m=sst(0.012, 0.014, x))
            # puño: vista y lengüeta de velcro
            z.linea(suave_linea([L(37.2, c) for c in range(4, 29, 3)]), 'borde', sentido=sentido(np.array([L(37.2, 5), L(37.2, 27)]), L(39, 16)), alto=0.0010)
            velcro(z, [L(37.7, 15.2), L(39.6, 15.2), L(39.6, 22.8), L(37.7, 22.8)])
            z.capa([L(37.55, 11.5), L(39.75, 11.5), L(39.75, 19.2), L(38.65, 20.4), L(37.55, 19.2)], 0.0019, 0.003, puntadas=(0.0024,))
        else:
            z.linea(suave_linea([L(37.2, c) for c in (0, 2, 4)]), 'doble', 0.7)
    elif n in ('camisa_del', 'camisa_tra'):
        L = lambda r, c: pat(k, 'tronco', r, c)
        z.mat[:] = 1
        # costura plana (remallada): banda ancha de hilo en zigzag
        def plana(d, s, m=1.0):
            b = np.exp(-(d / 0.0026) ** 4)
            z.h += m * (0.0005 * b - 0.0004 * np.exp(-((d - 0.0036) / 0.0009) ** 2))
            t = b * (0.5 + 0.5 * np.cos(2 * np.pi * (s / 0.0021 + 0.25 * np.sin(2 * np.pi * d / 0.0045))))
            z.h += 0.00022 * t * m
            z.hilo = np.maximum(z.hilo, 0.85 * t * m)
            z.cav += 0.22 * np.exp(-((d - 0.0034) / 0.0011) ** 2) * m
            z.frunce(d, s, 0.00035 * m)
        plana(z.d, z.s)
        if n == 'camisa_del':
            for c in (8.2, 47.8):
                d, s, _ = polilinea(Q, suave_linea([L(r, c + (0.0 if r > 14 else (14 - r) * 0.28 * (1 if c < 28 else -1))) for r in (5, 8, 11, 14, 18, 22, 28)]))
                plana(d, s)
            cierre(z, L(-0.5, 0), L(9.0, 0), D)
        else:
            d, s, _ = polilinea(Q, suave_linea([L(r, 28 + (r - 14) * 0.0) for r in (0.0, 0.1)]))
            plana(*polilinea(Q, suave_linea([L(5.4, c) for c in (16, 20, 24, 28, 32, 36, 40)]))[:2])
            for c in (20.0, 36.0):
                plana(*polilinea(Q, suave_linea([L(r, c) for r in (5.4, 10, 16, 22, 28)]))[:2])
    elif n == 'cuello':
        z.mat[:] = 1
        z.costura(0.8, 0.007)
        a = pat(k, 'cuello', 2, 0.0), pat(k, 'cuello', 2, 56.0)
        x = np.minimum(np.abs(Q[:, 0] - min(a[0][0], a[1][0])), np.abs(Q[:, 0] - max(a[0][0], a[1][0])))
        z.h += 0.00022 * np.cos(2 * np.pi * Q[:, 0] / 0.0030) * sst(0.012, 0.016, x)            # canalé
        z.cav += 0.10 * (0.5 - 0.5 * np.cos(2 * np.pi * Q[:, 0] / 0.0030)) * sst(0.012, 0.016, x)
        dientes(z, x, Q[:, 1])
    elif n == 'pretina':
        z.costura(1.0)
        a = Q[:, 0]
        z.linea(np.array([[0, -.0285], [.9, -.0285]]), 'simple', 0.8)
    elif n == 'cargo':
        w, l = 0.165, 0.200
        z.costura(1.0)
        z.capa([(0, 0), (w, 0), (w, -l), (0, -l)], 0.0005, 0.010, puntadas=(0.0024, 0.0085))
        for a in (0.34, 0.66):                                         # tabla central
            z.linea(np.array([[a * w, 0.0], [a * w, -l]]), 'pliegue', 1.0)
        z.linea(np.array([[0.0, -l * 0.90], [w, -l * 0.90]]), 'doble', 0.9)
        for a in (0.03, 0.97):
            presilla(z, (a * w, -0.012), (0, 1))
        e = np.hypot(Q[:, 0] - w * 0.5, Q[:, 1] + l * 0.955)            # ojete de desagüe
        ojal(z, e, 0.0032)
    elif n == 'cargo_solapa':
        w, l = 0.175, 0.070
        z.costura(1.0)
        z.capa([(0, 0.004), (w, 0.004), (w, -l), (0, -l)], 0.0004, 0.006, puntadas=(0.0024, 0.0085))
        for a in (0.27, 0.73):                                         # costuras del velcro de dentro
            z.capa([(a * w - .019, -l * .50), (a * w + .019, -l * .50), (a * w + .019, -l * .84), (a * w - .019, -l * .84)], 0.0002, 0.001, puntadas=(0.0012,), m=0.8)
        x = z.capa([(w * .5 - .0085, -l * .72), (w * .5 + .0085, -l * .72), (w * .5 + .0085, -l * 1.4), (w * .5 - .0085, -l * 1.4)], 0.0016, 0.0, puntadas=(0.0016,))
        z.mat = np.where(x > 0, 5, z.mat)
        cinta_(z, x > 0, Q[:, 0])
        for a in (0.02, 0.98):
            presilla(z, (a * w, -0.007), (0, 1))
    elif n == 'brazo':
        w, l = 0.105, 0.128
        z.costura(1.0)
        z.capa([(0, 0), (w, 0), (w, -l), (0, -l)], 0.0005, 0.008, puntadas=(0.0024, 0.0085))
        velcro(z, [(w * .13, -l * .20), (w * .87, -l * .20), (w * .87, -l * .88), (w * .13, -l * .88)])
        z.linea(np.array([[0, -l * .115], [w, -l * .115]]), 'borde', sentido=1, alto=0.0011)
    elif n == 'trabilla':
        z.costura(0.7, 0.0045, dobles=False)
        z.puntada(np.abs(Q[:, 0] - 0.0065), Q[:, 1], 0.003)
        for y in (-0.005, -0.053):
            presilla(z, (0.0065, y), (1, 0), 0.0105)
    else:
        bota(z, n, D)


def cinta_(z, m, x):
    """Cinta de poliamida: canalé fino a lo largo."""
    z.h += m * 0.00016 * np.cos(2 * np.pi * x / 0.0016)
    z.cav += m * 0.10 * (0.5 - 0.5 * np.cos(2 * np.pi * x / 0.0016))


def dientes(z, x, y, visto=None):
    """Media cremallera a cada lado de x = 0: dientes, cinta y pespunte."""
    v = 1.0 if visto is None else visto
    t = sst(0.0030, 0.0022, x) * v
    z.h += t * (0.0010 + 0.0007 * np.cos(2 * np.pi * y / 0.0030)) - 0.0011 * np.exp(-((x - 0.0040) / 0.0010) ** 2) * v
    z.cav += v * (0.45 * np.exp(-((x - 0.0038) / 0.0010) ** 2) + t * 0.30 * (0.5 - 0.5 * np.cos(2 * np.pi * y / 0.0030)))
    m = t > 0.5
    z.mat = np.where(m, 4, z.mat)
    z.h += v * 0.0008 * sst(0.0046, 0.0056, x) * sst(0.0125, 0.0115, x)
    z.puntada(np.where(x > 0.004, x, 1), y, 0.0072, m=v)
    z.puntada(np.where(x > 0.004, x, 1), y, 0.0108, m=v)


def cierre(z, a, b, D):
    """Cremallera de pecho, de a (cuello) a b (tope), con cursor."""
    u = (b - a) / np.linalg.norm(b - a)
    q = z.Q - a
    y, x = q @ u, np.abs(q @ np.array([-u[1], u[0]]))
    l = np.linalg.norm(b - a)
    v = sst(l + 0.001, l - 0.001, y)
    dientes(z, x, y, v)
    # tope y remate en caja
    z.puntada(np.maximum(np.abs(y - l - 0.004), np.maximum(x - 0.011, 0) * 9), x, 0.0, m=1.0)
    c = np.maximum(np.abs(y - 0.034) / 0.0065, x / 0.0044)              # cursor
    m = sst(1.05, 0.9, c)
    z.h += 0.0022 * m
    z.met = np.maximum(z.met, (m > 0.5) * 0.9)
    c = np.maximum(np.abs(y - 0.053) / 0.0135, x / 0.0030)              # tirador de cordón
    m = sst(1.08, 0.9, c)
    z.h += 0.0024 * m
    z.mat = np.where(m > 0.5, 4, z.mat)
    z.cav += 0.3 * np.exp(-((c - 1.15) / 0.12) ** 2)


def ojal(z, e, r):
    """Ojete metálico: agujero, aro y sombra; e = distancia al centro."""
    z.h += 0.0013 * np.exp(-((e - r * 1.05) / (r * 0.42)) ** 2)
    z.h -= 0.0020 * sst(r * 0.75, r * 0.5, e)
    z.cav = np.maximum(z.cav, 0.85 * sst(r * 0.72, r * 0.5, e))
    z.cav += 0.30 * np.exp(-((e - r * 1.75) / (r * 0.22)) ** 2)
    z.met = np.maximum(z.met, ((e > r * 0.62) & (e < r * 1.5)) * 0.9)


def bota(z, n, D):
    P, Q = z.P, z.Q
    x, y, h = P[:, 0], P[:, 1], P[:, 2]
    oj = D.h['ojales']                                                 # (8, 2, 3): fila, lado (0 dentro… 1 fuera)
    def tramo(pts):
        """Distancia y recorrido a una polilínea 3D."""
        d, r, ac = np.full(len(P), 9.0), np.zeros(len(P)), 0.0
        for a, b in zip(pts[:-1], pts[1:]):
            u = b - a
            l = np.linalg.norm(u)
            t = np.clip((P - a) @ u / l ** 2, 0, 1)
            e = np.linalg.norm(P - a - t[:, None] * u, axis=1)
            m = e < d
            d, r = np.where(m, e, d), np.where(m, ac + t * l, r)
            ac += l
        return d, r
    def campo(f, s, tipo='doble', m=1.0, alto=0.0012):
        """Costura donde f = 0 (f en metros); el paño de f > 0 va encima."""
        z.h += alto * sst(-0.0005, 0.0010, f) * m
        z.cav += 0.40 * np.exp(-((f + 0.0008) / 0.0013) ** 2) * m
        z.roce = np.maximum(z.roce, np.exp(-((f - 0.0014) / 0.0016) ** 2) * m)
        z.puntada(np.where(f > 0, f, 1), s, 0.0028, 0.0030, 0.0008, m=m)
        if tipo == 'doble':
            z.puntada(np.where(f > 0, f, 1), s, 0.0060, 0.0030, 0.0008, m=m)
    q3 = P
    if n in ('bota_pala', 'bota_cana', 'bota_talon'):
        z.mat[:] = 2
        z.h += 0.00035 * ruido(q3, 60.0, 3, 401)                       # piel serraje: ondulación
        # las uniones entre piezas se dibujan en 3D (el corte del patrón va a saltos de cuadro; la costura, no)
        campo(-(y + 0.35 * (h - 0.035) + 0.083) * 0.944, x * 0.7 + h, 'doble', alto=0.0013)          # pala sobre caña
        ct = 0.0735 + 0.10 * np.clip(y + 0.02, 0, 1) - h
        campo(np.where(y + 0.35 * (h - 0.035) > -0.083 + 0.003, ct, 1), y + x, 'doble', alto=0.0013)       # contrafuerte
        arriba = oj[-1].mean(0) + (0, 0.004, 0.045)
        abajo = oj[0].mean(0) + (0, -0.018, -0.004)
        d0, s0 = tramo(np.concatenate([[oj[0, 0] + (0, -.012, -.004)], oj[:, 0], [oj[-1, 0] + (0, .003, .045)]]))
        d1, s1 = tramo(np.concatenate([[oj[0, 1] + (0, -.012, -.004)], oj[:, 1], [oj[-1, 1] + (0, .003, .045)]]))
        dc, sc = tramo(np.concatenate([[abajo], oj.mean(1), [arriba]]))
        anc = np.linalg.norm(oj[:, 0] - oj[:, 1], axis=1).mean() / 2
        len_ = (dc < anc) & (np.minimum(d0, d1) > 0.0055)
        f = dc - (anc - 0.0055)                                        # < 0: lengüeta
        fuera = np.minimum(d0, d1)
        if n != 'bota_talon':
            z.mat = np.where(f < 0, 5, z.mat)
            campo(f, sc, 'simple', alto=0.0018)
            z.h += (f < 0) * (0.0012 * np.cos(2 * np.pi * sc / 0.030))                          # lengüeta acolchada
            g = 0.0135 - fuera                                          # vista de los ojetes: refuerzo encima de la caña
            g = np.where(f < 0, 1, g)
            campo(np.where(f < 0, 1, g), sc, 'doble', m=sst(0.004, 0.010, sc))
            for p in oj.reshape(-1, 3):
                ojal(z, np.linalg.norm(P - p, axis=1), 0.0030)
    if n == 'bota_pala':
        u = (x - 0.2045) / 0.045
        f = -(y + 0.182 + 0.016 * u * u + 0.10 * (h - 0.05))            # puntera: paño de delante encima
        campo(f, x + 0.6 * h, 'doble', alto=0.0014)
        m = sst(-0.158, -0.142, y) * sst(-0.100, -0.116, y) * sst(0.050, 0.066, h)
        z.h += m * 0.0016 * ruido(np.c_[x * 9, y * 85, h * 30], 1.0, 3, 402)                    # arrugas de andar
        z.cav += m * 0.25 * np.clip(-ruido(np.c_[x * 9, y * 85, h * 30], 1.0, 3, 402), 0, 1)
        z.tin = np.clip(sst(-0.192, -0.222, y) * 0.9 + 0.35 * m, 0, 1).astype(np.float32)        # puntera raspada
        z.h += 0.0007 * sst(-0.19, -0.225, y) * ruido(q3, 170.0, 3, 403)
    if n == 'bota_cana':
        atr = np.abs(x - 0.2045)
        s = np.arctan2(y + 0.005, x - 0.2045) * 0.045
        f = h - 0.212 - 0.010 * np.clip((y - 0.0) / 0.05, -1, 1)         # caña alta acolchada
        campo(-f * 1.0, s, 'doble')
        z.h += 0.0016 * (f > 0) * np.cos(2 * np.pi * (h - 0.212) / 0.0165)
        b = np.where(y > 0.0, 0.0125 - atr, -1)                          # tira del talón
        campo(b, h, 'doble')
        # paneles de lona a los lados del tobillo
        c = np.minimum(np.minimum(h - 0.118 + 0.25 * np.clip(-y - 0.02, 0, 1), 0.205 - h), np.minimum(y + 0.035 + 0.30 * (h - 0.16), 0.036 - y))
        z.mat = np.where((c > 0) & (atr > 0.018), 5, z.mat)
        campo(np.where(atr > 0.016, -c, 1), h + y, 'doble', alto=0.0013)
        cinta_(z, (c > 0) & (atr > 0.018), h + y * 0.5)
        t = np.hypot((y + 0.004) / 1.15, h - 0.098)                      # redondel del tobillo
        z.h += 0.0018 * sst(0.026, 0.012, t) * (atr > 0.02)
        campo(np.where(atr > 0.02, 0.024 - t, -1), s, 'simple', m=0.8, alto=0.0005)
        z.tin = (0.25 * (np.abs(f) < 0.004)).astype(np.float32)
    if n == 'bota_talon':
        z.tin = np.clip(sst(0.050, 0.036, h) * 0.8 + 0.3 * sst(0.045, 0.060, y), 0, 1).astype(np.float32)
        z.h += 0.0004 * sst(0.055, 0.036, h) * ruido(q3, 170.0, 3, 404)
    if n in ('bota_canto', 'bota_planta'):
        z.mat[:] = 3
        z.h += 0.00025 * ruido(q3, 240.0, 3, 405)
        if n == 'bota_canto':
            s = np.arctan2(y + 0.09, x - 0.2045) * 0.09
            g = 0.5 - 0.5 * np.cos(2 * np.pi * Q[:, 0] / 0.0075)
            b = sst(0.014, 0.0155, h) * sst(0.0275, 0.026, h)
            z.h += b * 0.0010 * sst(0.25, 0.6, g)                       # estriado del canto
            z.cav += b * 0.25 * sst(0.45, 0.1, g)
            z.puntada(np.abs(h - 0.0325), Q[:, 0], 0.0, 0.0042, 0.0012)   # vira cosida
            z.cav += 0.35 * np.exp(-((h - 0.0300) / 0.0012) ** 2)
            z.tin = np.clip(ruido(q3, 60.0, 3, 406) * 0.8, 0, 1).astype(np.float32)
    if n == 'bota_cordon':
        z.mat[:] = 4
        a, b = Q[:, 0] / 0.0017, Q[:, 1] / 0.0017
        t = np.cos(np.pi * (a + b)) * np.cos(np.pi * (a - b))
        z.h += 0.00035 * t
        z.cav += 0.25 * (0.5 - 0.5 * t)


# ------------------------------------------------------------------ ropa de cada bando
# Dos telas distintas, no un camuflaje en dos colores: tienen que separarse de un vistazo, de lejos, a la sombra y también con daltonismo. Por eso
# cambian a la vez el tono (azul contra naranja) y la claridad (oscuro contra claro), en toda la superficie:
#   A, Lobos    mono de trabajo de mezclilla azul, casi liso: un solo tono de arriba abajo, con refuerzos marino y pespunte claro
#   B, Cuervos  camisa de lona teja comida por el sol y pantalón arena con brochazos anchos, con refuerzos de lona tabaco
# Cada prenda: tela, refuerzos (rodillera, culera, codera, solapas, pretina) y cómo queda la tela donde el roce se ha llevado el tinte.
BANDOS = {
    'A': dict(camisa=('#485d79', '#344357', '#77889c'), pantalon=('#4c5869', '#39404c', '#78828f'), punto='#3d4c61', dibujo='jaspe', tintas=None,
              lona='#3a4352', velcro='#333c49', cuero='#2f2d2d', goma='#1f1e1e', cordon='#2a2b2d', hilo='#929fb1', metal='#6a6864', polvo=0.45),
    'B': dict(camisa=('#aa663f', '#865232', '#c99975'), pantalon=('#ab926e', '#866e54', '#c2aa8a'), punto='#8c5638', dibujo='brochazo', tintas=('#bda583', '#8e7559'),
              lona='#70553e', velcro='#614b39', cuero='#5a4332', goma='#352d27', cordon='#4f3f31', hilo='#cfbb95', metal='#8a7a5c', polvo=0.80),
}
POLVO, BARRO, SAL = lin('#a08d6e'), lin('#54432f'), lin('#b9b2a2')


def dibujo(Q, sem):
    """Lo que lleva encima cada tela, en metros del patrón: (jaspe, brochazo claro, brochazo oscuro).
    Jaspe: hilos de urdimbre más gordos y peor teñidos, como en la mezclilla (−1..1). Brochazos: pasadas anchas de brocha, tumbadas 20 grados, que
    se abren en cerdas en los extremos; el borde sangra lo que sangra la tinta en el hilo (1-2 mm)."""
    z = np.full(len(Q), sem * 7.31, np.float32)
    P = lambda a, b: np.c_[a, b, z]
    x, y = Q[:, 0], Q[:, 1]
    jaspe = 0.60 * ruido(P(x, y), (820.0, 16.0, 1), 1, 31) + 0.40 * ruido(P(x, y), (420.0, 34.0, 1), 1, 32) + 0.30 * ruido(P(x, y), (30.0, 700.0, 1), 1, 33)
    c, s = math.cos(math.radians(20)), math.sin(math.radians(20))
    w = ruido(P(x, y), 7.0, 2, 11) * 0.020
    a, b = x * c + y * s + w, y * c - x * s + 0.5 * w
    cerda = 0.6 * ruido(P(a, b), (9.0, 620.0, 1), 1, 34) + 0.4 * ruido(P(a, b), (22.0, 1300.0, 1), 1, 35)
    sangra = 0.012 * ruido(P(x, y), (1500.0, 420.0, 1), 1, 36) + 0.012 * ruido(P(x, y), (420.0, 1500.0, 1), 1, 37)
    out = [jaspe]
    for k, (fa, fb, u) in enumerate(((3.6, 12.5, 0.15), (4.4, 16.0, 0.24))):
        f = ruido(P(a + 3.1 * k, b + 1.7 * k), (fa, fb, 1), 2, 41 + k, 0.35)
        out.append(sst(u - 0.012, u + 0.012, f + 0.075 * cerda + sangra))
    return np.stack(out, 1).astype(np.float32)


def main():
    os.makedirs(OUT, exist_ok=True)
    D = Datos()
    h, g = D.h, D.g
    D.FD = h['FD']
    nom = D.nom
    ix = {n: i for i, n in enumerate(nom)}
    ESC = np.array([W, H], float)
    tri, b0, b1 = raster(D.uv * ESC, W, H)
    I = np.flatnonzero(tri >= 0)
    K = tri.ravel()[I]
    B = np.stack([b0.ravel()[I], b1.ravel()[I]], 1)
    B = np.c_[B, 1 - B.sum(1)].astype(np.float32)
    n = len(I)
    di('téxeles con prenda', n, round(n / (W * H), 3))
    isla = D.pz[K]
    X, Y = I % W + .5, I // W + .5
    mpp = MEDIA / (D.esc * D.dens)                                    # metros por téxel de cada isla
    pos = D.pos[isla]
    Q = np.stack([(X * MEDIA - pos[:, 0]) / (D.esc * D.dens[isla]), (Y * MEDIA - pos[:, 1]) / (D.esc * D.dens[isla])], 1).astype(np.float32)
    P = np.einsum('ni,nij->nj', B, D.P[D.F[K]]).astype(np.float32)     # de pie
    Ni = np.einsum('ni,nij->nj', B, D.N[D.F[K]])
    # ---- pendientes de los pliegues simulados
    gar = D.quad[K] >= 0
    ESQ = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
    st = np.einsum('ni,nij->nj', B[gar], ESQ[D.esq[K[gar]]])
    Nd4 = normales(h['X_pie'].astype(np.float64), h['FD'])
    nd = Ni.copy()
    nd[gar] = lee_densa(D, D.quad[K[gar]], st, Nd4)
    nd /= np.linalg.norm(nd, axis=1, keepdims=True)
    doblez = 1 - sst(0.10, 0.60, (nd * Ni).sum(1))[:, None]            # la densa doblada sobre sí misma: ahí manda la malla del juego
    nd = nd * (1 - doblez) + Ni / np.maximum(np.linalg.norm(Ni, axis=1, keepdims=True), 1e-9) * doblez
    nd /= np.maximum(np.linalg.norm(nd, axis=1, keepdims=True), 1e-9)
    pl = pendientes(nd, Ni, *marco_suave(D.N, D.T, D.w, D.F, K, B))
    pl /= np.sqrt(1 + (np.linalg.norm(pl, axis=1, keepdims=True) / 1.7) ** 2)
    di('pendientes de los pliegues p50/p99', np.round(np.quantile(np.abs(pl[gar]), [.5, .99]), 3))
    # ---- oclusión y curvatura de la densa (con bolsillos y botas)
    F4 = np.concatenate([h['FD'][:, [0, 1, 2]], h['FD'][:, [0, 2, 3]]])
    nD = len(h['X_pie'])
    otros = D.quad < 0
    Pb = np.concatenate([g['b0_P'][len(g['b0_P']) // 2:]])
    Fb = g['b0_F'][len(g['b0_F']) // 2:] - len(g['b0_P']) // 2
    Pt = np.concatenate([h['X_pie'], D.P, Pb])
    Nt = np.concatenate([Nd4, D.N, g['b0_N'][len(g['b0_P']) // 2:]])
    Ft = np.concatenate([F4, D.F[otros] + nD, Fb + nD + len(D.P)])
    ao4 = oclusion(Pt, Nt, Ft, 72, 0.055)
    q4 = h['FD']
    E = np.concatenate([q4[:, [0, 1]], q4[:, [1, 2]], q4[:, [2, 3]], q4[:, [3, 0]]])
    gr = np.bincount(E.ravel(), minlength=nD)
    lap = lambda V: np.stack([np.bincount(E[:, 0], V[E[:, 1], k], nD) + np.bincount(E[:, 1], V[E[:, 0], k], nD) for k in range(V.shape[1])], 1) / np.maximum(gr, 1)[:, None]
    cu = -((lap(h['X_pie'].astype(np.float64)) - h['X_pie']) * Nd4).sum(1, keepdims=True) * 1e3        # + en las crestas (mm)
    for _ in range(2):
        cu = 0.5 * cu + 0.5 * lap(cu)
    AO = np.empty(n, np.float32)
    AO[gar] = lee_densa(D, D.quad[K[gar]], st, ao4[:nD, None])[:, 0]
    av = ao4[nD:nD + len(D.P)]
    AO[~gar] = (B[~gar] * av[D.F[K[~gar]]]).sum(1)
    AO = np.maximum(AO, 0.30 + 0.35 * doblez[:, 0])                    # el fondo de un pliegue no es un agujero negro
    CU = np.zeros(n, np.float32)
    CU[gar] = lee_densa(D, D.quad[K[gar]], st, cu)[:, 0]
    di('oclusión p5/p50', np.round(np.quantile(AO, [.05, .5]), 2), 'curvatura p99', round(float(np.quantile(np.abs(CU), .99)), 3))
    # ---- distancia al borde de cada isla (costuras)
    im = np.full((H, W), -1, np.int32)
    im.ravel()[I] = isla
    dist, cerca = edt(im < 0)
    dpx = dist.ravel()[I]
    dm = dpx * mpp[isla]
    # recorrido a lo largo del borde: posición proyectada en la tangente (perpendicular al gradiente de la distancia)
    c = cerca.ravel()[I]
    vx, vy = X - (c % W + .5), Y - (c // W + .5)
    l = np.maximum(np.hypot(vx, vy), 1e-6)
    # el gradiente ruidoso junto al borde se alisa con la dirección a 6 px hacia dentro
    vx, vy = vx / l, vy / l
    gx, gy = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    dd = np.where(im >= 0, dist, 0)
    for _ in range(3):
        dd = 0.25 * (np.roll(dd, 1, 0) + np.roll(dd, -1, 0) + np.roll(dd, 1, 1) + np.roll(dd, -1, 1))
    gx[:, 1:-1], gy[1:-1] = dd[:, 2:] - dd[:, :-2], dd[2:] - dd[:-2]
    vx, vy = gx.ravel()[I], gy.ravel()[I]
    l = np.maximum(np.hypot(vx, vy), 1e-6)
    ds = ((-vy * X + vx * Y) / l * mpp[isla]).astype(np.float32)
    di('bordes')
    # ---- piezas con su detalle cosido
    alt, hilo, cav, roce, metal, tinte, ref = (np.zeros(n, np.float32) for _ in range(7))
    material = np.zeros(n, np.int8)                                   # 0 tela, 1 punto liso, 2 cuero, 3 goma, 4 cordón, 5 lona, 6 velcro
    pat = Patron(D)
    orden = np.argsort(isla, kind='stable')
    lim = np.searchsorted(isla[orden], np.arange(len(nom) + 1))
    for k, nm in enumerate(nom):
        i = orden[lim[k]:lim[k + 1]]
        if not len(i):
            continue
        z = Pieza(i, nm, Q[i], dm[i], ds[i])
        z.P = P[i]
        z.mat = np.zeros(len(i), np.int8)
        z.met = np.zeros(len(i), np.float32)
        z.tin = np.zeros(len(i), np.float32)
        detalla(z, k, pat, D)
        # arruguitas de lavado: 3-8 mm, muy bajas
        if z.mat.max() == 0:
            r = ruido(np.c_[z.Q, np.full(len(i), k)], (130.0, 210.0, 1), 3, 61)
            z.h += 0.00016 * r
        # marcas de uso: dobleces que se quedan en el algodón (crestas finas y cortas, en direcciones cambiantes)
        if nm.startswith(('pant', 'manga', 'cargo', 'brazo', 'camisa', 'pretina')):
            q = z.Q + 0.004 * np.stack([ruido(np.c_[z.Q, np.full(len(i), k + 9.0)], 9.0, 2, 62 + j) for j in (0, 1)], 1)
            f = 0.55 if nm.startswith('camisa') else 1.0
            for j, (fx, fy) in enumerate(((11.0, 40.0), (36.0, 13.0), (15.0, 44.0))):
                a = 0.7 * (j - 1)
                qr = np.c_[q[:, 0] * np.cos(a) - q[:, 1] * np.sin(a), q[:, 0] * np.sin(a) + q[:, 1] * np.cos(a), np.full(len(i), k * 3.1 + j)]
                v = ruido(qr, (fx, fy, 1), 2, 64 + j, 0.35)
                donde = sst(0.02, 0.30, ruido(qr, (6.0, 6.0, 1), 2, 70 + j))
                cresta = np.exp(-np.abs(v) / 0.11)
                z.h += f * 0.00036 * cresta * donde
                z.roce = np.maximum(z.roce, 0.13 * f * np.exp(-np.abs(v) / 0.03) * donde)
        alt[i], hilo[i], cav[i], roce[i], material[i], metal[i], tinte[i], ref[i] = z.h, z.hilo, z.cav, z.roce, z.mat, z.met, z.tin, z.ref
    di('detalle cosido')
    # ---- altura -> pendientes (diferencias dentro de la isla)
    hi = np.zeros((H, W), np.float32)
    hi.ravel()[I] = alt
    J = np.stack(np.divmod(I, W), 1)
    gs = np.zeros((n, 2), np.float32)
    for eje, (dy, dx) in enumerate(((0, 1), (1, 0))):
        y1, x1, y0, x0 = np.minimum(J[:, 0] + dy, H - 1), np.minimum(J[:, 1] + dx, W - 1), np.maximum(J[:, 0] - dy, 0), np.maximum(J[:, 1] - dx, 0)
        a, b = im[y1, x1] == isla, im[y0, x0] == isla
        ha, hb = np.where(a, hi[y1, x1], alt), np.where(b, hi[y0, x0], alt)
        gs[:, eje] = -(ha - hb) / (np.maximum(a.astype(int) + b.astype(int), 1) * mpp[isla])
    pend = np.clip(pl * PLIEGUE + gs, -3.0, 3.0)
    N = np.c_[pend, np.ones(n)]
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    nor = np.full((H, W, 2), 0.5, np.float32)
    nor.reshape(-1, 2)[I] = N[:, :2] * .5 + .5
    # ---- zona flexionada (a 1/3)
    dfl, afl = flexionada(D, ESQ)
    tj, tx = tejidos()
    otros2 = {q: arrugas(D, ESQ, q) for q in JUEGOS}
    # ---- ORM
    ao = np.clip(AO, 0, 1) ** 1.15 * np.clip(1 - cav, 0.25, 1)
    base_r = np.array([0.90, 0.88, 0.60, 0.78, 0.86, 0.84, 0.95], np.float32)[material]
    manchas = suciedad(P, Q, isla, material, ix, AO, CU, roce, D)
    rug = base_r + 0.04 * ruido(np.c_[Q, isla], 35.0, 3, 91)
    rug = np.where(np.isin(material, (2,)), rug - 0.12 * roce - 0.05 * np.clip(CU, 0, 1) + 0.22 * manchas['polvo'], rug - 0.16 * manchas['sudor'] + 0.05 * manchas['polvo'])
    rug = np.where(metal > 0.4, 0.42, rug)
    orm = np.zeros((H, W, 3), np.float32)
    orm[..., 0], orm[..., 1] = 1, 0.9
    orm.reshape(-1, 3)[I] = np.stack([ao, np.clip(rug, 0.2, 1), metal], 1)
    # ---- montaje de la mitad izquierda: arriba el uniforme, abajo la franja
    rell = rellena(im >= 0, cerca_de(im >= 0))
    A = np.full((H + 1024 // MEDIA, W, 3), 0.5, np.float32)
    A[1024 // MEDIA:, :, :2] = rell(nor)
    baja = np.zeros((1024, 4096, 2), np.float32)
    baja[:, :dfl.shape[1]] = dfl / RANGO
    baja += tj
    for q, (x, y) in JUEGOS.items():
        baja[y:y + JH, x:x + JW] = otros2[q][0] / RANGO
    if MEDIA == 2:
        baja = 0.25 * (baja[::2, ::2] + baja[1::2, ::2] + baja[::2, 1::2] + baja[1::2, 1::2])
    A[:1024 // MEDIA, :, :2] = np.clip(baja, -1, 1) * .5 + .5
    xy = A[..., :2] * 2 - 1
    A[..., 2] = np.sqrt(np.clip(1 - (xy ** 2).sum(-1), 0, 1)) * .5 + .5
    guarda(os.path.join(OUT, 'uniforme_normal.webp'), np.round(A * 255).astype(np.uint8), 96)
    m2 = lambda a: 0.25 * (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2])
    O = np.ones(((H + 1024 // MEDIA) // 2, W // 2, 3), np.float32)
    O[512 // MEDIA:] = m2(rell(orm))
    ex = np.ones((1024, 4096, 3), np.float32)
    ex[..., 1] = 0.9
    ex[:, :afl.shape[1], 0] = afl
    ex[:, 1376:, 0], ex[:, 1376:, 2] = tx[:, 1376:, 0], tx[:, 1376:, 1] * 0.5
    for q, (x, y) in JUEGOS.items():
        ex[y:y + JH, x:x + JW, 0] = otros2[q][1]
    ex = m2(ex)
    O[:512 // MEDIA] = ex if MEDIA == 1 else m2(ex)
    guarda(os.path.join(OUT, 'uniforme_orm.webp'), np.round(np.clip(O, 0, 1) * 255).astype(np.uint8), 92)
    # ---- color por bando
    dib = np.zeros((n, 3), np.float32)
    for k, nm in enumerate(nom):
        i = orden[lim[k]:lim[k + 1]]
        if len(i) and not nm.startswith('bota'):
            dib[i] = dibujo(Q[i] + (k * 0.731 % 1.9, k * 1.273 % 2.3), 3)
    en = lambda *q: np.isin(isla, [i for i, x in enumerate(nom) if x.startswith(q)])
    ref = np.where(en('pretina', 'cargo_solapa', 'trabilla'), 1, ref).astype(np.float32)
    met = np.stack([X, Y], 1) * MEDIA / (D.esc * D.dens[isla])[:, None]        # metros desde el origen del atlas, como en el material
    di('dibujo de las telas')
    d = dict(I=I, hueco=im < 0, dib=dib, material=material, hilo=hilo, cav=cav, roce=roce, ref=ref, CU=CU, AO=AO, Q=Q, isla=isla, tinte=tinte, metal=metal,
             met=met.astype(np.float32), pantalon=en('pant', 'pretina', 'cargo', 'trabilla'), **{'M_' + k: v for k, v in manchas.items()})
    if '--guarda' in ARG:
        os.makedirs(os.path.join(DIR, 'color'), exist_ok=True)
        for k, v in d.items():
            np.save(os.path.join(DIR, 'color', k + '.npy'), v)
    pinta(d, rell)
    json.dump(dict(atlas=[4096, 3072], esc=D.esc, dens={a: round(float(b), 3) for a, b in zip(nom, D.dens)}, rango=RANGO,
                   tejidos={k: dict(id=v[0], x=v[1], y=v[2], lado=v[3], margen=v[4], metros=v[5],
                                   media=round(float(tx[v[2] + v[4]:v[2] + v[3] - v[4], v[1] + v[4]:v[1] + v[3] - v[4], 0].mean()), 3)) for k, v in TEJIDOS.items()},   # cavidad media
                   flex=dict(ancho=dfl.shape[1], alto=1024),
                   arrugas=dict(ancho=JW, alto=JH, honda=JUEGOS['honda'], atras=JUEGOS['atras'], angulos=np.round(h['ang_honda'], 4).tolist()), angulos=np.round(g['ang'], 4).tolist(), nombres=nom),
              open(os.path.join(OUT, 'uniforme.json'), 'w'), ensure_ascii=False, indent=1)
    di('FIN')


def pinta(d, rell):
    for eq, C in BANDOS.items():
        if arg('--solo') in (None, eq):
            im3 = np.zeros((H, W, 3), np.float32)
            im3.reshape(-1, 3)[d['I']] = srgb(colorea(C, d))
            guarda(os.path.join(OUT, f'uniforme_{eq}.webp'), np.round(rell(im3) * 255).astype(np.uint8), 93, detalle=(4.1, 8.2))


def repinta():
    """Solo los colores, con lo que dejó --guarda."""
    os.makedirs(OUT, exist_ok=True)
    r = os.path.join(DIR, 'color')
    d = {f[:-4]: np.load(os.path.join(r, f)) for f in os.listdir(r)}
    pinta(d, rellena(~d['hueco'], cerca_de(~d['hueco'])))
    di('FIN')


def cerca_de(m):
    return edt(m)[1]


def rellena(m, idx):
    """Extiende cada isla fuera de su borde (para que los mipmaps y la compresión no mezclen el fondo)."""
    def f(a):
        s = a.shape
        return a.reshape(-1, s[-1])[idx.ravel()].reshape(s) if a.ndim == 3 else a.ravel()[idx.ravel()].reshape(s)
    return f


def flexionada(D, ESQ):
    """Diferencia de pendientes entre la pose flexionada (como la verá el juego) y la de pie, a un tercio de resolución."""
    w, hh = 1366, 1024
    s = np.array([4096 / 3, 1024.0])
    tri, b0, b1 = raster(D.uv * s, w, hh)
    todo = tri >= 0                                                    # bolsillos y botas: sin diferencia
    tri[todo] = np.where(D.quad[tri[todo]] >= 0, tri[todo], -1)
    I = np.flatnonzero(tri >= 0)
    K = tri.ravel()[I]
    B = np.stack([b0.ravel()[I], b1.ravel()[I]], 1)
    B = np.c_[B, 1 - B.sum(1)]
    st = np.einsum('ni,nij->nj', B, ESQ[D.esq[K]])
    P4, F4 = (D.h[k].astype(np.float64) for k in ('X_pie', 'X_flex'))
    out = []
    bajo = np.append(D.g['u0_viejo'], np.zeros(len(D.P) - len(D.g['u0_viejo']), int))
    comp = np.append(D.h['comp'], np.zeros(max(0, int(bajo.max()) + 1 - len(D.h['comp']))))
    lee = lambda A: np.einsum('ni,ni...->n...', B, A[bajo[D.F[K]]])    # un dato por vértice bajo, en cada téxel
    relleno = np.zeros((len(comp) - len(D.h['L_pie']), 3))
    for n_, (X4, T, N) in enumerate(((P4, D.T, D.N), (F4, D.Tf, D.Nf))):
        nd = lee_densa(D, D.quad[K], st, normales(X4, D.FD))
        nd /= np.linalg.norm(nd, axis=1, keepdims=True)
        # donde la tela densa se dobla sobre sí misma o la piel la aplasta, manda la malla del juego (ya pulida): si no, la pendiente se satura
        nl = lee(np.concatenate([normales(D.h[('L_pie', 'L_flex')[n_]], D.h['F']), relleno]))
        nl /= np.maximum(np.linalg.norm(nl, axis=1, keepdims=True), 1e-9)
        c = 1 - sst(0.25, 0.70, (nd * nl).sum(1))
        if n_:
            c = np.maximum(c, 0.85 * np.clip(lee(comp), 0, 1))
        nd = nd * (1 - c)[:, None] + nl * c[:, None]
        nd /= np.maximum(np.linalg.norm(nd, axis=1, keepdims=True), 1e-9)
        p = pendientes(nd, np.einsum('ni,nij->nj', B, N[D.F[K]]), *marco_suave(N, T, D.w, D.F, K, B))
        out.append(p / np.sqrt(1 + (np.linalg.norm(p, axis=1, keepdims=True) / 1.5) ** 2))      # techo suave: 56 grados
    alto = np.einsum('ni,ni->n', B, D.Pr[D.F[K]][:, :, 2])
    camisa = np.isin(D.pz[K], [i for i, n in enumerate(D.nom) if n.startswith(('manga', 'camisa', 'cuello', 'brazo'))])
    quita = np.where(camisa, 1, sst(0.24, 0.40, alto))[:, None]        # el bajo del pantalón no cambia con la postura
    d = np.clip((out[1] - out[0]) * PLIEGUE * quita, -RANGO, RANGO)
    # triángulos aplastados o vueltos en la pose flexionada: no tienen un marco fiable, se rellenan con lo de alrededor
    q3 = D.Pf[D.F]
    nt = np.cross(q3[:, 1] - q3[:, 0], q3[:, 2] - q3[:, 0])
    ar = np.linalg.norm(nt, axis=1)
    q0 = D.P[D.F]
    a0 = np.linalg.norm(np.cross(q0[:, 1] - q0[:, 0], q0[:, 2] - q0[:, 0]), axis=1)
    mira = (nt * normales(D.Pf, D.F)[D.F].sum(1)).sum(1) / np.maximum(ar, 1e-12) / 3
    vale = (sst(0.25, 0.6, mira) * sst(0.12, 0.35, ar / np.maximum(a0, 1e-12)))[K] * (1 - 0.9 * (np.abs(d).max(1) > 1.45)) + 1e-3
    im = np.zeros((hh, w, 3), np.float32)
    im.reshape(-1, 3)[I] = np.c_[d, np.ones(len(I))] * vale[:, None]
    fino = im
    for v_ in range(14):                                               # alisado sin mezclar islas (es una zona a un tercio de resolución)
        for eje in (0, 1):
            im = 0.25 * np.roll(im, 1, eje) + 0.5 * im + 0.25 * np.roll(im, -1, eje)
        if v_ == 0:
            fino = im
    c = np.clip(fino[..., 2:] * 1.5, 0, 1)                             # lo fiable, casi tal cual; lo demás, la media ancha
    im = c * fino[..., :2] / np.maximum(fino[..., 2:], 1e-6) + (1 - c) * im[..., :2] / np.maximum(im[..., 2:], 1e-6)
    im = np.where(todo[..., None], im, 0).astype(np.float32)
    q4 = np.concatenate([D.FD[:, [0, 1, 2]], D.FD[:, [0, 2, 3]]])
    a = [oclusion(X4, normales(X4, D.FD), q4, 48, 0.05) for X4 in (P4, F4)]
    r = lee_densa(D, D.quad[K], st, (a[1] / np.maximum(a[0], 0.15))[:, None])[:, 0]
    r = 1 + (r - 1) * quita[:, 0]
    ao = np.full((hh, w), 0.5, np.float32)
    ao.ravel()[I] = np.clip(r * 0.5, 0, 1)                             # 0,5 = sin cambio
    rl = rellena(todo, cerca_de(todo))
    di('flexionada: |delta| p50/p99', np.round(np.quantile(np.abs(d), [.5, .99]), 3))
    return rl(im), rl(ao)


def arrugas(D, ESQ, cual):
    """Juego de arrugas `cual`: lo que le falta a la tela (de pie + flexionada en su grado) para ser la simulada en esa postura. Pendientes y
    oclusión relativa, a 1/6,7 de resolución: son pliegues de 1 a 6 cm; el detalle fino ya lo llevan los otros mapas."""
    e = 2                                                              # se calcula al doble y se reduce
    w, hh = JW * e, JH * e
    tri, b0, b1 = raster(D.uv * np.array([w, hh], float), w, hh)
    todo = tri >= 0
    tri[todo] = np.where(D.quad[tri[todo]] >= 0, tri[todo], -1)
    I = np.flatnonzero(tri >= 0)
    K = tri.ravel()[I]
    B = np.stack([b0.ravel()[I], b1.ravel()[I]], 1)
    B = np.c_[B, 1 - B.sum(1)]
    st = np.einsum('ni,nij->nj', B, ESQ[D.esq[K]])
    J = D.mas[cual]
    bajo = np.append(D.g['u0_viejo'], np.zeros(len(D.P) - len(D.g['u0_viejo']), int))
    n0 = len(D.h['L_pie'])
    falta = max(0, int(bajo.max()) + 1 - n0)
    lee = lambda A: np.einsum('ni,ni...->n...', B, A[bajo[D.F[K]]])
    comp = lee(np.append(D.h['comp'], np.zeros(max(0, int(bajo.max()) + 1 - len(D.h['comp'])))))
    P4, F4, X4 = (np.asarray(q, dtype=np.float64) for q in (D.h['X_pie'], D.h['X_flex'], J['X']))
    p = []
    for X, L_, T, N, gana in ((P4, D.h['L_pie'], D.T, D.N, 0), (F4, D.h['L_flex'], D.Tf, D.Nf, 0.85), (X4, J['L'], J['T'], J['N'], 0.45)):
        nX = normales(X, D.FD)
        for _ in range(1 if gana != 0.45 else 2):                      # lo que no cabe a esta resolución, fuera antes de medir
            nX = alisa_normal(nX, D)
        nd = lee_densa(D, D.quad[K], st, nX)
        nd /= np.maximum(np.linalg.norm(nd, axis=1, keepdims=True), 1e-9)
        nl = lee(np.concatenate([normales(L_, D.h['F']), np.zeros((falta, 3))]))
        nl /= np.maximum(np.linalg.norm(nl, axis=1, keepdims=True), 1e-9)
        c = 1 - sst(0.15, 0.60, (nd * nl).sum(1))
        c = np.maximum(c, gana * np.clip(comp, 0, 1))
        nd = nd * (1 - c)[:, None] + nl * c[:, None]
        nd /= np.maximum(np.linalg.norm(nd, axis=1, keepdims=True), 1e-9)
        q = pendientes(nd, np.einsum('ni,nij->nj', B, N[D.F[K]]), *marco_suave(N, T, D.w, D.F, K, B))
        p.append(q / np.sqrt(1 + (np.linalg.norm(q, axis=1, keepdims=True) / 1.5) ** 2))
    k = np.einsum('ni,ni->n', B, J['K'][D.F[K]])[:, None]
    alto = np.einsum('ni,ni->n', B, D.Pr[D.F[K]][:, :, 2])
    camisa = np.isin(D.pz[K], [i for i, n in enumerate(D.nom) if n.startswith(('manga', 'camisa', 'cuello', 'brazo'))])
    quita = np.where(camisa, 1, sst(0.24, 0.40, alto))[:, None]
    d = np.clip((p[2] - p[0] - (p[1] - p[0]) * k) * PLIEGUE * quita, -RANGO, RANGO)
    q3 = J['P'][D.F]
    nt = np.cross(q3[:, 1] - q3[:, 0], q3[:, 2] - q3[:, 0])
    ar = np.linalg.norm(nt, axis=1)
    q0 = D.P[D.F]
    a0 = np.linalg.norm(np.cross(q0[:, 1] - q0[:, 0], q0[:, 2] - q0[:, 0]), axis=1)
    mira = (nt * normales(J['P'], D.F)[D.F].sum(1)).sum(1) / np.maximum(ar, 1e-12) / 3
    vale = (sst(0.25, 0.6, mira) * sst(0.10, 0.30, ar / np.maximum(a0, 1e-12)))[K] * (1 - 0.8 * (np.abs(d).max(1) > 1.45)) + 1e-3
    im = np.zeros((hh, w, 3), np.float32)
    im.reshape(-1, 3)[I] = np.c_[d, np.ones(len(I))] * vale[:, None]
    fino = im
    for v_ in range(8):
        for eje in (0, 1):
            im = 0.25 * np.roll(im, 1, eje) + 0.5 * im + 0.25 * np.roll(im, -1, eje)
        if v_ == 0:
            fino = im
    c = np.clip(fino[..., 2:] * 1.5, 0, 1)
    im = c * fino[..., :2] / np.maximum(fino[..., 2:], 1e-6) + (1 - c) * im[..., :2] / np.maximum(im[..., 2:], 1e-6)
    im = np.where(todo[..., None], im, 0).astype(np.float32)
    q4 = np.concatenate([D.FD[:, [0, 1, 2]], D.FD[:, [0, 2, 3]]])
    a = [lee_densa(D, D.quad[K], st, oclusion(X, normales(X, D.FD), q4, 48, 0.05)[:, None])[:, 0] for X in (P4, F4, X4)]
    r = a[2] / np.maximum(a[0] * (1 + (a[1] / np.maximum(a[0], 0.15) - 1) * np.clip(k[:, 0], 0, 1)), 0.15)
    r = 1 + (r - 1) * quita[:, 0]
    ao = np.full((hh, w), 0.5, np.float32)
    ao.ravel()[I] = np.clip(r * 0.5, 0, 1)
    rl = rellena(todo, cerca_de(todo))
    m = lambda q: 0.25 * (q[::2, ::2] + q[1::2, ::2] + q[::2, 1::2] + q[1::2, 1::2])
    di('arrugas', cual, '|delta| p50/p99', np.round(np.quantile(np.abs(d), [.5, .99]), 3))
    return m(rl(im)), m(rl(ao))


def alisa_normal(N, D):
    """Media de cada normal densa con sus vecinas por aristas."""
    if not hasattr(D, 'E4'):
        q = D.FD
        D.E4 = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]])
        D.g4 = np.maximum(np.bincount(D.E4.ravel(), minlength=len(N)), 1)[:, None]
    n = len(N)
    m = np.stack([np.bincount(D.E4[:, 0], N[D.E4[:, 1], k], n) + np.bincount(D.E4[:, 1], N[D.E4[:, 0], k], n) for k in range(3)], 1) / D.g4
    return 0.5 * N + 0.5 * m


def suciedad(P, Q, isla, material, ix, AO, CU, roce, D):
    """Máscaras de polvo, barro y sudor por téxel, según el sitio del cuerpo."""
    z = P[:, 2]
    J = D.g['juntas']
    n1, n2 = ruido(P, 9.0, 4, 201), ruido(P, 38.0, 4, 202)
    rod = np.zeros(len(P), np.float32)
    codo, axila = rod.copy(), rod.copy()
    for k in range(2):
        A, E = J[k][:3], J[k][3:6]
        K_ = J[2 + k][3:6]
        rod = np.maximum(rod, gau(np.linalg.norm(P - (K_ + (0, -0.05, 0)), axis=1), 0, 0.085) * (P[:, 1] < K_[1] + 0.02))
        s = 1 if k == 0 else -1
        c = A + (s * -0.02, 0.0, -0.085)
        axila = np.maximum(axila, gau(np.linalg.norm((P - c) * (1, 0.8, 0.75), axis=1), 0, 0.085))
    bajo = np.clip(sst(0.62, 0.10, z), 0, 1) ** 1.5
    asiento = gau(z, 0.88, 0.09) * sst(0.02, 0.10, P[:, 1])
    pol = 0.62 * bajo + 0.40 * rod + 0.22 * asiento + 0.10
    pol = pol * np.clip(0.55 + 0.9 * n1 + 0.6 * n2, 0, 1.4) + 0.16 * np.clip(1 - AO, 0, 1) * bajo
    pol = np.clip(pol, 0, 0.85)
    # salpicaduras de barro seco: gotas pequeñas junto al bajo y en la bota
    g1 = ruido(np.c_[Q, isla], 120.0, 2, 203)
    g2 = ruido(np.c_[Q, isla], 45.0, 3, 204)
    bar = np.maximum(sst(0.46, 0.56, g1) * sst(0.45, 0.12, z) * sst(-0.1, 0.35, n1), sst(0.34, 0.50, g2) * sst(0.30, 0.06, z))
    torso = np.isin(isla, [ix['camisa_del'], ix['camisa_tra'], ix['cuello']])
    esp = gau(P[:, 0], 0, 0.10) * sst(1.02, 1.20, z) * sst(1.50, 1.36, z) * (P[:, 1] > 0)
    pecho = 0.75 * gau(P[:, 0], 0, 0.06) * sst(1.12, 1.30, z) * sst(1.50, 1.40, z) * (P[:, 1] <= 0)
    # el sudor cala a rodales: borde muy irregular y sin contorno dibujado
    n3 = ruido(P * (1, 1, 0.55), 16.0, 4, 205)
    f = np.maximum(np.maximum(esp, 0.62 * pecho) * torso, 0.95 * axila * (z > 1.1)) + 0.34 * n1 + 0.30 * n3 + 0.12 * n2
    sud = (0.75 * sst(0.38, 0.72, f) + 0.25 * sst(0.55, 0.60, f)) * (z > 1.0)
    sal = gau(f, 0.36, 0.05) * (z > 1.0) * sst(0.05, 0.5, n2)
    return dict(polvo=pol.astype(np.float32), barro=bar.astype(np.float32), sudor=sud.astype(np.float32), sal=sal.astype(np.float32), rodilla=rod)


def colorea(C, d):
    material, hilo, cav, roce, CU, Q, isla, tinte, metal, met, dib, ref = (d[k] for k in (
        'material', 'hilo', 'cav', 'roce', 'CU', 'Q', 'isla', 'tinte', 'metal', 'met', 'dib', 'ref'))
    M = {k[2:]: v for k, v in d.items() if k.startswith('M_')}
    pan = d['pantalon'][:, None]
    tela, refu, lavado = (np.where(pan, lin(C['pantalon'][k]), lin(C['camisa'][k])) for k in range(3))
    q3 = np.c_[Q, isla * 3.7]
    col = tela.copy()
    if C['tintas']:                                                    # el pantalón, estampado a brochazos
        for k, c in enumerate(C['tintas']):
            col += (lin(c) - col) * dib[:, k + 1:k + 2] * 0.92 * pan
    col += (refu - col) * ref[:, None]
    # cada pieza se corta de un sitio de la pieza de tela: no todas han cogido el tinte igual
    col *= (1 + 0.05 * np.sin(isla * 2.399))[:, None]
    # tinte gastado: a rodales grandes y pequeños, y por hilos
    n1 = ruido(q3, 5.0, 3, 300)
    col += (lavado - col) * (0.30 * sst(0.0, 0.75, n1))[:, None]
    j = 0.130 if C['dibujo'] == 'jaspe' else 0.040
    col *= (1 + 0.05 * ruido(q3, 26.0, 3, 301) + j * dib[:, 0] + 0.035 * ruido(q3, (1300.0, 45.0, 1), 1, 302) + 0.035 * ruido(q3, (45.0, 1300.0, 1), 1, 303))[:, None]
    # cuadrícula del ripstop, en fase con la tesela de cerca (telaMaterial.js mide desde el origen del atlas)
    u, v = ((met[:, k] - 0.0220 / 72) / 0.0055 for k in (0, 1))
    r_ = np.minimum(np.abs(u - np.round(u)), np.abs(v - np.round(v))) * 0.0055
    col *= (1 + np.where(material == 0, 0.045 * np.exp(-(r_ / 0.0005) ** 2) - 0.035 * np.exp(-((r_ - 0.0011) / 0.0006) ** 2), 0))[:, None]
    for m, x in {1: 'punto', 2: 'cuero', 3: 'goma', 4: 'cordon', 5: 'lona', 6: 'velcro'}.items():
        i = material == m
        if i.any():
            v = 1 + 0.10 * ruido(q3[i], 30.0, 4, 310 + m) + 0.05 * ruido(q3[i], 420.0, 2, 320 + m)
            col[i] = lin(C[x]) * v[:, None]
    if metal.any():
        i = metal > 0.4
        col[i] = lin(C['metal'])
    # hilo de coser
    col += (lin(C['hilo']) - col) * (hilo * 0.75 * (metal < 0.4) * np.where(np.isin(material, (2, 3)), 0.35, 1))[:, None]
    es_tela = np.isin(material, (0, 1, 5))
    # desgaste: aristas de costura, crestas de los pliegues y rodillas pierden el tinte
    n = ruido(q3, 90.0, 3, 330)
    g = np.clip(roce * np.clip(0.55 + 0.8 * n, 0, 1) * 0.80 + np.clip(CU, 0, 1.2) * 0.30 + M['rodilla'] * 0.35 * np.clip(0.6 + n, 0, 1), 0, 0.85) * es_tela
    col += (lavado - col) * g[:, None]
    # cuero: aristas y puntera raspadas hacia su color natural
    cu = (material == 2)
    ras = np.clip(roce * 0.7 + tinte, 0, 1) * np.clip(0.55 + 0.6 * n + 0.35 * ruido(q3, 260.0, 2, 331), 0, 1) * cu
    col += (lin('#8b7358') * 0.8 - col) * (ras * 0.5)[:, None]
    # huecos: algo más oscuros y sucios (además de la oclusión)
    col *= (1 - 0.30 * np.clip(cav, 0, 1) - 0.14 * np.clip(-CU, 0, 1) * es_tela)[:, None]
    # sudor, sal, polvo, barro
    col *= (1 - 0.27 * M['sudor'] * es_tela)[:, None]
    col += (SAL - col) * (0.045 * M['sal'] * es_tela)[:, None]
    col += (POLVO - col) * (M['polvo'] * C['polvo'] * np.where(material == 3, 0.50, np.where(material == 2, 0.34, 0.30)))[:, None]
    col += (BARRO - col) * (M['barro'] * 0.62 * (0.4 + 0.6 * C['polvo']))[:, None]
    return np.clip(col, 0.004, 0.85)


def une_atlas(uniforme, cabezas, salida, q=94):
    """[uniforme | cabezas] en una sola imagen (body_normal: 8192 x 4096; body_orm: 4096 x 2048). Cada mitad se ajusta a su tamaño."""
    a, b = (Image.open(f).convert('RGB') for f in (uniforme, cabezas))
    im = Image.new('RGB', (a.width * 2, a.height))
    im.paste(a, (0, 0))
    im.paste(b if b.size == a.size else b.resize(a.size, Image.LANCZOS), (a.width, 0))
    im.save(salida + '.tmp~', 'WEBP', quality=q, method=4)
    os.replace(salida + '.tmp~', salida)
    di(salida, im.size, round(os.path.getsize(salida) / 1e6, 2), 'MB')


if __name__ == '__main__':
    if '--une' in ARG:                                                 # --une uniforme.webp cabezas.webp salida.webp
        une_atlas(*ARG[ARG.index('--une') + 1:ARG.index('--une') + 4])
    elif '--color' in ARG:
        repinta()
    else:
        main()
