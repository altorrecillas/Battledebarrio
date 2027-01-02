"""base.py: relieve y Catastro del barrio en ejes de juego. Sale entero de derived/.
Ejes: +x hacia Rafael Alberti (sureste), -z nordeste, +z suroeste, y = cota sobre el mar; metros."""
import json
import os

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
DERIVADOS = os.path.join(AQUI, '..', 'derived')
CRATER, RADIO = (-8.3, -2.1), 12.5

with np.load(os.path.join(DERIVADOS, 'mp_jaen_relieve.npz')) as _r:
    _S, _X0, _Z0 = _r['suelo'] * .002, float(_r['x0']), float(_r['z0'])
with open(os.path.join(DERIVADOS, 'mp_jaen_catastro.json')) as _f:
    _c = json.load(_f)
PARTES, PARCELAS = _c['partes'], _c['parcelas']


def _sin_crater(S, r=13.4):
    """El relieve medido ya trae el cráter, y el trazado le suma el suyo: aquí se rellena con la superficie más lisa que casa con el borde."""
    S = np.array(S, float)
    X, Z = np.meshgrid(_X0 + np.arange(S.shape[1]) * .5, _Z0 + np.arange(S.shape[0]) * .5)
    d = np.hypot(X - CRATER[0], Z - CRATER[1])
    m = d < r
    j, i = np.nonzero(m)
    S[m] = np.median(S[(d < r + 1.5) & ~m])
    for _ in range(1500):
        S[j, i] = (S[j - 1, i] + S[j + 1, i] + S[j, i - 1] + S[j, i + 1]) / 4
    return S


_S = _sin_crater(_S)


def terreno(x, z):
    """Cota del relieve, sin el cráter. Escalares o arrays."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    c, r = np.clip((x - _X0) * 2, 0, _S.shape[1] - 2), np.clip((z - _Z0) * 2, 0, _S.shape[0] - 2)
    i, j = c.astype(int), r.astype(int)
    u, v = c - i, r - j
    return (_S[j, i] * (1 - u) + _S[j, i + 1] * u) * (1 - v) + (_S[j + 1, i] * (1 - u) + _S[j + 1, i + 1] * u) * v
