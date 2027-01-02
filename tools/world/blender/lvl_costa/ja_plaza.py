"""La plaza del barrio (mp_jaen): goma de colores con ondas, cráter, torre submarina, parterres, bancos, pérgola y lo que dejó el temporal.

  altura(x, z)     cota terminada de mi zona (arrays o escalares): relieve sin el cráter ni los bultos de los juegos viejos, más cráter y ondas. No importa bpy
  ZONAS_SUELO      el contorno es ja_calles.PLAZA (equipo del suelo); en el borde la cota es exactamente la suya y no hay bordillo
  construir(B, ctx)
Piezas aparte: ja_crater.py (hormigón blanco), ja_torre.py (torre submarina) y ja_temporal.py (hoyo del pino, goma rota, pinaza, olas de goma en la acera y veletas). Kit propio: tools/blender/env/costa_juegos.py (red de trepa, columpio de arco, lavanda y santolina).
"""
import functools
import math

import numpy as np

from . import base as b
from . import datos as D
from . import ja_crater as CR
from . import ja_temporal as TE

# contorno provisional, por si ja_calles.py todavía no está
_CONTORNO = [(-35.6, -20.0), (-33.2, -21.1), (-29.5, -21.3), (-26.4, -20.9), (-23.0, -20.4), (-19.6, -19.4), (-16.4, -18.9), (-12.6, -18.5), (-9.6, -18.9), (-7.9, -20.6), (-7.3, -22.9), (-4.6, -22.0),
             (-2.0, -20.4), (0.6, -18.8), (3.4, -17.6), (6.6, -17.0), (9.6, -17.2), (12.4, -18.2), (15.2, -19.6), (17.9, -21.4), (16.7, -16.0), (15.7, -10.0), (15.0, -4.0), (14.5, 2.0), (14.1, 8.0),
             (13.7, 14.0), (13.2, 19.0), (12.3, 24.0), (11.0, 22.4), (9.2, 20.4), (7.0, 19.3), (3.6, 18.2), (0.0, 16.4), (-2.9, 14.2), (-5.6, 12.5), (-9.0, 11.5), (-12.0, 11.9), (-14.6, 13.0),
             (-16.6, 14.9), (-19.6, 15.7), (-23.0, 14.9), (-26.0, 13.9), (-31.2, 13.7), (-33.2, 11.2), (-35.0, 8.2), (-33.4, 6.6), (-35.2, 3.6), (-38.4, 0.6), (-41.9, -2.6), (-42.2, -7.0),
             (-41.8, -11.4), (-41.0, -15.0), (-38.6, -17.8)]


def curva(p, paso=.8, cerrada=True):
    """Catmull-Rom por los puntos p, con un vértice cada `paso` metros como mucho."""
    n, out = len(p), []
    for i in range(n if cerrada else n - 1):
        q = [p[(i + k) % n] if cerrada else p[min(n - 1, max(0, i + k))] for k in (-1, 0, 1, 2)]
        m = max(1, math.ceil(math.dist(q[1], q[2]) / paso))
        for j in range(m):
            t = j / m
            out.append(tuple(.5 * (2 * q[1][k] + (q[2][k] - q[0][k]) * t + (2 * q[0][k] - 5 * q[1][k] + 4 * q[2][k] - q[3][k]) * t * t + (3 * q[1][k] - q[0][k] - 3 * q[2][k] + q[3][k]) * t ** 3) for k in (0, 1)))
    return out if cerrada else out + [tuple(p[-1])]


try:
    from . import ja_calles as _CA
    PLAZA = [tuple(map(float, p[:2])) for p in _CA.PLAZA]
    _borde = _CA.altura
except ImportError:
    PLAZA, _borde = curva(_CONTORNO), D.altura
if b.area(PLAZA) < 0:
    PLAZA = PLAZA[::-1]
ZONAS_SUELO = [dict(id='plaza', anillo=PLAZA)]

PINO = (-19.4, 13.5)
RED, COLUMPIO = (-4.0, -18.5, .10), (9.6, -9.6, .30)             # x, z, giro
TORRE = (7.0, 5.5)

# ondas de goma: lomas (x, z, radio, alto) y una tanda de crestas (x, z, rumbo de la cresta, largo, paso, cuántas, alto)
LOMAS = [(-29.4, -12.2, 2.5, .36), (-30.2, .6, 3.0, .44), (-24.5, 4.0, 2.2, .30), (-36.9, 2.4, 1.7, .22)]
CRESTAS = [(-37.1, -8.4, math.pi / 2 - .10, 9.0, 2.3, 3, .30)]
# hondonadas de la goma, donde queda el agua: x, z, radio a lo largo, radio a lo ancho, giro, hondo
CUENCOS = [(-23.9, -8.8, 2.6, 1.3, 1.25, .038), (-27.4, 8.2, 1.5, .9, .4, .03), (10.6, .7, 2.1, 1.05, 1.2, .036), (11.3, -3.4, 1.1, .7, .2, .026), (-34.4, -13.9, 1.5, 1.0, .5, .03), (-13.2, -16.5, 2.3, .85, .08, .034),
           (-28.2, -18.0, 1.5, .8, .1, .028), (-1.4, 11.0, 1.7, .65, -.35, .030), (9.2, 12.0, 1.5, .9, 1.3, .03), (-22.0, 7.9, 1.8, .9, 1.0, .034), (1.9, -14.3, 1.5, .6, .3, .026), (-33.6, 3.6, .9, .6, 0, .022),
           (12.2, 16.4, 1.0, .7, 1.4, .026), (-8.3, -16.6, 1.1, .5, 0, .022)]


def _dist(q, x, z, cerrado=True):
    """Distancia a una polilínea (arrays; con un punto suelto, todos los tramos de una vez)."""
    q = np.asarray(q, float)
    r = np.roll(q, -1, 0) if cerrado else q[1:]
    if np.ndim(x) == 0 and np.ndim(z) == 0:
        p, d = q[:len(r)], r - q[:len(r)]
        t = np.clip(((x - p[:, 0]) * d[:, 0] + (z - p[:, 1]) * d[:, 1]) / np.maximum(1e-9, (d * d).sum(1)), 0, 1)
        return np.hypot(x - p[:, 0] - t * d[:, 0], z - p[:, 1] - t * d[:, 1]).min()
    out = np.full(np.shape(x), 1e9)
    for (x0, z0), (x1, z1) in zip(q, r):
        dx, dz = x1 - x0, z1 - z0
        t = np.clip(((x - x0) * dx + (z - z0) * dz) / max(1e-9, dx * dx + dz * dz), 0, 1)
        out = np.minimum(out, np.hypot(x - x0 - t * dx, z - z0 - t * dz))
    return out


def _s(a, c, v):
    t = np.clip((v - a) / (c - a), 0, 1)
    return t * t * (3 - 2 * t)


_f = lambda x, z: np.stack([np.ones_like(x), x / 20, z / 20, x * x / 400, x * z / 400, z * z / 400], -1)  # noqa: E731
_K = None


def _llano(x, z):
    """La plaza sin cráter ni bultos: superficie suave ajustada a lo que no es juego."""
    global _K
    if _K is None:
        X, Z = np.meshgrid(np.arange(-44, 20.1, .5), np.arange(-24, 26.1, .5))
        m = b.dentro_anillos([PLAZA], X, Z) & (np.hypot(X - CR.C[0], Z - CR.C[1]) > 13.6)
        X, Z = X[m], Z[m]
        Y, A, w = D.terreno(X, Z), _f(X, Z), np.ones(len(X))
        for _ in range(25):
            k = np.linalg.lstsq(A * w[:, None], Y * w, rcond=None)[0]
            r = Y - A @ k
            w = np.sqrt(np.clip(1 - (r / .22) ** 2, 0, 1)) + 1e-3
        _K = k
    return _f(x, z) @ _K


def suelo(x, z):
    """Cota de la plaza sin el cráter ni las ondas (en el borde, la de fuera)."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    d = np.where(b.dentro_anillos([PLAZA], x, z), _dist(PLAZA, x, z), 0)
    t = _s(0, 3.0, d)
    return np.asarray(_borde(x, z), float) * (1 - t) + _llano(x, z) * t


def _elipse(x, z, c):
    s, k = math.sin(c[4]), math.cos(c[4])
    u, v = (x - c[0]) * k - (z - c[1]) * s, (x - c[0]) * s + (z - c[1]) * k
    return np.hypot(u / c[2], v / c[3])


def ondas(x, z):
    """Lomas, crestas, hondonadas y el hoyo del pino caído."""
    out = np.zeros(np.shape(x))
    for cx, cz, r, h in LOMAS:
        d = np.hypot(x - cx, z - cz) / r
        out = out + h * np.where(d < 1, (1 - d * d) ** 2 * (1 + .6 * d * d), 0)
    for cx, cz, g, l, p, n, h in CRESTAS:
        ux, uz = math.cos(g), -math.sin(g)
        u, v = (x - cx) * ux + (z - cz) * uz, (x - cx) * uz - (z - cz) * ux
        v = v + .35 * np.sin(u * .55)
        m = np.abs(v) < n * p / 2
        out = out + np.where(m, h * np.square(np.cos(math.pi * (v / p + (n + 1) % 2 / 2))), 0) * _s(l / 2, l / 2 - 1.6, np.abs(u))
    for c in CUENCOS:
        out = out - c[5] * _s(1.25, .35, _elipse(x, z, c))
    out = out + TE.hondo(x, z)
    e = np.hypot(x - PINO[0], z - PINO[1])
    return (out + .09 * _s(1.9, .5, e)) * _s(0, 1.2, _dist(PLAZA, x, z))


@functools.lru_cache(None)
def _altura1(x, z):
    """altura() de un punto suelto, sin recorrer los bordes en Python."""
    q, r = _PZ, _PZ1
    k = (q[:, 1] > z) != (r[:, 1] > z)
    dentro = np.count_nonzero(x < (r[k, 0] - q[k, 0]) * (z - q[k, 1]) / (r[k, 1] - q[k, 1]) + q[k, 0]) % 2
    t = float(_s(0, 3.0, _dist(q, x, z))) if dentro else 0.0
    y = (float(_borde(x, z)) * (1 - t) if t < 1 else 0) + (float(_llano(x, z)) * t if t > 0 else 0)
    d = math.hypot(x - CR.C[0], z - CR.C[1])
    return float(y + (float(CR.relieve(x, z)) if d < 14 else 0) + (float(ondas(x, z)) if d > 11 else 0))


_PZ = np.asarray(PLAZA, float)
_PZ1 = np.roll(_PZ, -1, 0)


def altura(x, z):
    """Cota terminada de la zona. Dentro del cráter, la cara de hormigón (peldaños y tobogán van por encima)."""
    if np.ndim(x) == 0 and np.ndim(z) == 0:
        return _altura1(float(x), float(z))
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    y = suelo(x, z) + CR.relieve(x, z) + np.where(np.hypot(x - CR.C[0], z - CR.C[1]) > 11, ondas(x, z), 0)
    return float(y) if y.ndim == 0 else y


# ------------------------------------------------------------------------------------------------ colores de la goma
_GOMA = (.5963, .5947, .5808)                                    # color medio de mp_caucho (materials.mas.2.json)


def _goma(c, k=.70):
    """Tinte de la goma a un color. El tinte solo oscurece: se baja todo por igual (k) para que el azul no pierda su azul."""
    return tuple(min(1.0, k * v / g) for v, g in zip(b.hexa(c)[:3], _GOMA))


def _rodales(x, z):
    """(claro u oscuro del paño, arena metida en el poro a rodales) en cada punto."""
    f1, f2 = np.sin(x * .21 + 1.3) * np.sin(z * .27 + .4), np.sin(x * .83 + z * .31) * np.sin(z * .71 - x * .2 + 2)
    f3 = np.sin(x * .37 + 1.1 * np.sin(z * .29 + .7)) * np.sin(z * .43 + 1.3 * np.sin(x * .23 + 2.1)) + .35 * np.sin(x * 1.13 + 1.7 * np.sin(z * .9))
    return 1 + .045 * f1 + .03 * f2, f2, .27 * _s(.42, 1.08, f3)


def tono(color, x, z):
    """COLOR_0 de la goma de un color en un punto, con los mismos rodales que el suelo."""
    l, _, a = (float(v) for v in _rodales(np.float64(x), np.float64(z)))
    return (color[0] * l, color[1] * l, color[2] * l, max(.62, .95 - .6 * a))


AZUL, ARENA, VERDE, HONDO = (_goma(c) for c in ('#8DB8E8', '#D9B377', '#7FA288', '#5E93D0'))
CLARO = _goma('#B4D2EC', .57)                                    # el más claro, más bajo que los demás: mojado y con el sol de cara salía blanco


def mancha(cx, cz, rx, rz, clave, n=30, v=.10, giro=0.0):
    """Contorno cerrado blando alrededor de un centro."""
    r = b.azar('mancha', clave)
    f = [(k, r.uniform(-1, 1) * v / k ** .7, r.uniform(0, 6.28)) for k in (2, 3, 4, 5)]
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        q = 1 + sum(w * math.sin(k * a + p) for k, w, p in f)
        x, z = rx * q * math.cos(a), rz * q * math.sin(a)
        out.append((cx + x * math.cos(giro) + z * math.sin(giro), cz - x * math.sin(giro) + z * math.cos(giro)))
    return out


def franja(eje, ancho, paso=.3):
    """Banda cerrada de ancho variable (número o función de t) por una curva."""
    e = curva(eje, paso, False)
    f = ancho if callable(ancho) else lambda t: ancho
    n = len(e)
    a = [f(i / (n - 1)) / 2 for i in range(n)]
    I, Z = [], []
    for i in range(n):
        p, q = e[max(0, i - 1)], e[min(n - 1, i + 1)]
        L = math.dist(p, q)
        nx, nz = (q[1] - p[1]) / L, -(q[0] - p[0]) / L
        I.append((e[i][0] + nx * a[i], e[i][1] + nz * a[i]))
        Z.append((e[i][0] - nx * a[i], e[i][1] - nz * a[i]))
    return I + Z[::-1]


def _zonas():
    """Lo pintado, de abajo arriba: (material o None, tinte, contorno). Lo último que contiene al punto, manda."""
    ola = lambda t: .25 + .75 * math.sin(math.pi * min(1, max(0, t))) ** .6  # noqa: E731
    a0 = math.radians(CR.RUMBO)
    anillo = []
    for i in range(181):                                         # corona verde del norte: por fuera, ondulada; por dentro se mete bajo el hormigón
        D_ = 30 + (243 - 30) * i / 180
        r = 14.0 + 1.5 * math.sin(D_ * .061) + .8 * math.sin(D_ * .137 + 1)
        r *= 1 - .16 * _s(215, 243, D_) - .16 * _s(52, 30, D_)
        anillo.append((CR.C[0] + r * math.cos(a0 + math.radians(D_)), CR.C[1] + r * math.sin(a0 + math.radians(D_))))
    boca = []
    for D_, r in ((146, 8.4), (140, 12.6), (150, 14.6), (164, 15.6), (176, 15.2), (188, 15.4), (200, 14.2), (206, 12.4), (200, 8.4)):
        boca.append((CR.C[0] + r * math.cos(a0 + math.radians(D_)), CR.C[1] + r * math.sin(a0 + math.radians(D_))))
    Z = [(None, AZUL, None),
         (None, CLARO, curva([(-34.5, -23), (-31.2, -17.5), (-27.0, -13.0), (-25.2, -8.0), (-25.9, -1.5), (-24.0, 4.0), (-25.4, 9.5), (-28.5, 16), (-38, 16), (-46, 0), (-46, -16), (-40, -24)], .3)),
         (None, ARENA, curva([(-38.0, -24), (-35.4, -19.0), (-33.0, -15.6), (-34.2, -11.0), (-32.2, -6.0), (-33.6, -1.8), (-32.3, 1.5), (-35.4, 4.4), (-37, 8), (-48, 6), (-48, -18)], .3)),
         (None, VERDE, anillo + [CR.C]),
         (None, ARENA, curva(boca, .3)),
         (None, ARENA, curva([(3.4, 1.0), (4.3, -3.2), (7.0, -4.6), (10.2, -3.0), (12.2, .6), (15.4, 3.6), (16.5, 7.0), (14.6, 9.6), (10.6, 9.6), (7.0, 10.2), (3.6, 9.2), (2.7, 5.0)], .3)),
         (None, VERDE, mancha(COLUMPIO[0], COLUMPIO[1], 3.9, 3.6, 'columpio', 84, .05)),
         (None, HONDO, mancha(RED[0], RED[1], 4.7, 2.15, 'red', 76, .05, RED[2])),
         (None, HONDO, franja([(-29.6, -20.5), (-28.2, -16.2), (-30.8, -11.6), (-28.3, -6.6), (-30.2, -2.4), (-27.4, 2.2), (-29.3, 6.5)], lambda t: .95 * ola(t))),
         (None, AZUL, franja([(-27.6, -19.5), (-26.4, -15.6), (-28.7, -11.2), (-26.5, -6.4), (-28.0, -2.0), (-25.6, 2.6), (-27.0, 6.2)], lambda t: .55 * ola(t))),
         (None, CLARO, franja([(-15.5, -18.2), (-11.6, -17.2), (-8.9, -17.9)], lambda t: .5 * ola(t))),
         (None, HONDO, franja([(1.5, 10.6), (3.0, 7.2), (.6, 9.9), (-4.6, 11.9)][::-1], lambda t: .6 * ola(t)))]
    r = b.azar('burbujas')
    for cx, cz, n, R in ((-22.4, -3.2, 5, 1.05), (-37.2, -13.4, 4, .8), (-23.6, 9.6, 4, .8), (11.9, 7.6, 3, .7), (.9, -11.6, 3, .6), (12.6, -6.6, 3, .55), (-30.5, -6.4, 3, .6)):
        a = r.uniform(0, 6)
        for i in range(n):
            q = R * (1 - .17 * i) * r.uniform(.75, 1.0)
            d = (R * 1.5) * (.35 + .55 * i) if i else 0
            a += r.uniform(1.6, 2.6)
            x, z = cx + d * math.cos(a), cz + d * math.sin(a)
            m = 24 + 4 * round(q * 7)
            Z.append((None, (CLARO, HONDO, ARENA)[(i + n) % 3 if cx > -30 else (i + n) % 2], [(x + q * math.cos(t), z + q * math.sin(t)) for t in (2 * math.pi * k / m for k in range(m))]))
    Z += [(None, _goma(p[5]), _parche(*p)) for p in PARCHES]
    Z += [(None, (.150, .150, .156), mancha(x, z, q, q * .72, ('calva', i), 26, .15, i * 1.3)) for i, (x, z, q) in enumerate(CALVAS)]
    return Z


# remiendos de la goma, cada uno dentro de un solo color y en llano: x, z, giro, largo, ancho, color (tandas más nuevas o más comidas por el sol).
# Calvas donde se ha ido la capa de color y asoma la base negra: x, z, radio
PARCHES = [(-20.81, -7.76, 1.56, 1.15, .82, '#7BABE2'), (-17.86, -15.4, 1.67, 1.21, .62, '#A3BDD6'), (-24.86, -1.5, 1.67, 1.12, .86, '#A3BDD6'), (-31.94, -8.17, 1.84, 1.46, .68, '#98C0E4'), (-15.77, 9.45, 1.76, 1.48, .64, '#7BABE2'),
           (10.47, 16.87, -.03, 1.31, .64, '#7BABE2'), (12.99, -14.65, 1.43, 1.16, .96, '#A3BDD6'), (2.14, -10.78, .17, .81, .71, '#C0965A'), (-3.17, 10.47, .03, 1.28, .86, '#7BABE2'), (12.87, 5.53, .2, 1.17, .69, '#DDC197')]
CALVAS = [(13.9, 7.35, .24), (-3.9, -13.3, .27), (9.9, -8.9, .33), (9.1, -10.3, .22), (6.7, -3.05, .26), (-6.6, -16.75, .24), (-1.5, -17.1, .28), (-24.9, 9.0, .22), (-17.9, -11.9, .18), (12.6, -1.6, .25)]


def _parche(x, z, g, L, A, _=None):
    """Contorno del remiendo: cortado a cuchilla, no del todo a escuadra."""
    r = b.azar('parche', x, z)
    c, s = math.cos(g), math.sin(g)
    q = [(u * L / 2 + r.uniform(-.03, .03), v * A / 2 + r.uniform(-.03, .03)) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    q = [(a[0] + (d[0] - a[0]) * i / 3, a[1] + (d[1] - a[1]) * i / 3) for a, d in zip(q, q[1:] + q[:1]) for i in range(3)]
    return [(x + u * c + v * s, z - u * s + v * c) for u, v in q]


PARTERRES = {
    'no': curva([(-37.0, -18.9), (-34.9, -16.6), (-32.4, -15.2), (-29.8, -15.9), (-27.6, -17.4), (-26.4, -19.4), (-26.2, -23), (-37, -23)], .4),
    'ne': curva([(.2, -18.2), (.9, -16.4), (3.4, -15.1), (7.0, -14.9), (11.0, -16.2), (14.6, -18.3), (17.3, -20.2), (19, -24), (0, -23.5)], .4),
    's': curva([(-3.9, 15.6), (-2.7, 12.8), (.0, 11.7), (3.3, 12.5), (6.2, 14.5), (8.4, 16.9), (10.2, 19.4), (12.3, 22.6), (13, 27), (2, 21), (-4, 18)], .4),
    'so': curva([(-36.4, 8.6), (-33.6, 6.5), (-31.0, 6.1), (-28.2, 7.4), (-26.1, 9.5), (-25.4, 12.0), (-25.9, 16), (-32, 16)], .4),
}
GRAVA = ('mp_grava_volcanica', (1, 1, 1)) if 'mp_grava_volcanica' in b.SUELOS else ('mp_grava', None)


# ------------------------------------------------------------------------------------------------ suelo
def _suelo(B, ctx):
    r = b.azar('ja_plaza', 'suelo')
    grava = GRAVA if 'mp_grava_volcanica' in b.SUELOS else ('mp_grava', (.52, .36, .33))
    alcorque = mancha(*PINO, 1.45, 1.35, 'alcorque', 48, .05)
    hoyo = TE.BISAGRA
    Z = _zonas() + [(grava[0], grava[1], q) for q in PARTERRES.values()] + [('mp_tierra', (.62, .55, .48), alcorque), ('mp_tierra_removida' if 'mp_tierra_removida' in b.SUELOS else 'mp_tierra', (.95, .92, .90), hoyo)]
    hueco = CR.HORMIGON
    hueco = [(p[0] + (q[0] - p[0]) * i / 4, p[1] + (q[1] - p[1]) * i / 4) for p, q in zip(hueco, hueco[1:] + hueco[:1]) for i in range(4)]
    ar = []
    for _, _, q in Z[1:]:
        for p, s in zip(q, q[1:] + q[:1]):
            if b.dentro_anillos([PLAZA], *p) or b.dentro_anillos([PLAZA], *s):
                ar.append((p, s))
    for j in range(CR.N):                                       # las aristas de la ladera verde son las del cráter
        k = (j + 1) % CR.N
        if not CR.duro(j):                                      # también la diagonal de cada cara (ja_crater._caras las alterna): sin ella la goma se separaba 14 cm
            ar += [(CR._D[j][:2], CR._D[k][:2]), (CR._C[j][:2], CR._D[k][:2]) if j % 2 else (CR._D[j][:2], CR._C[k][:2])]
        if not CR.duro(j) and not CR.duro(j - 1):
            ar.append((CR._C[j][:2], CR._D[j][:2]))
    # puntos: cada 1,5 m, y más juntos donde el suelo se mueve
    def rejilla(x0, z0, x1, z1, p):
        X, W = np.meshgrid(np.arange(x0, x1 + .01, p), np.arange(z0, z1 + .01, p))
        X = X + (np.arange(X.shape[0]) % 2)[:, None] * p / 2
        return X.ravel(), W.ravel()
    PX, PZ = rejilla(-43, -24, 18, 25, 1.5)
    m = np.hypot(PX - CR.C[0], PZ - CR.C[1]) > 12.7
    capas = [(PX[m], PZ[m])]
    for cx, cz, R, _ in LOMAS:
        x, z = rejilla(cx - R, cz - R, cx + R, cz + R, .55)
        m = np.hypot(x - cx, z - cz) < R
        capas.append((x[m], z[m]))
    for cx, cz, g, l, p, n, _ in CRESTAS:
        u, v = np.meshgrid(np.arange(-l / 2, l / 2 + .01, 1.0), np.arange(-n * p / 2, n * p / 2 + .01, p / 6))
        u, v = u.ravel(), v.ravel()
        v = v - .35 * np.sin(u * .55)
        ux, uz = math.cos(g), -math.sin(g)
        capas.append((cx + u * ux + v * uz, cz + u * uz - v * ux))
    for c in CUENCOS:
        R = max(c[2], c[3]) * 1.3
        x, z = rejilla(c[0] - R, c[1] - R, c[0] + R, c[1] + R, .5)
        m = _elipse(x, z, c) < 1.3
        capas.append((x[m], z[m]))
    X, W = np.concatenate([c[0] for c in capas]), np.concatenate([c[1] for c in capas])
    lim = .33                                                   # sin astillas: ni pegados al borde ni a las líneas de color ni entre ellos
    ok = b.dentro_anillos([PLAZA, hueco], X, W) & (_dist(PLAZA, X, W) > .4) & (_dist(hueco, X, W) > .4)
    for p, s in ar:
        cerca = ok & (np.abs(X - p[0]) < 2.5) & (np.abs(W - p[1]) < 2.5)
        if cerca.any():
            ok[cerca] = _dist([p, s], X[cerca], W[cerca], False) > lim
    X, W = X[ok], W[ok]
    vistos, pts = {}, []
    for x, z in zip(X[::-1].tolist(), W[::-1].tolist()):         # las capas finas mandan sobre la de 1,5 m
        k = (round(x / .4), round(z / .4))
        if any(math.hypot(x - q[0], z - q[1]) < .36 for i in (-1, 0, 1) for j in (-1, 0, 1) for q in vistos.get((k[0] + i, k[1] + j), ())):
            continue
        vistos.setdefault(k, []).append((x, z))
        pts.append((x, z))
    X, W = (v.ravel() for v in np.meshgrid(np.arange(*TE.BORDE_X, .19), np.arange(*TE.BORDE_Z, .17)))      # el hoyo del pino, mucho más fino
    X = X + (np.round((W - TE.BORDE_Z[0]) / .17) % 2) * .095
    m = b.dentro_anillos([hoyo], X, W) & (_dist(hoyo, X, W) > .07)
    pts = [p for p in pts if not b.dentro_anillos([hoyo], *p)] + list(zip(X[m].tolist(), W[m].tolist()))
    P, T = b.triangula([PLAZA, hueco], pts, ar)
    A = np.array(P)
    Y = altura(A[:, 0], A[:, 1])
    T = np.array(T)[:, ::-1]
    V = np.stack([A[:, 0], Y, A[:, 1]], 1)
    N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    nr = np.zeros_like(V)
    for k in range(3):
        np.add.at(nr, T[:, k], N)
    nr /= np.linalg.norm(nr, axis=1)[:, None]
    c = A[T].mean(1)
    dueno = np.zeros(len(T), int)
    for i, (_, _, q) in enumerate(Z):
        if q:
            dueno[b.dentro_anillos([q], c[:, 0], c[:, 1])] = i
    # variación grande del tinte: paños extendidos en días distintos, bordes lavados y polvo junto a la grava
    dg = np.minimum.reduce([_dist(q, A[:, 0], A[:, 1]) for q in PARTERRES.values()])
    luz, f2, arena = _rodales(A[:, 0], A[:, 1])
    pie = np.exp(-np.maximum(0, np.hypot(A[:, 0] - CR.C[0], A[:, 1] - CR.C[1]) - 12.3) / .5) * .10
    polvo = np.clip(1 - .22 * np.exp(-dg / .45) * (.6 + .4 * f2), .6, 1)
    polvo = np.clip(polvo - arena, .44, 1)                       # arena que trajo el temporal, metida en el poro a rodales
    for i, (mat, tinte, _) in enumerate(Z):
        t = T[dueno == i]
        if not len(t):
            continue
        us, inv = np.unique(t, return_inverse=True)
        t = inv.reshape(-1, 3)
        goma = mat is None
        k = (luz * (1 - pie))[us] if goma else luz[us]
        if i == len(Z) - 1:                                     # en lo hondo, la tierra sigue húmeda
            k = k * (1 - .45 * np.clip(-TE.hondo(A[us, 0], A[us, 1]) / .38, 0, 1) ** .8)
        col = [(tinte[0] * l, tinte[1] * l, tinte[2] * l, a) for l, a in zip(k, polvo[us] if goma else np.ones(len(us)))]
        for (cx, cz) in {b.geo.cell_of(*A[us[q[0]]]) for q in t}:
            s = [tuple(map(int, q)) for q in t if b.geo.cell_of(*A[us[q[0]]]) == (cx, cz)]
            CR.malla_c(B, mat or 'mp_caucho', [tuple(map(float, V[k])) for k in us], s, [(float(A[k, 0]), float(-A[k, 1])) for k in us], col, 'lm', True, [tuple(map(float, nr[k])) for k in us], (cx, cz))
    return alcorque


def _tira(B, linea, ancho, alza, mat, tinte, modo='vc'):
    """Tira plana sobre el suelo."""
    n = len(linea)
    pts, uv, L = [], [], 0
    for i in range(n):
        p, q = linea[max(0, i - 1)], linea[min(n - 1, i + 1)]
        k = math.dist(p, q)
        nx, nz = (q[1] - p[1]) / k * ancho / 2, -(q[0] - p[0]) / k * ancho / 2
        L += math.dist(linea[i - 1], linea[i]) if i else 0
        for s in (1, -1):
            x, z = linea[i][0] + s * nx, linea[i][1] + s * nz
            pts.append((x, altura(x, z) + alza, z))
            uv.append((L, s * ancho / 2))
    b.malla(B, mat, pts, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2)[::-1] if b.geo.poly_normal([pts[2 * i + k] for k in (0, 1, 3, 2)])[1] < 0 else (2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n - 1)], uv, tinte, modo)


def _costuras(B):
    """Juntas de tajo de la goma: líneas casi rectas de un centímetro, donde el suelo no se mueve."""
    quieto = lambda x, z: abs(float(ondas(np.float64(x), np.float64(z)))) < .004 and math.hypot(x - CR.C[0], z - CR.C[1]) > 12.9 and bool(b.dentro_anillos([PLAZA] + list(PARTERRES.values()), x, z)) and float(_dist(PLAZA, x, z)) > .15  # noqa: E731
    for p, q in (((-25.6, -21.5), (-22.3, 15.5)), ((-43, -3.4), (-21, -5.6)), ((-43, 2.9), (-20, 1.4)), ((-36, -11.9), (-19, -13.2)), ((-6.4, -23), (-6.0, -14)), ((.3, -19), (5.2, 11)), ((3, -5.3), (16, -7.4)),
                 ((10.8, -16.5), (11.9, 23)), ((3, 10.9), (15, 9.9)), ((-16.8, -19), (-16.2, -11)), ((-21, 7.5), (-13, 14.8)), ((4, 3.4), (16, 1.9))):
        L = math.dist(p, q)
        n, tramo = int(L / .5), []
        for i in range(n + 1):
            x, z = p[0] + (q[0] - p[0]) * i / n + .012 * math.sin(i * .9), p[1] + (q[1] - p[1]) * i / n + .012 * math.sin(i * .7 + 1)
            if quieto(x, z) and i < n:
                tramo.append((x, z))
                continue
            if len(tramo) > 2:
                _tira(B, tramo, .008, .0030, 'flat', (.085, .10, .115, .93))
            tramo = []
    for p in PARCHES:
        q = _parche(*p)
        for i in range(0, 12, 3):
            _tira(B, [q[(i + k) % 12] for k in range(4)], .0065, .0028, 'flat', (.10, .12, .135, .93))


def _corten(B, anillo, alto=.065, hundido=.10):
    """Pletina de acero corten de 8 mm: canto superior y las dos caras. Solo lo que cae dentro de la plaza."""
    dentro = [bool(b.dentro_anillos([PLAZA], *p)) for p in anillo]
    n = len(anillo)
    if all(dentro):
        tramos = [anillo + anillo[:1]]
    else:
        k0 = next(i for i in range(n) if dentro[i] and not dentro[i - 1])
        tramos, t = [], []
        for i in range(n + 1):
            p = anillo[(k0 + i) % n]
            if dentro[(k0 + i) % n] and i < n:
                t.append(p)
            elif t:
                tramos.append(t)
                t = []
    for t in tramos:
        if len(t) < 2:
            continue
        iz, de = b.desplaza(t, .004), b.desplaza(t, -.004)
        y = [altura(*p) for p in t]
        P = lambda q, h: [(x, v + h, z) for (x, z), v in zip(q, y)]  # noqa: E731, B023
        c = (.47, .285, .30, 1)                                 # 'rust' es óxido naranja claro; el corten de un parque es pardo oscuro
        b.cinta(B, 'rust', P(iz, -hundido)[::-1], P(iz, alto)[::-1], c, 'vc', True)
        b.cinta(B, 'rust', P(de, -hundido), P(de, alto), c, 'vc', True)
        b.cinta(B, 'rust', P(iz, alto)[::-1], P(de, alto)[::-1], (.62, .38, .38, 1), 'vc', True)


# ------------------------------------------------------------------------------------------------ bancos, fuente, panel y pérgola
def _banco(B, eje, ancho=.46, alto=.44):
    """Banco corrido de hormigón blanco en curva, con los cantos matados y el pie remetido; una junta cada metro y medio."""
    e = curva(eje, .5, False)
    n = len(e)
    y = [altura(*p) for p in e]
    top, pie, h = sum(y) / n + alto, min(y) - .10, ancho / 2
    per = [(-h + .06, pie), (-h + .06, top - .13), (-h, top - .11), (-h, top - .025), (-h + .025, top), (h - .025, top), (h, top - .025), (h, top - .11), (h - .06, top - .13), (h - .06, pie)]
    nor = []
    for i in range(n):
        p, q = e[max(0, i - 1)], e[min(n - 1, i + 1)]
        L = math.dist(p, q)
        nor.append(((q[1] - p[1]) / L, -(q[0] - p[0]) / L))
    P = [[(e[i][0] + nor[i][0] * a, v, e[i][1] + nor[i][1] * a) for a, v in per] for i in range(n)]
    U = [0.0]
    for p, q in zip(e, e[1:]):
        U.append(U[-1] + math.dist(p, q))
    w = 0.0
    al = b.geo.poly_normal([P[0][4], P[1][4], P[1][5], P[0][5]])[1] > 0
    for k in range(len(per) - 1):
        d = math.dist(per[k], per[k + 1])
        pts, uv = [q for i in range(n) for q in (P[i][k], P[i][k + 1])], [q for u in U for q in ((u, w), (u, w + d))]
        t = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)]
        c = .78 if k in (0, 8) else .9 if k in (1, 7) else 1.0
        b.malla(B, CR.MAT, pts, t if al else [q[::-1] for q in t], uv, (c, c, c * .99, .55 if k in (3, 4, 5) else .12), 'lm' if k == 4 else 'vc')
        w += d
    for i, j in ((0, 1), (-1, -2)):
        f = P[i]
        nn, d = b.geo.poly_normal(f), (e[i][0] - e[j][0], e[i][1] - e[j][1])
        B.poly(CR.MAT, f if nn[0] * d[0] + nn[2] * d[1] > 0 else f[::-1], (.95, .95, .94, .2), 'vc')
    for k in range(3, n - 2, 3):                                # junta entre piezas
        g = math.atan2(nor[k][0], nor[k][1])
        B.obox('flat', (e[k][0], top - .0008, e[k][1]), (.007, .0050, ancho - .05), g, (.15, .145, .135, .9), 'vc', 't')
        for s in (-1, 1):
            B.obox('flat', (e[k][0] + nor[k][0] * s * (h - .0005), top - .11, e[k][1] + nor[k][1] * s * (h - .0005)), (.007, .085, .009), g, (.15, .145, .135, .9), 'vc', 'fk')


def _fuente(B, x, z, g):
    """Fuente de beber: pilar de acero oscuro con pileta inclinada, caño, pulsador y rejilla."""
    y = altura(x, z)
    c, s = math.cos(g), math.sin(g)
    Q = lambda u, v, w: (x + u * c + w * s, y + v, z - u * s + w * c)  # noqa: E731
    OSC, INOX = (.060, .066, .070, .46), (.42, .43, .44, .26)
    B.obox('flat', Q(0, -.03, 0), (.30, .86, .22), g, OSC, 'vc')
    B.obox('flat', Q(0, 0, 0), (.40, .012, .32), g, (.10, .10, .105, .5), 'vc')
    f = b.Frame(Q(0, .86, 0), (c, 0, -s), (0, 1, 0), (s, 0, c))
    a = [(-.19, 0, .30), (.19, 0, .30), (.19, .07, -.13), (-.19, .07, -.13)]
    B.quad_uv('flat', [f.p(*p) for p in a], [(0, 0)] * 4, INOX, 'vc')
    bajo = [(p[0], -.05, p[2]) for p in a]
    for i in range(4):
        j = (i + 1) % 4
        B.quad_uv('flat', [f.p(*bajo[i]), f.p(*bajo[j]), f.p(*a[j]), f.p(*a[i])], [(0, 0)] * 4, OSC, 'vc')
    B.quad_uv('flat', [f.p(*p) for p in bajo[::-1]], [(0, 0)] * 4, OSC, 'vc')
    h = [(.13 * math.cos(t), .045 - .163 * (.10 + .11 * math.sin(t)) + .004, .10 + .11 * math.sin(t)) for t in [i * math.pi / 8 for i in range(16)]]
    B.quad_uv('flat', [f.p(*p) for p in h[::-1]], [(0, 0)] * 16, (.16, .165, .17, .22), 'vc')
    B.tube('flat', [f.p(0, .05, -.09), f.p(0, .17, -.09), f.p(0, .205, -.06), f.p(0, .20, -.01), f.p(0, .17, .012)], .012, 8, INOX)
    B.cylinder('flat', f.p(.13, .068, -.08), .018, .016, 10, INOX, 'vc')
    for k in range(-5, 6):
        B.obox('flat', Q(k * .032, .001, .42), (.012, .014, .34), g, (.09, .09, .092, .5), 'vc', 'frlt')
    B.collider_obox(Q(0, .46, .06), (.38, .92, .42), g, 'metal', shoot=True)


def _panel(B, x, z, g):
    """Panel de normas del parque: blanco y morado, con pictogramas y renglones inventados, entre dos postes."""
    y = altura(x, z)
    c, s = math.cos(g), math.sin(g)
    fr = b.Frame((x, y, z), (c, 0, -s), (0, 1, 0), (s, 0, c))
    GR, BL, MO, CL = (.10, .105, .11, .5), (.80, .80, .78, .40), b.hexa('#5B3B8C'), b.hexa('#c9bfe0')
    for u in (-.56, .56):
        B.box_frame('flat', fr, u - .03, u + .03, -.15, 2.12, -.03, .03, GR, 'vc', 'frlkt')
    B.box_frame('flat', fr, -.53, .53, .62, 2.04, -.018, .018, BL, 'vc')
    cara = lambda u0, v0, u1, v1, col, a=.4, e=.0265: [B.quad_uv('flat', [fr.p(*p, w) for p in ([(u0, v0), (u1, v0), (u1, v1), (u0, v1)][::k])], [(0, 0)] * 4, (*col[:3], a), 'vc') for w, k in ((e, 1), (-e, -1))]  # noqa: E731
    cara(-.50, 1.78, .50, 2.01, MO, e=.0222)                     # lo impreso, en dos capas a 4 mm: al ras parpadea de lejos
    cara(-.44, 1.88, .10, 1.94, (.85, .85, .85))
    cara(-.44, 1.825, -.12, 1.85, CL)
    r = b.azar('panel')
    for i in range(4):
        v = 1.60 - i * .165
        for w, k in ((.0222, 1), (-.0222, -1)):
            q = [(-.40 * 1 + .060 * math.cos(t), v + .060 * math.sin(t)) for t in [j * math.pi / 7 for j in range(14)]]
            B.quad_uv('flat', [fr.p(*p, w) for p in q[::k]], [(0, 0)] * 14, (*(MO if i % 2 == 0 else b.hexa('#d9542b'))[:3], .4), 'vc')
        cara(-.425, v - .008, -.375, v + .008, (.85, .85, .85))
        for k in range(3):
            cara(-.29, v + .030 - k * .036, -.29 + r.uniform(.45, .74), v + .044 - k * .036, (.12, .12, .14), .5)
    cara(-.50, .66, .50, .86, CL, e=.0222)
    for i in range(6):
        cara(-.46 + i * .16, .70, -.46 + i * .16 + .10, .70 + r.uniform(.04, .12), MO)
    B.collider_obox(fr.p(0, 1.06, 0), (1.2, 2.12, .10), g, 'metal', shoot=True)


COLUMNAS = [(48.54, -13.59), (50.99, -11.64), (52.58, -8.94), (53.10, -5.85), (52.47, -2.78), (50.79, -.13), (48.27, 1.73)]


def _pergola(B, ctx):
    """Pérgola en media luna: siete pórticos de acero gris con la viga en voladizo hacia el centro, correas curvas y lamas."""
    cx, cz = 44.5, -6.0
    G1, G2, G3 = (.155, .160, .165, .48), (.235, .240, .245, .45), (.075, .078, .082, .6)
    y = [float(ctx.suelo(*p)) for p in COLUMNAS]
    techo = max(y) + 3.95
    dirs = []
    for (x, z), y0 in zip(COLUMNAS, y):
        d = b.geo.v_norm((x - cx, 0, z - cz))
        g = math.atan2(-d[2], d[0])
        dirs.append(d)
        fr = b.Frame((x, y0, z), d, (0, 1, 0), (-d[2], 0, d[0]))
        h = techo - y0
        # pilar: cuatro angulares en las esquinas y chapa plegada entre ellos, con llaga
        for u in (-1, 1):
            for w in (-1, 1):
                B.box_frame('flat', fr, *sorted((u * .30, u * .23)), -.1, h - .02, *sorted((w * .30, w * .23)), G1, 'vc', 'frlk')
        B.box_frame('flat', fr, -.265, .265, .05, h - .22, -.265, .265, G2, 'vc', 'frlk')
        B.box_frame('flat', fr, -.36, .36, -.05, .035, -.36, .36, G3, 'vc', 'frlkt')
        for u in (-.33, .33):
            for w in (-.33, .33):
                B.cylinder('flat', fr.p(u * .98, .035, w * .98), .014, .02, 6, G2, 'vc')
        for v in (1.05, 2.1, 3.15):
            B.box_frame('flat', fr, -.305, .305, v, v + .02, -.305, .305, G3, 'vc', 'frlk')
        # viga de canto variable: dos almas y alas
        per = [(-4.3, h + .10), (-4.3, h - .02), (-.30, h - .22), (.45, h - .22), (.75, h - .02), (.75, h + .10)]
        for w0, w1 in ((-.13, -.09), (.09, .13)):
            for w, k in ((w1, 1), (w0, -1)):
                B.quad_uv('flat', [fr.p(*p, w) for p in per[::k]], [(0, 0)] * 6, G1, 'vc')      # cada cara hacia fuera: estaban del revés y solo se veía la de enfrente, por dentro
            for p, q in zip(per, per[1:] + per[:1]):
                B.quad_uv('flat', [fr.p(*p, w1), fr.p(*p, w0), fr.p(*q, w0), fr.p(*q, w1)], [(0, 0)] * 4, G2, 'vc')
        B.collider_obox((x, y0, z), (.6, h, .6), g, 'metal', shoot=True)                    # la caja se da por su base: a media altura, las balas cruzaban el pilar por abajo
    # correas: siguen el arco, de pórtico a pórtico y con cola
    a = [math.atan2(d[2], d[0]) for d in dirs]
    for r in (4.7, 5.8, 6.9, 8.0, 9.1):
        arco = [a[0] - .17 + (a[-1] - a[0] + .34) * i / 30 for i in range(31)]
        p = [(cx + r * math.cos(t), techo + .10, cz + r * math.sin(t)) for t in arco]
        for s, v0, v1 in ((.035, 0, .12), (-.035, 0, .12)):
            q = [(cx + (r + s) * math.cos(t), cz + (r + s) * math.sin(t)) for t in arco]
            lin = lambda v: [(x, techo + .10 + v, z) for x, z in q]  # noqa: E731, B023
            i, j = (lin(v0), lin(v1)) if s < 0 else (lin(v0)[::-1], lin(v1)[::-1])
            b.cinta(B, 'flat', i, j, G2, 'vc', True)
        e, f = ([(cx + (r + s) * math.cos(t), cz + (r + s) * math.sin(t)) for t in arco] for s in (-.035, .035))
        b.cinta(B, 'flat', [(x, techo + .22, z) for x, z in f][::-1], [(x, techo + .22, z) for x, z in e][::-1], G2, 'vc')
        b.cinta(B, 'flat', [(x, techo + .10, z) for x, z in e][::-1], [(x, techo + .10, z) for x, z in f][::-1], G1, 'vc')
        del p
    n = 58
    for i in range(n):                                          # lamas radiales: sombra rayada
        t = a[0] - .15 + (a[-1] - a[0] + .30) * i / (n - 1)
        if min(abs(t - k) for k in a) < .02:
            continue
        g = -t
        B.obox('flat', (cx + 6.9 * math.cos(t), techo + .22, cz + 6.9 * math.sin(t)), (4.7, .07, .035), g, G1, 'vc', 'frlktb')


# ------------------------------------------------------------------------------------------------ plantas, charcos y restos
def _plantas(B, ctx):
    """Lavanda y santolina en hileras curvas dentro de los parterres; esparto y mata seca sueltos."""
    r = b.azar('ja_plaza', 'plantas')
    from .ja_plano import SUELTAS                               # aquí dentro: ja_plano.suelo usa este módulo
    libre = [p['poli'] for p in SUELTAS]                        # lo que ya ocupa otra pieza del trazado
    LAV = 'mp_lavanda' if 'mp_lavanda' in ctx.kit else 'mp_mata_seca'
    SAN = 'mp_santolina' if 'mp_santolina' in ctx.kit else 'mp_lentisco'
    puestos = []
    for clave, q in PARTERRES.items():
        xs, zs = [p[0] for p in q], [p[1] for p in q]
        for i in range(1900):
            x, z = r.uniform(min(xs), max(xs)), r.uniform(min(zs), max(zs))
            if not b.dentro_anillos([PLAZA], x, z) or not b.dentro_anillos([q], x, z) or float(_dist(q, x, z)) < .42 or float(_dist(PLAZA, x, z)) < .35:
                continue
            if any(b.dentro_anillos([c], x, z) or _dist(c, x, z) < .35 for c in libre) or any(float(_dist(curva(e, .6, False), x, z, False)) < .75 for e in BANCOS) or any(math.hypot(x - g[0], z - g[1]) < 1.5 for g in GAVIONES):
                continue
            banda = math.sin(x * .55 + z * .8 + len(clave))      # cada especie en su mancha
            d = .56 if banda > -.55 else .95
            if any(math.hypot(x - p[0], z - p[1]) < d for p in puestos):
                continue
            puestos.append((x, z))
            pid = LAV if banda > .05 else SAN if banda > -.55 else ('mp_esparto' if r.random() < .5 else 'mp_mata_seca')
            ctx.prop(pid, x, z, r.uniform(0, 6.28), y=altura(x, z), dy=-.02, escala=r.uniform(.8, 1.15))
    return len(puestos)


BANCOS = [[(7.3, -15.75), (9.6, -16.4), (12.0, -17.5), (14.2, -18.8)], [(-28.9, 7.95), (-27.1, 9.3), (-26.15, 11.2), (-26.0, 12.9)], [(-2.3, 13.5), (-.9, 12.65), (1.2, 12.55), (3.3, 13.35)]]
GAVIONES = [(-32.2, -16.2, -.25), (-30.1, -16.7, .55), (7.9, 18.6, -.95)]


def _mugre(B):
    """Lo que el agua ha ido dejando: limo alrededor de los charcos, tierra lavada de los parterres, pisadas por donde se cruza y los bordes de los remiendos."""
    r = b.azar('ja_plaza', 'mugre')
    f = lambda x, z, rx, rz, g, k: B.wear.append(dict(t='dirt', p=(x, z), r=(rx, rz), yaw=g, k=k, s=r.randrange(1 << 20), y=altura(x, z)))  # noqa: E731
    for x, z, rx, rz, g, _ in CUENCOS:
        f(x, z, rx * 1.45, rz * 1.5, g, .62)
    for q in PARTERRES.values():
        q = curva(q, 1.9)
        for (x, z), (x1, z1) in zip(q, q[1:] + q[:1]):
            if b.dentro_anillos([PLAZA], x, z):
                f(x, z, r.uniform(.7, 1.4), r.uniform(.28, .55), math.atan2(-(z1 - z), x1 - x), r.uniform(.5, .95))
    for a, c in (((-37, -6), (-15.5, -14)), ((-15.5, -14), (2.4, -11.5)), ((-33, 9), (-19.5, 4)), ((-19.5, 4), (-12, 12.3)), ((2.4, -11.5), (3.2, 9.5)), ((10.8, -5), (11.4, 17)), ((-25, -19), (-23, 12)), ((-12, 12.3), (3, 10.6))):
        L = math.dist(a, c)
        g = math.atan2(-(c[1] - a[1]), c[0] - a[0])
        for i in range(int(L / 1.25)):                          # por donde cruza la gente: barro repartido a lo largo del paso
            t, d = r.random(), r.gauss(0, .75)
            x, z = a[0] + (c[0] - a[0]) * t + d * math.sin(g), a[1] + (c[1] - a[1]) * t + d * math.cos(g)
            if b.dentro_anillos([PLAZA], x, z) and math.hypot(x - CR.C[0], z - CR.C[1]) > 12.6:
                f(x, z, r.uniform(.45, 1.5), r.uniform(.16, .5), g + r.gauss(0, .35), r.uniform(.3, .75))
    for x, z, g, L, A, _ in PARCHES:
        f(x, z, L * .75, A * .8, g, .42)


def _agua(B):
    r = b.azar('ja_plaza', 'agua')
    w = lambda x, z, rx, rz, g, k, y=None: B.wear.append(dict(t='wet', p=(x, z), r=(rx, rz), yaw=g, k=k, s=r.randrange(1 << 20), y=altura(x, z) if y is None else y))  # noqa: E731
    for x, z, rx, rz, g, _ in CUENCOS:
        w(x, z, rx * 1.05, rz * 1.05, g, .98)
        w(x, z, rx * 1.9, rz * 1.9, g + .2, .42)
    w(CR.C[0] + .2, CR.C[1], 2.3, 1.7, .5, .96)                 # fondo del cráter: el sumidero está atascado de hojas
    w(CR.C[0], CR.C[1], 4.2, 3.6, 0, .45)
    for _ in range(46):                                         # humedad que aún no se ha secado
        x, z = r.uniform(-42, 15), r.uniform(-21, 21)
        if b.dentro_anillos([PLAZA], x, z):
            w(x, z, r.uniform(.7, 2.6), r.uniform(.4, 1.3), r.uniform(0, 3.1), r.uniform(.25, .5))
    for j in range(CR.N):                                       # cráter: mugre en los pies de las laderas y donde se pisa al subir
        D_ = CR.NUDOS[j][0] + r.uniform(-5, 5)
        for rad, k, a, c in ((CR.NUDOS[j][1] + .1, .62, 1.3, .55), (CR.NUDOS[j][2] - .1, .55, 2.2, .6), (r.uniform(4.6, 6.8), .34, 1.1, .8)):
            if rad < 8 or CR.duro(j):
                x, z = CR.pt(D_, rad)
                B.wear.append(dict(t='dirt', p=(x, z), r=(a * r.uniform(.7, 1.3), c * r.uniform(.7, 1.3)), yaw=-math.radians(D_ + CR.RUMBO) + math.pi / 2, k=k * r.uniform(.6, 1.1), s=r.randrange(1 << 20), y=altura(x, z)))
    for x, z, rx, rz in ((-22.5, -14.9, 3.4, 2.6), (-19.4, 13.5, 2.0, 1.8), (6.9, -3.4, 1.4, .9), (15.0, 6.7, 1.0, 1.0)):       # barro y pisadas
        B.wear.append(dict(t='dirt', p=(x, z), r=(rx, rz), yaw=r.uniform(0, 3), k=.75, s=r.randrange(1 << 20), y=altura(x, z)))


def _restos(B, ctx):
    """Hojas que arrastró el temporal: a sotavento de lo que las para. La pinaza va en ja_temporal.py, plana."""
    r = b.azar('ja_plaza', 'restos')
    M = TE.manto(B, True)

    def p(pid, x, z, e=1.0, dy=.004):
        """Tendidas con la pendiente de lo ya montado; si caen en un escalón, se corren a lo llano más cercano."""
        g, d = r.uniform(0, 6.28), .60 * e
        L8 = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, -.7), (.7, -.7), (-.7, .7)]
        for k in range(90):
            a, b_ = x + .10 * math.sqrt(k) * math.cos(2.4 * k), z + .10 * math.sqrt(k) * math.sin(2.4 * k)
            h = [M.cota(a + i * d, b_ + j * d, altura(a, b_)) for i, j in L8]
            if None not in h and all(abs(h[i] + h[i + 1] - 2 * h[0]) < .03 for i in (1, 3, 5, 7)) and abs(h[5] - h[1] - h[3] + h[0]) < .25 * d:
                n = b.geo.v_norm(((h[2] - h[1]) / (2 * d), 1.0, (h[4] - h[3]) / (2 * d)))
                ctx.prop(pid, a, b_, g, y=h[0], dy=dy, escala=e, up=[round(v, 4) for v in n])
                return
    for x, z, e in ((-9.6, -1.0, 1.0), (-7.2, -3.3, .9), (-11.3, -4.2, .7), (-26.6, 8.0, .8), (3.9, -3.9, .9), (4.0, 6.4, .8), (-18.2, -13.0, .9), (-36.2, 5.4, .8), (10.4, -14.6, .8), (-1.3, 11.9, .8), (-10.4, .5, .6), (-8.9, -3.9, .5), (-6.3, -.6, .45), (-26.0, 8.7, .5), (-27.9, 6.7, .6), (3.6, 3.9, .55), (7.9, -3.3, .5), (-33.0, -14.3, .6), (.9, 11.0, .5), (-4.1, 12.6, .6), (13.2, 9.9, .6), (-16.1, -15.1, .7)):
        p('mp_hojas_caidas_01', x, z, e)


RAMAS = [(-20.9, -11.4, .7, 2.3), (-25.9, -12.3, 2.6, 1.7), (-19.0, 10.9, 4.0, 1.5), (-21.9, 11.2, 1.1, 1.0), (-7.0, -3.9, 5.2, 1.3), (-36.9, 4.6, .2, 1.2), (-12.6, -15.9, 3.3, 1.6), (11.2, 2.6, 1.9, 1.1), (-28.6, 5.3, 5.6, .9), (2.0, -9.4, 2.2, 1.2), (-14.8, 12.0, .5, 1.0)]


def _ramas(ctx):
    """Ramas tronchadas por el viento: las del kit, con su corteza y su hoja, a distinto tamaño."""
    for k, (x, z, g, L) in enumerate(RAMAS):
        ctx.prop('mp_rama_caida_b' if k % 3 == 1 else 'mp_rama_caida', x, z, g, y=altura(x, z), dy=.006, escala=L / 2.1, nocol=True)


def _balon(B):
    """Un balón olvidado en el fondo del cráter."""
    x, z, R = CR.C[0] + 1.9, CR.C[1] + 1.35, .105
    y = altura(x, z) + R - .004
    n, m = 12, 7
    P = [(x + R * math.sin(math.pi * i / m) * math.cos(2 * math.pi * j / n), y + R * math.cos(math.pi * i / m), z + R * math.sin(math.pi * i / m) * math.sin(2 * math.pi * j / n)) for i in range(m + 1) for j in range(n)]
    for k, col in ((0, (.62, .60, .55, .42)), (1, (.55, .10, .07, .42))):
        T = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m) for j in range(n) if (j // 3) % 2 == k]
        b.malla(B, 'flat', P, T, [(0, 0)] * len(P), col, 'vc', True)


def construir(B, ctx):
    from . import ja_torre
    _mugre(B)
    _agua(B)
    ja_torre.desgaste(B, altura)
    TE.desgaste(B, _borde)
    B.wear.append(dict(t='wet', p=(-24.9, 9.5), r=(.8, .55), yaw=2.5, k=.95, s=71, y=altura(-24.9, 9.5)))      # al pie de la fuente
    if ctx.solo_desgaste:
        return
    cuenta = {}

    def mide(nombre, f, *a):
        t = B.tri_count
        v = f(*a)
        cuenta[nombre] = cuenta.get(nombre, 0) + B.tri_count - t
        return v
    alcorque = mide('suelo', _suelo, B, ctx)
    mide('cráter', CR.construir, B, suelo, ondas)
    mide('torre', ja_torre.construir, B, ctx, altura)
    mide('costuras', _costuras, B)
    for q in [*PARTERRES.values(), alcorque]:
        mide('corten', _corten, B, q)
    for e in BANCOS:
        mide('bancos', _banco, B, e)
    for x, z, g in GAVIONES:
        y = altura(x, z)
        if ctx.prop('mp_gavion_01', x, z, g, y=y - .02):
            B.obox(CR.MAT, (x, y + .48, z), (1.10, .07, .62), g, (.97, .97, .96, .35), 'vc')
    mide('fuente', _fuente, B, -24.3, 9.9, 2.5)
    mide('panel', _panel, B, -38.0, -14.0, 1.1)
    mide('pérgola', _pergola, B, ctx)
    _ramas(ctx)
    mide('balón', _balon, B)
    if ctx.prop('mp_red_trepa', RED[0], RED[1], RED[2], y=altura(RED[0], RED[1]), noshoot=True):      # por la malla pasan las balas; por los tres postes, no
        for u in (-3.27, 0, 3.27):
            x, z = RED[0] + u * math.cos(RED[2]), RED[1] - u * math.sin(RED[2])
            B.collider_obox((x, altura(x, z), z), (.115, 2.75, .115), RED[2], 'metal', solid=False, shoot=True)
    ctx.prop('mp_columpio_arco', COLUMPIO[0], COLUMPIO[1], COLUMPIO[2], y=altura(COLUMPIO[0], COLUMPIO[1]))
    matas = _plantas(B, ctx)
    _restos(B, ctx)
    mide('temporal', TE.construir, B, ctx, alcorque)
    print(f'[ja_plaza] triángulos: {cuenta}; {matas} matas; borde del cráter a {float(CR.relieve(*CR.pt(0, 7.9))):.2f} m, suelo {altura(*CR.C):.2f}')
