"""Cervecería La Parra: sala y trastienda (lote WPb). structures.bar() pone paredes, techo, tabique y rótulo; aquí, lo demás.

Sala x −31,38…−18,4, z −3,6…7,6; trastienda x −36,6…−31,62; paso entre las dos z 0,6…2,8; techo 3,9.
Lo llama structures.vestir; piezas comunes con las otras salas en int_comun.py. Todo el azar, con semillas propias.
"""
import math

import signs as SG

from . import geo
from . import int_comun as C
from . import palette as PAL
from . import props as PR
from . import structures as ST
from .geo import Builder, Frame

X0, X1, Z0, Z1, HC = -31.38, -18.4, -3.6, 7.6, 3.9          # sala
TX0, TX1 = -36.6, -31.62                                    # trastienda
PZ0, PZ1, PH = 0.6, 2.8, 2.4                                # paso del tabique

ACERO, CROMO, NEGRO, LOZA = PR.STEEL, PR.CHROME, PR.BLACK, PR.CERAMIC
NOGAL, ROBLE, WENGUE = (0.24, 0.13, 0.065, 1.0), (0.36, 0.21, 0.11, 1.0), (0.14, 0.075, 0.04, 1.0)
BLANCO = (0.8, 0.79, 0.75, 0.3)                             # chapa esmaltada de electrodoméstico
PAPEL = (0.82, 0.81, 0.77, 0.95)
LATON = (0.86, 0.64, 0.33, 0.28)
SKAI = (0.17, 0.028, 0.03, 0.42)                            # polipiel granate de los bancos
VIDRIO = (1.0, 1.0, 1.0, 0.6)
GRIS = (0.30, 0.32, 0.32, 0.5)


# ------------------------------------------------------------------------------------------ utilidades
def paso(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def mezcla(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def caja(B, fr, u0, u1, v0, v1, w0, w1, c, mat='flat', caras='frlt', mode='vc'):
    V = C.veta(fr, abs(u1 - u0), abs(v1 - v0), abs(w1 - w0)) if mat in ('varnish', 'wood') else None
    B.box_frame(mat, fr, u0, u1, v0, v1, w0, w1, c, mode, faces=caras, uvframe=V)


def tubo(B, fr, pts, r, c, mat='flat', seg=6):
    B.tube(mat, [fr.p(*p) for p in pts], r, seg=seg, color=c, mode='vc')


def torno(B, mat, p, prof, seg, c, yaw=0.0, mode='vc'):
    ST.lathe(B, mat, p, prof, seg, yaw, c, mode=mode)


def tumbado(p, yaw=0.0):
    """Marco horizontal: u a la derecha, v hacia el fondo (norte con yaw 0) y w hacia arriba."""
    c, s = math.cos(yaw), math.sin(yaw)
    return Frame(tuple(p), (c, 0.0, -s), (-s, 0.0, -c), (0.0, 1.0, 0.0))


def girado(fr, u, v, a, w=0.0):
    """Marco colgado en (u, v) y ladeado `a` radianes: ningún cuadro está a plomo."""
    c, s = math.cos(a), math.sin(a)
    U = tuple(fr.U[i] * c + fr.V[i] * s for i in range(3))
    V = tuple(fr.V[i] * c - fr.U[i] * s for i in range(3))
    return Frame(fr.p(u, v, w), U, V, fr.W)


def malla(B, mat, P, uv, c, mode='vc', smooth=True, reves=False):
    """Rejilla de puntos P[i][j] con uv(i, j); la cara mira a (dP/di × dP/dj)."""
    ni, nj = len(P), len(P[0])
    pts = [p for fila in P for p in fila]
    polys, uvs = [], []
    for i in range(ni - 1):
        for j in range(nj - 1):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if reves:
                q.reverse()
            polys.append(tuple(a * nj + b for a, b in q))
            uvs.append([uv(a, b) for a, b in q])
    B.bucket(mat, mode, geo.cell_of(P[0][0][0], P[0][0][2])).add_shared(pts, polys, uvs, c, smooth)
    B.tri_count += 2 * len(polys)


def cajal(B, fr, u0, u1, v0, v1, w0, w1, c, mat='varnish', caras='frlt', paso_u=0.55):
    """Como caja, pero partida a lo largo de u: la luz va por vértice y una pieza de siete metros con cuatro muestras sale a manchas."""
    n = max(1, round((u1 - u0) / paso_u))
    for i in range(n):
        q = ''.join(k for k in caras if (k != 'l' or i == 0) and (k != 'r' or i == n - 1))
        caja(B, fr, u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n, v0, v1, w0, w1, c, mat, q)


def torno_c(B, mat, p, prof, seg, yaw=0.0, mode='vc'):
    """Torno con un color por anillo: prof = [(radio, altura, rgba), …]."""
    x, y, z = p
    P = [(x - r * math.sin(yaw + 2 * math.pi * i / seg), y + h, z - r * math.cos(yaw + 2 * math.pi * i / seg)) for (r, h, _) in prof for i in range(seg)]
    pol = [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i) for j in range(len(prof) - 1) for i in range(seg)]
    b = B._bucket_for(mat, mode, [p])
    k = len(b.col)
    b.add_shared(P, pol, [[(0, 0)] * 4] * len(pol), (1, 1, 1, 1), True)
    b.col[k:] = [v for q in pol for i in q for v in prof[i // seg][2]]
    B.tri_count += 2 * len(pol)
    if prof[-1][0] > 0:
        B.poly(mat, P[-seg:], prof[-1][2], mode)


def fuera(B, mat, pts, c, centro, mode='vc'):
    """Polígono que da la espalda al punto `centro`, venga como venga la lista."""
    if geo.v_dot(geo.poly_normal(pts), geo.v_sub(pts[0], centro)) < 0:
        pts = pts[::-1]
    B.poly(mat, pts, c, mode)


def tablero(B, mat, x0, x1, z0, z1, y, nx, nz, c, mode='vc'):
    """Encimera partida en celdas (la luz por vértice necesita vértices); veta a lo largo de x."""
    P = [[(x0 + (x1 - x0) * i / nx, y, z1 + (z0 - z1) * j / nz) for j in range(nz + 1)] for i in range(nx + 1)]
    malla(B, mat, P, lambda i, j: (P[i][j][2], P[i][j][0]), c, mode, smooth=False)


def anillos(B, mat, R, c, mode='vc', tapa=True, base=False):
    """Superficie por anillos cerrados de abajo arriba; cada anillo, de puntos (x, y, z) en el sentido de structures.lathe."""
    n = len(R[0])
    pts = [p for r in R for p in r]
    polys, uvs = [], []
    for k in range(len(R) - 1):
        for i in range(n):
            j = (i + 1) % n
            polys.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
            uvs.append([(i * 0.04, k * 0.1), (i * 0.04 + 0.04, k * 0.1), (i * 0.04 + 0.04, k * 0.1 + 0.1), (i * 0.04, k * 0.1 + 0.1)])
    B.bucket(mat, mode, geo.cell_of(R[0][0][0], R[0][0][2])).add_shared(pts, polys, uvs, c, True)
    B.tri_count += 2 * len(polys)
    if tapa:
        B.poly(mat, R[-1], c, mode)
    if base:
        B.poly(mat, list(reversed(R[0])), c, mode)


def volcar(B, S, O, X, Y, Z):
    """Pasa a B lo construido en el Builder suelto S con otro sitio y otros ejes (sillas caídas, mesas boca abajo, la tele…)."""
    f = lambda v, o: tuple(o[i] + X[i] * v[0] + Y[i] * v[1] + Z[i] * v[2] for i in range(3))
    for (mat, mode, _), b in S.buckets.items():
        if not b.npoly:
            continue
        vs = []
        for i in range(0, len(b.verts), 3):
            vs.extend(f(b.verts[i:i + 3], O))
        t = B.bucket(mat, mode, geo.cell_of(O[0], O[2]))
        if t.nrm is not None or b.nrm is not None:
            if t.nrm is None:
                t.nrm = geo.corner_normals(t.verts, t.polys, t.smooth)
            if b.nrm is None:
                t.nrm.extend(geo.corner_normals(vs, b.polys, b.smooth))
            else:
                for i in range(0, len(b.nrm), 3):
                    t.nrm.extend(f(b.nrm[i:i + 3], (0.0, 0.0, 0.0)))
        if t.isl is not None:
            t.isl.extend([0] * b.npoly)
        base = t.nverts()
        t.verts.extend(vs)
        t.polys.extend(tuple(i + base for i in p) for p in b.polys)
        t.uv.extend(b.uv)
        t.col.extend(b.col)
        t.smooth.extend(b.smooth)
        t.npoly += b.npoly
    B.tri_count += S.tri_count


def ejes(yaw, cabeceo=0.0, ladeo=0.0):
    """Ejes de una pieza girada: yaw sobre Y, cabeceo sobre su X (positivo: el frente baja) y ladeo sobre su Z."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(cabeceo), math.sin(cabeceo)
    cl, sl = math.cos(ladeo), math.sin(ladeo)

    def g(v):
        x, y, z = v
        x, y = x * cl - y * sl, x * sl + y * cl
        y, z = y * cp - z * sp, y * sp + z * cp
        return (x * cy + z * sy, y, -x * sy + z * cy)
    return g((1, 0, 0)), g((0, 1, 0)), g((0, 0, 1))


# ------------------------------------------------------------------------------------------ paredes con años
def marcar(B):
    b = B.bucket('plaster', 'lm', (0, 0))
    return (b.npoly, b.nverts(), len(b.uv), len(b.col))


def _ruido(x, y, z):
    return (math.sin(x * 1.7 + z * 2.3 + 0.6) * math.sin(y * 2.1 + x * 0.9 + 1.3) + 0.6 * math.sin(x * 4.3 - z * 3.7 + y * 3.1)) / 1.6


def tono(p, techo, sala):
    """Color del enlucido: humo y grasa hacia el techo, roce por encima del azulejo y manchas suaves."""
    x, y, z = p
    r = _ruido(x, y, z)
    if not sala:
        c = mezcla((0.80, 0.78, 0.71), (0.62, 0.57, 0.46), paso(1.6, 3.9, y) * 0.8)
        k = 1.0 + 0.07 * r
    elif techo:
        # más ahumado encima de la barra y de la plancha que en la puerta
        h = 0.35 + 0.4 * paso(3.5, -3.0, z) + 0.12 * r + 0.2 * math.exp(-((x + 21.7) ** 2 + (z + 3.0) ** 2) / 2.5)
        c, k = mezcla((0.95, 0.90, 0.79), (0.66, 0.52, 0.34), max(0.0, min(1.0, h))), 1.0
    else:
        c = mezcla((0.97, 0.90, 0.76), (0.70, 0.56, 0.37), max(0.0, min(1.0, paso(1.9, 3.95, y) * 0.8 + 0.12 * r)))
        k = (1.0 - 0.13 * (1.0 - paso(1.2, 1.75, y))) * (1.0 + 0.045 * r)
    return tuple(min(1.0, v * k) for v in c) + (1.0,)


def envejecer(B, m, paso_u=0.85):
    """Rehace en celdas los paños de enlucido puestos desde la marca `m`, con el tono en cada vértice."""
    b = B.bucket('plaster', 'lm', (0, 0))
    n0, v0, u0, c0 = m
    quads = []
    for i in range(n0, b.npoly):
        p = b.polys[i]
        quads.append(([tuple(b.verts[3 * k:3 * k + 3]) for k in p], [tuple(b.uv[u0 + 8 * (i - n0) + 2 * k:u0 + 8 * (i - n0) + 2 * k + 2]) for k in range(4)]))
    B.tri_count -= 2 * len(quads)
    b.polys, b.smooth = b.polys[:n0], b.smooth[:n0]
    b.verts, b.uv, b.col = b.verts[:3 * v0], b.uv[:u0], b.col[:c0]
    if b.isl is not None:
        b.isl = b.isl[:n0]
    if b.nrm is not None:                                                                        # tres por esquina (el color lleva cuatro)
        b.nrm = b.nrm[:c0 // 4 * 3]
    b.npoly = n0
    for (q, uv) in quads:
        techo = abs(geo.poly_normal(q)[1]) > 0.5
        sala = sum(p[0] for p in q) / 4 > -31.5
        na = max(1, round(math.dist(q[0], q[1]) / paso_u))
        nb = max(1, round(math.dist(q[1], q[2]) / paso_u))
        at = lambda T, s, t: tuple((T[0][i] * (1 - s) + T[1][i] * s) * (1 - t) + (T[3][i] * (1 - s) + T[2][i] * s) * t for i in range(len(T[0])))
        for i in range(na):
            for j in range(nb):
                st = [(i / na, j / nb), ((i + 1) / na, j / nb), ((i + 1) / na, (j + 1) / nb), (i / na, (j + 1) / nb)]
                P = [at(q, s, t) for s, t in st]
                b.add_poly(P, [at(uv, s, t) for s, t in st], (1, 1, 1, 1))
                b.col[-16:] = [v for p in P for v in tono(p, techo, sala)]
        B.tri_count += 2 * na * nb


def liston(B, p0, p1, y, alto=0.07, fondo=0.022):
    """Remate del alicatado: listón de madera con media caña, de p0 a p1 (x, z); el muro queda a la izquierda."""
    n = max(1, round(math.dist(p0, p1) / 1.6))
    B.sweep('varnish', [(p0[0] + (p1[0] - p0[0]) * i / n, y, p0[1] + (p1[1] - p0[1]) * i / n) for i in range(n + 1)],
            [(0.0, 0.0), (fondo * 0.8, 0.0), (fondo, alto * 0.65), (fondo * 0.45, alto), (0.0, alto)], NOGAL, 'vc', cap_ends=True)


# ------------------------------------------------------------------------------------------ cosas de bar
def corona(B, p, r0, r1, seg, c=(0.62, 0.66, 0.66, 0.06)):
    P = [[(p[0] - q * math.sin(2 * math.pi * i / seg), p[1], p[2] - q * math.cos(2 * math.pi * i / seg)) for q in (r1, r0)] for i in range(seg + 1)]
    malla(B, 'flat', P, lambda i, j: (0, 0), c)


def vaso(B, p, rng, alto=0.115, r=0.032, bebida=None, cuanto=0.35, seg=14):
    x, y, z = p
    B.cylinder('shopglass', (x, y, z), r * 0.82, alto, seg=seg, color=VIDRIO, mode='nb', caps=(False, False), radius_top=r)
    B.cylinder('flat', (x, y + 0.001, z), r * 0.8, 0.005, seg=seg, color=(0.30, 0.34, 0.34, 0.08), mode='nb', caps=(False, True))
    corona(B, (x, y + alto, z), r * 0.955, r * 1.005, seg, (0.36, 0.40, 0.40, 0.05))                # el filo es lo que hace leer el vidrio
    if bebida:
        h, r1 = alto * cuanto, r * (0.78 + 0.17 * cuanto)
        claro = tuple(min(0.9, v * 1.35) for v in bebida)
        torno_c(B, 'flat', (x, y + 0.006, z), [(r * 0.70, 0.0, (*claro, 0.08)), (r * 0.78, 0.006, (*claro, 0.08)), (r1, h, (*(v * 0.8 for v in bebida), 0.08))], seg, 0.0, 'nb')


CANA, VINO, REFRESCO, AGUA = (0.62, 0.34, 0.05), (0.13, 0.008, 0.02), (0.55, 0.2, 0.03), (0.3, 0.34, 0.34)


def cana(B, p, rng, cuanto=None):
    """Caña a medio beber: cerveza más clara abajo, espuma de borde irregular y el cerco que deja en el vaso."""
    q = rng.uniform(0.15, 0.6) if cuanto is None else cuanto
    vaso(B, p, rng, 0.13, 0.034, CANA, q)
    x, y, z = p
    r, h, n = 0.034 * (0.795 + 0.17 * q), 0.006 + 0.13 * q, 14
    f = [0.004 + 0.007 * abs(math.sin(i * 1.7 + x * 90)) for i in range(n)]
    at = lambda i, k, v: (x - r * k * math.sin(2 * math.pi * i / n), y + h + v, z - r * k * math.cos(2 * math.pi * i / n))
    c = (0.80, 0.76, 0.64, 0.8)
    malla(B, 'flat', [[at(i, 1.0, -0.001), at(i, 1.004, f[i % n])] for i in range(n + 1)], lambda i, j: (0, 0), c, 'nb')
    malla(B, 'flat', [[at(i, 1.004, f[i % n]), at(i, 0.35, 0.0045)] for i in range(n + 1)], lambda i, j: (0, 0), c, 'nb')
    B.poly('flat', [at(i, 0.352, 0.0045) for i in range(n)], c, 'nb')


def plato(B, p, r, rng, comida=None):
    x, y, z = p
    a0, n = rng.uniform(0, 1), 18
    at = lambda q, h, i: (x - q * math.sin(a0 + 2 * math.pi * i / n), y + h, z - q * math.cos(a0 + 2 * math.pi * i / n))
    for (q0, h0, q1, h1) in ((r * 0.55, 0.0, r, 0.016), (r, 0.0175, r * 0.68, 0.0075)):
        malla(B, 'flat', [[at(q0, h0, i), at(q1, h1, i)] for i in range(n + 1)], lambda i, j: (0, 0), LOZA)
    B.poly('flat', [at(r * 0.68, 0.0073, i) for i in range(n)], tuple(v * 0.93 for v in LOZA[:3]) + (LOZA[3],), 'vc')
    if comida == 'aceitunas':
        for _ in range(7):
            a, d = rng.uniform(0, 6.28), rng.uniform(0, r * 0.45)
            bola(B, (x + d * math.cos(a), y + 0.007, z + d * math.sin(a)), 0.0095, rng.choice([(0.16, 0.2, 0.04, 0.2), (0.12, 0.15, 0.03, 0.2), (0.03, 0.02, 0.025, 0.2)]))
    elif comida == 'tortilla':
        cuna(B, (x, y + 0.008, z), r * 0.75, 0.032, rng.uniform(0, 6.28), 0.85, (0.60, 0.42, 0.13, 0.5), (0.36, 0.2, 0.05, 0.5))
    elif comida == 'bravas':
        for _ in range(8):
            a, d = rng.uniform(0, 6.28), rng.uniform(0, r * 0.45)
            fr = C.marco((x + d * math.cos(a), y + 0.007, z + d * math.sin(a)), rng.uniform(0, 3))
            caja(B, fr, -0.012, 0.012, 0, 0.018, -0.011, 0.011, rng.choice([(0.6, 0.36, 0.1, 0.5), (0.55, 0.12, 0.03, 0.3)]))
    elif comida == 'migas':
        for _ in range(4):
            a, d = rng.uniform(0, 6.28), rng.uniform(0, r * 0.5)
            fr = C.marco((x + d * math.cos(a), y + 0.007, z + d * math.sin(a)), rng.uniform(0, 3))
            caja(B, fr, -0.012, 0.01, 0, 0.006, -0.007, 0.008, (0.52, 0.32, 0.13, 0.9))


def bola(B, p, r, c, seg=5, colgada=False):
    torno(B, 'flat', p, [(0.0, r * 0.05), (r * 0.62, r * 0.25), (r, r * 0.95), (r * 0.62, r * 1.7)] if colgada else [(r * 0.62, r * 0.2), (r, r * 0.95), (r * 0.62, r * 1.7), (0.0, r * 1.95)] if seg > 5 else [(r * 0.55, 0.0), (r, r * 0.8), (r * 0.6, r * 1.7)], seg, c)


def cuna(B, p, r, h, a0, ang, c, borde, n=4):
    """Porción de tortilla o de queso: n gajos de `ang` radianes."""
    x, y, z = p
    q = [(x, z)] + [(x + r * math.cos(a0 + ang * i / n), z + r * math.sin(a0 + ang * i / n)) for i in range(n + 1)]
    m = (sum(a for a, _ in q) / len(q), y + h / 2, sum(b for _, b in q) / len(q))
    for i in range(len(q)):
        (xa, za), (xb, zb) = q[i], q[(i + 1) % len(q)]
        fuera(B, 'flat', [(xa, y, za), (xb, y, zb), (xb, y + h, zb), (xa, y + h, za)], c, m)
    fuera(B, 'flat', [(a, y + h, b) for a, b in q], borde, m)


def servilletero(B, p, yaw, rng):
    fr = C.marco(p, yaw)
    caja(B, fr, -0.055, 0.055, 0.0, 0.092, -0.038, 0.038, ACERO, 'steel', 'frltk')
    for s in (1, -1):
        g = C.marco(fr.p(0, 0, 0), yaw + (0 if s > 0 else math.pi))
        caja(B, g, -0.036, 0.036, 0.018, 0.076, 0.038, 0.0395, (0.03, 0.03, 0.03, 0.6), caras='f')
        caja(B, g, -0.03, 0.03, 0.022, 0.07, 0.0395, 0.046 + rng.uniform(0, 0.014), PAPEL, caras='frlt')


def palillero(B, p, rng):
    torno(B, 'flat', p, [(0.016, 0.0), (0.021, 0.015), (0.021, 0.04), (0.017, 0.052)], 8, (0.55, 0.4, 0.2, 0.4))
    x, y, z = p
    for k in range(5):
        a = k * 1.26
        B.tube('flat', [(x + 0.007 * math.cos(a), y + 0.045, z + 0.007 * math.sin(a)), (x + 0.013 * math.cos(a), y + 0.073, z + 0.013 * math.sin(a))],
               0.0012, seg=3, color=(0.62, 0.47, 0.27, 0.8), mode='vc')


def arrugado(B, p, t, rng, c=PAPEL):
    """Servilleta de papel: hecha una bola (seis de cada diez) o pisada, con un pliegue y una esquina levantada."""
    x, y, z = p
    a0, s = rng.uniform(0, 6.28), rng.uniform(0.62, 0.86) / 0.82
    c = (c[0] * s, c[1] * s * 0.985, c[2] * s * 0.95, c[3])
    if rng.random() < 0.6:
        r, f = min(0.023, t * 0.5) * rng.uniform(0.85, 1.2), (1 + 5 ** 0.5) / 2
        V = [(0, a, b * f) for a in (-1, 1) for b in (-1, 1)] + [(a, b * f, 0) for a in (-1, 1) for b in (-1, 1)] + [(b * f, 0, a) for a in (-1, 1) for b in (-1, 1)]
        K = [rng.uniform(0.62, 1.2) * r / 1.9 for _ in V]
        ca, sa = math.cos(a0), math.sin(a0)
        Q = [(x + (v[0] * ca + v[2] * sa) * k, max(y + 0.002, y + r * 0.72 + v[1] * k * 0.85), z + (v[2] * ca - v[0] * sa) * k) for v, k in zip(V, K)]
        cc = (x, y + r * 0.7, z)
        for i in range(12):                                                                     # las 20 caras: ternas de vértices a distancia 2
            for j in range(i + 1, 12):
                for m in range(j + 1, 12):
                    if all(abs(math.dist(V[p_], V[q_]) - 2) < 1e-6 for p_, q_ in ((i, j), (j, m), (i, m))):
                        g = rng.uniform(0.84, 1.05)
                        fuera(B, 'flat', [Q[i], Q[j], Q[m]], (c[0] * g, c[1] * g, c[2] * g, c[3]), cc)
        return
    u0, v0 = rng.uniform(-0.6, 0.6), rng.uniform(-0.5, 0.5)
    P = []
    for i in range(4):
        P.append([])
        for j in range(4):
            u, v = (i / 1.5 - 1) * t * rng.uniform(0.9, 1.08), (1 - j / 1.5) * t * rng.uniform(0.9, 1.08)
            h = 0.0015 + 0.006 * max(0.0, 1 - abs(u / t - u0 - 0.5 * v / t) * 3) + (0.013 if (i, j) == (3, 0) else 0.0) + rng.uniform(0, 0.0015)
            P[-1].append((x + u * math.cos(a0) + v * math.sin(a0), y + h, z - u * math.sin(a0) + v * math.cos(a0)))
    malla(B, 'flat', P, lambda i, j: (i * 0.05, j * 0.05), c, smooth=False)


def tabla_curva(B, F, y, h, z, ancho, comba, c, g=0.018, n=4):
    """Tabla de respaldo de una pieza: curvada en planta, con el canto de delante redondeado y la veta seguida."""
    b = 0.005
    sec = [(-h / 2, g / 2 - b), (b - h / 2, g / 2), (h / 2 - b, g / 2), (h / 2, g / 2 - b), (h / 2, -g / 2), (-h / 2, -g / 2)]
    at = lambda i, q: F.p(-ancho / 2 + ancho * i / n, y + q[0], z + comba * (1 - (2 * i / n - 1) ** 2) + q[1])
    for k in range(6):
        q0, q1 = sec[k], sec[(k + 1) % 6]
        malla(B, 'varnish', [[at(i, q0), at(i, q1)] for i in range(n + 1)], lambda i, j: (0.07 * k + 0.02 * j, ancho * i / n), c, smooth=k == 1)
    for i in (0, n):
        pts = [at(i, q) for q in sec]
        fuera(B, 'varnish', pts, c, F.p(0, y, z))


def periodico(B, p, yaw, rng, doblado=True):
    fr = tumbado(p, yaw)
    if doblado:
        caja(B, fr, -0.145, 0.145, -0.1, 0.1, 0.0, 0.011, (0.62, 0.6, 0.55, 0.95), caras='rltb')
        C.lamina(B, 'periodico', fr, 0, 0, 0.0115, 0.29, 0.2, rug=0.95, parte=(0, 0.5, 1, 1))
    else:
        for s in (-1, 1):
            P = [[fr.p(s * 0.29 * i / 3 if s > 0 else -0.29 + 0.29 * i / 3, -0.2 + 0.2 * j, 0.004 + rng.uniform(0, 0.012)) for j in range(3)] for i in range(4)]
            u0, v0, u1, v1 = C.AI.uv('periodico')
            malla(B, 'estancias', P, lambda i, j: (u0 + (u1 - u0) * i / 3, v0 + (v1 - v0) * j / 2), (0.95, 0.94, 0.9, 0.95))


def botellin(B, p, c, chapa=None, seg=7):
    """Botellín de cerveza o de refresco (etiqueta pegada)."""
    torno(B, 'flat', p, [(0.029, 0.0), (0.03, 0.01), (0.03, 0.115), (0.014, 0.165), (0.0125, 0.205)][0 if seg > 6 else 1:], seg, (*c, 0.1))
    x, y, z = p
    B.cylinder('flat', (x, y + 0.04, z), 0.0308, 0.05, seg=seg, color=(0.7, 0.62, 0.42, 0.7), mode='vc', caps=(False, False))
    if chapa:
        B.cylinder('flat', (x, y + 0.2, z), 0.0145, 0.008, seg=min(seg, 5), color=chapa, mode='vc', caps=(False, True))


def cuadro(B, fr, nombre, u, v, rng, marco='madera', **kw):
    a = rng.gauss(0.0, 0.011)
    c = {'madera': (0.16, 0.09, 0.045, 1), 'claro': (0.34, 0.2, 0.1, 1), 'negro': (0.05, 0.045, 0.04, 1)}.get(marco, None)
    g = girado(fr, u, v, a)
    if marco == 'dorado':
        C.cuadro(B, nombre, g, 0, 0, color=(0.75, 0.52, 0.2, 0.35), mat='steel', **kw)
    else:
        C.cuadro(B, nombre, g, 0, 0, color=c, **kw)


def cartel(B, fr, nombre, u, v, rng, **kw):
    """Cartel de papel pegado con celo: un pelo despegado de una esquina."""
    W, H = C.AI.medida(nombre)
    g = girado(fr, u, v, rng.gauss(0.0, 0.014))
    e = [rng.uniform(0.002, 0.004) for _ in range(4)]
    e[rng.randrange(4)] = rng.uniform(0.02, 0.045)
    P = [[None] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            s, t = i / 3, j / 3
            k = [(1 - s) ** 3 * (1 - t) ** 3, s ** 3 * (1 - t) ** 3, s ** 3 * t ** 3, (1 - s) ** 3 * t ** 3]
            P[i][j] = g.p((s - 0.5) * W, (t - 0.5) * H, 0.003 + sum(k[q] * e[q] for q in range(4)))
    u0, v0, u1, v1 = C.AI.uv(nombre)
    malla(B, 'estancias', P, lambda i, j: (u0 + (u1 - u0) * i / 3, v0 + (v1 - v0) * j / 3), (0.96, 0.94, 0.9, 0.55))
    for (s, t) in ((-0.5, 0.5), (0.5, 0.5), (0.5, -0.5), (-0.5, -0.5)):       # celo
        h = girado(g, s * (W - 0.02), t * (H - 0.02), 0.78 * (1 if s * t > 0 else -1))
        if e[{(-0.5, -0.5): 0, (0.5, -0.5): 1, (0.5, 0.5): 2, (-0.5, 0.5): 3}[(s, t)]] < 0.01:
            caja(B, h, -0.012, 0.012, -0.035, 0.035, 0.004, 0.0065, (0.62, 0.55, 0.36, 0.25), caras='f')


def placa(B, fr, nombre, u, v, w=0.004, **kw):
    W, H = kw.pop('ancho', None) or C.AI.medida(nombre)[0], kw.pop('alto', None) or C.AI.medida(nombre)[1]
    caja(B, fr, u - W / 2, u + W / 2, v - H / 2, v + H / 2, 0.0, w, (0.6, 0.6, 0.57, 0.4), caras='rltb')
    C.lamina(B, nombre, fr, u, v, w + 0.0005, W, H, **kw)


def mecanismo(B, fr, nombre, u, v):
    """Interruptor o enchufe, con su marco que sobresale."""
    caja(B, fr, u - 0.041, u + 0.041, v - 0.041, v + 0.041, 0.0, 0.009, (0.74, 0.72, 0.64, 0.4), caras='rltb')
    C.lamina(B, nombre, fr, u, v, 0.0095, 0.082, 0.082, rug=0.35)


def disco_plato(B, fr, nombre, u, v, r, n=14):
    """Plato de cerámica colgado o apoyado: ala que sale y fondo hundido."""
    a0, b0, a1, b1 = C.AI.uv(nombre)
    ua, va = (a0 + a1) / 2, (b0 + b1) / 2
    R = [(1.0, 0.026), (0.68, 0.01), (0.0, 0.008)]
    P = [[fr.p(u + r * k * math.cos(2 * math.pi * i / n), v + r * k * math.sin(2 * math.pi * i / n), w) for (k, w) in R] for i in range(n + 1)]
    uv = lambda i, j: (ua + (a1 - ua) * 0.98 * R[j][0] * math.cos(2 * math.pi * i / n), va + (b1 - va) * 0.98 * R[j][0] * math.sin(2 * math.pi * i / n))
    malla(B, 'estancias', P, uv, (1, 1, 1, 0.14))


def trofeo(B, p, h, c=(0.83, 0.6, 0.22, 0.2)):
    x, y, z = p
    k = h / 0.36
    caja(B, C.marco(p), -0.05 * k, 0.05 * k, 0, 0.07 * k, -0.05 * k, 0.05 * k, (0.05, 0.05, 0.055, 0.15))
    torno(B, 'steel', (x, y + 0.07 * k, z), [(0.035 * k, 0), (0.012 * k, 0.03 * k), (0.012 * k, 0.09 * k), (0.045 * k, 0.13 * k), (0.062 * k, 0.21 * k), (0.066 * k, 0.29 * k),
                                              (0.058 * k, 0.288 * k), (0.03 * k, 0.16 * k)], 12, c)
    for s in (-1, 1):
        B.tube('steel', [(x + s * r_ * k, y + v_ * k, z) for r_, v_ in ((0.055, 0.23), (0.095, 0.27), (0.1, 0.33), (0.062, 0.345))], 0.005 * k, seg=5, color=c, mode='vc')


def jarra(B, p, h, c, yaw=0.0, rug=0.35):
    """Jarra de barro o de loza con su asa."""
    k = h / 0.24
    torno(B, 'flat', p, [(0.05 * k, 0), (0.075 * k, 0.05 * k), (0.078 * k, 0.1 * k), (0.045 * k, 0.17 * k), (0.042 * k, 0.21 * k), (0.052 * k, 0.24 * k), (0.045 * k, 0.236 * k),
                          (0.035 * k, 0.17 * k)], 10, (*c, rug))
    fr = C.marco(p, yaw)
    tubo(B, fr, [(0.045 * k, 0.2 * k, 0), (0.1 * k, 0.21 * k, 0), (0.115 * k, 0.15 * k, 0), (0.075 * k, 0.09 * k, 0)], 0.009 * k, (*c, rug), seg=5)


def sifon(B, p, c):
    torno(B, 'flat', p, [(0.045, 0), (0.048, 0.02), (0.048, 0.19), (0.02, 0.245), (0.018, 0.26)], 10, (*c, 0.08))
    torno(B, 'steel', (p[0], p[1] + 0.26, p[2]), [(0.022, 0), (0.022, 0.05), (0.012, 0.06)], 8, CROMO)
    B.tube('steel', [(p[0], p[1] + 0.3, p[2]), (p[0], p[1] + 0.3, p[2] - 0.05), (p[0], p[1] + 0.26, p[2] - 0.065)], 0.007, seg=5, color=CROMO, mode='vc')


def tonel(B, p, yaw, r, h, mat='varnish'):
    """Tonel de pie: duelas abombadas y cuatro aros."""
    torno(B, mat, p, [(r * 0.84, 0), (r * 0.93, h * 0.2), (r, h * 0.42), (r, h * 0.58), (r * 0.93, h * 0.8), (r * 0.84, h), (r * 0.79, h), (r * 0.79, h - 0.03)], 18, NOGAL, yaw)
    for (v, k) in ((0.02, 0.855), (0.24, 0.955), (0.70, 0.968), (0.94, 0.87)):
        torno(B, 'enamel', (p[0], p[1] + h * v, p[2]), [(r * k + 0.004, 0), (r * (k + (0.012 if v < 0.5 else -0.012)) + 0.004, 0.035)], 18, (0.075, 0.062, 0.055, 0.45), yaw)


def ventilador(B, x, z, a0, y=3.2):
    """Ventilador de techo: florón, barra, motor de latón y cuatro aspas de madera con su chapa."""
    torno(B, 'steel', (x, HC - 0.07, z), [(0.03, 0), (0.065, 0.03), (0.07, 0.07)], 12, LATON)
    B.tube('steel', [(x, HC - 0.05, z), (x, y + 0.13, z)], 0.012, seg=6, color=LATON, mode='vc')
    torno(B, 'steel', (x, y - 0.07, z), [(0.0, 0), (0.05, 0.004), (0.085, 0.03), (0.12, 0.05), (0.125, 0.11), (0.1, 0.15), (0.045, 0.19), (0.02, 0.21)], 16, LATON)
    for k in range(4):
        a = a0 + k * math.pi / 2
        U = (math.cos(a), 0.0, math.sin(a))
        W = (-math.sin(a) * 0.97, 0.22, math.cos(a) * 0.97)
        fr = Frame((x, y, z), U, geo.v_cross(W, U), W)
        caja(B, fr, 0.1, 0.24, -0.004, 0.004, -0.022, 0.022, LATON, 'steel', 'tbfk')
        P = lambda u, w: [(u, -0.004, w), (u, 0.005, w)]
        cont = [(0.19, 0.045), (0.3, 0.062), (0.68, 0.072), (0.735, 0.05), (0.74, -0.03), (0.70, -0.07), (0.3, -0.055), (0.19, -0.045)]
        B.quad_uv('varnish', [fr.p(u, 0.007, w) for u, w in cont], [(w, u) for u, w in cont], WENGUE, 'vc')
        B.quad_uv('varnish', [fr.p(u, -0.006, w) for u, w in reversed(cont)], [(w, u) for u, w in reversed(cont)], WENGUE, 'vc')
        for i in range(1, 6):
            (ua, wa), (ub, wb) = cont[i], cont[i + 1]
            B.poly('varnish', [fr.p(ua, -0.006, wa), fr.p(ub, -0.006, wb), fr.p(ub, 0.007, wb), fr.p(ua, 0.007, wa)], WENGUE, 'vc')
    B.tube('flat', [(x + 0.03, y - 0.06, z), (x + 0.03, y - 0.42, z)], 0.0018, seg=3, color=(0.6, 0.55, 0.4, 0.6), mode='vc')


def prenda(B, fr, u, v, c, rng, largo=0.78, ancho=0.23, mangas=True, fondo=0.075):
    """Chaqueta o bata (con mangas) o mandil de peto (sin ellas) colgados de un gancho en (u, v): tela con pliegues que bajan del gancho."""
    f0, f1, f2 = (rng.uniform(0, 6.28) for _ in range(3))
    osc = lambda k, r=0.95: (c[0] * k, c[1] * k, c[2] * k, r)
    N = 18 if ancho > 0.12 else 10
    pano = not mangas and ancho < 0.12
    filas = [0.0, 0.03, 0.07, 0.12, 0.19, 0.30, 0.45, 0.62, 0.80, 0.93, 1.0] if mangas or pano else [0.17, 0.19, 0.26, 0.36, 0.44, 0.52, 0.66, 0.82, 0.94, 1.0]
    P, T, bajo = [], [], None
    for t in reversed(filas):                                             # de abajo arriba
        d = t * largo
        a = ancho * (0.14 + 0.86 * (1 - math.exp(-d / 0.075)) ** 1.3 + 0.05 * t) if mangas or pano else ancho * (0.62 if t < 0.4 else 0.62 + 0.43 * paso(0.38, 0.56, t))
        fp, fc = [], []
        for i in range(N + 1):
            q = 2 * i / N - 1
            pl = 0.6 * math.sin(q * 6.5 + f0 + 0.7 * t) + 0.4 * math.sin(q * 13.0 + f1 - 0.9 * t)        # -1 valle … 1 lomo
            k = min(1.0, t / 0.35) if mangas or pano else 0.25 + 0.75 * paso(0.3, 0.7, t)
            w = fondo * (0.55 + 0.75 * t) * (1 - abs(q) ** 3.5) + fondo * 0.42 * k * pl * (1 - 0.7 * abs(q) ** 6)
            dv = (0.012 * math.sin(q * 5 + f2) + 0.012 * pl) if t > 0.9 else (-0.02 * q * q if t < 0.2 and not mangas and not pano else 0.0)
            fp.append((u + a * q * (1 + 0.03 * math.sin(d * 9 + f2 + q)), v - d + dv, max(0.005, w + 0.012)))
            fc.append(osc((0.62 + 0.38 * (0.5 + 0.5 * pl)) * (0.72 + 0.28 * min(1.0, d / 0.12 if mangas or pano else 1.0)) * (1 - 0.35 * abs(q) ** 5)))
        if bajo is None:                                                  # vuelta del bajo hacia la pared
            bajo = 1
            P.append([fr.p(x, y, 0.004) for x, y, _ in fp])
            T.append([osc(0.25)] * (N + 1))
        P.append([fr.p(*x) for x in fp])
        T.append(fc)
    uv = C.uv_lona(2.2 * ancho, largo)
    C.rejilla(B, 'fabric', P, T, lambda j, i: uv(i / N, j / (len(P) - 1)))
    wf = fondo * 1.02 + 0.014
    if mangas:
        for s in (-1, 1):                                                 # mangas caídas, con arrugas en el codo
            d = rng.uniform(-0.01, 0.03)
            cam = [(ancho * 0.60, -0.085, 0.045, 0.030), (ancho * 0.84, -0.13, 0.055, 0.047), (ancho * 0.98, -0.22, 0.060, 0.051), (ancho * 1.02 + d, -0.34, 0.058, 0.048),
                   (ancho * 1.02 + d, -0.42, 0.066, 0.050), (ancho * 0.99 + d, -0.52, 0.072, 0.045), (ancho * 0.97 + d, -0.62, 0.078, 0.048)]
            M, K = [], []
            for j, (x, y, w, r) in enumerate(reversed(cam)):
                fila, col = [], []
                for i in range(10):
                    g = 2 * math.pi * i / 9
                    e = 1 + 0.10 * math.sin(3 * g + f1 + j * 1.3) * (i not in (0, 9))
                    fila.append(fr.p(u + s * x + math.sin(g) * r * e, v + y + 0.008 * math.sin(2 * g + j), max(0.004, w + math.cos(g) * r * 0.8 * e)))
                    col.append(osc((0.74 + 0.18 * math.cos(g)) * (0.8 + 0.2 * math.sin(3 * g + f1 + j * 1.3)) * (0.75 if j == 0 else 1.0)))
                M.append(fila)
                K.append(col)
            C.rejilla(B, 'fabric', M, K, lambda j, i: uv(i / 9 * 0.6, j / 6 * 0.8))
        for s in (-1, 1):                                                 # solapas, cuello y botonadura
            q = [(u + s * 0.012, v - 0.03, wf * 0.62), (u + s * 0.075, v - 0.055, wf * 0.60), (u + s * 0.070, v - 0.15, wf * 0.82), (u + s * 0.006, v - 0.25, wf * 0.98)]
            q = [fr.p(*k) for k in (q if s < 0 else q[::-1])]
            C.rejilla(B, 'fabric', [[q[0], q[1]], [q[3], q[2]]], [[osc(1.12), osc(0.95)], [osc(1.12), osc(0.95)]], lambda j, i: uv(i * 0.2, j * 0.3), False)
        for i in range(3):
            y = 0.30 + i * 0.12
            B.cylinder('flat', fr.p(u + 0.012, v - y, wf + fondo * (0.45 * y / largo + 0.30)), 0.008, 0.004, seg=6, color=osc(0.3, 0.4), mode='vc', caps=(False, True), axis=fr.W)
    elif not pano:                                                        # tirante del cuello y cintas del mandil
        for s in (-1, 1):
            B.tube('flat', [fr.p(u, v, 0.045), fr.p(u + s * ancho * 0.45, v - 0.09, 0.034), fr.p(u + s * ancho * 0.56, v - largo * 0.18, 0.026)], 0.0055, seg=4, color=osc(0.8), mode='vc')
            B.tube('flat', [fr.p(u + s * ancho * 1.0, v - largo * 0.53, 0.02), fr.p(u + s * ancho * 1.13, v - largo * 0.62, 0.022), fr.p(u + s * ancho * 1.08, v - largo * 0.86, 0.016)], 0.005, seg=4, color=osc(0.75), mode='vc')


def gancho(B, fr, u, v):
    tubo(B, fr, [(u, v - 0.02, 0.0), (u, v - 0.03, 0.045), (u, v + 0.01, 0.06)], 0.005, LATON, 'steel', 5)


# ------------------------------------------------------------------------------------------ sala: barra
CX0, CX1, CZ0, CZ1 = -30.0, -20.8, -1.85, -1.2              # cuerpo de la barra
YB = 1.12                                                   # canto alto de la barra


def barra(B, rng):
    c = (0.1, 0.22, 0.5, 0.5)
    ST.wbox(B, 'glazed', CX0, 0.0, CZ1 - 0.02, CX1, 1.05, CZ1, c, 'lm', faces='f')                 # azulejo de dibujo azul
    for (x, f) in ((CX0, 'l'), (CX1, 'r')):
        ST.wbox(B, 'glazed', x, 0.0, CZ0, x, 1.05, CZ1, c, 'lm', faces=f)
    ST.wbox(B, 'wood', CX0, 0.0, CZ1, CX1, 0.12, CZ1 + 0.05, PAL.rgba((0.75, 0.5, 0.35)), 'vc', faces='ftrl')
    for (x, s) in ((CX0, -1), (CX1, 1)):                                                         # cantoneras
        caja(B, C.marco((x, 0, CZ1)), -0.02 if s < 0 else -0.045, 0.045 if s < 0 else 0.02, 0.0, 1.06, -0.05, 0.02, NOGAL, 'varnish', 'frl')
    # tablero de nogal con el canto redondo y, por el lado de dentro, la banda de acero de trabajo
    za, zm, zb = CZ0 - 0.1, CZ0 + 0.12, CZ1 + 0.13
    xa, xb = CX0 - 0.07, CX1 + 0.07
    tablero(B, 'varnish', xa, xb, zm, zb, YB, 20, 3, NOGAL)
    tablero(B, 'steel', xa, xb, za, zm, YB, 20, 1, (0.5, 0.45, 0.38, 0.36))
    B.cylinder('varnish', (xa, YB - 0.035, zb), 0.035, xb - xa, seg=12, color=NOGAL, mode='vc', caps=(True, True), axis=(1, 0, 0))
    ST.wbox(B, 'varnish', xa, YB - 0.07, za, xb, YB - 0.0005, zb, NOGAL, 'vc', faces='rlb')
    ST.wbox(B, 'steel', xa, YB - 0.07, za, xb, YB, za, ACERO, 'vc', faces='k')
    # barra de latón para los pies
    f0 = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    tubo(B, f0, [(CX0, 0.22, CZ1 + 0.18), (CX1, 0.22, CZ1 + 0.18)], 0.025, LATON, 'steel', 10)
    for x in (CX0 + 0.3, CX0 + 3.2, CX1 - 3.2, CX1 - 0.3):
        tubo(B, f0, [(x, 0.14, CZ1 + 0.03), (x, 0.22, CZ1 + 0.18)], 0.012, LATON, 'steel', 6)
    ST.cbox(B, CX0, 0.0, CZ0, CX1, YB, CZ1 + 0.13, 'wood', shoot=True)
    # por dentro: baldas con la vajilla, puertas y el cubo de la basura
    d = C.marco((0, 0, CZ0), math.pi)                                                            # u = −x
    caja(B, d, -CX1, -CX0, 0.0, 0.08, -0.45, 0.0, WENGUE, 'varnish', 'ft')
    ST.wbox(B, 'varnish', CX0, 0.08, CZ0 + 0.45, CX1, 1.05, CZ0 + 0.45, WENGUE, 'vc', faces='k')
    tramos = [(-CX1 + 9.2 * k / 8, -CX1 + 9.2 * (k + 1) / 8) for k in range(8)]
    abiertos = {1, 4, 6}
    for k, (a, b) in enumerate(tramos):
        caja(B, d, a + 0.004, a + 0.03, 0.08, 1.05, -0.45, 0.0, WENGUE, 'varnish', 'frl' if k else 'fr')
        if k in abiertos:
            caja(B, d, a + 0.03, b, 0.55, 0.575, -0.45, -0.02, WENGUE, 'varnish', 'ftb')
        else:
            caja(B, d, a + 0.036, b - 0.006, 0.1, 1.03, -0.02, 0.0, NOGAL, 'varnish', 'f')
            caja(B, d, a + 0.09, b - 0.06, 0.18, 0.95, 0.0, 0.007, WENGUE, 'varnish', 'frltb')
            tubo(B, d, [(b - 0.05, 0.78, 0.0), (b - 0.05, 0.77, 0.03), (b - 0.05, 0.65, 0.03), (b - 0.05, 0.64, 0.0)], 0.005, CROMO, 'steel', 5)
    for (k, y) in ((1, 0.575), (4, 0.575), (6, 0.08)):                                           # pilas de platos
        for i in range(3):
            u = tramos[k][0] + 0.2 + i * 0.3
            n = rng.randint(4, 9)
            prof = [(0.070, 0.0)]
            for q in range(n):
                prof += [(0.118, 0.011 * q + 0.012), (0.112, 0.011 * q + 0.0145)]
            torno(B, 'flat', d.p(u, y, -0.2 + rng.uniform(-0.03, 0.03)), prof + [(0.070, 0.011 * n)], 20, LOZA)
    for i in range(12):                                                                          # vasos boca abajo
        B.cylinder('shopglass', d.p(tramos[6][0] + 0.14 + (i % 6) * 0.17, 0.575, -0.1 - (i // 6) * 0.13), 0.034, 0.12, seg=8, color=VIDRIO, mode='nb', radius_top=0.028)
    torno(B, 'flat', d.p(tramos[1][0] + 0.4, 0.08, -0.22), [(0.14, 0), (0.17, 0.4), (0.178, 0.41), (0.165, 0.41), (0.14, 0.05)], 14, (0.06, 0.12, 0.25, 0.4))
    # paño colgado del tirador
    prenda(B, d, tramos[3][1] - 0.05, 0.80, (0.62, 0.6, 0.52, 0.95), rng, 0.42, 0.09, False, 0.03)


def trasbarra(B, rng):
    """Contramostrador: botelleros de acero, encimera, estantes con espejo, cafetera, plancha y campana."""
    z = Z0 + 0.45
    fr = C.marco((0, 0, z), 0.0)                                                                 # u = x
    caja(B, fr, CX0, CX1, 0.0, 0.1, -0.05, -0.04, (0.02, 0.02, 0.02, 0.5), caras='f')
    tablero(B, 'steel', CX0, CX1, Z0, z + 0.03, 0.95, 16, 1, (0.52, 0.52, 0.53, 0.33))
    caja(B, fr, CX0, CX1, 0.9, 0.9495, 0.0, 0.03, ACERO, 'steel', 'fb')
    caja(B, fr, CX0, CX0 + 0.001, 0.0, 0.9, -0.45, 0.0, ACERO, 'steel', 'l')
    caja(B, fr, CX1 - 0.001, CX1, 0.0, 0.9, -0.45, 0.0, ACERO, 'steel', 'r')
    n = 14
    a = (CX1 - CX0) / n
    luz = {4, 5, 6}                                                                              # botelleros con puerta de cristal
    for k in range(n):
        u0, u1 = CX0 + k * a + 0.006, CX0 + (k + 1) * a - 0.006
        if k not in luz:                                                                         # junta negra tras las puertas ciegas
            caja(B, fr, u0 - 0.006, u1 + 0.006, 0.1, 0.9, -0.055, -0.05, (0.03, 0.03, 0.03, 0.5), caras='f')
        if k in (3, 10):                                                                         # rejilla del motor
            caja(B, fr, u0, u1, 0.1, 0.895, -0.05, 0.0, (0.4, 0.4, 0.41, 0.35), 'steel', 'frl')
            for i in range(9):
                caja(B, fr, u0 + 0.06, u1 - 0.06, 0.2 + i * 0.05, 0.222 + i * 0.05, 0.0, 0.001, (0.02, 0.02, 0.02, 0.6), caras='f')
            continue
        if k not in luz:
            caja(B, fr, u0, u1, 0.1, 0.895, -0.05, 0.0, (0.6, 0.6, 0.61, 0.27), 'steel', 'frlt')
            caja(B, fr, u0 + 0.05, u1 - 0.05, 0.835, 0.86, 0.0, 0.022, (0.05, 0.05, 0.055, 0.4), caras='ftb')
        else:
            for (p0, p1, q0, q1) in ((u0, u1, 0.83, 0.895), (u0, u1, 0.1, 0.16), (u0, u0 + 0.045, 0.16, 0.83), (u1 - 0.045, u1, 0.16, 0.83)):
                caja(B, fr, p0, p1, q0, q1, -0.03, 0.0, (0.03, 0.03, 0.032, 0.35), caras='frltb')
            B.quad_uv('shopglass', [fr.p(u0 + 0.045, 0.16, -0.012), fr.p(u1 - 0.045, 0.16, -0.012), fr.p(u1 - 0.045, 0.83, -0.012), fr.p(u0 + 0.045, 0.83, -0.012)],
                      [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 1, 1, 0.3), 'nb')
            caja(B, fr, u0, u1, 0.11, 0.9, -0.36, -0.355, (0.6, 0.62, 0.62, 0.5), caras='f')
            caja(B, fr, u0 + 0.05, u1 - 0.05, 0.815, 0.825, -0.06, -0.045, (0.8, 0.92, 1.0, 0.16), 'emit', 'fb', 'nb')
            for y in (0.16, 0.49):
                caja(B, fr, u0, u1, y - 0.006, y, -0.35, -0.04, (0.5, 0.5, 0.52, 0.3), 'steel', 'ft')
                for i in range(6):
                    if rng.random() < 0.72:
                        botellin(B, fr.p(u0 + 0.075 + i * 0.1, y, -0.12), rng.choice([(0.18, 0.08, 0.02), (0.03, 0.12, 0.03), (0.18, 0.08, 0.02)]),
                                 (0.7, 0.1, 0.08, 0.3) if k == 5 else (0.75, 0.62, 0.25, 0.3), 6)
    ST.cbox(B, CX0, 0.0, Z0, CX1, 0.95, z, 'metal', shoot=True)
    # espejo con marco de madera, pilastras y cornisa
    e0, e1 = -29.9, -22.75
    w = C.marco((0, 0, Z0), 0.0)
    P = [[(e0 + (e1 - e0) * i / 12, 1.24 + 1.5 * j / 3, Z0 + 0.03) for j in range(4)] for i in range(13)]
    malla(B, 'steel', P, lambda i, j: P[i][j][:2], (0.42, 0.36, 0.28, 0.07), smooth=False)      # uv en metros: sin ellas el espejo refleja el cielo
    for x in (e0, -28.1, -25.95, -24.6, e1):
        caja(B, w, x - 0.045, x + 0.045, 1.24, 2.74, 0.0, 0.07, NOGAL, 'varnish', 'frl')
    cajal(B, w, e0 - 0.045, e1 + 0.045, 1.2, 1.245, 0.0, 0.06, NOGAL, 'varnish', 'ftrl')
    cor = [(0.0, 0.0), (0.1, 0.0), (0.1, 0.06), (0.2, 0.13), (0.3, 0.14), (0.3, 0.18), (0.0, 0.18)]
    B.sweep('varnish', [(e1 + 0.05, 2.74, Z0 + 0.01), (e0 - 0.05, 2.74, Z0 + 0.01)],
            cor, NOGAL, 'vc', cap_ends=False)
    for x in (e0 - 0.05, e1 + 0.05):
        fuera(B, 'varnish', [(x, 2.74 + v, Z0 + 0.01 + o) for o, v in cor], NOGAL, (-26.3, 2.8, Z0))
    caja(B, w, e0 + 0.1, e1 - 0.1, 2.71, 2.737, 0.12, 0.15, (1.0, 0.72, 0.42, 0.10), 'emit', 'fbk', 'nb')
    for k, y in enumerate((1.5, 1.9, 2.3)):
        tr = [(e0 + 0.05, -25.95), (-24.6, e1 - 0.05)] if k == 0 else [(e0 + 0.05, e1 - 0.05)]
        for q, (xa, xb) in enumerate(tr):
            cajal(B, w, xa, xb, y, y + 0.03, 0.03, 0.25, NOGAL, 'varnish', 'ftbrl')
            ST.back_bar_bottles(B, xa + 0.06, xb - 0.04, y + 0.03, Z0 + 0.02, PAL.rng_for('bar_bottles', k, q))
    # reloj sobre la cornisa
    caja(B, w, -26.35, -26.31, 2.9, 2.95, 0.02, 0.05, NEGRO)
    fr2 = girado(w, -26.33, 3.2, 0.02)
    B.cylinder('varnish', fr2.p(0, 0, 0.0), 0.185, 0.05, seg=20, color=WENGUE, mode='vc', axis=fr2.W, caps=(False, True))
    reloj(B, fr2, 0.16, 0.052)
    # plancha con su frente de acero y campana
    h0, h1 = -22.55, -20.9
    caja(B, w, h0, h1, 0.95, 1.95, 0.0, 0.012, (0.46, 0.41, 0.35, 0.42), 'steel', 'frl')
    pl = C.marco((-21.75, 0.95, Z0 + 0.25), 0.0)
    caja(B, pl, -0.45, 0.45, 0.02, 0.18, -0.2, 0.22, (0.5, 0.5, 0.51, 0.34), 'steel', 'frlb')
    caja(B, pl, -0.45, 0.45, 0.17, 0.18, -0.2, 0.22, (0.06, 0.055, 0.05, 0.38), caras='t')
    for (p0, p1, q0, q1) in ((-0.45, 0.45, -0.2, -0.185), (-0.45, -0.435, -0.185, 0.22), (0.435, 0.45, -0.185, 0.22)):
        caja(B, pl, p0, p1, 0.18, 0.23, q0, q1, ACERO, 'steel', 'frltk')
    for u in (-0.3, 0.0, 0.3):
        B.cylinder('flat', pl.p(u, 0.09, 0.22), 0.024, 0.025, seg=10, color=NEGRO, mode='vc', axis=pl.W, caps=(False, True))
    caja(B, pl, 0.05, 0.13, 0.182, 0.186, -0.1, 0.02, ACERO, 'steel', 'ftrl')                      # espátula olvidada
    tubo(B, pl, [(0.09, 0.188, 0.02), (0.1, 0.21, 0.14)], 0.009, NEGRO)
    campana(B, h0, h1)
    # comandas pinchadas en el riel y botes de especias
    caja(B, w, h0 + 0.1, h1 - 0.1, 1.80, 1.825, 0.012, 0.03, ACERO, 'steel', 'ftb')
    for i in range(6):
        u = h0 + 0.25 + i * 0.2 + rng.uniform(-0.04, 0.04)
        caja(B, girado(w, u, 1.81, rng.uniform(-0.06, 0.06)), -0.035, 0.035, -rng.uniform(0.1, 0.2), 0.0, 0.031, 0.033, PAPEL, caras='f')
    # cafetera y molinillo bajo el hueco de los estantes, tazas y fregadero
    PR.espresso_machine(B, (-25.32, 0.95, Z0 + 0.29), 0.0, PAL.rng_for('bar_coffee'))
    PR.coffee_grinder(B, (-24.3, 0.95, Z0 + 0.2), 0.0, rng)
    for i in range(10):
        PR.lcyl(B, 'flat', w, -23.9 + (i % 5) * 0.1, 0.95, 0.12 + (i // 5) * 0.1, 0.038, 0.055, color=LOZA, seg=8, rtop=0.03)
    caja(B, fr, -29.85, -29.35, 0.9505, 0.952, -0.38, -0.06, (0.12, 0.12, 0.125, 0.3), 'steel', 't')       # pila
    tubo(B, w, [(-29.6, 0.95, 0.05), (-29.6, 1.2, 0.05), (-29.6, 1.22, 0.12), (-29.6, 1.16, 0.19)], 0.011, CROMO, 'steel', 7)
    bayeta(B, (-29.1, 0.953, Z0 + 0.3), 0.3, (0.75, 0.55, 0.08, 0.95), rng)
    for i in range(14):                                                                         # vasos escurriendo sobre un paño
        B.cylinder('shopglass', w.p(-28.75 + (i % 7) * 0.085, 0.956, 0.14 + (i // 7) * 0.1), 0.033, 0.12, seg=8, color=VIDRIO, mode='nb', radius_top=0.027)
    caja(B, w, -28.85, -28.15, 0.951, 0.955, 0.08, 0.31, (0.55, 0.62, 0.68, 0.95), caras='tf')
    for (u, c, h) in ((-27.8, (0.5, 0.46, 0.36), 0.24), (-27.55, (0.32, 0.12, 0.05), 0.22)):
        jarra(B, w.p(u, 0.951, 0.16), h, c, rng.uniform(0, 3))
    for i, c in enumerate((CANA, VINO, (0.05, 0.1, 0.03), VINO)):
        ST.bar_bottle(B, w.p(-27.2 + i * 0.11, 0.951, 0.13 + 0.03 * (i % 2)), ST.make_brand(rng), rng.uniform(-0.4, 0.4), rng)
    fruteta(B, w.p(-26.5, 0.951, 0.2), rng)


def reloj(B, fr, r, w):
    a0, b0, a1, b1 = C.AI.uv('reloj')
    n = 20
    pts = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
    B.quad_uv('estancias', [fr.p(r * a, r * b, w) for a, b in pts],
              [((a0 + a1) / 2 + (a1 - a0) / 2 * a * 0.98, (b0 + b1) / 2 + (b1 - b0) / 2 * b * 0.98) for a, b in pts], (1, 1, 1, 0.12), 'vc')


def bayeta(B, p, t, c, rng):
    a = rng.uniform(0, 3)
    P = [[(p[0] + math.cos(a) * (i / 4 - 0.5) * t + math.sin(a) * (0.5 - j / 3) * t * 0.7, p[1] + 0.004 + rng.uniform(0, 0.012),
           p[2] - math.sin(a) * (i / 4 - 0.5) * t + math.cos(a) * (0.5 - j / 3) * t * 0.7) for j in range(4)] for i in range(5)]
    malla(B, 'flat', P, lambda i, j: (i * 0.05, j * 0.05), c)


def fruteta(B, p, rng):
    """Cuenco con naranjas y limones para los combinados."""
    torno(B, 'flat', p, [(0.05, 0), (0.12, 0.05), (0.14, 0.085), (0.13, 0.082), (0.06, 0.03)], 14, (0.2, 0.32, 0.4, 0.2))
    for i in range(6):
        a, d = i * 1.1, 0.062 if i < 5 else 0.0
        c = (0.72, 0.28, 0.02, 0.4) if i % 3 else (0.75, 0.58, 0.04, 0.4)
        torno(B, 'flat', (p[0] + d * math.cos(a), p[1] + (0.045 if i < 5 else 0.085), p[2] + d * math.sin(a)), [(0.016, 0), (0.036, 0.02), (0.038, 0.042), (0.018, 0.07)], 8, c)


def campana(B, x0, x1, y=1.95, alto=0.42, fondo=0.7):
    """Campana extractora de acero con filtros, luz y tubo hasta el techo."""
    zf = Z0 + fondo
    c = (0.40, 0.385, 0.35, 0.3)                                                                 # chapa satinada
    m = (x0 + x1) / 2
    a, b = (m - 0.2, m + 0.2), (Z0, Z0 + 0.34)
    yb, yt = y + 0.1, y + 0.1 + alto
    ST.wbox(B, 'flat', x0, y, Z0, x1, yb, zf, c, 'vc', faces='frl')
    B.poly('flat', [(x0, yb, zf), (x1, yb, zf), (a[1], yt, b[1]), (a[0], yt, b[1])], c, 'vc')
    B.poly('flat', [(x1, yb, zf), (x1, yb, Z0), (a[1], yt, b[0]), (a[1], yt, b[1])], c, 'vc')
    B.poly('flat', [(x0, yb, Z0), (x0, yb, zf), (a[0], yt, b[1]), (a[0], yt, b[0])], c, 'vc')
    ST.wbox(B, 'flat', a[0], yt, b[0], a[1], HC, b[1], c, 'vc', faces='frl')
    ST.wbox(B, 'steel', a[0] - 0.012, HC - 0.6, b[0], a[1] + 0.012, HC - 0.57, b[1] + 0.012, CROMO, 'vc', faces='frltb')
    # debajo: vuelta de los costados, filtros de lamas
    for (q, f) in ((x0, 'r'), (x1, 'l')):
        ST.wbox(B, 'flat', q, y, Z0, q, y + 0.065, zf - 0.02, c, 'vc', faces=f)
    ST.wbox(B, 'flat', x0 + 0.02, y + 0.06, Z0, x1 - 0.02, y + 0.07, zf - 0.02, (0.1, 0.085, 0.06, 0.35), 'vc', faces='b')
    for i in range(3):
        u = x0 + 0.08 + i * (x1 - x0 - 0.1) / 3
        for k in range(6):
            ST.wbox(B, 'steel', u, y + 0.045, Z0 + 0.1 + k * 0.085, u + 0.46, y + 0.055, Z0 + 0.14 + k * 0.085, (0.45, 0.42, 0.36, 0.4), 'vc', faces='fkb')
    ST.wbox(B, 'flat', x0, y, zf - 0.02, x1, y + 0.08, zf, c, 'vc', faces='kb')


def vitrina(B, x, z, rng, L=1.7, D=0.4, H=0.34):
    """Vitrina de tapas: base de acero, bandejas con género, cristal curvo hacia el cliente y repisa encima."""
    fr = C.marco((x, YB, z), 0.0)
    caja(B, fr, -L / 2, L / 2, 0.0, 0.07, -D / 2, D / 2, ACERO, 'steel', 'frlkt')
    for s in (-1, 1):
        for w in (-D / 2 + 0.012, D / 2 - 0.09):
            caja(B, fr, s * (L / 2 - 0.012) - 0.008, s * (L / 2 - 0.012) + 0.008, 0.07, H, w - 0.008, w + 0.008, CROMO, 'steel', 'frlk')
        q = [(-D / 2, 0.07), (D / 2 - 0.01, 0.07), (D / 2 - 0.02, 0.2), (D / 2 - 0.08, H), (-D / 2, H)]
        pts = [fr.p(s * (L / 2 - 0.002), v, w) for w, v in q]
        B.quad_uv('shopglass', pts if s < 0 else pts[::-1], [(w, v) for w, v in q], VIDRIO, 'nb')
    curva = [(D / 2 - 0.006, 0.07), (D / 2 - 0.008, 0.16), (D / 2 - 0.025, 0.25), (D / 2 - 0.06, 0.315), (D / 2 - 0.1, H)]
    P = [[fr.p(-L / 2 + L * i / 3, v, w) for (w, v) in curva] for i in range(4)]
    malla(B, 'shopglass', P, lambda i, j: (i * 0.4, j * 0.1), VIDRIO, 'nb')
    caja(B, fr, -L / 2 - 0.01, L / 2 + 0.01, H, H + 0.014, -D / 2, D / 2 - 0.095, (0.62, 0.64, 0.64, 0.06), 'steel', 'frltbk')
    caja(B, fr, -L / 2 + 0.03, L / 2 - 0.03, H - 0.022, H - 0.004, -0.02, 0.01, (1.0, 0.86, 0.66, 0.16), 'emit', 'fbk', 'nb')
    platos = ['ensaladilla', 'boquerones', 'tortilla', 'pimientos', 'croquetas', 'aceitunas']
    for i, que in enumerate(platos):
        u = -L / 2 + 0.16 + i * (L - 0.32) / 5
        t = fr.sub(u, 0.07, -0.02)
        bandeja(B, t, 0.125, 0.15, que, rng)
        # cartelito de precio
        g = Frame(t.p(0, 0.02, 0.165), fr.U, (0, 0.9, -0.43), (0, 0.43, 0.9))
        C.lamina(B, 'precios', g, 0.0, 0.02, 0.0, 0.055, 0.045, rug=0.4, parte=((i % 4) / 4, (i // 4) / 4, (i % 4 + 1) / 4, (i // 4 + 1) / 4))


def bandeja(B, fr, a, b, que, rng):
    """Fuente rectangular de loza o acero (semiancho a, semifondo b) con una tapa."""
    loza = que in ('ensaladilla', 'boquerones', 'pimientos')
    c, m = (LOZA, 'flat') if loza else (ACERO, 'steel')
    for (u0, u1, w0, w1) in ((-a, a, b - 0.012, b), (-a, a, -b, -b + 0.012), (-a, -a + 0.012, -b + 0.012, b - 0.012), (a - 0.012, a, -b + 0.012, b - 0.012)):
        caja(B, fr, u0, u1, 0.0, 0.042, w0, w1, c, m, 'frltk')
    caja(B, fr, -a, a, 0.0, 0.012, -b, b, c, m, 't')
    y = 0.012
    if que == 'ensaladilla':
        n = 7
        P = [[fr.p(-a * 0.86 + 1.72 * a * i / n, y + 0.055 * (math.sin(math.pi * i / n) * math.sin(math.pi * j / n)) ** 0.5 * rng.uniform(0.75, 1.15), b * 0.86 - 1.72 * b * j / n)
              for j in range(n + 1)] for i in range(n + 1)]
        malla(B, 'flat', P, lambda i, j: (0, 0), (0.74, 0.66, 0.42, 0.35))
        for k in range(3):                                                                      # tiras de pimiento y mayonesa
            tubo(B, fr, [(-0.055 + 0.05 * k, y + 0.05, -0.05), (-0.04 + 0.05 * k, y + 0.057, 0.0), (-0.055 + 0.05 * k, y + 0.05, 0.05)], 0.0045, (0.5, 0.035, 0.02, 0.2), seg=4)
        for _ in range(14):
            u, w = rng.uniform(-a * 0.5, a * 0.5), rng.uniform(-b * 0.5, b * 0.5)
            bola(B, fr.p(u, y + 0.042, w), 0.007, rng.choice([(0.12, 0.28, 0.04, 0.3), (0.6, 0.07, 0.03, 0.3), (0.65, 0.22, 0.03, 0.3)]), 4)
    elif que == 'boquerones':
        for i in range(8):
            u = -a * 0.76 + i * a * 0.217
            for w in (-0.062, 0.058):
                g = girado(tumbado(fr.p(u + rng.uniform(-0.003, 0.003), y + 0.006 + 0.002 * (i % 2), w), math.atan2(-fr.U[2], fr.U[0])), 0, 0, rng.uniform(-0.12, 0.12))
                q = [(0.0, -0.058), (0.0115, -0.02), (0.012, 0.022), (0.0, 0.056), (-0.012, 0.022), (-0.0115, -0.02)]
                B.quad_uv('flat', [g.p(p, r_, 0.0) for p, r_ in q], q, (0.62, 0.62, 0.57, 0.16), 'vc')
                B.quad_uv('flat', [g.p(p * 0.3, r_ * 0.92, 0.001) for p, r_ in q], q, (0.24, 0.27, 0.28, 0.14), 'vc')
        for _ in range(16):
            g = C.marco(fr.p(rng.uniform(-a * 0.75, a * 0.75), y + 0.0085, rng.uniform(-b * 0.75, b * 0.75)), rng.uniform(0, 3))
            caja(B, g, -0.003, 0.003, 0.0, 0.0015, -0.002, 0.002, rng.choice([(0.05, 0.16, 0.02, 0.6), (0.7, 0.66, 0.52, 0.5)]), caras='t')
        caja(B, fr, -a * 0.86, a * 0.86, 0.0, y + 0.003, -b * 0.86, b * 0.86, (0.42, 0.4, 0.2, 0.06), caras='t')
    elif que == 'tortilla':
        for g in range(5):
            if g != 1:
                cuna(B, fr.p(0.0, y, 0.0), 0.108, 0.045, g * 1.2566 + 0.3, 1.2, (0.60, 0.42, 0.13, 0.5), (0.36 * rng.uniform(0.85, 1.1), 0.2, 0.05, 0.45), 4)
    elif que == 'pimientos':
        for _ in range(11):
            u, w, g = rng.uniform(-a * 0.6, a * 0.6), rng.uniform(-b * 0.6, b * 0.6), rng.uniform(0, 3.1)
            c_, s_ = 0.035 * math.cos(g), 0.035 * math.sin(g)
            tubo(B, fr, [(u - c_, y + 0.012, w - s_), (u, y + 0.02, w), (u + c_, y + 0.01, w + s_)], 0.0115, rng.choice([(0.055, 0.11, 0.018, 0.22), (0.035, 0.075, 0.014, 0.25), (0.07, 0.12, 0.02, 0.22)]), seg=6)
    elif que == 'croquetas':
        for i in range(13):
            u, w = -a * 0.62 + (i % 4) * a * 0.42, -b * 0.66 + (i // 4) * b * 0.42
            g, t = rng.uniform(-0.45, 0.45), rng.uniform(0.8, 1.12)
            f = C.marco(fr.p(u, y + 0.0155, w), g)
            R = [[f.p(q, 0.0155 * k * math.cos(math.pi * m / 3), -0.0155 * k * math.sin(math.pi * m / 3)) for m in range(6)] for (q, k) in ((-0.031, 0.5), (-0.022, 1.0), (0.022, 1.0), (0.031, 0.5))]
            q = [R[1][0], R[1][1], R[2][1], R[2][0]]
            if geo.v_dot(geo.poly_normal(q), geo.v_sub(q[0], f.O)) < 0:
                R = [l[::-1] for l in R]
            anillos(B, 'flat', R, (0.29 * t, 0.155 * t, 0.062 * t, 0.9), tapa=True, base=True)
    else:
        caja(B, fr, -a * 0.9, a * 0.9, 0.0, y + 0.012, -b * 0.9, b * 0.9, (0.13, 0.15, 0.05, 0.12), caras='t')
        for _ in range(27):
            bola(B, fr.p(rng.uniform(-a * 0.82, a * 0.82), y + 0.006 + rng.uniform(0, 0.008), rng.uniform(-b * 0.82, b * 0.82)), 0.0115,
                 rng.choice([(0.17, 0.2, 0.04, 0.15), (0.13, 0.16, 0.03, 0.15), (0.21, 0.22, 0.06, 0.15)]), 6)


def jamonero(B, x, z, yaw, rng):
    """Jamón empezado en su tabla, con el cuchillo al lado."""
    fr = C.marco((x, YB, z), yaw)
    caja(B, fr, -0.34, 0.34, 0.0, 0.035, -0.11, 0.11, ROBLE, 'varnish', 'frltk')
    caja(B, fr, -0.32, -0.29, 0.035, 0.26, -0.025, 0.025, ROBLE, 'varnish', 'frltk')
    S = Builder()
    k = 0.95
    ST.lathe(S, 'plaster', (0, 0, 0), [(0.0, 0.0), (0.055 * k, 0.015), (0.088 * k, 0.07), (0.1 * k, 0.17), (0.096 * k, 0.29), (0.08 * k, 0.41), (0.056 * k, 0.51), (0.034, 0.59),
                                    (0.026, 0.65), (0.023, 0.7)], 20, 0.0, (0.27, 0.13, 0.055, 0.5))
    curado(S, rng)
    corte = 0.052                                                                                # la cara de arriba, plana de verdad
    for b in S.buckets.values():
        for i in range(0, len(b.verts), 3):
            b.verts[i] = min(b.verts[i], corte)
    # tumbado con la maza a la derecha y la caña subida sobre el soporte
    d = geo.v_norm(tuple(-fr.U[i] * 0.95 + fr.V[i] * 0.3 for i in range(3)))
    X = geo.v_norm(geo.v_cross(d, fr.W))
    o = fr.p(0.34, 0.125, 0.0)
    volcar(B, S, o, X, d, geo.v_cross(X, d))
    q = [(0.05, 0.0), (0.085, 0.045), (0.17, 0.064), (0.29, 0.06), (0.40, 0.034), (0.44, 0.0), (0.40, -0.034), (0.29, -0.06), (0.17, -0.064), (0.085, -0.045)]
    U = tuple(-v for v in d)
    g = Frame(geo.v_add(geo.v_add(o, geo.v_mul(d, 0.22)), geo.v_mul(X, corte)), U, geo.v_cross(X, U), X)
    for (k, w, c) in ((1.0, 0.0012, (0.62, 0.47, 0.28, 0.25)), (0.82, 0.0024, (0.27, 0.035, 0.028, 0.18)), (0.3, 0.0036, (0.45, 0.2, 0.13, 0.2))):
        B.quad_uv('flat', [g.p((0.22 - y) * k, z_ * k * (1 if k > 0.5 else 0.35), w) for y, z_ in q], q, c, 'vc')
    k_ = tumbado((x + 0.1, YB, z + 0.2), yaw + 0.25)
    caja(B, k_, -0.14, 0.12, -0.011, 0.011, 0.0, 0.0025, CROMO, 'steel', 'frltb')
    caja(B, k_, 0.12, 0.24, -0.012, 0.012, 0.0, 0.016, NEGRO, caras='frltb')


def encima_barra(B, rng):
    z = -1.45
    PR.cash_register(B, (-29.3, YB, -1.62), math.pi, PAL.rng_for('bar_caja'))
    PR.beer_tower(B, (-27.35, YB, -1.6), math.pi, rng)
    # chapa esmaltada del grifo, hacia los clientes
    for (r, w, c) in ((0.09, 0.0, (0.55, 0.38, 0.1, 0.3)), (0.079, 0.0015, (0.02, 0.075, 0.045, 0.2)), (0.045, 0.003, (0.62, 0.42, 0.1, 0.25))):
        B.poly('flat', [(-27.35 + r * math.cos(k * math.pi / 7), 1.32 + r * math.sin(k * math.pi / 7), -1.538 + w) for k in range(14)], c, 'vc')
    # jarras y vasos puestos a escurrir junto a los grifos
    for i in range(5):
        vaso(B, (-26.95 + (i % 3) * 0.075, YB, -1.72 + (i // 3) * 0.075), rng, 0.13, 0.034)
    vitrina(B, -25.4, -1.4, rng)
    jamonero(B, -23.35, -1.52, 0.0, rng)
    for (x, zz, y) in ((-28.55, -1.28, 0.15), (-26.45, -1.2, -0.3), (-24.25, -1.22, 0.1), (-21.9, -1.25, 0.4)):
        servilletero(B, (x, YB, zz), y, rng)
    for (x, zz) in ((-28.3, -1.25), (-24.1, -1.3), (-21.65, -1.2)):
        palillero(B, (x, YB, zz), rng)
    # lo que dejaron los clientes: cañas a medias, tapas, cafés y vino
    for (x, zz, q) in ((-28.75, -1.2, 'cana'), (-27.9, -1.18, 'cana'), (-27.6, -1.24, 'cana'), (-24.35, -1.1, 'vino'), (-22.55, -1.16, 'cana'), (-22.15, -1.22, 'cana'), (-21.3, -1.15, 'refresco')):
        if q == 'cana':
            cana(B, (x, YB, zz), rng)
        else:
            vaso(B, (x, YB, zz), rng, 0.1 if q == 'vino' else 0.14, 0.035, VINO if q == 'vino' else REFRESCO, 0.5)
    for (x, zz, r, q) in ((-28.05, -1.32, 0.085, 'aceitunas'), (-22.35, -1.33, 0.09, 'bravas'), (-24.6, -1.12, 0.08, 'tortilla'), (-21.1, -1.3, 0.085, 'migas')):
        plato(B, (x, YB, zz), r, rng, q)
    for (x, zz, q) in ((-29.0, -1.35, True), (-22.8, -1.2, False), (-21.45, -1.42, True)):
        PR.cup_on_saucer(B, (x, YB, zz), rng, coffee=q)
    bayeta(B, (-26.75, YB, -1.35), 0.24, (0.62, 0.62, 0.66, 0.95), rng)
    periodico(B, (-21.55, YB, -1.6), 0.5, rng)
    # platos limpios apilados
    prof = []
    for q in range(4):
        prof += [(0.1, 0.02 * q), (0.125, 0.02 * (q + 1) - 0.004)]
    torno(B, 'flat', (-22.6, YB, -1.65), prof, 20, LOZA)
    # bote de las propinas y un platillo con la cuenta
    vaso(B, (-28.85, YB, -1.62), rng, 0.15, 0.05, (0.45, 0.3, 0.1), 0.25, 10)
    caja(B, C.marco((-22.75, YB, -1.33), 0.4), -0.03, 0.03, 0.0, 0.0015, -0.07, 0.07, PAPEL, caras='t')
    # barra de los jamones, con la fila de siempre y su paraguas para el goteo
    f0 = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    tubo(B, f0, [(-29.7, 3.42, -1.72), (-22.4, 3.42, -1.72)], 0.018, (0.06, 0.055, 0.05, 0.8), 'enamel', 8)
    for x in (-29.6, -26.0, -22.5):
        tubo(B, f0, [(x, 3.42, -1.72), (x, HC, -1.72)], 0.01, (0.06, 0.055, 0.05, 0.8), 'enamel', 6)
    for i, x in enumerate((-29.35, -29.0, -28.7, -28.3, -24.4, -24.05, -23.65, -23.3)):
        hr = PAL.rng_for('jamon', i)
        jamon(B, x, 3.4 - hr.uniform(0.06, 0.12), -1.72, hr)
    # ristras: ajos y pimientos secos
    for (x, c, n, r) in ((-27.75, (0.62, 0.56, 0.46, 0.7), 9, 0.032), (-27.5, (0.2, 0.012, 0.01, 0.25), 11, 0.024)):
        ristra(B, x, 3.4, -1.72, c, n, r, PAL.rng_for('ristra', x))
    # tulipas esmaltadas sobre la barra
    for x in (-28.6, -25.4, -22.2):
        tulipa(B, x, -1.15, 2.62)


def curado(S, rng):
    """Vetea la corteza por vértice: manchas de grasa amarilla y zonas oscuras, sobre el grano del revoco (de ahí el 0,6: su tono medio)."""
    f = [rng.uniform(0, 6.28) for _ in range(3)]
    for b in S.buckets.values():
        k = 0
        for p in b.polys:
            for i in p:
                x, y, z = b.verts[3 * i:3 * i + 3]
                m = 0.5 + 0.30 * math.sin(31 * x + 13 * y + f[0]) + 0.26 * math.sin(19 * z - 23 * y + f[1]) + 0.22 * math.sin(61 * y + 40 * x + f[2])
                m = max(0.0, min(1.0, m))
                c = mezcla((0.085, 0.032, 0.014), (0.34, 0.17, 0.065), m)
                g = max(0.0, min(1.0, 14 * z + 0.25 + 0.5 * math.sin(23 * y + f[1]))) * max(0.0, min(1.0, (0.46 - y) * 7))     # la cara de la grasa, amarilla
                c = mezcla(c, (0.46, 0.29, 0.12), 0.32 * g)
                if y > 0.52:                                                                    # caña y pezuña, casi negras
                    c = tuple(v * 0.55 for v in c)
                if _ruido(round(x * 900), round(y * 900), round(z * 900)) > 0.86:                # flor blanca de la curación
                    c = mezcla(c, (0.50, 0.45, 0.36), 0.28)
                b.col[k:k + 4] = [*(v / 0.60 for v in c), 1.0]
                k += 4


def jamon(B, x, y, z, hr):
    """Jamón colgado de la pezuña en y: maza ancha y aplastada, codillo algo doblado, cara de tocino, cuerda, etiqueta y su paraguas de plástico."""
    e, k = hr.uniform(0.85, 1.1), hr.uniform(0.94, 1.08)
    n = 12
    #        radio, altura, desvío del eje, radio de fondo (lo aplasta)
    perfil = [(0.012, 0.0, 0.020, 0.012), (0.066, 0.012, 0.020, 0.052), (0.104, 0.06, 0.016, 0.076), (0.121, 0.14, 0.008, 0.084), (0.116, 0.24, 0.0, 0.080),
              (0.093, 0.35, -0.010, 0.068), (0.062, 0.45, -0.020, 0.052), (0.040, 0.53, -0.018, 0.038), (0.031, 0.59, 0.0, 0.031), (0.028, 0.65, 0.012, 0.027), (0.025, 0.70, 0.016, 0.024)]
    R = [[((-r * k * math.sin(2 * math.pi * i / n) + d) * e, (h - 0.78) * e, -f * k * math.cos(2 * math.pi * i / n) * e) for i in range(n)] for (r, h, d, f) in perfil]
    S = Builder()
    anillos(S, 'plaster', R, (0.27, 0.13, 0.055, 0.55), tapa=False, base=True)
    curado(S, hr)
    ST.lathe(S, 'flat', (0.016 * e, -0.085 * e, 0), [(0.0245 * e, 0.0), (0.028 * e, 0.03), (0.02 * e, 0.065), (0.0, 0.085)], 8, 0.0, (0.05, 0.04, 0.035, 0.5))
    ST.lathe(S, 'flat', (0.02 * e, -0.845 * e, 0), [(0.0, 0.0), (0.06, 0.04), (0.062, 0.045)], 12, 0.0, (0.80, 0.79, 0.74, 0.35))
    f = Frame((0.035 * e, -0.16 * e, 0.034 * e), (1, 0, 0), (0, 1, 0), (0, 0, 1))                    # etiqueta de la caña
    C.lamina(S, 'saco_harina', girado(f, 0, 0, hr.uniform(-0.3, 0.3)), 0, -0.05, 0.004, 0.05, 0.085, (1.0, 0.92, 0.75), 0.8, parte=(0.05, 0.1, 0.95, 0.9))
    a, g = hr.uniform(-0.06, 0.06), hr.uniform(0, 6.28)
    X, Y, Z = ejes(g, a, hr.uniform(-0.05, 0.05))
    volcar(B, S, (x, y, z), X, Y, Z)
    B.tube('flat', [(x, y - 0.05, z), (x + 0.012, y + 0.03, z), (x, y + 0.13, z)], 0.0045, seg=5, color=(0.42, 0.33, 0.2, 0.9), mode='vc')


def ristra(B, x, y, z, c, n, r, rng):
    B.tube('flat', [(x, y, z), (x, y - n * r * 0.95, z)], 0.006, seg=4, color=(0.45, 0.36, 0.2, 0.9), mode='vc')
    for i in range(n):
        for s in range(2):
            a = i * 1.3 + s * 3.0
            bola(B, (x + r * 0.8 * math.cos(a), y - 0.08 - i * r * 0.95, z + r * 0.8 * math.sin(a)), r * rng.uniform(0.75, 1.05), c, 6, True)


def tulipa(B, x, z, y, k=0.55):
    """Lámpara colgante: tulipa esmaltada verde por fuera y blanca por dentro, con su difusor."""
    prof = [(0.19, 0.0), (0.188, 0.012), (0.17, 0.045), (0.13, 0.085), (0.075, 0.115), (0.036, 0.135), (0.03, 0.17), (0.0, 0.2)]
    torno(B, 'flat', (x, y, z), prof, 18, (0.025, 0.085, 0.05, 0.25))
    aro = lambda r, h: [(x - r * math.sin(i * math.pi / 9), y + h, z - r * math.cos(i * math.pi / 9)) for i in range(18)]
    anillos(B, 'flat', [aro(0.165, 0.022), aro(0.19, 0.0)], (0.62, 0.6, 0.53, 0.4), tapa=False)
    PR.emit_disc(B, (x, y + 0.008, z), 0.168, (1.0, 0.82, 0.58), k, seg=18)
    B.tube('iron', [(x, HC, z), (x, y + 0.19, z)], 0.005, seg=5, color=(0.05, 0.05, 0.05, 1), mode='nb')


def taburete(B, S=None):
    """Taburete en el origen: base, columna y aro de hierro pintado, asiento barnizado."""
    blk = (0.05, 0.05, 0.055, 0.3)
    f = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    B.cylinder('enamel', (0, 0.0, 0), 0.2, 0.025, seg=14, color=blk, mode='vc', caps=(True, True))
    B.cylinder('enamel', (0, 0.025, 0), 0.2, 0.012, seg=14, color=blk, mode='vc', caps=(False, False), radius_top=0.05)
    B.cylinder('enamel', (0, 0.0, 0), 0.03, 0.72, seg=8, color=blk, mode='vc', caps=(False, False))
    tubo(B, f, [(0.15 * math.cos(k * math.pi / 6), 0.3, 0.15 * math.sin(k * math.pi / 6)) for k in range(13)], 0.009, blk, 'enamel', 6)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        tubo(B, f, [(0.026 * math.cos(a), 0.3, 0.026 * math.sin(a)), (0.14 * math.cos(a), 0.3, 0.14 * math.sin(a))], 0.007, blk, 'enamel', 5)
    B.cylinder('enamel', (0, 0.72, 0), 0.1, 0.03, seg=12, color=blk, mode='vc', caps=(True, True))
    B.cylinder('varnish', (0, 0.75, 0), 0.19, 0.045, seg=20, color=(0.34, 0.2, 0.11, 1.0), mode='vc', caps=(True, True))


# ------------------------------------------------------------------------------------------ sala: paredes y aparatos
def pared_sur(B, rng):
    fr = C.marco((X1, 0.0, Z1), math.pi)                                                         # u = −18,4 − x
    tragaperras(B, C.marco(fr.p(0.72, 0, 0.0), math.pi), rng)
    tabaco(B, C.marco(fr.p(1.55, 0, 0.0), math.pi), rng)
    helados(B, C.marco(fr.p(2.62, 0, 0.0), math.pi), rng)
    placa(B, fr, 'no_fumar', 1.58, 1.98)
    cartel(B, fr, 'loteria', 0.75, 2.22, rng)
    cartel(B, fr, 'cartel_partido', 1.62, 2.62, rng)
    # carta de tapas en su tablero
    g = girado(fr, 2.62, 1.98, -0.008)
    caja(B, g, -0.39, 0.39, -0.505, 0.505, 0.0, 0.02, ROBLE, 'varnish', 'frltb')
    C.lamina(B, 'carta_tapas', g, 0, 0, 0.0205, rug=0.5)
    banco(B, fr, 3.45, 10.15, rng)
    # fotos, cuadros y carteles por encima del banco: años de colgar cosas
    for (n, u, v, m) in (('cuadro_toros', 4.05, 1.88, 'negro'), ('foto_equipo', 4.72, 2.08, 'madera'), ('foto_barrio', 4.76, 1.67, 'negro'), ('cuadro_marina', 5.62, 1.86, 'dorado'),
                         ('foto_abuelos', 6.32, 2.06, 'claro'), ('foto_boda', 6.36, 1.69, 'dorado'), ('cuadro_bodegon', 7.72, 2.02, 'madera'), ('foto_mili', 7.52, 1.58, 'negro'),
                         ('foto_comunion', 7.84, 1.6, 'claro'), ('cuadro_pueblo', 8.5, 1.8, 'madera'), ('cuadro_retrato', 9.95, 1.86, 'negro')):
        cuadro(B, fr, n, u, v, rng, m)
    cartel(B, fr, 'cartel_flamenco', 6.93, 1.86, rng)
    cartel(B, fr, 'cartel_verbena', 9.25, 1.9, rng)
    bufanda(B, fr, 5.3, 3.25, rng)
    repisa(B, fr, 3.6, 10.0, rng)
    mecanismo(B, fr, 'enchufe', 3.28, 0.42)
    mecanismo(B, fr, 'enchufe', 1.13, 0.3)
    # aseos
    puerta(B, fr, 11.55, rng)
    mecanismo(B, fr, 'interruptor', 11.0, 1.42)
    altavoz(B, (X1 - 0.16, 3.42, Z1 - 0.16), -2.36)


def bufanda(B, fr, u, v, rng, L=1.3, alto=0.22):
    """Bufanda del equipo clavada por las puntas, con su barriga."""
    u0, v0, u1, v1 = C.AI.uv('bufanda', 0.055, 0.04, 0.945, 0.96)
    n = 14
    P = []
    for i in range(n + 1):
        s = i / n
        c = -0.14 * 4 * s * (1 - s) + 0.012 * math.sin(s * 19)
        P.append([fr.p(u + (s - 0.5) * L, v + c + alto * (t / 2 - 0.5) * (1 - 0.12 * math.sin(math.pi * s)), 0.008 + 0.012 * abs(math.sin(s * 11 + t))) for t in range(3)])
    malla(B, 'estancias', P, lambda i, j: (u0 + (u1 - u0) * i / n, v0 + (v1 - v0) * j / 2), (0.95, 0.95, 0.95, 0.95))
    for s in (-0.5, 0.5):
        for k in range(8):                                                                       # flecos
            q = alto * (k / 7 - 0.5) * 0.92
            x = u + s * (L + 0.0)
            caja(B, girado(fr, x, v + q, rng.uniform(-0.3, 0.3)), min(0, s * 0.12), max(0, s * 0.12), -0.006, 0.006, 0.008, 0.01, (0.62, 0.63, 0.62, 0.95) if k % 2 else (0.09, 0.17, 0.36, 0.95), caras='f')


def repisa(B, fr, u0, u1, rng, y=2.52):
    """Repisa alta con trofeos, platos, sifones, jarras y un tonelete."""
    caja(B, fr, u0, u1, y, y + 0.032, 0.0, 0.23, NOGAL, 'varnish', 'frltb')
    caja(B, fr, u0, u1, y + 0.06, y + 0.075, 0.21, 0.225, NOGAL, 'varnish', 'ftbk')
    n = 7
    for i in range(n):
        u = u0 + 0.15 + (u1 - u0 - 0.3) * i / (n - 1)
        caja(B, fr, u - 0.014, u + 0.014, y + 0.032, y + 0.062, 0.21, 0.225, NOGAL, 'varnish', 'frlk')
        q = [(0.0, y), (0.0, y - 0.2), (0.03, y - 0.19), (0.17, y - 0.03), (0.19, y)]
        for s in (1, -1):
            pts = [fr.p(u + s * 0.014, v, w) for w, v in q]
            B.poly('varnish', pts if s < 0 else pts[::-1], NOGAL, 'vc')
        B.poly('varnish', [fr.p(u - 0.014, y - 0.19, 0.03), fr.p(u + 0.014, y - 0.19, 0.03), fr.p(u + 0.014, y - 0.03, 0.17), fr.p(u - 0.014, y - 0.03, 0.17)], NOGAL, 'vc')
    Y = y + 0.032
    u = u0 + 0.2

    def apoyado(nombre, u, r):
        g = Frame(fr.p(u, Y + r, 0.05), fr.U, geo.v_norm(tuple(fr.V[i] - 0.18 * fr.W[i] for i in range(3))), geo.v_norm(tuple(fr.W[i] + 0.18 * fr.V[i] for i in range(3))))
        disco_plato(B, g, nombre, 0, 0, r)
    apoyado('plato_a', u, 0.13)
    trofeo(B, fr.p(u + 0.32, Y, 0.12), 0.36)
    trofeo(B, fr.p(u + 0.52, Y, 0.1), 0.25, (0.7, 0.7, 0.7, 0.2))
    trofeo(B, fr.p(u + 0.70, Y, 0.13), 0.3)
    for k, c in enumerate(((0.05, 0.16, 0.2), (0.25, 0.32, 0.3), (0.05, 0.14, 0.05))):
        sifon(B, fr.p(u + 1.02 + k * 0.13 + rng.uniform(-0.01, 0.01), Y, 0.11), c)
    apoyado('plato_b', u + 1.62, 0.125)
    jarra(B, fr.p(u + 1.95, Y, 0.12), 0.27, (0.42, 0.17, 0.07), 0.6, 0.8)
    tonelete(B, fr, u + 2.42, Y, rng)
    apoyado('plato_a', u + 2.95, 0.12)
    jarra(B, fr.p(u + 3.25, Y, 0.1), 0.2, (0.66, 0.62, 0.5), 2.4, 0.2)
    botijo(B, fr.p(u + 3.6, Y, 0.115), 0.5)
    trofeo(B, fr.p(u + 4.0, Y, 0.12), 0.42)
    foto = girado(fr, u + 4.3, Y + 0.115, 0.0, 0.08)
    C.cuadro(B, 'foto_comunion', foto, 0, 0, moldura=0.02, color=(0.4, 0.26, 0.13, 1))
    apoyado('plato_b', u + 4.65, 0.13)
    for k in range(3):
        ST.bar_bottle(B, fr.p(u + 5.0 + k * 0.13, Y, 0.11 + rng.uniform(-0.02, 0.02)), ST.make_brand(rng), math.pi + rng.uniform(-0.5, 0.5), rng)
    jarra(B, fr.p(u + 5.65, Y, 0.12), 0.25, (0.1, 0.17, 0.3), 1.0, 0.18)
    apoyado('plato_a', u + 5.98, 0.125)


def botijo(B, p, yaw):
    c = (0.62, 0.42, 0.25, 0.9)
    torno(B, 'flat', p, [(0.05, 0), (0.09, 0.04), (0.105, 0.1), (0.09, 0.16), (0.05, 0.195), (0.02, 0.205)], 14, c)
    fr = C.marco(p, yaw)
    tubo(B, fr, [(-0.03, 0.19, 0), (-0.03, 0.25, 0), (0.0, 0.27, 0), (0.03, 0.25, 0), (0.03, 0.19, 0)], 0.011, c, seg=6)
    B.cylinder('flat', fr.p(0.07, 0.16, 0), 0.016, 0.06, seg=7, color=c, mode='vc', axis=geo.v_add(fr.U, (0, 0.9, 0)), radius_top=0.009)
    B.cylinder('flat', fr.p(-0.07, 0.155, 0), 0.02, 0.04, seg=7, color=c, mode='vc', axis=geo.v_add(geo.v_mul(fr.U, -1), (0, 0.9, 0)), radius_top=0.024)


def tonelete(B, fr, u, y, rng):
    """Tonelito de vino tumbado en su caballete."""
    S = Builder()
    tonel(S, (0, 0, 0), 0.0, 0.095, 0.26)
    S.cylinder('varnish', (0, 0.0, 0), 0.075, 0.245, seg=12, color=NOGAL, mode='vc', caps=(True, True))
    volcar(B, S, fr.p(u - 0.13, y + 0.115, 0.12), (0, 1, 0), fr.U, geo.v_cross((0, 1, 0), fr.U))
    for s in (-0.08, 0.08):
        caja(B, fr, u + s - 0.012, u + s + 0.012, y, y + 0.045, 0.04, 0.2, ROBLE, 'varnish', 'frlt')


def banco(B, fr, u0, u1, rng):
    """Banco corrido de obra y madera con asiento y respaldo de polipiel granate a tramos."""
    n = 6
    a = (u1 - u0) / n
    caja(B, fr, u0, u1, 0.0, 0.37, 0.0, 0.40, WENGUE, 'varnish', 'rlt')
    for k in range(n):
        p, q = u0 + k * a, u0 + (k + 1) * a
        caja(B, fr, p, q, 0.0, 0.37, 0.0, 0.40, NOGAL, 'varnish', 'f')
        caja(B, fr, p + 0.06, q - 0.06, 0.07, 0.32, 0.40, 0.408, WENGUE, 'varnish', 'frltb')
        hun = rng.uniform(0.0, 0.012)
        c = tuple(v * rng.uniform(0.85, 1.12) for v in SKAI[:3]) + (SKAI[3],)
        # asiento con el canto redondo y el centro hundido
        perfil = [(0.445, 0.36), (0.455, 0.40), (0.44, 0.437), (0.38, 0.452), (0.2, 0.447), (0.05, 0.45)]
        P = [[fr.p(p + 0.008 + (a - 0.016) * i / 5, v - (hun * math.sin(math.pi * i / 5) if 0.1 < w < 0.4 else 0) - (0.012 if i in (0, 5) else 0), w) for (w, v) in perfil] for i in range(6)]
        malla(B, 'flat', P, lambda i, j: (i * 0.2, j * 0.1), c)
        resp = [(0.075, 0.5), (0.095, 0.53), (0.1, 0.7), (0.085, 0.86), (0.06, 0.885), (0.0, 0.885)]
        P = [[fr.p(p + 0.008 + (a - 0.016) * i / 5, v, w - (0.018 if i in (0, 5) else 0)) for (w, v) in resp] for i in range(6)]
        malla(B, 'flat', P, lambda i, j: (i * 0.2, j * 0.1), c)
        for i in (1, 2, 3, 4):                                                                   # botones del capitoné
            B.cylinder('flat', fr.p(p + a * i / 5, 0.7, 0.095), 0.011, 0.007, seg=6, color=(c[0] * 0.7, c[1] * 0.7, c[2] * 0.7, 0.35), mode='vc', axis=fr.W)
    caja(B, fr, u0 - 0.02, u1 + 0.02, 0.89, 0.93, 0.0, 0.12, NOGAL, 'varnish', 'ftrlb')
    caja(B, fr, u0, u1, 0.37, 0.89, 0.0, 0.03, WENGUE, 'varnish', 'frl')
    p, q = fr.p(u0, 0, 0), fr.p(u1, 0, 0.45)
    ST.cbox(B, min(p[0], q[0]), 0.0, min(p[2], q[2]), max(p[0], q[0]), 0.45, max(p[2], q[2]), 'wood', shoot=True)


def puerta(B, fr, u, rng, a=0.82, h=2.04):
    """Puerta de los aseos: cerco, hoja de dos cuarterones, manilla y placa."""
    cerco, hoja = (0.42, 0.36, 0.26, 0.45), (0.5, 0.45, 0.34, 0.42)
    for (p, q, r, s) in ((-a / 2 - 0.09, -a / 2, 0.0, h + 0.09), (a / 2, a / 2 + 0.09, 0.0, h + 0.09), (-a / 2, a / 2, h, h + 0.09)):
        caja(B, fr, u + p, u + q, r, s, 0.0, 0.045, cerco, caras='frltb')
    caja(B, fr, u - a / 2, u + a / 2, 0.008, h, 0.0, 0.012, hoja, caras='f')
    for (p, q, r, s) in ((-a / 2 + 0.004, -a / 2 + 0.13, 0.008, h - 0.004), (a / 2 - 0.13, a / 2 - 0.004, 0.008, h - 0.004), (-a / 2 + 0.13, a / 2 - 0.13, 0.008, 0.24),
                         (-a / 2 + 0.13, a / 2 - 0.13, 0.95, 1.1), (-a / 2 + 0.13, a / 2 - 0.13, h - 0.16, h - 0.004)):
        caja(B, fr, u + p, u + q, r, s, 0.012, 0.03, hoja, caras='frltb')
    caja(B, fr, u - a / 2 + 0.03, u + a / 2 - 0.03, 0.03, 0.21, 0.03, 0.0315, (0.5, 0.5, 0.51, 0.35), 'steel', 'f')
    caja(B, fr, u - a / 2 + 0.045, u - a / 2 + 0.085, 0.95, 1.13, 0.03, 0.036, LATON, 'steel', 'frltb')
    tubo(B, fr, [(u - a / 2 + 0.065, 1.07, 0.03), (u - a / 2 + 0.065, 1.07, 0.075), (u - a / 2 + 0.19, 1.065, 0.078)], 0.009, LATON, 'steel', 6)
    placa(B, girado(fr, u, 1.62, 0.012, 0.012), 'aseos', 0, 0)


def tragaperras(B, fr, rng):
    """Tragaperras: mueble negro y granate, frente impreso, cresta y bordes iluminados, bandeja de monedas."""
    a, d = 0.33, 0.56
    neg, gra = (0.025, 0.027, 0.035, 0.3), (0.028, 0.055, 0.13, 0.28)
    caja(B, fr, -a, a, 0.0, 1.55, 0.02, d - 0.03, gra, caras='rl')
    caja(B, fr, -a, a, 0.0, 0.06, 0.02, d - 0.07, neg, caras='frl')
    caja(B, fr, -a, a, 0.06, 0.42, 0.02, d - 0.03, gra, caras='ft')
    caja(B, fr, -a + 0.05, a - 0.05, 0.12, 0.36, d - 0.03, d - 0.022, neg, caras='frltb')
    # bandeja del premio, de acero
    caja(B, fr, -0.17, 0.17, 0.36, 0.42, d - 0.03, d + 0.05, (0.5, 0.5, 0.51, 0.28), 'steel', 'frlb')
    caja(B, fr, -0.155, 0.155, 0.375, 0.415, d - 0.022, d + 0.035, neg, caras='t')
    caja(B, fr, -a, a, 0.42, 1.52, 0.1, d - 0.036, neg, caras='f')
    C.lamina(B, 'tragaperras', fr, 0, 0.965, d - 0.03, 0.6, 1.03, rug=0.12)
    for s in (-1, 1):
        caja(B, fr, s * (a - 0.015) - 0.015, s * (a - 0.015) + 0.015, 0.42, 1.52, d - 0.035, d - 0.005, CROMO, 'steel', 'frl')
        caja(B, fr, s * (a - 0.015) - 0.006, s * (a - 0.015) + 0.006, 0.46, 1.48, d - 0.005, d - 0.002, (1.0, 0.22, 0.05, 0.005), 'emit', 'f', 'nb')
    # cresta luminosa
    cr = [(-a, 1.5), (a, 1.5), (a, 1.62), (a * 0.72, 1.71), (0, 1.76), (-a * 0.72, 1.71), (-a, 1.62)]
    B.poly('flat', [fr.p(u, v, d - 0.01) for u, v in cr], neg, 'vc')
    for i in range(len(cr)):
        (ua, va), (ub, vb) = cr[i], cr[(i + 1) % len(cr)]
        B.poly('flat', [fr.p(ub, vb, d - 0.01), fr.p(ua, va, d - 0.01), fr.p(ua, va, 0.2), fr.p(ub, vb, 0.2)], neg, 'vc')
    lunas_tragaperras(B, fr, d)
    PR.col_local(B, fr, math.pi, -a, a, 0.0, 1.72, 0.0, d, 'metal', shoot=True)


def tabaco(B, fr, rng):
    a, d = 0.335, 0.44
    c = (0.2, 0.028, 0.025, 0.35)
    caja(B, fr, -a, a, 0.0, 1.72, 0.02, d, c, caras='rlt')
    caja(B, fr, -a, a, 0.0, 0.5, 0.02, d, c, caras='f')
    caja(B, fr, -a, a, 1.55, 1.72, 0.02, d, c, caras='f')
    C.lamina(B, 'tabaco_maquina', fr, 0, 1.025, d + 0.001, 0.62, 1.05, rug=0.16)
    for s in (-1, 1):
        caja(B, fr, s * (a - 0.012) - 0.012, s * (a - 0.012) + 0.012, 0.5, 1.55, d, d + 0.012, ACERO, 'steel', 'frl')
    caja(B, fr, -0.26, 0.26, 0.22, 0.42, d, d + 0.03, (0.42, 0.42, 0.43, 0.3), 'steel', 'frltb')              # cajón de salida
    caja(B, fr, -0.22, 0.22, 0.25, 0.39, d + 0.03, d + 0.032, (0.01, 0.01, 0.01, 0.4), caras='f')
    caja(B, fr, -0.3, 0.3, 1.6, 1.67, d, d + 0.004, (1.0, 0.7, 0.36, 0.005), 'emit', 'f', 'nb')
    PR.col_local(B, fr, math.pi, -a, a, 0.0, 1.72, 0.0, d + 0.02, 'metal', shoot=True)


def helados(B, fr, rng):
    """Arcón de helados: frente impreso, tapas de cristal correderas y las cajas dentro."""
    a, d, h = 0.6, 0.62, 0.86
    caja(B, fr, -a, a, 0.06, h, 0.03, d, BLANCO, caras='rl')
    caja(B, fr, -a, a, 0.06, 0.14, 0.03, d, BLANCO, caras='f')
    caja(B, fr, -a, a, 0.72, h, 0.03, d, BLANCO, caras='f')
    caja(B, fr, -a + 0.03, a - 0.03, 0.0, 0.06, 0.06, d - 0.04, (0.02, 0.02, 0.02, 0.5), caras='frl')
    C.lamina(B, 'nevera_helados', fr, 0, 0.43, d, 2 * a, 0.58, rug=0.2)
    for (p, q, r, s) in ((-a, a, d - 0.05, d + 0.008), (-a, a, 0.03, 0.08), (-a, -a + 0.05, 0.08, d - 0.05), (a - 0.05, a, 0.08, d - 0.05), (-0.02, 0.02, 0.08, d - 0.05)):
        caja(B, fr, p, q, h, h + 0.03, r, s, (0.35, 0.37, 0.39, 0.35), caras='frltbk')
    B.quad_uv('shopglass', [fr.p(-a + 0.05, h + 0.022, d - 0.05), fr.p(a - 0.05, h + 0.022, d - 0.05), fr.p(a - 0.05, h + 0.022, 0.08), fr.p(-a + 0.05, h + 0.022, 0.08)],
              [(0, 0), (1, 0), (1, 1), (0, 1)], VIDRIO, 'nb')
    caja(B, fr, -a + 0.05, a - 0.05, 0.55, 0.62, 0.08, d - 0.05, (0.5, 0.53, 0.55, 0.6), caras='t', mode='nb')
    for (p, q, r, t, f) in ((-a + 0.05, a - 0.05, 0.079, 0.08, 'f'), (-a + 0.05, a - 0.05, d - 0.05, d - 0.049, 'k'), (-a + 0.049, -a + 0.05, 0.08, d - 0.05, 'r'), (a - 0.05, a - 0.049, 0.08, d - 0.05, 'l')):
        caja(B, fr, p, q, 0.6, h, r, t, (0.42, 0.45, 0.47, 0.5), caras=f, mode='nb')
    for i in range(10):
        u, w = -0.46 + (i % 5) * 0.215, 0.2 + (i // 5) * 0.24
        c = rng.choice([(0.6, 0.06, 0.04), (0.08, 0.2, 0.5), (0.7, 0.45, 0.06), (0.12, 0.4, 0.14), (0.35, 0.1, 0.05), (0.7, 0.68, 0.6)])
        g, t = C.marco(fr.p(u, 0.62, w), math.pi + rng.uniform(-0.1, 0.1)), rng.uniform(0.09, 0.2)
        caja(B, g, -0.085, 0.085, 0.0, t, -0.09, 0.09, tuple(v * 0.75 + 0.04 for v in c) + (0.45,), mode='nb')
        caja(B, g, -0.055, 0.055, t, t + 0.001, -0.01, 0.045, tuple(v * 0.4 + 0.3 for v in c) + (0.45,), caras='t', mode='nb')
    PR.col_local(B, fr, math.pi, -a, a, 0.0, h + 0.03, 0.0, d, 'metal', shoot=True)


def altavoz(B, p, yaw):
    fr = C.marco(p, yaw)
    caja(B, fr, -0.09, 0.09, -0.14, 0.14, -0.08, 0.08, (0.03, 0.03, 0.03, 0.6), caras='frltb')
    for (v, r) in ((-0.045, 0.062), (0.075, 0.03)):
        B.cylinder('flat', fr.p(0, v, 0.08), r, 0.004, seg=14, color=(0.075, 0.075, 0.08, 0.5), mode='vc', axis=fr.W)


def tabique_sala(B, rng):
    fr = C.marco((X0, 0.0, Z1), math.pi / 2)                                                     # u = 7,6 − z
    diana(B, fr, 0.72, 1.76, rng)
    espejo(B, fr, 2.25, 2.02, rng)
    # perchero con lo que se dejaron
    caja(B, fr, 3.3, 4.45, 1.74, 1.83, 0.0, 0.022, ROBLE, 'varnish', 'frltb')
    for u in (3.42, 3.68, 3.94, 4.2, 4.38):
        gancho(B, fr, u, 1.78)
    prenda(B, fr, 3.46, 1.76, (0.035, 0.05, 0.075, 0.85), rng, 0.8, 0.22)
    prenda(B, fr, 4.13, 1.76, (0.2, 0.13, 0.07, 0.8), rng, 0.72, 0.2)
    tubo(B, fr, [(3.94, 1.75, 0.06), (3.94, 1.2, 0.07), (3.945, 0.95, 0.065)], 0.022, (0.02, 0.02, 0.022, 0.6), seg=6)     # paraguas cerrado
    tubo(B, fr, [(3.94, 1.72, 0.06), (3.94, 1.78, 0.06), (3.965, 1.8, 0.06), (3.98, 1.77, 0.06)], 0.007, ROBLE, 'varnish', 5)
    placa(B, fr, 'salida', 4.42, 2.3, 0.02)
    # tramo de la barra: pizarra del menú, calendario, avisos y el aire acondicionado
    g = girado(fr, 7.95, 1.95, 0.01)
    C.cuadro(B, 'pizarra_menu', g, 0, 0, moldura=0.045, fondo=0.03, color=ROBLE, cristal=False)
    caja(B, g, -0.2, 0.2, -0.53, -0.505, 0.0, 0.06, ROBLE, 'varnish', 'frltb')
    caja(B, g, -0.04, 0.03, -0.505, -0.492, 0.03, 0.043, (0.8, 0.8, 0.78, 0.9), caras='frlt')
    cartel(B, fr, 'calendario', 8.72, 1.86, rng)
    placa(B, fr, 'aviso_precios', 9.22, 1.95)
    cartel(B, fr, 'loteria', 9.75, 1.7, rng)
    mecanismo(B, fr, 'interruptor', 7.28, 1.4)
    mecanismo(B, fr, 'interruptor', 7.28, 1.5)
    split(B, fr, 8.4, 3.05)
    # cerco del paso y canaleta que sube del interruptor
    for (p, q, r, s) in ((4.70, 4.82, 0.0, PH + 0.10), (6.98, 7.10, 0.0, PH + 0.10), (4.82, 6.98, PH - 0.02, PH + 0.10)):
        caja(B, fr, p, q, r, s, 0.0, 0.03, NOGAL, 'varnish', 'frltb')
    for (z, f) in ((PZ0, 1), (PZ1, -1)):
        ST.wbox(B, 'varnish', X0 - 0.27, 0.0, z if f > 0 else z - 0.02, X0 + 0.005, PH - 0.02, z + 0.02 if f > 0 else z, NOGAL, 'vc', faces='fkl')
    ST.wbox(B, 'varnish', X0 - 0.27, PH - 0.02, PZ0, X0 + 0.005, PH, PZ1, NOGAL, 'vc', faces='btl')
    caja(B, fr, 7.27, 7.29, 1.55, HC - 0.2, 0.0, 0.014, (0.7, 0.66, 0.54, 0.5), caras='frl')
    altavoz(B, (X0 + 0.16, 3.42, Z1 - 0.16), 2.36)


def split(B, fr, u, v):
    """Aire acondicionado de pared, amarillento."""
    c = (0.72, 0.69, 0.58, 0.35)
    q = [(0.0, 0.0), (0.15, 0.0), (0.2, 0.06), (0.2, 0.22), (0.16, 0.27), (0.0, 0.27)]
    for i in range(1, 4):
        (wa, va), (wb, vb) = q[i], q[i + 1]
        B.poly('flat', [fr.p(u - 0.42, v + va, wa), fr.p(u + 0.42, v + va, wa), fr.p(u + 0.42, v + vb, wb), fr.p(u - 0.42, v + vb, wb)], c, 'vc')
    B.poly('flat', [fr.p(u - 0.42, v, 0.0), fr.p(u + 0.42, v, 0.0), fr.p(u + 0.42, v, 0.15), fr.p(u - 0.42, v, 0.15)], c, 'vc')
    for s in (-1, 1):
        pts = [fr.p(u + s * 0.42, v + b, a) for a, b in q]
        B.poly('flat', pts if s < 0 else pts[::-1], c, 'vc')
    for k in range(3):
        caja(B, fr, u - 0.4, u + 0.4, v + 0.012 + k * 0.018, v + 0.02 + k * 0.018, 0.16 + k * 0.014, 0.171 + k * 0.014, (0.05, 0.05, 0.05, 0.6), caras='f')
    caja(B, fr, u + 0.25, u + 0.27, v + 0.05, v + 0.055, 0.2, 0.202, (0.2, 1.0, 0.3, 0.05), 'emit', 'f', 'nb')
    tubo(B, fr, [(u - 0.38, v + 0.27, 0.03), (u - 0.38, HC, 0.03)], 0.022, (0.7, 0.67, 0.58, 0.6), seg=6)


def diana(B, fr, u, v, rng):
    """Diana con su corona de corcho, la pizarra de tantos y un dardo que se quedó clavado."""
    caja(B, fr, u - 0.36, u + 0.36, v - 0.36, v + 0.36, 0.0, 0.02, (0.13, 0.085, 0.05, 0.95), caras='frltb')
    B.cylinder('flat', fr.p(u, v, 0.02), 0.235, 0.022, seg=24, color=(0.02, 0.02, 0.02, 0.6), mode='vc', axis=fr.W, caps=(False, False))
    a0, b0, a1, b1 = C.AI.uv('diana')
    n = 24
    pts = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
    B.quad_uv('estancias', [fr.p(u + 0.235 * a, v + 0.235 * b, 0.0425) for a, b in pts],
              [((a0 + a1) / 2 + (a1 - a0) / 2 * a * 0.99, (b0 + b1) / 2 + (b1 - b0) / 2 * b * 0.99) for a, b in pts], (1, 1, 1, 0.8), 'vc')
    for (p, q, d) in ((0.05, 0.03, 0.02), (-0.09, 0.1, -0.03)):
        tubo(B, fr, [(u + p, v + q, 0.043), (u + p + d, v + q + 0.012, 0.1)], 0.003, CROMO, 'steel', 5)
        tubo(B, fr, [(u + p + d, v + q + 0.012, 0.1), (u + p + d * 1.6, v + q + 0.02, 0.15)], 0.0045, (0.45, 0.04, 0.03, 0.3), seg=5)


def espejo(B, fr, u, v, rng, a=0.68, h=0.46):
    """Espejo publicitario pintado: el nombre de la casa y una parra alrededor, dentro de un marco dorado."""
    g = girado(fr, u, v, -0.006)
    P = [[g.p(-a + 2 * a * i / 5, -h + 2 * h * j / 4, 0.02) for j in range(5)] for i in range(6)]
    malla(B, 'steel', P, lambda i, j: (i * 0.27, j * 0.23), (0.62, 0.57, 0.49, 0.05), smooth=False)
    for (p, q, r, s) in ((-a - 0.07, a + 0.07, h, h + 0.07), (-a - 0.07, a + 0.07, -h - 0.07, -h), (-a - 0.07, -a, -h, h), (a, a + 0.07, -h, h)):
        caja(B, g, p, q, r, s, 0.0, 0.038, (0.13, 0.07, 0.035, 1.0), 'varnish', 'frltb')
    for (p, q, r, s) in ((-a, a, h - 0.012, h), (-a, a, -h, -h + 0.012), (-a, -a + 0.012, -h, h), (a - 0.012, a, -h, h)):
        caja(B, g, p, q, r, s, 0.02, 0.03, LATON, 'steel', 'frltb')
    uv = SG.rect_uv(SG.fascia_rect(3), 14)
    B.quad_uv('signs', [g.p(-0.5, -0.09, 0.0225), g.p(0.5, -0.09, 0.0225), g.p(0.5, 0.07, 0.0225), g.p(-0.5, 0.07, 0.0225)],
              [(uv[0], uv[1]), (uv[2], uv[1]), (uv[2], uv[3]), (uv[0], uv[3])], (1, 1, 1, 1), 'vc')
    pr = PAL.rng_for('espejo_parra')
    for s in (-1, 1):                                                                            # sarmientos que suben por los lados
        cam = [(s * (a - 0.05), -h + 0.05), (s * (a - 0.09), -0.15), (s * (a - 0.05), 0.1), (s * (a - 0.14), h - 0.12), (s * 0.3, h - 0.06), (s * 0.06, h - 0.1)]
        for (p, q) in zip(cam, cam[1:]):
            d = geo.v_norm((q[0] - p[0], q[1] - p[1], 0))
            nx, ny = -d[1] * 0.004, d[0] * 0.004
            B.quad_uv('flat', [g.p(p[0] - nx, p[1] - ny, 0.0215), g.p(q[0] - nx, q[1] - ny, 0.0215), g.p(q[0] + nx, q[1] + ny, 0.0215), g.p(p[0] + nx, p[1] + ny, 0.0215)],
                      [(0, 0), (1, 0), (1, 1), (0, 1)], (0.13, 0.08, 0.03, 0.4), 'vc')
        for (p, q) in zip(cam, cam[1:]):
            for t in (0.2, 0.65):
                x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                hoja(B, g, x + pr.uniform(-0.03, 0.03), y + pr.uniform(-0.03, 0.03), pr.uniform(0.045, 0.065), pr.uniform(0, 6.28), pr)
        for (x, y) in ((s * (a - 0.13), -0.25), (s * 0.42, h - 0.17)):
            for f in range(4):
                for k in range(4 - f):
                    cx, cy = x + (k - (3 - f) / 2) * 0.028, y - f * 0.025
                    B.quad_uv('flat', [g.p(cx + 0.0155 * math.cos(i * 1.0472), cy + 0.0155 * math.sin(i * 1.0472), 0.0235 + 0.0004 * f) for i in range(6)],
                              [(0, 0)] * 6, (0.17 * pr.uniform(0.7, 1.2), 0.02, 0.09 * pr.uniform(0.8, 1.2), 0.25), 'vc')


def hoja(B, g, x, y, r, a, rng):
    """Hoja de parra pintada: cinco lóbulos."""
    c = (0.05 * rng.uniform(0.8, 1.6), 0.17 * rng.uniform(0.8, 1.2), 0.035, 0.3)
    R = [1.0, 0.55, 0.88, 0.5, 0.75, 0.32, 0.3, 0.32, 0.75, 0.5, 0.88, 0.55]
    pts = [(x + r * k * math.cos(a + 2 * math.pi * i / 12), y + r * k * math.sin(a + 2 * math.pi * i / 12)) for i, k in enumerate(R)]
    for i in range(12):
        j = (i + 1) % 12
        B.quad_uv('flat', [g.p(x, y, 0.0225), g.p(*pts[i], 0.0225), g.p(*pts[j], 0.0225)], [(0, 0), (1, 0), (1, 1)], c, 'vc')


def rincon_tele(B, rng):
    """Tele plana en su brazo, en la esquina de la entrada, con el partido puesto."""
    S = Builder()
    f = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    a, h = 0.51, 0.30
    caja(S, f, -a, a, -h, h, -0.045, 0.0, (0.02, 0.02, 0.022, 0.25), caras='frltbk')
    caja(S, f, -0.25, 0.25, -0.2, 0.2, -0.075, -0.045, (0.02, 0.02, 0.022, 0.5), caras='rltbk')
    partido(S, f, a - 0.03, h - 0.03, rng)
    X, Y, Z = ejes(-0.72, 0.16)
    volcar(B, S, (-19.12, 2.78, -2.88), X, Y, Z)
    p = (-19.12 - Z[0] * 0.075, 2.78 - Z[1] * 0.075, -2.88 - Z[2] * 0.075)
    B.tube('enamel', [p, (-18.95, 2.84, -3.2), (-18.75, 2.86, -3.55), (-18.75, 2.86, -3.6)], 0.022, seg=6, color=(0.04, 0.04, 0.045, 0.6), mode='vc')
    w = C.marco((-18.75, 2.86, Z0), 0.0)
    caja(B, w, -0.09, 0.09, -0.16, 0.16, 0.0, 0.02, (0.04, 0.04, 0.045, 0.6), 'enamel', 'frltb')
    tubo(B, w, [(0.0, -0.1, 0.02), (0.03, -0.5, 0.012), (0.02, -1.0, 0.012), (0.03, -1.5, 0.014)], 0.005, (0.03, 0.03, 0.03, 0.5), seg=4)
    mecanismo(B, w, 'enchufe', 0.03, -1.52)


def partido(S, f, a, h, rng, k=0.0085):
    """Imagen de la tele: el partido en plano abierto, en polígonos emisivos apagados de color. Blancos contra granates y la banda de última hora."""
    def q(x0, y0, x1, y1, c, w, g=1.0, x2=None, x3=None):
        pts = [(x0, y0), (x1, y0), (x1 if x2 is None else x2, y1), (x0 if x3 is None else x3, y1)]
        m = sum(c) / 3
        S.quad_uv('emit', [f.p(x * a, y * h, w) for x, y in pts], [(0, 0), (1, 0), (1, 1), (0, 1)], (*(v * 0.75 + m * 0.25 for v in c), k * g), 'nb')
    q(-1, -1, 1, 1, (0.05, 0.05, 0.06), 0.001, 0.5)
    n = 12                                                                                       # césped segado a franjas, más oscuro al fondo
    for i in range(n):
        x0, x1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
        c = (0.105, 0.245, 0.075) if i % 2 else (0.125, 0.285, 0.09)
        q(x0, -1, x1, -0.35, c, 0.002, 1.0, x1 * 0.955, x0 * 0.955)
        q(x0 * 0.955, -0.35, x1 * 0.955, 0.46, tuple(v * 0.82 for v in c), 0.002, 1.0, x1 * 0.87, x0 * 0.87)
    q(-1, 0.46, 1, 1.0, (0.055, 0.06, 0.075), 0.0019, 0.9)                                          # grada a oscuras, moteada de público
    for i in range(70):
        x, y = rng.uniform(-0.99, 0.97), 0.57 + 0.41 * rng.random()
        s = rng.uniform(0.006, 0.013)
        q(x, y, x + s, y + s * 1.5, rng.choice([(0.35, 0.33, 0.3), (0.3, 0.1, 0.1), (0.12, 0.17, 0.34), (0.4, 0.32, 0.16), (0.2, 0.2, 0.22)]), 0.0025, rng.uniform(0.4, 0.9))
    for i in range(9):                                                                           # vallas
        q(-1 + i / 4.5, 0.46, -1 + (i + 1) / 4.5 - 0.006, 0.545, [(0.42, 0.4, 0.35), (0.09, 0.12, 0.24), (0.32, 0.27, 0.1)][(i * 7) % 3], 0.0025, 0.7)
    bl = (0.55, 0.6, 0.52)
    for (x0, y0, x1, y1, *r) in ((-0.86, 0.425, 0.86, 0.435), (0.0, -1, 0.008, 0.43), (0.55, -0.42, 0.56, 0.24, 0.525, 0.517), (0.518, 0.234, 0.9, 0.243), (0.552, -0.428, 0.985, -0.416)):
        q(x0, y0, x1, y1, bl, 0.003, 0.8, *r)
    for i in range(14):                                                                          # círculo central
        t0, t1 = i * math.pi / 7, (i + 1) * math.pi / 7
        S.quad_uv('emit', [f.p((0.004 + 0.17 * e_ * math.cos(t)) * a, (-0.14 + 0.2 * e_ * math.sin(t)) * h, 0.003) for t, e_ in ((t0, 0.965), (t0, 1.0), (t1, 1.0), (t1, 0.965))],
                  [(0, 0)] * 4, (*bl, k * 0.8), 'nb')
    for i in range(17):                                                                          # jugadores, pequeños y con su sombra
        x, y, t = rng.uniform(-0.75, 0.85), rng.uniform(-0.62, 0.36), i % 2
        e = 0.62 - 0.26 * (y + 1) / 1.4
        q(x - 0.045 * e, y - 0.012 * e, x + 0.012 * e, y + 0.012 * e, (0.03, 0.07, 0.025), 0.0032, 0.9)
        q(x - 0.012 * e, y, x - 0.002 * e, y + 0.09 * e, (0.24, 0.15, 0.1), 0.004)
        q(x + 0.003 * e, y + 0.012 * e, x + 0.013 * e, y + 0.09 * e, (0.24, 0.15, 0.1), 0.004)
        q(x - 0.016 * e, y + 0.08 * e, x + 0.016 * e, y + 0.135 * e, (0.06, 0.12, 0.3) if t else (0.45, 0.43, 0.4), 0.004)
        q(x - 0.018 * e, y + 0.13 * e, x + 0.018 * e, y + 0.24 * e, (0.55, 0.57, 0.54) if t else (0.3, 0.05, 0.07), 0.004)
        q(x - 0.009 * e, y + 0.245 * e, x + 0.009 * e, y + 0.29 * e, (0.22, 0.13, 0.09), 0.004)
    q(0.21, -0.12, 0.224, -0.10, (0.7, 0.7, 0.7), 0.005)
    q(-1, -1, 1, -0.79, (0.30, 0.03, 0.035), 0.005, 0.8)                                            # última hora
    q(-0.95, -0.95, -0.66, -0.84, (0.6, 0.6, 0.56), 0.006)
    x = -0.6
    while x < 0.9:
        t = rng.uniform(0.05, 0.16)
        q(x, -0.925, min(x + t, 0.95), -0.87, (0.6, 0.6, 0.56), 0.006, 0.9)
        x += t + 0.035
    q(-0.93, 0.8, -0.52, 0.91, (0.03, 0.05, 0.1), 0.004, 0.8)                                        # marcador
    q(-0.915, 0.82, -0.85, 0.89, (0.55, 0.57, 0.54), 0.005)
    q(-0.60, 0.82, -0.535, 0.89, (0.3, 0.05, 0.07), 0.005)
    for x0 in (-0.78, -0.69):
        q(x0, 0.825, x0 + 0.028, 0.885, bl, 0.005, 1.2)


def lunas_tragaperras(B, fr, d):
    """Bombillas de la cresta: casquetes de cristal cálidos, dos de siete fundidas."""
    for i in range(7):
        u, v = -0.25 + i * 0.0833, 1.6 + 0.05 * (1 - (i - 3) ** 2 / 9)
        apagada = i in (1, 5)
        c = (0.23, 0.20, 0.16, 0.2) if apagada else ((1.0, 0.58, 0.2, 0.0045) if i % 2 else (1.0, 0.36, 0.12, 0.0045))
        at = lambda j, r, w: fr.p(u + r * math.cos(j * math.pi / 5), v + r * math.sin(j * math.pi / 5), d - 0.01 + w)
        mat, mode = ('flat', 'vc') if apagada else ('emit', 'nb')
        malla(B, 'steel', [[at(j, 0.031, 0.0), at(j, 0.025, 0.008)] for j in range(11)], lambda a, b: (0, 0), CROMO)
        malla(B, mat, [[at(j, 0.024, 0.006), at(j, 0.014, 0.018)] for j in range(11)], lambda a, b: (0, 0), c, mode)
        B.poly(mat, [at(j, 0.0142, 0.018) for j in range(10)], c, mode)


def revistero(B, rng):
    """Bajo la tele: revistero de pared, el cuadro de la huerta y un paragüero."""
    w = C.marco((0.0, 0.0, Z0), 0.0)
    cuadro(B, w, 'cuadro_huerta', -20.15, 2.12, rng, 'madera')
    u = -20.15
    caja(B, w, u - 0.36, u + 0.36, 1.27, 1.36, 0.0, 0.02, NOGAL, 'varnish', 'frltb')
    for s in (-0.35, 0.35):
        caja(B, w, u + s - 0.012, u + s + 0.012, 1.12, 1.6, 0.0, 0.1, NOGAL, 'varnish', 'frltb')
    caja(B, w, u - 0.34, u + 0.34, 1.13, 1.15, 0.0, 0.1, NOGAL, 'varnish', 'ftb')
    for v in (1.24, 1.36):
        tubo(B, w, [(u - 0.35, v, 0.095), (u + 0.35, v, 0.095)], 0.007, LATON, 'steel', 6)
    X, Y, Z = (1, 0, 0), geo.v_norm((0, 1, -0.1)), geo.v_norm((0, 0.1, 1))
    R = Frame(w.p(u, 1.17, 0.0), X, Y, Z)
    for (i, du, dv, z_, g) in ((9, -0.13, 0.175, 0.035, 0.02), (12, 0.10, 0.18, 0.037, -0.03), (2, -0.22, 0.145, 0.052, 0.04), (3, 0.01, 0.142, 0.055, -0.02), (7, 0.225, 0.147, 0.058, 0.05)):
        C.portada(B, i, R, du, dv, z_, g)
    caja(B, w, u - 0.31, u + 0.31, 1.15, 1.17, 0.02, 0.08, PAPEL, caras='t')
    x, z = -18.72, Z0 + 0.3
    torno(B, 'enamel', (x, 0.0, z), [(0.11, 0), (0.12, 0.02), (0.12, 0.5), (0.128, 0.51), (0.11, 0.51), (0.11, 0.1)], 14, (0.05, 0.11, 0.08, 0.85))
    for (a, c) in ((0.4, (0.02, 0.02, 0.022, 0.6)), (2.5, (0.12, 0.02, 0.025, 0.6))):
        dx, dz = 0.09 * math.cos(a), 0.09 * math.sin(a)
        B.tube('flat', [(x - dx * 0.5, 0.12, z - dz * 0.5), (x + dx * 0.4, 0.5, z + dz * 0.4), (x + dx, 0.74, z + dz)], 0.02, seg=6, color=c, mode='vc')
        B.tube('varnish', [(x + dx, 0.74, z + dz), (x + dx * 1.2, 0.84, z + dz * 1.2), (x + dx * 1.6, 0.87, z + dz * 1.6), (x + dx * 1.9, 0.83, z + dz * 1.9)], 0.009, seg=5, color=ROBLE, mode='vc')


def pilares(B, rng):
    """Machones entre las puertas de la calle."""
    fr = C.marco((X1, 0.0, Z0), -math.pi / 2)                                                    # u = z + 3,6
    for (u, n, v) in ((3.92, 'aviso_precios', 1.72), (7.27, 'cartel_partido', 0)):
        if v:
            cartel(B, fr, n, u, v, rng)
    extintor(B, fr, 7.27, 0.95)
    placa(B, fr, 'extintor_placa', 7.27, 1.72)
    mecanismo(B, fr, 'interruptor', 3.93, 1.35)
    for u in (3.92, 7.27, 0.35, 10.85):
        a = 0.21 if u in (3.92, 7.27) else 0.35
        caja(B, fr, u - a, u + a, 1.2, 1.27, 0.0, 0.022, NOGAL, 'varnish', 'frltb')


def extintor(B, fr, u, v):
    p = fr.p(u, v, 0.1)
    torno(B, 'flat', p, [(0.066, 0), (0.075, 0.015), (0.075, 0.36), (0.055, 0.42), (0.022, 0.44), (0.022, 0.47)], 14, (0.42, 0.018, 0.015, 0.22))
    caja(B, fr, u - 0.012, u + 0.012, v + 0.47, v + 0.5, 0.08, 0.17, NEGRO)
    tubo(B, fr, [(u, v + 0.46, 0.12), (u + 0.06, v + 0.45, 0.16), (u + 0.08, v + 0.3, 0.15), (u + 0.075, v + 0.12, 0.14)], 0.009, NEGRO, seg=6)
    B.cylinder('flat', (p[0], p[1] + 0.12, p[2]), 0.0757, 0.14, seg=14, color=(0.7, 0.69, 0.63, 0.5), mode='vc', caps=(False, False))
    caja(B, fr, u - 0.02, u + 0.02, v + 0.3, v + 0.34, 0.0, 0.03, NEGRO)


# ------------------------------------------------------------------------------------------ sala: mesas y suelo
def silla(B, p, yaw, rng, dr):
    """Silla de bar: bastidor de tubo pintado con roces, asiento y respaldo de tablas barnizadas. Frente = +Z. Se atraviesa a propósito, como las
    de la terraza: con colisión, media sala serían enganches."""
    F = PR.pframe(p, yaw)
    v, tono_ = rng.random(), rng.choice(range(3))
    fc = PR.ENAMEL_C[0] if v < 0.6 else PR.ENAMEL_C[1 + int(v * 10) % 2]
    fc = (*fc, dr.uniform(0.45, 0.95))
    wc = PAL.rgba(PAL.jitter(PR.WOOD_TONES[tono_], dr, 0.08), 1.0)
    r, ys = 0.012, 0.45
    for x in (-0.19, 0.19):
        PR.ltube(B, 'enamel', F, [(x * 1.03, 0.0, 0.2), (x, ys - 0.02, 0.18)], r, color=fc, seg=6)
        PR.ltube(B, 'enamel', F, [(x * 1.03, 0.0, -0.22), (x, ys - 0.02, -0.18), (x * 0.97, 0.9, -0.25)], r, color=fc, seg=6)
        PR.lcyl(B, 'enamel', F, x * 0.97, 0.9, -0.25, r, 0.004, color=fc, seg=6)
        for z in (0.2, -0.22):
            PR.lcyl(B, 'plastic', F, x * 1.03, 0.0, z, 0.0145, 0.014, color=(0.04, 0.04, 0.04, 0.6), seg=6)
        PR.ltube(B, 'enamel', F, [(x, 0.17, 0.19), (x, 0.17, -0.2)], r * 0.8, color=fc, seg=5)
    for (y, z, q) in ((ys - 0.02, 0.18, 6), (ys - 0.02, -0.18, 6), (0.24, -0.2, 5)):
        PR.ltube(B, 'enamel', F, [(-0.19, y, z), (0.19, y, z)], r, color=fc, seg=q)
    # asiento con el canto delantero redondo y la veta de delante atrás; las tablas del respaldo, inclinadas con los montantes
    B.box_frame('varnish', F, -0.205, 0.205, ys - 0.008, ys + 0.014, -0.2, 0.17, wc, 'vc', faces='krltb')
    B.cylinder('varnish', F.p(-0.205, ys + 0.003, 0.17), 0.011, 0.41, seg=8, color=wc, mode='vc', caps=(True, True), axis=F.U)
    for (y, h) in ((0.655, 0.065), (0.80, 0.095)):
        tabla_curva(B, F, y, h, -0.161 - (y - 0.43) * 0.149, 0.41, -0.026, wc)


def silla_caida(B, p, yaw, rng, lado=1):
    """Silla volcada de lado."""
    S = Builder()
    silla(S, (0, 0, 0), 0.0, rng, rng)
    y = (math.cos(yaw), 0.05, math.sin(yaw))
    y = geo.v_norm(y)
    x = geo.v_norm(geo.v_sub((0, lado, 0), geo.v_mul(y, geo.v_dot((0, lado, 0), y))))
    volcar(B, S, (p[0], p[1] + 0.213, p[2]), x, y, geo.v_cross(x, y))


SILLAS = []                                                                                 # sitios de las sillas en pie (para sus sombras)


def mesas(B, rng):
    Y = 0.75
    SILLAS.clear()
    sitios = [(-28.55, 3.25, (0.4, 2.2, 4.4)), (-25.35, 3.05, (0.2, 1.9, 5.0)), (-22.2, 3.3, (0.9, 2.7, 4.6)),
              (-27.35, 6.42, (2.6, 3.7)), (-24.95, 6.45, (2.5, 3.8)), (-22.75, 6.4, (3.05,))]
    for k, (x, z, angs) in enumerate(sitios):
        dr = PAL.rng_for('bar_mesa', k)
        PR.bar_table_set(B, (x, 0.0, z), dr.uniform(0, 6.28), dr, chairs=0)
        for a in angs:
            r = dr.uniform(0.56, 0.86)
            silla(B, (x + math.sin(a) * r, 0.0, z + math.cos(a) * r), a + math.pi + dr.uniform(-0.45, 0.45), dr, dr)
            SILLAS.append((x + math.sin(a) * r, z + math.cos(a) * r))
        # encima: servilletero en todas y lo que tomaban
        q = lambda a, d: (x + d * math.cos(a), Y, z + d * math.sin(a))
        b = dr.uniform(0, 6.28)
        servilletero(B, q(b, 0.05), dr.uniform(0, 3), dr)
        if k % 2 == 0:
            palillero(B, q(b + 1.0, 0.12), dr)
        if k in (0, 3):
            for i in range(3):
                cana(B, q(b + 1.4 + i * 1.7, dr.uniform(0.18, 0.27)), dr)
            plato(B, q(b + 2.6, 0.2), 0.085, dr, 'aceitunas')
            plato(B, q(b + 4.6, 0.24), 0.08, dr, 'migas')
        elif k in (1, 5):
            for i in range(2):
                PR.cup_on_saucer(B, q(b + 1.6 + i * 2.4, 0.22), dr, coffee=i == 0)
            vaso(B, q(b + 2.8, 0.2), dr, 0.12, 0.033, AGUA, 0.4)
            periodico(B, q(b + 5.0, 0.17), dr.uniform(0, 6.28), dr)
        else:
            vaso(B, q(b + 1.7, 0.22), dr, 0.1, 0.035, VINO, 0.4)
            vaso(B, q(b + 3.0, 0.24), dr, 0.14, 0.034, REFRESCO, 0.5)
            botellin(B, q(b + 3.5, 0.22), (0.18, 0.08, 0.02))
            plato(B, q(b + 4.6, 0.2), 0.1, dr, 'bravas' if k == 2 else 'tortilla')
        for _ in range(2):
            arrugado(B, q(dr.uniform(0, 6.28), dr.uniform(0.1, 0.3)), 0.035, dr)
    # salieron corriendo: silla y taburete por el suelo, un vaso roto y el periódico pisado
    silla_caida(B, (-23.55, 0.0, 1.75), 0.5, rng)
    silla_caida(B, (-26.55, 0.0, 4.55), 2.5, rng, -1)
    periodico(B, (-24.1, 0.0, 4.6), 0.7, rng, doblado=False)
    for _ in range(9):
        a, d = rng.uniform(0, 6.28), rng.uniform(0.02, 0.22)
        x, z, t, g = -26.0 + d * math.cos(a), 2.05 + d * math.sin(a), rng.uniform(0.008, 0.02), rng.uniform(0, 6)
        B.poly('flat', [(x + t * math.cos(g + i * 2.1), 0.004 + 0.004 * i, z - t * math.sin(g + i * 2.1)) for i in range(3)], (0.42, 0.48, 0.46, 0.06), 'vc')
    for i in range(46):                                                                          # servilletas: casi todas al pie de la barra
        if i < 30:
            p = (rng.uniform(CX0 + 0.2, CX1 - 0.1), 0.0, CZ1 + 0.1 + abs(rng.gauss(0.0, 0.42)))
        else:
            sx, sz, _ = rng.choice(sitios)
            p = (sx + rng.gauss(0, 0.45), 0.0, sz + rng.gauss(0, 0.4))
        arrugado(B, p, rng.uniform(0.03, 0.06), rng)
    for i in range(7):                                                                          # colillas no; palillos y huesos de aceituna sí
        p = (rng.uniform(CX0 + 0.5, CX1 - 0.5), 0.0, CZ1 + rng.uniform(0.1, 0.4))
        bola(B, p, 0.008, (0.3, 0.2, 0.1, 0.7), 4)
    B.wear.append(dict(t='wet', p=(-26.0, 2.05), y=0.0, r=(0.34, 0.24), yaw=0.8, k=0.7, s=4211))
    B.wear.append(dict(t='dirt', p=(-25.4, -0.45), y=0.0, r=(4.7, 0.7), yaw=0.0, k=0.45, s=1187))
    B.wear.append(dict(t='dirt', p=(-31.5, 1.7), y=0.0, r=(1.6, 0.8), yaw=0.0, k=0.4, s=733))
    B.wear.append(dict(t='dirt', p=(-19.0, 1.9), y=0.0, r=(0.9, 1.5), yaw=0.0, k=0.45, s=5501))


def toneles(B, rng):
    """Toneles de pie como mesas altas junto a las puertas: cobertura baja al entrar."""
    for k, (x, z) in enumerate(((-20.1, 0.33), (-19.7, 3.68))):
        dr = PAL.rng_for('bar_tonel', k)
        if PR.kit_has(B, 'barrel_wine_01'):
            sx, sy, sz = PR.kit_size(B, 'barrel_wine_01')
            e = 0.98 / sy
            B.kitprop('barrel_wine_01', (x, 0.0, z), dr.uniform(0, 6.28), round(e, 3))
            h = 0.98
        else:
            h = 0.98
            tonel(B, (x, 0.0, z), dr.uniform(0, 6.28), 0.34, h)
            ST.cbox(B, x - 0.29, 0.0, z - 0.29, x + 0.29, h, z + 0.29, 'wood', shoot=True)
        B.cylinder('varnish', (x, h, z), 0.4, 0.035, seg=26, color=ROBLE, mode='vc', caps=(True, True))
        t = h + 0.035
        servilletero(B, (x + 0.1, t, z - 0.12), dr.uniform(0, 3), dr)
        cana(B, (x - 0.16, t, z + 0.1), dr)
        cana(B, (x + 0.05, t, z + 0.2), dr)
        plato(B, (x - 0.06, t, z - 0.06), 0.085, dr, 'aceitunas' if k else 'bravas')
        if k == 0:
            botellin(B, (x + 0.24, t, z + 0.04), (0.18, 0.08, 0.02))
        for i in range(2):
            arrugado(B, (x + dr.uniform(-0.25, 0.25), t, z + dr.uniform(-0.25, 0.25)), 0.035, dr)


# ------------------------------------------------------------------------------------------ trastienda
def lata(B, p, celda, k, n, r, h, yaw=0.0, seg=8):
    """Lata o bote con su trozo de la tira impresa en la mitad de delante."""
    x, y, z = p
    B.cylinder('flat', p, r, h, seg=seg, color=(0.3, 0.05, 0.04, 0.4) if celda == 'botes' else (0.45, 0.45, 0.45, 0.35), mode='vc', caps=(False, True))
    q = 0.09 if celda == 'botes' else 0.035
    a0, b0, a1, b1 = C.AI.uv(celda, (k + q) / n, 0.01, (k + 1 - q) / n, 0.99)
    m = 5
    P = []
    for i in range(m + 1):
        g = yaw + (i / m - 0.5) * 2.9
        P.append([(x + (r + 0.0015) * math.sin(g), y + (0.02 + 0.96 * j) * h, z + (r + 0.0015) * math.cos(g)) for j in range(2)])
    malla(B, 'estancias', P, lambda i, j: (a0 + (a1 - a0) * i / m, b0 + (b1 - b0) * j), (1, 1, 1, 0.35))


def saco(B, fr, celda, a=0.45, h=0.62, g=0.17, tinte=(1, 1, 1), rng=None):
    """Saco lleno en el plano del marco (centro abajo en el origen): dos caras abombadas."""
    u0, v0, u1, v1 = C.AI.uv(celda)
    n, m = 6, 7
    arr = [[rng.uniform(-0.009, 0.009) for _ in range(m + 1)] for _ in range(n + 1)]
    for s in (1, -1):
        P = []
        for i in range(n + 1):
            x = i / n
            fila = []
            for j in range(m + 1):
                y = j / m
                bul = (max(0.0, 1 - (2 * x - 1) ** 4)) ** 0.5 * (max(0.0, 1 - (2 * y - 1) ** 6)) ** 0.5
                cx = 1 - 0.1 * abs(2 * y - 1) ** 3
                fila.append(fr.p((x - 0.5) * a * cx, y * h, s * (0.004 + (g / 2) * bul + arr[i][j] * bul)))
            P.append(fila)
        malla(B, 'estancias', P, lambda i, j: (u0 + (u1 - u0) * (i / n if s > 0 else 1 - i / n), v0 + (v1 - v0) * j / m), (*tinte, 0.95), reves=s < 0)


def garrafa(B, p, yaw, c, r=0.085, h=0.31, aceite=True):
    torno(B, 'flat', p, [(r * 0.95, 0), (r, 0.02), (r, h * 0.62), (r * 0.62, h * 0.8), (0.025, h * 0.9), (0.022, h)], 9, (*c, 0.25), yaw)
    B.cylinder('flat', (p[0], p[1] + h, p[2]), 0.024, 0.02, seg=8, color=(0.45, 0.03, 0.03, 0.4), mode='vc')
    if not aceite:
        B.cylinder('flat', (p[0], p[1] + h * 0.18, p[2]), r + 0.002, h * 0.34, seg=9, color=(0.72, 0.6, 0.1, 0.5), mode='vc', caps=(False, False))
        return
    a0, b0, a1, b1 = C.AI.uv('garrafa')
    P = [[(p[0] + (r + 0.002) * math.sin(yaw + (i / 5 - 0.5) * 2.0), p[1] + h * (0.1 + 0.5 * j), p[2] + (r + 0.002) * math.cos(yaw + (i / 5 - 0.5) * 2.0)) for j in range(2)] for i in range(6)]
    malla(B, 'estancias', P, lambda i, j: (a0 + (a1 - a0) * i / 5, b0 + (b1 - b0) * j), (1, 1, 1, 0.4))


def barril(B, p, yaw, rng, r=0.2, h=0.58):
    """Barril de cerveza de acero mate: cilindro recto con dos nervios, faldones con asas, válvula y pegatina."""
    k = rng.uniform(0.9, 1.05)
    c = (0.66 * k, 0.65 * k, 0.64 * k, 0.5)
    torno(B, 'steel', p, [(r * 0.94, 0), (r * 0.985, 0.014), (r * 0.985, 0.155), (r * 1.03, 0.172), (r * 0.985, 0.19), (r * 0.985, h - 0.19), (r * 1.03, h - 0.172), (r * 0.985, h - 0.155),
                           (r * 0.985, h - 0.012), (r * 0.955, h), (r * 0.915, h), (r * 0.9, h - 0.06), (r * 0.5, h - 0.045)], 18, c, yaw)
    torno(B, 'flat', (p[0], p[1] + h - 0.05, p[2]), [(0.036, 0), (0.036, 0.022), (0.02, 0.03)], 8, (0.03, 0.12, 0.3, 0.4))
    at = lambda a, q, v: (p[0] - q * math.sin(a), p[1] + v, p[2] - q * math.cos(a))
    for s in (0.0, math.pi):                                                                      # huecos de las asas
        malla(B, 'flat', [[at(yaw + s - 0.32 + 0.16 * i, r * 0.99, v) for v in (h - 0.075, h - 0.04)] for i in range(5)], lambda i, j: (0, 0), (0.02, 0.02, 0.02, 0.8))
    a0, b0, a1, b1 = C.AI.uv('bidon')
    malla(B, 'estancias', [[at(yaw + 1.2 + 0.7 * i / 4, r * 0.992, v) for v in (0.25, 0.335)] for i in range(5)],
          lambda i, j: (a0 + (a1 - a0) * i / 4, b0 + (b1 - b0) * j), (1.0, 0.95, 0.85, 0.5))


def cajas_botellines(B, x, z, yaw, rng):
    """props.crate_stack con la caja de colisión a su medida (la suya sobresale 18 cm) y que para las balas: van llenas de vidrio."""
    est = rng.getstate()
    n = rng.randint(2, 4)
    rng.setstate(est)
    k = len(B.colliders)
    PR.crate_stack(B, (x, 0.0, z), yaw, rng)
    del B.colliders[k:]
    F = PR.pframe((x, 0.0, z), yaw)
    PR.col_local(B, F, yaw, -0.62, 0.62, 0.0, 0.32, -0.22, 0.22, 'plastic', shoot=True)
    if n > 2:
        PR.col_local(B, F, yaw, -0.62, 0.0 if n == 3 else 0.62, 0.32, 0.645, -0.22, 0.22, 'plastic', shoot=True)


def estanteria(B, p, yaw, L, rng, H=2.02, D=0.42, niveles=(0.12, 0.62, 1.1, 1.56), que=()):
    """Estantería de ángulo ranurado con género por balda."""
    fr = C.marco(p, yaw)
    c = (0.2, 0.25, 0.24, 0.75)
    for u in (-L / 2, L / 2):
        for w in (0.02, D):
            s = 1 if u < 0 else -1
            caja(B, fr, min(u, u + s * 0.035), max(u, u + s * 0.035), 0.0, H, w - 0.035 if w > 0.1 else w, w if w > 0.1 else w + 0.035, c, 'enamel', 'frlk')
    for y in (*niveles, H - 0.05):
        caja(B, fr, -L / 2, L / 2, y - 0.03, y, 0.02, D, (0.32, 0.35, 0.34, 0.7), 'enamel', 'ftbrl')
    for (y, g) in zip((*niveles, H - 0.05), que):
        u = -L / 2 + 0.05
        fin = L / 2 - 0.05
        if g in ('latas_a', 'latas_b', 'botes'):
            r, h, n = {'latas_a': (0.05, 0.12, 8), 'latas_b': (0.056, 0.135, 8), 'botes': (0.045, 0.135, 8)}[g]
            i = 0
            while u + 2 * r < fin:
                if rng.random() < 0.9:
                    lata(B, fr.p(u + r, y, D - 0.08 - rng.uniform(0, 0.02)), g, (i * 3 + 1) % n, n, r, h, yaw + rng.uniform(-0.3, 0.3))
                    if g == 'latas_a' and rng.random() < 0.45:
                        lata(B, fr.p(u + r, y + h, D - 0.085), g, (i * 5 + 2) % n, n, r, h, yaw + rng.uniform(-0.3, 0.3))
                u += 2 * r + rng.uniform(0.004, 0.02)
                i += 1
        elif g == 'carton':
            while u + 0.36 < fin:
                w, h = rng.uniform(0.34, 0.5), rng.uniform(0.24, 0.38)
                if u + w > fin:
                    break
                C.carton(B, C.marco(fr.p(u + w / 2, y, D - 0.2), yaw + rng.uniform(-0.07, 0.07)), w, h, 0.34, rng.choice(['carton_a', 'carton_b']), rng.random() < 0.45 and u < 0.1 - L / 2 + 0.55 * (y > 1.0), C.tinte_carton(rng))
                u += w + rng.uniform(0.02, 0.08)
        elif g == 'garrafa':
            while u + 0.18 < fin:
                garrafa(B, fr.p(u + 0.09, y, D - 0.12), yaw + rng.uniform(-0.3, 0.3), rng.choice([(0.5, 0.40, 0.07), (0.44, 0.37, 0.05), (0.38, 0.33, 0.04)]))
                u += rng.uniform(0.18, 0.25)
        elif g == 'botellas':
            while u + 0.1 < fin:
                ST.bar_bottle(B, fr.p(u + 0.04, y, D - 0.09), ST.make_brand(rng), yaw + rng.uniform(-0.5, 0.5), rng)
                u += rng.uniform(0.12, 0.24)
    q = [fr.p(-L / 2, 0, 0.0), fr.p(L / 2, 0, D)]
    ST.cbox(B, min(q[0][0], q[1][0]), 0.0, min(q[0][2], q[1][2]), max(q[0][0], q[1][0]), H, max(q[0][2], q[1][2]), 'metal', shoot=True)


def futbolin(B, x, z, yaw, rng):
    """Futbolín de bar: mueble de madera, campo impreso, ocho barras y veintidós jugadores."""
    fr = C.marco((x, 0.0, z), yaw)                                                               # u: largo del campo
    a, d, y0, y1 = 0.72, 0.40, 0.60, 0.90
    for (p, q, r, s) in ((-a, a, d - 0.035, d), (-a, a, -d, -d + 0.035), (-a, -a + 0.05, -d + 0.035, d - 0.035), (a - 0.05, a, -d + 0.035, d - 0.035)):
        caja(B, fr, p, q, y0, y1, r, s, NOGAL, 'varnish', 'frltbk')
    caja(B, fr, -a, a, y0, y0 + 0.01, -d, d, WENGUE, 'varnish', 'b')
    for s in (0, 1):                                                                             # campo (dos trozos: luz por vértice)
        u0, v0, u1, v1 = C.AI.uv('futbolin', s / 2, 0, (s + 1) / 2, 1)
        p, q = -0.67 + 0.67 * s, -0.67 + 0.67 * (s + 1)
        B.quad_uv('estancias', [fr.p(p, 0.755, d - 0.035), fr.p(q, 0.755, d - 0.035), fr.p(q, 0.755, -d + 0.035), fr.p(p, 0.755, -d + 0.035)],
                  [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (1, 1, 1, 0.3), 'vc')
    for s in (-1, 1):                                                                            # porterías y patas
        g = C.marco(fr.p(s * (a - 0.05), 0.755, 0), yaw + (-math.pi / 2 if s > 0 else math.pi / 2))
        caja(B, g, -0.11, 0.11, 0.0, 0.075, 0.0, 0.002, (0.015, 0.015, 0.015, 0.8), caras='f')
        for w in (-1, 1):
            c0, c1 = fr.p(s * (a - 0.07), 0.6, w * (d - 0.06)), fr.p(s * (a - 0.02), 0.0, w * (d + 0.01))
            B.tube('varnish', [c1, c0], 0.04, seg=4, color=NOGAL, mode='vc', smooth=False)
            B.cylinder('flat', (c1[0], 0.0, c1[2]), 0.05, 0.03, seg=8, color=NEGRO, mode='vc')
    barras = [(-0.56, 0, 1), (-0.4, 0, 2), (-0.24, 1, 3), (-0.08, 0, 5), (0.08, 1, 5), (0.24, 0, 3), (0.4, 1, 2), (0.56, 1, 1)]
    yb = 0.858
    for (u, eq, n) in barras:
        lado = 1 if eq else -1
        corr = rng.uniform(-0.06, 0.06)
        tubo(B, fr, [(u, yb, -d - 0.16 + corr - (0.12 if lado < 0 else 0)), (u, yb, d + 0.16 + corr + (0.12 if lado > 0 else 0))], 0.0075, CROMO, 'steel', 7)
        e = lado * (d + 0.24) + corr
        B.cylinder('flat', fr.p(u, yb, e - lado * 0.055), 0.0165, 0.11, seg=8, color=NEGRO, mode='vc', axis=tuple(lado * k for k in fr.W), caps=(False, True))
        giro = rng.uniform(-0.5, 0.5)
        col = (0.42, 0.03, 0.035, 0.3) if eq else (0.72, 0.72, 0.68, 0.3)
        for i in range(n):
            w = corr + (i - (n - 1) / 2) * (0.62 / max(n, 2.6))
            Vj = geo.v_norm(tuple(fr.V[k] * math.cos(giro) + fr.U[k] * math.sin(giro) for k in range(3)))
            j = Frame(fr.p(u, yb, w), fr.W, Vj, geo.v_cross(fr.W, Vj))
            caja(B, j, -0.02, 0.02, -0.03, 0.035, -0.011, 0.011, col, caras='frltk')
            caja(B, j, -0.016, 0.016, -0.092, -0.03, -0.008, 0.008, (0.05, 0.08, 0.2, 0.3) if eq else (0.03, 0.03, 0.03, 0.3), caras='frlkb')
            torno(B, 'flat', geo.v_add(j.O, geo.v_mul(Vj, 0.034)), [(0.008, 0), (0.0135, 0.012), (0.007, 0.026)], 6, (0.42, 0.24, 0.14, 0.4))
    bola(B, fr.p(0.17, 0.756, 0.09), 0.015, (0.8, 0.78, 0.7, 0.3), 8)
    caja(B, fr, -0.1, 0.1, 0.66, 0.8, d, d + 0.018, (0.5, 0.5, 0.51, 0.3), 'steel', 'frltb')                  # monedero
    caja(B, fr, -0.008, 0.008, 0.72, 0.77, d + 0.018, d + 0.02, NEGRO, caras='f')
    for s in (-1, 1):                                                                            # tanteador de cuentas
        tubo(B, fr, [(s * (a - 0.02), 0.94, -0.13), (s * (a - 0.02), 0.94, 0.13)], 0.003, CROMO, 'steel', 4)
        for i in range(6):
            w = -0.11 + i * 0.026 + (0.07 if i > 2 + s else 0)
            tubo(B, fr, [(s * (a - 0.02), 0.94, w), (s * (a - 0.02), 0.94, w + 0.021)], 0.011, (0.5, 0.05, 0.04, 0.3) if s > 0 else (0.7, 0.68, 0.6, 0.3), seg=6)
        for w in (-0.13, 0.13):
            caja(B, fr, s * (a - 0.02) - 0.006, s * (a - 0.02) + 0.006, 0.9, 0.95, w - 0.005, w + 0.005, NEGRO)
    PR.col_local(B, fr, yaw, -a, a, 0.0, 0.92, -d, d, 'wood', shoot=True)


def fregadero(B, rng):
    """Pila de acero bajo la ventana de la calle, con cacharros a medio fregar."""
    fr = C.marco((TX0, 0.0, 5.2), math.pi / 2)                                                   # u = 5,2 − z
    a, d, h = 0.75, 0.58, 0.88
    for u in (-a + 0.03, a - 0.03):
        for w in (0.05, d - 0.04):
            caja(B, fr, u - 0.02, u + 0.02, 0.0, h - 0.04, w - 0.02, w + 0.02, ACERO, 'steel', 'frlk')
    caja(B, fr, -a, a, 0.2, 0.23, 0.02, d - 0.02, (0.45, 0.45, 0.46, 0.35), 'steel', 'ftb')
    p0, p1, w0, w1 = -0.62, -0.05, 0.1, d - 0.07                                                   # hueco de la pila
    for (u0, u1, q0, q1) in ((-a, p0, 0.0, d), (p1, a, 0.0, d), (p0, p1, 0.0, w0), (p0, p1, w1, d)):
        caja(B, fr, u0, u1, h - 0.04, h, q0, q1, ACERO, 'steel', 'tb')
    caja(B, fr, -a, a, h - 0.04, h, 0.0, d, ACERO, 'steel', 'frl')
    c = (0.42, 0.42, 0.43, 0.3)
    B.poly('steel', [fr.p(p0, h - 0.25, w1), fr.p(p1, h - 0.25, w1), fr.p(p1, h - 0.25, w0), fr.p(p0, h - 0.25, w0)], c, 'vc')
    for q in ([(p0, w0), (p1, w0)], [(p1, w0), (p1, w1)], [(p1, w1), (p0, w1)], [(p0, w1), (p0, w0)]):
        (ua, wa), (ub, wb) = q
        B.poly('steel', [fr.p(ua, h - 0.25, wa), fr.p(ub, h - 0.25, wb), fr.p(ub, h - 0.001, wb), fr.p(ua, h - 0.001, wa)], c, 'vc')
    caja(B, fr, p0, p1, h - 0.26, h - 0.035, w0, w1, c, 'steel', 'frlb')
    # agua turbia con espuma, grifo y desagüe
    B.poly('flat', [fr.p(p0, h - 0.13, w1), fr.p(p1, h - 0.13, w1), fr.p(p1, h - 0.13, w0), fr.p(p0, h - 0.13, w0)], (0.34, 0.33, 0.28, 0.08), 'vc')
    tubo(B, fr, [(-0.33, h, 0.05), (-0.33, h + 0.27, 0.05), (-0.33, h + 0.3, 0.12), (-0.33, h + 0.2, 0.2)], 0.013, CROMO, 'steel', 7)
    for s in (-0.09, 0.09):
        B.cylinder('steel', fr.p(-0.33 + s, h, 0.05), 0.017, 0.05, seg=8, color=CROMO, mode='vc')
    tubo(B, fr, [(-0.33, h - 0.25, 0.28), (-0.33, 0.35, 0.28), (-0.33, 0.3, 0.2), (-0.33, 0.3, 0.0)], 0.022, (0.55, 0.55, 0.52, 0.5), seg=7)
    # escurridor: ollas, platos y sartén
    olla(B, fr.p(0.2, h, 0.3), 0.15, 0.2, rng)
    olla(B, fr.p(0.2, h + 0.2, 0.3), 0.12, 0.13, rng)
    prof = []
    for q in range(4):
        prof += [(0.07, 0.025 * q), (0.12, 0.025 * (q + 1) - 0.005)]
    torno(B, 'flat', fr.p(0.55, h, 0.22), prof, 20, LOZA)
    for i in range(3):
        disco = girado(C.marco(fr.p(-0.45 + 0.09 * i, h - 0.17, 0.3), math.pi / 2 + 1.3 + 0.1 * i), 0, 0.1, 0.0)
        B.cylinder('flat', disco.p(0, 0, 0), 0.11, 0.012, seg=20, color=LOZA, mode='vc', axis=disco.W, caps=(True, True))
    torno(B, 'flat', fr.p(0.62, h, 0.45), [(0.03, 0), (0.032, 0.12), (0.012, 0.16), (0.012, 0.19)], 8, (0.1, 0.35, 0.12, 0.25))
    bayeta(B, fr.p(0.42, h + 0.002, 0.5), 0.16, (0.6, 0.5, 0.1, 0.95), rng)
    olla(B, fr.p(-0.35, 0.23, 0.3), 0.19, 0.24, rng)
    garrafa(B, fr.p(0.1, 0.23, 0.35), math.pi / 2, (0.07, 0.2, 0.42), aceite=False)
    garrafa(B, fr.p(0.34, 0.23, 0.33), math.pi / 2 + 0.3, (0.55, 0.55, 0.5), aceite=False)
    PR.col_local(B, fr, math.pi / 2, -a, a, 0.0, h, 0.0, d, 'metal', shoot=True)
    # termo y tubos de cobre
    x, z = TX0 + 0.25, 6.75
    torno(B, 'flat', (x, 1.65, z), [(0.06, 0), (0.2, 0.03), (0.225, 0.08), (0.225, 0.72), (0.2, 0.77), (0.05, 0.8)], 18, BLANCO)
    B.cylinder('flat', (x + 0.225, 1.78, z), 0.03, 0.008, seg=10, color=NEGRO, mode='vc', axis=(1, 0, 0))
    cu = (0.72, 0.36, 0.2, 0.3)
    f0 = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    tubo(B, f0, [(x - 0.06, 1.67, z), (x - 0.06, 1.4, z), (TX0 + 0.03, 1.36, z), (TX0 + 0.03, 1.36, 6.05), (TX0 + 0.03, 0.75, 6.0), (TX0 + 0.03, 0.75, 5.44)], 0.011, cu, 'steel', 6)
    tubo(B, f0, [(x + 0.06, 1.67, z), (x + 0.06, 1.33, z), (TX0 + 0.03, 1.29, z), (TX0 + 0.03, 1.29, 6.1), (TX0 + 0.03, 0.7, 6.05), (TX0 + 0.03, 0.7, 5.62)], 0.011, cu, 'steel', 6)
    tubo(B, f0, [(TX0 + 0.04, 1.29, 6.9), (TX0 + 0.04, 1.29, 7.55), (TX0 + 0.04, 3.55, 7.55), (TX0 + 0.04, 3.55, -3.55)], 0.013, cu, 'steel', 6)
    tubo(B, f0, [(TX0 + 0.09, HC, 7.5), (TX0 + 0.09, 0.0, 7.5)], 0.055, (0.55, 0.54, 0.5, 0.5), seg=10)                    # bajante de PVC
    for y in (0.9, 2.3):
        B.cylinder('flat', (TX0 + 0.09, y, 7.5), 0.064, 0.05, seg=10, color=(0.5, 0.49, 0.45, 0.5), mode='vc', caps=(True, True))


def olla(B, p, r, h, rng, c=(0.6, 0.6, 0.61, 0.28)):
    torno(B, 'steel', p, [(r * 0.94, 0), (r, 0.015), (r, h - 0.01), (r * 1.03, h), (r * 0.97, h), (r * 0.95, 0.02), (r * 0.5, 0.012)], 14, c)
    fr = C.marco(p, rng.uniform(0, 3))
    for s in (-1, 1):
        tubo(B, fr, [(s * r, h * 0.75, -0.04), (s * (r + 0.035), h * 0.78, -0.03), (s * (r + 0.035), h * 0.78, 0.03), (s * r, h * 0.75, 0.04)], 0.006, c, 'steel', 5)


def arcon(B, rng):
    """Arcón congelador, con la esquina roñosa y cajas encima."""
    fr = C.marco((TX1, 0.0, -1.55), -math.pi / 2)                                                 # u = z + 1,55
    a, d, h = 0.68, 0.66, 0.84
    caja(B, fr, -a + 0.03, a - 0.03, 0.0, 0.05, 0.05, d - 0.05, (0.02, 0.02, 0.02, 0.6), caras='frl')
    caja(B, fr, -a, a, 0.05, h, 0.03, d, BLANCO, caras='frl')
    caja(B, fr, -a, a, h + 0.008, h + 0.07, 0.03, d + 0.012, BLANCO, caras='frltb')
    caja(B, fr, -a, a, h, h + 0.008, 0.04, d - 0.01, (0.1, 0.1, 0.1, 0.6), caras='frl')
    caja(B, fr, -0.09, 0.09, h + 0.015, h + 0.045, d + 0.012, d + 0.035, (0.3, 0.3, 0.32, 0.4), caras='frltb')
    for i in range(6):
        caja(B, fr, a - 0.24, a - 0.05, 0.12 + i * 0.028, 0.133 + i * 0.028, d, d + 0.001, (0.05, 0.05, 0.05, 0.6), caras='f')
    caja(B, fr, -a + 0.06, -a + 0.2, 0.72, 0.76, d, d + 0.004, (0.1, 0.18, 0.4, 0.3), caras='frltb')
    C.carton(B, C.marco(fr.p(-0.35, h + 0.07, 0.33), -math.pi / 2 + 0.12), 0.46, 0.3, 0.35, 'carton_b', 1, (0.86, 0.84, 0.8))
    C.carton(B, C.marco(fr.p(-0.33, h + 0.37, 0.3), -math.pi / 2 - 0.2), 0.4, 0.22, 0.32, 'carton_a', 0)
    C.lamina(B, 'papel_cuadros', girado(fr, 0.2, 0.52, 0.08, d), 0, 0, 0.002, 0.16, 0.2, rug=0.95)
    PR.col_local(B, fr, -math.pi / 2, -a, a, 0.0, h + 0.07, 0.0, d, 'metal', shoot=True)


def cuadro_luz(B, rng):
    """Cuadro eléctrico, contador, llave de la luz y sus tubos hasta el techo."""
    fr = C.marco((TX1, 0.0, 0.0), -math.pi / 2)                                                   # u = z
    for (n, u, v, a, h, w) in (('cuadro_electrico', 0.1, 1.72, 0.34, 0.48, 0.095), ('contador', -0.34, 1.78, 0.2, 0.29, 0.12)):
        caja(B, fr, u - a / 2, u + a / 2, v - h / 2, v + h / 2, 0.0, w, (0.55, 0.55, 0.52, 0.45), caras='rltb')
        C.lamina(B, n, fr, u, v, w + 0.001, rug=0.35)
        tubo(B, fr, [(u, v + h / 2, 0.03), (u, HC, 0.03)], 0.012, (0.42, 0.42, 0.4, 0.5), seg=6)
    tubo(B, fr, [(-0.24, 1.72, 0.03), (-0.07, 1.72, 0.03)], 0.012, (0.42, 0.42, 0.4, 0.5), seg=6)
    mecanismo(B, fr, 'interruptor', 0.42, 1.35)
    mecanismo(B, fr, 'enchufe', -0.2, 0.5)
    placa(B, fr, 'no_fumar', 3.05, 1.75)
    # mandiles y bata del camarero en sus ganchos
    caja(B, fr, 3.25, 4.35, 1.72, 1.8, 0.0, 0.02, ROBLE, 'varnish', 'frltb')
    for u in (3.4, 3.72, 4.04, 4.25):
        gancho(B, fr, u, 1.76)
    prenda(B, fr, 3.42, 1.74, (0.68, 0.66, 0.6, 0.95), rng, 0.86, 0.17, False, 0.045)
    prenda(B, fr, 3.76, 1.74, (0.04, 0.045, 0.05, 0.9), rng, 0.82, 0.16, False, 0.045)
    prenda(B, fr, 4.15, 1.74, (0.1, 0.16, 0.26, 0.9), rng, 0.8, 0.2, True)


def limpieza(B, x, z, rng):
    """Escoba, recogedor, fregona y su cubo con ruedas."""
    f0 = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    tubo(B, f0, [(x, 0.12, z), (x + 0.02, 1.32, z + 0.22)], 0.011, (0.5, 0.06, 0.05, 0.35), seg=6)
    fr = C.marco((x, 0.0, z - 0.02), 0.2)
    q = [(-0.14, 0.0), (0.14, 0.0), (0.09, 0.13), (-0.09, 0.13)]
    for s in (1, -1):
        pts = [fr.p(u, v, s * (0.045 - v * 0.16)) for u, v in q]
        B.poly('flat', pts if s > 0 else pts[::-1], (0.45, 0.3, 0.08, 0.95), 'vc')
    for s in (-1, 1):
        B.poly('flat', [fr.p(s * 0.14, 0, s * 0.045), fr.p(s * 0.14, 0, -s * 0.045), fr.p(s * 0.09, 0.13, -s * 0.024), fr.p(s * 0.09, 0.13, s * 0.024)], (0.45, 0.3, 0.08, 0.95), 'vc')
    cx, cz = x + 0.45, z - 0.05
    torno(B, 'flat', (cx, 0.02, cz), [(0.12, 0), (0.155, 0.26), (0.165, 0.265), (0.15, 0.262), (0.13, 0.16), (0.08, 0.155)], 14, (0.05, 0.16, 0.38, 0.35))
    torno(B, 'flat', (cx + 0.05, 0.2, cz), [(0.05, 0), (0.09, 0.09), (0.095, 0.092), (0.08, 0.09), (0.045, 0.01)], 10, (0.06, 0.2, 0.45, 0.35))
    tubo(B, f0, [(cx + 0.05, 0.27, cz), (cx - 0.02, 1.36, cz + 0.2)], 0.011, (0.6, 0.6, 0.58, 0.35), seg=6)
    torno(B, 'flat', (cx + 0.05, 0.19, cz), [(0.05, 0), (0.075, 0.05), (0.03, 0.13)], 9, (0.58, 0.56, 0.5, 0.95))


def sillas_apiladas(B, p, yaw, n, rng):
    dr = PAL.rng_for('bar_pila', p[0])
    for i in range(n):
        silla(B, (p[0] + 0.03 * i * math.sin(yaw), p[1] + 0.115 * i, p[2] + 0.03 * i * math.cos(yaw)), yaw + dr.uniform(-0.04, 0.04), dr, dr)


def mesa_doble(B, p, rng):
    """Mesa de reserva con otra encima, boca abajo."""
    dr = PAL.rng_for('bar_mesa_doble')
    PR.bar_table_set(B, p, 0.4, dr, chairs=0)
    S = Builder()
    PR.bar_table_set(S, (0, 0, 0), 0.0, dr, chairs=0)
    X, Y, Z = ejes(0.7)
    volcar(B, S, (p[0] + 0.03, 1.5, p[2] - 0.02), X, (0, -1, 0), tuple(-v for v in Z))


def trastienda(B, ctx, rng):
    # fondo norte: estanterías, cajas y arcón
    estanteria(B, (-35.72, 0.0, Z0), 0.0, 1.5, rng, que=('carton', 'garrafa', 'latas_a', 'botes', 'carton'))
    estanteria(B, (-34.12, 0.0, Z0), 0.0, 1.5, rng, que=('garrafa', 'latas_b', 'botellas', 'latas_a', 'carton'))
    for (x, z, y) in ((-32.72, -3.17, 0.04), (-36.13, -0.42, 1.52)):
        cajas_botellines(B, x, z, y, rng)
    arcon(B, rng)
    for (x, z, c, t, y) in ((-36.38, -1.45, 'saco_patatas', 0.24, math.pi / 2), (-36.36, -1.98, 'saco_harina', 0.2, math.pi / 2 + 0.1), (-36.37, -2.5, 'saco_patatas', 0.18, math.pi / 2 - 0.06)):
        X, Y, Z = ejes(y, -t)
        saco(B, Frame((x + 0.05, 0.0, z), X, Y, Z), c, g=0.24, rng=rng)
    X, Y, Z = ejes(0.3, -math.pi / 2)
    saco(B, Frame((-35.62, 0.1, -1.55), X, Y, Z), 'saco_harina', g=0.19, rng=rng)
    ST.cbox(B, TX0, 0.0, -2.78, TX0 + 0.4, 0.6, -1.17, 'fabric', shoot=True)
    # al sur: futbolín, fregadero, barriles, mesas y sillas de reserva
    futbolin(B, -33.95, 4.9, math.pi / 2, rng)
    fregadero(B, rng)
    for (x, z) in ((-33.2, 7.3), (-32.72, 7.32), (-32.95, 6.86), (-32.22, 7.22)):
        barril(B, (x, 0.0, z), rng.uniform(0, 6), rng)
    barril(B, (-32.97, 0.58, 7.28), rng.uniform(0, 6), rng)
    ST.cbox(B, -33.4, 0.0, 6.66, -32.02, 0.58, Z1, 'metal', shoot=True)
    ST.cbox(B, -33.17, 0.58, 7.08, -32.77, 1.16, 7.48, 'metal', shoot=True)
    manguera(B, rng)
    if PR.kit_has(B, 'butane_bottle_01'):
        B.kitprop('butane_bottle_01', (-36.3, 0.0, 6.55), 0.4)
        B.kitprop('butane_bottle_01', (-36.3, 0.0, 6.92), 2.0)
    mesa_doble(B, (-35.35, 0.0, 7.12), rng)
    sillas_apiladas(B, (-34.55, 0.0, 7.2), math.pi, 3, rng)
    ST.cbox(B, -34.79, 0.0, 6.98, -34.31, 1.2, 7.5, 'wood', shoot=False)
    limpieza(B, -36.35, 3.05, rng)
    cuadro_luz(B, rng)
    w = C.marco((TX0, 0.0, 0.0), math.pi / 2)                                                     # u = −z
    cartel(B, w, 'calendario', -3.5, 1.8, rng)
    mecanismo(B, w, 'enchufe', -4.2, 1.1)
    cartel(B, w, 'cartel_partido', 0.42, 1.85, rng)
    cuadro(B, w, 'foto_equipo', -0.28, 1.95, rng, 'negro')
    cartel(B, w, 'aviso_precios', -0.3, 1.52, rng)
    s = C.marco((TX1, 0.0, Z1), math.pi)
    cartel(B, s, 'cartel_verbena', 2.2, 1.95, rng)
    cartel(B, s, 'cartel_flamenco', 3.45, 2.02, rng)
    # regleta con dos fluorescentes, colgada de las vigas
    ST.wbox(B, 'flat', -34.07, 3.60, 1.15, -33.93, 3.66, 2.55, (0.7, 0.7, 0.68, 0.45), 'vc', faces='fkrltb')
    for x in (-34.035, -33.965):
        PR.tube_light(B, (x, 3.578, 1.2), (x, 3.578, 2.5), (0.86, 0.95, 1.0), 0.5, 0.014)
    for z in (1.4, 2.3):
        ST.wbox(B, 'flat', -34.01, 3.66, z - 0.01, -33.99, HC, z + 0.01, (0.4, 0.4, 0.4, 0.5), 'vc', faces='fkrl')


def remates(B):
    """Listón de madera sobre el alicatado; se corta en puertas, estantes y ventanas."""
    y = 1.2
    liston(B, (-28.0, Z1), (X1, Z1), y)                       # sur de la sala (hasta la puerta de los aseos)
    liston(B, (-29.0, Z1), (-28.0, Z1), y)
    liston(B, (X0, Z1), (-30.46, Z1), y)
    liston(B, (X0 + 0.001, PZ1 + 0.12), (X0 + 0.001, Z1), y)     # tabique
    liston(B, (X0 + 0.001, Z0), (X0 + 0.001, PZ0 - 0.12), y)
    liston(B, (-29.97, Z0), (X0, Z0), y)                      # norte, a los lados del botellero
    liston(B, (X1, Z0), (-20.88, Z0), y)
    liston(B, (TX1, Z0), (TX0, Z0), y)                        # trastienda
    liston(B, (TX0, Z1), (TX1, Z1), y)
    liston(B, (TX1 - 0.001, Z1), (TX1 - 0.001, PZ1), y)
    liston(B, (TX1 - 0.001, PZ0), (TX1 - 0.001, Z0), y)
    for (za, zb) in ((Z0, -2.5), (-1.3, 1.0), (2.4, 4.6), (5.8, Z1)):                               # muro de la calle, entre ventanas y puerta
        liston(B, (TX0, za), (TX0, zb), y)


LAMPARAS = [(-25.4, 2.42, -1.15, 7.5), (-24.9, 2.58, 4.15, 9.0)]                              # las de structures.bar, para las sombras
FLUOR = [(-34.0, 3.35, 1.9, 8.0)]
SALA = (X0, Z0, X1, Z1)
TRAS = (TX0, Z0, TX1, Z1)


def manguera(B, rng):
    """Manguera de cerveza: del barril de delante al suelo, dos vueltas y pegada a la pared hasta la barra, con sus bridas."""
    c, f0 = (0.05, 0.05, 0.05, 0.5), Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    cx, cz, r = -32.02, 6.36, 0.17
    P = [(-32.95, 0.56, 6.86), (-32.95, 0.67, 6.85), (-32.86, 0.72, 6.78), (-32.74, 0.62, 6.68), (-32.66, 0.40, 6.60), (-32.58, 0.16, 6.53), (-32.44, 0.03, 6.50)]
    for i in range(19):
        a = 2.45 + i * 0.68
        P.append((cx + (r + 0.012 * math.sin(i * 2.1)) * math.cos(a), 0.013 + 0.0011 * i, cz + (r + 0.012 * math.cos(i * 1.7)) * math.sin(a)))
    P += [(-31.80, 0.05, 6.55), (-31.70, 0.16, 6.66), (TX1 - 0.02, 0.40, 6.74), (TX1 - 0.018, 0.9, 6.76), (TX1 - 0.018, 2.2, 6.74), (TX1 - 0.018, 3.38, 6.75),
          (TX1 - 0.02, 3.49, 6.68), (TX1 - 0.018, 3.5, 6.5), (TX1 - 0.018, 3.5, 3.0), (TX1 - 0.018, 3.5, -1.0)]
    tubo(B, f0, P, 0.0095, c, seg=6)
    w = C.marco((TX1, 0.0, 0.0), -math.pi / 2)                                                    # u = z
    for y in (0.62, 1.2, 1.8, 2.4, 3.0):
        caja(B, w, 6.725, 6.775, y - 0.008, y + 0.008, 0.0, 0.031, (0.4, 0.4, 0.38, 0.5), caras='frltb')
    for z in (6.2, 5.3, 4.4, 3.5, 2.6, 1.7, 0.8, -0.1):
        caja(B, w, z - 0.008, z + 0.008, 3.478, 3.522, 0.0, 0.031, (0.4, 0.4, 0.38, 0.5), caras='frltb')


def sombras(B, desde):
    """Sombras del suelo: contacto de cada mueble y, bajo mesas, sillas y taburetes, la que arrojan las lámparas (en int_comun está el porqué)."""
    mesas_ = [q for q in B.colliders[desde:] if q['kind'] == 'obox' and abs(q['size'][0] - 0.72) < 1e-6 and abs(q['size'][1] - 0.75) < 1e-6]
    for q in mesas_:
        x, _, z = q['center']
        C.sombra(B, x, z, 0.33, k=0.42)
        C.sombra_luz(B, x, z, 0.36, 0.73, LAMPARAS if x > -31.5 else FLUOR, rect=SALA if x > -31.5 else TRAS, seg=16)
    for (x, z) in SILLAS:
        C.sombra(B, x, z, 0.27, k=0.30)
        C.sombra_luz(B, x, z, 0.21, 0.45, LAMPARAS, k=0.6, rect=SALA)
    resto = [q for q in B.colliders[desde:] if q not in mesas_]
    for (zona, dentro) in ((SALA, lambda x: x > -31.5), (TRAS, lambda x: x < -31.5)):
        S = [q for q in resto if dentro(q['center'][0] if q['center'] else (q['min'][0] + q['max'][0]) / 2)]
        aux, B.colliders = B.colliders, S
        C.sombras_de(B, 0, zona)
        B.colliders = aux


def construir(B, ctx, lot=None):
    rng, desde = PAL.rng_for('int_bar'), len(B.colliders)
    remates(B)
    barra(B, PAL.rng_for('int_bar', 'barra'))
    trasbarra(B, PAL.rng_for('int_bar', 'trasbarra'))
    encima_barra(B, PAL.rng_for('int_bar', 'encima'))
    tr = PAL.rng_for('int_bar', 'taburetes')
    for i in range(7):                                                                          # uno de los siete, por el suelo
        x = -29.3 + i * 1.32 + tr.uniform(-0.08, 0.08)
        S = Builder()
        taburete(S)
        if i == 4:
            volcar(B, S, (x - 0.2, 0.2, -0.35), (0.05, 1, 0.0), (0.93, 0.0, 0.36), (0.36, 0.0, -0.93))
            C.sombra(B, x + 0.15, -0.22, 0.45, 0.2, 0.45, -0.37)
        else:
            X, Y, Z = ejes(tr.uniform(0, 6.28))
            q = (x, 0.0, -0.68 + tr.uniform(-0.07, 0.1))
            volcar(B, S, q, X, Y, Z)
            C.sombra(B, q[0], q[2], 0.27, k=0.5)
            C.sombra_luz(B, q[0], q[2], 0.19, 0.76, LAMPARAS, rect=(X0, CZ1 + 0.05, X1, Z1))
    pared_sur(B, PAL.rng_for('int_bar', 'sur'))
    tabique_sala(B, PAL.rng_for('int_bar', 'tabique'))
    rincon_tele(B, PAL.rng_for('int_bar', 'tele'))
    pilares(B, PAL.rng_for('int_bar', 'pilares'))
    revistero(B, PAL.rng_for('int_bar', 'revistero'))
    mesas(B, PAL.rng_for('int_bar', 'mesas'))
    toneles(B, rng)
    ventilador(B, -27.9, 4.15, 0.4)
    ventilador(B, -21.9, 4.15, 1.1)
    tulipa(B, -24.9, 4.15, 2.82)
    trastienda(B, ctx, PAL.rng_for('int_bar', 'trastienda'))
    sombras(B, desde)
