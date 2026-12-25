"""Piezas comunes de los mapas de la costa. El contrato entre módulos está en docs/maps/miami_platja/CONTRATO.md.

Coordenadas del juego: x este, y arriba, z sur. Planta: puntos (x, z) con area() > 0 (horario visto en el mapa); hacia
fuera de la arista a→b es (dz, −dx)/L y su extremo izquierdo, visto desde fuera, es b. En el plano de un muro: (u, v),
u hacia la derecha visto desde fuera y v hacia arriba; W sale del muro.
"""
import math
import os
import random
import zlib

import numpy as np

from lvl import building as BLD
from lvl import geo
from lvl.geo import Frame

from . import poli
from .poli import area, dentro, limpia, solapes  # noqa: F401  (se reexportan)

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
FUENTES = os.path.join(RAIZ, 'tools', 'world', 'miami_platja')
DERIVADOS = os.path.join(FUENTES, 'derived')
BLANCO = (1.0, 1.0, 1.0, 1.0)
HIERRO = (0.035, 0.035, 0.035, 1.0)        # barandillas y rejas negras (con material 'iron')
ENTERRADO = 0.35                           # lo que baja un muro por debajo del suelo para no dejar rendijas

# suelos que se pisan: colisionan solos, se despliegan en parches en planta y llevan toda la densidad del lightmap
SUELOS = {'mp_asfalto_viejo', 'mp_asfalto_parche', 'mp_rojo', 'mp_losa', 'mp_panot', 'mp_rosada', 'mp_bordillo', 'mp_tierra', 'mp_terrazo',
          'asphalt', 'sidewalk', 'paving', 'cobble', 'dirt', 'gravel', 'curb', 'concrete_floor', 'tile_floor'}


def azar(*clave):
    """Generador aleatorio propio y repetible: azar('puerta', id_parte, i)."""
    return random.Random(zlib.crc32(repr(clave).encode()))


def rgba(c, a=1.0):
    return (min(1.0, c[0]), min(1.0, c[1]), min(1.0, c[2]), a if len(c) < 4 else c[3])


def hexa(s, base=None):
    """'#rrggbb' sRGB → lineal. Con base=(r, g, b) lineal devuelve el tinte que lleva ese material a ese color."""
    s = s.lstrip('#')
    c = [int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    if base:
        c = [min(1.0, v / max(b, 1e-3)) for v, b in zip(c, base)]
    return (c[0], c[1], c[2], 1.0)


# ------------------------------------------------------------------------------------------------ triangulación
def dentro_anillos(anillos, x, z):
    """Dentro del contorno y fuera de los huecos. x, z: escalares o arrays."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    out = None
    for k, r in enumerate(anillos):
        r = np.asarray([p[:2] for p in r], float)
        c = np.zeros(x.shape, bool)
        for (x0, z0), (x1, z1) in zip(np.roll(r, 1, 0), r):
            if z0 == z1:
                continue
            c ^= ((z0 > z) != (z1 > z)) & (x < (x1 - x0) * (z - z0) / (z1 - z0) + x0)
        out = c if k == 0 else out & ~c
    return out


def triangula(anillos, puntos=(), aristas=()):
    """Triangulación de Delaunay con los bordes respetados. anillos = [contorno, *huecos]; puntos = vértices interiores
    sueltos; aristas = segmentos ((x, z), (x, z)) que tienen que salir como arista. Devuelve (pts, tris) con triángulos
    de área positiva (cara a +W en un muro; para un suelo que mira arriba hay que invertirlos, como hace `tapa`).
    En Blender usa mathutils (robusta y rápida: admite huecos que cortan el contorno); fuera, el recorte de orejas."""
    pts, ed = [], []
    for r in anillos:
        b, n = len(pts), len(r)
        pts += [(float(p[0]), float(p[1])) for p in r]
        ed += [(b + i, b + (i + 1) % n) for i in range(n)]
    pts += [(float(p[0]), float(p[1])) for p in puntos]
    for a, c in aristas:
        ed.append((len(pts), len(pts) + 1))
        pts += [(float(a[0]), float(a[1])), (float(c[0]), float(c[1]))]
    try:
        from mathutils import Vector
        from mathutils.geometry import delaunay_2d_cdt
    except ImportError:
        return poli.triangula(anillos)
    cx, cz = pts[0]                          # cerca del origen: mathutils guarda los puntos en coma flotante de 32 bits
    vs, _, fs, ov, _, _ = delaunay_2d_cdt([Vector((x - cx, z - cz)) for x, z in pts], ed, [], 0, 1e-4, True)
    P = [pts[o[0]] if o else (v.x + cx, v.y + cz) for v, o in zip(vs, ov)]
    if not fs:
        return P, []
    F = np.array([tuple(f) for f in fs], int)
    A = np.array(P)
    c = A[F].mean(1)
    e1, e2 = A[F[:, 1]] - A[F[:, 0]], A[F[:, 2]] - A[F[:, 0]]
    ar = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    ok = dentro_anillos(anillos, c[:, 0], c[:, 1]) & (np.abs(ar) > 1e-7)
    tris = [tuple(int(i) for i in (f if a > 0 else f[::-1])) for f, a in zip(F[ok], ar[ok])]
    used = sorted({i for t in tris for i in t})
    re = {i: k for k, i in enumerate(used)}
    return [P[i] for i in used], [tuple(re[i] for i in t) for t in tris]


# ------------------------------------------------------------------------------------------------ mallas
def malla(B, mat, pts, tris, uvs, tinte=BLANCO, modo='lm', suave=False, normales=None, celda=None):
    """Triángulos (o polígonos) con vértices compartidos. pts 3D; uvs por vértice, en metros; tinte RGBA para toda la
    malla; normales por vértice opcionales (terreno: iguales a los dos lados de una frontera entre materiales)."""
    if not tris:
        return
    if celda is None:
        n = len(pts)
        celda = geo.cell_of(sum(p[0] for p in pts) / n, sum(p[2] for p in pts) / n)
    b = B.bucket(mat, modo, celda)
    if normales is not None and b.nrm is None:
        b.nrm = []
        for poly in b.polys:
            b.nrm.extend(geo.poly_normal([tuple(b.verts[i * 3:i * 3 + 3]) for i in poly]) * len(poly))
    k = len(b.nrm) if b.nrm is not None else 0
    b.add_shared(pts, tris, [[uvs[i] for i in t] for t in tris], rgba(tinte), suave)
    if normales is not None:
        b.nrm[k:] = [c for t in tris for i in t for c in normales[i]]
    B.tri_count += sum(len(t) - 2 for t in tris)


def col_tris(B, pts, tris, superficie='concrete', solido=True, disparo=False, tag=None):
    """Colisión de una malla (2 decimales). disparo=False: las balas usan la malla visible, que ya frena."""
    P = [[round(c, 2) for c in p] for p in pts]
    B.collider_tris([[P[i] for i in t] for t in tris], surface=superficie, solid=solido, shoot=disparo, tag=tag)


# ------------------------------------------------------------------------------------------------ muros
def marco(a, b, y=0.0):
    """(Frame, ancho) del muro sobre la arista a→b de un contorno con area() > 0, visto desde fuera; v = 0 en `y`."""
    L = math.dist(a[:2], b[:2])
    fr = Frame.facade((b[1] - a[1]) / L, -(b[0] - a[0]) / L, (b[0], y, b[1]))
    fr.u0 = fr.O[0] * fr.U[0] + fr.O[2] * fr.U[2]        # textura continua entre muros alineados
    return fr, L


def perfil(p, W):
    """Número o [(u, v), …] → polilínea de u = 0 a u = W."""
    if isinstance(p, (int, float)):
        return [(0.0, float(p)), (W, float(p))]
    p = sorted((float(u), float(v)) for u, v in p)
    en = lambda u: float(np.interp(u, [q[0] for q in p], [q[1] for q in p]))  # noqa: E731
    return [(0.0, en(0.0))] + [q for q in p if 1e-3 < q[0] < W - 1e-3] + [(W, en(W))]


def arco(u0, v0, u1, v_arranque, flecha, n=10):
    """Hueco con arco (elipse) sobre dos jambas, para `muro(huecos=…)`."""
    c, a = (u0 + u1) / 2, (u1 - u0) / 2
    return [(u0, v0), (u1, v0)] + [(c + a * math.cos(t), v_arranque + flecha * math.sin(t))
                                   for t in (math.pi * i / n for i in range(n + 1))]


def _hueco(h):
    if hasattr(h, 'u0'):
        h = (h.u0, h.v0, h.u1, h.v1)
    if len(h) == 4 and not hasattr(h[0], '__len__'):
        u0, v0, u1, v1 = h
        return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    return list(h)


def muro(B, mat, fr, W, abajo, arriba, huecos=(), tinte=BLANCO, modo='lm', colision='plaster', u=(0.0, None), celda=None):
    """Paño vertical con base y coronación en polilínea y huecos de cualquier forma (Op, rectángulo o lista de puntos).
    abajo, arriba: número o [(u, v), …]. u=(inicio, fin) recorta los extremos (esquinas redondeadas). colision: nombre de
    superficie, o None. La colisión no tiene huecos: las puertas que se cruzan andando van aparte (ver CONTRATO)."""
    ab, ar = perfil(abajo, W), perfil(arriba, W)
    a, b = u[0], W if u[1] is None else u[1]
    corta = lambda q: [(a, float(np.interp(a, *zip(*q))))] + [p for p in q if a + 1e-3 < p[0] < b - 1e-3] + [(b, float(np.interp(b, *zip(*q))))]  # noqa: E731
    ab, ar = corta(ab), corta(ar)
    if max(p[1] for p in ar) - min(p[1] for p in ab) < 0.01:
        return
    p2, tris = triangula([ab + ar[::-1]] + [_hueco(h) for h in huecos])
    malla(B, mat, [fr.p(*p) for p in p2], tris, [(fr.u0 + p[0], fr.O[1] + p[1]) for p in p2], tinte, modo, celda=celda)
    if colision:
        p2, tris = triangula([ab + ar[::-1]])
        col_tris(B, [fr.p(*p) for p in p2], tris, colision)


def zocalo(B, mat, fr, W, suelo, alto, huecos=(), vuelo=0.02, tinte=BLANCO, horizontal=False, u=(0.0, None)):
    """Zócalo que sobresale `vuelo` del muro: sigue la pendiente (suelo = [(u, v), …]) o se corona a nivel. Devuelve la
    polilínea de su coronación, para arrancar el muro 5 cm por debajo de ella."""
    s = perfil(suelo, W)
    top = [(p[0], max(q[1] for q in s) + alto if horizontal else p[1] + alto) for p in s]
    a, b = u[0], W if u[1] is None else u[1]
    f2 = fr.sub(0.0, 0.0, vuelo)
    f2.u0 = fr.u0
    muro(B, mat, f2, W, [(p[0], p[1] - ENTERRADO) for p in s], top, huecos, tinte, colision=None, u=u)
    cortes = sorted((max(a, min(q[0] for q in _hueco(h))), min(b, max(q[0] for q in _hueco(h)))) for h in huecos
                    if min(q[1] for q in _hueco(h)) < max(t[1] for t in top))
    en = lambda x: float(np.interp(x, *zip(*top)))  # noqa: E731
    x = a
    for c0, c1 in cortes + [(b, b)]:
        if c0 - x > 0.02:
            q = [x] + [t[0] for t in top if x + 1e-3 < t[0] < c0 - 1e-3] + [c0]
            cinta(B, mat, [fr.p(k, en(k), vuelo) for k in q], [fr.p(k, en(k), 0.0) for k in q], tinte, 'vc')
        x = max(x, c1)
    return top


def recorte_esquina(na, nb, r):
    """Cuánto hay que recortar cada paño en una esquina convexa redondeada con radio r (na, nb: normales (x, z))."""
    c = max(-0.95, min(1.0, na[0] * nb[0] + na[1] * nb[1]))
    return r * math.sqrt((1 - c) / (1 + c))


def esquina(B, mat, c, na, nb, y0, y1, r=0.05, tinte=BLANCO, seg=3, modo='vc'):
    """Canto redondeado de una esquina convexa en planta c=(x, z), entre los paños de normales na y nb. y0/y1: cotas."""
    k = 1.0 + na[0] * nb[0] + na[1] * nb[1]
    ox, oz = c[0] - r * (na[0] + nb[0]) / k, c[1] - r * (na[1] + nb[1]) / k
    t0, t1 = math.atan2(na[1], na[0]), math.atan2(nb[1], nb[0])
    d = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
    if d < 0:                                  # siempre de derecha a izquierda visto desde fuera
        t0, d = t1, -d
    n = [(math.cos(t0 + d * i / seg), math.sin(t0 + d * i / seg)) for i in range(seg + 1)]
    pts, nr, uv = [], [], []
    for i, (nx, nz) in enumerate(n):
        for y in (y0, y1):
            pts.append((ox + r * nx, y, oz + r * nz))
            nr.append((nx, 0.0, nz))
            uv.append((-r * d * i / seg, y))
    malla(B, mat, pts, [(2 * i + 2, 2 * i, 2 * i + 1, 2 * i + 3) for i in range(seg)], uv, tinte, modo, True, nr)


# ------------------------------------------------------------------------------------------------ superficies
def tapa(B, mat, anillos, y, tinte=BLANCO, modo='lm', giro=0.0, origen=(0.0, 0.0), paso=0.0, puntos=(), aristas=(),
         normales=None, colision=None, abajo=False, uv=None, celda=None):
    """Superficie sobre una planta [contorno, *huecos], vista desde arriba (abajo=True: un techo). y: cota o función
    y(x, z) vectorizada; con paso > 0 añade una rejilla interior para seguir el relieve. giro (rad) y origen orientan la
    textura; uv(x, z) → (u, v) la sustituye. normales: función (x, z) → (nx, ny, nz). colision solo hace falta si el
    material no es de suelo (los suelos ya colisionan solos)."""
    ps = list(puntos)
    if paso > 0:
        A = np.array([p[:2] for p in anillos[0]])
        (x0, z0), (x1, z1) = A.min(0), A.max(0)
        X, Z = np.meshgrid(np.arange(math.floor(x0 / paso) * paso, x1, paso), np.arange(math.floor(z0 / paso) * paso, z1, paso))
        m = dentro_anillos(anillos, X, Z)
        X, Z = X[m], Z[m]
        for r in anillos:                       # ni pegados al borde (astillas)
            q = np.array([p[:2] for p in r])
            for a, b in zip(q, np.roll(q, -1, 0)):
                d = b - a
                t = np.clip(((X - a[0]) * d[0] + (Z - a[1]) * d[1]) / max(1e-9, d @ d), 0, 1)
                k = np.hypot(X - a[0] - t * d[0], Z - a[1] - t * d[1]) > paso * 0.35
                X, Z = X[k], Z[k]
        ps += list(zip(X.tolist(), Z.tolist()))
    p2, tris = triangula(anillos, ps, aristas)
    if not tris:
        return
    A = np.array(p2)
    Y = np.broadcast_to(np.asarray(y(A[:, 0], A[:, 1]) if callable(y) else y, float), (len(A),))
    pts = [(float(a), float(h), float(b)) for (a, b), h in zip(p2, Y)]
    if not abajo:
        tris = [t[::-1] for t in tris]
    if uv:
        U = [tuple(map(float, uv(*p))) for p in p2]
    else:
        c, s = math.cos(giro), math.sin(giro)
        U = [((x - origen[0]) * c - (z - origen[1]) * s, -(x - origen[0]) * s - (z - origen[1]) * c) for x, z in p2]
    nr = [tuple(map(float, normales(*p))) for p in p2] if normales else None
    malla(B, mat, pts, tris, U, tinte, modo, callable(y), nr, celda)
    if colision:
        col_tris(B, pts, tris, colision)


def cinta(B, mat, abajo, arriba, tinte=BLANCO, modo='lm', suave=False, colision=None, u0=0.0, celda=None):
    """Banda entre dos polilíneas 3D del mismo número de puntos, recorridas de izquierda a derecha vistas desde fuera."""
    n = len(abajo)
    pts, uv, L = [], [], u0
    for i in range(n):
        if i:
            L += math.dist(abajo[i], abajo[i - 1])
        pts += [tuple(abajo[i]), tuple(arriba[i])]
        uv += [(L, 0.0), (L, math.dist(abajo[i], arriba[i]))]
    tris = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)]
    malla(B, mat, pts, tris, uv, tinte, modo, suave, celda=celda)
    if colision:
        col_tris(B, pts, [t for q in tris for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))], colision)


def desplaza(eje, d, cerrado=False):
    """Polilínea en planta paralela a `eje` a distancia d hacia su izquierda en el mapa ((dz, −dx)), con ingletes."""
    n = len(eje)
    seg = [((b[1] - a[1]) / math.dist(a[:2], b[:2]), -(b[0] - a[0]) / math.dist(a[:2], b[:2]))
           for a, b in zip(eje, list(eje[1:]) + ([eje[0]] if cerrado else []))]
    out = []
    for i in range(n):
        n0 = seg[i - 1] if (i or cerrado) else seg[0]
        n1 = seg[i % len(seg)] if (i < n - 1 or cerrado) else seg[-1]
        k = max(0.35, 1 + n0[0] * n1[0] + n0[1] * n1[1])
        out.append((eje[i][0] + d * (n0[0] + n1[0]) / k, eje[i][1] + d * (n0[1] + n1[1]) / k))
    return out


def murete(B, eje, suelo, alto, grosor=0.3, mat='mp_enfoscado', mat_tapa='mp_hormigon', vuelo=0.03, canto=0.06, tinte=BLANCO,
           tinte_tapa=BLANCO, horizontal=False, cerrado=False, colision='plaster', paso=1.5):
    """Tapia, pretil o murete a lo largo de una polilínea en planta, con su albardilla. Sigue el suelo (función y(x, z))
    o se corona a nivel del punto más alto (horizontal=True). `mat` puede ser (cara izquierda, cara derecha)."""
    ej = [tuple(eje[0][:2])]
    for a, b in zip(eje, list(eje[1:]) + ([eje[0]] if cerrado else [])):     # subdivide para seguir la cuesta
        k = max(1, int(math.dist(a[:2], b[:2]) / paso + 0.5)) if not horizontal else 1
        ej += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
    if cerrado:
        ej.pop()
    izq, der = desplaza(ej, grosor / 2, cerrado), desplaza(ej, -grosor / 2, cerrado)
    g = [float(suelo(x, z)) for x, z in ej]
    gi, gd = [float(suelo(x, z)) for x, z in izq], [float(suelo(x, z)) for x, z in der]
    top = [max(g) + alto] * len(ej) if horizontal else [v + alto for v in g]
    if cerrado:
        for q in (izq, der, g, gi, gd, top):
            q.append(q[0])
    m = mat if isinstance(mat, (tuple, list)) else (mat, mat)
    ab = lambda p, h: [(x, v, z) for (x, z), v in zip(p, h)]  # noqa: E731
    cara_i = (ab(izq, [v - ENTERRADO for v in gi]), ab(izq, top))
    cara_d = (ab(der, [v - ENTERRADO for v in gd]), ab(der, top))
    cinta(B, m[0], cara_i[0][::-1], cara_i[1][::-1], tinte, colision=colision)
    cinta(B, m[1], cara_d[0], cara_d[1], tinte, colision=colision)
    if not cerrado:
        for (p, q) in ((0, 0), (-1, -1)):
            a, b = (cara_i, cara_d) if p == 0 else (cara_d, cara_i)
            cinta(B, m[0], [a[0][q], b[0][q]], [a[1][q], b[1][q]], tinte, 'vc', colision=colision)
    # albardilla
    zi, zd = desplaza(ej, grosor / 2 + vuelo, cerrado), desplaza(ej, -grosor / 2 - vuelo, cerrado)
    if cerrado:
        zi.append(zi[0])
        zd.append(zd[0])
    t2 = [v + canto for v in top]
    cinta(B, mat_tapa, ab(zi, t2)[::-1], ab(zd, t2)[::-1], tinte_tapa, 'lm', colision=colision)
    cinta(B, mat_tapa, ab(zi, top)[::-1], ab(zi, t2)[::-1], tinte_tapa, 'vc')
    cinta(B, mat_tapa, ab(zd, top), ab(zd, t2), tinte_tapa, 'vc')
    if vuelo > 0.005:
        cinta(B, mat_tapa, ab(izq, top)[::-1], ab(zi, top)[::-1], tinte_tapa, 'vc')
        cinta(B, mat_tapa, ab(der, top), ab(zd, top), tinte_tapa, 'vc')
    if not cerrado:
        for k, (p, q) in ((0, (zi, zd)), (-1, (zd, zi))):
            cinta(B, mat_tapa, [(p[k][0], top[k], p[k][1]), (q[k][0], top[k], q[k][1])],
                  [(p[k][0], t2[k], p[k][1]), (q[k][0], t2[k], q[k][1])], tinte_tapa, 'vc')


def baranda(B, linea, alto=0.95, sep=0.115, color=HIERRO, postes=1.8, pasamanos=0.022, barrotes=True, colision=True):
    """Barandilla de hierro por una polilínea 3D (cotas del apoyo): pasamanos, zócalo inferior, postes y barrotes."""
    P = [tuple(p) for p in linea]
    up = lambda p, h: (p[0], p[1] + h, p[2])  # noqa: E731
    B.tube('iron', [up(p, alto) for p in P], pasamanos, seg=8, color=color)
    B.tube('iron', [up(p, 0.1) for p in P], 0.012, seg=4, color=color, smooth=False)
    if barrotes:
        B.tube('iron', [up(p, alto - 0.12) for p in P], 0.012, seg=4, color=color, smooth=False)
    for a, b in zip(P, P[1:]):
        L = math.hypot(b[0] - a[0], b[2] - a[2])
        yaw = math.atan2(-(b[2] - a[2]), b[0] - a[0])
        en = lambda t: tuple(a[k] + (b[k] - a[k]) * t for k in range(3))  # noqa: E731
        n = max(1, int(L / postes + 0.5))
        for i in range(n + 1):
            q = en(i / n)
            B.obox('iron', (q[0], q[1] - 0.05, q[2]), (0.04, alto + 0.05, 0.04), yaw, color, 'vc', 'frlk')
        if barrotes:
            m = max(1, int(L / sep))
            for i in range(1, m):
                q = en(i / m)
                B.obox('iron', (q[0], q[1] + 0.1, q[2]), (0.014, alto - 0.22, 0.014), yaw, color, 'vc', 'frlk')
        if colision:
            v = [a, b, up(b, alto), up(a, alto)]
            col_tris(B, v, [(0, 1, 2), (0, 2, 3)], 'metal')


def desgaste(B, fr, W, clave, huecos=()):
    """Salpicadura, humedad y suciedad al pie de una fachada y chorretones bajo las ventanas (mapa de desgaste)."""
    r = azar('desgaste', clave)
    U, N, p0 = (fr.U[0], fr.U[2]), (fr.W[0], fr.W[2]), fr.p(0.0, 0.0, 0.0)
    s = lambda: r.randrange(1 << 20)  # noqa: E731
    B.wear.append(dict(t='splash', p0=p0, U=U, W=N, len=W, h=(0.15, 0.55), k=0.85, s=s()))
    B.wear.append(dict(t='foot', p0=p0, U=U, W=N, len=W, d=0.5, k=0.7, s=s()))
    B.wear.append(dict(t='damp', p0=p0, U=U, W=N, len=W, h=(0.45, 1.2), k=0.9, s=s()))
    for o in huecos:
        if getattr(o, 'kind', '') in ('window', 'gwindow', 'balcony'):
            B.wear.append(dict(t='drip', p=fr.p(o.uc, o.v0 - 0.07, 0.0), U=U, W=N, w=o.w + 0.12, L=1.2, k=0.6, s=s()))


Op = BLD.Op
