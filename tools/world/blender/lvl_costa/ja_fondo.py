"""Lo que se ve del Barri de Jaén más allá de lo que se pisa: las calles que siguen, las casas bajas de teja con sus tapias, los bloques de la avenida, las
farolas, los coches, el pinar del sur y el bloque de galerías blancas del norte. Solo se mira: sin colisión, sin navmesh y sin sombra.

Datos reales de derived/mp_jaen_lejania.npz (miami_platja/barrio/lejania.py): relieve, casas del Catastro con su altura, copas del LiDAR, color de la
ortofoto, sombra del sol y desde qué cota se ve cada sitio (lo que no asoma no se dibuja). Las calles están trazadas a ojo sobre la ortofoto.
Dentro de ja_calles.AMBITO el suelo lo pone ja_suelo y los edificios de RESERVA ja_edif_norte y ja_edif_sur; aquí, lo que falta: cierres de las fincas,
farolas, coches y copas. Más allá de CAJA sigue el horizonte pintado (cielos/hace_cielo.py, MALLAS).

Todo va en un solo material de horizonte con el color por vértice, sombra incluida: a más de 70 m no hay textura que se distinga.
"""
import math
import os
import sys

import numpy as np

from . import base as b
from . import ja_calles as JC
from . import ja_edif_norte
from . import ja_edif_sur
from . import ja_plano as P
from . import datos as D

CAJA = (-640.0, -860.0, 420.0, 700.0)
FONDO = 'mp_fondo_cerca'
SOL = np.array([.8516, .4730, .2257])
CERCA = 44.0                                               # hasta aquí del límite, los cierres son de ja_tapias
VER = 1.6                                                  # lo que no se ve desde esta altura sobre el suelo no lleva suelo ni muebles
BLOQUE = '6212924CF2461S'                                  # el edificio de las galerías blancas

# calles fuera del ámbito: (clase, [(x, z, medio ancho)], acera a la derecha del sentido de z decreciente…: (lado +n, lado −n)); n = (−dz, dx)
CALLES = (
    ('avenida', [(27, -189.5, 4.2), (21.5, -250, 5), (18, -300, 5), (12.5, -350, 5), (6, -395, 7.5), (.5, -441, 5), (-6.5, -527, 5), (-15, -598, 5), (-25, -681, 8.5), (-26, -741, 4.7), (-31.5, -836, 4.7), (-33.5, -868, 4.7)], (9.5, 7)),
    ('calle', [(-47.8, -189.5, 3.7), (-52, -240, 3.9), (-58, -300, 4), (-68, -384, 4)], (2.6, 2.6)),
    ('calle', [(22, -196.5, 3.9), (-52, -196.3, 3.9), (-100, -195, 3.9), (-183, -187.5, 4), (-300, -183, 4.2), (-479, -178, 4.2), (-648, -174, 4)], (2.8, 2.8)),
    ('calle', [(4, -398, 4), (-60, -393, 4), (-140, -384, 4)], (2.6, 2.6)),
    ('calle', [(14, -385, 4), (60, -376, 4), (112, -367, 4)], (2.6, 2.6)),
    ('calle', [(-9, -541, 4), (-140, -531, 4)], (2.6, 2.6)),
    ('calle', [(-4, -547, 4), (110, -555, 4)], (2.6, 2.6)),
    ('calle', [(-33, -680, 4), (-140, -672, 4)], (2.6, 2.6)),
    ('calle', [(-17, -684, 4), (110, -692, 4)], (2.6, 2.6)),
    ('calle', [(-179.5, -90.5, 4.6), (-300, -88, 4.6), (-390, -85, 4.6), (-479, -78, 5), (-560, -74, 4), (-648, -76, 4)], (3, 3)),
    ('calle', [(-484, -53, 3.8), (-550, -54, 3.8), (-648, -62, 3.8)], (2.4, 2.4)),
    ('calle', [(-179.5, -30, 3.8), (-283, -33, 3.8), (-296, -34, 3.8)], (2.6, 2.6)),
    ('calle', [(-390, -44, 3.8), (-478, -47, 3.8)], (2.4, 2.4)),
    ('calle', [(-179.5, 69.5, 4), (-293, 64.5, 4)], (2.6, 2.6)),
    ('calle', [(-236, -183, 3.6), (-236, 66, 3.6)], (2.4, 2.4)),
    ('calle', [(-298, -182, 3.8), (-298, 160, 3.8)], (2.4, 2.4)),
    ('calle', [(-360, -180, 3.6), (-360, -90, 3.6)], (2.4, 2.4)),
    ('calle', [(-424, -178, 4), (-422, -86, 4)], (2.4, 2.4)),
    ('calle', [(-483, -174, 4.4), (-485, -40, 4.4), (-490, 90, 4.4)], (2.6, 2.6)),
    ('calle', [(-548, -172, 3.8), (-550, -78, 3.8)], (2.4, 2.4)),
    ('avenida', [(-19.5, 189.5, 12.5), (-24, 205, 9.5), (-33, 249, 6.5), (-40, 280, 5.5), (-48, 307, 5.5), (-61, 353, 6.5), (-71.5, 399, 5.5), (-85, 449, 5.5), (-99, 503, 5), (-111, 549, 5), (-131, 599, 5.5), (-152, 630, 6), (-180, 665, 5.5), (-214, 704, 5.5)], (0, 0)),
    ('calle', [(-81.7, 189.5, 3.4), (-86, 215, 3.4), (-92, 252, 3.4)], (2.4, 2.4)),
    ('calle', [(-40, 267, 3.4), (-91, 255, 3.4), (-170, 226, 3.4), (-262, 203, 3.4)], (2.2, 2.2)),
    ('calle', [(-10, 203, 5), (40, 209, 4.4), (60, 226, 4.4), (110, 249, 4.4), (176, 283, 4.4)], (2.2, 2.2)),
    ('calle', [(24, 254, 3), (5, 334, 3), (3.5, 411, 3), (26, 478, 3.5), (100, 498, 3.5)], (1.8, 0)),
    ('calle', [(264, -99, 3.6), (258, -21, 3.6), (253, 4, 3.6), (242, 33, 3.6), (217, 69, 3.6), (196, 90, 3.6), (176, 106, 3.6)], (2.2, 2.2)),
    ('calle', [(179.5, 59.3, 3.4), (200, 64, 3.4), (216, 67, 3.4)], (2, 2)),
    ('calle', [(179.5, 137.5, 3.6), (217, 143.6, 3.6), (270, 165, 3.6), (324, 172, 3.6), (374, 140, 3.6)], (2.2, 2.2)),
    ('calle', [(179.5, 200, 3.6), (228, 215, 3.6), (299, 240, 3.6), (330, 300, 3.6)], (2.2, 2.2)),
    ('calle', [(179.5, -17.7, 3.2), (254, -9, 3.2)], (1.8, 1.8)),
    ('via', [(37, 189, 3.2), (9, 257, 3), (-25, 372, 3), (-50, 449, 3), (-95, 534, 3), (-145, 641, 3)], (0, 0)),
)
# lo que la ortofoto da por solar y es aparcamiento o acera ancha: (clase, contorno)
PATIOS = (('asfalto', [(-10, 213), (27, 222), (17, 264), (-16, 268)]), ('acera', [(-34, 190), (-33.6, 203), (-41, 249), (-48, 280), (-57, 278), (-50, 249), (-46, 190)]))
GRIS, ACERA, PROMENADE, VIA = (.118, .114, .108), (.30, .285, .255), (.215, .105, .082), (.30, .235, .165)
VIDRIO, TEJA, TERRADO = (.040, .050, .060), (.315, .148, .082), (.33, .215, .15)
MUROS = ('#ece6da', '#ece6da', '#f0ece2', '#e6dcc6', '#e0cda4', '#e5c98a', '#e2b58f', '#d7a88c', '#c99d62', '#d9d6cf', '#efe3c2', '#d8c3a5', '#cfd6d2')
CARPIN = ('#6b3f2a', '#4a3022', '#e8e4da', '#e8e4da', '#8a6a4f', '#3f5d4a', '#9aa09c', '#55606a', '#7a4a3c')
TOLDOS = ('#5d7361', '#a88a5c', '#7c4a42', '#5b6a78', '#b9a67e', '#8a8c70', '#a8704c')             # desteñidos por el sol
COCHES = ((.62, .62, .60), (.62, .62, .60), (.36, .37, .38), (.14, .145, .155), (.025, .027, .03), (.028, .05, .105), (.30, .022, .02), (.36, .32, .25), (.07, .10, .09))
DEL_KIT = 24                                                # los coches más cercanos al límite, con el modelo del juego
SOMBRA = np.array([.34, .37, .44])                         # lo que queda del color en sombra: solo la luz del cielo


OJOS = np.array(P.LIMITE, float)


def _sm(a, c, x):
    t = np.clip((x - a) / (c - a), 0, 1)
    return t * t * (3 - 2 * t)


def _hex(s):
    return np.array(b.hexa(s)[:3], float)


class Lejos:
    """El relieve de alrededor, desde qué cota se ve cada sitio y qué está en sombra."""

    def __init__(self, ctx):
        with np.load(os.path.join(b.DERIVADOS, 'mp_jaen_lejania.npz')) as d:
            self.d = {k: d[k] for k in d.files}
        d = self.d
        self.ctx, self.x0, self.z0, self.k = ctx, float(d['x0']), float(d['z0']), float(d['paso'])
        self.cota, self.bajo = d['cota'] / 100.0, d['bajo'] / 100.0
        self.color = (d['color'] / 255.0) ** 2.2
        self.sol = d['sombra'] / 255.0
        self.r = D.REGIONES['mp_jaen']['datos']
        c = d['casas']
        suyas = [p for p in D.catastro()['partes'] if p['id'] in ja_edif_norte.RESERVA or p['id'] in ja_edif_sur.RESERVA]
        ce = np.array([np.mean(p['anillos'][0], 0) for p in suyas])
        self.suyo = np.hypot(c[:, :1] - ce[None, :, 0], c[:, 1:2] - ce[None, :, 1]).min(1) < 1.5
        for i in np.nonzero(~self.suyo)[0]:
            self.suyo[i] = any(b.dentro_anillos([p['anillos'][0]], np.array([c[i, 0]]), np.array([c[i, 1]]))[0] for p in suyas if abs(p['anillos'][0][0][0] - c[i, 0]) < 60)
        # alturas de 2 m de todo lo edificado (para medianeras, tapias y copas) y de lo que dibuja este módulo (para la sombra que se echa a sí mismo)
        nz, nx = self.cota.shape
        self.techo = np.full((nz * 2, nx * 2), -99.0)
        self.mio = self.techo.copy()
        for i, q in enumerate(c):
            r = d['anillos'][int(q[6]):int(q[6] + q[7])]
            i0, j0 = ((r.min(0) - (self.x0, self.z0)) / 2).astype(int)
            i1, j1 = ((r.max(0) - (self.x0, self.z0)) / 2).astype(int) + 1
            X, Z = np.meshgrid(self.x0 + (np.arange(i0, i1) + .5) * 2, self.z0 + (np.arange(j0, j1) + .5) * 2)
            m = b.dentro_anillos([[tuple(p) for p in r.tolist()]], X.ravel(), Z.ravel()).reshape(X.shape)
            for A in (self.techo,) if self.suyo[i] else (self.techo, self.mio):
                v = A[j0:j1, i0:i1]
                v[m[:v.shape[0], :v.shape[1]]] = q[2] + q[3]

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
        w = _sm(.5, 9, np.minimum.reduce([x - x0, x1 - x, z - z0, z1 - z]))
        m = w > 0
        if m.any():
            y[m] = y[m] * (1 - w[m]) + self.ctx.suelo(x[m], z[m]) * w[m]
        return y.reshape(f)

    def hueco(self, x, z):
        """Metros sobre el suelo a partir de los que se ve ese sitio."""
        i, j = ((np.asarray(x) - self.x0) / self.k).astype(int), ((np.asarray(z) - self.z0) / self.k).astype(int)
        i, j = np.clip(i, 0, self.cota.shape[1] - 1), np.clip(j, 0, self.cota.shape[0] - 1)
        return self.bajo[j, i] - self.cota[j, i]

    def tapa(self, x, z, A=None):
        A = self.techo if A is None else A
        i, j = ((np.asarray(x) - self.x0) / 2).astype(int), ((np.asarray(z) - self.z0) / 2).astype(int)
        return A[np.clip(j, 0, A.shape[0] - 1), np.clip(i, 0, A.shape[1] - 1)]

    def soleado(self, x, z):
        i, j = ((np.asarray(x) - self.x0) / 2).astype(int), ((np.asarray(z) - self.z0) / 2).astype(int)
        return self.sol[np.clip(j, 0, self.sol.shape[0] - 1), np.clip(i, 0, self.sol.shape[1] - 1)]

    def al_sol(self, x, y, z):
        """Luz de sol (0 a 1) en un punto de una fachada, con la sombra de las casas de este módulo."""
        h = math.hypot(SOL[0], SOL[2])
        t = np.arange(2.5, 46, 2.0)
        a = self.tapa(x + SOL[0] / h * t, z + SOL[2] / h * t, self.mio) - (y + t * SOL[1] / h)
        return float(1 - np.clip(a.max() / .8, 0, 1))


class Caras:
    """Acumula caras planas con su color por vértice."""

    def __init__(self):
        self.V, self.T, self.C = [], [], []

    def cara(self, p, c, abajo=None):
        """Polígono convexo, antihorario visto de frente; abajo = color de los dos primeros vértices."""
        k = len(self.V)
        self.V += [tuple(float(v) for v in q) for q in p]
        c = tuple(float(v) for v in c)
        a = c if abajo is None else tuple(float(v) for v in abajo)
        self.C += [a, a] + [c] * (len(p) - 2)
        self.T += [(k, k + i, k + i + 1) for i in range(1, len(p) - 1)]

    def caja(self, c, u, h, w, y0, y1, col, tapa=None, luz=True):
        """Caja de medio largo h (hacia u) y medio ancho w."""
        v = np.array([-u[1], u[0]])
        e = [np.asarray(c, float) + np.asarray(u) * s * h + v * t * w for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for p, q in zip(e, e[1:] + e[:1]):
            self.cara([(p[0], y1, p[1]), (q[0], y1, q[1]), (q[0], y0, q[1]), (p[0], y0, p[1])], col)
        self.cara([(p[0], y1, p[1]) for p in e[::-1]], col if tapa is None else tapa)


def _vuelca(B, K, celda):
    """A su cubo, con normales de cara."""
    if not K.T:
        return 0
    V, T, C = np.array(K.V), np.array(K.T), np.clip(np.array(K.C), 0, 1)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    a = np.linalg.norm(fn, axis=1)
    T, fn = T[a > 1e-7], fn[a > 1e-7] / a[a > 1e-7][:, None]
    col = np.c_[C[T].reshape(-1, 3), np.ones(len(T) * 3)]
    V, N = V[T].reshape(-1, 3), np.repeat(fn, 3, 0)
    b.malla(B, FONDO, V.tolist(), [(i, i + 1, i + 2) for i in range(0, len(V), 3)], np.c_[V[:, 0], -V[:, 2]].tolist(), (1, 1, 1, 1), 'nb', False, N.tolist(), celda)
    B.bucket(FONDO, 'nb', celda).col[-4 * len(V):] = col.ravel().tolist()
    return len(T)


def _rejilla(B, V, F, C, N, celda):
    """Malla suave con color por vértice (suelo y calzadas)."""
    F = np.asarray(F)
    V = np.asarray(V, float)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    F = np.where((n[:, 1] < 0)[:, None], F[:, ::-1], F)
    b.malla(B, FONDO, V.tolist(), [tuple(t) for t in F.tolist()], np.c_[V[:, 0], -V[:, 2]].tolist(), (1, 1, 1, 1), 'nb', True, N if N is not None else [(0.0, 1.0, 0.0)] * len(V), celda)
    col = np.c_[np.clip(np.asarray(C, float), 0, 1), np.ones(len(V))]
    B.bucket(FONDO, 'nb', celda).col[-4 * 3 * len(F):] = col[F].ravel().tolist()
    return len(F)


# ------------------------------------------------------------------------------------------------ calles
def _paso(L, paso):
    """La línea (x, z, medio ancho) a pasos iguales."""
    q = np.array(L, float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]
    t = np.linspace(0, d[-1], max(2, int(round(d[-1] / paso)) + 1))
    q = np.stack([np.interp(t, d, q[:, i]) for i in range(3)], 1)
    if len(q) > 6:                                         # los quiebros del trazado, suaves
        for _ in range(2):
            q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
    return q


def _normal(q):
    g = np.gradient(q[:, :2], axis=0)
    g /= np.maximum(np.hypot(g[:, 0], g[:, 1]), 1e-9)[:, None]
    return g, np.stack([-g[:, 1], g[:, 0]], 1)


def _fuera(x, z, m=0.0):
    a = JC.AMBITO
    return (x < a[0] - m) | (x > a[2] + m) | (z < a[1] - m) | (z > a[3] + m)


class Calles:
    def __init__(self, L):
        self.L, self.l = L, []
        for cl, pts, ac in CALLES:
            q = _paso(pts, 6.0 if cl == 'avenida' else 9.0)
            self.l.append((cl, q, *_normal(q), ac))

    def en(self, x, z, menos=-1, extra=0.0):
        """¿Cae en la calzada de alguna otra calle?"""
        x, z = np.asarray(x, float), np.asarray(z, float)
        o = np.zeros(x.shape, bool)
        for i, (cl, q, g, n, ac) in enumerate(self.l):
            if i == menos:
                continue
            A, E = q[:-1], q[1:]
            d = E[:, :2] - A[:, :2]
            t = np.clip(((x[..., None] - A[:, 0]) * d[:, 0] + (z[..., None] - A[:, 1]) * d[:, 1]) / np.maximum((d ** 2).sum(1), 1e-9), 0, 1)
            e = np.hypot(x[..., None] - A[:, 0] - t * d[:, 0], z[..., None] - A[:, 1] - t * d[:, 1]) - (A[:, 2] + t * (E[:, 2] - A[:, 2]))
            o |= e.min(-1) < extra
        return o


def calles(B, L, S):
    """Calzadas, aceras con su bordillo y rayas, con la sombra de las casas y las copas en el color."""
    n = 0
    for i, (cl, q, g, nn, (ap, am)) in enumerate(S.l):
        ve = L.hueco(q[:, 0], q[:, 1]) < VER
        for s in (-1, 1):
            ve |= L.hueco(q[:, 0] + nn[:, 0] * q[:, 2] * s, q[:, 1] + nn[:, 1] * q[:, 2] * s) < VER
        ve = ve | np.r_[ve[1:], False] | np.r_[False, ve[:-1]]
        if not ve.any():
            continue
        k = 5 if cl == 'avenida' else 3
        bandas = [(np.linspace(-1, 1, k)[:, None] * q[None, :, 2], 0.0, VIA if cl == 'via' else GRIS, False)]
        for lado, an in ((1, ap), (-1, am)):
            if an:
                e = np.array([0, .01, .5, 1])[:, None] * an
                bandas.append((lado * (q[None, :, 2] + e), np.array([0, .14, .14, .14])[:, None], PROMENADE if cl == 'avenida' and lado > 0 and q[0, 1] < 0 else ACERA, True))
        for o, sube, col, acera in bandas:
            m, N = o.shape
            X, Z = q[:, 0] + nn[:, 0] * o, q[:, 1] + nn[:, 1] * o
            Y = L.y(X, Z) + sube + .004 * (i % 5)
            r = .5 * (b_ruido(X, Z, 9.0) + b_ruido(X, Z, 2.7))
            s = L.soleado(X, Z)[..., None]
            C = np.array(col) * (1 + .16 * r)[..., None]
            if cl == 'via':
                C = C * .75 + L._bil(L.color, X, Z) * .25
            if acera:
                C[0] = np.array(ACERA) * .8                # el canto del bordillo
            C = C * (s + (1 - s) * SOMBRA)
            V = np.stack([X, Y, Z], -1).reshape(-1, 3)
            a = np.arange(m * N).reshape(m, N)
            A, B_, C_, D_ = a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]
            ok = np.broadcast_to(ve[:-1] & ve[1:], A.shape).copy()
            mx, mz = (X[:-1, :-1] + X[1:, 1:]) / 2, (Z[:-1, :-1] + Z[1:, 1:]) / 2
            ok &= _fuera(mx, mz)
            if acera:
                ok &= ~S.en(mx, mz, i, .6)
            F = np.concatenate([np.stack([A[ok], B_[ok], C_[ok]], 1), np.stack([A[ok], C_[ok], D_[ok]], 1)])
            if len(F):
                n += _rejilla(B, V, F, C.reshape(-1, 3), None, _celda(q[:, 0].mean(), q[:, 1].mean()))
    for cl, r in PATIOS:
        X, Z = np.array(r).T
        pts, T = b.triangula([r])
        pts = np.array(pts)
        y = L.y(pts[:, 0], pts[:, 1]) + (.10 if cl == 'acera' else -.02)
        c = np.array(ACERA if cl == 'acera' else GRIS) * 1.1
        n += _rejilla(B, np.c_[pts[:, 0], y, pts[:, 1]], T, np.tile(c, (len(pts), 1)), None, _celda(X.mean(), Z.mean()))
    return n


def b_ruido(x, z, lado):
    return D.ruido(x, z, lado, 71)


def suelo(B, L):
    """Solares, patios, campo y pinar: una trama ancha con el color de la ortofoto, un palmo por debajo de las calles."""
    a = JC.AMBITO
    xs = np.r_[np.arange(a[0], CAJA[0] - 1, -16)[::-1], np.linspace(a[0], a[2], 24)[1:-1], np.arange(a[2], CAJA[2] + 1, 16)]
    zs = np.r_[np.arange(a[1], CAJA[1] - 1, -16)[::-1], np.linspace(a[1], a[3], 25)[1:-1], np.arange(a[3], CAJA[3] + 1, 16)]
    X, Z = np.meshgrid(xs, zs)
    Y = L.y(X, Z) - .22
    r = b_ruido(X, Z, 23.0)
    # cada nudo, el color del suelo sin tejados: el más apagado de los de alrededor
    C = np.min([L._bil(L.color, X + dx, Z + dz) for dx in (-5, 0, 5) for dz in (-5, 0, 5)], 0)
    C = np.clip(C * 1.25, .035, .42) * (1 + .22 * r)[..., None]
    e = 8.0
    N = np.stack([-(L.y(X + e, Z) - L.y(X - e, Z)) / (2 * e), np.ones_like(X), -(L.y(X, Z + e) - L.y(X, Z - e)) / (2 * e)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    k = np.arange(X.size).reshape(X.shape)
    cx, cz = (X[:-1, :-1] + X[1:, 1:]) / 2, (Z[:-1, :-1] + Z[1:, 1:]) / 2
    ve = np.min([L.hueco(cx + dx, cz + dz) for dx in (-10, -5, 0, 5, 10) for dz in (-10, -5, 0, 5, 10)], 0) < 2.6
    ve &= _fuera(cx, cz)
    V, CC, NN = np.stack([X, Y, Z], -1).reshape(-1, 3), C.reshape(-1, 3), N.reshape(-1, 3).tolist()
    n = 0
    for w in sorted({_celda(x, z) for x, z in zip(cx[ve], cz[ve])}):
        m = ve & np.array([[_celda(x, z) == w for x, z in zip(p, q)] for p, q in zip(cx, cz)])
        j, i = np.nonzero(m)
        A, B_, C_, D_ = k[j, i], k[j, i + 1], k[j + 1, i + 1], k[j + 1, i]
        n += _rejilla(B, V, np.concatenate([np.stack([A, B_, C_], 1), np.stack([A, C_, D_], 1)]), CC, NN, w)
    return n


def _celda(x, z):
    """Cuatro mallas: avenida arriba, avenida abajo, hacia tierra y hacia el mar."""
    if abs(z) > 1.1 * abs(x):
        return (40, 0) if z < 0 else (40, 40)
    return (-40, 0) if x < 0 else (80, 0)


# ------------------------------------------------------------------------------------------------ edificios
def _rect(r):
    """Rectángulo mínimo de un anillo: centro, eje largo, medio largo, medio ancho."""
    A = np.array(r, float)
    best = None
    for p, q in zip(A, np.roll(A, -1, 0)):
        d = q - p
        l_ = np.hypot(*d)
        if l_ < .3:
            continue
        u = d / l_
        s, t = A @ u, A @ np.array([-u[1], u[0]])
        a = np.ptp(s) * np.ptp(t)
        if best is None or a < best[0]:
            best = a, u, (s.min() + s.max()) / 2, (t.min() + t.max()) / 2, np.ptp(s) / 2, np.ptp(t) / 2
    if best is None:
        return None
    _, u, s, t, h, w = best
    v = np.array([-u[1], u[0]])
    c = u * s + v * t
    return (c, v, w, h) if w > h else (c, u, h, w)


def _simple(r, tol=.35):
    """El anillo sin los vértices que no cambian nada (Douglas-Peucker)."""
    def dp(a):
        if len(a) < 3:
            return a
        p, q = np.array(a[0]), np.array(a[-1])
        d = q - p
        l_ = max(np.hypot(*d), 1e-9)
        e = [abs(d[0] * (v[1] - p[1]) - d[1] * (v[0] - p[0])) / l_ if l_ > .01 else math.dist(v, p) for v in a]
        k = int(np.argmax(e))
        return dp(a[:k + 1])[:-1] + dp(a[k:]) if e[k] > tol else [a[0], a[-1]]
    if len(r) < 5:
        return r
    k = max(range(len(r)), key=lambda i: math.dist(r[0], r[i]))
    return dp(r[:k + 1])[:-1] + dp(r[k:] + r[:1])[:-1]


def _sale(d):
    """Lo que hay que separar una cara de la de detrás para que no parpadeen a d metros (profundidad de 24 bits con el plano cercano a 5 cm)."""
    return max(.045, 2.2 * d * d / (.05 * 2 ** 24))


class Casa:
    """Un edificio lejano: paredes con zócalo, huecos con su persiana, balcones, toldos y bajos, y el tejado."""

    def __init__(self, K, L, i, q, r, ojos):
        self.K, self.L, self.rr = K, L, b.azar('fondo jaen', i)
        x, z, su, al, pl, teja = q[:6]
        self.su, self.d = su, float(np.hypot(ojos[:, 0] - x, ojos[:, 1] - z).min())
        ar = .5 * sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(r, r[1:] + r[:1]))
        self.r = r if ar > 0 else r[::-1]                  # (dz, −dx) mira hacia fuera
        self.ar = abs(ar)
        rr = self.rr
        R = _rect(self.r)
        self.R = R
        llena = R and self.ar / max(4 * R[2] * R[3], 1) > .70
        self.teja = bool(teja) and llena and al < 13 and self.ar < 600 and R[3] < 8.5
        sube = R[3] * .42 * 1.0 if self.teja else 0
        self.alero = su + max(2.4 if al > 2.6 else al * .8, al - sube)
        self.alto = su + al
        self.pl = max(1, int(round((self.alero - su) / 3.0)))
        self.bloque = self.pl >= 3 and self.ar > 90
        c = _hex(rr.choice(MUROS[:5] if self.bloque and rr.random() < .6 else MUROS)) * rr.uniform(.80, .96)
        g = c.mean()
        self.muro = c * .88 + g * .12                      # el color de la calle está lavado
        self.carp = _hex(rr.choice(CARPIN)) * .9
        self.toldo = _hex(rr.choice(TOLDOS))
        self.dos = self.bloque and rr.random() < .75 or rr.random() < .3
        self.otro = np.clip(self.muro * np.array(rr.choice(((.62, .50, .40), (.80, .70, .56), (.55, .56, .58), (1.10, 1.08, 1.04)))), 0, .85)

    def pinta(self, ojos, S):
        L, K, rr = self.L, self.K, self.rr
        o = _sale(self.d)
        n = 0
        for a, c in zip(self.r, self.r[1:] + self.r[:1]):
            dx, dz = c[0] - a[0], c[1] - a[1]
            l_ = math.hypot(dx, dz)
            if l_ < .5:
                continue
            nx, nz = dz / l_, -dx / l_
            mx, mz = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
            if ((ojos[:, 0] - mx) * nx + (ojos[:, 1] - mz) * nz).max() < 1:
                continue                                   # de espaldas a toda la zona jugable
            vecino = float(L.tapa(mx + nx * 1.3, mz + nz * 1.3))
            if vecino > self.alero - .5:
                continue
            base = max(vecino, self.su - .5)
            hueco = min(float(L.hueco(mx + nx * k, mz + nz * k)) for k in (2, 6))
            if self.su + hueco > self.alto + .5:
                continue
            p = lambda u, v, w=0.0: (a[0] + dx / l_ * u + nx * w, v, a[1] + dz / l_ * u + nz * w)  # noqa: E731, B023
            f = lambda u0, u1, v0, v1, w, col, ab=None: K.cara([p(u1, v0, w), p(u0, v0, w), p(u0, v1, w), p(u1, v1, w)], col, ab)  # noqa: E731, B023
            sol = nx * SOL[0] + nz * SOL[2] > .05
            lu = [(L.al_sol(*p(l_ / 2, y, .6)) if sol else 1.0) for y in (base + .6, self.alero - .6)]
            s0, s1 = (SOMBRA + (1 - SOMBRA) * v for v in lu)
            piso2 = self.otro if self.dos and not self.bloque else None
            f(0, l_, base, self.alero, 0, self.muro * s1, self.muro * s0 * .86)
            n += 1
            if self.d > 560 and not self.bloque or l_ < 2.2:
                continue
            self.huecos(f, p, l_, base, o, s0, s1, sol, piso2, S.en(np.array([mx + nx * 9.0]), np.array([mz + nz * 9.0]), extra=9.0)[0], self.su + hueco)
            if self.teja and self.d < 330:                 # la sombra del alero
                f(0, l_, self.alero - .42, self.alero, o * .8, self.muro * s1 * (.45 if sol else .72))
        self.tejado()
        return n

    def huecos(self, f, p, l_, base, o, s0, s1, sol, piso2, a_calle, ve):
        rr, d = self.rr, self.d
        al = self.alero - self.su
        hp = al / self.pl
        if base < self.su + .5 and ve < self.su + 1.0 and d < 420 and rr.random() < .8:       # zócalo
            f(0, l_, self.su - .4, self.su + rr.choice((.5, .8, .9)), o * .6, np.clip(self.otro * .75, 0, 1) * s0)
        for k in range(self.pl):
            y0 = self.su + k * hp
            if y0 + 1.0 < base or y0 + 2.3 < ve:
                continue
            s = s0 + (s1 - s0) * ((k + .5) / self.pl)
            if self.bloque and k and d < 480:              # canto del forjado
                f(0, l_, y0 - .16, y0 + .12, o * .7, self.otro * s)
            if k == 0 and a_calle and l_ > 4 and (self.bloque or rr.random() < .30):           # bajos: cierres, escaparates y toldos
                m = max(1, int(l_ / rr.uniform(3.6, 4.8)))
                for j in range(m):
                    u, w = l_ * (j + .5) / m, l_ / m * .5 - rr.uniform(.35, .7)
                    t = rr.random()
                    c = np.array(VIDRIO) if t < .35 else _hex(rr.choice(('#8f9698', '#a7a59c', '#b9b4a6', '#6b3a36', '#55606a'))) * .8
                    f(u - w, u + w, y0 + (.35 if t < .35 else .05), y0 + 2.55, o, c * s)
                    if rr.random() < .45:
                        self.un_toldo(p, u - w - .1, u + w + .1, y0 + 2.75, 1.5, s, _hex(rr.choice(TOLDOS)) if rr.random() < .5 else self.toldo)
                continue
            terraza = self.bloque and k > 0 and l_ > 6 and d < 620
            if terraza:                                    # galería: fondo en sombra, antepecho, separaciones y algún toldo echado
                m = max(1, int(round(l_ / 4.6)))
                an = l_ / m
                for j in range(m):
                    u0, u1 = j * an + .35, (j + 1) * an - .35
                    f(u0, u1, y0 + .1, y0 + hp - .42, o, self.muro * s * .30)
                    for q in (.28, .72):
                        if rr.random() < .85:
                            u = u0 + (u1 - u0) * q
                            c = self.carp * .55 if rr.random() < .6 else np.array(VIDRIO) * 1.3
                            f(u - .62, u + .62, y0 + .15, y0 + 2.2, o * 2, c * s)
                    t = .95
                    f(u0 - .2, u1 + .2, y0 - .16, y0 + .95, t, self.muro * s * (1.0 if (k + j) % 2 or not self.dos else .96), self.muro * s * .9)
                    K = self.K
                    K.cara([p(u0 - .2, y0 - .16, t), p(u1 + .2, y0 - .16, t), p(u1 + .2, y0 - .16, 0), p(u0 - .2, y0 - .16, 0)], self.muro * .32)
                    for u, q in ((u0 - .2, 1), (u1 + .2, -1)):
                        c_ = [p(u, y0 - .16, 0), p(u, y0 - .16, t), p(u, y0 + .95, t), p(u, y0 + .95, 0)]
                        K.cara(c_ if q > 0 else c_[::-1], self.muro * s * .8)
                    if rr.random() < .32:
                        self.un_toldo(p, u0, u1, y0 + hp - .35, t + .1, s, self.toldo if rr.random() < .75 else _hex(rr.choice(TOLDOS)))
                continue
            if k and piso2 is not None:
                f(0, l_, y0, self.alero, o * .5, piso2 * s)
                piso2 = None
            m = max(1, int(l_ / (3.0 if d < 330 else 4.0)))
            balcon = k and l_ > 3.5 and d < 420 and rr.random() < .45
            for j in range(m):
                if rr.random() < .14:
                    continue
                u, w = l_ * (j + .5) / m + rr.uniform(-.2, .2), rr.choice((.5, .6, .8))
                puerta = k == 0 and rr.random() < .22 or balcon
                v0 = y0 + (.08 if puerta else 1.0)
                t = rr.random()
                c = self.carp if t < .62 else np.array(VIDRIO) * (1 + rr.random())
                if d < 300:                                # recerco claro
                    f(u - w - .12, u + w + .12, v0 - .1, y0 + 2.28, o * .9, np.clip(self.muro * 1.16, 0, .9) * s)
                f(u - w, u + w, v0, y0 + 2.16, o * 1.5, c * s)
                if t > .8 and d < 300:                     # persiana a medias
                    f(u - w, u + w, y0 + rr.uniform(1.3, 1.8), y0 + 2.16, o * 2, self.carp * s)
            if balcon:
                u0, u1, t = l_ * .12, l_ * .88, .9
                f(u0, u1, y0 - .12, y0 + .95, t, self.muro * s * 1.04)
                self.K.cara([p(u0, y0 - .12, t), p(u1, y0 - .12, t), p(u1, y0 - .12, 0), p(u0, y0 - .12, 0)], self.muro * .34)
                for u, q in ((u0, 1), (u1, -1)):
                    c_ = [p(u, y0 - .12, 0), p(u, y0 - .12, t), p(u, y0 + .95, t), p(u, y0 + .95, 0)]
                    self.K.cara(c_ if q > 0 else c_[::-1], self.muro * s * .8)
                if rr.random() < .35:
                    self.un_toldo(p, u0, u1, y0 + 2.5, 1.2, s, self.toldo)

    def un_toldo(self, p, u0, u1, y, sale, s, c):
        """Toldo de brazos: paño inclinado, a rayas o liso, y su bambalina."""
        K, n = self.K, 1
        y1 = y - sale * .55
        if self.d < 260 and self.rr.random() < .4:
            n = max(2, int((u1 - u0) / .55))
        for j in range(n):
            a, e = u0 + (u1 - u0) * j / n, u0 + (u1 - u0) * (j + 1) / n
            q = c if j % 2 == 0 else np.array((.70, .67, .58))
            K.cara([p(e, y1, sale), p(a, y1, sale), p(a, y, .03), p(e, y, .03)], q * s)
            K.cara([p(e, y1 - .22, sale), p(a, y1 - .22, sale), p(a, y1, sale), p(e, y1, sale)], q * s * .85)
        K.cara([p(u0, y1, sale), p(u1, y1, sale), p(u1, y, .03), p(u0, y, .03)], c * .30)

    def tejado(self):
        K, rr = self.K, self.rr
        y = self.alero
        if self.teja:
            tono = np.array(TEJA) * np.array([rr.uniform(.82, 1.18), rr.uniform(.85, 1.15), rr.uniform(.8, 1.25)])
            c, u, h, w = self.R
            v = np.array([-u[1], u[0]])
            vu = .42
            H, W_ = h + vu, w + vu
            cu = self.alto if self.alto > y + .5 else y + w * .4
            g = lambda s, t, q: (c[0] + u[0] * s + v[0] * t, q, c[1] + u[1] * s + v[1] * t)  # noqa: E731
            e = [g(-H, -W_, y - .06), g(H, -W_, y - .06), g(H, W_, y - .06), g(-H, W_, y - .06)]
            dos = rr.random() < .45
            k = H if dos else max(0.0, H - W_)
            A, C = g(-k, 0, cu), g(k, 0, cu)
            for j, q in enumerate(([e[1], e[0], A, C], [e[3], e[2], C, A], *(() if dos else ([e[2], e[1], C], [e[0], e[3], A])))):
                N = np.cross(np.subtract(q[1], q[0]), np.subtract(q[2], q[0]))
                K.cara(q if N[1] > 0 else [q[1], q[0]] + q[:1:-1], tono * (1, .97, .94, 1.02)[j], tono * .86)
            if dos:                                        # los piñones
                for s in (-1, 1):
                    q = [g(s * h, -w * s, y), g(s * h, w * s, y), g(s * h, 0, cu - .1)]
                    K.cara(q, self.muro * (.95 if s > 0 else .9))
                    K.cara(q[::-1], self.muro * .8)
            if y > 31:                                     # por encima del ojo se ve el vientre del alero
                K.cara(e if np.cross(np.subtract(e[1], e[0]), np.subtract(e[2], e[0]))[1] < 0 else e[::-1], self.muro * .4)
            if self.d < 420 and rr.random() < .7:          # chimenea con su remate
                s, t = rr.uniform(-.6, .6) * h, rr.choice((-.35, .35)) * w
                q = c + u * s + v * t
                K.caja(q, u, .32, .32, y + .2, cu + rr.uniform(.4, .8), self.muro * .9)
                K.caja(q, u, .42, .42, cu + .8, cu + .92, np.array(TEJA) * .8)
        else:
            r = self.r
            pts, T = b.triangula([r])
            col = np.array(TERRADO if rr.random() < .6 else (.44, .42, .38)) * rr.uniform(.85, 1.1)
            k = len(K.V)
            K.V += [(float(q[0]), y - .05, float(q[1])) for q in pts]
            K.C += [tuple(col)] * len(pts)
            for t in T:
                N = np.cross(np.subtract(K.V[k + t[1]], K.V[k + t[0]]), np.subtract(K.V[k + t[2]], K.V[k + t[0]]))
                K.T.append(tuple(k + q for q in (t if N[1] > 0 else t[::-1])))
            if self.R and self.ar > 45 and self.d < 620:
                c, u, h, w = self.R
                q = c + u * h * rr.uniform(-.4, .4)
                if self.pl >= 2 and rr.random() < .7:      # casetón de la escalera
                    K.caja(q, u, min(1.7, h * .5), min(1.4, w * .6), y, y + 2.4, self.muro * .95, np.array(TERRADO))
                if rr.random() < .5 and self.d < 420:      # depósito o aparato de aire
                    K.caja(c + u * h * rr.uniform(-.7, .7), u, .6, .5, y, y + 1.3, np.array((.50, .50, .48)))


# ------------------------------------------------------------------------------------------------ cierres de las fincas
def _ocupado(B):
    """Cuadros de medio metro en los que ya hay pared de otro módulo fuera de la zona jugable."""
    out = set()
    for (mat, modo, _), q in B.buckets.items():
        if modo == 'nb' or mat in ('mp_teja', 'flat'):
            continue
        V = np.array(q.verts).reshape(-1, 3)
        for p in q.polys:
            a = V[list(p)]
            if np.ptp(a[:, 1]) < .7 or max(abs(a[:, 0]).max(), abs(a[:, 2]).max()) < 40:
                continue
            i, j = a[:, [0, 2]].min(0), a[:, [0, 2]].max(0)
            if math.dist(i, j) < .3:
                continue
            e = a[np.argmax(np.hypot(a[:, 0] - a[0, 0], a[:, 2] - a[0, 2]))]
            n = int(math.dist((e[0], e[2]), (a[0, 0], a[0, 2])) / .5) + 1
            for t in np.linspace(0, 1, n + 1):
                out.add((int(math.floor((a[0, 0] + (e[0] - a[0, 0]) * t) / .5)), int(math.floor((a[0, 2] + (e[2] - a[0, 2]) * t) / .5))))
    return out


def _lindes(L, S):
    """Líneas de fachada de las fincas: las de ja_suelo dentro del ámbito, y el borde de la acera en las calles de fuera. Van a pasos de un metro."""
    T = JC.trazado()['capas']
    out = []
    for c in T:
        if c['tipo'] != 'parcela':
            continue
        r = c['anillo']
        q = np.concatenate([np.stack([np.linspace(p[0], e[0], max(2, int(math.dist(p, e))) + 1)[:-1], np.linspace(p[1], e[1], max(2, int(math.dist(p, e))) + 1)[:-1]], 1) for p, e in zip(r, r[1:] + r[:1])] + [np.array(r[:1], float)])
        out.append((q, b.area(r) > 0))
    for i, (cl, q, g, nn, ac) in enumerate(S.l):
        if cl == 'via' or not any(ac):
            continue
        q = _paso(q, 1.0)
        g, nn = _normal(q)
        for lado, an in ((1, ac[0]), (-1, ac[1])):
            o = lado * (q[:, 2] + an + .1)
            e = np.stack([q[:, 0] + nn[:, 0] * o, q[:, 1] + nn[:, 1] * o], 1)
            out.append((e if lado > 0 else e[::-1], None))
    return out


def cierres(B, K, L, S):
    """Tapias, setos, verjas sobre murete y portones, finca a finca: cada 9 a 20 m cambia el acabado."""
    hay = _ocupado(B)
    T = [c['tipo'] == 'parcela' for c in JC.trazado()['capas']] + [False]
    n = 0
    for h, (p, _) in enumerate(_lindes(L, S)):
        u = np.diff(p, axis=0)
        l_ = np.hypot(*u.T)
        p, u, l_ = p[np.r_[True, l_ > .05]], u[l_ > .05], l_[l_ > .05]
        if len(u) < 2:
            continue
        u, q = u / l_[:, None], (p[:-1] + p[1:]) / 2         # se mira en el centro de cada metro: así la tapia llega hasta la esquina
        nn = np.stack([-u[:, 1], u[:, 0]], 1)
        x, z = q.T
        ve = L.hueco(x, z) < 2.1
        for k in np.flatnonzero(ve[:-1] & ~ve[1:]):            # un corte de menos de cuatro metros entre dos tramos que asoman no es un corte
            j = k + 1 + np.flatnonzero(ve[k + 1:k + 5])
            if len(j):
                ve[k:j[0]] = True
        ok = (JC.cerca(x, z) > CERCA) & ve & ~S.en(x, z, extra=.3)
        for s in (-2.2, 0, 2.2):                           # una fachada en la linde hace de cierre
            ok &= L.tapa(x + nn[:, 0] * s, z + nn[:, 1] * s) < -50
        en = _fuera(x, z)
        if not en.all():
            ok &= np.array([e or not any((int(math.floor(x_ / .5)) + a, int(math.floor(z_ / .5)) + c) in hay for a in (-1, 0, 1) for c in (-1, 0, 1)) for (x_, z_), e in zip(q, en)])
            t = np.array(T)                                # dentro del ámbito, solo la linde que da a una acera
            ok &= en | ~(t[JC.capa_en(x - nn[:, 0] * 1.2, z - nn[:, 1] * 1.2)] & t[JC.capa_en(x + nn[:, 0] * 1.2, z + nn[:, 1] * 1.2)])
        campo = (L._bil(L.color, x, z).mean(-1) < .11) & ((z > 290) | (x > 170) & (z < 30) & (z > -100))     # pinar o monte: sin tapia
        ok &= ~campo & (z < 300)
        k, N, rr = 0, len(q), b.azar('cierre jaen', h)
        while k < N:
            if not ok[k]:
                k += 1
                continue
            e = k + 1
            tope = rr.randint(9, 20)
            while e < N and ok[e] and e - k < tope and np.dot(u[k], u[e]) > .97:
                e += 1
            if math.dist(p[k], p[e]) > 1.2:
                n += _cierre(K, L, p[k], p[e], rr)
            k = e
    return n


def _cierre(K, L, a, c, rr):
    u = (c - a) / math.dist(a, c)
    l_ = math.dist(a, c)
    y0, y1 = (float(v) for v in L.y(np.array([a[0], c[0]]), np.array([a[1], c[1]])))
    y = lambda s: y0 + (y1 - y0) * s / l_  # noqa: E731
    en = lambda s: a + u * s  # noqa: E731

    nu = np.array([-u[1], u[0]])
    me = (a + c) / 2
    dist = float(JC.cerca(*me)[0])
    frente = (OJOS[:, 0] - me[0]) * nu[0] + (OJOS[:, 1] - me[1]) * nu[1]
    caras_ = [s for s in (1, -1) if (frente * s).max() > 1]  # solo el lado que se ve desde donde se juega

    def tramo(s0, s1, v0, v1, g, col, tapa=None, abajo=None):
        v = nu * g / 2
        p, q = en(s0), en(s1)
        for s in caras_:
            A, C = (p + v * s, q + v * s) if s > 0 else (q + v * s, p + v * s)
            yA, yC = (y(s0), y(s1)) if s > 0 else (y(s1), y(s0))
            K.cara([(A[0], yA + v0, A[1]), (C[0], yC + v0, C[1]), (C[0], yC + v1, C[1]), (A[0], yA + v1, A[1])], col, abajo)
        t = [(p[0] + v[0], y(s0) + v1, p[1] + v[1]), (q[0] + v[0], y(s1) + v1, q[1] + v[1]), (q[0] - v[0], y(s1) + v1, q[1] - v[1]), (p[0] - v[0], y(s0) + v1, p[1] - v[1])]
        N = np.cross(np.subtract(t[1], t[0]), np.subtract(t[2], t[0]))
        K.cara(t if N[1] > 0 else t[::-1], col if tapa is None else tapa)

    def seto(s1, v0, v1, g):
        """Recortado hace meses: un cuerpo seguido con la copa ondulada, el hombro redondo y el verde a manchas."""
        m = max(2, int(s1 / (1.0 if dist < 90 else 2.1 if dist < 180 else 5)))
        al, pa = [v1 + rr.uniform(-.1, .1) for _ in range(m + 1)], [g / 2 * rr.uniform(.86, 1.14) for _ in range(m + 1)]

        def q(k, s, off, h):
            p = en(s1 * k / m) + nu * s * off
            return (p[0], y(s1 * k / m) + h, p[1])

        def pon(p, n, c, abajo=None):                      # los dos primeros vértices, abajo; se le da la vuelta si mira al revés
            N = np.cross(np.subtract(p[1], p[0]), np.subtract(p[2], p[0]))
            K.cara(p if np.dot(N, n) > 0 else [p[1], p[0], p[3], p[2]], c, abajo)
        for k in range(m):
            t, e = verde * rr.uniform(.78, 1.25), k + 1
            for s in caras_:
                n = (nu[0] * s, .3, nu[1] * s)
                if dist < 90:
                    t2, me = verde * rr.uniform(.85, 1.35), (v0 + v1) / 2 + rr.uniform(-.15, .15)
                    pon([q(k, s, pa[k], v0), q(e, s, pa[e], v0), q(e, s, pa[e] * 1.06, me), q(k, s, pa[k] * 1.06, me)], n, t, t * .6)
                    pon([q(k, s, pa[k] * 1.06, me), q(e, s, pa[e] * 1.06, me), q(e, s, pa[e], al[e] - .22), q(k, s, pa[k], al[k] - .22)], n, t2)
                else:
                    pon([q(k, s, pa[k], v0), q(e, s, pa[e], v0), q(e, s, pa[e], al[e] - .22), q(k, s, pa[k], al[k] - .22)], n, t, t * .65)
                if dist < 180:
                    pon([q(k, s, pa[k], al[k] - .22), q(e, s, pa[e], al[e] - .22), q(e, s, pa[e] * .6, al[e]), q(k, s, pa[k] * .6, al[k])], n, t * 1.45)
            w = .6 if dist < 180 else 1
            d = 0 if dist < 180 else .22
            pon([q(k, 1, pa[k] * w, al[k] - d), q(k, -1, pa[k] * w, al[k] - d), q(e, -1, pa[e] * w, al[e] - d), q(e, 1, pa[e] * w, al[e] - d)], (0, 1, 0), t * 1.75)
        if dist < 120:
            for k, s in ((0, -1), (m, 1)):
                pon([q(k, 1, pa[k], v0), q(k, -1, pa[k], v0), q(k, -1, pa[k] * .8, al[k]), q(k, 1, pa[k] * .8, al[k])], (u[0] * s, 0, u[1] * s), verde, verde * .6)
    c0 = _hex(rr.choice(MUROS)) * rr.uniform(.72, .9)
    verde = np.array((.052, .074, .026)) * rr.uniform(1.0, 1.55)
    t = rr.random()
    porton = l_ > 7 and rr.random() < .6
    s1 = l_ - rr.uniform(3.2, 4.0) if porton else l_
    if t < .30 or l_ < 3:                                  # tapia entera (y los trozos cortos: un seto de un metro es un taco)
        h = rr.uniform(1.5, 2.1)
        tramo(0, s1, -.3, h, .2, c0, c0 * .8, c0 * .8)
    elif t < .62:                                          # murete y seto
        h = rr.uniform(.6, 1.0)
        tramo(0, s1, -.3, h, .2, c0, abajo=c0 * .8)
        seto(s1, h - .1, h + rr.uniform(.7, 1.2), .55)
    elif t < .85:                                          # murete con verja: de lejos, un velo oscuro entre machones
        h = rr.uniform(.7, 1.1)
        tramo(0, s1, -.3, h, .2, c0, abajo=c0 * .8)
        m = max(1, int(s1 / 3.2))
        for j in range(m + 1):
            s = min(s1 - .18, s1 * j / m)
            tramo(max(0, s), max(0, s) + .34, h, h + 1.0, .3, c0)
        f = rr.choice(((.10, .12, .10), (.30, .30, .29), (.06, .09, .075)))
        for v in (.25, .55, .85) if dist < 200 else (.5,):
            tramo(0, s1, h + v, h + v + .07, .04, np.array(f))
    else:                                                  # seto alto de ciprés
        seto(s1, -.1, rr.uniform(1.7, 2.3), .8)
    if porton:
        c1 = _hex(rr.choice(CARPIN)) * .85
        tramo(s1, s1 + .3, -.2, 2.2, .34, c0)
        tramo(l_ - .3, l_, -.2, 2.2, .34, c0)
        tramo(s1 + .3, l_ - .3, .05, 1.95, .08, c1)
    return 1


# ------------------------------------------------------------------------------------------------ farolas, coches y copas
def _farola(K, x, y, z, u, doble=False):
    """Báculo de 8 m con brazo hacia u."""
    c = np.array((.30, .31, .31))
    for k in range(3):
        a0, a1 = 2 * math.pi * k / 3, 2 * math.pi * (k + 1) / 3
        q = [(x + .085 * math.cos(a), z + .085 * math.sin(a)) for a in (a0, a1)]
        t = [(x + .045 * math.cos(a), z + .045 * math.sin(a)) for a in (a0, a1)]
        K.cara([(t[0][0], y + 8, t[0][1]), (t[1][0], y + 8, t[1][1]), (q[1][0], y, q[1][1]), (q[0][0], y, q[0][1])], c)
    for s in ((1, -1) if doble else (1,)):
        v = np.array(u) * s
        K.caja(np.array([x, z]) + v * .75, v, .75, .04, y + 7.93, y + 8.0, c)
        K.caja(np.array([x, z]) + v * 1.6, v, .34, .13, y + 7.86, y + 7.98, np.array((.40, .41, .42)))


def _coche(K, x, y, z, u, col, furgon=False):
    """Turismo o furgoneta de líneas sencillas: carrocería, cabina más estrecha que la cintura, lunas, pilotos, ruedas, bajos oscuros y su sombra."""
    u, col = np.asarray(u, float), np.asarray(col, float)
    v = np.array([-u[1], u[0]])
    L2, W2 = (2.45, .95) if furgon else (2.05, .88)
    if furgon:
        perfil = [(-L2, .30), (-L2, 1.05), (-L2 + .05, 1.95), (1.1, 1.98), (1.85, 1.12), (L2, .95), (L2, .32)]
        bajo, alto, luna = (0, 1, 4, 5, 6), (1, 2, 3, 4), ((.55, 1.18), (.55, 1.72), (1.12, 1.74), (1.58, 1.18))
    else:
        perfil = [(-L2, .28), (-L2, .80), (-L2 + .10, 1.0), (-L2 + .48, 1.42), (.22, 1.46), (1.05, .98), (L2 - .10, .78), (L2, .30)]
        bajo, alto, luna = (0, 1, 2, 5, 6, 7), (2, 3, 4, 5), ((-L2 + .42, 1.04), (-L2 + .66, 1.36), (.18, 1.40), (.80, 1.03))
    an = lambda h: W2 * (1 - (.07 if furgon else .20) * min(1.0, max(0.0, (h - 1.0) / .46)))  # noqa: E731
    g = lambda s, h, t: (x + u[0] * s + v[0] * t, y + h, z + u[1] * s + v[1] * t)  # noqa: E731
    vidrio, goma = np.array((.035, .042, .05)), np.array((.020, .020, .022))
    d = float(JC.cerca(x, z)[0])
    for (s0, h0), (s1, h1) in zip(perfil[:-1], perfil[1:]):
        w0, w1 = an(h0), an(h1)
        cristal = min(h0, h1) > .9 and abs(h1 - h0) > .4 and not (furgon and s1 < 0)
        if cristal and d < 130:                              # la luna, metida entre sus montantes
            K.cara([g(s0, h0, -w0), g(s0, h0, w0), g(s1, h1, w1), g(s1, h1, -w1)], col * .8)
            m = np.array([h0 - h1, s1 - s0]) / math.hypot(h1 - h0, s1 - s0) * .05
            a0, a1 = ((s0 + (s1 - s0) * k + m[0], h0 + (h1 - h0) * k + m[1]) for k in (.1, .9))
            K.cara([g(*a0, -w0 + .09), g(*a0, w0 - .09), g(*a1, w1 - .09), g(*a1, -w1 + .09)], vidrio)
        else:
            K.cara([g(s0, h0, -w0), g(s0, h0, w0), g(s1, h1, w1), g(s1, h1, -w1)], vidrio if cristal else col)
    K.cara([g(-L2 + .12, .03, -W2 + .07), g(-L2 + .12, .03, W2 - .07), g(-L2 + .12, .36, W2 - .07), g(-L2 + .12, .36, -W2 + .07)], goma)      # bajos: el coche pisa el suelo
    K.cara([g(L2 - .12, .36, -W2 + .07), g(L2 - .12, .36, W2 - .07), g(L2 - .12, .03, W2 - .07), g(L2 - .12, .03, -W2 + .07)], goma)
    if d < 130:
        for t in (-W2 + .2, W2 - .2):
            K.cara([g(-L2 - .05, .66, t - .16), g(-L2 - .05, .66, t + .16), g(-L2 - .05, .80, t + .16), g(-L2 - .05, .80, t - .16)], (.22, .012, .010))
            K.cara([g(L2 + .03, .74, t - .17), g(L2 + .03, .74, t + .17), g(L2 + .03, .60, t + .17), g(L2 + .03, .60, t - .17)], (.55, .55, .52))
    for s in [s for s in (1, -1) if ((OJOS[:, 0] - x) * v[0] * s + (OJOS[:, 1] - z) * v[1] * s).max() > 0]:
        gira = lambda q: q if s < 0 else q[::-1]  # noqa: E731
        K.cara(gira([g(*perfil[k], an(perfil[k][1]) * s) for k in bajo]), col * .92)
        K.cara(gira([g(*perfil[k], an(perfil[k][1]) * s) for k in alto]), col * .88)
        K.cara(gira([g(a, h, (an(h) + .045) * s) for a, h in luna]), vidrio)
        K.cara(gira([g(-L2 + .12, .03, (W2 - .07) * s), g(-L2 + .12, .36, (W2 - .07) * s), g(L2 - .12, .36, (W2 - .07) * s), g(L2 - .12, .03, (W2 - .07) * s)]), goma)
        if d < 170:
            for r in (-L2 + .78, L2 - .74):
                K.cara(gira([g(r - .32 * math.cos(2 * math.pi * k / 8 + .39), .33 + .32 * math.sin(2 * math.pi * k / 8 + .39), (W2 + .04) * s) for k in range(8)]), goma)
                if d < 110:
                    K.cara(gira([g(r - .19 * math.cos(math.pi * k / 2), .33 + .19 * math.sin(math.pi * k / 2), (W2 + .09) * s) for k in range(4)]), (.30, .30, .31))
    K.cara([g(-L2 - .1, .05, W2 + .15), g(L2 + .1, .05, W2 + .15), g(L2 + .1, .05, -W2 - .15), g(-L2 - .1, .05, -W2 - .15)], (.022, .022, .024))


DENTRO = (                                                 # eje de las calles de ja_suelo que se ven desde la zona jugable, y si hay coches a los dos lados
    ([(27.2, -190), (29.5, -150), (31, -118), (32, -102)], (1, 1)),
    ([(-47.7, -190), (-47, -150), (-46.4, -104)], (1, 1)),
    ([(-180, -90), (-112, -90)], (1, 1)),
    ([(-100, -94), (-56, -94.5)], (0, 1)),
    ([(-180, -32), (-114, -21)], (1, 0)),
    ([(-180, 70), (-116, 82)], (1, 1)),
    ([(-65, 110), (-80, 190)], (1, 1)),
    ([(64, -95), (150, -92)], (1, 1)),
    ([(66, 41), (176, 59)], (1, 0)),
    ([(11, 84), (4, 120), (-8, 160), (-17, 190)], (1, 1)),
)


def _orillas(q, nn):
    """Medio ancho de la calzada de ja_suelo a cada lado del eje, medido sobre sus capas: (+n, −n)."""
    d = np.arange(0, 22, .25)
    out = []
    for s in (1, -1):
        X, Z = q[:, :1] + nn[:, :1] * d * s, q[:, 1:2] + nn[:, 1:2] * d * s
        m = JC.en_calzada(X.ravel(), Z.ravel()).reshape(X.shape)
        e = np.where(m.all(1), 99.0, d[np.argmin(m, 1)])
        out.append(e)
    return np.stack(out, 1)


def muebles(K, L, S, ctx):
    """Farolas al tresbolillo y coches aparcados en fila con huecos, en las calles de dentro y de fuera."""
    nf = nc = 0
    cerca = []
    filas = [(_paso([(*p, 0) for p in l], 1.0), None, co, True) for l, co in DENTRO]
    de = [-1] * len(filas) + [i for i, c in enumerate(S.l) if c[0] != 'via' and c[1][:, 1].min() < 300]
    filas += [(_paso(S.l[i][1], 1.0), None, (1, 1), False) for i in de[len(filas):]]
    for h, (q, _, co, dentro) in enumerate(filas):
        g, nn = _normal(q)
        hw = _orillas(q, nn) if dentro else np.repeat(q[:, 2:3], 2, 1)
        rr = b.azar('muebles jaen', h)
        s, lado = rr.uniform(4, 12), rr.choice((1, -1))
        while s < len(q) - 2:
            k = int(s)
            o = lado * (hw[k, 0 if lado > 0 else 1] + .7)
            x, z = q[k, 0] + nn[k, 0] * o, q[k, 1] + nn[k, 1] * o
            if L.hueco(x, z) < 6.5 and abs(o) < 20 and (dentro or _fuera(x, z)) and not S.en(np.array([x]), np.array([z]), de[h], .3)[0] and not (dentro and JC.en_calzada(x, z)[0]) and JC.cerca(x, z)[0] > 22 and L.tapa(x, z) < 0:
                _farola(K, x, float(L.y(x, z)), z, nn[k] * -lado, False)
                nf += 1
            s += rr.uniform(23, 27)
            lado = -lado
        for lado, hay in ((1, co[0]), (-1, co[1])):
            if not hay:
                continue
            s = rr.uniform(3, 9)
            while s < len(q) - 4:
                k = int(s)
                s += rr.uniform(5.0, 6.2) if rr.random() < .62 else rr.uniform(7, 17)
                furgon = rr.random() < .12
                s += 1.1 if furgon else 0
                o = lado * (hw[k, 0 if lado > 0 else 1] - 1.12)
                if abs(o) > 20 or abs(o) < 1.6:
                    continue
                x, z = q[k, 0] + nn[k, 0] * o, q[k, 1] + nn[k, 1] * o
                if L.hueco(x, z) > 1.3 or not dentro and (not _fuera(x, z, 3) or z < -460 or S.en(np.array([x]), np.array([z]), de[h], 5.0)[0]):
                    continue
                if JC.cerca(x, z)[0] < 24 or dentro and not JC.en_calzada(x, z)[0]:
                    continue
                u = g[k] * (1 if rr.random() < .8 else -1) * lado
                luz = float(L.soleado(x, z))
                col = np.array(rr.choice(COCHES)) * (luz + (1 - luz) * SOMBRA)
                nc += 1
                cerca.append((float(JC.cerca(x, z)[0]), x, z, u, col, furgon, nc))
    # los de las bocacalles, que es donde apunta una mira, son los coches del kit; los demás, de líneas sencillas
    cerca.sort(key=lambda q: q[0])
    rr, chapa = b.azar('chapa jaen'), []
    for k, (d, x, z, u, col, furgon, i) in enumerate(cerca):
        pid = 'mp_furgon_01' if furgon else ('mp_coche_01', 'mp_coche_03', 'mp_coche_02')[i % 3]
        if k < DEL_KIT and pid in ctx.kit:
            chapa = chapa or rr.sample(COCHES[1:], len(COCHES) - 1)        # no se repite un color hasta gastarlos todos
            base = chapa.pop()
            ctx.prop(pid, x, z, math.atan2(u[0], u[1]), apoyo=(3.35, 1.7) if furgon else (2.5, 1.45), suelo=L.y, y=float(L.y(x, z)), color=[round(v, 3) for v in base])
        else:
            _coche(K, x, float(L.y(x, z)), z, u, col, furgon)
    # el aparcamiento de la avenida
    rr = b.azar('aparca jaen')
    for f in range(4):
        for j in range(9):
            if rr.random() < .35:
                continue
            x, z = -8 + f * 9.5 - .25 * j * 4.4 * .9, 220 + j * 4.6 + f * 2
            if L.hueco(x, z) < 1.3:
                _coche(K, x, float(L.y(x, z)) + .02, z, (.97, .24), np.array(rr.choice(COCHES)), rr.random() < .1)
                nc += 1
    return nf, nc


def copas(L, S, ctx, casas):
    """Los pinos y los árboles de jardín, uno a uno donde los da el LiDAR, con plantas del kit que ya trae el mapa y tienen impostor."""
    A = getattr(ctx, 'arboles', None)
    if A is None:
        A = ctx.arboles = {}
    alto = {'mp_pino_01': 11.70, 'mp_pino_02': 12.46, 'mp_palmera_canaria': 10.32, 'mp_adelfa': 2.58}
    x0, z0, x1, z1 = ctx.ficha.caja
    ya = np.array([(p['pos'][0], p['pos'][2]) for p in ctx.props if 'pino' in p['id'] or 'morera' in p['id']] or [(1e6, 1e6)])
    n = 0

    def pon(q, x, z, h, rr):
        y = float(L.y(x, z))
        A.setdefault(q, []).extend([round(x, 2), round(y - .10, 2), round(z, 2), round(rr.uniform(0, 6.28), 2), round(min(1.3, max(.30, h / alto[q])), 2)])
    for i, (x, z, h, pino) in enumerate(L.d['arboles'].tolist()):
        if not (CAJA[0] < x < CAJA[2] and CAJA[1] < z < CAJA[3]) or JC.cerca(x, z)[0] < 14 or L.tapa(x, z) > -50:
            continue
        if np.hypot(ya[:, 0] - x, ya[:, 1] - z).min() < 5 or S.en(np.array([x]), np.array([z]), extra=-.6)[0]:
            continue
        if not _fuera(x, z) and JC.en_calzada(x, z)[0]:
            continue
        rr = b.azar('copa jaen', i)
        junto = math.hypot(max(x0 - x, 0, x - x1), max(z0 - z, 0, z - z1)) < 47        # a menos de 45 m de la caja del juego cargan también su modelo: solo los pinos que ya van
        if h < 3.4:
            if junto:
                continue
            q = 'mp_adelfa'
        else:
            q = 'mp_palmera_canaria' if not junto and not pino and h > 4.5 and z < 190 and rr.random() < .22 else rr.choice(('mp_pino_01', 'mp_pino_02'))
        pon(q, x, z, h * rr.uniform(1.0, 1.15), rr)
        n += 1
    # los arbolitos de acera de la avenida, en fila a los dos lados
    for cl, q, g, nn, ac in S.l:
        if cl != 'avenida' or not any(ac):
            continue
        q = _paso(q, 13.0)
        g, nn = _normal(q)
        for k in range(1, len(q) - 1):
            for lado in (1, -1):
                rr = b.azar('acera jaen', k, lado)
                o = lado * (q[k, 2] + 1.3)
                x, z = q[k, 0] + nn[k, 0] * o, q[k, 1] + nn[k, 1] * o
                if rr.random() < .15 or z > -190 or S.en(np.array([x]), np.array([z]), extra=1.0)[0]:
                    continue
                pon('mp_adelfa', x, z, rr.uniform(3.2, 4.4), rr)
                n += 1
    return n


# ------------------------------------------------------------------------------------------------ el bloque de las galerías
def galerias(K, L):
    """La fachada larga del bloque blanco del norte (lo levanta ja_edif_norte liso): tres cuerpos con galerías de arcos rebajados, dos tonos, persianas,
    toldos y tejado de teja, separados un palmo de su pared."""
    suyas = {p['id']: p for p in D.catastro()['partes'] if p['id'].startswith(BLOQUE)}
    hueso, tostado, blanco = _hex('#e9e1cf') * .92, _hex('#c8a57c') * .9, _hex('#f2eee4') * .9
    for num, (a, c), n in ((4, ((47.6, -145.4), (77.1, -136.1)), 3), (5, ((76.4, -133.5), (117.3, -121.2)), 3), (6, ((116.5, -118.6), (145.8, -109.4)), 4)):
        q = suyas.get(f'{BLOQUE}_part{num}')
        if q is None:
            continue
        rr = b.azar('galerias', num)
        su, al = q['suelo'], q['alto'][1]
        y1 = su + al - .30
        l_ = math.dist(a, c)
        ux, uz = (c[0] - a[0]) / l_, (c[1] - a[1]) / l_
        # el frente mira a la plaza: hacia +z
        nx, nz = -uz, ux
        p = lambda u, v, w=0.0: (a[0] + ux * u + nx * w, v, a[1] + uz * u + nz * w)  # noqa: E731, B023
        f = lambda u0, u1, v0, v1, w, col, ab=None: K.cara([p(u0, v0, w), p(u1, v0, w), p(u1, v1, w), p(u0, v1, w)], col, ab)  # noqa: E731, B023
        pd = _Pan(K, p)
        hp = (y1 - su) / n
        m = int(round(l_ / 5.6))
        an = l_ / m
        f(0, l_, su - .5, y1, .34, hueso, hueso * .85)     # tapa la pared lisa y sus ventanitas
        for u0, u1, s in ((0, 0, -1), (l_, l_, 1)):        # cantos
            e = [p(u0, su - .5, 0), p(u0, su - .5, .34), p(u0, y1, .34), p(u0, y1, 0)]
            K.cara(e if s < 0 else e[::-1], hueso * .8)
        for j in range(m):
            cuerpo = j % 4 in (1, 2)                       # de dos en dos, los cuerpos de galería sobresalen y van en otro tono
            u0, u1 = j * an, (j + 1) * an
            to = tostado if cuerpo else blanco
            f(u0 + .02, u1 - .02, su - .4, y1, .46, to, to * .86)
            for k in range(n):
                y0 = su + k * hp
                ba = k == 0
                # hueco de la galería, en sombra, con su arco rebajado
                h1, w0, w1 = hp - (.55 if hp > 3.2 else .34), u0 + .45, u1 - .45
                arco = [(w0, y0 + .05), (w1, y0 + .05), (w1, y0 + h1 - .45), (w0 + (w1 - w0) * .82, y0 + h1 - .14), (w0 + (w1 - w0) * .5, y0 + h1), (w0 + (w1 - w0) * .18, y0 + h1 - .14), (w0, y0 + h1 - .45)]
                K.cara([p(u, v, .53) for u, v in arco], to * .17, to * .26)
                # dentro: balconera con la persiana a su altura y ventana
                for q0, q1 in ((.08, .46), (.58, .92)):
                    r0, r1 = w0 + (w1 - w0) * q0, w0 + (w1 - w0) * q1
                    baja = rr.choice((1, 1, 1, .6, .35, 0))
                    v0, v1 = y0 + (.1 if q0 < .3 else .9), y0 + 2.1
                    f(r0, r1, v0, v1, .58, np.array(VIDRIO) * 1.2)
                    if baja:
                        f(r0, r1, v1 - (v1 - v0) * baja, v1, .62, _hex(rr.choice(('#d9d3c4', '#8a6a4f', '#c9c2b2', '#6b4a36'))) * .42)
                # antepecho: peto macizo o barandilla oscura, y losa volada
                t = 1.25 if cuerpo else .85
                if not ba:
                    pe = to * 1.02 if (j + k) % 3 else np.array((.62, .60, .55))
                    f(u0 + .25, u1 - .25, y0 - .20, y0 + .92, t, pe * (.97 + .06 * rr.random()), pe * .84)
                    K.cara([p(u0 + .25, y0 - .20, .46), p(u1 - .25, y0 - .20, .46), p(u1 - .25, y0 - .20, t), p(u0 + .25, y0 - .20, t)], to * .30)
                    K.cara([p(u0 + .25, y0 + .92, t), p(u1 - .25, y0 + .92, t), p(u1 - .25, y0 + .92, t - .14), p(u0 + .25, y0 + .92, t - .14)], to)
                    for u, s in ((u0 + .25, -1), (u1 - .25, 1)):
                        e = [p(u, y0 - .2, .46), p(u, y0 - .2, t), p(u, y0 + .92, t), p(u, y0 + .92, .46)]
                        K.cara(e if s < 0 else e[::-1], to * .78)
                if rr.random() < (.26 if not ba else .12):  # toldo, más o menos echado
                    pd.toldo(u0 + .4, u1 - .4, y0 + hp - .42, .55, rr.uniform(.9, 1.6) + (t - .5), _hex(rr.choice(TOLDOS)) * .8, rr.random() < .3)
                elif not ba and rr.random() < .30:         # ropa tendida o una estera
                    r = rr.uniform(u0 + .6, u1 - 2.0)
                    f(r, r + rr.uniform(.7, 1.3), y0 + .15, y0 + .98, t + .06, np.array(rr.choice(((.55, .55, .52), (.20, .28, .38), (.45, .16, .12), (.42, .38, .24)))))
        f(0, l_, y1 - .32, y1 + .06, .62, tostado * .95)   # cornisa
        K.cara([p(0, y1 - .32, .34), p(l_, y1 - .32, .34), p(l_, y1 - .32, .62), p(0, y1 - .32, .62)], hueso * .3)
        # tejado a dos aguas por encima del peto
        r = q['anillos'][0]
        R = _rect(r)
        ce, u, h, w = R
        v = np.array([-u[1], u[0]])
        g = lambda s, t, y: (ce[0] + u[0] * s + v[0] * t, y, ce[1] + u[1] * s + v[1] * t)  # noqa: E731, B023
        H, W_, ye, yc = h + .3, w + .75, y1 + .05, y1 + .05 + w * .30
        t_ = np.array(TEJA) * rr.uniform(.85, 1.05)
        for s in (1, -1):
            k = 10                                         # por paños, cada uno con su tono: un faldón de 40 m de un solo color canta
            for j in range(k):
                s0, s1 = -H + 2 * H * j / k, -H + 2 * H * (j + 1) / k
                e = [g(s1, W_ * s, ye), g(s0, W_ * s, ye), g(s0, 0, yc), g(s1, 0, yc)]
                N = np.cross(np.subtract(e[1], e[0]), np.subtract(e[2], e[0]))
                K.cara(e if N[1] > 0 else [e[1], e[0], e[3], e[2]], t_ * rr.uniform(.88, 1.1), t_ * .84)
            e = [g(s * (h - .05), -w * s, y1), g(s * (h - .05), w * s, y1), g(s * (h - .05), 0, yc - .05)]
            K.cara(e, blanco * .9)
            K.cara(e[::-1], blanco * .6)
        for j in range(3):                                 # chimeneas y antenas
            s = rr.uniform(-.8, .8) * h
            K.caja(ce + u * s + v * rr.uniform(-.3, .3) * w, u, .45, .4, yc - .5, yc + 1.0, blanco * .85, np.array(TEJA))


class _Pan:
    def __init__(self, K, p):
        self.K, self.p = K, p

    def toldo(self, u0, u1, y, w0, w1, c, rayas):
        K, p = self.K, self.p
        y1 = y - (w1 - w0) * .7
        n = max(2, int((u1 - u0) / .6)) if rayas else 1
        for j in range(n):
            a, e = u0 + (u1 - u0) * j / n, u0 + (u1 - u0) * (j + 1) / n
            q = c if j % 2 == 0 else np.array((.66, .63, .55))
            K.cara([p(a, y1, w1), p(e, y1, w1), p(e, y, w0), p(a, y, w0)], q)
            K.cara([p(a, y1 - .24, w1), p(e, y1 - .24, w1), p(e, y1, w1), p(a, y1, w1)], q * .82)
        K.cara([p(u1, y1, w1), p(u0, y1, w1), p(u0, y, w0), p(u1, y, w0)], c * .3)


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    L = Lejos(ctx)
    S = Calles(L)
    t0 = B.tri_count
    ns, nc = suelo(B, L), calles(B, L, S)
    ojos = OJOS
    grupos = {}
    d = L.d
    nh = 0
    for i, q in enumerate(d['casas'].tolist()):
        if L.suyo[i] or not (CAJA[0] - 20 < q[0] < CAJA[2] + 20 and CAJA[1] - 20 < q[1] < CAJA[3] + 20):
            continue
        r = _simple([tuple(v) for v in d['anillos'][int(q[6]):int(q[6] + q[7])].tolist()])
        if len(r) < 3:
            continue
        K = grupos.setdefault(_celda(q[0], q[1]), Caras())
        Casa(K, L, i, q, r, ojos).pinta(ojos, S)
        nh += 1
    th = sum(len(K.T) for K in grupos.values())
    K = grupos.setdefault((40, 0), Caras())
    k0 = len(K.T)
    galerias(K, L)
    tg = len(K.T) - k0
    X = Caras()                                            # cierres, farolas y coches: van sueltos y se reparten por celdas al final
    nt = cierres(B, X, L, S)
    nf, nco = muebles(X, L, S, ctx)
    V = np.array(X.V)
    for t in X.T:
        c = V[t[0]]
        G = grupos.setdefault(_celda(c[0], c[2]), Caras())
        k = len(G.V)
        G.V += [X.V[j] for j in t]
        G.C += [X.C[j] for j in t]
        G.T.append((k, k + 1, k + 2))
    for w, K in sorted(grupos.items()):
        _vuelca(B, K, w)
    na = copas(L, S, ctx, d['casas'])
    print(f'[ja_fondo] {B.tri_count - t0} triángulos: suelo {ns}, calles {nc}, {nh} casas {th}, galerías {tg}, cierres/farolas/coches {len(X.T)} ({nt} cierres, {nf} farolas, {nco} coches); {na} copas')
