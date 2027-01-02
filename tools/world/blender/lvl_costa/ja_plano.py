"""El trazado de mp_jaen dentro del proyecto: límite, piezas, salidas, coberturas y cotas. Solo lee derived/mp_jaen_trazado.*; no dibuja nada y no importa bpy.
Lo derivado se rehace con tools/world/miami_platja/barrio/definitivo.py. El trazado está probado con los bots del juego: no se cambia desde aquí.

  LIMITE              [(x, z)…] zona jugable
  PIEZAS              [dict(tipo, poli, alto, clase, x, z, rumbo, largo, fondo, nombre, base…)]; base: lo que sale del Catastro. de_tipo('puerta', …) las filtra
                      tipos: edificio, parcela, patio_catastro (base) · sala, patio, macizo, muro, reja, puerta, hueco, ventana, pieza, copa, crater, azotea, peto, escalera
  SUELTAS             las de tipo 'pieza' que se pueden mover: vehículos, contenedores, puestos, setos… (sin troncos ni columnas). rumbo 0 = el largo a lo largo de x, 90 = de z
                      si llevan `nombre`, así se dibujan en vez de lo normal de su clase, con la misma huella y el mismo alto: «valla de obra con lona», «ramas y sacas de poda»…
                      en los `muro` de obra cuenta el orden de los puntos: los dados de hormigón caen a la derecha de quien va del primero al último
  PUNTOS              [(x, y, z, nx, nz, alto)] sitios donde cubrirse, con la normal hacia quien se cubre y la cota ya puesta sobre el suelo terminado
  SALIDAS             dict(A, B, FFA) de (x, z); BASES, los polígonos de cada bando; BOCAS, por dónde se sale a pie de cada bolsa
  SITIOS              [(x, y, z, peso)] por donde tiene que pasar la partida (`hotspots` del mapa): el centro de las salas, la torre…
  CRATER, TORRE       (x, z, radio) y (x0, z0, x1, z1, cota de la plataforma); por debajo de la torre no se pasa
  CARRILES            [(nombre, [(x, z)…])]
  suelo(x, z)         cota terminada: la de ja_plaza dentro de la plaza y la de ja_calles fuera
  rejilla(capa)       las rejillas de 0,5 m en bruto: tapa, techo0, techo1 (metros sobre el suelo), anda, anda_arriba, dentro. casilla(x, z) da (fila, columna)
  se_pisa(x, z)       ¿anda un soldado por ahí a ras de suelo?
Ejes: +x sureste, −z nordeste, +z suroeste; y = metros sobre el mar.
"""
import json
import math
import os

import numpy as np

_DER = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'miami_platja', 'derived'))
with open(os.path.join(_DER, 'mp_jaen_trazado.json')) as _f:
    _J = json.load(_f)
with np.load(os.path.join(_DER, 'mp_jaen_trazado.npz')) as _z:
    _R = {k: _z[k] for k in _z.files}
PASO, X0, Z0 = float(_R['paso']), float(_R['x0']), float(_R['z0'])
NZ, NX = _R['anda'].shape
AMBITO = (X0, Z0, X0 + NX * PASO, Z0 + NZ * PASO)

LIMITE = [tuple(p) for p in _J['limite']]
PIEZAS = [dict(p, poli=[tuple(q) for q in p['poli']]) for p in _J['piezas']]
SUELTAS = [p for p in PIEZAS if p['tipo'] == 'pieza' and p['clase'] not in ('tronco', 'columna')]
SALIDAS = {n: [tuple(q) for q in _J['salidas'][k]] for n, k in (('A', 'A'), ('B', 'B'), ('FFA', 'F'))}
BASES = {k: [tuple(q) for q in v] for k, v in _J['bases'].items()}
BOCAS = {k: [tuple(q) for q in v] for k, v in _J['bocas'].items()}
CARRILES = [(n, [tuple(q) for q in L]) for n, L in _J['carriles']]
CRATER = (-8.3, -2.1, 12.5)


def de_tipo(*tipos, nombre=None, base=None):
    """Piezas de esos tipos; con `nombre`, las que lo llevan en el suyo; con `base`, solo las del Catastro o solo las del trazado."""
    return [p for p in PIEZAS if p['tipo'] in tipos and (nombre is None or nombre in p.get('nombre', '')) and (base is None or p['base'] == base)]


_t = de_tipo('azotea', nombre='torre')[0]
TORRE = (*np.min(_t['poli'], 0).tolist(), *np.max(_t['poli'], 0).tolist(), _t['cota'])


def dentro(anillo, x, z):
    """¿Cae dentro del polígono? x, z: arrays o escalares."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    s = np.zeros(x.shape, bool)
    for i, (a, b) in enumerate(anillo):
        c, d = anillo[i - 1]
        if b != d:
            s ^= ((b > z) != (d > z)) & (x < (c - a) * (z - b) / (d - b) + a)
    return s


def rejilla(capa):
    return _R[capa]


def casilla(x, z):
    """(fila, columna) de la rejilla, sin salirse."""
    return (np.clip(np.floor((np.asarray(z, float) - Z0) / PASO).astype(int), 0, NZ - 1), np.clip(np.floor((np.asarray(x, float) - X0) / PASO).astype(int), 0, NX - 1))


def se_pisa(x, z):
    return _R['anda'][casilla(x, z)]


def suelo(x, z):
    """Cota del suelo terminado. Escalares o arrays."""
    from . import ja_calles, ja_plaza                          # aquí dentro: esos dos módulos pueden leer el trazado al cargarse
    esc = np.ndim(x) == 0 and np.ndim(z) == 0
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    f, x, z = x.shape, x.ravel(), z.ravel()
    y = np.array(np.atleast_1d(ja_calles.altura(x, z)), float)
    m = dentro(ja_plaza.PLAZA, x, z)
    if m.any():
        y[m] = ja_plaza.altura(x[m], z[m])
    return float(y[0]) if esc else y.reshape(f)


def _torre(x, z):
    """¿Está sobre la planta de la torre?"""
    return TORRE[0] <= x <= TORRE[2] and TORRE[1] <= z <= TORRE[3]


def _puntos():
    P = np.array(_J['coberturas'], float)
    Y = suelo(P[:, 0], P[:, 2])
    arriba = [_torre(p[0], p[2]) and p[1] > TORRE[4] - 1 for p in P]
    return [(float(p[0]), TORRE[4] if a else round(float(y), 3), *p[2:].tolist()) for p, y, a in zip(P, Y, arriba)]


def _sitios():
    return [(s['p'][0], TORRE[4] if 'y' in s else round(suelo(*s['p']), 3), s['p'][1], s['w']) for s in _J['sitios']]


def __getattr__(n):
    """PUNTOS y SITIOS piden la cota del suelo terminado: se calculan la primera vez que alguien los usa."""
    if n in ('PUNTOS', 'SITIOS'):
        globals()[n] = v = _puntos() if n == 'PUNTOS' else _sitios()
        return v
    raise AttributeError(n)


def yaw(x, z, hacia=CRATER):
    """Hacia dónde mira quien sale en (x, z), como lo lee el juego."""
    return math.atan2(x - hacia[0], z - hacia[1])
