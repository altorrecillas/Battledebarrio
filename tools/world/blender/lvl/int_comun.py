"""Piezas comunes de los interiores de Calle del Sol (int_bar.py, int_casa.py, int_mercado.py).

Aquí solo lo que usan los tres; cada módulo tiene sus propios muebles. Coordenadas del juego (x este, y arriba, z sur).
"""
import math
import os
import sys

from .geo import Frame

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import atlas_interiores as AI  # noqa: E402


def marco(p, yaw=0.0):
    """Marco local con origen en p: u a la derecha de quien lo mira de frente, v arriba, w hacia quien lo mira.
    yaw 0 = el frente mira a +Z (convenio del kit)."""
    c, s = math.cos(yaw), math.sin(yaw)
    return Frame(tuple(p), (c, 0.0, -s), (0.0, 1.0, 0.0), (s, 0.0, c))


def lamina(B, nombre, fr, u, v, w=0.006, ancho=None, alto=None, color=(1, 1, 1), rug=0.45, mode='vc', parte=(0, 0, 1, 1)):
    """Pega la celda «nombre» del atlas «estancias» en el plano w del marco, centrada en (u, v). Sin medidas usa las de la celda."""
    W, H = AI.medida(nombre)
    a, h = (ancho or W) / 2, (alto or H) / 2
    u0, v0, u1, v1 = AI.uv(nombre, *parte)
    B.quad_uv('estancias', [fr.p(u - a, v - h, w), fr.p(u + a, v - h, w), fr.p(u + a, v + h, w), fr.p(u - a, v + h, w)],
              [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (*color, rug), mode)


def rejilla(B, mat, P, C, uv, suave=True):
    """Rejilla P[fila][columna] con un color rgba por punto C[fila][columna] y uv(fila, columna)."""
    n = len(P[0])
    b = B._bucket_for(mat, 'vc', [P[0][0]])
    polys = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(P) - 1) for i in range(n - 1)]
    k = len(b.col)
    b.add_shared([p for f in P for p in f], polys, [[uv(q // n, q % n) for q in pl] for pl in polys], (1, 1, 1, 1), suave)
    b.col[k:] = [x for pl in polys for q in pl for x in C[q // n][q % n]]


def uv_lona(ancho, alto):
    """Tela lisa del atlas de toldos (fila de arriba, bajo el pespunte): fracciones de ancho y alto → uv, con el tejido a su tamaño."""
    return lambda s, t: (s * ancho, 0.892 + 0.09 * min(1.0, t * alto / 0.75))


def portada(B, i, fr, u, v, w=0.006, giro=0.0, rug=0.35, color=(1, 1, 1)):
    """Revista de 21 × 28 cm con la portada i del atlas (0…17), centrada en (u, v) y ladeada `giro` radianes."""
    u0, v0, u1, v1 = AI.uv_portada(i)
    c, s = math.cos(giro), math.sin(giro)
    B.quad_uv('estancias', [fr.p(u + a * c - b * s, v + a * s + b * c, w) for a, b in ((-0.105, -0.14), (0.105, -0.14), (0.105, 0.14), (-0.105, 0.14))],
              [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (*color, rug), 'vc')


def cuadro(B, nombre, fr, u, v, moldura=0.035, fondo=0.025, color=(0.16, 0.09, 0.045, 1), cristal=True, ancho=None, alto=None, mat='varnish'):
    """Lámina enmarcada, colgada en el plano w = 0 del marco. Moldura de cuatro listones y lámina hundida 8 mm."""
    W, H = AI.medida(nombre)
    a, h = (ancho or W) / 2, (alto or H) / 2
    m = moldura
    for (x0, x1, y0, y1, caras) in ((u - a - m, u + a + m, v + h, v + h + m, 'frltb'), (u - a - m, u + a + m, v - h - m, v - h, 'frltb'),
                                    (u - a - m, u - a, v - h, v + h, 'frl'), (u + a, u + a + m, v - h, v + h, 'frl')):
        B.box_frame(mat, fr, x0, x1, y0, y1, 0.0, fondo, color, 'vc', faces=caras)
    lamina(B, nombre, fr, u, v, fondo - 0.008, 2 * a, 2 * h, rug=0.10 if cristal else 0.6)


LISO = ('carton_tapa', 0.50, 0.06, 0.96, 0.52)          # trozo de cartón sin letra ni dibujo


def tinte_carton(rng):
    """Tono de una caja: ni dos cartones iguales, ni todos del color de la foto."""
    k = rng.uniform(0.7, 1.0)
    return (k, k * rng.uniform(0.93, 1.0), k * rng.uniform(0.84, 0.98))


def _lados(F, w, d):
    """Los cuatro costados de una caja con la base centrada en F: (marco de la cara, ancho, distancia al centro)."""
    menos = lambda v: tuple(-x for x in v)
    return ((Frame(F.O, F.U, F.V, F.W), w, d / 2), (Frame(F.O, menos(F.W), F.V, F.U), d, w / 2),
            (Frame(F.O, menos(F.U), F.V, menos(F.W)), w, d / 2), (Frame(F.O, F.W, F.V, menos(F.U)), d, w / 2))


def carton(B, F, w, h, d, celda='carton_a', letra=1, tinte=(1, 1, 1), cinta=True, abierta=None):
    """Caja de cartón con la base centrada en F. letra: 1 = rótulo delante, 0 = detrás (contra la pared); costados y tapa, lisos y con su
    cinta. abierta = cuatro ángulos de caída de las solapas (radianes desde la vertical, hacia fuera): por dentro, cartón liso y en sombra."""
    t = tuple(min(1.0, v) for v in tinte)
    L = _lados(F, w, d)
    liso = lambda fr, u, v, w_, a, b, k: lamina(B, LISO[0], fr, u, v, w_, a, b, tuple(x * k for x in t), 0.9, parte=LISO[1:])
    for i, (g, a, f) in enumerate(L):
        if i == (0 if letra else 2):
            lamina(B, celda, g, 0, h / 2, f, a, h, tuple(x * (0.94, 1.0, 0.9, 1.0)[i] for x in t), 0.9)
        else:
            liso(g, 0, h / 2, f, a, h, (0.94, 1.0, 0.9, 1.0)[i])
    H = Frame(F.O, F.U, tuple(-x for x in F.W), F.V)     # la tapa, vista desde arriba
    if abierta is None:
        liso(H, 0, 0, h, w, d, 1.0)
        if cinta:
            k = (0.36, 0.23, 0.10, 0.28)
            B.box_frame('flat', H, -w / 2, w / 2, -0.024, 0.024, h, h + 0.0012, k, 'vc', faces='f')
            for q in (L[1][0], L[3][0]):
                B.box_frame('flat', q, -0.024, 0.024, h - 0.07, h + 0.001, w / 2, w / 2 + 0.0012, k, 'vc', faces='f')
        return
    liso(H, 0, 0, 0.02, w, d, 0.30)
    for i, (g, a, f) in enumerate(L):
        dentro = Frame(g.p(0, 0, f - 0.004), tuple(-x for x in g.U), g.V, tuple(-x for x in g.W))
        for (v0, v1, k) in ((0.02, h * 0.55, 0.42), (h * 0.55, h, 0.62)):
            liso(dentro, 0, (v0 + v1) / 2, 0, a - 0.008, v1 - v0, k)
        q = abierta[i]                                     # solapa: por fuera y por dentro
        V = tuple(g.V[m] * math.cos(q) + g.W[m] * math.sin(q) for m in range(3))
        W = tuple(g.W[m] * math.cos(q) - g.V[m] * math.sin(q) for m in range(3))
        s = min(w, d) / 2 * 0.96
        S = Frame(g.p(0, h, f), g.U, V, W)
        liso(S, 0, s / 2, 0.0, a * 0.985, s, 0.9)
        liso(Frame(S.O, tuple(-x for x in S.U), V, tuple(-x for x in W)), 0, s / 2, 0.003, a * 0.985, s, 0.8)


def veta(F, a, b, c):
    """Marco de uv para una pieza de madera de a × b × c: la veta (eje v de la textura) sigue su lado más largo."""
    if a >= b and a >= c:
        return Frame(F.O, F.V, F.U, F.W)
    return Frame(F.O, F.U, F.W, F.V) if c > b else None


def _punto_opaco():
    """uv de un punto opaco del atlas de calcas (centro de un cartel): con el color a 0 solo queda el alfa del vértice."""
    import decals as DC
    a, b, c, d = DC.rect_uv('poster_0')
    return ((a + c) / 2, (b + d) / 2)


def _peso(a):
    """Opacidad de una sombra: la mezcla es lineal y un 0,3 apenas se nota en pantalla."""
    return 1.0 - (1.0 - min(0.95, max(0.0, a))) ** 1.7


def sombra(B, x, z, rx, rz=None, k=0.5, yaw=0.0, y=0.0, seg=12, rect=None):
    """Sombra de contacto: mancha negra y blanda en el suelo (material «decals», alfa por vértice). Las lámparas del juego no dan sombra
    y sin esto los muebles parecen pegados encima. `rect` (x0, z0, x1, z1) la recorta en las paredes."""
    rz, c, s, uv = rz or rx, math.cos(yaw), math.sin(yaw), _punto_opaco()
    P, A = [(x, y + 0.006, z)], [_peso(k)]
    for t, f in ((0.48, 0.92), (0.76, 0.42), (1.0, 0.0)):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            u, w = rx * t * math.cos(a), rz * t * math.sin(a)
            px, pz = x + u * c + w * s, z - u * s + w * c
            if rect:
                px, pz = min(max(px, rect[0]), rect[2]), min(max(pz, rect[1]), rect[3])
            P.append((px, y + 0.006, pz))
            A.append(_peso(k * f))
    q = lambda j, i: 1 + j * seg + i % seg
    pol = [(0, q(0, i + 1), q(0, i)) for i in range(seg)] + [(q(j, i), q(j, i + 1), q(j + 1, i + 1), q(j + 1, i)) for j in range(2) for i in range(seg)]
    b = B._bucket_for('decals', 'vc', [P[0]])
    n = len(b.col)
    b.add_shared(P, pol, [[uv] * len(p) for p in pol], (0, 0, 0, 0), False)
    b.col[n:] = [v for p in pol for i in p for v in (0.0, 0.0, 0.0, A[i])]
    B.tri_count += 5 * seg


def sombra_luz(B, x, z, r, h, luces, k=0.75, y=0.0, amb=0.6, rect=None, seg=12):
    """Sombra arrojada en el suelo por un tablero redondo de radio r a la altura h, una por lámpara (x, y, z, intensidad): el disco
    proyectado desde la luz, tan oscuro como lo que esa lámpara pesa allí."""
    E = [i * (ly - y) / max(0.3, (lx - x) ** 2 + (ly - y) ** 2 + (lz - z) ** 2) ** 1.5 for (lx, ly, lz, i) in luces]
    for (lx, ly, lz, _), e in zip(luces, E):
        a = k * e / (sum(E) + amb)
        s = (ly - y) / max(0.2, ly - y - h)
        if a > 0.07:
            sombra(B, lx + (x - lx) * s, lz + (z - lz) * s, r * s * 1.12, k=a, y=y, rect=rect, seg=seg)


def mueble_sombra(B, x0, z0, x1, z1, k=0.55, vuelo=0.2, y=0.0, rect=None, yaw=0.0, c=(0.0, 0.0)):
    """Sombra de un mueble de planta rectangular: el rectángulo, desvanecido `vuelo` metros hacia fuera. Con yaw, medidas respecto a c."""
    uv, cy, sy = _punto_opaco(), math.cos(yaw), math.sin(yaw)
    P, A = [], []
    for e, f in ((-0.06, 1.0), (vuelo * 0.35, 0.5), (vuelo, 0.0)):
        a, b_, cc, d = x0 - e, z0 - e, x1 + e, z1 + e
        g = max(0.0, e) * 0.6                                                                     # esquinas matadas
        for (u, w) in ((a + g, b_), (cc - g, b_), (cc, b_ + g), (cc, d - g), (cc - g, d), (a + g, d), (a, d - g), (a, b_ + g)):
            px, pz = c[0] + u * cy + w * sy, c[1] - u * sy + w * cy
            if rect:
                px, pz = min(max(px, rect[0]), rect[2]), min(max(pz, rect[1]), rect[3])
            P.append((px, y + 0.006, pz))
            A.append(_peso(k * f))
    pol = [tuple(reversed(range(8)))] + [(j * 8 + i, (j + 1) * 8 + i, (j + 1) * 8 + (i + 1) % 8, j * 8 + (i + 1) % 8)[::-1] for j in range(2) for i in range(8)]
    b = B._bucket_for('decals', 'vc', [P[0]])
    n = len(b.col)
    b.add_shared(P, pol, [[uv] * len(p) for p in pol], (0, 0, 0, 0), False)
    b.col[n:] = [v for p in pol for i in p for v in (0.0, 0.0, 0.0, A[i])]
    B.tri_count += 38


def sombras_de(B, desde, rect=None, k=0.5, y=0.0, vuelo=0.2, salvo=()):
    """Una sombra por cada colisionador de mueble puesto desde el número `desde` que llegue al suelo del piso `y`."""
    for q in B.colliders[desde:]:
        if q['kind'] == 'tris' or q['surface'] in ('plaster', 'concrete') or q.get('tag') in salvo:
            continue
        if q['kind'] == 'box':
            (a, y0, b_), (c, y1, d) = q['min'], q['max']
            if abs(y0 - y) < 0.3 and y1 - y0 > 0.2:
                mueble_sombra(B, a, b_, c, d, k, vuelo, y, rect)
        else:
            (x, y0, z), (sx, sy, sz) = q['center'], q['size']
            if abs(y0 - y) < 0.3 and sy > 0.2:
                mueble_sombra(B, -sx / 2, -sz / 2, sx / 2, sz / 2, k, vuelo, y, rect, q['yaw'], (x, z))


def lata_impresa(B, F, u, y, w, cel, i, r=0.053, h=0.14, giro=0.0, rug=0.4):
    """Lata o bote de verdad con la pieza i (0…7) de las celdas 'latas_a', 'latas_b' o 'botes' enrollada por delante, y su tapa."""
    n = 5
    P = [[F.p(u + math.sin(a) * r, yy, w + math.cos(a) * r) for a in (giro - 1.75 + 3.5 * k / n for k in range(n + 1))] for yy in (y, y + h)]
    u0, v0, u1, v1 = AI.uv(cel, i / 8 + 0.002, 0, (i + 1) / 8 - 0.002, 1)
    rejilla(B, 'estancias', P, [[(k, k, k, rug) for k in (0.55, 0.9, 1.0, 1.0, 0.9, 0.55)]] * 2,
            lambda j, k: (u0 + (u1 - u0) * (0.5 + 0.5 * math.sin((k / n - 0.5) * 2.6) / math.sin(1.3)), v0 + (v1 - v0) * j))
    c = (0.42, 0.42, 0.43, 0.35) if cel != 'botes' else ((0.55, 0.40, 0.10, 0.4), (0.06, 0.13, 0.30, 0.4), (0.40, 0.04, 0.03, 0.4), (0.62, 0.62, 0.60, 0.4), (0.55, 0.40, 0.10, 0.4), (0.06, 0.13, 0.30, 0.4), (0.40, 0.04, 0.03, 0.4), (0.62, 0.62, 0.60, 0.4))[i]
    B.poly('flat', [F.p(u + math.sin(a) * r, y + h, w + math.cos(a) * r) for a in (giro + 2 * math.pi * k / 8 for k in range(8))], c, 'vc')


def fila_latas(B, F, cel, x0, x1, y, w, rng, falta=0.12, h=0.14):
    """Fila de latas_impresas sueltas entre x0 y x1: cada una con su giro, alguna que falta y grupos de la misma."""
    x, i, r = x0 + 0.055, rng.randrange(8), 0.053
    while x < x1 - 0.05:
        if rng.random() < 0.55:
            i = rng.randrange(8)
        if rng.random() > falta:
            lata_impresa(B, F, x, y, w + rng.uniform(-0.018, 0.018), cel, i, r, h, rng.gauss(0.0, 0.35))
        x += 2 * r + rng.uniform(0.002, 0.016)
