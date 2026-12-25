"""Suelo del pueblo: calles, patios, bancales y ladera, con sus muros, la escalinata y todo lo menudo que se pisa.

Reparto con los demás módulos (notas/terreno.md):
  * dibuja todas las zonas de datos.zonas_suelo() y, dentro de CAJA, también el terreno natural (tipo 'campo');
  * lo que otro módulo pone en ZONAS_SUELO se recorta de aquí, y los muros que tocan una zona reservada entera los pone él;
  * tapias, contenciones y pretiles de datos.muros().

Cómo está hecha la malla:
  * cada zona se triangula aparte, con puntos a lo largo del eje de su calle; los bordes se parten igual a los dos lados y
    comparten cota y normal, así que no hay grietas; donde hay escalón de verdad, una cara vertical lo cierra;
  * el adoquín sigue el eje: U cruza la calle (el lado largo de la pieza, como en las fotos) y V va a lo largo. En los quiebros
    fuertes y en las bocas de calle hay un remate de cuatro hiladas grises, que es donde cambia la dirección del aparejo;
  * el tinte por vértice pinta lo que se ve en las fotos 039, 047 y 048: centro pulido y claro, rodadas grises, bordes rojos.
"""
import math
from collections import defaultdict

import numpy as np

from lvl import geo

from . import base as b
from . import terreno_piezas as pz

CAJA = (-112.0, -142.0, 112.0, 142.0)        # dentro: todo el terreno; fuera, el campo es de entorno.py
LEJOS = (-160.0, -185.0, 150.0, 185.0)       # hasta aquí llegan las calles y patios de alrededor (malla gruesa)
PIEZA = 0.225                                # paso del adoquín; las hiladas van cada media pieza
HILADA = PIEZA / 2
FRANJA = 4 * HILADA                          # ancho del remate gris
JUNTO = 0.07                                 # dos suelos con menos diferencia de cota que esto se cosen

# capa de rodadura distinta de la que da datos.py
MATERIAL = {'carretera_so': 'alb_tierra', 'talud': 'alb_cemento', 'graderio_1': 'alb_tierra', 'graderio_2': 'alb_tierra', 'graderio_3': 'alb_tierra',
            'graderio_4': 'alb_tierra', 'rambla_molinos': 'gravel'}
# trozos de una zona con otro suelo, dibujados sobre la ortofoto (solo de referencia): (tipo de zona, anillo, material)
PARCHES = [
    # horquilla de la carretera vieja y explanada de la nave
    ('patio', [(27, -142), (27, -128), (28, -118), (31, -113.5), (36, -110), (44, -108.5), (51, -109.5), (57, -113), (60, -119), (61, -128), (61, -142),
               (54.5, -142), (54.5, -128), (52, -121), (47, -117.5), (42, -118), (37, -122), (34, -127), (33.5, -142)], 'asphalt'),
    ('patio', [(60.5, -121), (62, -127), (66, -126), (74, -120), (63, -111), (69, -101), (79, -88), (74, -88), (64, -97), (60, -101), (57, -104), (52, -108), (57, -112.5)],
     'alb_hormigon')]
# decantador redondo de la depuradora vieja, junto al barranco (centro y radio exterior): en el relieve LiDAR sale como un cráter
BALSA = (37.0, -61.2, 5.9)
APARTA = [((-18.3, -8.0), (-13.2, -2.9), 0.65)]
# borrones del LiDAR (restos de edificios): se rellenan con la media del borde
LIMPIA = [(37.0, -61.2, 9.5), (94.0, 29.0, 9.0), (62.0, -104.0, 6.0)]
ADOQUIN = ('alb_adoquin_rojo', 'alb_adoquin_gris')
# borde del pico de la calle de la Huerta que queda sobre la glorieta, y metros que tarda en bajar hasta ella
EMPALME = (((-67.64, -32.55), (-67.3, -33.9), (-65.4, -31.6)), 3.0)
# zonas con aparejo recto (placetas y explanadas): tramo que da la dirección
RECTAS = {'era_norte': 'era_norte', 'era_norte_baja': 'era_norte_baja', 'plaza': 'plaza_n', 'explanada': 'explanada', 'mirador': 'mirador',
          'cuesta_baja': 'cuesta_baja', 'juan_franco_rampa': 'juan_franco_rampa', 'paso_ayuntamiento': 'paso', 'era_baja': 'era_baja'}
EJE_DE = {'virgen_rampa': 'virgen_rampa', 'huerta_alta': 'huerta_alta', 'acera_huerta': 'huerta', 'acera_roja': 'carretera',
          'fuente': 'fuente', 'aparcamiento': 'aparcamiento'}
# calles por las que casi no pasan coches: sin rodadas
SIN_COCHES = {'iglesia', 'naranjo', 'sin_salida', 'san_juan', 'callejon_iglesia', 'callejon_vera', 'era_baja', 'cuesta_baja', 'norte',
              'centro', 'escalinata', 'era_rampa'}


# ------------------------------------------------------------------------------------------------ utilidades
def _r4(p):
    return (int(round(p[0] * 1e4)), int(round(p[1] * 1e4)))


def _toca(anillo, c, m=0.0):
    x, z = [p[0] for p in anillo], [p[1] for p in anillo]
    return min(x) < c[2] + m and max(x) > c[0] - m and min(z) < c[3] + m and max(z) > c[1] - m


def _en(c, x, z, m=0.0):
    return c[0] - m <= x <= c[2] + m and c[1] - m <= z <= c[3] + m


def parte_arista(p, q):
    """Puntos de la arista p→q (sin q), partida igual se recorra en el sentido que se recorra."""
    gira = (q[0], q[1]) < (p[0], p[1])
    a, c = (q, p) if gira else (p, q)
    L = math.dist(a, c)
    paso = 1.0 if _en(CAJA, (a[0] + c[0]) / 2, (a[1] + c[1]) / 2, 2.0) else 4.0
    k = max(1, int(L / paso + 0.5))
    pts = [(a[0] + (c[0] - a[0]) * i / k, a[1] + (c[1] - a[1]) * i / k) for i in range(k + 1)]
    pts[0], pts[-1] = tuple(a), tuple(c)
    return (pts[::-1] if gira else pts)[:-1]


def ruido(x, z, escala, semilla=0):
    """Ruido de valor suave en 0..1, repetible."""
    x, z = np.asarray(x, float) / escala, np.asarray(z, float) / escala
    i, j = np.floor(x).astype(np.int64), np.floor(z).astype(np.int64)
    u, v = x - i, z - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)

    def h(a, c):
        n = (a * 374761393 + c * 668265263 + semilla * 982451653) & 0xffffffff
        n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
        return ((n ^ (n >> 16)) & 0xffff) / 65535.0
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def dist_segmentos(x, z, S):
    """Distancia de cada punto al segmento más cercano. S: array (n, 4) con x0, z0, x1, z1."""
    if not len(S):
        return np.full(len(x), 1e9)
    out = np.empty(len(x))
    dx, dz = S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]
    L2 = np.maximum(dx * dx + dz * dz, 1e-12)
    for i in range(0, len(x), 4000):
        X, Z = x[i:i + 4000, None], z[i:i + 4000, None]
        t = np.clip(((X - S[:, 0]) * dx + (Z - S[:, 1]) * dz) / L2, 0, 1)
        out[i:i + 4000] = np.sqrt(((X - S[:, 0] - t * dx) ** 2 + (Z - S[:, 1] - t * dz) ** 2).min(1))
    return out


def recorta_recta(p, d, anillos, cerca):
    """Trozo de la recta p + t·d que queda dentro del polígono y pasa más cerca de t = cerca: (t0, t1) o None."""
    ts = []
    for r in anillos:
        for (ax, az), (bx, bz) in zip(r, r[1:] + r[:1]):
            ex, ez = bx - ax, bz - az
            den = d[0] * ez - d[1] * ex
            if abs(den) < 1e-9:
                continue
            t = ((ax - p[0]) * ez - (az - p[1]) * ex) / den
            w = ((ax - p[0]) * d[1] - (az - p[1]) * d[0]) / den
            if -1e-9 <= w <= 1 + 1e-9:
                ts.append(t)
    ts = sorted(set(round(t, 6) for t in ts))
    mejor = None
    for t0, t1 in zip(ts, ts[1:]):
        if t1 - t0 < 0.05:
            continue
        m = (t0 + t1) / 2
        if b.dentro_anillos(anillos, p[0] + d[0] * m, p[1] + d[1] * m):
            k = 0.0 if t0 <= cerca <= t1 else min(abs(cerca - t0), abs(cerca - t1))
            if mejor is None or k < mejor[0]:
                mejor = (k, t0, t1)
    return mejor[1:] if mejor and mejor[0] < 1.5 else None


def emite(B, mat, modo, P, T, UV, C, N, suave=True):
    """Triángulos con vértices compartidos, con color y normal por vértice, repartidos en las celdas del nivel."""
    if not len(T):
        return
    P, T, UV, C, N = np.asarray(P, float), np.asarray(T, int), np.asarray(UV, float), np.asarray(C, float), np.asarray(N, float)
    if C.ndim == 1:
        C = np.broadcast_to(C, (len(P), len(C)))
    if C.shape[1] == 3:
        C = np.concatenate([C, np.ones((len(C), 1))], 1)
    cen = P[T].mean(1)
    ci = np.floor((cen[:, 0] + geo.CELL * 0.5) / geo.CELL).astype(int)
    cj = np.floor((cen[:, 2] + geo.CELL * 0.5) / geo.CELL).astype(int)
    for c in sorted(set(zip(ci.tolist(), cj.tolist()))):
        t = T[(ci == c[0]) & (cj == c[1])]
        us, inv = np.unique(t, return_inverse=True)
        inv = inv.reshape(t.shape)
        q = B.bucket(mat, modo, c)
        if q.nrm is None:
            q.nrm = []
            for poly in q.polys:
                q.nrm.extend(geo.poly_normal([tuple(q.verts[i * 3:i * 3 + 3]) for i in poly]) * len(poly))
        k = len(q.verts) // 3
        q.verts.extend(P[us].ravel().tolist())
        q.polys.extend(map(tuple, (inv + k).tolist()))
        f = t.ravel()
        q.uv.extend(UV[f].ravel().tolist())
        q.col.extend(np.clip(C[f], 0, 1).ravel().tolist())
        q.nrm.extend(N[f].ravel().tolist())
        q.smooth.extend([suave] * len(t))
        q.npoly += len(t)
        B.tri_count += len(t)


# ------------------------------------------------------------------------------------------------ ejes y aparejo
class Eje:
    """Eje suavizado de un tramo, partido en paños donde la calle quiebra."""

    def __init__(self, pts, quiebro=11.0, borde=2.2):
        P = np.array([p[:2] for p in pts], float)
        s = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))))
        v = self._simplifica(P, 0.32)
        V = P[v]
        self.panos, self.cortes = [], []
        ini = 0
        for k in range(1, len(V) - 1):
            d0, d1 = V[k] - V[k - 1], V[k + 1] - V[k]
            g = math.degrees(math.atan2(d0[0] * d1[1] - d0[1] * d1[0], d0 @ d1))
            if abs(g) >= quiebro and borde < s[v[k]] < s[-1] - borde and s[v[k]] - s[v[ini]] > 1.2:
                t = d0 / np.hypot(*d0) + d1 / np.hypot(*d1)
                self.panos.append(self._curva(V[ini:k + 1]))
                self.cortes.append((V[k], t / np.hypot(*t), s[v[k]]))
                ini = k
        self.panos.append(self._curva(V[ini:]))
        self.P, self.s = P, s

    @staticmethod
    def _simplifica(P, tol):
        """Douglas-Peucker: índices de los vértices que quedan."""
        keep, pila = {0, len(P) - 1}, [(0, len(P) - 1)]
        while pila:
            i, j = pila.pop()
            if j - i < 2:
                continue
            d = P[j] - P[i]
            L = max(1e-9, float(np.hypot(*d)))
            q = np.abs((P[i + 1:j, 0] - P[i, 0]) * d[1] - (P[i + 1:j, 1] - P[i, 1]) * d[0]) / L
            k = int(np.argmax(q))
            if q[k] > tol:
                m = i + 1 + k
                keep.add(m)
                pila += [(i, m), (m, j)]
        return sorted(keep)

    @staticmethod
    def _curva(V):
        """polilínea → curva suave cada 0,4 m, alargada en recta 30 m por los dos lados."""
        s = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(V, axis=0).T))))
        n = max(2, int(s[-1] / 0.4) + 1)
        t = np.linspace(0, s[-1], n)
        P = np.stack([np.interp(t, s, V[:, k]) for k in (0, 1)], 1)
        m = 40
        a, c = P[1] - P[0], P[-1] - P[-2]
        L = np.concatenate([P[0] - a * np.arange(m, 0, -1)[:, None], P, P[-1] + c * np.arange(1, m + 1)[:, None]])
        k = np.exp(-0.5 * (np.arange(-9, 10) / 3.5) ** 2)
        k /= k.sum()
        Q = np.stack([np.convolve(np.pad(L[:, i], 9, mode='edge'), k, 'valid') for i in (0, 1)], 1)
        Q = Q[9:-9]
        a, c = Q[1] - Q[0], Q[-1] - Q[-2]
        a, c = a / np.hypot(*a), c / np.hypot(*c)
        Q = np.concatenate([[Q[0] - a * 30], Q, [Q[-1] + c * 30]])
        return Q, np.concatenate(([0], np.cumsum(np.hypot(*np.diff(Q, axis=0).T))))

    def pano(self, x, z):
        """índice de paño de cada punto."""
        k = np.zeros(len(x), int)
        if not self.cortes:
            return k
        s, _ = proyecta(self.P, self.s, x, z)
        for (q, t, sk) in self.cortes:
            lado = (x - q[0]) * t[0] + (z - q[1]) * t[1] > 0
            k += np.where(np.abs(s - sk) < 5.0, lado, s > sk).astype(int)
        return k

    def uv(self, i, x, z):
        s, d = proyecta(*self.panos[i], x, z)
        return np.stack([d, s], 1)

    def dist(self, x, z):
        """(s, distancia con signo) al eje completo."""
        return proyecta(self.P, self.s, x, z)


def proyecta(P, s, x, z):
    """(abscisa, distancia con signo: + a la derecha de la marcha) de cada punto respecto a la polilínea."""
    a, d = P[:-1], np.diff(P, axis=0)
    L2 = np.maximum((d ** 2).sum(1), 1e-12)
    S, D = np.empty(len(x)), np.empty(len(x))
    for i in range(0, len(x), 3000):
        X, Z = x[i:i + 3000, None], z[i:i + 3000, None]
        t = np.clip(((X - a[:, 0]) * d[:, 0] + (Z - a[:, 1]) * d[:, 1]) / L2, 0, 1)
        q = (X - a[:, 0] - t * d[:, 0]) ** 2 + (Z - a[:, 1] - t * d[:, 1]) ** 2
        k = q.argmin(1)
        r = np.arange(len(k))
        L = np.sqrt(L2[k])
        libre = ((X[:, 0] - a[k, 0]) * d[k, 0] + (Z[:, 0] - a[k, 1]) * d[k, 1]) / L2[k]       # más allá de las puntas, en recta
        t[r, k] = np.where((k == 0) & (libre < 0) | (k == len(a) - 1) & (libre > 1), libre, t[r, k])
        S[i:i + 3000] = s[k] + t[r, k] * L
        D[i:i + 3000] = -((X[:, 0] - a[k, 0]) * d[k, 1] - (Z[:, 0] - a[k, 1]) * d[k, 0]) / L
    return S, D


class Recto:
    """Aparejo recto: V en la dirección t desde q."""

    def __init__(self, q, t):
        n = math.hypot(*t)
        self.q, self.t = q, (t[0] / n, t[1] / n)
        self.cortes = []

    def pano(self, x, z):
        return np.zeros(len(x), int)

    def uv(self, i, x, z):
        dx, dz = x - self.q[0], z - self.q[1]
        return np.stack([-(dx * self.t[1] - dz * self.t[0]), dx * self.t[0] + dz * self.t[1]], 1)

    def dist(self, x, z):
        q = self.uv(0, x, z)
        return q[:, 1], q[:, 0]


# ------------------------------------------------------------------------------------------------ zonas
class _Zona:
    """Datos de trabajo de una zona: anillos partidos con su cota y normal."""


class _Copia:
    """Zona de datos.py con los anillos retocados."""

    def __init__(self, z, anillos):
        self.__dict__.update({k: getattr(z, k) for k in ('id', 'tipo', 'calle', 'area', 'ref', 'material', 'solar', 'bajo_edificio', 'en_zona', 'cara')})
        self.anillos = anillos


def aparta(x, z):
    """El carril bajo de Punta de la Era se estrecha a 1,2 m contra su muro: la linde se corre hasta 0,65 m hacia la calle alta."""
    for (ax, az), (bx, bz), m in APARTA:
        dx, dz = bx - ax, bz - az
        L = math.hypot(dx, dz)
        t = ((x - ax) * dx + (z - az) * dz) / (L * L)
        d = (x - ax) * dz / L - (z - az) * dx / L
        if -.01 <= t <= 1.01 and abs(d) < .55:
            w = min(1.0, max(0.0, t) / .45)
            w = w * w * (3 - 2 * w) * m
            return x - dz / L * w, z + dx / L * w
    return x, z


def empalme(D, zid, x, z, y=None):
    """altura_zona con el pico de la calle de la Huerta ya bajado en rampa hasta el asfalto de la glorieta."""
    y = np.asarray(D.altura_zona(zid, x, z), float).copy() if y is None else y
    if zid == 'huerta':
        x, z = np.asarray(x, float), np.asarray(z, float)
        linea, m = EMPALME
        d = np.full(np.shape(x), 1e9)
        for (ax, az), (bx, bz) in zip(linea, linea[1:]):
            k = np.clip(((x - ax) * (bx - ax) + (z - az) * (bz - az)) / ((bx - ax) ** 2 + (bz - az) ** 2), 0, 1)
            d = np.minimum(d, np.hypot(x - ax - (bx - ax) * k, z - az - (bz - az) * k))
        k = d < m
        if k.any():
            w = 1 - d[k] / m
            w = w * w * (3 - 2 * w)
            y[k] = np.minimum(y[k], y[k] * (1 - w) + np.asarray(D.altura_zona('carretera', x[k], z[k]), float) * w)
    return y


class Suelo:
    def __init__(self, B, ctx):
        self.B, self.ctx, self.D = B, ctx, ctx.datos
        D = self.D
        self.tramos = D.tramos()
        self.ajenas = [z for z in ctx.zonas_suelo if z.get('modulo') != 'terreno']
        self.partes_seg = np.array([(*a, *c) for p in D.partes() if _toca(p.anillos[0], LEJOS) for r in p.anillos
                                    for a, c in zip(r, r[1:] + r[:1])], float)
        mur = [(*p[:2], *q[:2]) for m in D.muros() for p, q in zip(m.pie, m.pie[1:])]
        self._obst = np.concatenate([self.partes_seg, np.array(mur, float)])
        self.zonas = []
        self.reservadas = set()                       # zonas que otro módulo dibuja enteras
        for z in D.zonas_suelo(campo=True):
            if z.tipo == 'muro' or not _toca(z.anillos[0], CAJA if z.tipo == 'campo' else LEJOS):
                continue
            q = _Zona()
            if z.id in ('era', 'era_baja'):
                z = _Copia(z, [[aparta(*p[:2]) for p in r] for r in z.anillos])
            q.z, q.id, q.tipo, q.caja = z, z.id, z.tipo, self._caja(z.anillos[0])
            q.mat = MATERIAL.get(z.id.split('.')[0], z.material)
            if z.tipo == 'patio' and z.solar and (z.area > 120 or b.azar('solar', z.id).random() < .5):
                q.mat = 'alb_tierra'
            q.parches = [([tuple(map(float, p)) for p in r], m, (1.0, 1.0, 1.0)) for t, r, m in PARCHES if t == z.tipo and _toca(r, q.caja)]
            q.rayas = []
            q.huecos = [h for h in self.ajenas if _toca(h['anillo'], self._caja(z.anillos[0]))]
            if self._cubierta(z, q.huecos):
                self.reservadas.add(z.id)
                continue
            self.zonas.append(q)
        self.por_id = {q.id: q for q in self.zonas}
        self._limpia = {}
        pz.registros(self, CAJA)
        self._bordes()

    aparta = staticmethod(aparta)

    def en_hueco(self, x, z):
        """¿lo pone otro módulo?"""
        return any(b.dentro_anillos([h['anillo']], np.array([x]), np.array([z]))[0] for h in self.ajenas)

    def zona_en(self, x, z):
        """id de la zona dibujada que hay en un punto, o None (casa o fuera)."""
        for q in self.zonas:
            c = q.caja
            if c[0] <= x <= c[2] and c[1] <= z <= c[3] and b.dentro_anillos(q.z.anillos, np.array([x]), np.array([z]))[0]:
                return q.id
        return None

    def cedido(self, m):
        """¿el muro corre casi entero por el borde o el interior de lo que pone otro módulo?"""
        P = np.array([p[:2] for p in m.pie])
        k = np.zeros(len(P), bool)
        for h in self.ajenas:
            r = h['anillo']
            if not _toca(r, (P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max()), .3):
                continue
            S = np.array([(*a[:2], *c[:2]) for a, c in zip(r, r[1:] + r[:1])], float)
            k |= b.dentro_anillos([r], P[:, 0], P[:, 1]) | (dist_segmentos(P[:, 0], P[:, 1], S) < .25)
        return k.mean() > .7

    def libre_delante(self, x, z, nx, nz, tope=12.0):
        """metros de calle delante de una puerta hasta la casa o el muro de enfrente."""
        S = self._obst
        ox, oz = x + nx * .05 - S[:, 0], z + nz * .05 - S[:, 1]
        dx, dz = S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]
        den = nx * dz - nz * dx
        with np.errstate(divide='ignore', invalid='ignore'):
            t = (-ox * dz + oz * dx) / den
            s = (-ox * nz + oz * nx) / den
        ok = (np.abs(den) > 1e-6) & (t > 0) & (s >= 0) & (s <= 1) & (t < tope)
        return float(t[ok].min()) if ok.any() else tope

    @staticmethod
    def _caja(r):
        x, z = [p[0] for p in r], [p[1] for p in r]
        return min(x), min(z), max(x), max(z)

    def _cubierta(self, z, huecos):
        """¿otro módulo pone (casi) toda esta zona?"""
        if not huecos:
            return False
        x0, z0, x1, z1 = self._caja(z.anillos[0])
        g = max(0.15, min(1.0, math.sqrt(z.area) / 25))
        X, Z = np.meshgrid(np.arange(x0, x1, g) + g / 3, np.arange(z0, z1, g) + g / 3)
        X, Z = X.ravel(), Z.ravel()
        m = b.dentro_anillos(z.anillos, X, Z)
        if not m.any():
            return False
        t = np.zeros(m.sum(), bool)
        for h in huecos:
            t |= b.dentro_anillos([h['anillo']], X[m], Z[m])
        return t.mean() > 0.985

    def cota(self, zid, x, z):
        """altura_zona de datos.py sin los borrones del LiDAR."""
        y = np.asarray(self.D.altura_zona(zid, x, z), float).copy()
        x, z = np.asarray(x, float), np.asarray(z, float)
        y = empalme(self.D, zid, x, z, y)
        if self.por_id[zid].tipo not in ('campo', 'patio', 'barranco'):
            return y
        for i, (cx, cz, r) in enumerate(LIMPIA):
            d = np.hypot(x - cx, z - cz)
            m = d < r
            if not m.any():
                continue
            if i not in self._limpia:                # plano por la corona exterior
                g = np.linspace(0, 2 * np.pi, 49)[:-1]
                X, Z = cx + np.cos(g) * r * 1.05, cz + np.sin(g) * r * 1.05
                Y = np.array([float(self.D.altura_fuera(a, c)) for a, c in zip(X, Z)])
                A = np.stack([X - cx, Z - cz, np.ones(48)], 1)
                for _ in range(6):                   # sin los puntos que se salen (muros, otras terrazas)
                    k, *_r = np.linalg.lstsq(A, Y, rcond=None)
                    e = np.abs(A @ k - Y)
                    A, Y = A[e < max(.25, 2 * e.mean())], Y[e < max(.25, 2 * e.mean())]
                self._limpia[i] = k
            k = self._limpia[i]
            w = np.clip((r - d[m]) / 2.0, 0, 1)
            w = w * w * (3 - 2 * w)
            y[m] = y[m] * (1 - w) + (k[0] * (x[m] - cx) + k[1] * (z[m] - cz) + k[2]) * w
        return y

    # -- bordes ---------------------------------------------------------------------------------------
    def _cota(self, q, x, z):
        """cota y normal de la superficie de la zona en unos puntos."""
        f, d = (lambda a, c: self.cota(q.id, a, c)), 0.35
        y = f(x, z)
        n = np.stack([f(x - d, z) - f(x + d, z), np.full(len(x), 2 * d), f(x, z - d) - f(x, z + d)], 1)
        return y, n / np.linalg.norm(n, axis=1)[:, None]

    def _bordes(self):
        P = defaultdict(list)                        # punto -> [(cota, zona, normal)]
        self.vecina = {}                             # subarista (p, q) -> zona que la recorre en ese sentido
        for i, q in enumerate(self.zonas):
            q.an = []
            for r in q.z.anillos:
                pts = []
                for a, c in zip(r, r[1:] + r[:1]):
                    pts += parte_arista(tuple(a), tuple(c))
                q.an.append(pts)
                for a, c in zip(pts, pts[1:] + pts[:1]):
                    self.vecina[(_r4(a), _r4(c))] = i
            todo = [p for r in q.an for p in r]
            A = np.array(todo)
            y, n = self._cota(q, A[:, 0], A[:, 1])
            q.y, q.n = {}, {}
            for p, h, m in zip(todo, y.tolist(), n):
                P[_r4(p)].append((h, i, m))
        for k, v in P.items():
            v.sort(key=lambda t: t[0])
            g = [v[0]]
            grupos = [g]
            for t in v[1:]:
                if t[0] - g[-1][0] < JUNTO:
                    g.append(t)
                else:
                    g = [t]
                    grupos.append(g)
            for g in grupos:
                # si se cose calle con campo, manda la calle
                fuerte = [t for t in g if self.zonas[t[1]].tipo not in ('campo', 'patio', 'barranco')] or g
                h = sum(t[0] for t in fuerte) / len(fuerte)
                n = sum(t[2] for t in g)
                n = n / np.linalg.norm(n)
                for t in g:
                    self.zonas[t[1]].y[k] = h
                    self.zonas[t[1]].n[k] = n

    def ejes(self, q):
        """aparejo de la zona."""
        i = q.id.split('.')[0]
        T = self.tramos
        if i in RECTAS:
            e = np.array(T[RECTAS[i]].eje)[:, :2]
            return Recto(e[len(e) // 2], e[-1] - e[0])
        t = EJE_DE.get(i, i if i in T else None)
        if t and q.tipo in ('adoquin_rojo', 'adoquin_gris', 'acera', 'hormigon', 'asfalto', 'canto'):
            e = [p for p in T[t].eje]
            if t in ('aparcamiento', 'carretera', 'huerta', 'fuente'):
                return Eje(e, quiebro=400.0)
            return Eje(e)
        r = q.an[0]
        k = max(range(len(r)), key=lambda j: math.dist(q.z.anillos[0][j % len(q.z.anillos[0])], q.z.anillos[0][(j + 1) % len(q.z.anillos[0])])
                if j < len(q.z.anillos[0]) else -1)
        a, c = q.z.anillos[0][k], q.z.anillos[0][(k + 1) % len(q.z.anillos[0])]
        return Recto(a, (c[0] - a[0], c[1] - a[1]))

    # -- franjas de remate -------------------------------------------------------------------------------
    PRIORIDAD = ('cuesta', 'plaza', 'virgen', 'parba', 'san_fernando', 'puerta_vera', 'garcia', 'andalucia', 'era', 'san_gil', 'juan_franco',
                 'real', 'rambla', 'era_norte', 'centro', 'central', 'molina')

    def _rango(self, zid):
        i = zid.split('.')[0]
        return self.PRIORIDAD.index(i) if i in self.PRIORIDAD else 50 + (sum(map(ord, i)) % 40)

    def _franjas(self, q, eje):
        """[(p, d, n, ancho, centrada)]: rectas p + t·d con el remate hacia n."""
        out = []
        if q.mat != 'alb_adoquin_rojo' or not _toca(q.z.anillos[0], CAJA):
            return out
        for (c, t, _s) in eje.cortes:
            out.append((tuple(c - t * FRANJA / 2), (float(-t[1]), float(t[0])), tuple(t), 0.0))
        # bocas de calle: lindes con otra calle, seguidas y rectas
        r = q.an[0]
        n = len(r)
        ln = []
        for i in range(n):
            a, c = r[i], r[(i + 1) % n]
            v = self.vecina.get((_r4(c), _r4(a)))
            otra = self.zonas[v] if v is not None else None
            ok = otra is not None and otra.mat in (*ADOQUIN, 'alb_hormigon', 'asphalt') and otra.id != q.id
            if ok and otra.mat == q.mat and self._rango(otra.id) > self._rango(q.id):
                ok = False
            if ok and (abs(otra.y[_r4(a)] - q.y[_r4(a)]) > 0.02 or abs(otra.y[_r4(c)] - q.y[_r4(c)]) > 0.02):
                ok = False
            ln.append(otra.id if ok else None)
        i = 0
        ini = next((k for k in range(n) if ln[k - 1] != ln[k]), 0)
        while i < n:
            k = (ini + i) % n
            if ln[k] is None:
                i += 1
                continue
            j = i
            while j + 1 < n and ln[(ini + j + 1) % n] == ln[k]:
                j += 1
            a, c = r[k], r[(ini + j + 1) % n]
            L = math.dist(a, c)
            medio = r[(ini + (i + j + 1) // 2) % n]
            if L > 1.0:
                d = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
                flecha = abs((medio[0] - a[0]) * d[1] - (medio[1] - a[1]) * d[0])
                if flecha < 0.25:                    # hacia dentro: contraria a (dz, -dx)
                    out.append((a, d, (-d[1], d[0]), L))
            i = j + 1
        return out

    # -- malla de una zona -------------------------------------------------------------------------------
    def _paso(self, q):
        if not _toca(q.z.anillos[0], CAJA):
            return 4.0
        if q.tipo in ('patio',):
            return 1.7 if q.z.en_zona else 3.0
        if q.tipo in ('campo', 'barranco'):
            return 2.0
        if q.tipo in ('bancal', 'tierra', 'talud', 'jardin'):
            return 1.3
        return 1.0

    def _puntos(self, q, eje, an):
        paso = self._paso(q)
        x0, z0, x1, z1 = self._caja(an[0])
        if q.tipo in ('campo', 'barranco'):
            x0, z0, x1, z1 = max(x0, LEJOS[0]), max(z0, LEJOS[1]), min(x1, LEJOS[2]), min(z1, LEJOS[3])
        largo = isinstance(eje, Eje) and q.mat in (*ADOQUIN, 'asphalt', 'alb_hormigon') and q.id not in ('aparcamiento',)
        if largo:                                    # estaciones a lo largo del eje
            fino = _toca(q.z.anillos[0], CAJA)
            s = np.arange(0, eje.s[-1], 1.0 if fino else 4.0)
            P = np.stack([np.interp(s, eje.s, eje.P[:, k]) for k in (0, 1)], 1)
            t = np.gradient(P, axis=0) if len(P) > 1 else np.array([[1.0, 0.0]])
            t = t / np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
            of = np.array([0, .38, .85, 1.4, 2.1, 3.0, 4.0, 5.1, 6.3, 7.6, 9, 10.5, 12]) if fino else np.array([0, 3.0, 6.0, 9.0])
            of = np.concatenate([-of[:0:-1], of])
            X = (P[:, None, 0] - t[:, None, 1] * of).ravel()
            Z = (P[:, None, 1] + t[:, None, 0] * of).ravel()
            # solo donde este punto de eje es el más cercano (las curvas no doblan puntos)
            sp, d = eje.dist(X, Z)
            ok = np.abs(np.abs(d) - np.abs(np.tile(of, len(P)))) < 0.12
            X, Z = X[ok], Z[ok]
            m = b.dentro_anillos(an, X, Z) if len(X) else np.zeros(0, bool)
            X, Z = X[m], Z[m]
            # y una rejilla en lo que el eje no cubre (placetas)
            GX, GZ = np.meshgrid(np.arange(x0, x1, paso), np.arange(z0, z1, paso))
            GX, GZ = GX.ravel() + 0.13, GZ.ravel() + 0.17
            m = b.dentro_anillos(an, GX, GZ)
            GX, GZ = GX[m], GZ[m]
            if len(X) and len(GX):
                S = np.stack([X, Z, X, Z], 1)
                m = dist_segmentos(GX, GZ, S) > 0.95 * paso
                X, Z = np.concatenate([X, GX[m]]), np.concatenate([Z, GZ[m]])
            elif len(GX):
                X, Z = GX, GZ
        else:
            GX, GZ = np.meshgrid(np.arange(math.floor(x0 / paso) * paso, x1, paso), np.arange(math.floor(z0 / paso) * paso, z1, paso))
            GX = GX + np.where((np.round(GZ / paso) % 2) > 0, paso / 2, 0)       # al tresbolillo
            X, Z = GX.ravel(), GZ.ravel()
            m = b.dentro_anillos(an, X, Z)
            X, Z = X[m], Z[m]
        return X, Z, paso

    def malla(self, q):
        B = self.B
        eje = self.ejes(q)
        an = [list(r) for r in q.an]
        yb, nb = dict(q.y), dict(q.n)

        def mete(p):
            """punto nuevo en el borde: se intercala con cota y normal interpoladas (el vecino no se entera)."""
            for r in an:
                for i in range(len(r)):
                    a, c = r[i], r[(i + 1) % len(r)]
                    L = math.dist(a, c)
                    t = ((p[0] - a[0]) * (c[0] - a[0]) + (p[1] - a[1]) * (c[1] - a[1])) / max(L * L, 1e-12)
                    if -1e-6 <= t <= 1 + 1e-6 and abs((p[0] - a[0]) * (c[1] - a[1]) - (p[1] - a[1]) * (c[0] - a[0])) / max(L, 1e-9) < 2e-3:
                        if t * L < 0.02:
                            return a
                        if (1 - t) * L < 0.02:
                            return c
                        k = (a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t)
                        ka, kc = _r4(a), _r4(c)
                        yb[_r4(k)] = yb[ka] * (1 - t) + yb[kc] * t
                        m = nb[ka] * (1 - t) + nb[kc] * t
                        nb[_r4(k)] = m / np.linalg.norm(m)
                        r.insert(i + 1, k)
                        return k
            return p
        lineas, franjas = [], []
        for (p, d, n, L) in self._franjas(q, eje):
            rec = []
            for w in ((FRANJA,) if L else (0.0, FRANJA)):
                o = (p[0] + n[0] * w, p[1] + n[1] * w)
                t = recorta_recta(o, d, q.z.anillos, L / 2)
                if t is None or t[1] - t[0] > max(14.0, L * 1.9):
                    break
                rec.append((o, t))
            else:
                franjas.append((p, d, n, rec[-1][1]))
                for o, t in rec:
                    a, c = mete((o[0] + d[0] * t[0], o[1] + d[1] * t[0])), mete((o[0] + d[0] * t[1], o[1] + d[1] * t[1]))
                    m = max(1, int(math.dist(a, c) / 0.9 + 0.5))
                    lineas.append([(a[0] + (c[0] - a[0]) * i / m, a[1] + (c[1] - a[1]) * i / m) for i in range(m + 1)])
        # huecos de otros módulos y límite de la caja: líneas obligadas
        for h in q.huecos:
            r = [tuple(p[:2]) for p in h['anillo']]
            pts = []
            for a, c in zip(r, r[1:] + r[:1]):
                pts += parte_arista(a, c)
            lineas.append(pts + pts[:1])
        for r, _m, _t in q.parches:
            pts = []
            for a, c in zip(r, r[1:] + r[:1]):
                pts += parte_arista(a, c)
            lineas.append(pts + pts[:1])
        if getattr(q, 'solo', None):
            (px, pz_), (nx, nz) = q.solo
            t = recorta_recta((px, pz_), (-nz, nx), q.z.anillos, 0.0)
            if t:
                lineas.append([mete((px - nz * v, pz_ + nx * v)) for v in t])
        q.rayas = self._rayas(q, eje, franjas)
        for _i, _s0, _s1, ls in q.rayas:
            lineas += ls
        caja = CAJA if q.tipo == 'campo' else LEJOS
        r = [(caja[0], caja[1]), (caja[2], caja[1]), (caja[2], caja[3]), (caja[0], caja[3])]
        if not all(_en(caja, *p) for p in an[0]):
            m = 2.0 if caja is CAJA else 4.0
            for a, c in zip(r, r[1:] + r[:1]):
                k = int(round(math.dist(a, c) / m))
                lineas.append([(a[0] + (c[0] - a[0]) * i / k, a[1] + (c[1] - a[1]) * i / k) for i in range(k + 1)])
        X, Z, paso = self._puntos(q, eje, an)
        seg = [(*a, *c) for r in an for a, c in zip(r, r[1:] + r[:1])]
        k = dist_segmentos(X, Z, np.array(seg)) > 0.36 * paso
        X, Z = X[k], Z[k]
        if lineas:
            sl = np.array([(*a, *c) for ln in lineas for a, c in zip(ln, ln[1:])])
            k = dist_segmentos(X, Z, sl) > 0.3 * paso
            X, Z = X[k], Z[k]
        P, T = b.triangula(an, list(zip(X.tolist(), Z.tolist())), [(a, c) for ln in lineas for a, c in zip(ln, ln[1:])])
        if not T:
            return
        A, T = np.array(P, float), np.array(T, int)[:, ::-1]        # hacia arriba
        c = A[T].mean(1)
        k = (c[:, 0] > caja[0]) & (c[:, 0] < caja[2]) & (c[:, 1] > caja[1]) & (c[:, 1] < caja[3])
        for h in q.huecos:
            k &= ~b.dentro_anillos([h['anillo']], c[:, 0], c[:, 1])
        for (px, pz_), (nx, nz) in getattr(q, 'solo', ()) and [q.solo]:
            k &= (c[:, 0] - px) * nx + (c[:, 1] - pz_) * nz > 0
        T, c = T[k], c[k]
        if not len(T):
            return
        y, n = self._cota(q, A[:, 0], A[:, 1])
        for i, p in enumerate(P):
            h = yb.get(_r4(p))
            if h is not None:
                y[i], n[i] = h, nb[_r4(p)]
        self._cose(an, yb, nb, P, A, y, n)
        V = np.stack([A[:, 0], y, A[:, 1]], 1)
        s, d = eje.dist(A[:, 0], A[:, 1])
        modo = self._modo(q)
        col = self._tinte(q, A[:, 0], A[:, 1], s, d, isinstance(eje, Eje))
        # regiones: franjas de remate y paños
        reg = eje.pano(c[:, 0], c[:, 1])
        for j, (p, dd, nn, t) in enumerate(franjas):
            w = (c[:, 0] - p[0]) * nn[0] + (c[:, 1] - p[1]) * nn[1]
            u = (c[:, 0] - p[0]) * dd[0] + (c[:, 1] - p[1]) * dd[1]
            reg[(w > 0) & (w < FRANJA) & (u > t[0] - 0.6) & (u < t[1] + 0.6)] = 1000 + j
        for j, (i, s0, s1, _l) in enumerate(q.rayas):
            m = reg == i
            if m.any():
                v = eje.uv(i, c[m, 0], c[m, 1])
                reg[np.nonzero(m)[0][(v[:, 1] > s0) & (v[:, 1] < s1) & (np.abs(v[:, 0]) < 9)]] = 3000 + i
        for j, (r, _m, _t) in enumerate(q.parches):
            reg[b.dentro_anillos([r], c[:, 0], c[:, 1])] = 2000 + j
        for g in np.unique(reg):
            t = T[reg == g]
            us, inv = np.unique(t, return_inverse=True)
            if g >= 3000:                            # hilada gris suelta: la misma trama, solo cambia el color
                uv, mat, cc = eje.uv(int(g - 3000), A[us, 0], A[us, 1]), 'alb_adoquin_gris', col[us] * 0.35 + 0.6
            elif g >= 2000:
                _r, mat, tt = q.parches[g - 2000]
                uv = np.stack([A[us, 0], A[us, 1]], 1)
                cc = (.80 + .2 * ruido(A[us, 0], A[us, 1], 1.1, 7))[:, None] * np.array(tt)
            elif g >= 1000:
                p, dd, nn, _ = franjas[g - 1000]
                uv = np.stack([(A[us, 0] - p[0]) * dd[0] + (A[us, 1] - p[1]) * dd[1], (A[us, 0] - p[0]) * nn[0] + (A[us, 1] - p[1]) * nn[1]], 1)
                mat, cc = 'alb_adoquin_gris', col[us] * 0.35 + 0.6
            elif q.mat in ADOQUIN or q.mat == 'alb_losa':
                uv, mat, cc = eje.uv(int(g), A[us, 0], A[us, 1]), q.mat, col[us]
            else:                                    # lo que no lleva aparejo, en planta: sin costuras ni estirones
                uv, mat, cc = np.stack([A[us, 0], A[us, 1]], 1), q.mat, col[us]
            emite(B, mat, modo, V[us], inv.reshape(t.shape), uv, cc, n[us])
            if mat == 'alb_adoquin_rojo':
                self.trama = getattr(self, 'trama', [])
                self.trama.append((q.id, V[us], inv.reshape(t.shape), uv))
        q.borde_y = yb

    @staticmethod
    def _cose(an, yb, nb, P, A, y, n):
        """Los puntos que la triangulación ha añadido sobre el borde toman la cota de la arista: el vecino no los tiene."""
        nuevos = np.array([i for i, p in enumerate(P) if _r4(p) not in yb], int)
        if not len(nuevos):
            return
        seg = [(a, c) for r in an for a, c in zip(r, r[1:] + r[:1])]
        S = np.array([(*a, *c) for a, c in seg])
        for i in nuevos[dist_segmentos(A[nuevos, 0], A[nuevos, 1], S) < 1.5e-3]:
            dx, dz = S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]
            t = np.clip(((A[i, 0] - S[:, 0]) * dx + (A[i, 1] - S[:, 1]) * dz) / np.maximum(dx * dx + dz * dz, 1e-12), 0, 1)
            k = int(np.argmin((A[i, 0] - S[:, 0] - t * dx) ** 2 + (A[i, 1] - S[:, 1] - t * dz) ** 2))
            a, c, w = _r4(seg[k][0]), _r4(seg[k][1]), float(t[k])
            y[i] = yb[a] * (1 - w) + yb[c] * w
            m = nb[a] * (1 - w) + nb[c] * w
            n[i] = m / np.linalg.norm(m)

    def _rayas(self, q, eje, franjas):
        """Hiladas grises sueltas cada 6-12 m: [(paño, s0, s1, líneas)] en la trama de la calle."""
        i = q.id.split('.')[0]
        if q.mat != 'alb_adoquin_rojo' or not isinstance(eje, Eje) or not _toca(q.z.anillos[0], CAJA) or i in ('sin_salida', 'rambla'):
            return []
        r, out = b.azar('rayas', q.id), []
        for k, (P, s) in enumerate(eje.panos):
            v = r.uniform(3, 9) + 30.0
            while v < s[-1] - 31.5:
                s0 = round(v / HILADA) * HILADA
                ls = []
                for u in (s0, s0 + 2 * HILADA):
                    o = np.array([np.interp(u, s, P[:, 0]), np.interp(u, s, P[:, 1])])
                    g = np.array([np.interp(u + .3, s, P[:, 0]) - np.interp(u - .3, s, P[:, 0]), np.interp(u + .3, s, P[:, 1]) - np.interp(u - .3, s, P[:, 1])])
                    g /= np.hypot(*g)
                    d = (-g[1], g[0])
                    if int(eje.pano(np.array([o[0]]), np.array([o[1]]))[0]) != k:
                        break
                    t = recorta_recta(tuple(o), d, q.z.anillos, 0.0)
                    if t is None or t[1] - t[0] > 9:
                        break
                    a, c = (o[0] + d[0] * (t[0] + .004), o[1] + d[1] * (t[0] + .004)), (o[0] + d[0] * (t[1] - .004), o[1] + d[1] * (t[1] - .004))
                    m = max(1, int(math.dist(a, c) / 0.8 + 0.5))
                    ls.append([(float(a[0] + (c[0] - a[0]) * j / m), float(a[1] + (c[1] - a[1]) * j / m)) for j in range(m + 1)])
                if len(ls) == 2 and all(math.dist(ls[0][0], p) > 1.3 and math.dist(ls[0][-1], p) > 1.3 for p in [f[0] for f in franjas]):
                    out.append((k, s0, s0 + 2 * HILADA, ls))
                v += r.uniform(6, 12)
        return out

    def _modo(self, q):
        if not _toca(q.z.anillos[0], CAJA) or q.tipo in ('patio', 'barranco'):
            return 'vc'
        return 'lm'

    # -- color por vértice ---------------------------------------------------------------------------------
    def _tinte(self, q, x, z, s, d, con_eje):
        n1, n2, n3 = ruido(x, z, 5.5, 1), ruido(x, z, 1.7, 2), ruido(x, z, 14.0, 3)
        if q.mat in ADOQUIN:
            pared = dist_segmentos(x, z, self.partes_seg[self._cerca(q)]) if len(self.partes_seg) else np.full(len(x), 9.0)
            m = (0.83 + 0.12 * n1 + 0.12 * (n2 - 0.5))[:, None]
            c = m * np.array([1.10, 0.90, 0.80])             # en las fotos es rojo de barro; la sombra del juego es azul y lo volvía morado
            coches = 0.4 if q.id in SIN_COCHES or not con_eje else 1.0
            eje_ = 1.0 if con_eje else 0.0
            a = np.abs(d + 0.30 * (n3 - 0.5))
            # rodadas: gris oscuro de goma y polvo, más cargadas donde se frena
            rod = (np.exp(-((a - 0.92) / 0.40) ** 2) * (0.55 + 0.6 * n2) * coches * eje_)[:, None]
            c = c * (1 - rod * np.array([0.42, 0.30, 0.24]))
            # franja central: el color se lava y la arena clara llena las juntas (fotos 016, 039, 047 y 048). El tinte solo oscurece, así
            # que se quita rojo hasta dejarlo en beis y se sube a tope
            centro = (np.clip(1.25 * np.exp(-(a / 0.43) ** 2), 0, 1) * (0.62 + 0.38 * n1) * (0.80 + 0.20 * n2) * eje_)[:, None]
            c = c + (np.array([0.86, 1.0, 1.0]) - c) * 0.86 * centro
            if q.id == 'andalucia':                  # ondas claras y oscuras de lado a lado
                c = c * (0.93 + 0.09 * np.sin(s * 1.55 + 2.2 * n3 + 0.5 * n1))[:, None]
            # remiendos: paños de varios metros repuestos con otra hornada, más pardos o más grises (022, 047)
            otra = np.clip(ruido(x, z, 4.3, 17) * 3.4 - 2.2, 0, 1)[:, None]
            c = c * (1 - otra * np.array([0.16, 0.05, 0.02]))
            # junto a las paredes: rojo menos gastado; al pie, lechada gris de las obras de las fachadas (028, 032) y verdín
            bor = np.clip(1 - pared / 1.3, 0, 1)[:, None]
            c = c * (1 - bor * np.array([0.02, 0.10, 0.12]))
            lech = (np.clip(1.15 - pared / 0.75, 0, 1) * np.clip(ruido(x, z, 3.4, 23) * 2.6 - 1.2, 0, 1))[:, None]
            c = c + (np.array([0.74, 0.93, 0.96]) - c) * 0.72 * lech
            pie = (np.clip(1 - pared / 0.55, 0, 1) * np.clip(n1 * 1.7 - 0.35, 0, 1))[:, None] * (1 - lech)
            c = c * (1 - pie * np.array([0.46, 0.36, 0.42]))
            return c
        if q.mat == 'asphalt':
            m = (0.82 + 0.16 * n1 + 0.08 * (n2 - 0.5))[:, None]
            return m * np.array([0.82, 0.97, 1.08])  # la textura tira a pardo; la carretera es gris
        if q.mat in ('alb_tierra', 'alb_bancal'):
            m = (0.74 + 0.26 * n1)[:, None]
            seca = (n3 * 0.5 + n2 * 0.5)[:, None]
            c = m * (np.array([1.0, 0.90, 0.78]) * (1 - seca) + np.array([0.92, 0.95, 0.74]) * seca)
            if q.id.startswith('talud'):             # gunita vieja con escurridos ocres
                c = m * np.array([0.95, 0.88, 0.80])
            return c
        m = (0.78 + 0.18 * n1 + 0.10 * (n2 - 0.5))[:, None]
        if q.id.startswith('talud'):                 # gunita vieja: parda anaranjada con lenguas grises y manchas claras (fotos 040 y 055)
            c = np.array([1.0, 0.74, 0.44]) * (1 - n3[:, None]) + np.array([0.86, 0.72, 0.55]) * n3[:, None]
            cl = np.clip(ruido(x, z, 3.1, 41) * 2.4 - 1.5, 0, 1)[:, None]
            return (0.72 + 0.34 * n1)[:, None] * (c + (np.array([1.0, 0.90, 0.70]) - c) * 0.6 * cl)
        g = b.azar('tinte de suelo', q.id)
        t = np.array([1.0, 0.985 - 0.05 * g.random(), 0.96 - 0.08 * g.random()]) if q.tipo == 'patio' else np.array([1.0, 0.99, 0.96])
        return m * t

    def _cerca(self, q):
        x0, z0, x1, z1 = self._caja(q.an[0])
        S = self.partes_seg
        return ((np.maximum(S[:, 0], S[:, 2]) > x0 - 2) & (np.minimum(S[:, 0], S[:, 2]) < x1 + 2) &
                (np.maximum(S[:, 1], S[:, 3]) > z0 - 2) & (np.minimum(S[:, 1], S[:, 3]) < z1 + 2))

    # -- escalones entre zonas, bordes sueltos ------------------------------------------------------------
    def faldones(self):
        """Cierra con una cara vertical los saltos de cota entre zonas y los bordes con lo que pone otro módulo."""
        quads = defaultdict(list)
        lista = []
        for i, q in enumerate(self.zonas):
            for r in q.an:
                for a, c in zip(r, r[1:] + r[:1]):
                    ka, kc = _r4(a), _r4(c)
                    if q.tipo == 'campo' and not (_en(CAJA, *a) and _en(CAJA, *c)):
                        continue
                    j = self.vecina.get((kc, ka))
                    ya, yc = q.y[ka], q.y[kc]
                    if j is None:
                        continue
                    o = self.zonas[j]
                    za, zc = o.y[ka], o.y[kc]
                    if ya + yc <= za + zc or max(ya - za, yc - zc) < 0.004 or self.en_hueco((a[0] + c[0]) / 2, (a[1] + c[1]) / 2):
                        continue                     # lo cierra la zona que queda por encima, o el módulo que ponga ese suelo
                    lista.append((q, o, a, c, ya, yc, za, zc))
        if not lista:
            return
        tapa = pz.tapado_por_muro(self, np.array([((t[2][0] + t[3][0]) / 2, (t[2][1] + t[3][1]) / 2) for t in lista]))
        for (q, o, a, c, ya, yc, za, zc), t in zip(lista, tapa):
            if t:
                continue
            mat = 'concrete'
            if max(ya - za, yc - zc) > .35 and q.tipo not in ('campo', 'barranco', 'talud', 'tierra', 'bancal'):
                mat = 'alb_mamposteria_cal'
            if 'acera' in q.id or q.id == 'glorieta_isla':
                mat = 'curb'
            elif q.tipo == o.tipo == 'asfalto':
                mat = 'asphalt'
            elif q.tipo in ('campo', 'tierra', 'bancal', 'barranco', 'talud', 'jardin') and o.tipo in ('campo', 'tierra', 'bancal', 'barranco', 'talud'):
                mat = 'alb_bancal'
            # visto desde fuera de q (su lado bajo), el extremo izquierdo es c
            quads[mat].append(((c, min(yc, zc), yc), (a, min(ya, za), ya)))
        for mat, Q in quads.items():
            for (c, c0, c1), (a, a0, a1) in Q:
                L = math.dist(a, c)
                u0 = c[0] * 0.71 + c[1] * 0.71
                pts = [(c[0], c0, c[1]), (a[0], a0, a[1]), (a[0], a1, a[1]), (c[0], c1, c[1])]
                uv = [(u0, c0), (u0 + L, a0), (u0 + L, a1), (u0, c1)]
                g = 0.85 if mat == 'concrete' else 0.95
                b.malla(self.B, mat, pts, [(0, 1, 2), (0, 2, 3)], uv, (g, g * 0.98, g * 0.94, 1), 'vc')
                if max(a1 - a0, c1 - c0) > 0.10 and mat != 'curb':
                    b.col_tris(self.B, pts, [(0, 1, 2), (0, 2, 3)], 'concrete')


# ------------------------------------------------------------------------------------------------ montaje
def D_escalera(D):
    return D.escaleras()[0].peldanos[-1]


def construir(B, ctx):
    S = Suelo(B, ctx)
    for q in S.zonas:
        if q.id == 'escalinata':                     # los peldaños van aparte; aquí, solo lo que sobra por abajo
            e = D_escalera(ctx.datos)
            a, c = np.array(e.izq1), np.array(e.der1)
            n = np.array([-(c - a)[1], (c - a)[0]]) / np.hypot(*(c - a))
            n = n if n @ (a - np.array(e.izq0)) > 0 else -n
            q.solo = (tuple(map(float, (a + c) / 2)), tuple(map(float, n)))
        S.malla(q)
    pz.muros(S, CAJA, LEJOS)
    S.faldones()
    pz.escalinata(S)
    pz.mesetas(S)
    pz.arena(S)
    pz.sueltas(S)
    pz.rejillas(S)
    pz.tapas(S)
    pz.mortero(S, CAJA)
    pz.pintura(S)
    pz.patios(S, CAJA)
    ctx.terreno = S
    print(f'[terreno] {len(S.zonas)} zonas, {len(S.muros)} muros ({getattr(S, 'metidos', 0)} extremos metidos en su casa), {len(S.mesetas)} mesetas, {len(S.rejillas)} rejillas, {len(S.tapas)} tapas')
