"""Formas comunes de los objetos del barrio, sobre costa_veh.solidos. Ejes de Blender: frente en −Y, Z arriba, metros.

Materiales de cada trozo: comun (atlas mp_barrio, con oclusión), chapa y obra (teñidos por la instancia), glass (cristal mojado) y los de los
coches ya publicados: coches (atlas mp_coches), cab_paint y cab_glass (hojas mp_furgones_*).
"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from costa_veh import solidos as S
from costa_veh.malla import Malla, mr, mt, unit

from . import plan as A

F, L, E = A.franja, A.liso, A.encaja
pi = np.pi
HOJAS = ('comun', 'chapa', 'obra', 'glass')


def azar(*q):
    return np.random.default_rng([sum(ord(c) * (i + 1) for i, c in enumerate(str(x))) for x in q])


def mat_de(que, mat):
    return mat


def caja(dim, c=(0, 0, 0), que=None, mat='comun', r=.008, et='', sin=(), nivel=0):
    """caja de canto matado (44 triángulos) o, de lejos, de 12."""
    d = np.maximum(np.asarray(dim, float), 1e-4)
    M = S.caja(d, r, que, mat=mat, et=et, sin=sin) if nivel == 0 and r > 0 else caja12(d, que, mat, et, sin)
    return M.mueve(mt(*c))


def caja12(dim, que, mat='comun', et='', sin=()):
    h = np.asarray(dim, float) / 2
    P, N, T = [], [], []
    for e in range(3):
        for sg in (-1, 1):
            if '-+'[(sg + 1) // 2] + 'xyz'[e] in sin:
                continue
            a, b = (e + 1) % 3, (e + 2) % 3
            n = len(P)
            for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = np.zeros(3)
                p[e], p[a], p[b] = sg * h[e], sa * h[a], sb * h[b]
                P.append(p)
                N.append(np.eye(3)[e] * sg)
            T += [(n, n + 1, n + 2), (n, n + 2, n + 3)] if sg > 0 else [(n, n + 2, n + 1), (n, n + 3, n + 2)]
    return S.pieza(np.array(P), np.array(N), T, que, mat=mat, et=et)


def tubo(pts, r, n=8, que=None, mat='comun', et='', tapa=False, arriba=(0, 0, 1), cierra=False, region=None, k=1.0, v=(0.1, .9)):
    """tubo con su UV: U a lo largo (franja) y V alrededor."""
    C = np.asarray(pts, float)
    t = C[-1] - C[0]
    if abs(unit(t) @ unit(np.asarray(arriba, float))) > .95:
        arriba = (1, .13, 0) if abs(unit(t)[0]) < .9 else (0, .2, 1)
    if region is None:
        return S.tubo(C, r, n, que, mat=mat, et=et, tapa=tapa, arriba=arriba, cierra=cierra)
    L_, H = A.TAM[A.DE[region]]
    x, y, w, h = A.R[A.DE[region]][region]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    M = S.tubo(C, r, n, A.liso('negro'), mat=mat, et=et, tapa=False, arriba=arriba, cierra=cierra)
    q = M.tr[0]
    m = n                                                            # una columna más para cerrar la costura
    k_ = len(C)
    P, N = q['P'].reshape(k_, m, 3), q['N'].reshape(k_, m, 3)
    P, N = np.concatenate([P, P[:, :1]], 1), np.concatenate([N, N[:, :1]], 1)
    du = azar('tubo', round(float(C[0].sum()) * 97)).random()
    U = np.stack([np.repeat((du + s * k * A.PXM / L_)[:, None], m + 1, 1), np.repeat(((y + 2 + (v[0] + (v[1] - v[0]) * np.linspace(0, 1, m + 1)) * (h - 4)) / H)[None], k_, 0)], -1)
    i = np.arange(k_ * (m + 1)).reshape(k_, m + 1)
    a, b, c, d = i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]
    T = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    R = S.pieza(P.reshape(-1, 3), N.reshape(-1, 3), T, lambda p, n_: U.reshape(-1, 2), mat=mat, et=et)
    if tapa:
        tg = unit(np.gradient(C, axis=0))
        for j, sg in ((0, -1), (-1, 1)):
            Q = P[j, :m]
            R.suma(S.pieza(Q, np.broadcast_to(tg[j] * sg, Q.shape), [(0, e, e + 1) for e in range(1, m - 1)], F(region) if que is None else que, mat=mat, et=et))
    return R


def torno(perfil, seg, que=None, mat='comun', et='', region=None, vueltas=None, a0=0., a1=360., v=(0., 1.), fuera=True, arco=None):
    """revolución alrededor de Z. perfil [(r, z)], de abajo arriba; None separa tramos de canto vivo.
    region: la U da `vueltas` a la franja y la V sube con el perfil."""
    M = Malla()
    tr, act = [], []
    for p in list(perfil) + [None]:
        if p is None:
            if len(act) > 1:
                tr.append(np.array(act, float))
            act = []
        else:
            act.append(p)
    largo = sum(np.hypot(*np.diff(q, axis=0).T).sum() for q in tr)
    s0, an = 0., np.radians(np.linspace(a0, a1, seg + 1))
    for q in tr:
        k = len(q)
        d = np.hypot(*np.diff(q, axis=0).T)
        s = (s0 + np.concatenate([[0], np.cumsum(d)]))
        s0 += d.sum()
        t = unit(np.gradient(q, axis=0)) if k > 2 else unit(np.repeat(np.diff(q, axis=0), 2, 0))
        n = np.stack([t[:, 1], -t[:, 0]], 1) * (1 if fuera else -1)
        c, e = np.cos(an)[:, None], np.sin(an)[:, None]
        P = np.stack([q[:, 0] * c, q[:, 0] * e, np.broadcast_to(q[:, 1], (seg + 1, k))], -1)
        N = np.stack([n[:, 0] * c, n[:, 0] * e, np.broadcast_to(n[:, 1], (seg + 1, k))], -1)
        i = np.arange((seg + 1) * k).reshape(seg + 1, k)
        a, b, c_, d_ = i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]
        T = np.concatenate([np.stack([a, b, c_], -1).reshape(-1, 3), np.stack([a, c_, d_], -1).reshape(-1, 3)])
        P, N = P.reshape(-1, 3), N.reshape(-1, 3)
        ar = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
        T = T[ar > 1e-10]
        if region is None:
            M.suma(S.pieza(P, N, T, que, mat=mat, et=et))
        else:
            L_, H = A.TAM[A.DE[region]]
            x, y, w, h = A.R[A.DE[region]][region]
            vu = vueltas if vueltas is not None else max(.02, 2 * pi * q[:, 0].max() * A.PXM / L_)
            f = (v[0] + (v[1] - v[0]) * s / largo) if arco is None else np.clip(s * A.PXM / h, 0, 1)
            U = np.stack([np.repeat((x + np.linspace(0, 1, seg + 1) * vu * w)[:, None] / L_, k, 1), np.repeat(((y + 2 + (1 - f) * (h - 4)) / H)[None], seg + 1, 0)], -1).reshape(-1, 2)
            M.suma(S.pieza(P, N, T, lambda p, n_, U=U: U, mat=mat, et=et))
    return M


def rejilla(f, nu, nv, que, mat='comun', et='', fuera=None, doble=False, grueso=0.0):
    """superficie f(u, v) → (n, 3); que(u, v, P) → UV si es función de tres, o por proyección. doble: también el revés."""
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij')
    u, v = u.ravel(), v.ravel()
    e = 1e-3
    P = f(u, v)
    N = unit(np.cross(f(np.minimum(u + e, 1), v) - f(np.maximum(u - e, 0), v), f(u, np.minimum(v + e, 1)) - f(u, np.maximum(v - e, 0))))
    if fuera is not None and (N * np.asarray(fuera, float)).sum(1).mean() < 0:
        N = -N
    i = np.arange((nu + 1) * (nv + 1)).reshape(nu + 1, nv + 1)
    a, b, c, d = i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]
    T = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    try:
        U = que(u, v, P)
        q = lambda p, n: U                                                 # noqa: E731
    except TypeError:
        q = que
    M = S.pieza(P, N, T, q, mat=mat, et=et)
    if doble:
        M.suma(S.pieza(P - N * grueso, -N, T, q, mat=mat, et=et))
    return M


def lamina(pts, que, normal, mat='comun', et=''):
    return S.lamina(pts, que, normal=normal, mat=mat, et=et)


def hojas(n, sitio, semilla=3, tam=(.035, .075), que=('hoja_parda', 'hoja_ocre', 'hoja_parda', 'hoja_verde', 'pinocha')):
    """hojas mojadas pegadas a la chapa: rombos abombados de cuatro triángulos. sitio(r) → (punto, normal)."""
    r, M = azar('hojas', semilla), Malla()
    for i in range(n):
        p, nn = sitio(r)
        nn = unit(np.asarray(nn, float))
        a = unit(np.cross(nn, r.normal(size=3)))
        b = np.cross(nn, a)
        q = que[r.integers(len(que))]
        l_ = r.uniform(*tam) * (1.35 if q == 'pinocha' else 1)
        w = l_ * (.06 if q == 'pinocha' else r.uniform(.30, .48))
        p = np.asarray(p, float) + nn * .0025
        t_ = np.array([(-.5, 0), (-.30, .36), (.06, .50), (.34, .26), (.55, .02), (.30, -.30), (-.02, -.48), (-.34, -.30)])
        cur = r.uniform(.05, .22) * l_
        Q = np.array([p + a * l_ * u + b * w * v_ + nn * (.001 + cur * max(0, u) ** 2 * 2 + .006 * abs(v_)) for u, v_ in t_] + [p + nn * .002])
        M.suma(S.pieza(Q, np.broadcast_to(nn, Q.shape), [(k, (k + 1) % 8, 8) for k in range(8)], A.liso(q), et='hoja'))
    return M


def deforma(M, f, h=1e-4, cual=None):
    for t in M.tr:
        if cual and t['mat'] not in cual:
            continue
        P, N = t['P'], t['N']
        J = np.stack([(f(P + np.eye(3)[i] * h) - f(P - np.eye(3)[i] * h)) / (2 * h) for i in range(3)], 2)
        n = np.linalg.solve(np.transpose(J, (0, 2, 1)), N[:, :, None])[:, :, 0]
        t['P'], t['N'] = f(P), unit(n)
    return M


def de_coches(M, paint='cab_paint', glass='cab_glass'):
    """los trozos que vienen de costa_veh, con sus materiales de siempre."""
    for t in M.tr:
        t['mat'] = {'comun': 'coches', 'paint': paint, 'glass': glass}.get(t['mat'], t['mat'])
    return M


SIN_SOMBRA = {'hoja', 'menudo'}


def oclusion(M, rayos=20, alcance=1.5, suelo=.55, semilla=3):
    """parte de cielo que ve cada vértice del atlas común. El cristal no tapa."""
    P, T, off = [], [], 0
    for t in M.tr:
        if 'glass' in t['mat'] or t['et'] in SIN_SOMBRA:
            continue
        P.append(t['P']); T.append(t['T'] + off); off += len(t['P'])                                   # noqa: E702
    bvh = BVHTree.FromPolygons([Vector(p) for p in np.concatenate(P)], [tuple(int(i) for i in f) for f in np.concatenate(T)])
    rng = np.random.default_rng(semilla)
    k = np.arange(rayos) + .5
    r, a = np.sqrt(k / rayos), k * 2.399963
    D = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)], 1)
    for t in M.tr:
        if t['mat'] not in ('comun', 'coches', 'cab_paint'):
            continue
        N = t['N']
        h = np.where(np.abs(N[:, 2:3]) < .9, np.array([[0, 0, 1.]]), np.array([[1., 0, 0]]))
        X = unit(np.cross(h, N))
        Y = np.cross(N, X)
        out, vistos = np.empty(len(N)), {}
        for i in range(len(N)):
            cl = (tuple(np.round(t['P'][i], 3)), tuple(np.round(N[i], 1)))
            if cl in vistos:
                out[i] = vistos[cl]
                continue
            g = rng.random() * 6.283
            c, s = np.cos(g), np.sin(g)
            d = (D[:, :1] * c - D[:, 1:2] * s) * X[i] + (D[:, :1] * s + D[:, 1:2] * c) * Y[i] + D[:, 2:] * N[i]
            o = t['P'][i] + N[i] * .005
            v = 0.
            for q in d:
                hit = bvh.ray_cast(o, q, alcance)
                if hit[0] is None:
                    v += 1. if q[2] > -.02 or o[2] / max(-q[2], 1e-3) > alcance else suelo + (1 - suelo) * min(1, o[2] / .9)
                else:
                    v += .35 * (hit[3] / alcance) ** 1.5
            out[i] = vistos[cl] = v / rayos
        t['ao'] = np.clip(t['ao'] * out, .55 if t['et'] == 'raiz' else .02, 1) ** .9
        if t['mat'] == 'cab_paint':
            from costa_veh.monta import sin_motas
            t['ao'] = sin_motas(t['T'], t['ao'])
    return M


# ------------------------------------------------------------------------------------------------ colisión: cajas y prismas convexos
class Col:
    def __init__(self):
        self.P, self.T, self.n = [], [], 0

    def mete(self, P, T):
        self.P.append(np.asarray(P, float)); self.T.append(np.asarray(T, int) + self.n); self.n += len(P)   # noqa: E702
        return self

    def caja(self, a, b, giro=0.0, c=None):
        """de la esquina a a la b; giro en planta (grados) alrededor de c."""
        a, b = np.minimum(a, b), np.maximum(a, b)
        P = np.array([[(a, b)[i][0], (a, b)[j][1], (a, b)[k][2]] for k in (0, 1) for i, j in ((0, 0), (1, 0), (1, 1), (0, 1))], float)
        if giro:
            c = (np.asarray(a) + b) / 2 if c is None else np.asarray(c, float)
            P = (P - c) @ mr('z', giro)[:3, :3].T + c
        return self.prisma_(P)

    def prisma_(self, P):
        n = len(P) // 2
        T = [(0, i + 1, i) for i in range(1, n - 1)] + [(n, n + i, n + i + 1) for i in range(1, n - 1)]
        for i in range(n):
            j = (i + 1) % n
            T += [(i, j, n + j), (i, n + j, n + i)]
        return self.mete(P, T)

    def prisma(self, planta, z0, z1):
        """planta (x, y) en sentido antihorario."""
        q = np.asarray(planta, float)
        x, y = q.T
        if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() < 0:
            q = q[::-1]
        return self.prisma_(np.concatenate([np.c_[q, np.full(len(q), z0)], np.c_[q, np.full(len(q), z1)]]))

    def cilindro(self, c, r, z0, z1, n=10, r1=None):
        a = np.arange(n) * 2 * pi / n
        q = np.stack([np.cos(a), np.sin(a)], 1)
        return self.prisma_(np.concatenate([np.c_[q * r + c, np.full(n, z0)], np.c_[q * (r1 or r) + c, np.full(n, z1)]]))

    def palo(self, p, q, r):
        """barra inclinada de sección cuadrada."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        t = unit(q - p)
        a = unit(np.cross(t, (0, 0, 1) if abs(t[2]) < .9 else (1, 0, 0)))
        b = np.cross(t, a)
        P = np.array([o + a * s * r + b * u * r for o in (p, q) for s, u in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        return self.prisma_(P)

    def perfil(self, yz, x0, x1):
        """polígono convexo (y, z) de lado a lado."""
        q = np.asarray(yz, float)
        y, z = q.T
        if (y * np.roll(z, -1) - np.roll(y, -1) * z).sum() < 0:
            q = q[::-1]
        return self.prisma_(np.concatenate([np.c_[np.full(len(q), x0), q], np.c_[np.full(len(q), x1), q]]))

    def saca(self):
        return np.concatenate(self.P), np.concatenate(self.T)
