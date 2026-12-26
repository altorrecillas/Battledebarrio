"""La antigua vía de la costa, a medio desmontar, entre el passeig y el paseo marítimo: explanación de balasto, un tramo con carriles, traviesas
apiladas y lo que ha dejado la obra. Es el paso a cubierto por debajo de la pasarela.

`cota(x, z)` la usa datos.py para el tipo de suelo «via».
"""
import math

import numpy as np

# eje de la vía que queda (x, z) y montones de balasto (x, z, radio, alto)
EJE = [(-150.0, 134.4), (-100.0, 137.2), (-50.0, 139.6), (0.0, 142.2), (50.0, 145.2), (100.0, 148.0), (150.0, 150.8)]
MASTILES = [(-74.0, -5.3, 1), (-37.0, 5.4, -1), (-8.0, -5.4, 1), (57.0, 2.9, -1), (84.0, -5.4, -1)]   # (abscisa, metros a un lado del eje, hacia dónde alumbra)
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


def balasto(D):
    """Contorno del lomo de balasto: los pies, comidos y desparramados a tramos."""
    from .pz_trazado import desplaza
    P = [(EJE[i][0] + (EJE[i + 1][0] - EJE[i][0]) * k / 90, EJE[i][1] + (EJE[i + 1][1] - EJE[i][1]) * k / 90) for i in range(1, 5) for k in range(90)] + [EJE[5]]
    P = [EJE[0]] + P + [EJE[-1]]
    lado = lambda s: [q for p, q in zip(P, desplaza(P, 1.0 * s))]  # noqa: E731
    out = []
    for s in (1, -1):
        L = []
        for p, q in zip(P, lado(s)):
            k = 2.75 + .38 * float(D.ruido(p[0], p[1] + 7 * s, 3.4, 27)) + .24 * float(D.ruido(p[0], p[1] + 7 * s, 1.3, 28)) + .16 * float(D.ruido(p[0], p[1] + 7 * s, .55, 30))
            L.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
        out.append(L)
    return out[0] + out[1][::-1]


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


def _tablon(B, b, c, d, L, an, al, y0, tinte, mat='mp_madera', modo='vc', colision=False, placas=False, clave=0):
    """Traviesa de L × an × al con el eje en d (planta) y la base a y0; sin cara de abajo. Las testas, más oscuras y rajadas; con placas, las dos
    chapas del carril con sus tirafondos y la marca clara donde apoyaba."""
    r = b.azar('traviesa', clave)
    yaw = math.atan2(-d[1], d[0])
    fr = b.Frame((c[0], y0, c[1]), (d[0], 0.0, d[1]), (0.0, 1.0, 0.0), (-d[1], 0.0, d[0]))
    h, w = L / 2, an / 2
    q = [r.uniform(-.012, .012) for _ in range(8)]                                          # escuadría irregular: ninguna es una caja perfecta
    P = [fr.p(-h, 0, -w + q[0]), fr.p(h, 0, -w + q[1]), fr.p(h, 0, w + q[2]), fr.p(-h, 0, w + q[3]),
         fr.p(-h + .01, al + q[4], -w + .012 + q[0]), fr.p(h - .01, al + q[5], -w + .012 + q[1]), fr.p(h - .01, al + q[5] * .6, w - .012 + q[2]), fr.p(-h + .01, al + q[4] * .7, w - .012 + q[3])]
    osc = (tinte[0] * .55, tinte[1] * .52, tinte[2] * .50, 1)
    o = r.uniform(0, 3)
    for T, uv, col in (((3, 2, 6, 7), [(o, 0), (o + L, 0), (o + L, al), (o, al)], tinte), ((1, 0, 4, 5), [(o, .3), (o + L, .3), (o + L, .3 + al), (o, .3 + al)], tinte),
                       ((7, 6, 5, 4), [(o, .6), (o + L, .6), (o + L, .6 + an), (o, .6 + an)], tinte), ((2, 1, 5, 6), [(0, o), (an, o), (an, o + al), (0, o + al)], osc), ((0, 3, 7, 4), [(0, o), (an, o), (an, o + al), (0, o + al)], osc)):
        B.quad_uv(mat, [P[i] for i in T], uv, col, modo)
    if placas:
        for u in (-.86, .86):
            f = fr.sub(u, al + .004, 0)
            B.box_frame('iron', f, -.16, .16, .0, .014, -w * .72, w * .72, (.20, .10, .06, .9), 'vc', 'frlkt')
            for s, z in ((-.115, -.05), (.115, .05)):
                if r.random() < .75:
                    B.cylinder('iron', f.p(s, .012, z), .019, .028, 5, (.15, .085, .06, .9), 'vc')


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
            _tablon(B, b, (px, pz), (n[0] + d[0] * w, n[1] + d[1] * w), 2.6, .24, .12, y(px, pz) - .05 + g.uniform(-.015, .02), (madera[0] * t, madera[1] * t, madera[2] * t, 1), placas=not lados, clave=round(x * 10))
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
                _tablon(B, b, c, n if cruz else d, 1.55 if cruz else 2.55, .25, .20, y0 + .22 * k, (madera[0] * t * 1.25, madera[1] * t * 1.2, madera[2] * t * 1.15, 1), placas=k >= 3 and not cruz, clave=(i, k, j))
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
    _maleza(B, ctx, b)
    if ctx.noche:                                             # la luz de la obra: mástiles con proyector de sodio, en el borde de la explanada
        for x, t, s in MASTILES:
            _mastil(B, ctx, x, t, s)
    # los extremos: valla de obra y barreras donde la explanación sale del mapa
    for x in (-99.0, 99.0):
        z0, z1 = _en(x)[1] - 6.6, _en(x)[1] + 6.4
        k = int((z1 - z0) / 3.5) + 1
        for j in range(k):
            ctx.prop('fence_panel_01', x, z0 + (j + .5) * (z1 - z0) / k, math.pi / 2)


def _mastil(B, ctx, x, t, s):
    """Poste de madera con su proyector y el cable; t: metros a un lado del eje; s: hacia dónde del eje alumbra (+1, hacia x crecientes)."""
    import fotometria as F
    px, pz, d = _en(x)
    cx, cz = px - d[1] * t, pz + d[0] * t
    g = float(ctx.suelo(cx, cz))
    B.cylinder('mp_madera', (cx, g - .1, cz), .11, 6.6, 9, (.46, .38, .30, 1), 'vc', (False, True), radius_top=.075)
    B.obox('mp_hormigon', (cx, g - .25, cz), (.46, .34, .46), 0, (.80, .77, .70, 1), 'vc', 'frlkt')
    B.collider_obox([cx, g, cz], [.24, 6.4, .24], 0, 'wood')
    k = -1 if t > 0 else 1                                    # del borde hacia la vía
    q = (-d[1] * k * .80 + d[0] * s * .6, d[0] * k * .80 + d[1] * s * .6)
    h = math.hypot(*q)
    q = (q[0] / h, q[1] / h)
    y = g + 6.05
    B.tube('iron', [(cx, y - .35, cz), (cx + q[0] * .45, y, cz + q[1] * .45)], .018, seg=5, color=(.25, .25, .25, .7))
    B.obox('mp_metal_pintado', (cx + q[0] * .52, y - .08, cz + q[1] * .52), (.16, .26, .38), math.atan2(-q[1], q[0]), (.10, .11, .11, 1), 'vc', 'frlktb')
    B.obox('emit', (cx + q[0] * .603, y - .06, cz + q[1] * .603), (.012, .20, .32), math.atan2(-q[1], q[0]), (1.0, .70, .36, .72), 'nb', 'frlktb')
    F.foco(ctx, (cx + q[0] * .66, y + .02, cz + q[1] * .66), (q[0], -.72, q[1]), 7600, 2350, 104)
    B.tube('flat', [(cx - q[0] * .10, y - .4, cz - q[1] * .10), (cx - q[0] * .125, g + 1.1, cz - q[1] * .125)], .009, seg=4, color=(.03, .03, .03, .9))
    B.obox('plastic', (cx - q[0] * .15, g + .95, cz - q[1] * .15), (.10, .26, .18), math.atan2(-q[1], q[0]), (.60, .22, .04, 1), 'vc', 'frlktb')


def _maleza(B, ctx, b):
    """Lo que crece y lo que se ha quedado en una vía parada: hierba al pie del balasto y entre las traviesas, cantos corridos, rodadas de la máquina y grasa."""
    from . import datos as D
    from . import suciedad as SU
    g = b.azar('maleza')
    n = 0
    x = -97.0
    while x < 97.0:
        px, pz, d = _en(x)
        if not 4.0 < x < 34.0:
            for s in (1, -1):
                q = float(D.ruido(x, pz + 9 * s, 6.0, 29))
                if q + g.uniform(-.4, .4) > .0:
                    t = s * g.uniform(2.5, 3.7)
                    n += bool(ctx.prop(g.choice(('mp_pasto_seco', 'mp_pasto_seco', 'mp_hierba_02', 'mp_hierba_01')), px - d[1] * t, pz + d[0] * t, g.uniform(0, 6.28), escala=round(g.uniform(.7, 1.15), 3), dy=-.02))
            if g.random() < .22:
                t = g.uniform(-1.5, 1.5)
                n += bool(ctx.prop(g.choice(('mp_pasto_seco', 'mp_hierba_02')), px - d[1] * t, pz + d[0] * t, g.uniform(0, 6.28), escala=round(g.uniform(.5, .9), 3), dy=-.02))
            if g.random() < .07:
                t = g.choice((-1, 1)) * g.uniform(2.9, 5.0)
                n += bool(ctx.prop('mp_esparto' if g.random() < .5 else 'mp_mata_seca', px - d[1] * t, pz + d[0] * t, g.uniform(0, 6.28), escala=round(g.uniform(.6, .95), 3), dy=-.03))
        x += g.uniform(.5, .9)
    for mx, mz, r, h in MONTONES:
        for k in range(5):
            a = g.uniform(0, 6.28)
            n += bool(ctx.prop('mp_piedras_01', mx + math.cos(a) * r * 1.02, mz + math.sin(a) * r * .95, a, escala=round(g.uniform(.5, .85), 3), dy=-.02))
    m = 0
    for x0 in range(-90, 95, 6):                                # rodadas de la máquina, a los dos lados del lomo
        px, pz, d = _en(x0 + g.uniform(-2, 2))
        for s in (1, -1):
            for w in (0, 1.75):
                if g.random() < .7:
                    t = s * (3.6 + w)
                    m += bool(SU.pega(B, ctx, 'rodada', px - d[1] * t, pz + d[0] * t, math.atan2(-d[1], d[0]), 1.15, g.uniform(.45, .75), largo=g.uniform(1.2, 2.0), tinte=(.7, .62, .55)))
        if g.random() < .5:
            t = g.choice((-1, 1)) * g.uniform(3.2, 5.6)
            m += bool(SU.pega(B, ctx, g.choice(('taca', 'greix_a', 'papers')), px - d[1] * t, pz + d[0] * t, g.uniform(0, 6.28), 1.0, g.uniform(.5, .8)))
    print(f'[vía] {n} matas y corros de piedra, {m} calcas')


def _bobina(B, b, x, y, z, R=.80, r=.42, h=.58, n=16):
    """Rollo de tubo corrugado, tumbado: se le ven las vueltas (cinco por fuera y tres por arriba), los flejes y el rabo suelto."""
    t = h / 10
    sec = [(r + .01, .0), (r + .01, h * .5)]                    # por dentro, liso: apenas se ve
    a = (R - r) / 3
    for k in range(3):                                        # por arriba
        sec += [(r + a * k + .012, h - t * .8), (r + a * (k + .5), h + .012)]
    for k in range(5):                                        # por fuera, de arriba abajo
        sec += [(R - t * .9, h - 2 * k * t - .004), (R, h - (2 * k + 1) * t)]
    sec.append((R - t, 0.0))
    P = [(x + q * math.cos(2 * math.pi * i / n), y + v, z + q * math.sin(2 * math.pi * i / n)) for i in range(n) for q, v in sec]
    m = len(sec)
    T = [(i * m + k, i * m + k + 1, ((i + 1) % n) * m + k + 1, ((i + 1) % n) * m + k) for i in range(n) for k in range(m - 1)]
    A = np.array(P)
    t = T[m - 3]                                              # todas van enlazadas igual: basta mirar hacia dónde da una de fuera
    c = A[list(t)].mean(0) - (x, 0, z)
    q = np.cross(A[t[1]] - A[t[0]], A[t[2]] - A[t[0]])
    out = T if q[0] * c[0] + q[2] * c[2] > 0 else [t[::-1] for t in T]
    b.malla(B, 'plastic', P, out, [(p[0], p[2]) for p in P], (.30, .032, .022, 1), 'vc', True)
    w = b.azar('bobina', round(x * 10), round(y * 10))
    a0 = w.uniform(0, 6.28)
    for k in range(4):                                        # flejes de atar
        a = a0 + k * math.pi / 2
        c, d = math.cos(a), math.sin(a)
        B.tube('plastic', [(x + c * q, y + v, z + d * q) for q, v in ((r - .012, .02), (r - .012, h * .97), (r + .05, h + .022), (R - .05, h + .022), (R + .012, h * .95), (R + .012, .02))], .010, seg=3, color=(.62, .60, .52, 1))
    a, P = a0 + .6, []
    for k in range(7):                                        # el rabo
        q = R + .03 + .05 * k + .02 * k * k * .5
        P.append((x + math.cos(a + k * .16) * q, y + max(.05, h * .5 * (1 - k / 5)), z + math.sin(a + k * .16) * q))
    B.tube('plastic', P, .048, seg=6, color=(.30, .032, .022, 1))
