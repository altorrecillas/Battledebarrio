"""Piezas de la plaza y del ayuntamiento: placas recortadas, molduras, ladrillo visto pieza a pieza, roscas de arco, torneados,
banderas caídas, losas sueltas de travertino. Mismo convenio que casas_piezas.py: `fr` es el marco del muro (u a la derecha
visto desde fuera, v hacia arriba, w hacia fuera), los colores son tintes lineales RGBA y `celda` fija el trozo de 48 m."""
import math

import numpy as np

from . import base as b
from . import casas_piezas as z

# llagas de la textura alb_losa (3,9 m; hiladas de 30 cm): dónde empieza cada pieza en cada hilada, para sacar losas enteras sin junta
_LLAGAS = [(0.328, 1.063, 1.508, 1.948, 2.506, 3.14, 3.744), (0.03, 0.545, 1.226, 1.828, 2.321, 2.801, 3.272), (0.394, 1.044, 1.617, 2.007, 2.597, 3.165, 3.736),
           (0.097, 0.619, 1.171, 1.76, 2.392, 2.887, 3.412), (0.329, 1.002, 1.516, 1.996, 2.607, 3.251, 3.715), (0.162, 0.674, 1.106, 1.773, 2.331, 2.786, 3.464),
           (0.44, 0.994, 1.558, 2.028, 2.628, 3.174, 3.776), (0.059, 0.569, 1.31, 1.756, 2.239, 2.881, 3.437), (0.465, 1.133, 1.51, 2.135, 2.7, 3.171, 3.772),
           (0.318, 0.743, 1.343, 1.931, 2.472, 3.013, 3.456), (0.567, 0.946, 1.569, 2.217, 2.778, 3.266, 3.85), (0.082, 0.703, 1.217, 1.773, 2.375, 3.104, 3.532),
           (0.571, 1.106, 1.672, 2.268, 2.893, 3.325, 3.849)]
LOSAS = [(s[j], k * 0.3, (s[(j + 1) % 7] - s[j]) % 3.9) for k, s in enumerate(_LLAGAS) for j in range(7) if (s[(j + 1) % 7] - s[j]) % 3.9 > 0.52]
CAL = (0.73, 0.72, 0.69)
LOSA = (0.46, 0.36, 0.26)


def por(c, k):
    return tuple(min(1.0, v * k) for v in c[:3]) + (1.0,)


def losa_uv(r, largo, ancho):
    """(u0, v0) de un recorte de `largo` × `ancho` (≤ 0,29) dentro de una losa entera de alb_losa."""
    c = [q for q in LOSAS if q[2] > largo + 0.03] or [max(LOSAS, key=lambda q: q[2])]
    u, v, L = r.choice(c)
    return u + 0.012 + r.random() * max(0.0, L - largo - 0.03), v + 0.006 + r.random() * max(0.0, 0.288 - ancho)


def placa(B, mat, fr, poli, w0, w1, tinte, celda, modo='vc', cantos=True, uv=None):
    """Polígono (u, v) con grueso: frente en w1 y cantos hasta w0."""
    if _area(poli) < 0:
        poli = poli[::-1]
    pts, tris = b.triangula([poli])
    uv = uv or (lambda u, v: (fr.u0 + u, fr.O[1] + v))
    b.malla(B, mat, [fr.p(u, v, w1) for u, v in pts], tris, [uv(*p) for p in pts], tinte, modo, celda=celda)
    if cantos and w1 - w0 > 1e-3:
        U, V = np.array(fr.U), np.array(fr.V)
        P, H, T = [], [], []
        for a, c in zip(poli, list(poli[1:]) + [poli[0]]):
            P.append([fr.p(*a, w1), fr.p(*a, w0), fr.p(*c, w0), fr.p(*c, w1)])
            H.append(U * (c[1] - a[1]) - V * (c[0] - a[0]))
            L = math.dist(a, c)
            T.append([(0, 0), (w1 - w0, 0), (w1 - w0, L), (0, L)])
        z.quads(B, mat, P, T, H, tinte, 'vc', celda=celda)


def _area(q):
    return sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(q, list(q[1:]) + [q[0]])) / 2


def moldura(B, mat, fr, perfil, u0, u1, tinte, celda, modo='vc', paso=1.2, tapas='lr'):
    """Perfil [(w, v), …] de abajo arriba corrido de u0 a u1, con sus testas."""
    n = max(1, int((u1 - u0) / paso + 0.5))
    us = [u0 + (u1 - u0) * i / n for i in range(n + 1)]
    V, W = np.array(fr.V), np.array(fr.W)
    P, H, T = [], [], []
    s = 0.0
    for (wa, va), (wb, vb) in zip(perfil, perfil[1:]):
        L = math.hypot(wb - wa, vb - va)
        if L < 1e-4:
            continue
        for a, c in zip(us, us[1:]):
            P.append([fr.p(a, va, wa), fr.p(c, va, wa), fr.p(c, vb, wb), fr.p(a, vb, wb)])
            H.append(W * (vb - va) - V * (wb - wa))
            T.append([(fr.u0 + a, s), (fr.u0 + c, s), (fr.u0 + c, s + L), (fr.u0 + a, s + L)])
        s += L
    z.quads(B, mat, P, T, H, tinte, modo, celda=celda)
    w = min(p[0] for p in perfil)
    pol = [(w, perfil[0][1])] * (perfil[0][0] > w + 1e-4) + list(perfil) + [(w, perfil[-1][1])] * (perfil[-1][0] > w + 1e-4)
    if len(pol) < 3 or not tapas:
        return
    pts, tris = b.triangula([pol if _area(pol) > 0 else pol[::-1]])
    for u, k in ((u0, 'l'), (u1, 'r')):
        if k in tapas:
            # visto desde +u, el eje w queda hacia la izquierda: el sentido se invierte respecto al otro extremo
            t = tris if k == 'l' else [q[::-1] for q in tris]
            b.malla(B, mat, [fr.p(u, v_, w_) for w_, v_ in pts], t, [(w_, v_) for w_, v_ in pts], tinte, 'vc', celda=celda)


# ------------------------------------------------------------------------------------------------ ladrillo visto
def ladrillos(B, fr, dentro, caja, w, color, r, celda, largo=0.245, alto=0.062, llaga=0.011):
    """Aparejo a soga pieza a pieza sobre un tendel claro (que pone quien llama). caja = (v0, v1); dentro(v) → [(ua, ub), …], los trozos
    de esa hilada, y las piezas se cortan en ellos. Cada ladrillo: su cara y su canto de arriba, con tono propio."""
    V0, V1 = caja
    P, C, H = [], [], []
    n = int((V1 - V0) / alto + 0.5)
    alto = (V1 - V0) / n
    for i in range(n):
        va, vb = V0 + i * alto + llaga / 2, V0 + (i + 1) * alto - llaga / 2
        tramos = dentro((va + vb) / 2)
        for a, c in tramos:
            u = a - (largo / 2 if i % 2 else 0.0)
            while u < c - 0.02:
                x0, x1 = max(a, u + llaga / 2), min(c, u + largo - llaga / 2)
                u += largo
                if x1 - x0 < 0.03:
                    continue
                k = r.uniform(0.78, 1.12) * (0.72 if r.random() < 0.06 else 1.0)
                g = r.uniform(-0.03, 0.05)
                q = w + r.uniform(-0.0015, 0.002)
                P += [[fr.p(x0, va, q), fr.p(x1, va, q), fr.p(x1, vb, q), fr.p(x0, vb, q)], [fr.p(x0, vb, q), fr.p(x1, vb, q), fr.p(x1, vb, q - 0.007), fr.p(x0, vb, q - 0.007)]]
                cc = (min(1, color[0] * k), min(1, color[1] * k * (1 + g)), min(1, color[2] * k * (1 + g)), 1)
                C += [cc, cc]
                H += [fr.W, fr.V]
    z.quads(B, 'alb_cal', P, _uv_plano(fr, P), H, np.array(C), 'vc', celda=celda)


def _uv_plano(fr, P):
    O, U, V, W = (np.array(k, float) for k in (fr.O, fr.U, fr.V, fr.W))
    Q = np.asarray(P, float) - O
    return np.stack([Q @ U + (Q @ W) * 0.7, Q @ V + (Q @ W) * 0.7], -1)


def rosca(B, fr, c, r0, r1, a0, a1, w0, w1, color, junta, r, celda, pieza=0.068, llaga=0.010):
    """Arco de ladrillo a sardinel: c = (u, v) del centro, radios de intradós y trasdós, ángulos desde +u. Piezas con su canto de abajo."""
    L = (a1 - a0) * r1
    n = max(3, int(L / pieza + 0.5))
    d = (a1 - a0) / n
    P, C, H = [], [], []
    en = lambda a, q, w: fr.p(c[0] + q * math.cos(a), c[1] + q * math.sin(a), w)  # noqa: E731
    U, V, W = (np.array(k, float) for k in (fr.U, fr.V, fr.W))
    for i in range(n):
        x, y = a0 + d * i + llaga / 2 / r1, a0 + d * (i + 1) - llaga / 2 / r1
        k = r.uniform(0.78, 1.12)
        q = w1 + r.uniform(-0.002, 0.003)
        ri = r0 + r.uniform(-0.002, 0.004)
        cc = (min(1, color[0] * k), min(1, color[1] * k), min(1, color[2] * k), 1)
        m = (x + y) / 2
        t = -U * math.sin(m) + V * math.cos(m)
        P += [[en(y, ri, q), en(x, ri, q), en(x, r1, q), en(y, r1, q)], [en(x, ri, w0), en(x, ri, q), en(y, ri, q), en(y, ri, w0)],
              [en(x, ri, q), en(x, ri, q - 0.012), en(x, r1, q - 0.012), en(x, r1, q)], [en(y, ri, q), en(y, ri, q - 0.012), en(y, r1, q - 0.012), en(y, r1, q)]]
        H += [W, -(U * math.cos(m) + V * math.sin(m)), -t, t]
        C += [cc] * 4
    z.quads(B, 'alb_cal', P, _uv_plano(fr, P), H, np.array(C), 'vc', celda=celda)
    # llaga: una corona lisa 6 mm más adentro y el canto de fuera
    P, H = [], []
    m = max(6, n // 3)
    for i in range(m):
        x, y = a0 + (a1 - a0) * i / m, a0 + (a1 - a0) * (i + 1) / m
        e = U * math.cos((x + y) / 2) + V * math.sin((x + y) / 2)
        P += [[en(y, r0, w1 - 0.006), en(x, r0, w1 - 0.006), en(x, r1, w1 - 0.006), en(y, r1, w1 - 0.006)], [en(x, r1, w1 - 0.006), en(x, r1, w0), en(y, r1, w0), en(y, r1, w1 - 0.006)],
              [en(x, r0 - 0.001, w0), en(x, r0 - 0.001, w1 - 0.006), en(y, r0 - 0.001, w1 - 0.006), en(y, r0 - 0.001, w0)]]
        H += [W, e, -e]
    z.quads(B, 'alb_cal', P, _uv_plano(fr, P), H, junta, 'vc', celda=celda)


def segmento(u0, u1, v, flecha):
    """Centro, radio y medio ángulo del arco rebajado de cuerda u0-u1 apoyado en v con esa flecha."""
    a = (u1 - u0) / 2
    R = (a * a + flecha * flecha) / (2 * flecha)
    return ((u0 + u1) / 2, v + flecha - R), R, math.asin(min(1.0, a / R))


def hueco_arco(u0, v0, u1, v, flecha, n=16):
    """Contorno del hueco con arco rebajado, de abajo a la izquierda y en sentido antihorario."""
    c, R, m = segmento(u0, u1, v, flecha)
    return [(u0, v0), (u1, v0)] + [(c[0] + R * math.sin(m - 2 * m * i / n), c[1] + R * math.cos(m - 2 * m * i / n)) for i in range(n + 1)]


# ------------------------------------------------------------------------------------------------ torneados
def torno(B, mat, centro, perfil, seg, color, celda, giro=0.0, estrias=0, modo='vc', suave=True, veta=None):
    """Sólido de revolución: perfil [(radio, altura), …] de abajo arriba. estrias > 0: el radio ondula (fuste acanalado, basa octogonal con
    seg = 8 y suave=False). veta = (u0, v0): la textura corre a lo alto dentro de una sola losa (ver losa_uv)."""
    a = giro + np.arange(seg + 1) * 2 * math.pi / seg
    R, Y = np.array([p[0] for p in perfil], float), np.array([p[1] for p in perfil], float)
    k = np.ones(seg + 1)
    if estrias:
        k = 1.0 - estrias * (np.arange(seg + 1) % 2)
    X = centro[0] + R[:, None] * np.cos(a)[None] * k
    Z = centro[2] - R[:, None] * np.sin(a)[None] * k
    P = np.stack([X, np.broadcast_to((centro[1] + Y)[:, None], X.shape), Z], -1)
    dr, dy = np.gradient(R), np.gradient(Y)
    q = lambda A: np.stack([A[:-1, :-1], A[:-1, 1:], A[1:, 1:], A[1:, :-1]], 2).reshape(-1, 4, A.shape[-1])  # noqa: E731
    Q = q(P)
    s = np.concatenate(([0], np.cumsum(np.hypot(np.diff(R), np.diff(Y)))))
    uv = np.stack(np.broadcast_arrays((a * max(R))[None], s[:, None]), -1)
    if veta:
        uv = np.stack(np.broadcast_arrays(veta[0] + s[:, None] * min(1.0, 0.6 / s[-1]), (veta[1] + np.abs(a - math.pi) / math.pi * min(0.27, math.pi * max(R)))[None]), -1)
    # normal de cada banda del perfil
    m = 0.5 * (a[:-1] + a[1:])
    bn = np.diff(Y), -np.diff(R)
    h = np.stack([bn[0][:, None] * np.cos(m)[None], np.broadcast_to(bn[1][:, None], (len(R) - 1, seg)), -bn[0][:, None] * np.sin(m)[None]], -1).reshape(-1, 3)
    ok = np.linalg.norm(Q[:, 2] - Q[:, 0], axis=1) > 1e-6
    N = None
    if suave:
        # aristas vivas: la normal de la banda en vertical, suave alrededor
        nb = np.stack(bn, 1) / np.maximum(1e-9, np.hypot(*bn))[:, None]
        N = np.empty((len(R) - 1, seg, 4, 3))
        for j, (ia, fila) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            aa = a[ia:ia + seg]
            # si la banda vecina gira menos de 35°, se promedia
            n2 = nb.copy()
            v = np.roll(nb, -1 if fila else 1, 0)
            c = (v * nb).sum(1)
            c[-1 if fila else 0] = -1
            n2[c > 0.82] += v[c > 0.82]
            N[:, :, j, 0] = n2[:, :1] * np.cos(aa)[None]
            N[:, :, j, 1] = n2[:, 1:]
            N[:, :, j, 2] = -n2[:, :1] * np.sin(aa)[None]
        N = N.reshape(-1, 4, 3)[ok]
        N = N / np.maximum(1e-9, np.linalg.norm(N, axis=-1, keepdims=True))
    z.quads(B, mat, Q[ok], q(uv)[ok], h[ok], color, modo, N, celda)


# ------------------------------------------------------------------------------------------------ faroles
FUNDICION = (0.022, 0.022, 0.024, 1)


def linterna(B, pie, g, celda, k=1.0):
    """Farol fernandino de 74 cm (el de las farolas de la plaza y el de los brazos de pared): garras, seis vidrios, galería de palmetas,
    cupulín y corona de ocho puntas. pie: punto del que arranca; g: giro; k: escala."""
    x, y, z_ = pie
    n = 6
    y0, y1, r0, r1 = 0.16, 0.46, 0.115, 0.185
    tor = lambda perfil, seg, **q: torno(B, q.pop('mat', 'iron'), (x, y, z_), [(a * k, h * k) for a, h in perfil], seg, q.pop('color', FUNDICION), celda, **q)  # noqa: E731
    d3 = lambda a, r_, h: (x + r_ * k * math.cos(a), y + h * k, z_ - r_ * k * math.sin(a))  # noqa: E731
    for i in range(4):
        a = g + i * math.pi / 2
        z.tubo(B, 'iron', [d3(a, 0.022, 0.0), d3(a, 0.085, 0.03), d3(a, 0.122, 0.09), d3(a, r0 + 0.004, y0)], 0.008 * k, 4, FUNDICION, celda=celda)
    tor([(r0 - 0.012, y0 - 0.012), (r0 + 0.012, y0 - 0.012), (r0 + 0.014, y0 + 0.012), (r0 - 0.010, y0 + 0.012)], n, giro=g, suave=False)
    P, H = [], []
    for i in range(n):
        a, c = g + i * 2 * math.pi / n, g + (i + 1) * 2 * math.pi / n
        z.tubo(B, 'iron', [d3(a, r0, y0), d3(a, r1, y1)], 0.008 * k, 4, FUNDICION, celda=celda)
        P.append([d3(a, r0 - 0.004, y0 + 0.01), d3(c, r0 - 0.004, y0 + 0.01), d3(c, r1 - 0.004, y1), d3(a, r1 - 0.004, y1)])
        H.append((math.cos((a + c) / 2), 0.0, -math.sin((a + c) / 2)))
    z.quads(B, 'glass', P, [[(0, 0), (1, 0), (1, 1), (0, 1)]] * n, H, (1, 1, 1, 0.35), 'nb', celda=celda)
    tor([(0.030, 0.06), (0.034, 0.16), (0.030, 0.28), (0.012, 0.32), (0.001, 0.32)], 8, mat='flat', color=(0.80, 0.80, 0.74, 0.35))         # lámpara
    tor([(r1 - 0.02, y1 - 0.006), (r1 + 0.018, y1 - 0.006), (r1 + 0.022, y1 + 0.02), (r1 + 0.004, y1 + 0.03)], 18)
    P, H = [], []
    for m, r_, e0, h0, h1, r2, e1 in ((18, r1 + 0.018, 0.42 * 2 * math.pi / 18, y1 + 0.018, y1 + 0.075, r1 + 0.040, 0.26 * 2 * math.pi / 18), (8, 0.052, 0.26, y1 + 0.19, y1 + 0.275, 0.082, 0.03)):
        for i in range(m):                                                # palmetas y corona, a dos caras
            a = g + (i + 0.5) * 2 * math.pi / m
            for s_ in (1, -1):
                P.append([d3(a - e0, r_, h0), d3(a + e0, r_, h0), d3(a + e1, r2, h1), d3(a - e1, r2, h1)])
                H.append((s_ * math.cos(a), 0, -s_ * math.sin(a)))
    z.quads(B, 'iron', P, None, H, FUNDICION, 'vc', celda=celda)
    tor([(r1, y1 + 0.028), (r1 - 0.012, y1 + 0.055), (r1 - 0.055, y1 + 0.105), (0.080, y1 + 0.135), (0.050, y1 + 0.150), (0.044, y1 + 0.172), (0.060, y1 + 0.180), (0.060, y1 + 0.196), (0.001, y1 + 0.200)], 14)


def farol_pared(B, fr, u, v, celda, k=1.0):
    """El mismo farol sobre un brazo de fundición con roleos (fotos 041, 049, 050 y 051). (u, v): centro de la placa en el muro."""
    z.caja(B, 'iron', fr, u - 0.03 * k, u + 0.03 * k, v - 0.30 * k, v + 0.26 * k, 0, 0.018, FUNDICION, 'frltb', celda=celda)
    p = lambda w, h: fr.p(u, v + h * k, w * k)  # noqa: E731
    for q, g in (([(0.01, 0.02), (0.14, 0.055), (0.28, 0.06), (0.42, 0.02), (0.52, 0.02), (0.56, 0.08), (0.52, 0.12), (0.47, 0.10), (0.47, 0.065)], 0.016),
                 ([(0.01, -0.27), (0.07, -0.20), (0.10, -0.10), (0.17, -0.03), (0.28, 0.0), (0.39, 0.0)], 0.013),
                 (z.voluta(0.115, 0.135, 0.075, 1.3, -math.pi / 2, 1, 14), 0.010), (z.voluta(0.25, -0.075, 0.062, 1.3, math.pi / 2, 1, 13), 0.010), (z.voluta(0.085, -0.17, 0.05, 1.2, 0, -1, 11), 0.009),
                 (z.voluta(0.30, 0.125, 0.06, 1.2, -math.pi / 2, -1, 12), 0.010)):
        z.tubo(B, 'iron', [p(*c) for c in q], g * k, 5, FUNDICION, celda=celda)
    o = p(0.44, 0.03)
    torno(B, 'iron', o, [(0.030 * k, 0), (0.044 * k, 0.012 * k), (0.030 * k, 0.03 * k), (0.022 * k, 0.05 * k)], 8, FUNDICION, celda)
    linterna(B, (o[0], o[1] + 0.045 * k, o[2]), 0.4, celda, k)


# ------------------------------------------------------------------------------------------------ banderas
def bandera(B, pie, punta, colores, r, celda, fuera, lado=1, largo=1.45, alto=0.95):
    """Mástil y bandera caída sin aire. La vaina ocupa los `alto` últimos metros; cada hilo cuelga desde ella y los de arriba se apoyan por fuera
    de los de abajo, así que las franjas se ven una al lado de otra y el paño se abre hacia el pie. colores: [(parte, color), …] en franjas a lo
    alto de la vaina, lisas y sin escudo. fuera: normal de la fachada; lado: hacia dónde abre."""
    A, C = np.array(pie, float), np.array(punta, float)
    z.tubo(B, 'paint', [A, C], 0.017, 6, (0.70, 0.70, 0.68, 1), celda=celda)
    torno(B, 'paint', (C[0], C[1] - 0.01, C[2]), [(0.001, 0.0), (0.03, 0.01), (0.034, 0.03), (0.02, 0.055), (0.001, 0.065)], 6, (0.62, 0.62, 0.60, 1), celda)
    e = (C - A) / np.linalg.norm(C - A)
    W = np.array((fuera[0], 0.0, fuera[2]))
    U = np.cross((0, 1.0, 0), W) * lado
    n, m = 16, 9                                                              # a lo alto de la vaina y a lo largo del paño
    fase, k = r.uniform(0, 6.28), r.uniform(2.2, 2.9)
    abre = r.uniform(0.30, 0.40)
    P = np.empty((n + 1, m + 1, 3))
    for i in range(n + 1):
        h = i / n                                                             # 0 arriba, 1 abajo de la vaina
        for j in range(m + 1):
            t = j / m
            base = C - e * (0.05 + h * alto)
            u = abre * (1.0 - 0.86 * h) * t ** 0.62 + 0.02 * math.sin(7 * h + fase) * t
            w = 0.022 + 0.055 * math.sin(k * 2 * math.pi * h + fase + 0.9 * t) * min(1.0, 2.5 * t) + 0.05 * t
            cae = largo * t * (1.0 - 0.10 * h) - h * alto * 0.55 * t             # los de abajo tienen menos caída por delante
            P[i, j] = base + U * u + W * w - np.array((0, 1.0, 0)) * cae
    q = lambda A_: np.stack([A_[:-1, :-1], A_[1:, :-1], A_[1:, 1:], A_[:-1, 1:]], 2).reshape(-1, 4, 3)  # noqa: E731
    N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    N /= np.maximum(1e-9, np.linalg.norm(N, axis=-1, keepdims=True))
    c = []
    for i in range(n):
        h, x = (i + 0.5) / n, 0.0
        for parte, col in colores:
            x += parte
            if h <= x + 1e-6:
                break
        c += [(*[v * r.uniform(0.95, 1.0) for v in col[:3]], 0.92)] * m
    Q, M = q(P), q(N)
    for sg in (1, -1):
        z.quads(B, 'flat', Q + M * 0.0015 * sg, None, (M * sg).mean(1), np.array(c), 'vc', M * sg, celda)


def rotulo(B, fr, nombre, u, v, w, ancho=None, alto=None, color=(0.80, 0.80, 0.80, 1), celda=None, corte=None):
    """Cuadro del atlas alb_rotulos centrado en (u, v). corte = (u0, v0, u1, v1) de 0 a 1 para usar solo un trozo. Devuelve False si no está el atlas."""
    try:
        import signs_albanchez as S
        q = S.rect_uv(nombre)
        a, h = S.TAM[nombre]
    except (ImportError, KeyError):
        return False
    a, h = (ancho or a) / 2, (alto or h) / 2
    if corte:
        q = (q[0] + (q[2] - q[0]) * corte[0], q[1] + (q[3] - q[1]) * corte[1], q[0] + (q[2] - q[0]) * corte[2], q[1] + (q[3] - q[1]) * corte[3])
    z.quads(B, 'alb_rotulos', [[fr.p(u - a, v - h, w), fr.p(u + a, v - h, w), fr.p(u + a, v + h, w), fr.p(u - a, v + h, w)]],
            [[(q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3])]], fr.W, color, 'vc', celda=celda)
    return True


def calca(B, nombre, P, hacia, color=(1, 1, 1, 1), celda=None):
    """Calca de alb_calcas sobre un cuadrilátero (abajo izquierda, abajo derecha, arriba derecha, arriba izquierda)."""
    try:
        import decals_albanchez as S
        q = S.rect_uv(nombre)
    except (ImportError, KeyError):
        return False
    z.quads(B, 'alb_calcas', [P], [[(q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3])]], hacia, color, 'vc', celda=celda)
    return True
