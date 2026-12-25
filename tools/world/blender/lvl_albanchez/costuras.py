"""Cose los suelos que quedaron abiertos: donde el borde de uno no casa con el de al lado se veía el vacío (una tira del color del cielo).

Cada módulo cierra sus escalones, pero entre dos módulos, en las escaleras y en la orilla de la carretera quedaban rendijas de 2 a 30 cm. Aquí se
buscan todas con la malla ya montada: borde de suelo sin vecino a su misma cota y que alguien pueda ver desde lo que se pisa. De esos bordes
cuelga una cara vertical. Va 4 mm metida bajo su suelo, así que cualquier tabica que ya existiera la tapa y no se duplica nada.

Para lo que aún quede (ranuras de umbrales, juntas de puertas de tablas, esquinas) hay una lámina de tierra casi negra enterrada bajo todo el pueblo:
por una rendija se ve sombra y no cielo.

`cose(B, ctx)` lo llama level.build() justo antes de la poda. Minuto y medio."""
import math
import time

import numpy as np

from . import base as b

# material de la cara según el del suelo del que cuelga, y cuánto se oscurece
CARA = {'alb_adoquin_rojo': ('curb', .95), 'asphalt': ('asphalt', .62), 'alb_tierra': ('alb_tierra', .8), 'dirt': ('alb_tierra', .8), 'alb_bancal': ('alb_tierra', .8),
        'curb': ('curb', .9)}
SIERRA = 'alb_sierra_cerca'
PASA = {'alb_calcas', 'foliage', 'netting', 'scrim'}      # no tapan la vista
METIDO = .004
VUELO = .16                                               # hasta cuánto puede volar un borde sobre su pared
TOPE = .9                                                 # un escalón mayor no es una rendija: lo cierra el módulo que lo dibuja
FONDO = 16.0                                              # lado de la rejilla de la lámina enterrada
OSCURO = (.05, .045, .04, 1)
# trozos de suelo que faltaban: (material, contorno en planta (x, z), cota)
REMIENDOS = (
    ('alb_adoquin_rojo', [(-20.10, -11.65), (-17.12, -8.98), (-16.93, -9.24), (-19.48, -12.10)], 3.030),      # cuña entre la era baja y la escalinata
    ('asphalt', [(-51.10, -47.44), (-50.50, -48.30), (-50.25, -48.08), (-50.92, -47.32)], -12.060),         # cuña entre la carretera y el gran muro
    ('asphalt', [(-50.50, -48.30), (-49.74, -48.98), (-49.50, -48.72), (-50.25, -48.08)], -12.060),
)
ABIERTOS = ((-43.1, -73.8, 1.6),)                         # (x, z, radio): bordes que se quedan como están; aquí la cara tapaba la vista del jardín de la fuente


def lamina(B, ctx, V, x0, z0, x1, z1):
    """Fondo enterrado: por debajo de todo lo dibujado en cada casilla y sus vecinas."""
    nx, nz = int(math.ceil((x1 - x0) / FONDO)), int(math.ceil((z1 - z0) / FONDO))
    H = np.full((nz + 2, nx + 2), np.inf)                 # mínimo por casilla, con un borde de más
    i, j = np.floor((V[:, 0] - x0) / FONDO).astype(int) + 1, np.floor((V[:, 2] - z0) / FONDO).astype(int) + 1
    k = (i >= 0) & (i < nx + 2) & (j >= 0) & (j < nz + 2)
    np.minimum.at(H, (j[k], i[k]), V[k, 1])
    N = np.minimum(np.minimum(H[:-1, :-1], H[1:, :-1]), np.minimum(H[:-1, 1:], H[1:, 1:])) - .4          # en cada nudo, el mínimo de sus cuatro casillas
    fin = np.isfinite(N)
    N[~fin] = N[fin].min()
    pts = [(x0 + a * FONDO, float(N[c, a]), z0 + c * FONDO) for c in range(nz + 1) for a in range(nx + 1)]
    for c in range(nz):                                   # casilla a casilla: cada una va con la malla de su trozo de pueblo
        for a in range(nx):
            i = c * (nx + 1) + a
            q = [pts[i], pts[i + nx + 1], pts[i + nx + 2], pts[i + 1]]
            b.malla(B, 'alb_tierra', q, [(0, 1, 2), (0, 2, 3)], [(p[0], p[2]) for p in q], OSCURO, 'vc')
    return nx * nz * 2


def cose(B, ctx):
    S = getattr(ctx, 'juego', None)
    if S is None or getattr(S, 'V', None) is None or ctx.solo_desgaste:
        return
    try:
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
    except ImportError:
        return
    from .oculto import _Malla
    t0 = time.time()
    V, F, NF, m0, bordes = [], [], [], 0, {}
    for k, q in B.buckets.items():
        if not q.npoly or k[0] in PASA:
            continue
        m = _Malla(k, q)
        T = m.tris()
        c = m.V[T]
        N = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
        L = np.linalg.norm(N, axis=1)
        ok = L > 1e-8
        V.append(m.V)
        F.append(T[ok] + m0)
        NF.append(N[ok] / L[ok][:, None])
        m0 += len(m.V)
        if k[0] not in b.SUELOS and k[0] not in ('alb_bancal', SIERRA):
            continue
        UV, C = np.array(q.uv, float).reshape(-1, 2), np.array(q.col, float).reshape(-1, 4)
        for t in np.flatnonzero(m.N[:, 1] > .4):
            i0, n = m.ini[t], m.n[t]
            P = m.V[m.L[i0:i0 + n]]
            if k[0] == SIERRA and np.hypot(*P[0, [0, 2]]) > 320:
                continue
            R = [tuple(r) for r in np.round(P / .002).astype(int).tolist()]
            for j in range(n):
                g = (j + 1) % n
                if R[j] != R[g]:
                    bordes.setdefault((R[j], R[g]), (P[j], P[g], UV[i0 + j], UV[i0 + g], C[i0 + j], k))
    N = np.concatenate(NF)
    todo = np.concatenate(V)
    arbol = BVHTree.FromPolygons(todo.tolist(), np.concatenate(F).tolist())
    j, i = np.nonzero(S.V)
    k = (j % 4 == 0) & (i % 4 == 0)
    j, i = j[k], i[k]
    E = np.stack([S.ox + i * S.RASTER, S.H[j, i] + 1.65, S.oz + j * S.RASTER], 1)
    azar = np.random.default_rng(7)
    celdas = {}

    def ojos(p):
        c = int(p[0] // 4), int(p[2] // 4)
        if c not in celdas:
            d = np.hypot(E[:, 0] - c[0] * 4 - 2, E[:, 2] - c[1] * 4 - 2)
            w = [np.flatnonzero((d >= a) & (d < z)) for a, z in ((0, 8), (8, 25), (25, 90), (90, 220))]
            celdas[c] = E[np.concatenate([x if len(x) <= n else azar.choice(x, n, replace=False) for x, n in zip(w, (90, 50, 30, 20))])]
        return celdas[c]

    def tapa(o, d, largo, cara):
        """¿algo que mire hacia `cara` (+1: a favor del rayo) antes de `largo`? Las caras vistas por detrás no se dibujan."""
        r = 0.0
        for _ in range(10):
            h = arbol.ray_cast(o + d * r, d, largo - r)
            if h[0] is None:
                return None
            if float(N[h[2]] @ np.array(d)) * cara > 0:
                return r + h[3]
            r += h[3] + .0005
        return None

    baja = Vector((0, -1, 0))
    cand = hechos = 0
    hoja = ctx.costuras_puestas = []                       # para mirarlas: (material del suelo, esquinas, alto)
    largo_total = 0.0
    for (ra, rb), (p, q, up, uq, col, k) in bordes.items():
        if (rb, ra) in bordes:
            continue
        d = q - p
        L = float(np.linalg.norm(d))
        lado = np.array((-d[2], 0.0, d[0]))                      # d x arriba: hacia fuera del polígono
        w = np.hypot(lado[0], lado[2])
        if L < .02 or w < 1e-6 or k[0] == 'alb_tierra' and any(math.hypot(p[0] + d[0] / 2 - x, p[2] + d[2] / 2 - z) < r for x, z, r in ABIERTOS):
            continue
        lado /= w
        cierra, hondo, alto, nada = True, 0.0, False, False
        for t in (.2, .5, .8):
            for fuera in (.006, .03, .08):               # la última salta la tira de un bordillo o de una bionda pegada al borde
                o = Vector(p + d * t + lado * fuera + (0, .4, 0))
                h = tapa(o, baja, 60.0, -1)
                if h is None:                            # el vacío
                    cierra, nada, hondo = False, True, max(hondo, .5)
                elif h - .4 > TOPE:                       # balcón, alféizar, azotea o muro: debajo hay calle y no falta nada
                    alto = True
                elif h - .4 > .02:                       # menos de 2 cm no se nota: detrás está la lámina
                    cierra, hondo = False, max(hondo, h - .4)
        if cierra or alto and not nada:
            continue
        dentro = Vector(-lado)                                    # albardilla o huella que vuela sobre su pared: la pared ya cierra por detrás
        if all(tapa(Vector(p + d * t + lado * .02 - (0, z, 0)), dentro, VUELO, -1) is not None
               for t in (.15, .5, .85) for z in (.06, .12, .2, .35, .55, .8) if z == .06 or z < hondo - .03):
            continue
        cand += 1
        hondo = min(max(hondo + .08, .30), 1.7)
        n = max(1, math.ceil(L / 1.2))
        ve = []
        for a in range(n):
            visto = False
            for t in (.5, .12, .88):
                x = p + d * ((a + t) / n) - lado * METIDO
                O = ojos(x)
                D = O - x
                l_ = np.sqrt((D * D).sum(1))
                f = np.flatnonzero((D @ lado > .02 * l_) & (D[:, 1] > 0))
                f = f[np.argsort(l_[f])]
                for z in (.014, .05, .12, .25, .6, 1.2):
                    if z >= hondo:
                        break
                    y = Vector(x - (0, z, 0))
                    for e in f:
                        v = Vector(O[e]) - y
                        r = v.length
                        if tapa(y, v / r, r, 1) is None:
                            visto = True
                            break
                    if visto:
                        break
                if visto:
                    break
            ve.append(visto)
        a = 0
        while a < n:
            if not ve[a]:
                a += 1
                continue
            z = a
            while z < n and ve[z]:
                z += 1
            t0_, t1_ = a / n, z / n
            P0, P1 = p + d * t0_ - lado * METIDO, p + d * t1_ - lado * METIDO
            if k[0] == SIERRA:                                  # la misma tierra, con su textura doblada hacia abajo
                mat, modo, tinte = k[0], k[1], tuple(col)
                U0, U1 = up + (uq - up) * t0_, up + (uq - up) * t1_
                e = (uq - up) / L
                U = [U0, U1, U1 + (e[1] * hondo, -e[0] * hondo), U0 + (e[1] * hondo, -e[0] * hondo)]
            else:
                mat, g = CARA.get(k[0], ('alb_cemento', .8))
                modo, tinte = 'vc', (g, g * .98, g * .95, 1)
                s = P0[0] * .71 + P0[2] * .71
                U = [(s, hondo), (s + L * (t1_ - t0_), hondo), (s + L * (t1_ - t0_), 0), (s, 0)]
            pts = [tuple(P0), tuple(P1), (P1[0], P1[1] - hondo, P1[2]), (P0[0], P0[1] - hondo, P0[2])]
            b.malla(B, mat, pts, [(0, 3, 2), (0, 2, 1)], [tuple(map(float, u)) for u in U], tinte, modo)
            hechos += 1
            hoja.append((k[0], [tuple(map(float, q_)) for q_ in pts], hondo))
            largo_total += L * (t1_ - t0_)
            a = z
    for mat, anillo, y in REMIENDOS:
        giro = sum(z0 * x1 - x0 * z1 for (x0, z0), (x1, z1) in zip(anillo, anillo[1:] + anillo[:1])) > 0
        b.malla(B, mat, [(x, y, z) for x, z in anillo], [(0, i, i + 1) if giro else (0, i + 1, i) for i in range(1, len(anillo) - 1)], anillo, b.BLANCO, 'lm')
    Z = ctx.datos.ZONA
    n_ = lamina(B, ctx, todo, Z[0] - 20, Z[1] - 20, Z[2] + 20, Z[3] + 20)
    ctx.costuras = hechos
    print(f'[costuras] {len(bordes)} bordes de suelo, {cand} sin vecino a su cota; {hechos} caras nuevas, {largo_total:.0f} m; lámina de {n_} triángulos; {time.time() - t0:.0f} s')
