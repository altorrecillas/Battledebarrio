"""El barranco del pinar, al borde sur de la plaza: ladera de verdad (LiDAR) con las sendas talladas para poder jugarlo, y lo que lleva dentro.

`cota(x, z)` la usa datos.py para el tipo de suelo «barranco» y `tono(x, z)`, terreno.py para pintar la tierra pisada. Las sendas son
licencia: el sitio real no se puede bajar andando. Se apartan del relieve lo justo para que ninguna pase del 40 % de pendiente en su eje.
"""
import math

import numpy as np

# sendas: puntos (x, z, cota) y ancho llano. Cabecera (desde Tortosa), fondo, este (desde la explanada del passeig), patio (el paso entre
# tapias hacia la avenida del Mar) y salida a la vía
SENDAS = [
    dict(id='cabecera', ancho=2.6, eje=[(-61.6, 46.4, 20.32), (-62.2, 47.6, 20.24), (-65.4, 49.8, 19.35), (-70.5, 51.6, 17.95), (-75.4, 54.2, 16.45), (-76.9, 58.0, 15.25), (-75.2, 63.0, 13.75), (-73.6, 69.0, 12.05), (-73.8, 76.0, 10.35)]),
    dict(id='fondo', ancho=3.4, eje=[(-73.8, 76.0, 10.35), (-75.6, 84.0, 9.65), (-77.0, 94.0, 9.30), (-79.6, 104.0, 9.10), (-83.0, 112.0, 8.65)]),
    dict(id='este', ancho=2.4, eje=[(-52.0, 120.6, 18.15), (-57.4, 117.4, 18.38), (-61.2, 114.6, 17.80), (-64.8, 110.0, 16.60), (-66.6, 104.0, 15.20), (-68.2, 97.0, 13.60), (-69.8, 89.0, 11.75), (-73.0, 81.0, 9.95)]),
    dict(id='patio', ancho=2.2, eje=[(-61.2, 114.6, 17.80), (-61.9, 110.4, 17.95), (-61.3, 104.6, 18.30), (-59.6, 100.0, 18.72), (-56.6, 97.6, 18.85)]),
    dict(id='salida', ancho=2.6, eje=[(-83.0, 112.0, 8.65), (-85.0, 116.5, 9.60), (-83.5, 121.5, 11.0), (-78.0, 124.2, 12.75), (-71.5, 126.0, 14.75), (-65.0, 128.5, 16.25), (-60.0, 131.5, 16.95), (-54.0, 134.5, 17.25)]),
]
BOCA = (-76.4, 118.6, 7.62)                              # tubo que pasa el agua bajo la vía: centro del muro (cara al norte) y cota del cauce


def densa(q, paso=1.0):
    """Eje de una senda a pasos cortos, con la cota suavizada para que no haga escalones: [(x, z, y)]."""
    E = np.array(q['eje'], float)
    S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(E[:, :2], axis=0).T))))
    s = np.linspace(0, S[-1], max(2, int(round(S[-1] / paso)) + 1))
    P = np.stack([np.interp(s, S, E[:, k]) for k in range(3)], 1)
    for _ in range(3):
        P[1:-1] = P[1:-1] * .5 + (P[:-2] + P[2:]) * .25
    return P


def cota(x, z, relieve, D):
    """relieve(x, z): el LiDAR suavizado. Las sendas mandan en su ancho y se funden con la ladera en dos metros y pico."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    y = np.array(relieve(x, z), float)
    y = y + .05 * D.ruido(x, z, 1.9, 21) + .025 * D.ruido(x, z, .7, 22)
    y = np.where(z > BOCA[1] + .2, np.maximum(y, BOCA[2] + 2.45 * (1 - D._sm(2.6, 5.4, np.abs(x - BOCA[0]))) - .1), y)      # tierra detrás del muro de la boca
    num, den, mejor = np.zeros(x.shape), np.zeros(x.shape), np.zeros(x.shape)
    for q in SENDAS:
        P = densa(q)
        d, s = D.a_linea(x, z, P[:, :2])
        d, s = d.reshape(x.shape), s.reshape(x.shape)
        S = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))))
        w = q['ancho'] / 2
        f = 1 - D._sm(w, w + 2.4, d)
        p = f / (np.maximum(d - w, 0) + .15) ** 2              # donde se juntan dos sendas manda la que se pisa
        num, den, mejor = num + p * np.interp(s, S, P[:, 2]), den + p, np.maximum(mejor, f)
    return np.where(mejor > 0, y * (1 - mejor) + num / np.maximum(den, 1e-9) * mejor, y)


def tono(x, z, D):
    """Aclara la tierra pisada de las sendas (borde irregular) y oscurece la umbría del pinar."""
    d = np.full(np.shape(x), 9.0)
    for q in SENDAS:
        d = np.minimum(d, D.a_linea(x, z, densa(q)[:, :2])[0].reshape(np.shape(x)) - q['ancho'] / 2)
    return .74 + .10 * D.ruido(x, z, 3.1, 24) + .52 * (1 - D._sm(-.5, .9, d + .5 * D.ruido(x, z, 1.1, 25)))


def guias():
    """Líneas que la malla del suelo tiene que respetar: bordes de las sendas y las dos caras del muro de la boca."""
    from .pz_trazado import desplaza
    out = []
    for q in SENDAS:
        P = [tuple(p) for p in densa(q, 1.6)[:, :2].tolist()]
        out += [desplaza(P, q['ancho'] / 2), desplaza(P, -q['ancho'] / 2)]
    x, z, _ = BOCA
    return out + [[(x + u, z + v) for u in (-5.4, -2.6, 0.0, 2.6, 5.4)] for v in (.08, .42)]


# ------------------------------------------------------------------------------------------------ lo que se levanta dentro
GALVA = (.42, .44, .45, 1.0)


def _piedra(B, b, x, y, z, r, clave):
    """Bolo de veinte caras, aplastado y girado, con su colisión."""
    g, t = b.azar('bolo', clave), (1 + 5 ** .5) / 2
    V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    a, k = g.random() * 6.28, r / 1.9
    ex, ey = g.uniform(1.0, 1.35), g.uniform(.68, .85)
    P = []
    for v in V:
        q = g.uniform(.86, 1.12) * k
        u, w = v[0] * q * ex, v[2] * q
        P.append((x + u * math.cos(a) - w * math.sin(a), y + v[1] * q * ey + r * .28, z + u * math.sin(a) + w * math.cos(a)))
    c = g.uniform(.80, 1.0)
    for f in F:                                            # cara a cara: canto vivo y textura sin estirar (la tierra ya colisiona sola)
        B.poly('mp_tierra', [P[i] for i in f], (c * .86, c * .92, c, 1), 'vc')


def _tronco(B, b, p, q, r0, r1, n=8):
    """Tronco tumbado de p a q (puntos 3D de su eje), con las dos testas y colisión."""
    d = [q[i] - p[i] for i in range(3)]
    L = math.sqrt(sum(v * v for v in d))
    d = [v / L for v in d]
    h = math.hypot(d[0], d[2])
    u = (-d[2] / h, 0.0, d[0] / h)
    w = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
    P, uv = [], []
    for c, r, s in ((p, r0, 0.0), (q, r1, L)):
        for i in range(n):
            a = 2 * math.pi * i / n
            P.append(tuple(c[k] + r * (math.cos(a) * u[k] + math.sin(a) * w[k]) for k in range(3)))
            uv.append((r0 * a, s))
    T = [t for i in range(n) for j in ((i + 1) % n,) for t in ((i, j, n + j), (i, n + j, n + i))] + [(0, i + 1, i) for i in range(1, n - 1)] + [(n, n + i, n + i + 1) for i in range(1, n - 1)]
    c = [(p[k] + q[k]) / 2 for k in range(3)]
    A = np.array(P)
    out = []
    for t in T:                                            # todas las caras, hacia fuera
        N = np.cross(A[t[1]] - A[t[0]], A[t[2]] - A[t[0]])
        m = A[list(t)].mean(0) - np.array(c)
        out.append(t if N @ m > 0 else t[::-1])
    b.malla(B, 'mp_madera', P, out, uv, (.50, .62, .80, 1), 'vc')
    b.col_tris(B, P, out, 'wood')


def _baranda(B, b, P, alto=1.0, cada=2.4, hilos=(.98, .55), r=.024, color=GALVA, colision=True):
    """Barandilla de tubo: postes y dos barras (o alambres), por una polilínea 3D a la cota de su pie."""
    pts = [P[0]]
    for a, c in zip(P, P[1:]):
        k = max(1, int(math.dist(a, c) / cada + .5))
        pts += [tuple(a[i] + (c[i] - a[i]) * j / k for i in range(3)) for j in range(1, k + 1)]
    for h in hilos:
        B.tube('iron', [(p[0], p[1] + h * alto, p[2]) for p in pts], r if h > .9 else r * .6, seg=4, color=color, smooth=False)
    for p in pts:
        B.box('iron', (p[0] - r, p[1] - .15, p[2] - r), (p[0] + r, p[1] + alto, p[2] + r), color, 'vc', 'frlk')
    if colision:
        for a, c in zip(pts, pts[1:]):
            v = [a, c, (c[0], c[1] + alto, c[2]), (a[0], a[1] + alto, a[2])]
            b.col_tris(B, v, [(0, 1, 2), (0, 2, 3)], 'metal')


def _boca(B, b, ctx):
    x, z, y = BOCA
    X = [x + u for u in (-5.4, -2.6, 0.0, 2.6, 5.4)]
    alto = [y + .55, y + 2.5, y + 2.7, y + 2.5, y + .55]
    f, t = z, z + .5
    P = lambda zz, H: [(a, h, zz) for a, h in zip(X, H)]  # noqa: E731
    pie = [y - 1.2] * 5
    b.cinta(B, 'mp_hormigon', P(f, pie)[::-1], P(f, alto)[::-1], colision='concrete')          # cara vista, al norte
    b.cinta(B, 'mp_hormigon', P(t, pie), P(t, alto), colision='concrete')
    b.cinta(B, 'mp_hormigon', P(f, alto)[::-1], P(t, alto)[::-1], modo='vc', colision='concrete')
    n, R, c = 16, .85, (x, y + 1.0)                        # el tubo asoma un palmo y se pierde en lo negro
    an = lambda r, zz: [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n), zz) for i in range(n)]  # noqa: E731
    V = an(R + .12, f) + an(R + .12, f - .28) + an(R, f - .28) + an(R, f - .02)
    T, col = [], []
    for k in range(3):
        T += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    A = np.array(V)
    ori = []
    for j, q in enumerate(T):
        N = np.cross(A[q[1]] - A[q[0]], A[q[2]] - A[q[0]])
        m = A[list(q)].mean(0) - np.array((c[0], c[1], f - .14))
        bien = N[2] < 0 if j // n == 1 else (N @ (m * (1, 1, 0)) > 0) == (j // n == 0)
        ori.append(q if bien else q[::-1])
    b.malla(B, 'mp_hormigon', V, ori, [(p[0], p[1]) for p in V], (.8, .8, .78, 1), 'vc')
    b.malla(B, 'mp_hormigon', V[3 * n:], [tuple(range(n - 1, -1, -1)) if np.cross(A[3 * n + 1] - A[3 * n], A[3 * n + 2] - A[3 * n])[2] > 0 else tuple(range(n))], [(p[0], p[1]) for p in V[3 * n:]], (.015, .015, .015, 1), 'vc')


def construir(B, ctx):
    from . import base as b
    from . import datos as D
    from . import pz_trazado as PZ
    g = b.azar('barranco')
    y = lambda x, z: float(ctx.suelo(x, z))  # noqa: E731
    en = lambda L: [(px, y(px, pz), pz) for px, pz in L]  # noqa: E731

    def tramo(L, paso=2.4):                                # polilínea que sigue el suelo
        out = [L[0]]
        for a, c in zip(L, L[1:]):
            k = max(1, int(math.dist(a, c) / paso + .5))
            out += [(a[0] + (c[0] - a[0]) * j / k, a[1] + (c[1] - a[1]) * j / k) for j in range(1, k + 1)]
        return en(out)
    # barandilla de la calle de Tortosa, con el hueco por donde baja la senda
    _baranda(B, b, tramo([(-79.2, 46.4), (-64.3, 46.4)]))
    _baranda(B, b, tramo([(-60.0, 46.4), (-57.6, 46.4)]))
    # valla de alambre del lado de los jardines: cierra el mapa por el suroeste
    _baranda(B, b, tramo([(-79.2, 46.4), (-80.0, 53.8), (-83.0, 56.4), (-88.0, 60.4), (-91.0, 66.4), (-93.4, 76.0), (-98.6, 79.8), (-99.2, 86.0), (-99.2, 131.6)]), 2.1, 2.6, (1.0, .68, .36, .06), .03, (.30, .33, .30, 1))
    _boca(B, b, ctx)
    sendas = [(densa(q)[:, :2], q['ancho'] / 2) for q in SENDAS]
    libre = lambda x, z: min(float(D.a_linea([x], [z], P)[0][0]) - w for P, w in sendas)  # noqa: E731
    dentro = lambda x, z: bool(D._dentro(PZ.BARRANCO, np.array([x]), np.array([z]))[0]) and x > -98  # noqa: E731
    # bolos del cauce y de la ladera: cubren agachado
    for i, (x, z, r) in enumerate(((-79.8, 84.5, 1.0), (-72.6, 90.0, .85), (-81.6, 96.5, 1.1), (-73.8, 100.0, 1.0), (-84.6, 105.0, .9), (-77.0, 110.0, 1.05), (-79.6, 114.4, .8), (-70.0, 70.0, .9), (-77.6, 73.0, 1.0),
                                    (-88.6, 113.0, 1.0), (-71.6, 57.0, .8), (-86.6, 90.0, 1.0), (-92.0, 101.0, .9), (-66.4, 121.0, .8))):
        _piedra(B, b, x, y(x, z), z, r, i)
        P, w = min(sendas, key=lambda q: float(D.a_linea([x], [z], q[0])[0][0]))
        k = P[np.argmin(np.hypot(P[:, 0] - x, P[:, 1] - z))]
        d = (k[0] - x, k[1] - z)
        n = math.hypot(*d) or 1.0
        ctx.cobertura(x + d[0] / n * (r + .35), z + d[1] / n * (r + .35), d[0] / n, d[1] / n, r * 1.1)
    # troncos caídos: cortan la línea del fondo
    for a, c, r in (((-81.0, 88.6), (-76.4, 90.4), .34), ((-73.4, 95.6), (-70.2, 101.0), .30), ((-86.6, 101.0), (-81.9, 103.0), .36), ((-74.4, 65.0), (-70.4, 63.4), .28), ((-88.4, 118.6), (-86.9, 113.2), .30)):
        _tronco(B, b, (a[0], y(*a) + r * .72, a[1]), (c[0], y(*c) + r * .66, c[1]), r, r * .8)
        m, d = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), (c[0] - a[0], c[1] - a[1])
        n = math.hypot(*d)
        for s in (1, -1):
            ctx.cobertura(m[0] - d[1] / n * (r + .4) * s, m[1] + d[0] / n * (r + .4) * s, -d[1] / n * s, d[0] / n * s, r * 1.7)
    # el pinar: carrascos de 15 a 20 m que asoman por encima de la calle
    pinos, vueltas = [], 0
    while len(pinos) < 17 and vueltas < 4000:
        vueltas += 1
        x, z = g.uniform(-98, -56), g.uniform(50, 129)
        if dentro(x, z) and libre(x, z) > 1.5 and all(math.dist((x, z), p) > 7.5 for p in pinos) and math.dist((x, z), BOCA[:2]) > 5:
            pinos.append((x, z))
            i = len(pinos)
            pid = 'mp_pino_0%d' % (1 + i % 2)
            ctx.prop(pid if pid in ctx.kit else 'pine_tree_01', x, z, g.uniform(0, 6.28), escala=g.uniform(1.25, 1.65), dy=-.12)
    n = 0
    while n < 46:                                          # matorral y esparto
        x, z = g.uniform(-98, -57), g.uniform(49, 130)
        if dentro(x, z) and libre(x, z) > .5:
            n += 1
            ctx.prop(g.choice(('esparto_01', 'esparto_01', 'dry_shrub_01', 'dry_shrub_02')), x, z, g.uniform(0, 6.28), escala=g.uniform(.8, 1.5), dy=-.08)
