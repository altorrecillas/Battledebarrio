"""Trasera del ayuntamiento, en Alcalde Juan Franco (fotos 038, 041 y 042): la fuente de ladrillo con sus dos cántaros en el arriate de la
verja, la maceta del rosal y las cajas de botellas del rincón. Marco de la trasera: u desde el este, w hacia la calle."""
import math

import numpy as np

from lvl import geo

from . import base as b
from . import casas_piezas as z
from . import plaza_ayto as ay
from . import plaza_piezas as pp

LADRILLO = (0.56, 0.285, 0.170, 1)
JUNTA = (0.50, 0.40, 0.32, 1)
BARRO = (0.60, 0.29, 0.175, 1)
NEGRO = (0.026, 0.026, 0.028, 1)
C = 2.30                                                                  # centro de la fuente
U0, U1, FONDO = 0.05, 3.42, 1.72                                          # arriate


def revol(B, mat, P0, eje_, perfil, seg, color, celda):
    """Torneado de eje cualquiera: perfil [(radio, distancia a lo largo del eje), …]."""
    P0, e = np.array(P0, float), np.array(eje_, float)
    e /= np.linalg.norm(e)
    a = np.cross(e, (0, 1.0, 0) if abs(e[1]) < 0.9 else (1.0, 0, 0))
    a /= np.linalg.norm(a)
    c = np.cross(e, a)
    t = np.arange(seg + 1) * 2 * math.pi / seg
    R, S = np.array([p[0] for p in perfil]), np.array([p[1] for p in perfil])
    d = np.cos(t)[:, None] * a + np.sin(t)[:, None] * c
    P = P0 + S[:, None, None] * e + R[:, None, None] * d[None]
    dr, ds = np.gradient(R), np.gradient(S)
    N = ds[:, None, None] * d[None] - dr[:, None, None] * e
    N /= np.maximum(1e-9, np.linalg.norm(N, axis=-1, keepdims=True))
    q = lambda A: np.stack([A[:-1, :-1], A[:-1, 1:], A[1:, 1:], A[1:, :-1]], 2).reshape(-1, 4, 3)  # noqa: E731
    Q, M = q(P), q(N)
    ok = np.linalg.norm(Q[:, 2] - Q[:, 0], axis=1) > 1e-6
    z.quads(B, mat, Q[ok], None, M.mean(1)[ok], color, 'vc', M[ok], celda)


def piedra(B, o, radio, alto, r, color, celda):
    """Canto grande sin tallar."""
    n = 7
    a0 = r.uniform(0, 6)
    A = [[(radio * k * r.uniform(0.82, 1.1) * math.cos(a0 + i * 2 * math.pi / n), h * alto, radio * k * r.uniform(0.82, 1.1) * math.sin(a0 + i * 2 * math.pi / n)) for i in range(n)]
         for k, h in ((0.92, 0.0), (1.0, 0.35), (0.72, 0.78))]
    pts = [tuple(o[j] + p[j] for j in range(3)) for f in A for p in f] + [(o[0] + radio * 0.08, o[1] + alto, o[2])]
    tris = []
    for f in range(2):
        for i in range(n):
            j = (i + 1) % n
            tris += [(f * n + i, (f + 1) * n + i, (f + 1) * n + j), (f * n + i, (f + 1) * n + j, f * n + j)]
    tris += [(2 * n + i, 3 * n, 2 * n + (i + 1) % n) for i in range(n)]
    b.malla(B, 'stone_smooth', pts, tris, [(p[0] + p[1] * 0.7, p[2] + p[1] * 0.7) for p in pts], color, 'vc', False, celda=celda)


def fuente(B, fr, sv, celda):
    r = b.azar('h12')
    g = sv(C)
    rep = g + 0.64                                                        # repisa
    # ---- cuerpo bajo: laja ocre a trozos sobre mortero rosado
    a, wb = 0.60, 0.30
    z.caja(B, 'alb_cal', fr, C - a, C + a, g - 0.2, rep - 0.03, 0, wb, (0.44, 0.31, 0.235, 1), 'frl', celda=celda)
    fil, col = 4, 6
    J = [[(C - a + 2 * a * (i + (0 if i in (0, col) else r.uniform(-0.28, 0.28))) / col, g + 0.02 + (rep - 0.06 - g) * (k + (0 if k in (0, fil) else r.uniform(-0.25, 0.25))) / fil) for i in range(col + 1)] for k in range(fil + 1)]
    for k in range(fil):
        for i in range(col):
            q = [J[k][i], J[k][i + 1], J[k + 1][i + 1], J[k + 1][i]]
            c = (sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4)
            if r.random() < 0.12:
                continue
            q = [(c[0] + (p[0] - c[0]) * r.uniform(0.74, 0.9), c[1] + (p[1] - c[1]) * r.uniform(0.72, 0.9)) for p in q]
            t = r.choice([(1.0, 0.86, 0.66), (0.95, 0.76, 0.52), (0.80, 0.66, 0.60), (1.0, 0.95, 0.80)])
            f = r.uniform(0.62, 0.95)
            pp.placa(B, 'stone_smooth', fr, q, wb - 0.01, wb + r.uniform(0.006, 0.016), (t[0] * f, t[1] * f, t[2] * f, 1), celda)
    z.caja(B, 'alb_cal', fr, C - a - 0.03, C + a + 0.03, rep - 0.035, rep, 0, wb + 0.035, (0.46, 0.125, 0.075, 1), 'frltb', celda=celda)
    # ---- medio punto de baldosa de barro con tacos hundidos
    r0, wf = 0.455, 0.10
    semi = [(C - r0, rep)] + [(C + r0 * math.cos(x), rep + r0 * math.sin(x)) for x in np.linspace(0, math.pi, 21)][:-1]
    semi = semi[1:] + semi[:1]
    hx, hy = 0.036, 0.030
    H = []
    for i in range(-8, 9):
        for j in range(-4, 5):
            u, v = C + 0.02 - 0.10 * i + 0.29 * j, rep + 0.20 + 0.10 * i + 0.09 * j
            if v > rep + 0.05 and math.hypot(abs(u - C) + hx, v + hy - rep) < r0 - 0.015:
                H.append((u, v))
    pts, tris = b.triangula([semi] + [[(u - hx, v - hy), (u + hx, v - hy), (u + hx, v + hy), (u - hx, v + hy)] for u, v in H])
    b.malla(B, 'alb_cal', [fr.p(u, v, wf) for u, v in pts], tris, [(fr.u0 + u, v) for u, v in pts], BARRO, 'vc', celda=celda)
    P, N, K = [], [], []
    for u, v in H:
        q = [(u - hx, v - hy), (u + hx, v - hy), (u + hx, v + hy), (u - hx, v + hy)]
        P.append([fr.p(*p, wf - 0.055) for p in q])
        N.append(fr.W)
        K.append((0.10, 0.055, 0.035, 1))
        for (p, s), d in zip(zip(q, q[1:] + q[:1]), ((0, 1), (-1, 0), (0, -1), (1, 0))):
            P.append([fr.p(*p, wf), fr.p(*s, wf), fr.p(*s, wf - 0.055), fr.p(*p, wf - 0.055)])
            N.append(np.array(fr.U) * d[0] + np.array(fr.V) * d[1])
            K.append((0.30, 0.15, 0.09, 1))
        for du, dv, L in ((-0.10, 0.10, 0.141), (0.29, 0.09, 0.304)):     # juntas entre tacos
            m = (u + du / 2, v + dv / 2)
            if math.hypot(m[0] - C, m[1] - rep) > r0 - 0.06 or m[1] < rep + 0.03:
                continue
            e = np.array((du, dv)) / L
            n = np.array((-e[1], e[0])) * 0.004
            p0, p1 = np.array((u, v)) + e * 0.045, np.array((u + du, v + dv)) - e * 0.045
            P.append([fr.p(*(p0 - n), wf + 0.0015), fr.p(*(p1 - n), wf + 0.0015), fr.p(*(p1 + n), wf + 0.0015), fr.p(*(p0 + n), wf + 0.0015)])
            N.append(fr.W)
            K.append((0.42, 0.33, 0.26, 1))
    z.quads(B, 'alb_cal', P, None, N, np.array(K), 'vc', celda=celda)
    pp.rosca(B, fr, (C, rep), r0, 0.59, 0.0, math.pi, 0.0, 0.155, LADRILLO, JUNTA, r, celda, pieza=0.048, llaga=0.013)
    # ---- cántaros tumbados en la repisa, con la boca hacia el centro
    U, V, W = (np.array(k, float) for k in (fr.U, fr.V, fr.W))
    for s in (1, -1):
        e = U * s - V * 0.28 + W * 0.16
        o = fr.p(C - s * 0.565, rep + 0.150, 0.205)
        revol(B, 'alb_cal', o, e, [(0.001, 0), (0.055, 0.004), (0.072, 0.02), (0.108, 0.07), (0.128, 0.13), (0.126, 0.18), (0.104, 0.235), (0.066, 0.275), (0.044, 0.295), (0.041, 0.33), (0.056, 0.352), (0.058, 0.362), (0.044, 0.360), (0.036, 0.31)], 14, (0.62, 0.41, 0.29, 1), celda)
        e = e / np.linalg.norm(e)
        for k in (1, -1):                                                 # dos asas
            q = np.cross(e, W) * k
            q /= np.linalg.norm(q)
            z.tubo(B, 'alb_cal', [np.array(o) + e * x + q * h for x, h in ((0.205, 0.112), (0.235, 0.140), (0.285, 0.128), (0.335, 0.075), (0.345, 0.050))], 0.012, 5, (0.62, 0.41, 0.29, 1), celda=celda)
        z.tubo(B, 'plastic', [np.array(o) + e * 0.30, np.array(o) + e * 0.385], 0.016, 6, (0.30, 0.30, 0.30, 1), celda=celda)
    # ---- pila de ladrillo de canto, con agua
    A, D, h, gr = 0.72, 0.80, 0.30, 0.13
    n = 26
    en = lambda x, d: (C + (A - d) * math.cos(x), wb + (D - d) * math.sin(x))  # noqa: E731
    P, N, K = [], [], []
    y1 = g + h
    for i in range(n):
        x0, x1 = math.pi * i / n + 0.006, math.pi * (i + 1) / n - 0.006
        f = r.uniform(0.75, 1.1)
        k = (min(1, 0.52 * f), 0.32 * f, 0.225 * f, 1)
        dy = r.uniform(-0.004, 0.004)
        q = [en(x0, 0), en(x1, 0), en(x1, gr), en(x0, gr)]
        T = [fr.p(p[0], y1 + dy, p[1]) for p in q]
        P.append(T)
        N.append((0, 1, 0))
        m = (x0 + x1) / 2
        o = U * math.cos(m) + W * math.sin(m)
        for p, s, d, lo in ((0, 1, o, 0.12), (3, 2, -o, 0.12)):
            P.append([fr.p(q[p][0], y1 - lo, q[p][1]), fr.p(q[s][0], y1 - lo, q[s][1]), T[s], T[p]])
            N.append(d)
        K += [k] * 3
    z.quads(B, 'alb_cal', P, None, N, np.array(K), 'vc', celda=celda)
    P, N = [], []
    m = 13
    for i in range(m):
        x0, x1 = math.pi * i / m, math.pi * (i + 1) / m
        o = U * math.cos((x0 + x1) / 2) + W * math.sin((x0 + x1) / 2)
        for d, lo, hi, s in ((0.008, g - 0.25, y1 - 0.007, 1), (gr - 0.008, g, y1 - 0.007, -1)):
            p, q = en(x0, d), en(x1, d)
            P.append([fr.p(p[0], lo, p[1]), fr.p(q[0], lo, q[1]), fr.p(q[0], hi, q[1]), fr.p(p[0], hi, p[1])])
            N.append(o * s)
        q = [en(x0, 0.008), en(x1, 0.008), en(x1, gr - 0.008), en(x0, gr - 0.008)]
        P.append([fr.p(p[0], y1 - 0.007, p[1]) for p in q])
        N.append((0, 1, 0))
    z.quads(B, 'alb_cal', P, None, N, (0.40, 0.32, 0.26, 1), 'vc', celda=celda)
    pila = [en(math.pi * i / m, gr - 0.02) for i in range(m + 1)]
    pts, tris = b.triangula([pila if pp._area(pila) > 0 else pila[::-1]])
    for mat, y, c, modo in (('alb_cal', g + 0.03, (0.36, 0.22, 0.10, 1), 'vc'), ('water', y1 - 0.09, (1, 1, 1, 1), 'nb')):
        V3 = [fr.p(u, y, w) for u, w in pts]
        t = [k if np.cross(np.array(V3[k[1]]) - V3[k[0]], np.array(V3[k[2]]) - V3[k[0]])[1] > 0 else k[::-1] for k in tris]
        b.malla(B, mat, V3, t, [(fr.u0 + u, w) for u, w in pts], c, modo, celda=celda)
    # tiesto pintado con su piedra y otra piedra suelta
    o = fr.p(C - 0.24, g + 0.10, wb + 0.26)
    pp.torno(B, 'paint', o, [(0.085, 0.0), (0.108, 0.10), (0.126, 0.185)], 14, (0.62, 0.55, 0.42, 1), celda)
    pp.torno(B, 'paint', o, [(0.127, 0.185), (0.140, 0.192), (0.142, 0.212), (0.128, 0.216), (0.118, 0.19)], 14, (0.025, 0.06, 0.26, 1), celda)
    pp.torno(B, 'paint', o, [(0.1035, 0.07), (0.1155, 0.125)], 14, (0.50, 0.19, 0.06, 1), celda)
    pp.torno(B, 'water', o, [(0.12, 0.19), (0.001, 0.191)], 10, (1, 1, 1, 1), celda, modo='nb')
    piedra(B, (o[0], o[1] + 0.13, o[2]), 0.070, 0.24, r, (0.95, 0.86, 0.66, 1), celda)
    piedra(B, fr.p(C + 0.12, g + 0.10, wb + 0.50), 0.095, 0.23, r, (1.0, 0.92, 0.76, 1), celda)
    for i in range(26):                                                   # guijarros blancos asomando
        x, d = r.uniform(0.15, 2.9), r.uniform(gr + 0.03, 0.30)
        u, w = en(x, d)
        s, y = r.uniform(0.012, 0.024), y1 - 0.092
        q = [fr.p(u + s * math.cos(k * 1.5708 + x) * 1.3, y, w + s * math.sin(k * 1.5708 + x)) for k in range(4)]
        t = fr.p(u, y + s * 0.8, w)
        v = [(k, (k + 1) % 4, 4) for k in range(4)]
        P4 = q + [t]
        v = [k if np.cross(np.array(P4[k[1]]) - P4[k[0]], np.array(P4[k[2]]) - P4[k[0]])[1] > 0 else k[::-1] for k in v]
        b.malla(B, 'alb_cal', P4, v, [(0, 0)] * 5, pp.por((0.85, 0.82, 0.76), r.uniform(0.6, 1)), 'vc', celda=celda)
    B.wear.append(dict(t='splash', p0=fr.p(C - .75, g, wb), U=(fr.U[0], fr.U[2]), W=(fr.W[0], fr.W[2]), len=1.5, h=(.15, .5), k=0.5, s=12))


def verja(B, ctx, fr, celda):
    """Bordillo blanco y verja de 95 cm con sus nudos de fundición."""
    linea = [(U0, FONDO), (U1, FONDO), (U1, 0.0)]
    P, K = [], []
    for (a, c), (d, e) in zip(linea, linea[1:]):
        L = math.hypot(d - a, e - c)
        t, n = ((d - a) / L, (e - c) / L), ((e - c) / L, -(d - a) / L)
        if n[1] < 0 or (abs(n[1]) < 1e-6 and n[0] < 0):
            n = (-n[0], -n[1])
        suelo = lambda s: float(ctx.suelo(*np.array(fr.p(a + t[0] * s, 0, c + t[1] * s))[[0, 2]]))  # noqa: B023,E731
        y = lambda s: suelo(0) + (suelo(L) - suelo(0)) * s / L + 0.13  # noqa: B023,E731
        p = lambda s, h, w=0.0: np.array(fr.p(a + t[0] * s + n[0] * w, y(s) + h, c + t[1] * s + n[1] * w))  # noqa: B023,E731
        N3 = np.array(fr.U) * n[0] + np.array(fr.W) * n[1]
        T3 = np.array(fr.U) * t[0] + np.array(fr.W) * t[1]
        s0, s1 = -0.075, L + 0.075
        z.quads(B, 'alb_cal', [[p(s0, -0.4, 0.075), p(s1, -0.4, 0.075), p(s1, 0, 0.075), p(s0, 0, 0.075)], [p(s0, -0.4, -0.075), p(s1, -0.4, -0.075), p(s1, 0, -0.075), p(s0, 0, -0.075)],
                               [p(s0, 0, 0.075), p(s1, 0, 0.075), p(s1, 0, -0.075), p(s0, 0, -0.075)]], None, [N3, -N3, (0, 1, 0)], (0.90, 0.89, 0.85, 1), 'vc', celda=celda)
        for h, k in ((0.94, 0.030), (0.72, 0.026), (0.075, 0.026)):
            q = k / 2
            for (w0, h0), (w1, h1), m in (((q, -q), (q, q), N3), ((-q, -q), (-q, q), -N3), ((-q, q), (q, q), (0, 1, 0)), ((-q, -q), (q, -q), (0, -1, 0))):
                P.append([p(0, h + h0, w0), p(L, h + h0, w0), p(L, h + h1, w1), p(0, h + h1, w1)])
                K.append(m)
        n_ = int(L / 0.118)
        for i in range(n_ + 1):
            s = L * i / n_
            alto, g = (0.94, 0.015) if i % 9 == 0 or i == n_ else (0.72, 0.008)
            lo = 0.0 if alto > 0.9 else 0.075
            for w0, m in ((g, N3), (-g, -N3)):
                P.append([p(s - g, lo, w0), p(s + g, lo, w0), p(s + g, alto, w0), p(s - g, alto, w0)])
                K.append(m)
            for x, m in ((g, T3), (-g, -T3)):
                P.append([p(s + x, lo, -g), p(s + x, lo, g), p(s + x, alto, g), p(s + x, alto, -g)])
                K.append(m)
            if alto < 0.9:
                pp.torno(B, 'iron', p(s, 0.0), [(0.009, 0.20), (0.017, 0.215), (0.010, 0.23), (0.018, 0.262), (0.010, 0.294), (0.017, 0.309), (0.009, 0.324)], 6, NEGRO, celda)
        q = [p(0, -0.3), p(L, -0.3), p(L, 0.94), p(0, 0.94)]
        b.col_tris(B, q, [(0, 1, 2), (0, 2, 3)], 'metal')
    z.quads(B, 'iron', P, None, K, NEGRO, 'vc', celda=celda)


def arriate(B, ctx, fr, sv, celda):
    ctx_y = lambda u, w: float(ctx.suelo(*np.array(fr.p(u, 0, w))[[0, 2]])) + 0.075  # noqa: E731
    G = [[(U0 + (U1 - U0) * i / 5, FONDO * j / 3) for i in range(6)] for j in range(4)]
    V3 = [fr.p(u, ctx_y(u, w), w) for f in G for u, w in f]
    F = [(j * 6 + i, j * 6 + i + 1, (j + 1) * 6 + i + 1, (j + 1) * 6 + i) for j in range(3) for i in range(5)]
    F = [k if np.cross(np.array(V3[k[1]]) - V3[k[0]], np.array(V3[k[2]]) - V3[k[0]])[1] > 0 else k[::-1] for k in F]
    b.malla(B, 'alb_tierra', V3, F, [(p[0], -p[2]) for p in V3], (0.72, 0.62, 0.50, 1), 'vc', celda=celda)
    pon = lambda pid, u, w, yaw, k, dy=0.0: B.kitprop(pid, fr.p(u, ctx_y(u, w) + dy, w), yaw, k)  # noqa: E731
    pon('esparto_01', 3.14, 0.60, 0.4, 1.7)                              # la mata alta va junto al arco y no tapa la fuente
    pon('pot_gitanilla_01', 1.12, 0.55, 1.0, 0.95)
    pon('pot_geraniums_01', 0.62, 1.10, 2.0, 1.0)
    pon('dry_shrub_02', 0.55, 0.45, 0.5, 0.9)
    pon('pot_basil_01', 1.25, 1.35, 0.2, 0.85)


def rincon(B, ctx, fr, sv, celda):
    """Rosal en su maceta de barro y tres cajas de botellas."""
    r = b.azar('cajas h12')
    u, w = 9.55, 0.50
    y = float(ctx.suelo(*np.array(fr.p(u, 0, w))[[0, 2]]))
    pp.torno(B, 'alb_cal', fr.p(u, y, w), [(0.150, 0.0), (0.168, 0.02), (0.205, 0.20), (0.222, 0.36), (0.205, 0.44), (0.198, 0.46), (0.226, 0.475), (0.230, 0.52), (0.205, 0.525), (0.195, 0.47)], 18, (0.46, 0.20, 0.13, 1), celda)
    pp.torno(B, 'alb_cal', fr.p(u, y, w), [(0.200, 0.468), (0.10, 0.476), (0.001, 0.480)], 14, (0.075, 0.050, 0.032, 1), celda)            # tierra de la maceta
    B.kitprop('almond_tree_02', fr.p(u, y + 0.42, w), 0.7, 0.33)
    q = [fr.p(u + a, y + h, w + c) for a, c in ((-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)) for h in (0, 0.55)]
    b.col_tris(B, q, [v for k in range(4) for v in ((2 * k, 2 * ((k + 1) % 4), 2 * ((k + 1) % 4) + 1), (2 * k, 2 * ((k + 1) % 4) + 1, 2 * k + 1))] + [(1, 3, 5), (1, 5, 7)], 'tile')
    verde = (0.010, 0.030, 0.020, 1)
    for i, (u, w, k, giro) in enumerate(((8.28, 0.21, 0, 0.05), (8.74, 0.23, 0, -0.04), (8.80, 0.22, 1, 0.06))):
        y = float(ctx.suelo(*np.array(fr.p(u, 0, w))[[0, 2]])) + 0.275 * k
        f = fr.sub(u, y, w)
        c, s = math.cos(giro), math.sin(giro)
        P = lambda a, h, d: tuple(np.array(f.O) + np.array(f.U) * (a * c - d * s) + np.array((0, h, 0)) + np.array(f.W) * (a * s + d * c))  # noqa: B023,E731
        X, Z, H = 0.205, 0.145, 0.265
        U, W = np.array(f.U) * c + np.array(f.W) * s, np.array(f.W) * c - np.array(f.U) * s
        Q, N, K = [], [], []

        def cara(eu, L, e, n):
            """una cara de la caja: marco, tabla rehundida y asa"""
            p = lambda a, h, d: P(*(a * eu[0] + e[0] * d, h, a * eu[1] + e[1] * d))  # noqa: B023,E731
            for a0, a1, h0, h1, d in ((-L, L, 0.0, 0.035, 0), (-L, L, H - 0.04, H, 0), (-L, -L + 0.03, 0.035, H - 0.04, 0), (L - 0.03, L, 0.035, H - 0.04, 0), (-L + 0.03, L - 0.03, 0.035, H - 0.04, -0.012)):
                Q.append([p(a0, h0, 1 + d / (Z if abs(e[1]) else X)), p(a1, h0, 1 + d / (Z if abs(e[1]) else X)), p(a1, h1, 1 + d / (Z if abs(e[1]) else X)), p(a0, h1, 1 + d / (Z if abs(e[1]) else X))])
                N.append(n)
                K.append(verde if d == 0 else tuple(v * 0.7 for v in verde[:3]) + (1,))
            Q.append([p(-0.05, H - 0.085, 1.0), p(0.05, H - 0.085, 1.0), p(0.05, H - 0.055, 1.0), p(-0.05, H - 0.055, 1.0)])
            N.append(n)
            K.append((0.002, 0.003, 0.003, 1))
        cara((1, 0), X, (0, Z), W)
        cara((1, 0), X, (0, -Z), -W)
        cara((0, 1), Z, (X, 0), U)
        cara((0, 1), Z, (-X, 0), -U)
        Q += [[P(-X, H, Z), P(X, H, Z), P(X, H, Z - 0.02), P(-X, H, Z - 0.02)], [P(-X, H, -Z), P(X, H, -Z), P(X, H, -Z + 0.02), P(-X, H, -Z + 0.02)], [P(-X, H, -Z), P(-X, H, Z), P(-X + 0.02, H, Z), P(-X + 0.02, H, -Z)],
              [P(X, H, -Z), P(X, H, Z), P(X - 0.02, H, Z), P(X - 0.02, H, -Z)], [P(-X + 0.02, H - 0.13, -Z + 0.02), P(X - 0.02, H - 0.13, -Z + 0.02), P(X - 0.02, H - 0.13, Z - 0.02), P(-X + 0.02, H - 0.13, Z - 0.02)]]
        N += [(0, 1, 0)] * 5
        K += [verde] * 4 + [(0.003, 0.004, 0.003, 1)]
        z.quads(B, 'plastic', Q, None, N, np.array(K), 'vc', celda=celda)
        if i != 1:                                                        # botellas en las que no tienen otra encima
            for a in range(5):
                for d in range(3):
                    if r.random() < 0.8:
                        pp.torno(B, 'plastic', P(-0.152 + 0.076 * a, H - 0.13, -0.09 + 0.09 * d), [(0.028, 0.0), (0.028, 0.02), (0.014, 0.075), (0.0135, 0.115), (0.001, 0.116)], 6, (0.030, 0.012, 0.004, 1), celda)
        q = [P(a, h, d) for a, d in ((-X, -Z), (X, -Z), (X, Z), (-X, Z)) for h in (0, H)]
        b.col_tris(B, q, [v for k_ in range(4) for v in ((2 * k_, 2 * ((k_ + 1) % 4), 2 * ((k_ + 1) % 4) + 1), (2 * k_, 2 * ((k_ + 1) % 4) + 1, 2 * k_ + 1))] + [(1, 3, 5), (1, 5, 7)], 'wood')


def construye(B, ctx):
    n = B.tri_count
    fr, _W = b.marco(ay.TO, ay.TE, 0.0)
    celda = geo.cell_of(-33.0, 69.0)
    s = [(u, float(ctx.suelo(*np.array(fr.p(u, 0, 0.25))[[0, 2]]))) for u in np.linspace(0, 10.4, 12)]
    sv = lambda u: float(np.interp(u, *zip(*s)))  # noqa: E731
    fuente(B, fr, sv, celda)
    verja(B, ctx, fr, celda)
    arriate(B, ctx, fr, sv, celda)
    rincon(B, ctx, fr, sv, celda)
    print(f'[plaza] fuente de la trasera {B.tri_count - n} triángulos')
