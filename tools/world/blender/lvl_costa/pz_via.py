"""La antigua vía de la costa, a medio desmontar, entre el passeig y el paseo marítimo: explanación de balasto, un tramo con carriles, traviesas
apiladas y lo que ha dejado la obra. Es el paso a cubierto por debajo de la pasarela.

`cota(x, z)` la usa datos.py para el tipo de suelo «via».
"""
import math

import numpy as np

# eje de la vía que queda (x, z) y montones de balasto (x, z, radio, alto)
EJE = [(-150.0, 134.4), (-100.0, 137.2), (-50.0, 139.6), (0.0, 142.2), (50.0, 145.2), (100.0, 148.0), (150.0, 150.8)]
MONTONES = [(-79.0, 141.8, 3.4, 1.35), (-14.0, 138.0, 3.0, 1.2), (71.5, 142.4, 3.6, 1.45)]


def cota(x, z, relieve, D):
    """El LiDAR suavizado con el lomo de balasto (18 cm) a lo largo de la vía y los montones que dejó la obra."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    y = np.array(relieve(x, z), float)
    y = y + .18 * (1 - D._sm(1.5, 2.8, D.a_linea(x, z, EJE)[0].reshape(x.shape)))
    for mx, mz, r, h in MONTONES:
        d = np.hypot(x - mx, (z - mz) * 1.15) / r
        y = y + h * (1 - D._sm(.05, 1.0, d)) * (1 + .10 * D.ruido(x, z, 1.7, 26))
    return y + .02 * D.ruido(x, z, .8, 23)


def guias():
    """Líneas que respeta la malla del suelo: los dos pies y los dos hombros del lomo."""
    from .pz_trazado import desplaza
    P = [(EJE[i][0] + (EJE[i + 1][0] - EJE[i][0]) * k / 8, EJE[i][1] + (EJE[i + 1][1] - EJE[i][1]) * k / 8) for i in range(1, 5) for k in range(8)] + [EJE[5]]
    return [desplaza(P, d) for d in (2.8, 1.5, -1.5, -2.8)]


def finos():
    """Zonas (x, z, radio, paso) que piden vértices más juntos."""
    return [(x, z, r * 1.1, .7) for x, z, r, _ in MONTONES]


def _en(x):
    """Punto del eje de la vía en la abscisa x y su rumbo."""
    for a, c in zip(EJE, EJE[1:]):
        if a[0] <= x <= c[0]:
            k = (x - a[0]) / (c[0] - a[0])
            L = math.dist(a, c)
            return x, a[1] + (c[1] - a[1]) * k, ((c[0] - a[0]) / L, (c[1] - a[1]) / L)


def _carril(B, b, P, tinte):
    """Carril por una polilínea 3D (cota del balasto): patín, alma y cabeza, con la banda de rodadura menos roñosa."""
    sec = [(-.068, .03), (-.060, .055), (-.014, .072), (-.034, .125), (-.034, .165), (.034, .165), (.034, .125), (.014, .072), (.060, .055), (.068, .03)]
    V, uv, n = [], [], len(sec)
    for i, p in enumerate(P):
        a, c = P[max(0, i - 1)], P[min(len(P) - 1, i + 1)]
        L = math.hypot(c[0] - a[0], c[2] - a[2])
        w = (-(c[2] - a[2]) / L, (c[0] - a[0]) / L)
        for k, (u, h) in enumerate(sec):
            V.append((p[0] + w[0] * u, p[1] + h, p[2] + w[1] * u))
            uv.append((i * 3.0, k * .05))
    Q = [[(i * n + k, (i + 1) * n + k, (i + 1) * n + k + 1, i * n + k + 1) for i in range(len(P) - 1)] for k in range(n - 1)]
    for k, T in enumerate(Q):
        a, c, e = (np.array(V[j]) for j in T[0][:3])
        if np.cross(c - a, e - a)[1] < 0 or (k in (3, 5) and np.cross(c - a, e - a) @ np.array([-(P[1][2] - P[0][2]), 0, P[1][0] - P[0][0]]) * (k - 4) < 0):
            T = [t[::-1] for t in T]
        b.malla(B, 'iron', V, T, uv, (.30, .24, .20, 1) if k == 4 else tinte, 'vc')


def _tablon(B, b, c, d, L, an, al, y0, tinte, mat='mp_madera', modo='vc', colision=False):
    """Viga de L × an × al con el eje en d (planta) y la base a y0; sin cara de abajo."""
    yaw = math.atan2(-d[1], d[0])
    B.obox(mat, (c[0], y0, c[1]), (L, al, an), yaw, tinte, modo, 'frlkt')


def construir(B, ctx):
    from . import base as b
    g = b.azar('via')
    y = lambda x, z: float(ctx.suelo(x, z))  # noqa: E731
    oxido, madera = (.20, .095, .055, 1), (.36, .29, .23, 1)
    # lo que queda montado: dos carriles al suroeste y uno suelto hacia el noreste
    for x0, x1, lados in ((-93.0, -36.0, (-.86, .86)), (-24.0, -4.0, ()), (40.0, 64.0, (.86,)), (79.0, 97.0, ())):
        x = x0
        while x < x1:                                      # traviesas, medio comidas por el balasto
            px, pz, d = _en(x)
            n = (-d[1], d[0])
            w = g.uniform(-.06, .06)
            t = g.uniform(.75, 1.1)
            _tablon(B, b, (px, pz), (n[0] + d[0] * w, n[1] + d[1] * w), 2.6, .24, .12, y(px, pz) - .05 + g.uniform(-.015, .02), (madera[0] * t, madera[1] * t, madera[2] * t, 1))
            x += .62 if lados else g.choice((.62, 1.24, 1.9, 3.1))
        for s in lados:
            P = []
            for k in range(int((x1 - x0) / 3) + 1):
                px, pz, d = _en(x0 + 3 * k)
                P.append((px - d[1] * s, y(px, pz), pz + d[0] * s))
            _carril(B, b, P, oxido)
    # traviesas apiladas: el parapeto de la vía
    for i, (x, z, a) in enumerate(((-46.0, 142.6, .15), (-27.5, 140.4, 1.2), (3.5, 145.4, .1), (29.5, 141.6, 1.45), (47.0, 141.6, .2), (88.0, 144.4, 1.3))):
        d, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        y0 = min(y(x + d[0] * u + n[0] * v, z + d[1] * u + n[1] * v) for u in (-1.2, 1.2) for v in (-.7, .7)) - .04
        for k in range(5):                                 # cuatro tongadas de cinco y una suelta encima
            cruz = k % 2
            m = 5 if k < 4 else 2
            for j in range(m):
                s = (j - (m - 1) / 2) * (.52 if cruz else .32) + g.uniform(-.02, .02)
                c = (x + (d if cruz else n)[0] * s, z + (d if cruz else n)[1] * s)
                t = g.uniform(.7, 1.1)
                _tablon(B, b, c, n if cruz else d, 1.55 if cruz else 2.55, .25, .20, y0 + .22 * k, (madera[0] * t, madera[1] * t, madera[2] * t, 1))
        B.collider_obox((x, y0 + .55, z), (2.6, 1.1, 1.55), math.atan2(-d[1], d[0]), 'wood')
        for s in (1, -1):
            ctx.cobertura(x + n[0] * 1.15 * s, z + n[1] * 1.15 * s, n[0] * s, n[1] * s, 1.0)
    # barreras de hormigón y bobinas de tubo rojo de la obra
    for x, z, a in ((-8.0, 144.2, .06), (-5.7, 144.3, .02), (13.0, 139.6, 1.3), (35.8, 146.6, .05), (38.1, 146.7, .06), (56.5, 142.0, -.4), (-60.5, 140.6, .5), (80.0, 147.0, .1)):
        if ctx.prop('jersey_barrier_01', x, z, -a):
            n = (-math.sin(a), math.cos(a))
            for s in (1, -1):
                ctx.cobertura(x + n[0] * .75 * s, z + n[1] * .75 * s, n[0] * s, n[1] * s, .8)
    for i, (x, z, k) in enumerate(((9.6, 143.0, 2), (12.0, 143.9, 1), (62.6, 146.4, 2), (-70.0, 139.0, 1))):
        for j in range(k):
            _bobina(B, b, x + g.uniform(-.05, .05), y(x, z) - .03 + j * .58, z + g.uniform(-.05, .05))
        B.collider_box((x - .8, y(x, z) - .1, z - .8), (x + .8, y(x, z) + .58 * k, z + .8), 'plastic')
        ctx.cobertura(x, z - 1.4, 0, -1, .58 * k)
    # los extremos: valla de obra y barreras donde la explanación sale del mapa
    for x in (-99.0, 99.0):
        z0, z1 = _en(x)[1] - 6.6, _en(x)[1] + 6.4
        k = int((z1 - z0) / 3.5) + 1
        for j in range(k):
            ctx.prop('fence_panel_01', x, z0 + (j + .5) * (z1 - z0) / k, math.pi / 2)


def _bobina(B, b, x, y, z, R=.80, r=.42, h=.58, n=18):
    """Rollo de tubo corrugado, tumbado: corona circular con los flancos abombados."""
    sec = [(r, .06), (r + .10, h - .02), (R - .10, h), (R, h * .72), (R, h * .26), (R - .08, 0.0)]
    P = [(x + q * math.cos(2 * math.pi * i / n), y + v, z + q * math.sin(2 * math.pi * i / n)) for i in range(n) for q, v in sec]
    m = len(sec)
    T = [(i * m + k, i * m + k + 1, ((i + 1) % n) * m + k + 1, ((i + 1) % n) * m + k) for i in range(n) for k in range(m - 1)]
    A = np.array(P)
    out = []
    for t in T:
        N = np.cross(A[t[1]] - A[t[0]], A[t[2]] - A[t[0]])
        c = A[list(t)].mean(0)
        a = math.atan2(c[2] - z, c[0] - x)
        o = c - np.array((x + math.cos(a) * (R + r) / 2, y + h * .4, z + math.sin(a) * (R + r) / 2))
        out.append(t if N @ o > 0 else t[::-1])
    b.malla(B, 'plastic', P, out, [(p[0], p[2]) for p in P], (.42, .045, .03, 1), 'vc', True)
