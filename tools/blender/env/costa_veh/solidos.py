"""Piezas elementales con pocos triángulos y normales de canto redondeado. Cada una devuelve una Malla."""
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from . import atlas_plan as A
from .malla import Malla, unit

EJES = np.eye(3)


def textura(P, N, T, que, dens=700.0):
    """UV por proyección sobre la cara dominante. que: nombre de muestra, región lisa, o función (P, N) -> UV.
    Devuelve (P, N, UV, T) con los vértices separados donde cambia la proyección."""
    if callable(que):
        return P, N, que(P, N), T
    if isinstance(que, list):                                  # [(cond(normal, centro) → máscara de triángulos, fuv(P) o región)]
        g = unit(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]))
        c = P[T].mean(1)
        libre = np.ones(len(T), bool)
        out, off = [], 0
        for cond, sub in que:
            m = libre & (cond(g, c) if cond else True)
            libre &= ~m
            if not m.any():
                continue
            q, inv = np.unique(T[m], return_inverse=True)
            a = textura(P[q], N[q], inv.reshape(-1, 3), (lambda P_, N_, f=sub: f(P_)) if callable(sub) else sub, dens)
            out.append((a[0], a[1], a[2], a[3] + off))
            off += len(a[0])
        return tuple(np.concatenate([o[i] for o in out]) for i in range(4))
    if que in A.MUESTRAS:
        return P, N, A.muestra(que, len(P)), T
    g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    eje = np.argmax(np.abs(g), axis=1)
    PP, NN, UU, TT, off = [], [], [], [], 0
    for e in range(3):
        t = T[eje == e]
        if not len(t):
            continue
        q, inv = np.unique(t, return_inverse=True)
        a, b = [(1, 2), (0, 2), (0, 1)][e]
        PP.append(P[q]); NN.append(N[q]); UU.append(A.metros(que, P[q, a], P[q, b], dens)); TT.append(inv.reshape(-1, 3) + off)
        off += len(q)
    return np.concatenate(PP), np.concatenate(NN), np.concatenate(UU), np.concatenate(TT)


def pieza(P, N, T, que, mat="comun", et="", ao=None, dens=700.0):
    P, N, T = np.asarray(P, float), unit(N), np.asarray(T, int)
    g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    mal = np.einsum("ij,ij->i", g, N[T].sum(1)) < 0
    T = T.copy()
    T[mal] = T[mal][:, ::-1]
    P, N, U, T = textura(P, N, T, que, dens)
    return Malla().mete(P, N, U, T, mat, et, ao)


def rejilla(f, nu, nv, que, cu=False, mat="comun", et="", fuera=None, dens=700.0):
    """Superficie f(u, v) → (n, 3), u y v de 0 a 1. cu: cerrada en u. fuera: punto interior o vector para orientar las normales."""
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
    u, v = u.ravel(), v.ravel()
    e = 1e-4
    P = f(u, v)
    N = np.cross(f(np.where(cu, u + e, np.minimum(u + e, 1)), v) - f(np.where(cu, u - e, np.maximum(u - e, 0)), v), f(u, np.minimum(v + e, 1)) - f(u, np.maximum(v - e, 0)))
    malo = np.linalg.norm(N, axis=1) < 1e-14
    N = unit(N)
    if fuera is not None:
        fu = np.asarray(fuera, float)
        ref = P - fu if fu.shape == (3,) and np.linalg.norm(fu) != 1.0 else np.broadcast_to(fu, P.shape)
        if np.einsum("ij,ij->i", N, ref).sum() < 0:
            N = -N
        N[malo] = unit(ref[malo])
    i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
    a = (i * (nv + 1) + j).ravel()
    b, c, d = a + nv + 1, a + nv + 2, a + 1
    T = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    ar = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
    T = T[ar > 1e-10]
    fila = np.concatenate([j.ravel()] * 2)[ar > 1e-10]
    if callable(que):
        U = que(u, v)
        q = lambda P_, N_: U
        return pieza(P, N, T, q, mat, et)
    M = pieza(P, N, T, que, mat, et, dens=dens)
    if isinstance(que, str) and que in A.MUESTRAS:
        M.tr[0]["fila"] = fila
    return M


def caja(dim, r, que, mat="comun", et="", sin=(), dens=700.0):
    """Caja de 44 triángulos con el canto matado: cada cara lleva su normal y el chaflán las funde. sin: caras que se quitan ('-z'...)."""
    h = np.asarray(dim, float) / 2
    r = min(r, h.min() * 0.98)
    P, N, T, idx = [], [], [], {}
    for e in range(3):
        for sg in (-1, 1):
            a, b = (e + 1) % 3, (e + 2) % 3
            for sa in (-1, 1):
                for sb in (-1, 1):
                    p = np.zeros(3)
                    p[e], p[a], p[b] = sg * h[e], sa * (h[a] - r), sb * (h[b] - r)
                    s3 = [0, 0, 0]
                    s3[e], s3[a], s3[b] = sg, sa, sb
                    idx[(e, tuple(s3))] = len(P)
                    P.append(p)
                    n = np.zeros(3); n[e] = sg
                    N.append(n)
    for e in range(3):
        a, b = (e + 1) % 3, (e + 2) % 3
        for sg in (-1, 1):
            if ("-+"[(sg + 1) // 2] + "xyz"[e]) in sin:
                continue
            q = []
            for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                s3 = [0, 0, 0]; s3[e], s3[a], s3[b] = sg, sa, sb
                q.append(idx[(e, tuple(s3))])
            T += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    for e in range(3):                                         # aristas paralelas al eje e
        a, b = (e + 1) % 3, (e + 2) % 3
        for sa in (-1, 1):
            for sb in (-1, 1):
                q = []
                for cara, se in ((a, -1), (a, 1), (b, 1), (b, -1)):
                    s3 = [0, 0, 0]; s3[e], s3[a], s3[b] = se, sa, sb
                    q.append(idx[(cara, tuple(s3))])
                T += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                T.append(tuple(idx[(e, (sx, sy, sz))] for e in range(3)))
    return pieza(P, N, T, que, mat, et, dens=dens)


def bulto(dim, e1, e2, nu, nv, que, forma=None, mat="comun", et="", medio=False, dens=700.0):
    """Superelipsoide (almohadón, carcasa): dim = ancho, largo, alto; e → 0 caja, 1 elipsoide. forma: deformación P → P."""
    h = np.asarray(dim, float) / 2
    pot = lambda c, e: np.sign(c) * np.abs(c) ** e

    def f(u, v):
        a, b = u * 2 * np.pi, (v - 0.5) * np.pi if not medio else v * np.pi / 2
        P = np.stack([h[0] * pot(np.cos(b), e1) * pot(np.cos(a), e2), h[1] * pot(np.cos(b), e1) * pot(np.sin(a), e2), h[2] * pot(np.sin(b), e1)], 1)
        return forma(P) if forma else P
    c = f(np.array([0, 0.25, 0.5, 0.75]), np.full(4, 0.5)).mean(0) + 1e-9
    return rejilla(f, nu, nv, que, cu=True, mat=mat, et=et, fuera=c, dens=dens)


def tubo(camino, r, n, que, mat="comun", et="", cierra=False, tapa=False, perfil=None, abierto=False, arriba=(0, 0, 1), dens=700.0):
    """Barre una sección por un camino (k, 3). r: radio o lista de radios; perfil: [(a, b)] en vez de círculo (a = lado, b = arriba)."""
    C = np.asarray(camino, float)
    k = len(C)
    t = unit(np.roll(C, -1, 0) - np.roll(C, 1, 0)) if cierra else unit(np.gradient(C, axis=0))
    up = np.asarray(arriba, float)
    lado = unit(np.cross(t, np.broadcast_to(up, t.shape)))
    ar = np.cross(lado, t)
    r = np.broadcast_to(np.asarray(r, float), (k,))
    if perfil is None:
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        pf = np.stack([np.cos(a), np.sin(a)], 1)
        nf = pf.copy()
        dup = False
    else:                                                      # con cantos vivos: cada lado lleva su normal
        pp = np.asarray(perfil, float)
        q = np.roll(pp, -1, 0)
        d = unit(q - pp)
        nn = np.stack([d[:, 1], -d[:, 0]], 1)
        if (nn * (pp + q)).sum() < 0:
            nn = -nn
        pf = np.stack([pp, q], 1).reshape(-1, 2)
        nf = np.repeat(nn, 2, 0)
        if abierto:
            pf, nf = pf[:-2], nf[:-2]
        dup = True
    m = len(pf)
    P = C[:, None] + (lado[:, None] * pf[None, :, :1] + ar[:, None] * pf[None, :, 1:]) * r[:, None, None]
    N = lado[:, None] * nf[None, :, :1] + ar[:, None] * nf[None, :, 1:]
    N = np.broadcast_to(N, P.shape)
    T = []
    lados = [(2 * i, 2 * i + 1) for i in range(m // 2)] if dup else [(i, (i + 1) % m) for i in range(m)]
    for i in range(k if cierra else k - 1):
        i2 = (i + 1) % k
        for a_, b_ in lados:
            T += [(i * m + a_, i2 * m + a_, i2 * m + b_), (i * m + a_, i2 * m + b_, i * m + b_)]
    M = pieza(P.reshape(-1, 3), N.reshape(-1, 3), T, que, mat, et, dens=dens)
    if tapa and not cierra:
        ii = list(range(0, m, 2)) if dup else list(range(m))
        for c, sg in ((0, -1), (k - 1, 1)):
            Q = P[c][ii]
            M.suma(pieza(Q, np.broadcast_to(t[c] * sg, Q.shape), [(0, i, i + 1) for i in range(1, len(ii) - 1)], que, mat, et, dens=dens))
    return M


def torno(perfil, seg, que, mat="comun", et="", fuera=True, a0=0.0, a1=360.0, uvf=None):
    """Revolución alrededor del eje X. perfil: [(x, r)]; None separa tramos con canto vivo. uvf(u de giro, v de perfil) → UV."""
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
    s0 = 0.0
    ang = np.radians(np.linspace(a0, a1, seg + 1))
    for q in tr:
        k = len(q)
        d = np.hypot(*np.diff(q, axis=0).T)
        s = (s0 + np.concatenate([[0], np.cumsum(d)])) / largo
        s0 += d.sum()
        t = unit(np.gradient(q, axis=0)) if k > 2 else unit(np.repeat(np.diff(q, axis=0), 2, 0))
        n = np.stack([-t[:, 1], t[:, 0]], 1) * (1 if fuera else -1)            # (x, r)
        c, si = np.cos(ang)[:, None], np.sin(ang)[:, None]
        X = np.broadcast_to(q[:, 0], (seg + 1, k))
        P = np.stack([X, q[:, 1] * c, q[:, 1] * si], -1).reshape(-1, 3)
        N = np.stack([np.broadcast_to(n[:, 0], (seg + 1, k)), n[:, 1] * c, n[:, 1] * si], -1).reshape(-1, 3)
        i, j = np.meshgrid(np.arange(seg), np.arange(k - 1), indexing="ij")
        a = (i * k + j).ravel()
        T = np.concatenate([np.stack([a, a + k, a + k + 1], 1), np.stack([a, a + k + 1, a + 1], 1)])
        if uvf:
            U = uvf(np.repeat(np.linspace(0, 1, seg + 1), k), np.tile(s, seg + 1), P)
            M.suma(pieza(P, N, T, lambda P_, N_, U=U: U, mat, et))
        else:
            M.suma(pieza(P, N, T, que, mat, et))
    return M


def lamina(contorno, que, normal=(0, 0, 1), mat="comun", et="", dens=700.0):
    """Polígono plano en 3D."""
    P = np.asarray(contorno, float)
    T = tessellate_polygon([[Vector(p) for p in P]])
    return pieza(P, np.broadcast_to(np.asarray(normal, float), P.shape), T, que, mat, et, dens=dens)


def cinta(P, Q, que, normal=None, mat="comun", et="", cierra=False, N=None, dens=700.0):
    """Banda entre dos líneas de puntos 3D con el mismo número de puntos. Una normal por tramo suavizada."""
    P, Q = np.asarray(P, float), np.asarray(Q, float)
    n = len(P)
    if N is None:
        t = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if cierra else np.gradient(P, axis=0)
        N = unit(np.cross(t, Q - P))
        if normal is not None:
            ref = np.broadcast_to(np.asarray(normal(P) if callable(normal) else normal, float), P.shape)
            if np.einsum("ij,ij->i", N, ref).sum() < 0:
                N = -N
    i = np.arange(n if cierra else n - 1)
    j = (i + 1) % n
    T = np.concatenate([np.stack([i, i + n, j], 1), np.stack([j, i + n, j + n], 1)])
    return pieza(np.concatenate([P, Q]), np.concatenate([N, N]), T, que, mat, et, dens=dens)
