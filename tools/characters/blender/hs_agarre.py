# Battle de Barrio - poses de agarre por arma de los soldados: las dos manos cogen el arma como una persona.
#   blender -b --factory-startup -P tools/characters/blender/hs_agarre.py -- --out DIR [--armas toro_ar,…] [--manos izda,dcha,cargador] [--tp DIR]
#   --manos gatillo: con la mano derecha ya resuelta en DIR/agarres.json, solo el índice · --tp: otra carpeta con los *_tp.glb
# Entrada: public/assets/weapons/tp/*_tp.glb y la mano de hs_manos.py. Salida: DIR/agarres.json, en el formato de
# src/ai/character/motion/armas3p.js (y = muñeca→nudillos, n = hacia dónde mira la palma, p = punto de la palma, en ejes del arma;
# dedos [índice, corazón, anular, meñique, pulgar] × [nudillo, medio, punta] en grados alrededor de X local, y `abre` alrededor de Z local).
#
# Cada agarre sale de una sola búsqueda (CMA-ES, 26 variables: giro y sitio de la mano, 16 giros de los dedos y 4 del pulgar) con:
#   - contacto: palma y yemas apoyadas, nada dentro del arma (campo de distancias con los huecos del guardamanos tapados);
#   - brazo: con el hombro donde lo pone CapaArma.js en cada postura (BRAZOS), codo abajo y muñeca con flexión, desvío y giro naturales;
#   - dedos: rangos de una mano real, en cascada (cada uno algo más cerrado que el anterior), juntos y sin cruzarse; pulgar doblado.
import bpy, sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import hs_body as HB
import hs_manos as MA

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
DED = MA.DEDOS
G2R = np.pi / 180
L1, L2 = 0.2570, 0.2714                                 # brazo y antebrazo del soldado (m)


def arg(n, d=None):
    return ARGS[ARGS.index(n) + 1] if n in ARGS else d


def rot(eje, a):
    x, y, z = eje
    c, s = np.cos(a), np.sin(a)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * K + (1 - c) * (K @ K)


def rotv(v):
    a = np.linalg.norm(v)
    return rot(v / a, a) if a > 1e-9 else np.eye(3)


uni = lambda v: np.asarray(v, float) / np.linalg.norm(v)


def base(y, n):
    """Filas: ejes anatómicos de la mano en el arma (x = y × n, y = muñeca→nudillos, n = palma)."""
    y = uni(y)
    x = uni(np.cross(y, n))
    return np.stack([x, y, np.cross(x, y)])


class Mano:
    """Mano de la malla del juego en ejes anatómicos: x = y × n…, con cinemática directa. lado 1 = derecha."""

    def __init__(self, M, D, lado, tipo='entero'):
        m = M.malla(tipo)
        E = np.array([-1.0, 1, 1]) if lado else np.ones(3)
        s = '_r' if lado else '_l'
        self.lado = lado
        self.P = m['P'] * E
        self.F = m['F'][:, [0, 2, 1]] if lado else m['F']
        Jr = lambda b: MA.mat_hueso(np.array(D.J[b + s][0]), np.array(D.J[b + s][1]), D.J[b + s][2])
        h = lambda b: np.array(D.J[b + s][0])
        self.o = h('hand')
        y = uni(h('middle_01') - self.o)
        x = (h('index_01') - h('pinky_01')) * (1 if lado else -1)
        n = uni(np.cross(x, y))
        self.A = np.stack([np.cross(y, n), y, n])       # filas: ejes anatómicos en el modelo
        self.J = [[h(f'{d}_0{k}') for k in (1, 2, 3)] for d in DED]
        self.X = [[Jr(f'{d}_0{k}')[0] for k in (1, 2, 3)] for d in DED]
        self.Z = [[Jr(f'{d}_0{k}')[2] for k in (1, 2, 3)] for d in DED]
        W = m['W']
        self.w = np.zeros((len(self.P), 16))
        for i, d in enumerate(DED):
            for k in (1, 2, 3):
                self.w[:, 1 + i * 3 + k - 1] = W[:, D.bidx[f'{d}_0{k}_l']]
        self.w[:, 0] = 1 - self.w[:, 1:].sum(1)
        self.duenio = self.w.argmax(1)
        self.sel = [np.nonzero(self.w[:, j] > 0.01)[0] for j in range(16)]
        self.palma = y * 0.078 + n * 0.021
        P0 = self.P0 = (self.P - self.o) @ self.A.T
        # flexión que ya trae cada articulación en reposo (grados): los rangos son de la mano, no del hueso
        self.rep = np.zeros((5, 3))
        for i in range(4):
            q = [(j - self.o) @ self.A.T for j in self.J[i]]
            tip = P0[self.duenio == 3 + i * 3]
            q.append(tip[np.argmax(np.linalg.norm(tip - q[2], axis=1))])
            a = [np.degrees(np.arctan2(b[2] - c[2], np.linalg.norm((b - c)[:2]))) for c, b in zip(q[:-1], q[1:])]
            self.rep[i] = [a[0], a[1] - a[0], np.clip(a[2] - a[1], 0, 12)]
        # yemas: cara de la palma de cada falange
        self.yemas = []
        for i in range(5):
            f = []
            for j in range(3):
                k = np.nonzero(self.duenio == 1 + i * 3 + j)[0]
                c = self.P[k] - self.J[i][j]
                a, l = c @ self.Z[i][j], np.linalg.norm(c, axis=1)
                f.append(k[(a > np.quantile(a, 0.62)) & (l > np.quantile(l, 0.25))])
            self.yemas.append(f)
        pal = np.nonzero(self.duenio == 0)[0]
        self.zona = pal[(P0[pal, 2] > 0.006) & (P0[pal, 1] > 0.03)]
        self.dedo = [np.nonzero((self.duenio >= 1 + i * 3) & (self.duenio <= 3 + i * 3))[0] for i in range(5)]
        self.piel = np.nonzero(P0[:, 1] > 0.012)[0]      # el puño no choca: lo deforma la manga

    def pose(self, dedos, abre=(0, 0, 0, 0, 0)):
        """Vértices en ejes del modelo (origen en la muñeca) con los giros dados (grados) y giro y traslado de cada hueso."""
        T = [(np.eye(3), np.zeros(3))]
        for i in range(5):
            R, t = np.eye(3), np.zeros(3)
            for k in range(3):
                # q = reposo · giroZ(abre) · giroX(flexión): en el modelo, alrededor de los ejes de reposo por la cabeza del hueso
                Q = rot(self.X[i][k], dedos[i][k] * G2R)
                if k == 0 and abre[i]:
                    Q = rot(self.Z[i][k], abre[i] * G2R) @ Q
                c = self.J[i][k] - self.o
                t = t + R @ (c - Q @ c)
                R = R @ Q
                T.append((R, t))
        P0 = self.P - self.o
        P = np.zeros_like(P0)
        for j, (R, t) in enumerate(T):
            s = self.sel[j]
            P[s] += self.w[s, j:j + 1] * (P0[s] @ R.T + t)
        return P, T

    def al_arma(self, P, B, p):
        """Modelo → arma con la base B (filas x, y, n) y la palma en p."""
        return (P - self.palma) @ (B.T @ self.A).T + p


def arma(idn):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(arg('--tp') or os.path.join(RAIZ, 'public/assets/weapons/tp'), idn + '_tp.glb'))
    V, F, b = [], [], 0
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.name[-3:] in ('_L1', '_L2'):    # solo el nivel de cerca
            continue
        me = o.data
        me.calc_loop_triangles()
        P = np.array([o.matrix_world @ v.co for v in me.vertices])
        P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)   # Blender → glTF (arma: -Z boca)
        V.append(P)
        F.append(np.array([t.vertices[:] for t in me.loop_triangles]) + b)
        b += len(P)
    V, F = np.concatenate(V), np.concatenate(F)
    return V, F


def tapa(V, F):
    """Cierra el borde abierto de la muñeca con un abanico (para saber qué queda dentro)."""
    ed = {}
    for t in F:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            ed.setdefault((min(a, b), max(a, b)), []).append((a, b))
    E = [v[0] for v in ed.values() if len(v) == 1]
    if not E:
        return V, F
    c = V[[a for a, _ in E]].mean(0)
    return np.concatenate([V, c[None]]), np.concatenate([F, np.array([[b, a, len(V)] for a, b in E])])


class Campo:
    """Distancia con signo en una rejilla de 3 mm. Dentro = paridad de cortes por los tres ejes, o hueco al que no se llega desde fuera
    por un paso de 1 cm (el guardamanos es un tubo con ranuras: para una mano es macizo)."""

    def __init__(self, V, F, lo, hi, h=0.003, R=0.005):
        bvh = BVHTree.FromPolygons(V.tolist(), F.tolist())
        lo, hi = np.maximum(lo, V.min(0) - 0.03), np.minimum(hi, V.max(0) + 0.03)
        self.lo, self.h = lo, h
        n = np.maximum(((hi - lo) / h).astype(int) + 1, 2)
        ax = [lo[i] + h * np.arange(n[i]) for i in range(3)]
        voto = np.zeros(n, dtype=np.int8)
        for e in range(3):
            u, v = [i for i in range(3) if i != e]
            d = np.zeros(3)
            d[e] = 1
            d = Vector(d)
            for iu, a in enumerate(ax[u]):
                for iv, b in enumerate(ax[v]):
                    o = np.zeros(3)
                    o[u], o[v], o[e] = a + 1.7e-5, b + 2.3e-5, V[:, e].min() - 0.01
                    q, cor = Vector(o), []
                    for _ in range(40):
                        r = bvh.ray_cast(q, d)
                        if r[0] is None:
                            break
                        cor.append(r[0][e])
                        q = r[0] + d * 1e-5
                    if len(cor) > 1:
                        c = np.array(cor)
                        den = (np.searchsorted(c, ax[e]) % 2) == 1
                        if len(c) % 2:
                            den &= ax[e] < c[-1]
                        sl = [0, 0, 0]
                        sl[u], sl[v], sl[e] = iu, iv, slice(None)
                        voto[tuple(sl)] += den
        G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
        d = np.empty(len(G), dtype=np.float32)
        for i, p in enumerate(G):
            r = bvh.find_nearest(p, 0.03)
            d[i] = r[3] if r[0] is not None else 0.03
        d = d.reshape(n)
        # lo que se alcanza desde los costados con una bola de radio R, rebanada a rebanada (a lo largo no: el guardamanos es un tubo abierto)
        libre = np.pad(d > R, 1, constant_values=False)
        libre[0] = libre[-1] = True
        fuera = np.zeros_like(libre)
        fuera[0] = fuera[-1] = True
        while True:
            m = fuera.copy()
            for e in range(2):
                a, b = [slice(None)] * 3, [slice(None)] * 3
                a[e], b[e] = slice(1, None), slice(None, -1)
                a, b = tuple(a), tuple(b)
                m[a] |= fuera[b]
                m[b] |= fuera[a]
            m &= libre
            if (m == fuera).all():
                break
            fuera = m
        K = 7
        fp = np.pad(fuera[1:-1, 1:-1, 1:-1], K)
        do = np.full(n, K * h)
        r = np.arange(-K, K + 1)
        of = np.stack(np.meshgrid(r, r, r, indexing='ij'), -1).reshape(-1, 3)
        l = np.linalg.norm(of, axis=1)
        for i in np.argsort(-l):
            if l[i] <= K:
                a, b, c = of[i] + K
                do[fp[a:a + n[0], b:b + n[1], c:c + n[2]]] = l[i] * h
        den = (voto >= 2) | (do > R + 1.2 * h)
        for _ in range(3):                              # sin costras sueltas entre la pared y el hueco
            c = np.zeros(n, dtype=np.int8)
            p = np.pad(den, 1)
            for e in range(3):
                for s in (0, 2):
                    sl = [slice(1, -1)] * 3
                    sl[e] = slice(s, s + n[e])
                    c += p[tuple(sl)]
            den |= (c >= 4) & (d < 2.5 * h)
        self.d = np.where(den, -np.maximum(d, do - R), d).astype(np.float32)
        self.n = n

    def __call__(self, P):
        q = np.clip((P - self.lo) / self.h, 0, self.n - 1.001)
        i = q.astype(int)
        f = q - i
        D, n = self.d.ravel(), self.n
        b = (i[:, 0] * n[1] + i[:, 1]) * n[2] + i[:, 2]
        sx, sy = n[1] * n[2], n[2]
        x, y, z = f.T
        c0 = (D[b] * (1 - z) + D[b + 1] * z) * (1 - y) + (D[b + sy] * (1 - z) + D[b + sy + 1] * z) * y
        c1 = (D[b + sx] * (1 - z) + D[b + sx + 1] * z) * (1 - y) + (D[b + sx + sy] * (1 - z) + D[b + sx + sy + 1] * z) * y
        fuera = np.linalg.norm(P - np.clip(P, self.lo, self.lo + self.h * (self.n - 1)), axis=1)
        return c0 * (1 - x) + c1 * x + fuera


class Union:
    def __init__(self, *c):
        self.c = c

    def __call__(self, P):
        return np.minimum.reduce([c(P) for c in self.c])


# ---------------------------------------------------------------------------------------------------------------- brazo
# hombro y polo del codo en ejes del arma en cada postura, medidos en el motor (CapaArma.js), y lo que pesa cada una
BRAZOS = {  # arma → postura → mano: (hombro, polo). Con --brazos JSON se cambian por otros
    'toro_ar': {
        'apunta': dict(izda=((-0.279, -0.023, 0.215), (-0.042, -0.955, 0.293)), dcha=((0.101, -0.006, 0.348), (0.193, -0.808, 0.555))),
        'prep': dict(izda=((-0.307, 0.038, 0.253), (-0.503, -0.742, -0.293)), dcha=((0.085, -0.009, 0.317), (0.182, -0.982, -0.047))),
        'baja': dict(izda=((-0.276, 0.154, 0.23), (-0.43, -0.708, -0.551)), dcha=((0.067, -0.002, 0.368), (-0.011, -0.969, -0.245))),
        'corre': dict(izda=((-0.37, 0.135, -0.108), (-0.208, -0.901, 0.379)), dcha=((-0.203, 0.35, 0.192), (-0.276, -0.16, 0.948))),
        'arriba': dict(izda=((-0.276, -0.033, 0.245), (0.012, -0.827, 0.561)), dcha=((0.102, 0.038, 0.36), (0.24, -0.598, 0.764))),
        'abajo': dict(izda=((-0.282, 0.005, 0.196), (-0.094, -0.995, 0.002)), dcha=((0.1, -0.034, 0.321), (0.152, -0.945, 0.289))),
        'recarga': dict(izda=((-0.28, 0.164, 0.211), (-0.557, -0.743, 0.37))),
    },
    'chispa_smg': {
        'apunta': dict(izda=((-0.272, -0.04, 0.257), (-0.042, -0.955, 0.293)), dcha=((0.101, -0.025, 0.402), (0.193, -0.808, 0.555))),
        'prep': dict(izda=((-0.285, 0.042, 0.25), (-0.311, -0.887, -0.34)), dcha=((0.08, -0.011, 0.375), (0.163, -0.986, -0.037))),
        'baja': dict(izda=((-0.254, 0.14, 0.251), (-0.387, -0.704, -0.595)), dcha=((0.063, -0.003, 0.424), (-0.026, -0.97, -0.241))),
        'corre': dict(izda=((-0.37, 0.135, -0.054), (-0.208, -0.901, 0.379)), dcha=((-0.203, 0.35, 0.246), (-0.276, -0.16, 0.948))),
        'arriba': dict(izda=((-0.25, -0.041, 0.267), (0.012, -0.827, 0.561)), dcha=((0.103, 0.024, 0.422), (0.24, -0.598, 0.764))),
        'abajo': dict(izda=((-0.282, -0.011, 0.241), (-0.094, -0.995, 0.002)), dcha=((0.1, -0.05, 0.367), (0.152, -0.945, 0.289))),
        'recarga': dict(izda=((-0.283, 0.157, 0.255), (-0.559, -0.749, 0.355))),
    },
    'trueno_sg': {
        'apunta': dict(izda=((-0.224, -0.083, 0.143), (-0.042, -0.955, 0.293)), dcha=((0.108, -0.068, 0.334), (0.193, -0.808, 0.555))),
        'prep': dict(izda=((-0.241, -0.038, 0.098), (-0.313, -0.883, -0.35)), dcha=((0.114, -0.099, 0.241), (0.148, -0.989, -0.029))),
        'baja': dict(izda=((-0.228, 0.048, 0.129), (-0.497, -0.589, -0.6)), dcha=((0.092, -0.106, 0.292), (-0.038, -0.97, -0.239))),
        'corre': dict(izda=((-0.37, 0.05, -0.102), (-0.208, -0.901, 0.379)), dcha=((-0.203, 0.265, 0.198), (-0.276, -0.16, 0.948))),
        'arriba': dict(izda=((-0.22, -0.091, 0.157), (0.012, -0.827, 0.561)), dcha=((0.113, -0.029, 0.33), (0.24, -0.598, 0.764))),
        'abajo': dict(izda=((-0.231, -0.066, 0.133), (-0.094, -0.995, 0.002)), dcha=((0.106, -0.103, 0.32), (0.152, -0.945, 0.289))),
    },
    'halcon_sr': {
        'apunta': dict(izda=((-0.247, -0.017, 0.217), (-0.042, -0.955, 0.293)), dcha=((0.101, -0.002, 0.394), (0.193, -0.808, 0.555))),
        'prep': dict(izda=((-0.275, 0.047, 0.22), (-0.313, -0.884, -0.347)), dcha=((0.082, -0.007, 0.36), (0.152, -0.988, -0.031))),
        'baja': dict(izda=((-0.24, 0.145, 0.217), (-0.429, -0.699, -0.563)), dcha=((0.056, -0.003, 0.412), (-0.096, -0.968, -0.187))),
        'corre': dict(izda=((-0.37, 0.14, -0.062), (-0.208, -0.901, 0.379)), dcha=((-0.203, 0.355, 0.238), (-0.276, -0.16, 0.948))),
        'arriba': dict(izda=((-0.23, -0.022, 0.233), (0.012, -0.827, 0.561)), dcha=((0.102, 0.042, 0.407), (0.24, -0.598, 0.764))),
        'abajo': dict(izda=((-0.264, 0.009, 0.21), (-0.094, -0.995, 0.002)), dcha=((0.1, -0.03, 0.367), (0.152, -0.945, 0.289))),
        'recarga': dict(izda=((-0.255, 0.151, 0.21), (-0.591, -0.71, 0.381))),
    },
    'bravo_pistol': {
        'apunta': dict(izda=((-0.213, -0.107, 0.492), (0.013, -0.954, 0.298)), dcha=((0.167, -0.092, 0.56), (0.293, -0.807, 0.511))),
        'prep': dict(izda=((-0.234, -0.076, 0.492), (-0.349, -0.891, -0.266)), dcha=((0.173, -0.125, 0.503), (0.212, -0.975, -0.066))),
        'baja': dict(izda=((-0.246, -0.011, 0.468), (-0.388, -0.72, -0.576)), dcha=((0.121, -0.151, 0.558), (0.013, -0.967, -0.253))),
        'corre': dict(izda=((-0.199, 0.102, 0.402), (-0.508, -0.761, -0.404)), dcha=((0.172, -0.039, 0.486), (0.128, -0.958, 0.255))),
        'arriba': dict(izda=((-0.189, -0.077, 0.513), (0.03, -0.828, 0.559)), dcha=((0.158, -0.046, 0.566), (0.307, -0.621, 0.72))),
        'abajo': dict(izda=((-0.226, -0.105, 0.489), (-0.003, -0.999, 0.012)), dcha=((0.167, -0.11, 0.557), (0.28, -0.925, 0.256))),
        'recarga': dict(izda=((-0.216, 0.09, 0.455), (-0.513, -0.758, 0.399))),
    },
}
PESO = dict(apunta=1.0, prep=0.7, baja=0.35, corre=0.45, arriba=0.12, abajo=0.12, recarga=1.0)


def cruz(a, b):
    return np.stack([a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1], a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2], a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]], -1)


_T = np.arange(-4, 5) * 0.2
_CT, _ST = np.cos(_T)[None, :, None], np.sin(_T)[None, :, None]


def muneca(B, W, S, polo, lado):
    """Para varias posturas a la vez (S y polo: k × 3): flexión (+ palma), desvío (+ hacia el índice), giro (0 = pulgar arriba, + palma
    arriba), en grados, y lo que falta para llegar. El codo se coloca igual que en CapaArma._alivia."""
    v = W - S
    L0 = np.sqrt((v * v).sum(1))
    d = v / L0[:, None]
    L = np.minimum(L0, (L1 + L2) * 0.998)
    co = np.clip((L1 * L1 + L * L - L2 * L2) / (2 * L1 * L), -1, 1)
    si = np.sqrt(1 - co * co)
    a = polo - d * (d * polo).sum(1, keepdims=True)
    a /= np.sqrt((a * a).sum(1, keepdims=True))
    g = 1 if lado else -1
    b = cruz(d, a) * g
    ix = B[0] * g

    def ang(h):                                         # h: hacia dónde cae el codo (… × 3)
        q = (1,) * (h.ndim - 2)
        D = d.reshape(len(d), *q, 3)
        f = (D * (L - L1 * co).reshape(-1, *q, 1) - h * (L1 * si).reshape(-1, *q, 1)) / L2
        e = cruz(h, D)
        return np.arctan2(-(f @ B[2]), f @ B[1]), -(f @ ix), np.arctan2(-(cruz(f, e) @ B[2]), -(e @ B[2]) * g)
    fl, de, su = ang(a[:, None] * _CT + b[:, None] * _ST)
    fl = fl + 0.15
    dc = de + 0.22 if lado else de                      # la empuñadura pide a la derecha algo de desvío hacia el meñique
    ds = np.maximum(0, np.abs(su - 0.15) - 1.2)
    af = np.maximum(0, _T - (0.2 if lado else 0.5))      # el codo no se levanta como un ala
    w = np.exp(-0.5 * (fl * fl * 7 + dc * dc * 34 + _T * _T * 5 + af * af * 90 + ds * ds * 14)) + 1e-30
    t = ((w @ _T) / w.sum(1))[:, None]
    h = a * np.cos(t) + b * np.sin(t)
    fl, de, su = ang(h)
    return np.degrees(fl), np.degrees(np.arcsin(np.clip(de, -1, 1))), np.degrees(su), L0 - (L1 + L2) * 0.965, S + d * (L1 * co)[:, None] + h * (L1 * si)[:, None]


pos = lambda x: np.maximum(0.0, x)


def coste_muneca(B, W, brazos, lado):
    S, q, w = brazos
    fl, de, su, falta, _ = muneca(B, W, S, q, lado)
    h = lambda t: np.where(t < 2, t * t, 4 * t - 4)     # cuadrático cerca y lineal lejos: una postura imposible no manda sobre las demás
    af, ad = np.abs(fl), np.abs(de + 13) if lado else np.abs(de)
    return float(w @ (1.6 * h(pos(np.abs(fl + 6) - 12) / 8) + 2 * h(pos(af - 28) / 4) + 1.3 * h(pos(ad - 5) / 6) + 2 * h(pos(ad - 14) / 3)
                      + h(pos(np.abs(su - 10) - 72) / 9) + h(pos(falta) / 0.008)))


# ---------------------------------------------------------------------------------------------------------------- dedos
# rangos naturales de la articulación (con la flexión de reposo sumada): nudillo, medio, punta; el índice puede ir más estirado
LO = np.array([[14, 22, 8], [20, 25, 10], [20, 25, 10], [20, 25, 10]], float)
HI = np.array([[66, 85, 48], [68, 85, 48], [68, 85, 48], [70, 85, 48]], float)


def coste_dedos(H, x, suelto=False):
    """suelto: el índice va por su cuenta (gatillo) y no cuenta para la cascada."""
    g = x[6:18].reshape(4, 3) + H.rep[:4]
    ab = x[18:22]
    lo = LO
    if suelto:
        lo = LO.copy()
        lo[0] = 2, 8, 4
    c = ((pos(lo - g) / 5) ** 2).sum() + ((pos(g - HI) / 5) ** 2).sum()
    # la punta acompaña al medio
    c += ((pos(np.abs(g[:, 2] - 0.55 * g[:, 1] - 2) - 8) / 8) ** 2).sum()
    # cascada: cada dedo, algo más cerrado que el anterior y sin saltos
    if suelto:
        c += 0.4 * (pos(abs(ab[0]) - 6) / 4) ** 2
        g, ab = g[1:], ab[1:]
    e = np.diff(g.sum(1))
    c += ((pos(-e) / 10) ** 2).sum() + ((pos(e - 28) / 10) ** 2).sum()
    c += 0.6 * ((pos(np.abs(np.diff(g[:, 0])) - 12) / 8) ** 2).sum() + 0.6 * ((pos(np.abs(np.diff(g[:, 1])) - 14) / 8) ** 2).sum()
    # juntos
    c += 0.5 * ((ab / 6) ** 2).sum() + ((pos(np.abs(ab) - 10) / 3) ** 2).sum()
    # pulgar relajado: las dos falanges algo dobladas
    t = x[22:26]
    c += ((pos(np.array([-20, 12, 15]) - t[:3]) / 4) ** 2).sum() + ((pos(t[:3] - np.array([38, 48, 48])) / 4) ** 2).sum() + (pos(abs(t[3]) - 28) / 4) ** 2
    return c


class Agarre:
    """Función de coste de una mano sobre un arma. x: [giro (rad/0,1), sitio (cm), dedos 4×3, abre 4, pulgar 3 + abre]."""

    def __init__(self, H, campo, B0, p0, brazos, obj):
        self.H, self.campo, self.B0, self.p0, self.o = H, campo, B0, np.asarray(p0, float), obj
        self.post = list(brazos)
        self.brazos = np.array([brazos[k][0] for k in self.post]), np.array([brazos[k][1] for k in self.post]), np.array([PESO[k] for k in self.post])
        q = H.dedo
        self.mu = [k[::3] for k in q]                   # muestras para que los dedos no se crucen
        self.w0 = -H.palma

    def abre(self, x):
        B = self.B0 @ rotv(x[:3] * 0.1).T
        p = self.p0 + x[3:6] * 0.01
        G = np.vstack([x[6:18].reshape(4, 3), x[22:25]])
        return B, p, G, np.append(x[18:22], x[25])

    def __call__(self, x, det=False):
        H, o = self.H, self.o
        B, p, G, ab = self.abre(x)
        P, T = H.pose(G, ab)
        Q = H.al_arma(P, B, p)
        c = {}
        d = np.minimum(self.campo(Q), 0.03)
        pen = pos(-d[H.piel] - 0.0006)
        c['dentro'] = 2.2e5 * (pen ** 2).sum() + (pen.max() / 0.0012) ** 2
        z = np.sort(pos(d[H.zona]))
        c['palma'] = o.get('palma', 1.0) * (np.minimum(z[:int(len(z) * o.get('apoyo', 0.3))].mean(), 0.02) / 0.0022) ** 2
        s = 0
        for i in range(5):
            for j, w in enumerate(o.get('toca_pulgar', (0, 0.5, 1.2)) if i == 4 else (0.12, 0.45, 1.3)):
                y = d[H.yemas[i][j]]
                hu = pos(np.sort(y)[:max(3, len(y) // 4)].mean() - 0.0006)
                s += w * o.get('dedo', (1, 1, 1, 1, 1))[i] * min((hu / 0.0022) ** 2, 2 * hu / 0.0022)
        c['yemas'] = s
        c['dedos'] = coste_dedos(H, x, 'suelto' in o)
        # dedos vecinos: ni se meten uno en otro ni dejan hueco
        s = 0
        for a, b in ((0, 1), (1, 2), (2, 3), (4, 0), (4, 1)):
            qa, qb = Q[self.mu[a]], Q[self.mu[b]]
            m = np.sqrt(max(0.0, ((qa * qa).sum(1)[:, None] + (qb * qb).sum(1)[None] - 2 * qa @ qb.T).min()))
            s += (pos(0.0032 - m) / 0.0008) ** 2
            if a < 3 and not (a == 0 and 'suelto' in o):  # las yemas, seguidas
                ya, yb = Q[H.yemas[a][2]].mean(0), Q[H.yemas[b][2]].mean(0)
                s += (pos(np.linalg.norm(ya - yb) - 0.0205) / 0.004) ** 2
        c['vecinos'] = s
        W = H.al_arma(np.zeros((1, 3)), B, p)[0]
        c['muneca'] = coste_muneca(B, W, self.brazos, H.lado) * o.get('muneca', 1.0)
        # preferencias de cada agarre
        s = 0
        if 'n' in o:
            a = np.degrees(np.arccos(np.clip(B[2] @ uni(o['n']), -1, 1)))
            s += (pos(a - o.get('n_tol', 12)) / o.get('rig', 8)) ** 2
        if 'y' in o:
            a = np.degrees(np.arccos(np.clip(B[1] @ uni(o['y']), -1, 1)))
            s += (pos(a - o.get('y_tol', 12)) / o.get('rig', 8)) ** 2
        if 'rodea' in o:                                # las yemas dan la vuelta a la empuñadura
            s += sum((pos(Q[H.yemas[i][2], 0].mean() * o['rodea'] + 0.009) / 0.005) ** 2 for i in (1, 2, 3))
        if 'p' in o:
            s += ((pos(np.abs(p - o['p']) - np.array(o.get('p_tol', (0.012, 0.012, 0.012)))) / 0.004) ** 2).sum()
        jt = lambda i, k: H.al_arma((T[1 + i * 3 + k][0] @ (H.J[i][k] - H.o) + T[1 + i * 3 + k][1])[None], B, p)[0]
        tip = Q[H.yemas[4][2]].mean(0)
        if 'pulgar' in o:                               # hacia dónde apunta, de la segunda falange a la yema
            a = np.degrees(np.arccos(np.clip(uni(tip - jt(4, 1)) @ uni(o['pulgar']), -1, 1)))
            s += (pos(a - o.get('pulgar_tol', 14)) / 9) ** 2
        if 'pulgar_en' in o:
            s += (pos(np.linalg.norm(tip - o['pulgar_en']) - 0.004) / 0.005) ** 2
        if 'indice_en' in o:
            s += (pos(np.linalg.norm(Q[H.yemas[0][2]].mean(0) - o['indice_en']) - 0.002) / 0.003) ** 2
        if 'alto' in o:                                 # las yemas no asoman por encima
            s += sum((pos(Q[H.dedo[i], 1].max() - o['alto']) / 0.004) ** 2 for i in range(5))
        c['gusto'] = s
        t = sum(c.values())
        return (t, c, Q, B, p, G, ab) if det else t


def cma(f, x0, s0, rg, gen=700, pop=22, tol=1e-3):
    """CMA-ES de libro (Hansen 2016), con sigmas iniciales por variable."""
    n = len(x0)
    mu = pop // 2
    w = np.log(pop / 2 + 0.5) - np.log(np.arange(1, mu + 1))
    w /= w.sum()
    me = 1 / (w ** 2).sum()
    cc, cs = (4 + me / n) / (n + 4 + 2 * me / n), (me + 2) / (n + me + 5)
    c1 = 2 / ((n + 1.3) ** 2 + me)
    cm = min(1 - c1, 2 * (me - 2 + 1 / me) / ((n + 2) ** 2 + me))
    ds, en = 1 + 2 * max(0, np.sqrt((me - 1) / (n + 1)) - 1) + cs, np.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
    m, s, C, pc, ps = np.zeros(n), 1.0, np.eye(n), np.zeros(n), np.zeros(n)
    Bm, Dm = np.eye(n), np.ones(n)
    best = (f(x0), np.array(x0, float))
    u = best[0]
    for g in range(gen):
        if g % 6 == 0:
            Dm, Bm = np.linalg.eigh((C + C.T) / 2)
            Dm = np.sqrt(np.maximum(Dm, 1e-14))
        Z = rg.normal(size=(pop, n))
        Y = (Z * Dm) @ Bm.T
        X = m + s * Y
        F = np.array([f(x0 + a * s0) for a in X])
        k = np.argsort(F)
        if F[k[0]] < best[0]:
            best = (F[k[0]], x0 + X[k[0]] * s0)
        yw = w @ Y[k[:mu]]
        m = m + s * yw
        ps = (1 - cs) * ps + np.sqrt(cs * (2 - cs) * me) * (Bm @ ((Bm.T @ yw) / Dm))
        hs = np.linalg.norm(ps) / np.sqrt(1 - (1 - cs) ** (2 * (g + 1))) < (1.4 + 2 / (n + 1)) * en
        pc = (1 - cc) * pc + hs * np.sqrt(cc * (2 - cc) * me) * yw
        Yk = Y[k[:mu]]
        C = (1 - c1 - cm) * C + c1 * (np.outer(pc, pc) + (1 - hs) * cc * (2 - cc) * C) + cm * (Yk.T * w) @ Yk
        s *= np.exp((cs / ds) * (np.linalg.norm(ps) / en - 1))
        if g % 120 == 119:
            if u - best[0] < tol * max(1, best[0]):
                break
            u = best[0]
    return best


SIG = np.array([2.0] * 3 + [0.8] * 3 + [12.0, 14, 9] * 4 + [3.0] * 4 + [9, 9, 9, 7])
FLEX0 = [20, 45, 22] + [28, 52, 25] + [32, 54, 26] + [34, 54, 26]


def busca(H, campo, y, n, p, brazos, obj, rg, flex=FLEX0, pulgar=(0, 18, 20, 0), veces=5):
    """Varios tanteos cortos desde sitios algo distintos; se afinan los dos mejores."""
    f = Agarre(H, campo, base(y, n), p, brazos, obj)
    T = []
    for v in range(veces):
        x0 = np.concatenate([rg.normal(size=3) * 1.2 * (v > 0), rg.normal(size=3) * 0.4 * (v > 0), flex, np.zeros(4), pulgar])
        T.append(cma(f, x0, SIG, rg, gen=170, pop=16))
    T.sort(key=lambda t: t[0])
    T = [cma(f, x, SIG * 0.35, rg, gen=420, pop=20) for _, x in T[:2]]
    c, x = min(T, key=lambda t: t[0])
    print('  tanteos', [round(float(t[0]), 1) for t in T], flush=True)
    return f, cma(f, x, SIG * 0.12, rg, gen=160)


# ---------------------------------------------------------------------------------------------------------------- armas
# de dónde parte cada búsqueda y qué se quiere de ella (metros, ejes del arma)
BAJO = dict(y=(0.55, 0.12, -0.83), n=(0.42, 0.89, 0.18))  # guardamanos en la palma: por debajo y algo por la izquierda
IZDA = {
    'toro_ar': dict(**BAJO, z=-0.292, obj=dict(muneca=1.8, n=(0.55, 0.82, 0.12), n_tol=16, pulgar=(0.05, 0.22, -0.97), alto=0.104, p=(-0.004, 0.05, -0.292), p_tol=(0.012, 0.02, 0.012))),
    'halcon_sr': dict(**BAJO, z=-0.312, R=0.0085, obj=dict(muneca=1.5, n=(0.55, 0.82, 0.12), n_tol=16, pulgar=(0.05, 0.22, -0.97), alto=0.110, p=(-0.004, 0.036, -0.312), p_tol=(0.012, 0.02, 0.014))),
    'trueno_sg': dict(**BAJO, z=-0.392, obj=dict(muneca=1.8, n=(0.55, 0.82, 0.12), n_tol=16, pulgar=(0.05, 0.18, -0.97), alto=0.036, p=(-0.004, -0.014, -0.392), p_tol=(0.012, 0.02, 0.012))),
    'chispa_smg': dict(y=(0.5, 0.05, -0.86), n=(0.86, 0, 0.5), p=(-0.018, 0.004, -0.232), flex=[48, 66, 30] * 1 + [52, 68, 32] + [54, 68, 32] + [56, 66, 32], pulgar=(5, 25, 25, 0),
                       obj=dict(p=(-0.018, 0.0, -0.232), p_tol=(0.012, 0.016, 0.014), n=(0.86, 0.05, 0.5), n_tol=22, pulgar=(0.9, 0.1, -0.42), pulgar_tol=35)),
    'bravo_pistol': dict(y=(0.42, -0.30, -0.86), n=(0.88, 0.12, 0.42), p=(-0.03, -0.010, -0.014), flex=[52, 32, 14] + [50, 34, 16] + [50, 36, 18] + [48, 38, 18], pulgar=(-5, 14, 16, 0),
                         obj=dict(pulgar=(0.12, 0.12, -0.98), pulgar_tol=14, pulgar_en=(-0.0205, 0.030, -0.074), apoyo=0.2, toca_pulgar=(0, 0.4, 1.0))),
}
# la derecha en la empuñadura: horquilla alta, corazón-meñique cerrados alrededor, pulgar por la izquierda; el índice va aparte
DCHA = dict(
    toro_ar=dict(y=(0.18, -0.12, -0.976), n=(-0.952, -0.199, -0.196), p=(0.0133, 0.0022, 0.0348)),
    chispa_smg=dict(y=(0.18, -0.12, -0.976), n=(-0.946, -0.149, -0.26), p=(0.0103, -0.0104, 0.034)),
    trueno_sg=dict(y=(0.15, -0.28, -0.948), n=(-0.975, -0.073, -0.165), p=(0.0282, 0.0035, 0.0383)),
    halcon_sr=dict(y=(0.18, -0.12, -0.976), n=(-0.957, -0.157, -0.208), p=(0.013, -0.0307, 0.0367)),
    bravo_pistol=dict(y=(0.14, -0.04, -0.99), n=(-0.966, -0.189, -0.142), p=(0.0185, -0.001, 0.0265), p_tol=(0.008, 0.005, 0.008), pulgar_en=(-0.0225, 0.043, -0.036)))
# el cargador: palma por la izquierda, dedos por delante y pulgar por detrás o a lo largo
CARG = dict(y=(0.35, 0.40, -0.85), n=(0.90, -0.1, 0.42))
MAG = dict(toro_ar=(0, -0.105, -0.142), chispa_smg=(0, -0.085, -0.1), halcon_sr=(0, -0.03, -0.152), bravo_pistol=(0, -0.075, 0.008))


def ficha(f, x):
    """Lo que se guarda y lo que se mide de un agarre."""
    t, c, Q, B, p, G, ab = f(x, True)
    H = f.H
    red = lambda v, k=1: [round(float(a), k) for a in v]
    d = f.campo(Q)
    W = H.al_arma(np.zeros((1, 3)), B, p)[0]
    an = dict(zip(f.post, np.round(np.stack(muneca(B, W, f.brazos[0], f.brazos[1], H.lado)[:3], 1)).astype(int).tolist()))
    y = [min(float(np.sort(d[k[2]])[:max(3, len(k[2]) // 4)].mean()), 0.03) for k in H.yemas]
    med = dict(coste=round(float(t), 2), partes={k: round(float(v), 2) for k, v in c.items()}, dentro_mm=round(float(-min(d[H.piel].min(), 0)) * 1000, 2),
               yemas_mm=red(np.array(y) * 1000), palma_mm=round(float(np.sort(pos(d[H.zona]))[:len(H.zona) // 3].mean()) * 1000, 2), muneca=an,
               dedos=[red(g, 0) for g in (G[:4] + H.rep[:4])] + [red(G[4], 0)])
    return dict(y=red(B[1], 3), n=red(B[2], 3), p=red(p, 4)), dict(flex=[red(g) for g in G], abre=red(ab)), med, Q


def gatillo(V, F):
    """Localiza el gatillo: pieza delgada (|x| < 3,5 mm) delante de la empuñadura, dentro del guardamonte."""
    _, inv = np.unique(np.round(V * 20000).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    par = np.arange(inv.max() + 1)

    def raiz(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for f in inv[F]:
        r = raiz(f[0])
        par[raiz(f[1])] = r
        par[raiz(f[2])] = r
    lab = np.array([raiz(a) for a in inv])
    best = None
    for l in np.unique(lab):
        q = V[lab == l]
        mn, mx = q.min(0), q.max(0)
        c, e = (mn + mx) / 2, mx - mn
        if e[0] < 0.0075 and abs(c[0]) < 0.002 and 0.012 < e[1] < 0.045 and e[2] < 0.03 and -0.13 < c[2] < -0.02 and -0.03 < c[1] < 0.07:
            y = mn[1] + 0.35 * e[1]                     # la cara delantera a un tercio de la hoja
            k = q[np.abs(q[:, 1] - y) < 0.006]
            if best is None or e[1] > best[0]:
                best = (e[1], (0.0, float(y), float(k[:, 2].min() if len(k) else mn[2])))
    return np.array(best[1] if best else (0.001, 0.030, -0.068))


def resuelve(idn, M, D, R, manos):
    V, F = arma(idn)
    bvh = BVHTree.FromPolygons(V.tolist(), F.tolist())
    r = json.loads(json.dumps(R.get(idn, {})))
    r.setdefault('dedos', {})
    med = r.setdefault('medida', {})
    rg = np.random.default_rng(int(arg('--semilla', '7')))
    caja = lambda c, a=(0.10, 0.10, 0.14): (np.array(c) - a, np.array(c) + a)
    br = lambda l, sin=('recarga',): {k: v[l] for k, v in BRAZOS[idn].items() if l in v and k not in sin}
    vista = {}
    Hi, Hd = Mano(M, D, 0), Mano(M, D, 1)

    def guarda(nom, sitio, f, x):
        r[sitio], r['dedos'][nom], med[nom], vista[nom] = ficha(f, x)
        print(idn, nom, json.dumps(med[nom]), flush=True)
    if 'dcha' in manos or 'gatillo' in manos:
        A, gt = DCHA[idn], gatillo(V, F)
        campo = Campo(V, F, *caja((A['p'][0], A['p'][1] - 0.02, -0.02)))
        o = dict(suelto=1, n=A['n'], n_tol=14, y=A['y'], y_tol=10, rig=3.5, rodea=1, p=A['p'], p_tol=A.get('p_tol', (0.008, 0.010, 0.010)), dedo=(0, 1, 1, 1, 1), pulgar=(0.05, -0.2, -0.97), pulgar_tol=28, toca_pulgar=(0, 0.3, 0.8),
                 indice_en=gt + (0.021, 0.018, -0.006), muneca=0.6)
        if 'pulgar_en' in A:
            o['pulgar_en'] = A['pulgar_en']
        if 'dcha' in manos:
            f, (c, x) = busca(Hd, campo, A['y'], A['n'], A['p'], br('dcha'), o, rg, [10, 15, 8] + [46, 66, 32] + [48, 68, 34] + [50, 68, 34], (0, 20, 22, 0))
            guarda('empuna', 'dcha', f, x)
        else:                                           # la mano ya está puesta: se parte de lo guardado
            S, G = r['dcha'], r['dedos']['gatillo']
            f = Agarre(Hd, campo, base(S['y'], S['n']), np.array(S['p']), br('dcha'), o)
            x = np.concatenate([np.zeros(6), np.array(G['flex'][:4]).ravel(), G['abre'][:4], G['flex'][4], [G['abre'][4]]])
        # con el dedo en el gatillo solo cambia el índice
        g = Agarre(Hd, campo, f.B0, f.p0, br('dcha'), dict(o, indice_en=gt + (0.002, 0, -0.0015)))
        k = [6, 7, 8, 18]

        def solo(z):
            q = x.copy()
            q[k] = z
            return g(q)
        c, z = min((cma(solo, x[k] + d, SIG[k] * 0.6, rg, gen=160, pop=10) for d in (np.zeros(4), np.array([12.0, 25, 10, 0]))), key=lambda t: t[0])
        q = x.copy()
        q[k] = z
        guarda('gatillo', 'dcha', g, q)
    if 'izda' in manos:
        A = IZDA[idn]
        if 'p' in A:
            p = np.array(A['p'])
        else:                                           # la palma, tocando el guardamanos por debajo
            h = bvh.ray_cast(Vector((-0.004, -0.12, A['z'])), Vector((0, 1, 0)), 0.3)
            p = np.array((-0.004, h[0].y - 0.002, A['z']))
        campo = Campo(V, F, *caja(p), R=A.get('R', 0.005))  # R: radio que ya no cabe por las ranuras
        if idn == 'bravo_pistol':                       # la izquierda abraza a la derecha
            q = Hd.al_arma(Hd.pose(r['dedos']['empuna']['flex'], r['dedos']['empuna']['abre'])[0], base(r['dcha']['y'], r['dcha']['n']), np.array(r['dcha']['p']))
            campo = Union(campo, Campo(*tapa(q, Hd.F), *caja(p)))
        f, (c, x) = busca(Hi, campo, A['y'], A['n'], p, br('izda'), A['obj'], rg, A.get('flex', FLEX0), A.get('pulgar', (0, 18, 20, 0)))
        guarda('guarda', 'izda', f, x)
    if 'cargador' in manos and idn in MAG:
        m = np.array(MAG[idn], float)
        campo = Campo(V, F, *caja(m))
        o = dict(n=CARG['n'], n_tol=30, p=m + (-0.018, 0, 0), p_tol=(0.014, 0.012, 0.022), toca_pulgar=(0, 0.3, 0.9))
        f, (c, x) = busca(Hi, campo, CARG['y'], CARG['n'], m + (-0.022, 0, 0), br('izda', [k for k in BRAZOS[idn] if k != 'recarga']), o, rg, [36, 50, 24] + [40, 54, 26] + [42, 54, 28] + [44, 54, 28], (0, 20, 20, 0))
        guarda('cargador', 'cargador', f, x)
    return r, vista, (V, F, Hi, Hd)


if __name__ == '__main__':
    out = arg('--out', '/tmp/bdb_cabezas')
    os.makedirs(out, exist_ok=True)
    if arg('--brazos'):
        BRAZOS.update(json.load(open(arg('--brazos'))))
    t0 = time.time()
    D = HB.Data(faces={})
    M = MA.Manos(D, tipos=('entero',))
    ruta = os.path.join(out, 'agarres.json')
    for idn in (arg('--armas') or ','.join(IZDA)).split(','):
        R = json.load(open(ruta)) if os.path.exists(ruta) else {}
        r, vista, (V, F, Hi, Hd) = resuelve(idn, M, D, R, arg('--manos', 'dcha,izda,cargador').split(','))
        R = json.load(open(ruta)) if os.path.exists(ruta) else {}
        R[idn] = r
        json.dump(R, open(ruta + '.tmp~', 'w'), indent=1)
        os.replace(ruta + '.tmp~', ruta)
        W = lambda Q: np.stack([Q[:, 2], -Q[:, 0], Q[:, 1]], 1)
        for k, Q in vista.items():
            np.savez(os.path.join(out, f'ag_{idn}_{k}.npz'), co_a=W(V), f_a=F, co_pelo0=W(Q), f_pelo0=(Hd if k in ('empuna', 'gatillo') else Hi).F)
        print(idn, round(time.time() - t0, 1), 's', flush=True)
