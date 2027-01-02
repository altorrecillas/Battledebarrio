"""El trazado de mp_calas dentro del proyecto: límite, cotas y piezas. Solo lee derived/mp_calas_trazado.*; no dibuja nada y no importa bpy.
Lo derivado se rehace con tools/world/miami_platja/calas/definitivo.py. El trazado está probado con 450 partidas de bots: no se cambia desde aquí.

  LIMITE              [(x, z)…] zona jugable; LIMITE0, la de las 450 partidas, sin la playa abierta al mar
  MAR, ACOTADO        los dos tramos del límite que van por el agua (0,9 m de hondo: ahí, las boyas) y el de en medio, por la arena (cuerda y postes), de un borde del agua al otro
  suelo(x, z)         cota terminada, escalar o arrays: lo mismo que ctx.suelo en este mapa. Rampas y llanos van exactos hasta su borde
  PIEZAS              [dict(tipo, poligono, cota, altura, cota0, cota1, techo, nombre…)] todo menos lo suelto; de_tipo('escalera', …) las filtra
  EXACTAS             rampas dict(tipo, linea=[(x, z, cota)…], ancho, nombre) y llanos dict(tipo, poligono, cota), en el orden en que mandan
  COBERTURAS          [(clase, x, z, rumbo°)] lo suelto; rumbo 0 = el largo a lo largo de z, 90 = a lo largo de x. MEDIDAS[clase] = (largo, ancho, alto)
  PUNTOS              [(x, z, nx, nz, alto)] sitios donde cubrirse, con la normal hacia quien se cubre
  SALIDAS             dict(A, B, FFA) de (x, z); PINOS [(x, z, alto)]; MIRADOR (x, z), CENTRO (x, z)
  orilla(z)           x de la línea de agua (donde el suelo pasa por +0,4; el mar está en y = 0, unos 2,5 m más allá)
  fondo(x, z)         cota del lecho bajo el agua, en toda la región y suave hasta mar abierto
  rejilla(capa)       las rejillas de 0,5 m en bruto: suelo, tapa, techo0, techo1, anda, unido, no, vel. casilla(x, z) da (fila, columna)
Ejes: +x mar, −x tierra, −z nordeste (Vienesos), +z suroeste; y = metros sobre el mar.
"""
import json
import os
from functools import lru_cache

import numpy as np

_DER = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'tools', 'world', 'miami_platja', 'derived'))
with open(os.path.join(_DER, 'mp_calas_trazado.json')) as _f:
    _J = json.load(_f)
with np.load(os.path.join(_DER, 'mp_calas_trazado.npz')) as _z:
    _R = {k: _z[k] for k in _z.files}
PASO, X0, Z0 = float(_R['paso']), float(_R['x0']), float(_R['z0'])
NZ, NX = _R['suelo'].shape
AMBITO = (X0, Z0, X0 + NX * PASO, Z0 + NZ * PASO)          # hasta aquí llega el trazado; fuera, el relieve

LIMITE, LIMITE0 = ([tuple(p) for p in _J[k]] for k in ('limite', 'limite0'))
MAR, ACOTADO = [[tuple(p) for p in l] for l in _J['mar']], [tuple(p) for p in _J['acotado']]
PIEZAS = [dict(p, poligono=[tuple(q) for q in p['poligono']]) for p in _J['piezas']]
EXACTAS = [dict(e, **({'linea': [tuple(q) for q in e['linea']]} if 'linea' in e else {'poligono': [tuple(q) for q in e['poligono']]})) for e in _J['exactas']]
MEDIDAS = {k: tuple(v) for k, v in _J['medidas'].items()}
COBERTURAS = [tuple(c) for c in _J['coberturas']]
PUNTOS = [tuple(c) for c in _J['puntos']]
SALIDAS = {k: [tuple(q) for q in v] for k, v in _J['salidas'].items()}
PINOS = [tuple(p) for p in _J['pinos']]
MIRADOR, CENTRO = tuple(_J['mirador']), tuple(_J['centro'])


def de_tipo(*tipos, nombre=None):
    """Piezas de esos tipos; con `nombre`, las que lo llevan en el suyo."""
    return [p for p in PIEZAS if p['tipo'] in tipos and (nombre is None or nombre in p.get('nombre', ''))]


def rejilla(capa):
    return _R[capa]


def casilla(x, z):
    """(fila, columna) de la rejilla, sin salirse."""
    return (np.clip(np.floor((np.asarray(z, float) - Z0) / PASO).astype(int), 0, NZ - 1), np.clip(np.floor((np.asarray(x, float) - X0) / PASO).astype(int), 0, NX - 1))


def dentro(anillo, x, z):
    """¿Cae dentro del polígono? x, z: arrays o escalares."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    s = np.zeros(x.shape, bool)
    for i, (a, b) in enumerate(anillo):
        c, d = anillo[i - 1]
        if b != d:
            s ^= ((b > z) != (d > z)) & (x < (c - a) * (z - b) / (d - b) + a)
    return s


def a_linea(x, z, L):
    """Distancia a la polilínea L [(x, z, …)…], tramo más cercano y recorrido (0…1) dentro de él."""
    d, n, t = np.full(np.shape(x), 1e9), np.zeros(np.shape(x), int), np.zeros(np.shape(x))
    for k, (a, b) in enumerate(zip(L, L[1:])):
        dx, dz = b[0] - a[0], b[1] - a[1]
        q = np.clip(((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz), 0, 1)
        e = np.hypot(x - a[0] - q * dx, z - a[1] - q * dz)
        m = e < d - 1e-6
        d, n, t = np.where(m, e, d), np.where(m, k, n), np.where(m, q, t)
    return d, n, t


# ------------------------------------------------------------------------------------------------ mar
_OZ = Z0 + (np.arange(NZ) + .5) * PASO


PUNTA = (98.0, 142.0)                                     # z de la punta de arena de en medio


def _punta():
    """La orilla, sin la muesca que parte en dos la punta de arena: es ruido de la medida desde el aire (en la foto de 2025 es una sola, redonda). Cae fuera del límite."""
    o = _R['orilla'].astype(float)
    k = int(8 / PASO)
    lleno = np.pad(o, k, mode='edge')
    lleno = np.max(np.stack([lleno[q:q + NZ] for q in range(2 * k + 1)]), 0)
    g = np.exp(-.5 * (np.arange(-3 * k, 3 * k + 1) * PASO / 4) ** 2)
    liso = np.convolve(np.pad(lleno, 3 * k, mode='edge'), g / g.sum(), 'valid')
    w = np.clip(np.minimum(_OZ - PUNTA[0], PUNTA[1] - _OZ) / 8, 0, 1)
    return o + (np.maximum(liso, o) - o) * w * w * (3 - 2 * w)


_ORILLA = _punta()


def orilla(z):
    v = np.interp(np.asarray(z, float), _OZ, _ORILLA)
    return float(v) if v.ndim == 0 else v


@lru_cache(None)
def _lecho():
    """El lecho a 1 m con la tierra rellena por el borde, para interpolar sin saltos."""
    L = _R['lecho'].astype(float)
    for _ in range(8):
        P = np.pad(L, 1, constant_values=np.nan)
        V = np.stack([P[1 + a:P.shape[0] - 1 + a, 1 + c:P.shape[1] - 1 + c] for a in (-1, 0, 1) for c in (-1, 0, 1) if a or c])
        ok = np.isfinite(V)
        m = np.isnan(L) & ok.any(0)
        L[m] = (np.where(ok, V, 0).sum(0) / np.maximum(ok.sum(0), 1))[m]
    return np.where(np.isnan(L), .5, L)


def _mar(x, z):
    """Lecho de la región, prolongado mar adentro con la misma pendiente."""
    L, (a, b) = _lecho(), _R['lecho0']
    i, j = np.clip(x - a, 0, L.shape[1] - 1.001), np.clip(z - b, 0, L.shape[0] - 1.001)
    i0, j0 = i.astype(int), j.astype(int)
    f, g = i - i0, j - j0
    y = (L[j0, i0] * (1 - f) + L[j0, i0 + 1] * f) * (1 - g) + (L[j0 + 1, i0] * (1 - f) + L[j0 + 1, i0 + 1] * f) * g
    return np.maximum(y - .021 * np.maximum(x - a - (L.shape[1] - 1), 0), -14.0)


@lru_cache(None)
def _base():
    """La cota del trazado con el mar de verdad donde el trazado de pruebas ponía una fosa plana (a más de 9 m de la orilla), y qué casillas son exactas."""
    S = _R['suelo'].astype(float)
    Z, X = np.meshgrid(_OZ, X0 + (np.arange(NX) + .5) * PASO, indexing='ij')
    m = np.abs(S + 2.2) < 1e-5
    S[m] = np.minimum(_mar(X[m], Z[m]), -1.0)
    d = (_ORILLA + 2.5)[:, None] - X                       # la punta de arena: metros tierra adentro desde el agua
    w = np.clip((X - 74.5) / 3.5, 0, 1) * np.clip(np.minimum(Z - PUNTA[0], PUNTA[1] - Z) / 3, 0, 1) * (S < .9) * ~dentro(LIMITE0, X, Z)
    y = np.where(d > 0, .26 * (1 - np.exp(-np.maximum(d, 0) / 3)), np.maximum(.16 * d, -1.0))
    S += (np.maximum(y, np.where(d > 0, np.minimum(S, .4), -9)) - S) * w
    return S, _R['duenyo'] >= 0


# ------------------------------------------------------------------------------------------------ suelo
def _exacta(e, x, z):
    """Máscara y cota de una rampa o un llano."""
    if 'linea' in e:
        d, n, t = a_linea(x, z, e['linea'])
        c = np.array([q[2] for q in e['linea']])
        return d <= e['ancho'] / 2 + 1e-9, c[n] + (c[n + 1] - c[n]) * t
    return dentro(e['poligono'], x, z), np.full(np.shape(x), e['cota'])


def _caja(e):
    P, r = np.array([q[:2] for q in e.get('linea', e.get('poligono'))]), e.get('ancho', 0) / 2
    return (*(P.min(0) - r), *(P.max(0) + r))


_CAJAS = [_caja(e) for e in EXACTAS]


def suelo(x, z):
    esc = np.ndim(x) == 0 and np.ndim(z) == 0
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    forma, x, z = x.shape, x.ravel(), z.ravel()
    S, ex = _base()
    i, j = np.clip((x - X0) / PASO - .5, 0, NX - 1.001), np.clip((z - Z0) / PASO - .5, 0, NZ - 1.001)
    i0, j0 = i.astype(int), j.astype(int)
    f, g = i - i0, j - j0
    W = np.stack([(1 - f) * (1 - g), f * (1 - g), (1 - f) * g, f * g])
    J, I = np.stack([j0, j0, j0 + 1, j0 + 1]), np.stack([i0, i0 + 1, i0, i0 + 1])
    # fuera de rampas y llanos no cuentan sus casillas, o su borde se descolgaría medio metro
    w = W * ~ex[J, I]
    q = w.sum(0)
    w = np.where(q > 1e-6, w / np.maximum(q, 1e-6), W)
    y = (w * S[J, I]).sum(0)
    D = _R['duenyo']
    duen = np.where(W > 1e-9, D[J, I], -1)
    for k, e in enumerate(EXACTAS):
        a, b, c, d = _CAJAS[k]
        m = np.nonzero((x >= a) & (x <= c) & (z >= b) & (z <= d))[0]
        if not len(m):
            continue
        m = m[(duen[:, m] == k).any(0)]
        if len(m):
            v, h = _exacta(e, x[m], z[m])
            y[m[v]] = h[v]
    return float(y[0]) if esc else y.reshape(forma)


def altura(x, z, relieve):
    """Lo que devuelve datos.altura en este mapa: el trazado dentro de su ámbito y el relieve fuera, fundidos en los 6 m de la orilla del ámbito; y el lecho en todo el mar."""
    esc = np.ndim(x) == 0 and np.ndim(z) == 0
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    forma, x, z = x.shape, x.ravel(), z.ravel()
    a, b, c, d = AMBITO
    w = np.clip(np.minimum.reduce([x - a, c - x, z - b, d - z]) / 6, 0, 1)
    w = w * w * (3 - 2 * w)
    y = np.zeros(len(x))
    m = w > 0
    if m.any():
        y[m] = suelo(x[m], z[m])
    m = w < 1
    if m.any():
        r = np.atleast_1d(np.asarray(relieve(x[m], z[m]), float))
        r = np.where(r < .4, np.minimum(_mar(x[m], z[m]), r), r)
        y[m] = y[m] * w[m] + r * (1 - w[m])
    return float(y[0]) if esc else y.reshape(forma)


def fondo(x, z):
    """Lecho bajo el agua: dentro del ámbito, el suelo; fuera, la misma rampa hasta 14 m de hondo."""
    esc = np.ndim(x) == 0 and np.ndim(z) == 0
    y = np.atleast_1d(altura(x, z, lambda a, b: np.zeros(np.shape(a))))
    return float(y[0]) if esc else y
