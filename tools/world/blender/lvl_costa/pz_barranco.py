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


def manchas(D):
    """Manchas de pasto seco y pinocha sobre la tierra: contornos irregulares que no pisan las sendas (el suelo lleva ahí otro material)."""
    import random
    r = random.Random(4107)
    ejes = [(densa(q)[:, :2], q['ancho'] / 2) for q in SENDAS]
    out = []
    for i in range(400):
        x, z, R = r.uniform(-97, -58), r.uniform(49, 128), r.uniform(1.6, 3.9)
        if len(out) >= 26:
            break
        if any(math.hypot(x - c[0], z - c[1]) < (R + c[2]) * .92 for c in out):
            continue
        out.append((x, z, R))
    an = []
    for i, (x, z, R) in enumerate(out):
        n, f0, f1 = 72, r.uniform(0, 6.28), r.uniform(0, 6.28)
        P = []
        for k in range(n):
            a = 2 * math.pi * k / n
            q = R * (1 + .24 * math.sin(2 * a + f0) + .16 * math.sin(3 * a + f1) + .09 * math.sin(7 * a + f0) + .05 * math.sin(13 * a + f1) + r.uniform(-.085, .085))
            P.append((x + 1.25 * q * math.cos(a), z + q * math.sin(a)))
        X, Z = np.array(P).T
        d = min((D.a_linea(np.append(X, x), np.append(Z, z), e)[0] - w).min() for e, w in ejes)
        if d > .35 and D._dentro(_contorno(), X, Z).all() and math.dist((x, z), BOCA[:2]) > R + 4:
            an.append(P)
    return an


def _contorno():
    from .pz_trazado import BARRANCO
    return BARRANCO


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


BOLOS = (
    (-79.8, 84.5, 1.0), (-72.6, 90.0, .85), (-81.6, 96.5, 1.1), (-73.8, 100.0, 1.0), (-84.6, 105.0, .9), (-77.0, 110.0, 1.05), (-79.6, 114.4, .8), (-70.0, 70.0, .9),
    (-77.6, 73.0, 1.0), (-88.6, 113.0, 1.0), (-71.6, 57.0, .8), (-86.6, 90.0, 1.0), (-92.0, 101.0, .9), (-66.4, 121.0, .8))                      # (x, z, radio): los que cubren agachado


def _piedra(B, b, x, y, z, r, clave):
    from . import pz_monte
    pz_monte.piedra(B, b, x, y, z, r, clave)


def _tronco(B, b, ctx, p, q):
    """Pino caído (mp_tronco_caido, 5,6 m a lo largo de su X) con el eje del punto p al q y su colisión: un prisma de ocho caras."""
    d = [q[i] - p[i] for i in range(3)]
    L = math.sqrt(sum(v * v for v in d))
    d = [v / L for v in d]
    h = math.hypot(d[0], d[2])
    c = [(p[k] + q[k]) / 2 for k in range(3)]
    e = L / 5.6
    ctx.prop('mp_tronco_caido', c[0], c[2], math.atan2(-d[2], d[0]), y=c[1], escala=e, up=[round(v, 4) for v in (-d[0] * d[1] / h, h, -d[2] * d[1] / h)])
    u, w = (-d[2] / h, 0.0, d[0] / h), (-d[0] * d[1] / h, h, -d[2] * d[1] / h)
    P = [tuple(o[k] + r * (math.cos(a) * u[k] + math.sin(a) * w[k]) for k in range(3)) for o, r in ((p, .35 * e), (q, .24 * e)) for a in (math.pi * i / 4 for i in range(8))]
    T = [t for i in range(8) for j in ((i + 1) % 8,) for t in ((i, j, 8 + j), (i, 8 + j, 8 + i))] + [(0, i + 1, i) for i in range(1, 7)] + [(8, 8 + i, 9 + i) for i in range(1, 7)]
    A, m = np.array(P), np.array(c)
    b.col_tris(B, P, [t if np.cross(A[t[1]] - A[t[0]], A[t[2]] - A[t[0]]) @ (A[list(t)].mean(0) - m) > 0 else t[::-1] for t in T], 'wood', disparo=True)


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
    for i, (x, z, r) in enumerate(BOLOS):
        _piedra(B, b, x, y(x, z), z, r, i)
        P, w = min(sendas, key=lambda q: float(D.a_linea([x], [z], q[0])[0][0]))
        k = P[np.argmin(np.hypot(P[:, 0] - x, P[:, 1] - z))]
        d = (k[0] - x, k[1] - z)
        n = math.hypot(*d) or 1.0
        ctx.cobertura(x + d[0] / n * (r + .35), z + d[1] / n * (r + .35), d[0] / n, d[1] / n, r * 1.1)
    # troncos caídos: cortan la línea del fondo
    for a, c, r in (((-81.0, 88.6), (-76.4, 90.4), .34), ((-73.4, 95.6), (-70.2, 101.0), .30), ((-86.6, 101.0), (-81.9, 103.0), .36), ((-74.4, 65.0), (-70.4, 63.4), .28), ((-88.4, 118.6), (-86.9, 113.2), .30)):
        _tronco(B, b, ctx, (a[0], y(*a) + r * .72, a[1]), (c[0], y(*c) + r * .66, c[1]))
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
    _monte(ctx, b, dentro, libre, pinos)


def _monte(ctx, b, dentro, libre, pinos):
    """Lo que tapa la tierra pelada: raíces al aire y pinocha bajo cada pino, esparto y pasto por la ladera, lentisco arriba, cantos en el cauce. Todo piezas
    sueltas sin colisión; lo alto, lejos de las sendas para no tapar la pelea."""
    from . import datos as D
    g = b.azar('monte')
    giro = lambda: g.uniform(0, 6.28)  # noqa: E731
    fondo = densa(SENDAS[1])[:, :2]
    pega = lambda pid, x, z, e, dy=-.03, ap=.8: ctx.prop(pid, x, z, giro(), escala=round(e, 3), dy=dy, apoyo=(ap, ap))  # noqa: E731
    pend = lambda x, z: math.hypot(float(ctx.suelo(x + .6, z)) - float(ctx.suelo(x - .6, z)), float(ctx.suelo(x, z + .6)) - float(ctx.suelo(x, z - .6))) / 1.2  # noqa: E731
    n = {}

    def pon(pid, *a, **k):
        n[pid] = n.get(pid, 0) + bool(pega(pid, *a, **k))
    for i, (x, z) in enumerate(pinos):
        pon('mp_raices_ladera', x, z, g.uniform(.95, 1.25), -.02 - .04 * pend(x, z), 1.6)
        for k in range(9):                                 # pinocha: espesa junto al tronco y rodada ladera abajo
            a, R = giro(), .5 + 3.4 * g.random() ** 1.3
            u, w = x + R * math.cos(a), z + R * math.sin(a)
            if dentro(u, w) and libre(u, w) > -.6:
                pon('mp_pinaza_01', u, w, g.uniform(1.1, 1.9), .012, 1.1)
    puestos = []

    def siembra(pid, cuantos, margen, e0, e1, sep, si=None, junto=0, dy=-.03):
        k = v = 0
        while k < cuantos and v < 6000:
            v += 1
            x, z = g.uniform(-98, -57), g.uniform(48, 130)
            if not dentro(x, z) or libre(x, z) < margen or si and not si(x, z) or any(math.dist((x, z), q[:2]) < max(sep, q[2]) for q in puestos):
                continue
            pon(pid, x, z, g.uniform(e0, e1), dy)
            puestos.append((x, z, sep * .6))
            k += 1
            for _ in range(junto):                         # matas hermanas alrededor
                a, R = giro(), g.uniform(.6, 1.5)
                u, w = x + R * math.cos(a), z + R * math.sin(a)
                if dentro(u, w) and libre(u, w) > .1:
                    pon(g.choice(('mp_pasto_seco', 'mp_pasto_seco', 'mp_hierba_02')), u, w, g.uniform(.7, 1.15), -.02)
    alta = lambda x, z: float(ctx.suelo(x, z)) > 12.6  # noqa: E731
    from .pz_trazado import BARRANCO
    for an in manchas(D):                                  # el borde de las manchas de pasto, deshecho con matas
        for p, c in zip(an, an[1:] + an[:1]):
            m = math.dist(p, c) / .62
            for _ in range(int(m) + (g.random() < m % 1)):
                t = g.random()
                x, z = p[0] + (c[0] - p[0]) * t + g.gauss(0, .22), p[1] + (c[1] - p[1]) * t + g.gauss(0, .22)
                if g.random() < .62 and dentro(x, z) and libre(x, z) > .1:
                    pon(g.choice(('mp_pasto_seco', 'mp_hierba_02', 'mp_hierba_02')), x, z, g.uniform(.75, 1.2), -.02)
        x, z = (sum(p[k] for p in an) / len(an) for k in (0, 1))
        for _ in range(5):
            pon(g.choice(('mp_pasto_seco', 'mp_pinaza_01', 'mp_hierba_02')), x + g.uniform(-1.6, 1.6), z + g.uniform(-1.3, 1.3), g.uniform(.9, 1.4), .0)
    siembra('mp_lentisco', 34, 1.8, .85, 1.35, 2.4, alta, 1, -.05)
    siembra('mp_esparto', 66, .70, .75, 1.2, 1.6, None, 2)
    siembra('mp_mata_seca', 26, .7, .8, 1.25, 1.7, None, 1, .0)
    siembra('mp_pasto_seco', 90, .25, .8, 1.25, .9, None, 1)
    siembra('mp_pinaza_01', 80, -.2, 1.1, 1.8, .8, None, 0, .012)
    siembra('mp_hojas_caidas_01', 46, -.4, 1.0, 1.5, .8, None, 0, .012)
    for p, c in zip(BARRANCO, BARRANCO[1:]):               # al pie de la chapa que lo rodea
        for _ in range(int(math.dist(p, c) / .85)):
            t = g.random()
            x, z = p[0] + (c[0] - p[0]) * t, p[1] + (c[1] - p[1]) * t
            m = math.hypot(-77 - x, 90 - z)
            x, z = x + (-77 - x) / m * g.uniform(.3, .9), z + (90 - z) / m * g.uniform(.3, .9)
            if dentro(x, z) and libre(x, z) > .15 and g.random() < .7:
                pon(g.choice(('mp_pasto_seco', 'mp_pasto_seco', 'mp_hierba_02', 'mp_mata_seca')), x, z, g.uniform(.7, 1.1), -.03)
    siembra('mp_piedras_01', 16, -.4, .8, 1.35, 2.2, lambda x, z: float(D.a_linea([x], [z], fondo)[0][0]) < 4.2, 0, -.08)
    siembra('mp_piedras_01', 10, .3, .7, 1.1, 2.4, None, 0, -.09)
    for q in SENDAS:                                       # hierba que orilla las sendas
        P = densa(q, 1.5)[:, :2]
        for p, c in zip(P, P[1:]):
            d = (c - p) / max(math.dist(p, c), 1e-6)
            for s in (1, -1):
                if g.random() < .55:
                    t = q['ancho'] / 2 + g.uniform(.05, .55)
                    x, z = p[0] - d[1] * t * s, p[1] + d[0] * t * s
                    if dentro(x, z) and libre(x, z) > 0:
                        pon(g.choice(('mp_hierba_02', 'mp_hierba_02', 'mp_pasto_seco')), x, z, g.uniform(.8, 1.2), -.015)
    print('[barranco] ' + ', '.join(f'{k} {v}' for k, v in sorted(n.items())))
