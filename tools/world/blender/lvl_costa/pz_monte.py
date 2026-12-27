"""Lo que hace falta para el monte: bolos de piedra, cañaverales de plantas sueltas y la barca en su remolque.

`canas` y `barca` tienen la firma de las piezas de pz_juego.HACE y las registra pz_verde.py: mismo choque y mismas coberturas que tenían, otra
cara. `piedra` la usan pz_barranco.py y pz_juego.py (por pz_barranco._piedra).
"""
import math

import numpy as np

_ICO = {}


def _ico(n):
    """Esfera de 20 · 4ⁿ caras con los vértices compartidos."""
    if n not in _ICO:
        t = (1 + 5 ** .5) / 2
        V = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], float)
        V /= np.linalg.norm(V, axis=1, keepdims=True)
        F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
             (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
        for _ in range(n):
            V, G, c = V.tolist(), [], {}

            def m(i, j):
                k = (min(i, j), max(i, j))
                if k not in c:
                    p = [(a + e) / 2 for a, e in zip(V[i], V[j])]
                    L = math.sqrt(sum(q * q for q in p))
                    c[k] = len(V)
                    V.append([q / L for q in p])
                return c[k]
            for a, e, d in F:
                x, y, z = m(a, e), m(e, d), m(d, a)
                G += [(a, x, z), (x, e, y), (z, y, d), (x, y, z)]
            V, F = np.array(V), G
        _ICO[n] = V, F
    return _ICO[n]


def _colores(B, b, mat, modo, P, T, col, celda):
    """Los tintes por vértice de la última malla puesta en su cubo."""
    q = B.bucket(mat, modo, celda)
    q.col[-4 * sum(len(t) for t in T):] = [float(v) for t in T for i in t for v in col[i]]


def piedra(B, b, x, y, z, r, clave, detalle=3):
    """Bolo de caliza: una esfera cortada por planos al azar, con las aristas redondeadas, medio enterrado. El pie se oscurece de tierra y arriba hay
    líquenes. Choca con el casco de veinte caras de siempre."""
    from lvl import geo
    g = b.azar('bolo', clave)
    a, ex, ey = g.random() * 6.28, g.uniform(1.0, 1.3), g.uniform(.86, 1.0)
    n = np.array([(g.gauss(0, 1), g.gauss(0, 1) * .8, g.gauss(0, 1)) for _ in range(13)])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    h = np.array([g.uniform(.64, 1.0) for _ in n])
    n, h = np.vstack([n, (.12, .985, .05)]), np.append(h, .90)                               # la de arriba, casi plana y a la altura de siempre
    ca, sa = math.cos(a), math.sin(a)

    def cuerpo(V):
        k = V @ n.T
        w = np.where(k > .02, h / np.maximum(k, .02), 9.0)
        R = -np.log(np.exp(-w * 36).sum(1) + math.exp(-36 * 1.04)) / 36                      # mínimo suave de los planos: arista gastada, no canto rodado
        R = R + .020 * np.sin(V[:, 0] * 9 + clave) * np.sin(V[:, 1] * 8 + 1) + .014 * np.sin(V[:, 2] * 21 + V[:, 1] * 17 + clave) * np.sin(V[:, 0] * 15 + 2)
        u, v, w_ = V[:, 0] * R * ex * r, V[:, 1] * R * ey * r, V[:, 2] * R * r
        return np.stack([x + u * ca - w_ * sa, y + v + r * .12, z + u * sa + w_ * ca], 1)
    V, F = _ico(detalle)
    P = cuerpo(V)
    F = [t for t in F if max(P[i][1] for i in t) > y - .55 * r]                              # lo enterrado no se dibuja (en cuesta asoma por abajo)
    e = 1 / 1.35
    uv = []                                                                                  # proyectada por la cara que más mira cada triángulo: sin estirones
    for t in F:
        m = np.abs(np.cross(P[t[1]] - P[t[0]], P[t[2]] - P[t[0]])).argmax()
        uv.append([(P[i][(2, 0, 0)[m]] * e, P[i][(1, 2, 1)[m]] * e) for i in t])
    alto = np.clip((P[:, 1] - y) / (r * 1.05), 0, 1)
    liq = np.clip(np.sin(P[:, 0] * 5.1 + clave) * np.sin(P[:, 2] * 4.3 + 2) + np.sin(P[:, 0] * 11 + P[:, 2] * 9) * .4 - .35, 0, 1) * (alto > .45)
    c = g.uniform(.86, 1.06)
    base_, tierra, gris = np.array((.47, .43, .37)) * c, np.array((.25, .185, .125)), np.array((.30, .33, .26))
    col = base_[None] * (.86 + .16 * alto[:, None])
    col = col + (tierra - col) * (np.clip(1 - alto * 3.2, 0, 1) ** 1.3 * .85)[:, None]
    col = col + (gris - col) * (liq * .75)[:, None]
    col = np.concatenate([np.clip(col, 0, 1), np.ones((len(P), 1))], 1)
    celda = geo.cell_of(x, z)
    pts = [tuple(p) for p in P.tolist()]
    B.bucket('mp_roca', 'vc', celda).add_shared(pts, [tuple(t) for t in F], uv, (1, 1, 1, 1), True)
    B.tri_count += len(F)
    _colores(B, b, 'mp_roca', 'vc', P, F, col, celda)
    V0, F0 = _ico(0)
    b.col_tris(B, (cuerpo(V0) if len(V0) else P).tolist(), F0, 'stone')


def canas(B, ctx, fr, d, L, h, f, a, i):
    """Cañaveral: matas de caña sueltas, solapadas, con dos o tres vencidas hacia fuera. Tapa la vista y se rodea."""
    from . import base as b
    from .pz_barranco import BOLOS
    lejos = lambda q, m=.55: all(math.dist((q[0], q[2]), (x, z)) > 1.3 * e + m for x, z, e in BOLOS)  # noqa: E731
    r = b.azar('canas', i)
    n = 5
    for k in range(n):
        u = ((k + .5) / n - .5) * (L - 1.1) + r.uniform(-.25, .25)
        w = r.uniform(-.30, .30)
        p = fr.p(u, 0, w)
        borde = abs(2 * (k + .5) / n - 1)
        giro, e = a + r.choice((0, math.pi)) + r.uniform(-.35, .35), round(r.uniform(.98, 1.14) * (1 - .10 * borde), 3)
        if lejos(p):                                                                         # ni una caña dentro de un bolo
            ctx.prop('mp_cana_01' if (k + i) % 2 else 'mp_cana_02', p[0], p[2], giro, escala=e, dy=-.06)
    for k in range(3):                                                                       # brotes bajos en las puntas
        s = r.choice((-1, 1))
        p = fr.p(s * (L / 2 - r.uniform(-.1, .5)), 0, r.uniform(-.55, .55))
        giro, e = r.uniform(0, 6.28), round(r.uniform(.8, 1.15), 3)
        if lejos(p, .35):
            ctx.prop('mp_cana_03', p[0], p[2], giro, escala=e, dy=-.05)
    for k in range(4):                                                                       # y hierba seca al pie
        p = fr.p(r.uniform(-L / 2, L / 2), 0, r.choice((-1, 1)) * r.uniform(.7, 1.15))
        ctx.prop('mp_pasto_seco', p[0], p[2], r.uniform(0, 6.28), escala=round(r.uniform(.7, 1.1), 3), dy=-.03)
    p = fr.p(0, 0, 0)
    B.collider_obox([round(q, 3) for q in p], [round(L - .4, 3), round(d + h * .92, 3), .5], round(a, 5), 'foliage', shoot=True)
    for k in 'fk':                                                                           # las mismas coberturas que antes: detrás de las cañas
        s = 1 if k == 'f' else -1
        m = max(1, int(round(L / 2.4)))
        for j in range(m):
            q = fr.p(((j + .5) / m - .5) * L, 0, (1.2 / 2 + .45) * s)
            ctx.cobertura(q[0], q[2], fr.W[0] * s, fr.W[2] * s, 2.4)


# ------------------------------------------------------------------------------------------------ la barca
CASCOS = (('#e6e2d6', '#2f5f7a'), ('#d9dcd6', '#7a2f28'), ('#dfe3e2', '#33594a'), ('#c9d6da', '#e2ddcf'))      # (costado, regala y cinta)
LONAS = ('#3d5f7c', '#8b8a80', '#4c7058', '#a59a80')


def _hacia_fuera(P, T, eje):
    """Orienta los polígonos para que miren hacia fuera de la línea `eje` (función del punto a su punto del eje)."""
    A, out = np.array(P), []
    for t in T:
        N = np.cross(A[t[1]] - A[t[0]], A[t[2]] - A[t[0]])
        c = A[list(t)].mean(0)
        out.append(tuple(t) if N @ (c - np.array(eje(c))) > 0 else tuple(t[::-1]))
    return out


def barca(B, ctx, fr, d, L, h, f, a, i):
    """Barca de madera de costa, en seco sobre su remolque y tapada con la lona del invierno, que cuelga en ondas y va atada por debajo. Sin nombre ni
    matrícula. Ocupa y choca lo mismo que antes."""
    from . import base as b
    from . import carpinteria as K
    MM = 'mp_metal_pintado'
    r = b.azar('barca', i, round(fr.O[0]))
    costado, cinta = (K.pint(c) for c in CASCOS[i % 4])
    lona = tuple(c * .66 for c in K.tela(LONAS[(i * 3 + 1) % 4])[:3]) + (0.0,)       # el cuarto es la luz que deja pasar
    M = lambda P: [fr.p(*p) for p in P]  # noqa: E731

    def cara(mat, P, T, col, suave=True, uv=None, alto=.9):
        c0 = fr.p(0, d + alto, 0)
        def eje(c):                                          # noqa: E306  el punto del eje de la barca a la altura de `alto` más cercano
            s = sum((c[k] - c0[k]) * fr.U[k] for k in range(3))
            return [c0[k] + fr.U[k] * s for k in range(3)]
        W = M(P)
        b.malla(B, mat, W, _hacia_fuera(W, T, eje), uv or [(p[0], p[1] + abs(p[2])) for p in P], col, 'vc', suave)
    n = 15
    U = [-L / 2 + .35 + (L - .75) * k / n for k in range(n + 1)]
    manga, quilla, regala = [], [], []
    for k in range(n + 1):
        t = k / n
        m = (.80 + .20 * math.sin(min(1, t / .45) * math.pi / 2)) * (1 if t < .52 else max(0.0, 1 - ((t - .52) / .48) ** 2.3) ** .62)
        manga.append(max(.035, m * (f / 2 - .08)))
        quilla.append(d + .56 + .60 * max(0, t - .70) ** 1.6 * 3.0 + .10 * max(0, .15 - t))
        regala.append(d + 1.34 + .30 * max(0, t - .45) ** 1.7 * 2.2 + .05 * (1 - t) ** 2)
    sec = ((0.0, 0.0), (.42, .05), (.76, .20), (.93, .48), (1.0, 1.0))                  # media cuaderna: (parte de la manga, parte de la altura)
    pt = lambda k, j, s: (U[k], quilla[k] + (regala[k] - quilla[k]) * sec[j][1], s * manga[k] * sec[j][0])  # noqa: E731
    for s in (1, -1):
        for j0, j1, col in ((0, 2, K.pint('#6e2f25')), (2, 4, costado)):
            P = [pt(k, j, s) for k in range(n + 1) for j in range(j0, j1 + 1)]
            m = j1 - j0 + 1
            cara(MM, P, [(k * m + j, (k + 1) * m + j, (k + 1) * m + j + 1, k * m + j + 1) for k in range(n) for j in range(m - 1)], col)
        for v, g, col in ((0.0, .032, cinta), (-.20, .016, cinta)):                       # regala y verdugo
            B.tube(MM, M([(U[k], regala[k] + v, s * (manga[k] * (1 if v == 0 else .985) + .012)) for k in range(n + 1)]), g, seg=5, color=col)
    popa = [pt(0, j, 1) for j in range(5)] + [pt(0, j, -1) for j in range(4, 0, -1)]
    P = M(popa)
    N = np.cross(np.subtract(P[2], P[0]), np.subtract(P[6], P[0]))
    B.poly(MM, P if N @ np.array(fr.U) < 0 else P[::-1], costado, 'vc', frame=fr)
    B.box_frame(MM, fr, U[0] - .07, U[0], quilla[0] - .02, regala[0] - .06, -.09, .09, K.pint('#3a3d40'), 'vc', 'frlkb')       # pala del timón
    B.tube(MM, M([(U[n] - .55, quilla[n - 2], 0), (U[n] - .02, quilla[n] + .05, 0), (U[n] + .06, regala[n] - .02, 0)]), .040, seg=6, color=cinta)      # roda
    # la lona: caballete a lo largo, costillas que la levantan y el faldón en ondas por fuera de la regala
    q, cumbre = 26, d + h * .965
    en = lambda V, u: float(np.interp(u, U, V))  # noqa: E731
    P = []
    X = np.linspace(U[0] - .10, U[n] + .15, q + 1)
    fase = r.uniform(0, 6)
    for k, x in enumerate(X):
        t = k / q
        o = abs(math.sin(t * math.pi * 5 + .4))                                          # 1 en la costilla, 0 en el seno
        y1 = cumbre - .06 * (1 - o) - .34 * max(0, t - .62) ** 1.4 * 2.2 - .05 * (t < .04)
        g, w = en(regala, x), en(manga, x)
        y1 = g + (max(y1, g + .30) - g) * min(1.0, .30 + t / .13) * (1 - .93 * max(0.0, (t - .66) / .34) ** 1.5)      # cae hacia la popa y muere en la roda
        w = max(w, .06) + (.035 if t > .60 else 0)
        cae = .13 + .05 * math.sin(x * 7.3 + fase) + .03 * math.sin(x * 17 + fase)
        P += [(x, y1, 0.0), (x, y1 - (y1 - g) * (.42 + .06 * (1 - o)), w * .46), (x, g + .10 - .03 * (1 - o), w * .93), (x, g + .015, w + .055), (x + .02 * math.sin(x * 11), g - cae, w + .050 + .022 * math.sin(x * 13 + fase))]
    m = 5
    for s in (1, -1):
        cara('mp_lona', [(x, y, z * s) for x, y, z in P], [(k * m + j, (k + 1) * m + j, (k + 1) * m + j + 1, k * m + j + 1) for k in range(q) for j in range(m - 1)], lona,
             uv=[(p[0], j * .42) for k in range(q + 1) for j, p in enumerate(P[k * m:k * m + m])], alto=1.2)
    for k, sx in ((0, -1), (q, 1)):                                                         # los dos remates de la lona
        t = P[k * m:k * m + m]
        an = [(x + sx * (.03 if j in (0, 4) else .0), y, z) for j, (x, y, z) in enumerate(t)] + [(x, y, -z) for x, y, z in t[:0:-1]]
        W = M(an)
        N = sum(np.cross(np.subtract(W[j], W[0]), np.subtract(W[j + 1], W[0])) for j in range(1, len(W) - 1))
        T = [(0, j, j + 1) for j in range(1, len(W) - 1)]
        if N @ np.array(fr.U) * sx < 0:
            T = [t_[::-1] for t_ in T]
        b.malla(B, 'mp_lona', W, T, [(p[2], p[1]) for p in an], tuple(c * .8 for c in lona[:3]) + (0.0,), 'vc', False)
    for x in (-L * .30, -L * .08, L * .14):                                                 # cabos que la atan al remolque
        g, w = en(regala, x), en(manga, x)
        for s in (1, -1):
            B.tube('flat', M([(x, g - .10, s * (w + .075)), (x + .02, g - .45, s * (w + .03)), (x + .05, d + .50, s * .62)]), .008, seg=4, color=(.62, .60, .52, .9))
    # remolque
    galva = (.52, .54, .55, .5)
    for s in (1, -1):
        B.box_frame('iron', fr, -L / 2 + .35, L / 2 - 1.35, d + .40, d + .50, s * .58 - .035, s * .58 + .035, galva, 'vc', 'frlktb')
        B.tube('iron', M([(L / 2 - 1.36, d + .45, s * .58), (L / 2 - .35, d + .45, s * .05)]), .042, seg=5, color=galva)
        for x in (-1.75, 1.05):                                                             # caballetes con su taco de goma
            w = en(manga, x) * .72
            B.tube('iron', M([(x, d + .46, s * .58), (x, d + .74, s * w)]), .026, seg=5, color=galva)
            B.box_frame('plastic', fr, x - .16, x + .16, d + .70, d + .80, s * w - .05, s * w + .05, (.05, .05, .055, .8), 'vc', 'frlktb')
        c, e = fr.p(-.55, d + .22, s * .90), tuple(v * s for v in fr.W)
        B.cylinder('plastic', [c[k] - e[k] * .09 for k in range(3)], .30, .18, 16, (.045, .045, .048, .85), 'vc', (True, True), axis=e)
        B.cylinder(MM, [c[k] + e[k] * .092 for k in range(3)], .17, .006, 12, K.pint('#a9adae'), 'vc', (False, True), axis=e)
        B.cylinder(MM, [c[k] + e[k] * .097 for k in range(3)], .05, .03, 8, K.pint('#6f7476'), 'vc', (False, True), axis=e)
        gb = [(-.55 + .39 * math.cos(q_), d + .22 + .39 * math.sin(q_), s * .90) for q_ in (math.pi * k / 6 for k in range(7))]       # guardabarros
        for s_ in (1, -1):
            W = M([(x, y + .012 * s_, z + w) for x, y, z in gb for w in (-.12, .12)])
            T = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(6)]
            N = np.cross(np.subtract(W[T[2][1]], W[T[2][0]]), np.subtract(W[T[2][2]], W[T[2][0]]))
            b.malla(B, MM, W, T if (N[1] > 0) == (s_ > 0) else [t[::-1] for t in T], [(p[0], p[2]) for p in W], K.pint('#4a4e50'), 'vc', True)
        B.box_frame(MM, fr, -L / 2 + .28, -L / 2 + .34, d + .36, d + .50, s * .74 - .14, s * .74 + .14, K.pint('#7a2018'), 'vc', 'frlktb')            # pilotos
    for x in (-L / 2 + .45, -.55, .9):
        B.box_frame('iron', fr, x - .035, x + .035, d + .33, d + .41, -.86 if x == -.55 else -.60, .86 if x == -.55 else .60, galva, 'vc', 'frlktb')
    B.box_frame('iron', fr, L / 2 - .40, L / 2 + .12, d + .41, d + .49, -.04, .04, galva, 'vc', 'frlktb')
    B.tube('iron', M([(L / 2 - .30, d + .55, .07), (L / 2 - .30, -.02, .07)]), .028, seg=6, color=galva)                                         # rueda jockey
    B.obox('plastic', fr.p(L / 2 - .30, .0, .07), (.16, .14, .05), a, (.05, .05, .055, .8), 'vc', 'frlkt')
    for x in (-L / 2 + .7, L / 2 - 1.5):                                                    # tacos de madera
        for s in (1, -1):
            B.box_frame('mp_madera', fr, x - .13, x + .13, -.04, d + .40, s * .58 - .11, s * .58 + .11, (.62, .52, .42, 1), 'vc', 'frlkt')
    p = fr.p(-.15, 0, 0)
    B.collider_obox([round(v, 3) for v in p], [round(L - .5, 3), round(d + h * .93, 3), round(f * .82, 3)], round(a, 5), 'metal', shoot=True)
    for k in 'fklr':
        nn = dict(f=fr.W, k=tuple(-v for v in fr.W), r=fr.U, l=tuple(-v for v in fr.U))[k]
        largo, fondo = (L, f) if k in 'fk' else (f, L)
        m = max(1, int(round(largo / 2.4)))
        for j in range(m):
            t, e = ((j + .5) / m - .5) * largo, (fondo / 2 + .45) * (1 if k in 'fr' else -1)
            v = fr.p(t, 0, e) if k in 'fk' else fr.p(e, 0, t)
            ctx.cobertura(v[0], v[2], nn[0], nn[2], 2.2)
