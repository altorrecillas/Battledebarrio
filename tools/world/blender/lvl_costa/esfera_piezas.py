"""Piezas de la Esfera: geodésica, tubos con los extremos aplastados, bloques biselados y mallas con color por vértice.

Coordenadas del juego (x este, y arriba, z sur). Los triángulos van en sentido antihorario vistos desde fuera.
"""
import math

import numpy as np

from lvl import geo
from lvl.geo import Frame, v_add, v_cross, v_dot, v_len, v_lerp, v_mul, v_norm, v_sub

BLANCO = (1.0, 1.0, 1.0, 1.0)


def emite(B, mat, P, caras, uv, color=BLANCO, modo='vc', suave=True, celda=None):
    """Malla suelta. uv: por vértice, o por cara (lista de listas). color: uno, o uno por vértice (RGBA)."""
    if not caras:
        return
    if celda is None:
        n = len(P)
        celda = geo.cell_of(sum(p[0] for p in P) / n, sum(p[2] for p in P) / n)
    b = B.bucket(mat, modo, celda)
    k = len(b.col)
    porcara = len(uv) == len(caras) and hasattr(uv[0][0], '__len__')
    b.add_shared([tuple(p) for p in P], [tuple(c) for c in caras], uv if porcara else [[uv[i] for i in c] for c in caras],
                 color if not hasattr(color[0], '__len__') else BLANCO, suave)
    if hasattr(color[0], '__len__'):
        b.col[k:] = [v for c in caras for i in c for v in color[i]]
    B.tri_count += sum(len(c) - 2 for c in caras)


# ------------------------------------------------------------------------------------------------ geodésica
def geodesica(f=4, media=True):
    """Icosaedro con un vértice en el cenit, frecuencia f. Devuelve (nudos unitarios, triángulos). media=True: solo la mitad de arriba
    (con f par el ecuador sale exacto). El ecuador de f = 4 tiene un nudo cada 18°, empezando en +x."""
    a = math.atan(0.5)
    V = [(0, 1, 0)] + [(math.cos(a) * math.cos(math.radians(72 * k)), math.sin(a), math.cos(a) * math.sin(math.radians(72 * k))) for k in range(5)] \
        + [(math.cos(a) * math.cos(math.radians(72 * k + 36)), -math.sin(a), math.cos(a) * math.sin(math.radians(72 * k + 36))) for k in range(5)] + [(0, -1, 0)]
    T = []
    for k in range(5):
        q = (k + 1) % 5
        T += [(0, 1 + k, 1 + q), (1 + k, 6 + k, 1 + q), (1 + q, 6 + k, 6 + q), (11, 6 + q, 6 + k)]
    N, idx, F = [], {}, []

    def nudo(p):
        p = v_norm(p)
        k = tuple(round(c, 5) + 0.0 for c in p)
        if k not in idx:
            idx[k] = len(N)
            N.append(p)
        return idx[k]
    for t in T:
        A, B_, C = (V[i] for i in t)
        g = {}
        for i in range(f + 1):
            for j in range(f + 1 - i):
                g[i, j] = nudo(tuple(A[c] * (f - i - j) + B_[c] * i + C[c] * j for c in range(3)))
        for i in range(f):
            for j in range(f - i):
                F.append((g[i, j], g[i + 1, j], g[i, j + 1]))
                if i + j < f - 1:
                    F.append((g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]))
    if media:
        F = [t for t in F if sum(N[i][1] for i in t) > 1e-4]
    F = [t if v_dot(v_cross(v_sub(N[t[1]], N[t[0]]), v_sub(N[t[2]], N[t[0]])), N[t[0]]) > 0 else (t[0], t[2], t[1]) for t in F]
    usados = sorted({i for t in F for i in t})
    re = {i: k for k, i in enumerate(usados)}
    return [N[i] for i in usados], [tuple(re[i] for i in t) for t in F]


def aristas(F):
    return sorted({(min(a, b), max(a, b)) for t in F for a, b in zip(t, t[1:] + t[:1])})


# ------------------------------------------------------------------------------------------------ barras
def barra(B, mat, a, b, anillos, n=6, plano=(0, 1, 0), tinte=BLANCO, modo='vc', tapas=True, uv0=0.0, suave=True):
    """Tubo de a a b. anillos: [(t en metros desde a; negativo = desde b, ancho, grueso, desvío)], semiejes en el sentido de `plano` × eje y de `plano`."""
    L = v_len(v_sub(b, a))
    d = v_norm(v_sub(b, a))
    e2 = v_norm(v_sub(plano, v_mul(d, v_dot(plano, d))))
    e1 = v_cross(e2, d)
    P, C, UV = [], [], []
    ts = [t if t >= 0 else L + t for t, *_ in anillos]
    for t, (_, w, h, o) in zip(ts, anillos):
        c = v_add(v_add(a, v_mul(d, t)), v_mul(e2, o))
        for k in range(n):
            g = 2 * math.pi * (k + .5) / n
            P.append(v_add(c, v_add(v_mul(e1, w * math.cos(g)), v_mul(e2, h * math.sin(g)))))
    per = 2 * math.pi * max(w for _, w, _, _ in anillos)
    for i in range(len(anillos) - 1):
        for k in range(n):
            q = (k + 1) % n
            C.append((i * n + k, i * n + q, (i + 1) * n + q, (i + 1) * n + k))
            UV.append([(uv0 + ts[i], per * k / n), (uv0 + ts[i], per * (k + 1) / n), (uv0 + ts[i + 1], per * (k + 1) / n), (uv0 + ts[i + 1], per * k / n)])
    emite(B, mat, P, C, UV, tinte, modo, suave)
    if tapas:
        m = (len(anillos) - 1) * n
        emite(B, mat, P[:n] + P[m:], [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))], [[(.02 * math.cos(k), .02 * math.sin(k)) for k in range(n)]] * 2, tinte, modo, False)


def tubo(B, mat, a, b, r, n=8, tinte=BLANCO, tapas=True, modo='vc'):
    barra(B, mat, a, b, [(0, r, r, 0), (-1e-9, r, r, 0)], n, (0, 1, 0) if abs(v_norm(v_sub(b, a))[1]) < .9 else (1, 0, 0), tinte, modo, tapas)


def disco(B, mat, c, eje, perfil, n=8, tinte=BLANCO, giro=0.0, suave=False, modo='vc', tapa=True):
    """Pieza de torno sobre `eje` (unitario): perfil [(radio, altura)] de abajo arriba; la cara de arriba se cierra."""
    t = (0, 1, 0) if abs(eje[1]) < .9 else (1, 0, 0)
    e1 = v_norm(v_cross(t, eje))
    e2 = v_cross(eje, e1)
    P = []
    for r, h in perfil:
        for k in range(n):
            g = giro + 2 * math.pi * k / n
            P.append(v_add(c, v_add(v_mul(eje, h), v_add(v_mul(e1, r * math.cos(g)), v_mul(e2, r * math.sin(g))))))
    C, UV, s = [], [], 0.0
    for i in range(len(perfil) - 1):
        ds = math.hypot(perfil[i + 1][0] - perfil[i][0], perfil[i + 1][1] - perfil[i][1])
        per = 2 * math.pi * max(perfil[i][0], perfil[i + 1][0])
        for k in range(n):
            q = (k + 1) % n
            C.append((i * n + k, i * n + q, (i + 1) * n + q, (i + 1) * n + k))
            UV.append([(per * k / n, s), (per * (k + 1) / n, s), (per * (k + 1) / n, s + ds), (per * k / n, s + ds)])
        s += ds
    emite(B, mat, P, C, UV, tinte, modo, suave)
    if tapa and perfil[-1][0] > 1e-4:
        m, r = (len(perfil) - 1) * n, perfil[-1][0]
        emite(B, mat, P[m:], [tuple(range(n))], [[(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]], tinte, modo, False)


# ------------------------------------------------------------------------------------------------ bloques
def bloque(B, mat, fr, u0, u1, v0, v1, w0, w1, r=.008, tinte=BLANCO, modo='vc', sin='', uv=None, origen=(0.0, 0.0)):
    """Caja con todos los cantos matados (chaflán r). sin: caras que no se dibujan ('b' abajo, 'k' detrás…). UV en metros sobre el marco."""
    r = min(r, (u1 - u0) / 2.01, (v1 - v0) / 2.01, (w1 - w0) / 2.01)
    e = [(u0, u1), (v0, v1), (w0, w1)]
    clave = {(0, 0): 'l', (0, 1): 'r', (1, 0): 'b', (1, 1): 't', (2, 0): 'k', (2, 1): 'f'}
    mad = v_dot(v_cross(fr.U, fr.V), fr.W) > 0

    def pt(s, eje):          # esquina s = (0/1, 0/1, 0/1), sobre la cara del eje
        # hacia una cara que no se dibuja no hay chaflán: la pieza llega entera hasta lo que la tapa
        return tuple(e[i][s[i]] if i == eje or clave[i, s[i]] in sin else e[i][s[i]] + (r if s[i] == 0 else -r) for i in range(3))

    def pon(ps, eje_uv, m):
        q = [fr.p(*p) for p in ps]
        n = geo.poly_normal(q)
        c = fr.p((u0 + u1) / 2, (v0 + v1) / 2, (w0 + w1) / 2)
        cc = tuple(sum(p[i] for p in q) / len(q) for i in range(3))
        if v_dot(n, v_sub(cc, c)) < 0:
            q, ps = q[::-1], ps[::-1]
        ox, oy = origen
        U = [((p[2] if eje_uv == 0 else p[0]) + ox + fr.u0, (p[2] if eje_uv == 1 else p[1]) + oy) for p in ps]
        B.quad_uv(mat, q, U, tinte, m)
    del mad
    for eje in range(3):
        for lado in (0, 1):
            if clave[eje, lado] in sin:
                continue
            a, b_ = [i for i in range(3) if i != eje]
            ps = []
            for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)):
                s = [0, 0, 0]
                s[eje], s[a], s[b_] = lado, x, y
                ps.append(pt(s, eje))
            pon(ps, eje, modo)
    for eje in range(3):                                         # aristas paralelas a cada eje
        a, b_ = [i for i in range(3) if i != eje]
        for x in (0, 1):
            for y in (0, 1):
                if clave[a, x] in sin or clave[b_, y] in sin:
                    continue
                s0, s1 = [0, 0, 0], [0, 0, 0]
                s0[a], s0[b_], s0[eje], s1[a], s1[b_], s1[eje] = x, y, 0, x, y, 1
                pon([pt(s0, a), pt(s1, a), pt(s1, b_), pt(s0, b_)], b_ if a == 0 else a, 'vc')
    for s in [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]:
        if any(clave[i, s[i]] in sin for i in range(3)):
            continue
        pon([pt(s, 0), pt(s, 1), pt(s, 2)], 2, 'vc')


def marco_en(c, th, y, r=0.0):
    """Marco radial: en el punto (centro + r·dirección(th)), W hacia fuera (th en grados, 0 = +x, 90 = +z), U hacia la derecha visto desde fuera."""
    a = math.radians(th)
    n = (math.cos(a), math.sin(a))
    return Frame.facade(n[0], n[1], (c[0] + r * n[0], y, c[1] + r * n[1]))


def cuerda(a, b, flecha, n=10):
    """Cable colgado entre dos puntos (parábola)."""
    return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - 4 * flecha * t * (1 - t), a[2] + (b[2] - a[2]) * t) for t in (i / n for i in range(n + 1))]


# ------------------------------------------------------------------------------------------------ recorte de un hueco
def corta_poli(poly, f):
    """Polígono convexo de vértices [(datos…)] por el semiplano f(v) >= 0; los datos se interpolan."""
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        fa, fb = f(a), f(b)
        if fa >= 0:
            out.append(a)
        if (fa >= 0) != (fb >= 0):
            t = fa / (fa - fb)
            out.append(tuple(x + (y - x) * t for x, y in zip(a, b)))
    return out if len(out) > 2 else []


def limpia_poli(poly, tol=1e-4):
    out = []
    for p in poly:
        if not out or math.dist(p[:3], out[-1][:3]) > tol:
            out.append(p)
    if len(out) > 1 and math.dist(out[0][:3], out[-1][:3]) <= tol:
        out.pop()
    if len(out) < 3:
        return []
    return out if geo.poly_area([p[:3] for p in out]) > 2e-5 else []


def tramos_fuera(a, b, dentro, n=240, minimo=.05):
    """Trozos (t0, t1) del segmento a-b que quedan fuera de `dentro(p)`."""
    m = [not dentro(v_lerp(a, b, i / n)) for i in range(n + 1)]
    out, i = [], 0
    while i <= n:
        if m[i]:
            j = i
            while j < n and m[j + 1]:
                j += 1
            if (j - i) / n * math.dist(a, b) > minimo:
                out.append((i / n, j / n))
            i = j + 1
        else:
            i += 1
    return out


# ------------------------------------------------------------------------------------------------ campo de cotas de la rampa
def reparto(poli_dentro, cero, uno, x0, z0, x1, z1, paso=.2, vueltas=1500):
    """Función t(x, z) entre 0 (puntos donde cero() es cierto) y 1 (uno()): solución de Laplace dentro de un contorno, sin saltos."""
    X, Z = np.meshgrid(np.arange(x0, x1 + 1e-6, paso), np.arange(z0, z1 + 1e-6, paso))
    d = poli_dentro(X, Z)
    c, u = cero(X, Z), uno(X, Z)
    T = np.where(u, 1.0, 0.0)
    T[~(c | u)] = .5
    libre = d & ~c & ~u
    val = d | c | u
    W = val.astype(float)

    def vecinos(A):
        S = np.zeros_like(A)
        S[1:] += A[:-1]
        S[:-1] += A[1:]
        S[:, 1:] += A[:, :-1]
        S[:, :-1] += A[:, 1:]
        return S
    n = np.maximum(vecinos(W), 1)
    ajedrez = (np.add.outer(np.arange(X.shape[0]), np.arange(X.shape[1])) % 2).astype(bool)
    for _ in range(vueltas):
        for m in (ajedrez, ~ajedrez):
            q = libre & m
            M = vecinos(T * W) / n
            T[q] += 1.85 * (M[q] - T[q])
    for _ in range(12):                                     # se prolonga hacia fuera para leer en el borde
        n = vecinos(W)
        q = (W == 0) & (n > 0)
        T[q] = (vecinos(T * W) / np.maximum(n, 1))[q]
        W[q] = 1

    def t(x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        a, b = np.clip((x - x0) / paso, 0, X.shape[1] - 1.001), np.clip((z - z0) / paso, 0, X.shape[0] - 1.001)
        i, j = a.astype(int), b.astype(int)
        f, g = a - i, b - j
        return (T[j, i] * (1 - f) + T[j, i + 1] * f) * (1 - g) + (T[j + 1, i] * (1 - f) + T[j + 1, i + 1] * f) * g
    return t
