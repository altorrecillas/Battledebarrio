"""Lo que se ve de mp_calas fuera de la zona que pisan los demás: el cabo y su acantilado, la cala dels Vienesos, los Penyals, la costa al suroeste, los
bloques y tejados hacia tierra, el pinar y dos veleros. Solo se mira: sin colisión, sin navmesh y sin sombra.

El suelo arranca en los vértices exactos de cl_terreno.BORDE (sin grieta) y se abre con triángulos cada vez mayores: pequeños donde hay acantilado y cerca,
grandes donde no se ve. Relieve, edificios y pinos: derived/mp_calas_lejania.npz (cielos/lejania.py). Más allá de CAJA sigue el cielo pintado
(cielos/hace_cielo.py, MALLAS). Los edificios que declara cl_edificios.RESERVA no se dibujan aquí.
"""
import math
import os
import sys

import numpy as np

from . import base as b
from . import cl_mar
from . import cl_plano as P
from . import cl_roca as R_
from . import datos as D

CAJA = (-760.0, -1500.0, 420.0, 1500.0)
HUECO = (-105.0, -12.0, 110.0, 172.0)                      # lo que dibuja cl_terreno
TEXTURA = 62.0                                             # hasta aquí del límite jugable, suelos con textura; más allá, color por vértice
SOL = np.array([.8301, .5507, -.0877])
FONDO = 'mp_fondo_cerca'
PLAYAS = ((-1600, -99), (146, 199), (335, 1600))           # z: entre medias, al pie del acantilado no hay arena sino roca
# calles y paseos que se ven de cerca: (clase, ancho, línea)
CALLES = (
    ('paseo', 6.8, [(66.5, -4), (70.1, -12.35), (76, -24), (80, -40), (77, -62), (66, -79), (44, -88), (12, -94), (-10, -97), (-24, -90)]),
    ('paseo', 7.0, [(-18, -98), (-8, -106), (-4, -124), (-4, -144), (12, -157), (36, -172), (47, -187), (36, -204), (16, -216), (0, -232), (-2, -248), (2, -276), (10, -304)]),
    ('paseo', 8.0, [(2, 166), (-1.2, 172.35), (-9, 177), (-24, 180), (-42, 182), (-58, 185)]),
    ('paseo', 7.0, [(-58, 191), (-42, 197), (-28, 210), (0, 220), (32, 226), (44, 240), (46, 280), (46, 318)]),
    ('acera', 15.4, [(-38.8, -4), (-38.5, -40), (-38.5, -73)]),
    ('calle', 6.0, [(-38.5, -4), (-38.5, -40), (-38, -76)]),
    ('calle', 15.0, [(-94, -76), (-66, -79), (-48, -83)]),
    ('calle', 8.3, [(-100.7, -4), (-100.7, -240)]),
    ('calle', 8.3, [(-100.7, 164), (-100.7, 330)]),
    ('calle', 9.0, [(-94, -222), (-60, -228), (-16, -242)]),
    ('calle', 9.0, [(-96, 188), (-62, 188)]),
    ('calle', 9.0, [(-96, 326), (36, 326)]),
    ('calle', 9.0, [(-97, 47), (-180, 46)]),
    ('calle', 8.0, [(-136, 182), (-240, 182)]),
)
ROTONDA = (-38.0, -84.0, 14.0, 4.5)
# material de cada clase de suelo y el color lineal que tiene que dar
SUELOS = {'paseo': ('alb_losa', (.425, .325, .243)), 'acera': ('mp_panot', (.221, .209, .187)), 'calle': ('mp_asfalto_viejo', (.145, .14, .135)), 'arena': ('mp_arena', (.50, .40, .27)), 'verde': ('mp_tierra', (.20, .17, .088)),
          'tierra': ('mp_tierra', (.330, .240, .137)), 'roca': ('mp_conglomerado', (.38, .215, .12)), 'claro': ('mp_enfoscado', (.47, .42, .35)), 'agua': ('mp_arena', (.20, .22, .17)),
          'teja': ('mp_tierra', (.33, .16, .09))}
MEDIAS = {'mp_costra': (.482, .387, .299), 'alb_losa': (.440, .339, .256), 'mp_panot': (.221, .210, .188), 'mp_enfoscado': (.669, .664, .649), 'mp_asfalto_viejo': (.138, .134, .126), 'mp_arena': (.474, .380, .257), 'mp_tierra': (.345, .277, .191), 'mp_conglomerado': (.357, .197, .104)}
CLASES = ('claro', 'calle', 'arena', 'verde', 'tierra', 'roca', 'agua', 'teja')
PAREDES = ((.66, .63, .57), (.70, .68, .64), (.60, .54, .44), (.64, .60, .53), (.55, .42, .29), (.58, .36, .25))
VIDRIO, TEJA, TERRAZO = (.045, .055, .065), (.33, .135, .075), (.36, .24, .17)


def _sm(a, c, x):
    t = np.clip((x - a) / (c - a), 0, 1)
    return t * t * (3 - 2 * t)


class Lejos:
    """El relieve de alrededor en cualquier punto, qué se ve y de qué es el suelo."""

    def __init__(self, ctx):
        with np.load(os.path.join(P._DER, 'mp_calas_lejania.npz')) as d:
            self.d = {k: d[k] for k in d.files}
        d = self.d
        self.ctx, self.x0, self.z0, self.k = ctx, float(d['x0']), float(d['z0']), float(d['paso'])
        self.cota, v = d['cota'] / 100.0, d['vista'].astype(float)
        for _ in range(2):                                 # con margen: lo que casi se ve cuenta como visto
            v = np.max([np.roll(v, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
        self.vista, self.color = v, (d['color'] / 255.0) ** 2.2
        self.r = D.REGIONES[ctx.ficha.region]['datos']
        self.costa = cl_mar.costa()

    def _bil(self, A, x, z):
        i, j = np.clip((x - self.x0) / self.k - .5, 0, A.shape[1] - 1.001), np.clip((z - self.z0) / self.k - .5, 0, A.shape[0] - 1.001)
        i0, j0 = i.astype(int), j.astype(int)
        f, g = i - i0, j - j0
        if A.ndim == 3:
            f, g = f[..., None], g[..., None]
        return (A[j0, i0] * (1 - f) + A[j0, i0 + 1] * f) * (1 - g) + (A[j0 + 1, i0] * (1 - f) + A[j0 + 1, i0 + 1] * f) * g

    def y(self, x, z):
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        f = x.shape
        x, z = x.ravel(), z.ravel()
        y = self._bil(self.cota, x, z)
        x0, z0, x1, z1 = self.r
        w = _sm(1, 14, np.minimum.reduce([x - x0, x1 - x, z - z0, z1 - z]))
        m = w > 0
        if m.any():
            s = self.ctx.suelo(x[m], z[m])
            # fuera de la malla de la cala, el lecho se hunde deprisa: el mar de sea.js lo pinta él y por debajo no tiene que asomar nada
            d = np.maximum.reduce([HUECO[0] - x[m], x[m] - HUECO[2], HUECO[1] - z[m], z[m] - HUECO[3]])
            s = np.where(s < 0, s + (np.minimum(s, y[m]) - s) * _sm(1, 12, d), s)
            y[m] = y[m] * (1 - w[m]) + s * w[m]
        # la orilla es la misma línea que la del agua de cl_mar: de ahí a tierra sube una repisa baja hasta encontrar el relieve, y mar adentro cae deprisa
        d = np.maximum.reduce([HUECO[0] - x, x - HUECO[2], HUECO[1] - z, z - HUECO[3]])
        t = self.orilla(z) - x                             # > 0: tierra
        w = _sm(0, 7, d) * (t < 60)
        k = np.where(t > 0, np.maximum(y, np.minimum(.085 * t, 1.1 + .01 * t) + .10 * D.ruido(x, z, 4.0, 75) * _sm(1, 6, t)), np.minimum(y, .27 * t))
        y = y * (1 - w) + np.where(t < 60, k, y) * w
        return y.reshape(f)

    def orilla(self, z):
        return np.interp(z, *self.costa)

    def ve(self, x, z):
        i, j = ((np.asarray(x) - self.x0) / self.k).astype(int), ((np.asarray(z) - self.z0) / self.k).astype(int)
        return self.vista[np.clip(j, 0, self.vista.shape[0] - 1), np.clip(i, 0, self.vista.shape[1] - 1)]

    def manchas(self):
        """Cuánto hay de arena, de roca y de verde, alisado a 3 m: de ahí salen las orillas entre suelos, sin dientes."""
        x0, z0, x1, z1 = (int(v) for v in self.d['cerca'])
        K, p = self.d['clase'], 3
        nz, nx = (z1 - z0) // p, (x1 - x0) // p
        K = K[:nz * p, :nx * p].reshape(nz, p, nx, p)
        X, Z = np.meshgrid(x0 + (np.arange(nx) + .5) * p, z0 + (np.arange(nz) + .5) * p)
        Y = self.y(X, Z)
        pend = np.hypot((self.y(X + 1.5, Z) - self.y(X - 1.5, Z)) / 3, (self.y(X, Z + 1.5) - self.y(X, Z - 1.5)) / 3)
        Zr = Z + 5 * D.ruido(X, Z, 9.0, 74)                # el final de la arena, irregular
        playa = np.any([(Zr > a) & (Zr < c) for a, c in PLAYAS], 0)
        arena = (playa & (Y < 5.5) & (X > 25) & (pend < .42)).astype(float)
        verde = (K == 3).mean((1, 3))
        roca = np.maximum(_sm(.62, .98, pend), (~playa & (Y < 3.2) & (X > 25)).astype(float))
        verde = verde * (roca < .5)
        out = {}
        for n, A, v in (('arena', arena, 1), ('roca', roca, 1), ('verde', verde, 2)):
            for _ in range(v):
                B = np.pad(A, 1, 'edge')
                A = (B[:-2, 1:-1] + B[2:, 1:-1] + B[1:-1, :-2] + B[1:-1, 2:] + 2 * A) / 6
            out[n] = A
        self.m, self.mx, self.mz, self.mp, self.mY = out, x0 + p / 2, z0 + p / 2, p, Y

    def mancha(self, n, x, z):
        A = self.m[n]
        i, j = np.clip((x - self.mx) / self.mp, 0, A.shape[1] - 1.001), np.clip((z - self.mz) / self.mp, 0, A.shape[0] - 1.001)
        i0, j0 = i.astype(int), j.astype(int)
        f, g = i - i0, j - j0
        return (A[j0, i0] * (1 - f) + A[j0, i0 + 1] * f) * (1 - g) + (A[j0 + 1, i0] * (1 - f) + A[j0 + 1, i0 + 1] * f) * g

    def linde(self, n):
        """Segmentos de la línea donde la mancha vale la mitad (triángulos de la rejilla de 3 m)."""
        A, out = self.m[n] - .5, []
        nz, nx = A.shape
        for j in range(nz - 1):
            s_ = A[j:j + 2] > 0
            for i in np.nonzero(s_.any(0)[:-1] & ~s_.all(0)[:-1] | (s_.any(0) != s_.all(0))[1:] | (s_[0, :-1] != s_[0, 1:]))[0]:
                e = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                for t in ((0, 1, 2), (0, 2, 3)):
                    q = []
                    for a, c in ((0, 1), (1, 2), (2, 0)):
                        (ax, az), (cx, cz) = e[t[a]], e[t[c]]
                        va, vc = A[az, ax], A[cz, cx]
                        if (va > 0) != (vc > 0):
                            k = va / (va - vc)
                            q.append((round(self.mx + self.mp * (ax + (cx - ax) * k), 2), round(self.mz + self.mp * (az + (cz - az) * k), 2)))
                    if len(q) == 2 and q[0] != q[1]:
                        out.append(q)
        return out

    def clase(self, x, z):
        """Número de CLASES, o −1 fuera de lo clasificado."""
        x0, z0, x1, z1 = self.d['cerca']
        K = self.d['clase']
        m = (x > x0) & (x < x1) & (z > z0) & (z < z1)
        return np.where(m, K[np.clip((z - z0).astype(int), 0, K.shape[0] - 1), np.clip((x - x0).astype(int), 0, K.shape[1] - 1)].astype(int), -1)


def al_limite(x, z):
    """Distancia a la zona jugable (0 dentro)."""
    d = P.a_linea(x, z, P.LIMITE + [P.LIMITE[0]])[0]
    return np.where(P.dentro(P.LIMITE, x, z), 0, d)


def _borde(ctx):
    """El contorno de cl_terreno, o uno de prueba cada 2 m mientras no lo dé."""
    t = ctx.modulos.get('cl_terreno')
    q = getattr(t, 'BORDE', None)
    q = q() if callable(q) else q
    if q:
        return [tuple(float(v) for v in p) for p in q]
    print('[cl_fondo] cl_terreno aún no da BORDE: contorno provisional')
    x0, z0, x1, z1 = HUECO
    l = lambda a, c: np.linspace(a, c, int(round(abs(c - a) / 2)) + 1)[:-1]  # noqa: E731, E741
    p = [(x, z0) for x in l(x0, x1)] + [(x1, z) for z in l(z0, z1)] + [(x, z1) for x in l(x1, x0)] + [(x0, z) for z in l(z1, z0)]
    return [(x, float(ctx.suelo(x, z)), z) for x, z in p]


# ------------------------------------------------------------------------------------------------ suelo
def _puntos(L):
    """Nudos del suelo: un árbol de cuadrados que se parte donde la cota se aparta de la cuerda, más fino cuanto más cerca y más a la vista."""
    x0, z0, x1, z1 = CAJA
    lado = 120.0
    X, Z = np.meshgrid(np.arange(x0, x1, lado), np.arange(z0, z1, lado))
    C = np.c_[X.ravel(), Z.ravel()]
    out, t = [], np.linspace(0, 1, 9)
    a, c = np.meshgrid(t, t)
    a, c = a.ravel(), c.ravel()
    while len(C):
        px, pz = C[:, :1] + a * lado, C[:, 1:] + c * lado
        y = L.y(px, pz)
        y00, y10, y01, y11 = y[:, 0], y[:, 8], y[:, 72], y[:, 80]
        pl = (y00[:, None] * (1 - a) + y10[:, None] * a) * (1 - c) + (y01[:, None] * (1 - a) + y11[:, None] * a) * c
        err = np.abs(y - pl).max(1)
        cx, cz = C[:, 0] + lado / 2, C[:, 1] + lado / 2
        d = np.maximum(al_limite(cx, cz) - lado * .7, 0)
        v = L.ve(px.ravel(), pz.ravel()).reshape(px.shape).max(1) > 0
        hx, hz, ex, ez = HUECO
        dentro = (C[:, 0] >= hx) & (C[:, 0] + lado <= ex) & (C[:, 1] >= hz) & (C[:, 1] + lado <= ez)
        seco = y.max(1) > -.2
        tol = np.maximum(.10, d * .0045) * np.where(v, 1, 4)
        tope = np.where(seco & v, np.maximum(5.0, d * .11), np.where(seco, np.maximum(16, d * .25), 60))      # lado mayor: lo que pide el color
        mini = np.clip(d * .016, 1.0, 9.0)
        parte = ((err > tol) | (lado > tope)) & (lado / 2 >= mini) & ~dentro
        q = ~parte & ~dentro
        for dx, dz in ((0, 0), (1, 0), (0, 1), (1, 1)):
            out.append(C[q] + np.array([dx, dz]) * lado)
        lado /= 2
        C = np.concatenate([C[parte] + np.array([dx, dz]) * lado for dx, dz in ((0, 0), (1, 0), (0, 1), (1, 1))]) if parte.any() else C[:0]
    Q = np.unique(np.round(np.concatenate(out), 3), axis=0)
    hx, hz, ex, ez = HUECO
    m = 1.2                                                # nada pegado al borde compartido: triángulos como agujas
    return Q[~((Q[:, 0] > hx - m) & (Q[:, 0] < ex + m) & (Q[:, 1] > hz - m) & (Q[:, 1] < ez + m))]


def _cinta(L, an):
    """Contorno de una calle."""
    a, c = b.desplaza(L, an / 2), b.desplaza(L, -an / 2)
    return [tuple(p) for p in a] + [tuple(p) for p in c[::-1]]


def _trama(r, paso=6.0):
    """El contorno con puntos cada `paso`, más juntos al lado de lo que dibuja cl_terreno."""
    out = []
    for p, q in zip(r, r[1:] + r[:1]):
        cerca = HUECO[0] - 9 < min(p[0], q[0]) and max(p[0], q[0]) < HUECO[2] and min(p[1], q[1]) < HUECO[3] + 9 and max(p[1], q[1]) > HUECO[1] - 9
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / (1.0 if cerca else paso)))
        out += [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(n)]
    return out


def suelo(B, L, borde):
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    Q = _puntos(L)
    hx, hz, ex, ez = HUECO
    zonas = [(c, _trama(_cinta(l, an))) for c, an, l in CALLES]
    cx, cz, r1, r0 = ROTONDA
    g = lambda r: [(cx + r * math.cos(a), cz + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)[:-1]]  # noqa: E731
    zonas += [('calle', g(r1)), ('verde', g(r0))]
    pts = [(p[0], p[2]) for p in borde]
    nb = len(pts)
    ar = [(i, (i + 1) % nb) for i in range(nb)]
    for _, r in zonas:
        fuera = [not (hx - .3 < x < ex + .3 and hz - .3 < z < ez + .3) for x, z in r]
        k = {}
        for i, f in enumerate(fuera):
            if f:
                k[i] = len(pts)
                pts.append(r[i])
        ar += [(k[i], k[(i + 1) % len(r)]) for i in k if (i + 1) % len(r) in k]
    for n in ('arena', 'roca', 'verde'):                   # y las orillas entre suelos, también como aristas
        q = np.array(L.linde(n))                           # (m, 2, 2)
        x, z = q[:, :, 0], q[:, :, 1]
        m = (al_limite(x, z).max(1) < TEXTURA) & (L.ve(x, z).max(1) > 0) & (L.y(x, z).min(1) > -1.5)
        m &= ~((x > hx - 1.2) & (x < ex + 1.2) & (z > hz - 1.2) & (z < ez + 1.2)).any(1)
        for _, r in zonas:
            m &= ~P.dentro(r, x, z).any(1)
        k = {}
        for q_ in q[m].tolist():
            t = [tuple(p) for p in q_]
            for p in t:
                if p not in k:
                    k[p] = len(pts)
                    pts.append(p)
            ar.append((k[t[0]], k[t[1]]))
    for z0, z1 in ((-880, hz - 1.5), (ez + 1.5, 980)):     # y la orilla del mar
        z = [z0]
        while z[-1] < z1:
            z.append(z[-1] + max(1.5, .03 * max(hz - z[-1], z[-1] - ez)))
        z = np.array(z[:-1] + [z1])
        n0 = len(pts)
        pts += [(float(a), float(b)) for a, b in zip(L.orilla(z), z)]
        ar += [(n0 + i, n0 + i + 1) for i in range(len(z) - 1)]
    R = np.array(pts[nb:])
    if len(R):                                             # los nudos que caen encima de una orilla de calle sobran
        d = np.full(len(Q), 9.0)
        for i in range(0, len(R), 200):
            d = np.minimum(d, np.hypot(Q[:, :1] - R[None, i:i + 200, 0], Q[:, 1:] - R[None, i:i + 200, 1]).min(1))
        Q = Q[d > .8]
    pts += [tuple(p) for p in Q.tolist()]
    vs, _, fs, ov, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], ar, [], 0, 1e-4, True)
    xz = np.array([pts[o[0]] if o else (v.x, v.y) for v, o in zip(vs, ov)])
    de = np.array([min(o) if o else 10 ** 9 for o in ov])
    F = np.array([tuple(f) for f in fs])
    c = xz[F].mean(1)
    F = F[~((c[:, 0] > hx) & (c[:, 0] < ex) & (c[:, 1] > hz) & (c[:, 1] < ez))]
    x, z = xz[:, 0], xz[:, 1]
    y = L.y(x, z)
    V = np.stack([x, y, z], 1)
    en = de < nb
    V[en] = np.array(borde)[de[en]]                        # los vértices del borde, exactos
    # cara arriba
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    F = np.where((n[:, 1] < 0)[:, None], F[:, ::-1], F)
    F = F[~((V[F][:, :, 1] < -4.0).all(1))]                # mar adentro, el fondo ya no se ve
    dl = al_limite(x, z)
    # la roca: capas que vuelan y se comen, como en cl_roca, en horizontal y solo de cerca
    e = .6
    gx, gz = (L.y(x + e, z) - L.y(x - e, z)) / (2 * e), (L.y(x, z + e) - L.y(x, z - e)) / (2 * e)
    p = np.hypot(gx, gz)
    al_b = np.maximum.reduce([hx - x, x - ex, hz - z, z - ez])
    roca = _sm(.65, 1.15, p) * _sm(.3, 1.0, y) * (1 - _sm(150, 230, dl))
    w = roca * _sm(.4, 4.0, al_b) * ~en
    capa = R_.altura_de_capa(x, y, z)
    vuelo = _vuelo(x, y, z)
    V[:, 0] -= gx / np.maximum(p, .2) * vuelo * w
    V[:, 2] -= gz / np.maximum(p, .2) * vuelo * w
    # normales de toda la malla, para que no se note el cambio de material
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    # de qué es cada triángulo
    c = xz[F].mean(1)
    fl = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
    K = np.array(CLASES + ('paseo', 'acera'))[L.clase(c[:, 0], c[:, 1])]
    lejos = L.clase(c[:, 0], c[:, 1]) < 0
    yc = V[F][:, :, 1].mean(1)
    seco = np.where(np.maximum.reduce([hx - c[:, 0], c[:, 0] - ex, hz - c[:, 1], c[:, 1] - ez]) > 3, L.orilla(c[:, 1]) > c[:, 0], yc > .05)
    K = np.where(~seco, 'agua', K)
    mm = lambda n: L.mancha(n, c[:, 0], c[:, 1]) > .5  # noqa: E731
    K = np.where((K == 'verde') | (K == 'arena') | (K == 'roca'), 'tierra', K)
    K = np.where(mm('verde') & ~lejos, 'verde', K)
    K = np.where(lejos & seco, 'tierra', K)
    K = np.where(mm('roca') & ~lejos & seco | lejos & (fl[:, 1] < .70), 'roca', K)
    K = np.where(mm('arena') & ~lejos & seco, 'arena', K)
    K = np.where((K == 'agua') & seco, np.where(mm('roca'), 'roca', 'arena'), K)
    junto = np.maximum.reduce([hx - c[:, 0], c[:, 0] - ex, hz - c[:, 1], c[:, 1] - ez]) < 16
    K = np.where(np.isin(K, ('claro', 'calle', 'teja')) & (junto | (c[:, 0] > 40)), 'tierra', K)      # cl_terreno, lo que no es calle lo deja de tierra
    K = np.where(K == 'teja', 'claro', K)                  # los tejados rojos de la ortofoto ya los pone su casa
    for cl, r in zonas:
        K = np.where(P.dentro(r, c[:, 0], c[:, 1]), cl, K)
    dc = al_limite(c[:, 0], c[:, 1])
    tex = (dc < np.where(K == 'roca', 2.4, 1) * TEXTURA) & ~lejos & (L.ve(c[:, 0], c[:, 1]) > 0)
    # color por vértice: el de su clase cerca y el de la ortofoto lejos, con manchas y la sombra de lo que tiene al lado
    S = _sombra(L, V, dl)
    man = 1 + .16 * D.ruido(x, z, 11.0, 71) + .08 * D.ruido(x, z, 3.1, 72)
    orto = np.clip(L._bil(L.color, x, z), .03, .62)
    orto = np.where((y < .1)[:, None], (.07, .11, .10), orto)
    banda = 1 + roca * (.16 * np.sin(capa * 5.0 + 2.2) + .10 * np.sin(capa * 11.3 + .6))
    cels = {}
    for cl in np.unique(K):
        mat, col = SUELOS[str(cl)]
        for t in (1, 2, 0):                                # con textura en planta, con textura de pared (en planta saldría estirada) y sin ella
            m = (K == cl) & (tex if t else ~tex)
            if t:
                m &= (fl[:, 1] < .68) == (t == 2)
            if not m.any():
                continue
            T = F[m]
            u = np.unique(T)
            re = np.full(len(V), -1)
            re[u] = np.arange(len(u))
            q = np.array(col)[None] * np.ones((len(u), 1))
            if cl == 'roca':
                mojada = (1 - _sm(.3, 1.5, y[u]))[:, None]
                q = q * banda[u, None] * (1 - .60 * mojada)
            elif cl == 'arena':
                q = q * (1 - .42 * (1 - _sm(.25, .95, y[u]))[:, None])
            f = (_sm(TEXTURA * .7, TEXTURA * 2.2, dl[u]) * (cl not in ('paseo', 'acera', 'calle', 'roca')))[:, None]
            q = (q * (1 - f) + orto[u] * f) * man[u, None] * S[u, None]
            cels.setdefault((mat if t else FONDO, t), []).append((V[u], re[T], q, N[u]))
    tot = 0
    for (mat, t), g in cels.items():
        k = np.cumsum([0] + [len(a[0]) for a in g])
        VV, TT = np.concatenate([a[0] for a in g]), np.concatenate([a[1] + i for a, i in zip(g, k)])
        q, NN = np.concatenate([a[2] for a in g]), np.concatenate([a[3] for a in g])
        if t:
            q = q / np.array(MEDIAS[mat])
        uv = np.c_[VV[:, 0], -VV[:, 2]]
        if t == 2:                                         # pared: capas horizontales, u a lo largo del corte
            uv = np.c_[VV[:, 0] * .6 + VV[:, 2] * .8, -VV[:, 1]]
        _pon(B, mat, VV, TT, q, uv, NN)
        tot += len(TT)
    # un faldón que cuelga de la junta y mira hacia dentro: por un escalón suelto junto al borde no se ve el vacío
    b = np.array(borde)
    h = np.concatenate([b, b - (0, .8, 0)])
    i = np.arange(nb)
    j = (i + 1) % nb
    T = np.concatenate([np.stack([i, j, j + nb], 1), np.stack([i, j + nb, i + nb], 1)])
    nn = np.cross(h[T[:, 1]] - h[T[:, 0]], h[T[:, 2]] - h[T[:, 0]])
    m = h[T].mean(1)
    u = np.stack([(m[:, 0] < hx + .01) * 1.0 - (m[:, 0] > ex - .01), (m[:, 2] < hz + .01) * 1.0 - (m[:, 2] > ez - .01)], 1)
    T = np.where(((nn[:, 0] * u[:, 0] + nn[:, 2] * u[:, 1]) < 0)[:, None], T[:, ::-1], T)
    _pon(B, FONDO, h, T, np.array(SUELOS['tierra'][1])[None] * .8 * np.ones((len(h), 1)), None, None, False)
    tot += len(T)
    print(f'[cl_fondo] suelo: {len(V)} nudos, {tot} triángulos')
    return V, F


def _vuelo(x, y, z):
    """Cuánto sale la pared de roca respecto al relieve."""
    return .55 * D.ruido(x, z, 4.5, 63) + .30 * D.ruido(x + 1.7 * y, z - 1.3 * y, 2.3, 65) + .22 * D.ruido(x, z, 1.5, 64) - .1


def cornisas(B, L):
    """Las costras claras que vuelan en el acantilado, en las mismas capas que cl_roca (así siguen de una malla a otra): losas de un palmo a medio metro
    metidas en la pared, con tramos caídos."""
    clase, _, _, num = R_.estratos()
    capas = []
    for n in np.unique(num[clase > 0]):
        k = np.nonzero(num == n)[0]
        capas.append((k[0] / 100 - 6, k[-1] / 100 - 6, int(n)))
    hx, hz, ex, ez = HUECO
    tot = 0
    for x0, z0, x1, z1 in ((38, -108, 116, hz - .6), (8, ez + .6, 92, 300)):
        X, Z = np.meshgrid(np.arange(x0, x1, 1.0), np.arange(z0, z1, 1.0))
        Y = L.y(X, Z)
        C = R_.altura_de_capa(X, Y, Z)
        gz, gx = np.gradient(Y)
        pend = np.hypot(gx, gz)
        bil = lambda A, x, z: _bil1(A, x - x0, z - z0)  # noqa: E731, B023
        for a, c, n in capas:
            e, m = c - a, (a + c) / 2
            if e < .23 or m < 1.2 or m > 21:
                continue
            for q in _curvas(C - m, x0, z0):
                q = _paso(_liso(_paso(q, .8), 3), 1.3)
                if len(q) < 4:
                    continue
                x, z = q[:, 0], q[:, 1]
                (ux, uz), p = _liso(np.stack([-bil(gx, x, z), -bil(gz, x, z)], 1), 2).T, bil(pend, x, z)
                h = np.maximum(np.hypot(ux, uz), 1e-3)
                ux, uz = ux / h, uz / h
                y = m - R_.altura_de_capa(x, np.zeros(len(x)), z)
                dl = al_limite(x, z)
                u = .25 + .75 * _sm(-.45, .30, D.ruido(x + 31.7 * n, z - 17.3 * n, 3.1, 411))
                v = np.random.default_rng(n).uniform(.35, .75) * u + .16 * D.ruido(x + n, z, 2.4, 66)
                v = v * _sm(.55, .95, p) - .9 * (1 - _sm(.55, .9, p)) - .8 * (D.ruido(x - 9 * n, z + 5 * n, 5.0, 67) > .24)
                v = np.where(y < .9, -1, v) * (dl < 130)
                sale = _vuelo(x, y, z) * _sm(.65, 1.15, p)
                al = np.minimum.reduce([np.maximum.reduce([hx - x, x - ex, hz - z, z - ez]) / 3, np.ones(len(x))])
                o = sale * al + v
                w = e / 2 * (1 + .25 * D.ruido(x, z + 3 * n, 1.9, 68))
                P4 = [np.stack([x + ux * t, yy, z + uz * t], 1) for t, yy in ((sale * al - 1.5, y + w + .18), (o, y + w * .9), (o - .10 - .1 * w, y - w * .75), (sale * al - .9, y - w - .25))]
                ok = (v[:-1] > .02) | (v[1:] > .02)
                i = np.nonzero(ok)[0]
                if not len(i):
                    continue
                N = len(x)
                VV = np.concatenate(P4)
                T = []
                for k, mira in ((0, 'y'), (1, 'u'), (2, '-')):
                    A, B_, D_, E_ = i + k * N, i + 1 + k * N, i + 1 + (k + 1) * N, i + (k + 1) * N
                    t = np.concatenate([np.stack([A, B_, D_], 1), np.stack([A, D_, E_], 1)])
                    fn = np.cross(VV[t[:, 1]] - VV[t[:, 0]], VV[t[:, 2]] - VV[t[:, 0]])
                    if mira == 'u':
                        s_ = fn[:, 0] * ux[t[:, 0] % N] + fn[:, 2] * uz[t[:, 0] % N]
                    else:
                        s_ = fn[:, 1] * (1 if mira == 'y' else -1)
                    T.append(np.where((s_ < 0)[:, None], t[:, ::-1], t))
                s_ = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(z)))])
                g = (.92 + .08 * D.ruido(x, z, 2.0, 69))[:, None] * np.array([1.02, 1.0, .97])
                for k, t in enumerate(T):                  # tapa, canto y vientre: cada uno con su tono
                    col = np.tile(g * (1.0, .93, .50)[k], (4, 1))
                    uv = np.c_[np.tile(s_, 4), np.repeat([0, 1.4, 1.4 + e, 2.4 + e], N)]
                    _pon(B, 'mp_costra', VV, t, col, uv, None, False)
                    tot += len(t)
    print(f'[cl_fondo] cornisas: {tot} triángulos')


def _bil1(A, i, j):
    i, j = np.clip(i, 0, A.shape[1] - 1.001), np.clip(j, 0, A.shape[0] - 1.001)
    i0, j0 = i.astype(int), j.astype(int)
    f, g = i - i0, j - j0
    return (A[j0, i0] * (1 - f) + A[j0, i0 + 1] * f) * (1 - g) + (A[j0 + 1, i0] * (1 - f) + A[j0 + 1, i0 + 1] * f) * g


def _curvas(A, x0, z0):
    """Líneas de nivel cero de una rejilla de 1 m, como polilíneas."""
    seg = []
    nz, nx = A.shape
    S = A > 0
    cam = (S[:-1, :-1] != S[1:, :-1]) | (S[:-1, :-1] != S[:-1, 1:]) | (S[:-1, :-1] != S[1:, 1:])
    for j, i in zip(*np.nonzero(cam)):
        for t in (((i, j), (i + 1, j), (i + 1, j + 1)), ((i, j), (i + 1, j + 1), (i, j + 1))):
            q = []
            for (ax, az), (cx, cz) in ((t[0], t[1]), (t[1], t[2]), (t[0], t[2])):
                va, vc = A[az, ax], A[cz, cx]
                if (va > 0) != (vc > 0):
                    k = va / (va - vc)
                    q.append((round(x0 + ax + (cx - ax) * k, 4), round(z0 + az + (cz - az) * k, 4)))
            if len(q) == 2 and q[0] != q[1]:
                seg.append(q)
    veci = {}
    for a, c in seg:
        veci.setdefault(a, []).append(c)
        veci.setdefault(c, []).append(a)
    out, usado = [], set()
    for ini in sorted(veci, key=lambda p: (len(veci[p]) != 1, p)):
        if ini in usado:
            continue
        L_, p = [ini], ini
        usado.add(ini)
        while True:
            sig = [q for q in veci[p] if q not in usado]
            if not sig:
                break
            p = sig[0]
            usado.add(p)
            L_.append(p)
        if len(L_) > 2:
            out.append(np.array(L_))
    return out


def _liso(q, n):
    """Media móvil de ±n puntos sin mover los extremos."""
    if len(q) < 2 * n + 2:
        return q
    a = np.concatenate([2 * q[:1] - q[n:0:-1], q, 2 * q[-1:] - q[-2:-n - 2:-1]])
    k = np.hanning(2 * n + 3)[1:-1]
    return np.stack([np.convolve(a[:, i], k / k.sum(), 'valid') for i in range(q.shape[1])], 1)


def _paso(q, paso):
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    t = np.linspace(0, d[-1], max(2, int(round(d[-1] / paso)) + 1))
    return np.stack([np.interp(t, d, q[:, 0]), np.interp(t, d, q[:, 1])], 1)


def _sombra(L, V, dl):
    """Luz que le quita a cada nudo lo que tiene al lado: sombra del sol de edificios y copas lejanos (los de cerca ya la proyectan)."""
    H = L.alto
    s = np.ones(len(V))
    m = (dl < 420) & (V[:, 1] > .2)
    p = V[m]
    t = np.arange(2.0, 60, 2.0)
    h = math.hypot(SOL[0], SOL[2])
    qx, qz = p[:, :1] + SOL[0] / h * t, p[:, 2:] + SOL[2] / h * t
    i, j = ((qx - L.x0) / 2).astype(int), ((qz - L.z0) / 2).astype(int)
    a = H[np.clip(j, 0, H.shape[0] - 1), np.clip(i, 0, H.shape[1] - 1)] - (p[:, 1:2] + .3 + t * SOL[1] / h)
    s[m] = 1 - .55 * np.clip(a.max(1) / 1.5, 0, 1)
    return s


_LOTES = {}


def _pon(B, mat, V, T, col, uv=None, N=None, suave=True):
    """Malla con color por vértice."""
    V, T, col = np.asarray(V, float), np.asarray(T, int), np.clip(np.asarray(col, float), 0, 1)
    if col.shape[1] == 3:
        col = np.c_[col, np.ones(len(col))]
    if uv is None:
        uv = np.c_[V[:, 0], -V[:, 2]]
    _LOTES.setdefault(mat, []).append((V, T, col, uv, N, suave))


def _vuelca(B):
    """Lo acumulado, a los cubos: un cubo por material (dos si es el telón: tierra adentro y costa)."""
    for mat, g in _LOTES.items():
        for V, T, col, uv, N, suave in g:
            x = V[T][:, :, 0].mean()
            celda = (0, 0) if mat != FONDO else ((40, 0) if x > -20 and V[:, 2].mean() < 0 else (40, 40) if x > -20 else (-40, 0))
            if N is None:
                fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
                fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
                V, col, uv, N = V[T].reshape(-1, 3), col[T].reshape(-1, 4), uv[T].reshape(-1, 2), np.repeat(fn, 3, 0)
                T = np.arange(len(V)).reshape(-1, 3)
            b.malla(B, mat, V.tolist(), [tuple(t) for t in T.tolist()], uv.tolist(), (1, 1, 1, 1), 'nb', suave, N.tolist(), celda)
            q = B.bucket(mat, 'nb', celda)
            q.col[-4 * 3 * len(T):] = col[T].ravel().tolist()
    _LOTES.clear()


# ------------------------------------------------------------------------------------------------ edificios
class Casas:
    """Acumula caras planas (cuadriláteros y triángulos) con su color."""

    def __init__(self):
        self.V, self.T, self.C = [], [], []

    def cara(self, p, c, abajo=None):
        """Polígono convexo; abajo = color de los dos primeros vértices."""
        k = len(self.V)
        self.V += p
        self.C += [abajo or c] * 2 + [c] * (len(p) - 2)
        self.T += [(k, k + i, k + i + 1) for i in range(1, len(p) - 1)]


def _rect(r):
    """Rectángulo mínimo de un anillo: centro, eje largo, medio largo, medio ancho."""
    A = np.array(r)
    best = None
    for p, q in zip(A, np.roll(A, -1, 0)):
        d = q - p
        l_ = np.hypot(*d)
        if l_ < .02:
            continue
        u = d / l_
        s, t = A @ u, A @ np.array([-u[1], u[0]])
        a = np.ptp(s) * np.ptp(t)
        if best is None or a < best[0]:
            best = a, u, (s.min() + s.max()) / 2, (t.min() + t.max()) / 2, np.ptp(s) / 2, np.ptp(t) / 2
    _, u, s, t, h, w = best
    v = np.array([-u[1], u[0]])
    c = u * s + v * t
    return (c, v, w, h) if w > h else (c, u, h, w)


def edificios(B, L, ctx):
    d = L.d
    ojos = np.array(P.LIMITE)
    Ks, n, det = Casas(), 0, 0
    for i, (x, z, su, al, pl, teja, ini, m, *co) in enumerate(d['casas'].tolist()):
        r = [tuple(q) for q in d['anillos'][int(ini):int(ini + m)].tolist()]
        if L.suyo[i]:
            continue
        ar = .5 * sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(r, r[1:] + r[:1]))
        if ar < 0:
            r = r[::-1]                                    # ahora (dz, −dx) mira hacia fuera
        rr = b.azar('fondo casa', i)
        dist = float(al_limite(np.array([x]), np.array([z]))[0])
        y0, y1 = su - .6, su + al
        pl = max(1, int(round(al / 3.0)))
        pared = np.array(PAREDES[min(5, int(rr.random() ** 1.5 * 6))]) * rr.uniform(.92, 1.04)
        lejos = _sm(250, 800, dist)
        pared = pared * (1 - .12 * lejos)
        pc, pb = tuple(pared), tuple(pared * .80)
        bloque = pl >= 3 and abs(ar) > 90
        casa = teja and pl <= 3 and abs(ar) < 420
        for a, c in zip(r, r[1:] + r[:1]):
            dx, dz = c[0] - a[0], c[1] - a[1]
            l_ = math.hypot(dx, dz)
            if l_ < .4:
                continue
            nx, nz = dz / l_, -dx / l_
            mx, mz = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
            if ((ojos[:, 0] - mx) * nx + (ojos[:, 1] - mz) * nz).max() < 2:
                continue                                   # de espaldas a toda la zona jugable
            ve = float(np.max(L.ve(np.array([mx + nx * 3, mx + nx * 9]), np.array([mz + nz * 3, mz + nz * 9]))))
            vecino = max(L.casa_en(mx + nx * .8, mz + nz * .8), y0)
            if vecino > y1 - .4:
                continue
            p = lambda u, v, w: (a[0] + dx / l_ * u + nx * w, v, a[1] + dz / l_ * u + nz * w)  # noqa: E731, B023
            Ks.cara([p(l_, vecino, 0), p(0, vecino, 0), p(0, y1, 0), p(l_, y1, 0)], pc, pb)
            n += 1
            if dist > 420 or l_ < 2.4 or ve <= 0 and dist > 90:
                continue
            det += 1
            hp = al / pl
            if bloque and l_ > 3.5 and dist < 260:         # cantos de forjado y zócalo: que se lean los pisos
                for k in range(1, pl + 1):
                    f0 = min(su + k * hp, y1) - .02
                    if f0 > vecino + .3:
                        Ks.cara([p(l_, f0 - .28, .05), p(0, f0 - .28, .05), p(0, f0, .05), p(l_, f0, .05)], tuple(np.array(pc) * (1.08 if i % 3 else .72)))
                if vecino < su + 1:
                    zo = tuple(np.array(((.42, .36, .30), (.50, .47, .42), (.34, .20, .14))[i % 3]))
                    Ks.cara([p(l_, su - .5, .04), p(0, su - .5, .04), p(0, su + .9, .04), p(l_, su + .9, .04)], zo)
            mar = nx > .45 or (ojos[:, 0].mean() - mx) * nx + (ojos[:, 1].mean() - mz) * nz > 30
            for k in range(pl):
                f0 = su + k * hp
                if f0 + 1.2 < vecino:
                    continue
                if bloque and l_ > 6.5 and mar and k > 0:                       # terraza corrida: hueco oscuro, losa y antepecho
                    u0, u1 = .5, l_ - .5
                    Ks.cara([p(u1, f0 + .1, .03), p(u0, f0 + .1, .03), p(u0, f0 + 2.35, .03), p(u1, f0 + 2.35, .03)], tuple(np.array(VIDRIO) * 1.6))
                    t_ = 1.25
                    ant = tuple(np.array(pc) * 1.03)
                    Ks.cara([p(u1, f0 - .18, t_), p(u0, f0 - .18, t_), p(u0, f0 + .95, t_), p(u1, f0 + .95, t_)], ant, pc)
                    if f0 > 21:
                        Ks.cara([p(u0, f0 - .18, t_), p(u1, f0 - .18, t_), p(u1, f0 - .18, 0), p(u0, f0 - .18, 0)], tuple(np.array(pc) * .42))
                    for u_, s in ((u0, 1), (u1, -1)):
                        q_ = [p(u_, f0 - .18, 0), p(u_, f0 - .18, t_), p(u_, f0 + .95, t_), p(u_, f0 + .95, 0)]
                        Ks.cara(q_ if s > 0 else q_[::-1], tuple(np.array(pc) * .8))
                    if dist < 160:                                              # machones entre pisos
                        for j in range(1, int(l_ / 5.5)):
                            u_ = l_ * j / int(l_ / 5.5)
                            Ks.cara([p(u_ + .2, f0 + .1, .06), p(u_ - .2, f0 + .1, .06), p(u_ - .2, f0 + 2.35, .06), p(u_ + .2, f0 + 2.35, .06)], pc)
                else:
                    j = max(1, int(l_ / (3.1 if dist < 200 else 4.4)))
                    for q_ in range(j):
                        if rr.random() < .12:
                            continue
                        u_, a_ = l_ * (q_ + .5) / j, rr.choice((.5, .6, .8))
                        g0 = f0 + (.15 if rr.random() < .25 else .95)
                        cv = VIDRIO if rr.random() < .7 else (.22, .20, .17)
                        Ks.cara([p(u_ + a_, g0, .03), p(u_ - a_, g0, .03), p(u_ - a_, f0 + 2.2, .03), p(u_ + a_, f0 + 2.2, .03)], cv)
        t_ = tuple(np.array(TEJA) * rr.uniform(.85, 1.2))
        if casa:                                           # cuatro aguas con alero
            c, u, h, w = _rect(r)
            v = np.array([-u[1], u[0]])
            h, w, y_ = h + .45, w + .45, y1 - .05
            g = lambda s, t, y: (float(c[0] + u[0] * s + v[0] * t), y, float(c[1] + u[1] * s + v[1] * t))  # noqa: E731, B023
            cu, k = y_ + w * .42, max(0.0, h - w)
            e = [g(-h, -w, y_), g(h, -w, y_), g(h, w, y_), g(-h, w, y_)]
            A, C = g(-k, 0, cu), g(k, 0, cu)
            for q_ in ([e[1], e[0], A, C], [e[3], e[2], C, A], [e[2], e[1], C], [e[0], e[3], A]):
                N = np.cross(np.subtract(q_[1], q_[0]), np.subtract(q_[2], q_[0]))
                Ks.cara(q_ if N[1] > 0 else [q_[1], q_[0]] + q_[:1:-1], t_)
            if L.top > y_ - 6:                             # bajo el alero
                Ks.cara([e[0], e[1], e[2], e[3]] if np.cross(np.subtract(e[1], e[0]), np.subtract(e[2], e[0]))[1] < 0 else e[::-1], tuple(np.array(pc) * .45))
        else:
            pts, T = b.triangula([r])
            k = len(Ks.V)
            Ks.V += [(q[0], y1, q[1]) for q in pts]
            Ks.C += [tuple(np.array(TERRAZO if teja else (.50, .47, .42)) * rr.uniform(.9, 1.1))] * len(pts)
            for t in T:
                N = np.cross(np.subtract(Ks.V[k + t[1]], Ks.V[k + t[0]]), np.subtract(Ks.V[k + t[2]], Ks.V[k + t[0]]))
                Ks.T.append(tuple(k + q for q in (t if N[1] > 0 else t[::-1])))
            if pl >= 4 and abs(ar) > 110:                  # casetón de la escalera
                c, u, h, w = _rect(r)
                _caja(Ks, c + u * h * rr.uniform(-.5, .5), u, 2.0, 1.6, y1, y1 + 2.5, pc)
    if Ks.T:
        _pon(B, FONDO, Ks.V, Ks.T, Ks.C, suave=False)
    print(f'[cl_fondo] edificios: {(~L.suyo).sum()}, {n} paredes ({det} con huecos), {len(Ks.T)} triángulos')


def _caja(K, c, u, h, w, y0, y1, col):
    v = np.array([-u[1], u[0]])
    e = [c + u * s * h + v * t * w for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for p, q in zip(e, e[1:] + e[:1]):
        K.cara([(float(q[0]), y0, float(q[1])), (float(p[0]), y0, float(p[1])), (float(p[0]), y1, float(p[1])), (float(q[0]), y1, float(q[1]))][::1], col)
    K.cara([(float(p[0]), y1, float(p[1])) for p in e][::-1], tuple(np.array(col) * .9))


def _prepara(L, ctx):
    """Qué edificios levanta otro módulo, y un mapa de alturas de 2 m con edificios y copas para las sombras y las medianeras."""
    d = L.d
    c = d['casas']
    L.suyo = np.zeros(len(c), bool)
    suyas = [p for p in D.catastro()['partes'] if ctx.reservada(p['id'])]
    ce = [[np.mean([q[0] for q in p['anillos'][0]]), np.mean([q[1] for q in p['anillos'][0]])] for p in suyas]
    if ce:
        ce = np.array(ce)
        L.suyo = np.hypot(c[:, :1] - ce[None, :, 0], c[:, 1:2] - ce[None, :, 1]).min(1) < 1.5
        for i in np.nonzero(~L.suyo)[0]:                   # o si el centro cae dentro de una suya
            L.suyo[i] = any(P.dentro(p['anillos'][0], np.array([c[i, 0]]), np.array([c[i, 1]]))[0] for p in suyas)
    nz, nx = L.cota.shape
    H = np.full((nz * 2, nx * 2), -99.0)
    L.solo = H.copy()
    for i, q in enumerate(c):
        r = d['anillos'][int(q[6]):int(q[6] + q[7])]
        a, e = r.min(0), r.max(0)
        i0, i1 = int((a[0] - L.x0) / 2), int((e[0] - L.x0) / 2) + 1
        j0, j1 = int((a[1] - L.z0) / 2), int((e[1] - L.z0) / 2) + 1
        X, Z = np.meshgrid(L.x0 + (np.arange(i0, i1) + .5) * 2, L.z0 + (np.arange(j0, j1) + .5) * 2)
        m = P.dentro([tuple(p) for p in r.tolist()], X, Z)
        v = H[j0:j1, i0:i1]
        v[m[:v.shape[0], :v.shape[1]]] = q[2] + q[3]
    L.solo = H.copy()
    for x, z, h in d['pinos']:
        r = 1.0 + h * .28
        y = float(L.y(x, z)) + h * .8
        i0, i1, j0, j1 = (int((x - r - L.x0) / 2), int((x + r - L.x0) / 2) + 1, int((z - r - L.z0) / 2), int((z + r - L.z0) / 2) + 1)
        H[j0:j1, i0:i1] = np.maximum(H[j0:j1, i0:i1], y)
    L.alto = H
    L.casa_en = lambda x, z: float(L.solo[min(L.solo.shape[0] - 1, max(0, int((z - L.z0) / 2))), min(L.solo.shape[1] - 1, max(0, int((x - L.x0) / 2)))])
    L.top = 24.0


# ------------------------------------------------------------------------------------------------ pinos, rocas y veleros
def pinar(L, ctx):
    """Los pinos, uno a uno donde los da el LiDAR, con las plantas del kit que tienen impostor (dos triángulos cada una)."""
    hx, hz, ex, ez = HUECO
    A = getattr(ctx, 'arboles', None)
    if A is None:
        A = ctx.arboles = {}
    alto = {'mp_pino_01': 11.70, 'mp_pino_02': 12.46, 'mp_palmera_canaria': 10.32, 'mp_adelfa': 2.58, 'mp_pino_04': 11.0, 'mp_pino_05': 6.9}
    n = cerca = orilla = 0
    lx0, lz0, lx1, lz1 = (f(q[k] for q in P.LIMITE) for f, k in ((min, 0), (min, 1), (max, 0), (max, 1)))
    for i, (x, z, h) in enumerate(L.d['pinos'].tolist()):
        if hx < x < ex and hz < z < ez:
            continue                                       # los de la cala son de cl_natura
        y = float(L.y(x, z))
        if L.casa_en(x, z) > -90 or y < 1.6 or x > 112:    # en una cubierta o en el agua, es ruido del modelo
            continue
        r = b.azar('fondo pino', i)
        jardin = -95 < x < 55 and y > 15
        if z > 172 and x > 5 and h >= 3.2 and al_limite(x, z) < 90:     # la loma que se ve desde la orilla: los pinos de la cala, con hoja de aguja de verdad
            q = 'mp_pino_05' if h < 7.2 else 'mp_pino_04'
            if ctx.prop(q, x, z, r.uniform(0, 6.28), y=y - .15, escala=round(min(1.25, max(.5, h / alto[q] * r.uniform(.95, 1.12))), 3), nocol=True):
                cerca += 1
                continue
        q = 'mp_adelfa' if h < 3.2 else 'mp_palmera_canaria' if jardin and r.random() < .10 and h > 4 else r.choice(('mp_pino_01', 'mp_pino_02'))
        if q != 'mp_adelfa' and math.hypot(max(lx0 - x, 0, x - lx1), max(lz0 - z, 0, z - lz1)) < 47:      # a menos de 45 m de la caja del juego las de `arboles` cargan también su modelo: sería 1 MB por 84 árboles. Van los pinos que ya baja el mapa
            q = 'mp_pino_05' if h < 7.2 else 'mp_pino_04'
            if ctx.prop(q, x, z, r.uniform(0, 6.28), y=y - .15, escala=round(min(1.25, max(.5, h / alto[q] * r.uniform(.95, 1.12))), 3), nocol=True):
                orilla += 1
            continue
        e = min(1.35, max(.32, h / alto[q] * r.uniform(.95, 1.15)))
        A.setdefault(q, []).extend([round(x, 2), round(y - .12, 2), round(z, 2), round(r.uniform(0, 6.28), 2), round(e, 2)])
        n += 1
    print(f'[cl_fondo] pinar: {n} plantas lejanas {cerca} pinos de la cala en la loma del sur y {orilla} alrededor de la zona de juego')


def rocas(B, L):
    """Bloques caídos al pie del cabo y de la costa al suroeste."""
    from .pz_monte import _ico
    V0, F0 = _ico(1)
    F0 = np.array(F0)
    x = np.linspace(30, 125, 191)
    t = 0
    for k in range(64):                                    # en grupos, con huecos entre ellos
        r = b.azar('fondo roca', k // 4)
        gz = r.uniform(-96, -14) if k // 4 % 2 == 0 else r.uniform(174, 290)
        r = b.azar('fondo roca', k, 1)
        zz = gz + r.uniform(-4, 4)
        m = np.nonzero(L.y(x, np.full(len(x), zz)) > .4)[0]
        if not len(m) or HUECO[1] - 2 < zz < HUECO[3] + 2:
            continue
        cx, R = x[m[-1]] + r.uniform(-2.5, 3.0), .45 + 1.5 * r.random() ** 2.2
        g = np.random.default_rng(k)
        pl = g.normal(size=(8, 3))
        pl /= np.linalg.norm(pl, axis=1, keepdims=True)
        h = g.uniform(.45, .95, 8)
        q = V0 @ pl.T
        V = V0 * np.min(np.where(q > .05, h / np.maximum(q, .05), 1.15), 1)[:, None] * np.array([1.35, .72, 1.0]) * R
        a = r.uniform(0, 6.28)
        V = np.stack([V[:, 0] * math.cos(a) - V[:, 2] * math.sin(a), V[:, 1], V[:, 0] * math.sin(a) + V[:, 2] * math.cos(a)], 1)
        V += np.array([cx, float(L.y(cx, zz)) + R * .16, zz])
        c = np.array((.36, .22, .13)) * r.uniform(.8, 1.15) * (1 - .52 * (1 - _sm(.25, 1.3, V[:, 1])))[:, None]
        T = F0[V[F0][:, :, 1].min(1) > -2.5]
        _pon(B, 'mp_conglomerado', V, T, c / np.array(MEDIAS['mp_conglomerado']), np.c_[V[:, 0] + V[:, 2], -V[:, 1] + V[:, 2] * .3], None, False)
        t += len(T)
    print(f'[cl_fondo] rocas al pie: {t} triángulos')


def velero(B, x, z, rumbo, L_=11.0, escora=.10, foque=True):
    """Barco de vela lejano: casco, cabina, palo y dos velas con su bolsa."""
    K = Casas()
    c, s, ce, se = math.cos(rumbo), math.sin(rumbo), math.cos(escora), math.sin(escora)

    def p(u, v, w):
        w, v = w * ce + v * se, v * ce - w * se
        return (x + u * c - w * s, v, z + u * s + w * c)
    n = 7
    U = np.linspace(-L_ / 2, L_ / 2, n + 1)
    man = [1.55 * (1 - max(0, (k / n - .45) / .55) ** 2.2) * (.82 + .18 * min(1, k / 2)) for k in range(n + 1)]
    blanco, sombra = (.80, .80, .78), (.50, .52, .54)
    for k in range(n):
        for l_ in (1, -1):
            q = [p(U[k], -.4, man[k] * .5 * l_), p(U[k + 1], -.4, man[k + 1] * .5 * l_), p(U[k + 1], 1.15 + .02 * (k + 1) ** 1.3, man[k + 1] * l_), p(U[k], 1.15 + .02 * k ** 1.3, man[k] * l_)]
            K.cara(q[::-1] if l_ < 0 else q, blanco, sombra)
        q = [p(U[k], 1.12, man[k]), p(U[k + 1], 1.14, man[k + 1]), p(U[k + 1], 1.14, -man[k + 1]), p(U[k], 1.12, -man[k])]
        K.cara(q, (.62, .55, .44))
    K.cara([p(U[0], -.4, -man[0] * .5), p(U[0], -.4, man[0] * .5), p(U[0], 1.15, man[0]), p(U[0], 1.15, -man[0])], sombra)
    for l_ in (1, -1):                                     # cabina
        q = [p(-1.6, 1.1, .8 * l_), p(2.2, 1.1, .6 * l_), p(1.7, 1.75, .5 * l_), p(-1.6, 1.85, .7 * l_)]
        K.cara(q[::-1] if l_ < 0 else q, (.74, .74, .72))
    K.cara([p(-1.6, 1.85, .7), p(1.7, 1.75, .5), p(1.7, 1.75, -.5), p(-1.6, 1.85, -.7)], (.78, .78, .76))
    hm = L_ * 1.32
    for a in (0, math.pi / 2):                             # palo y botavara
        e = (.07 * math.cos(a), .07 * math.sin(a))
        K.cara([p(.9 - e[0], 1.1, -e[1]), p(.9 + e[0], 1.1, e[1]), p(.9 + e[0], hm, e[1]), p(.9 - e[0], hm, -e[1])], (.55, .56, .57))
    bolsa = lambda t: math.sin(t * math.pi) * .55  # noqa: E731

    def vela(A, C, D_, col):
        """Vela triangular: A puño de amura, C puño de escota, D_ tope."""
        m = 5
        g = [[tuple(A[i] + (D_[i] - A[i]) * v + ((C[i] - A[i]) * (1 - v)) * u for i in range(3)) for u in np.linspace(0, 1, 4)] for v in np.linspace(0, 1, m + 1)]
        g = [[(q[0], q[1], q[2] - bolsa(u) * (1 - v) ** .5) for q, u in zip(f, np.linspace(0, 1, 4))] for f, v in zip(g, np.linspace(0, 1, m + 1))]
        for i in range(m):
            for j in range(3):
                q = [p(*g[i][j]), p(*g[i][j + 1]), p(*g[i + 1][j + 1]), p(*g[i + 1][j])]
                f = 1 - .06 * (i % 2)
                K.cara(q, tuple(v * f for v in col))
                K.cara(q[::-1], tuple(v * f for v in col))
    vela((.75, 2.1, 0), (-L_ * .42, 2.2, .5), (.85, hm - .3, 0), (.95, .93, .87))
    if foque:
        vela((L_ * .47, 1.4, 0), (.6, 1.9, .9), (1.0, hm * .88, 0), (.97, .95, .90))
    _pon(B, FONDO, K.V, K.T, K.C, suave=False)
    return len(K.T)


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    nivel = sys.modules.get('lvl_costa.level')             # lo de este módulo, aunque lleve textura, es horizonte en modo 'nb'
    if nivel is not None:
        nivel.BACKDROP = tuple(dict.fromkeys(nivel.BACKDROP + tuple(MEDIAS) + ('mp_revoco',)))
    L = Lejos(ctx)
    L.manchas()
    _prepara(L, ctx)
    suelo(B, L, _borde(ctx))
    cornisas(B, L)
    edificios(B, L, ctx)
    pinar(L, ctx)
    rocas(B, L)
    velero(B, 760.0, 210.0, 2.2)
    velero(B, 1350.0, -560.0, -.7, 9.5, -.08, False)
    _vuelca(B)
