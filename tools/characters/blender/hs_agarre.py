# Battle de Barrio - poses de agarre por arma (ronda 3): cierra los dedos hasta tocar de verdad la empuñadura, el guardamanos y el cargador.
#   blender -b --factory-startup -P tools/characters/blender/hs_agarre.py -- --out DIR [--armas toro_ar,…] [--ver]
# Entrada: public/assets/weapons/tp/*_tp.glb y la mano de hs_manos.py. Salida: DIR/agarres.json, en el formato de
# src/ai/character/motion/armas3p.js (y = muñeca→nudillos, n = hacia dónde mira la palma, p = punto de la palma, en ejes del arma;
# dedos [índice, corazón, anular, meñique, pulgar] × [nudillo, medio, punta] en grados alrededor de X local, y `abre` alrededor de Z local).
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
HOLGURA = 0.0008                                        # el guante apoya: se da por tocado a menos de esto (m)


def arg(n, d=None):
    return ARGS[ARGS.index(n) + 1] if n in ARGS else d


def rot(eje, a):
    x, y, z = eje
    c, s = np.cos(a), np.sin(a)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * K + (1 - c) * (K @ K)


class Mano:
    """Mano de la malla del juego en ejes anatómicos: x = y × n…, con cinemática directa. lado 1 = derecha."""

    def __init__(self, M, D, lado, tipo='entero'):
        m = M.malla(tipo)
        E = np.array([-1.0, 1, 1]) if lado else np.ones(3)
        self.lado = lado
        self.P = m['P'] * E
        self.N = m['N'] * E
        self.F = m['F'][:, [0, 2, 1]] if lado else m['F']
        J = {b: (np.array(D.J[b + '_l'][0]) * E, np.array(D.J[b + '_l'][1]) * E, D.J[b + '_l'][2]) for b in
             ['hand'] + [f'{d}_0{k}' for d in DED for k in (1, 2, 3)]}
        # ejes locales de cada falange (Blender) → en la derecha son los del hueso derecho
        Jr = lambda b: MA.mat_hueso(np.array(D.J[b + ('_r' if lado else '_l')][0]), np.array(D.J[b + ('_r' if lado else '_l')][1]), D.J[b + ('_r' if lado else '_l')][2])
        self.o = np.array(D.J['hand' + ('_r' if lado else '_l')][0])
        h = lambda b: np.array(D.J[b + ('_r' if lado else '_l')][0])
        y = h('middle_01') - self.o
        y /= np.linalg.norm(y)
        x = (h('index_01') - h('pinky_01')) * (1 if lado else -1)
        n = np.cross(x, y)
        n /= np.linalg.norm(n)
        x = np.cross(y, n)
        self.A = np.stack([x, y, n])                    # filas: ejes anatómicos en el modelo
        self.J = [[h(f'{d}_0{k}') for k in (1, 2, 3)] for d in DED]
        self.X = [[Jr(f'{d}_0{k}')[0] for k in (1, 2, 3)] for d in DED]
        self.Z = [[Jr(f'{d}_0{k}')[2] for k in (1, 2, 3)] for d in DED]
        s = '_l'
        W = m['W']
        self.w = np.zeros((len(self.P), 16))
        for i, d in enumerate(DED):
            for k in (1, 2, 3):
                self.w[:, 1 + i * 3 + k - 1] = W[:, D.bidx[f'{d}_0{k}{s}']]
        self.w[:, 0] = 1 - self.w[:, 1:].sum(1)
        self.duenio = self.w.argmax(1)
        self.sel = [np.nonzero(self.w[:, j] > 0.01)[0] for j in range(16)]
        self.palma = y * 0.078 + n * 0.021
        # horquilla entre el pulgar y el índice: el vértice del valle (el más retrasado entre los dos nudillos)
        P0 = (self.P - self.o) @ self.A.T
        a, b = (self.J[0][0] - self.o) @ self.A.T, (self.J[4][1] - self.o) @ self.A.T
        q = a * 0.42 + b * 0.58
        self.horquilla = int(np.argmin(((P0 - q) ** 2).sum(1) + 1e3 * (self.duenio == 0) * 0))

    def pose(self, dedos, abre=(0, 0, 0, 0, 0)):
        """Vértices y normales en ejes del modelo (origen en la muñeca) con los giros dados (grados)."""
        T = [(np.eye(3), np.zeros(3))]
        for i in range(5):
            R, t = np.eye(3), np.zeros(3)
            for k in range(3):
                # q = reposo · giroZ(abre) · giroX(flexión): en el modelo, alrededor de los ejes de reposo por la cabeza del hueso
                Q = rot(self.X[i][k], np.radians(dedos[i][k]))
                if k == 0 and abre[i]:
                    Q = rot(self.Z[i][k], np.radians(abre[i])) @ Q
                c = self.J[i][k] - self.o
                t = t + R @ (c - Q @ c)
                R = R @ Q
                T.append((R, t))
        P0 = self.P - self.o
        P = np.zeros_like(P0)
        for j, (R, t) in enumerate(T):
            s = self.sel[j]
            P[s] += self.w[s, j:j + 1] * (P0[s] @ R.T + t)
        return P, None, T

    def al_arma(self, P, y, n, p, vec=False):
        y = np.array(y, float) / np.linalg.norm(y)
        x = np.cross(y, np.array(n, float))
        x /= np.linalg.norm(x)
        n = np.cross(x, y)
        B = np.stack([x, y, n])                         # filas: ejes anatómicos en el arma
        R = B.T @ self.A                                # modelo → arma
        if vec:
            return P @ R.T
        return (P - self.palma) @ R.T + np.array(p)


def arma(idn):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAIZ, 'public/assets/weapons/tp', idn + '_tp.glb'))
    V, F, b = [], [], 0
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        me = o.data
        me.calc_loop_triangles()
        P = np.array([o.matrix_world @ v.co for v in me.vertices])
        P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)   # Blender → glTF (arma: -Z boca)
        V.append(P)
        F.append(np.array([t.vertices[:] for t in me.loop_triangles]) + b)
        b += len(P)
    V, F = np.concatenate(V), np.concatenate(F)
    return V, F, BVHTree.FromPolygons(V.tolist(), F.tolist())


class Campo:
    """Distancia con signo al arma en una rejilla de 3 mm. Dentro = paridad de cortes por columnas en los tres ejes (mayoría): no depende
    de hacia dónde miren las normales de la malla reducida."""

    def __init__(self, bvh, V, lo, hi, h=0.003):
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
                    # un pelo fuera de la rejilla para no dar en aristas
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
        self.d = np.where(voto >= 2, -1, 1) * d.reshape(n)
        self.n = n

    def __call__(self, P):
        q = np.clip((P - self.lo) / self.h, 0, self.n - 1.001)
        i = q.astype(int)
        f = q - i
        o = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2])
                    o = o + w * self.d[i[:, 0] + a, i[:, 1] + b, i[:, 2] + c]
        fuera = np.linalg.norm(P - np.clip(P, self.lo, self.lo + self.h * (self.n - 1)), axis=1)
        return o + fuera


def dist(campo, P, tope=0.03):
    return np.minimum(campo(P), tope)


CIERRE = dict(indice=(1.0, 1.05, 0.55), otros=(0.85, 1.10, 0.62), pulgar=(0.30, 0.9, 0.9))
TOPE = [(82, 100, 60), (85, 102, 62), (85, 102, 62), (85, 102, 62), (32, 55, 65)]


def cierra(H, bvh, y, n, p, abre, dedos=range(5), paso=5.0, hol=0.0015):
    """Cierre rápido (para elegir la colocación): dedos en gancho que giran por el nudillo hasta tocar y luego cierran las puntas."""
    G = [[-12, 42, 24] for _ in range(4)] + [[0, 10, 10]]
    for fase in (0, 1, 2):
        act = set(dedos)
        for it in range(26):
            if not act:
                break
            for i in act:
                G[i][fase] += paso
            P, _, _ = H.pose(G, abre)
            Q = H.al_arma(P, y, n, p)
            for i in list(act):
                m = (H.duenio >= 1 + i * 3 + fase) & (H.duenio <= 3 + i * 3)
                if dist(bvh, Q[m], 0.012).min() < hol or G[i][fase] >= TOPE[i][fase]:
                    if dist(bvh, Q[m], 0.012).min() < -0.001:
                        G[i][fase] -= paso
                    act.discard(i)
    return G, None


def envuelve(H, bvh, y, n, p, G, abre, i, rg, n_it=260):
    """Ajuste fino de un dedo que rodea el arma: cada falange con su yema a ras, sin meterse, con flexiones naturales."""
    k = [np.nonzero(H.duenio == 1 + i * 3 + j)[0] for j in range(3)]
    pal = [q[((H.P[q] - H.J[i][j]) @ H.Z[i][j]) > np.quantile((H.P[q] - H.J[i][j]) @ H.Z[i][j], 0.6)] for j, q in enumerate(k)]
    kk = np.concatenate(k)
    x = np.array(list(G[i]) + [abre[i]], float)
    lo, hi = np.array([-15, 0, 0, -9.0]), np.array(list(TOPE[i]) + [9.0])

    def coste(x):
        g, a = [list(v) for v in G], list(abre)
        g[i], a[i] = list(x[:3]), x[3]
        P, _, _ = H.pose(g, a)
        Q = H.al_arma(P, y, n, p)
        c = sum(w * (np.clip(np.sort(dist(bvh, Q[q], 0.02))[:max(3, len(q) // 2)].mean() - 0.0012, 0, 1) / 0.002) ** 2 for w, q in zip((0.5, 0.9, 1.3), pal))
        d = dist(bvh, Q[kk], 0.012)
        c += 9e4 * (np.clip(-d - 0.0008, 0, 1) ** 2).sum()
        # las puntas doblan menos que el nudillo medio y la apertura es pequeña
        c += 0.8 * (max(0, x[2] - 0.8 * x[1] - 6) / 10) ** 2 + 0.05 * x[3] ** 2 + 0.4 * (max(0, 12 - x[1]) / 10) ** 2
        # sin cruzarse con los vecinos
        o = np.nonzero((H.duenio > 0) & ~np.isin(H.duenio, (1 + i * 3, 2 + i * 3, 3 + i * 3)) & (H.duenio < 13))[0][::3]
        if len(o):
            dd = np.linalg.norm(Q[kk][::3][:, None] - Q[o][None], axis=2).min()
            c += (max(0, 0.0022 - dd) / 0.0008) ** 2
        return c
    best = (coste(x), x)
    for it in range(n_it):
        s_ = 1.0 if it < n_it * 0.4 else 0.35 if it < n_it * 0.75 else 0.1
        z = np.clip(best[1] + rg.normal(size=4) * np.array([14, 18, 14, 3]) * s_, lo, hi)
        c = coste(z)
        if c < best[0]:
            best = (c, z)
    return best


def nota(H, bvh, y, n, p, G, abre, tang=None):
    """Coste de una colocación: penetración, hueco de la palma y yemas sin tocar."""
    P, N, _ = H.pose(G, abre)
    Q = H.al_arma(P, y, n, p)
    pal = np.nonzero(H.duenio == 0)[0]
    P0 = (H.P - H.o) @ H.A.T
    zona = pal[(P0[pal, 2] > 0.006) & (P0[pal, 1] > 0.02)]
    d = dist(bvh, Q[zona], 0.02)
    dt = dist(bvh, Q[pal], 0.03)
    pen = np.clip(-dt - 0.0015, 0, 1)
    hueco = np.sort(np.clip(d, 0, 0.02))[:max(8, len(d) // 3)].mean()
    c = 25000 * (pen ** 2).sum() + 300 * pen.max() + 120 * hueco
    if tang is not None:                                # la horquilla, arriba y pegada a la espalda de la empuñadura
        c += 0.22 * (((Q[H.horquilla] - tang) / np.array([0.006, 0.004, 0.004])) ** 2).sum()
    y_ = 0
    for i in range(1, 4):
        ii = np.nonzero((H.duenio == 3 + i * 3))[0]
        y_ += np.clip(dist(bvh, Q[ii], 0.02).min(), 0, 0.02)
    dd = dist(bvh, Q[H.duenio > 0], 0.012)
    c += 60 * y_ + 12000 * (np.clip(-dd - 0.002, 0, 1) ** 2).sum()
    return c


def ajusta(H, bvh, y, n, p, abre, rg, intentos=60, dp=0.010, da=12, dedos=(1, 2, 3), tang=None):
    """Búsqueda local de la colocación de la mano alrededor de la inicial."""
    y, n, p = (np.array(v, float) for v in (y, n, p))
    y /= np.linalg.norm(y)
    mejor = None
    act = (y, n, p)
    if tang is not None:                                # arranque: la horquilla ya en su sitio
        P, _, _ = H.pose([[0, 0, 0]] * 5)
        p = p + (tang - H.al_arma(P, y, n, p)[H.horquilla])
        act = (y, n, p)
    for it in range(intentos):
        s = 1.0 if it < intentos * 0.4 else 0.45 if it < intentos * 0.75 else 0.2
        if it == 0:
            yy, nn, pp = act
        else:
            R = rot((lambda v: v / np.linalg.norm(v))(rg.normal(size=3)), np.radians(rg.normal() * da * s * 0.6))
            yy, nn, pp = R @ act[0], R @ act[1], act[2] + rg.normal(size=3) * dp * s * np.array([0.5, 0.6, 0.6])
        G, _ = cierra(H, bvh, yy, nn, pp, abre, dedos, paso=8.0)
        c = nota(H, bvh, yy, nn, pp, G, abre, tang)
        # no alejarse sin motivo de la colocación de partida
        g = np.degrees(np.arccos(np.clip(yy @ y, -1, 1))) + 0.7 * np.degrees(np.arccos(np.clip(nn @ n / np.linalg.norm(nn) / np.linalg.norm(n), -1, 1)))
        c += 0.05 * (np.linalg.norm(pp - p) / dp) ** 2 + 1.6 * (g / 11.0) ** 2
        if mejor is None or c < mejor[0]:
            mejor = (c, yy, nn, pp)
            act = (yy, nn, pp)
    return mejor


def yema(H, i):
    """Vértices de la yema (cara de la palma de la falange de la punta)."""
    k = np.nonzero(H.duenio == 3 + i * 3)[0]
    c = (H.P[k] - H.J[i][2])
    pal = c @ H.Z[i][2]                                  # +Z local = hacia la palma
    lej = np.linalg.norm(c, axis=1)
    return k[(pal > np.quantile(pal, 0.65)) & (lej > np.quantile(lej, 0.35))]


def apunta(H, bvh, y, n, p, G, abre, i, meta, ini, rango, rg, n_it=260, toca=1.0, lado=None):
    """Busca flexiones y apertura del dedo i para llevar la yema a `meta` apoyando el dedo sin meterlo en el arma."""
    k = np.nonzero((H.duenio >= 1 + i * 3) & (H.duenio <= 3 + i * 3))[0]
    yi = yema(H, i)
    meta = np.array(meta, float)
    x = np.array(ini, float)                              # nudillo, medio, punta, apertura
    lo, hi = np.array(rango, float).T
    ref = x.copy()

    def coste(x, kp=1.0):
        g = [list(v) for v in G]
        g[i] = list(x[:3])
        a = list(abre)
        a[i] = x[3]
        P, N, _ = H.pose(g, a)
        Q = H.al_arma(P, y, n, p)
        c = (np.linalg.norm(Q[yi].mean(0) - meta) / 0.004) ** 2
        d = dist(bvh, Q[k], 0.012)
        c += kp * 60000 * (np.clip(-d - 0.0008, 0, 1) ** 2).sum() + toca * (np.clip(d.min(), 0, 0.012) / 0.0015) ** 2
        c += 0.5 * (((x - ref) / 30) ** 2).sum()
        if lado is not None:                                # sin pasar por dentro de los otros dedos
            o = np.nonzero((H.duenio > 0) & ~np.isin(H.duenio, (1 + i * 3, 2 + i * 3, 3 + i * 3)))[0][::2]
            dd = np.linalg.norm(Q[k][::2][:, None] - Q[o][None], axis=2).min()
            c += (max(0, 0.0035 - dd) / 0.001) ** 2
        return c
    # primero llega a la meta casi sin mirar los choques y luego se le exige cada vez más no meterse en el arma
    best = (1e9, x)
    for f, kp in ((0.25, 0.02), (0.25, 0.15), (0.5, 1.0)):
        best = (coste(best[1], kp), best[1])
        m = int(n_it * f)
        for it in range(m):
            s_ = 1.0 if it < m * 0.4 else 0.4 if it < m * 0.7 else 0.12
            z = np.clip(best[1] + rg.normal(size=4) * np.array([14, 16, 12, 7]) * s_, lo, hi)
            c = coste(z, kp)
            if c < best[0]:
                best = (c, z)
    return best


# colocación de partida (la del motor de movimiento, medida a ojo) y puntos del arma en metros, ejes del arma
_D = dict(y=[0.25, -0.3, -0.92], n=[-0.96, -0.07, -0.24], p=[0.019, -0.008, 0.014])
ARMAS = {
    'toro_ar': dict(dcha=_D, izda=dict(y=[0.34, -0.12, -0.93], n=[0.72, 0.69, 0.1], p=[-0.02, 0.059, -0.232]), gatillo=(0.001, 0.030, -0.068),
                    marco=(0.021, 0.050, -0.076), mag=[0, -0.105, -0.142]),
    'chispa_smg': dict(dcha=_D, izda=dict(y=[-0.22, -0.16, -0.96], n=[0.96, 0, -0.24], p=[-0.018, 0.002, -0.218]), gatillo=None, marco=None,
                       mag=[0, -0.085, -0.1]),
    'trueno_sg': dict(dcha=dict(y=[0.2, -0.42, -0.88], n=[-0.97, -0.05, -0.2], p=[0.019, -0.012, 0.02]),
                      izda=dict(y=[0.4, -0.05, -0.9], n=[0.5, 0.86, 0.15], p=[-0.013, -0.011, -0.41]), gatillo=None, marco=None, mag=None),
    'halcon_sr': dict(dcha=_D, izda=dict(y=[0.36, -0.1, -0.92], n=[0.55, 0.83, 0.1], p=[-0.015, 0.03, -0.27]), gatillo=None, marco=None,
                      mag=[0, -0.03, -0.152]),
    'bravo_pistol': dict(dcha=dict(y=[0.16, -0.12, -0.98], n=[-0.98, -0.05, -0.16], p=[0.016, -0.012, 0.012]),
                         izda=dict(y=[0.05, -0.42, -0.9], n=[0.97, 0.05, -0.1], p=[-0.036, -0.024, -0.012]), gatillo=None, marco=None,
                         mag=[0, -0.075, 0.008]),
}


def gatillo(V, F):
    """Localiza el gatillo: pieza delgada (|x| < 3,5 mm) delante de la empuñadura, dentro del guardamonte."""
    par = np.arange(len(V))
    key = np.round(V * 20000).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    par = np.arange(inv.max() + 1)

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for f in inv[F]:
        r = find(f[0])
        par[find(f[1])] = r
        par[find(f[2])] = r
    lab = np.array([find(a) for a in inv])
    best = None
    for l in np.unique(lab):
        q = V[lab == l]
        mn, mx = q.min(0), q.max(0)
        c = (mn + mx) / 2
        e = mx - mn
        if e[0] < 0.0075 and abs(c[0]) < 0.002 and 0.012 < e[1] < 0.045 and e[2] < 0.03 and -0.13 < c[2] < -0.02 and -0.03 < c[1] < 0.07:
            # la cara delantera a dos tercios de la hoja
            yy = mn[1] + 0.35 * e[1]
            s = q[np.abs(q[:, 1] - yy) < 0.006]
            z = s[:, 2].min() if len(s) else mn[2]
            if best is None or e[1] > best[0]:
                best = (e[1], (0.0, float(yy), float(z)))
    return best[1] if best else None


def resuelve(idn, M, D, rg):
    V, F, bvh0 = arma(idn)
    A = ARMAS[idn]
    res = {}
    gt = gatillo(V, F) or A['gatillo'] or (0.0, 0.030, -0.066)
    tang = None
    if idn != 'trueno_sg':                              # espalda de la empuñadura a la altura del gatillo: rayo desde atrás
        for dy in np.arange(0.010, -0.02, -0.002):
            h = bvh0.ray_cast(Vector((0.0, gt[1] + dy, 0.09)), Vector((0, 0, -1)), 0.12)
            if h[0] is not None and h[0].z < 0.045:
                tang = np.array(h[0]) + (0, -0.004, 0.0015)
                break
    t0 = time.time()
    cd = Campo(bvh0, V, np.array([-0.09, -0.12, -0.15]), np.array([0.09, 0.12, 0.10]))
    iz = np.array(A['izda']['p'])
    ci = Campo(bvh0, V, iz - (0.09, 0.09, 0.16), iz + (0.09, 0.11, 0.12))
    print('  gatillo', np.round(gt, 4), 'espalda', tang, 'campos', round(time.time() - t0, 1), 's', flush=True)
    red = lambda v, k=1: [round(float(a), k) for a in v]
    dd = lambda G, ab: dict(flex=[red(g) for g in G], abre=red(ab))
    info = dict(gt=red(gt, 4))

    def rodea(H, bvh, y, n, p, dedos):
        G, _ = cierra(H, bvh, y, n, p, [0] * 5, dedos, paso=4.0)
        ab = [0.0] * 5
        cs = []
        for i in dedos:
            c, x = envuelve(H, bvh, y, n, p, G, ab, i, rg)
            G[i], ab[i] = list(x[:3]), float(x[3])
            cs.append(round(c, 1))
        return G, ab, cs
    # ---------------- mano derecha
    H = Mano(M, D, 1)
    d = A['dcha']
    G0, _ = cierra(H, cd, d['y'], d['n'], d['p'], [0] * 5, (1, 2, 3))
    info['partida'] = nota(H, cd, d['y'], d['n'], d['p'], G0, [0] * 5, tang)
    c, y, n, p = min((ajusta(H, cd, d['y'], d['n'], d['p'], [0] * 5, rg, 260, da=18, tang=tang) for _ in range(2)), key=lambda t: t[0])
    G, abre, info['dedos'] = rodea(H, cd, y, n, p, (1, 2, 3))
    info['coste'] = c
    # pulgar: rodea la empuñadura por la izquierda, por encima del corazón
    mp = (-0.021, gt[1] - 0.008, gt[2] + 0.034)
    if idn == 'trueno_sg':                              # caña recta: el pulgar cruza por encima
        z = gt[2] + 0.052
        h = bvh0.ray_cast(Vector((-0.012, 0.12, z)), Vector((0, -1, 0)), 0.3)
        mp = tuple(np.array(h[0]) + (0, 0.001, 0)) if h[0] is not None else mp
    info['pulgar'], x = apunta(H, cd, y, n, p, G, abre, 4, mp, (10, 25, 20, 0), ((-25, 40), (0, 60), (0, 70), (-35, 35)), rg, 420, 1.0, lado=1)
    G[4], abre[4] = list(x[:3]), float(x[3])
    # índice estirado sobre el armazón, fuera del guardamonte
    rn = ((-20, 60), (0, 70), (0, 45), (-25, 25))
    info['indice'], xi = apunta(H, cd, y, n, p, G, abre, 0, (0.021, gt[1] + 0.018, gt[2] - 0.006), (8, 12, 6, 0), rn, rg, 600, 1.0)
    info['gatillo'], xt = apunta(H, cd, y, n, p, G, abre, 0, (gt[0] + 0.001, gt[1], gt[2] - 0.0015), (30, 40, 20, 0), rn, rg, 900, 0.0)
    G1, a1 = [list(xi[:3])] + G[1:], [float(xi[3])] + abre[1:]
    G2, a2 = [list(xt[:3])] + G[1:], [float(xt[3])] + abre[1:]
    res['dcha'] = dict(y=red(y, 3), n=red(n, 3), p=red(p, 4))
    res['dedos'] = dict(empuna=dd(G1, a1), gatillo=dd(G2, a2))
    # ---------------- mano izquierda: guardamanos y cargador
    H2 = Mano(M, D, 0)

    def izquierda(y0, n0, p0, nom, da, av):
        nonlocal ci
        c, y, n, p = min((ajusta(H2, ci, y0, n0, p0, [0] * 5, rg, 200, da=da, dedos=(0, 1, 2, 3)) for _ in range(2)), key=lambda t: t[0])
        G, ab, cs = rodea(H2, ci, y, n, p, (0, 1, 2, 3))
        base = H2.al_arma(H2.J[4][1][None] - H2.o, y, n, p)[0]
        h = bvh0.find_nearest(base + np.array(av), 0.12)
        mt = np.array(h[0]) if h[0] is not None else base + np.array(av)
        cg, x = apunta(H2, ci, y, n, p, G, ab, 4, mt, (5, 12, 10, 0), ((-25, 40), (0, 60), (0, 65), (-35, 35)), rg, 380, 1.0, lado=1)
        G[4], ab[4] = list(x[:3]), float(x[3])
        info[nom] = (round(float(c), 2), cs, round(float(cg), 1))
        res['dedos'][nom] = dd(G, ab)
        return dict(y=red(y, 3), n=red(n, 3), p=red(p, 4))
    d = dict(A['izda'])
    if idn in ('toro_ar', 'trueno_sg', 'halcon_sr'):    # guardamanos sobre la palma: los dedos suben por la derecha y el pulgar por la izquierda
        z = d['p'][2]
        h = bvh0.ray_cast(Vector((-0.004, -0.12, z)), Vector((0, 1, 0)), 0.3)
        d = dict(y=[0.56, 0.02, -0.83], n=[0.30, 0.93, 0.22], p=[-0.004, (h[0].y if h[0] is not None else d['p'][1]) - 0.001, z])
    if idn == 'bravo_pistol':                           # la izquierda abraza a la derecha: los dedos ya colocados también son obstáculo
        P, _, _ = H.pose(G1, a1)
        Q = H.al_arma(P, y, n, p)
        V2 = np.concatenate([V, Q])
        ci = Campo(BVHTree.FromPolygons(V2.tolist(), np.concatenate([F, H.F + len(V)]).tolist()), V2, iz - (0.09, 0.09, 0.16), iz + (0.09, 0.11, 0.12))
    res['izda'] = izquierda(d['y'], d['n'], d['p'], 'guarda', 12, (0.004, 0.026, -0.050))
    if A['mag']:
        m = np.array(A['mag'], float)
        ci = Campo(bvh0, V, m - (0.09, 0.10, 0.12), m + (0.09, 0.10, 0.12))
        res['cargador'] = izquierda((0.12, 0.42, -0.9), (0.98, 0.1, 0.16), m + (-0.018, 0, 0), 'cargador', 14, (0.012, 0.02, -0.02))
    return res, info, (V, F, cd, ci, bvh0)


def medida(H, bvh, C, dedos, abre):
    """Milímetros: penetración máxima y dedos que tocan (a menos de 1,5 mm)."""
    P, _, _ = H.pose(dedos, abre)
    Q = H.al_arma(P, C['y'], C['n'], C['p'])
    d = dist(bvh, Q, 0.02)
    toca = [bool(d[(H.duenio >= 1 + i * 3) & (H.duenio <= 3 + i * 3)].min() < 0.0015) for i in range(5)]
    return dict(dentro_mm=round(float(-min(d.min(), 0)) * 1000, 2), tocan=int(sum(toca)))


if __name__ == '__main__':
    out = arg('--out', '/tmp/bdb_cabezas')
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    D = HB.Data(faces={})
    M = MA.Manos(D, tipos=('entero',))
    ruta = os.path.join(out, 'agarres.json')
    R = json.load(open(ruta)) if os.path.exists(ruta) else {}
    for idn in (arg('--armas') or ','.join(ARMAS)).split(','):
        rg = np.random.default_rng(7)
        r, info, (V, F, cd, ci, bvh0) = resuelve(idn, M, D, rg)
        iz = np.array(r['izda']['p'])
        cg = Campo(bvh0, V, iz - (0.09, 0.09, 0.16), iz + (0.09, 0.11, 0.12))
        H, H2 = Mano(M, D, 1), Mano(M, D, 0)
        r['medida'] = {k: medida(H if k in ('empuna', 'gatillo') else H2, cd if k in ('empuna', 'gatillo') else cg if k == 'guarda' else ci, r['dcha'] if k in ('empuna', 'gatillo') else r['izda'] if k == 'guarda' else r['cargador'],
                                 v['flex'], v['abre']) for k, v in r['dedos'].items()}
        R[idn] = r
        print(idn, round(time.time() - t0, 1), {k: (round(float(v), 2) if isinstance(v, float) else v) for k, v in info.items()}, json.dumps(r['medida']), flush=True)
        json.dump(R, open(ruta + '.tmp~', 'w'), indent=1)
        os.replace(ruta + '.tmp~', ruta)
        # vista: arma + manos (z del arma a lo largo de x)
        W = lambda Q: np.stack([Q[:, 2], -Q[:, 0], Q[:, 1]], 1)
        for nom, l in (('empuna', (('empuna', 'dcha', H), ('guarda', 'izda', H2))), ('gatillo', (('gatillo', 'dcha', H),)),
                       ('cargador', (('cargador', 'cargador', H2),))):
            a = dict(co_a=W(V), f_a=F)
            for j, (ded, sit, h) in enumerate(l):
                if ded not in r['dedos']:
                    continue
                P, _, _ = h.pose(r['dedos'][ded]['flex'], r['dedos'][ded]['abre'])
                a[f'co_pelo{j}'], a[f'f_pelo{j}'] = W(h.al_arma(P, r[sit]['y'], r[sit]['n'], r[sit]['p'])), h.F
            np.savez(os.path.join(out, f'ag_{idn}_{nom}.npz'), **a)
