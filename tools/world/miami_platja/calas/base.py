"""base.py: relieve, cubiertas y Catastro de las calas en la rejilla de trabajo (0,5 m), en ejes de juego. Sale entero de derived/.
Ejes: +x hacia el mar, -z hacia la cala dels Vienesos (nordeste), +z hacia la cala de les Sirenes (suroeste), y = cota sobre el mar."""
import json
import os

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
DERIVADOS = os.path.join(AQUI, '..', 'derived')
P, X0, Z0, X1, Z1 = .5, -110., -200., 125., 190.
NX, NZ = int((X1 - X0) / P), int((Z1 - Z0) / P)
XX, ZZ = np.meshgrid(X0 + (np.arange(NX) + .5) * P, Z0 + (np.arange(NZ) + .5) * P)      # centro de cada casilla


def poli(P_, X=XX, Z=ZZ):
    """Casillas cuyo centro cae dentro del polígono [(x, z)…]."""
    s = np.zeros(X.shape, bool)
    for i in range(len(P_)):
        (a, b), (c, d) = P_[i], P_[i - 1]
        if b == d:
            continue
        k = (b > Z) != (d > Z)
        s ^= k & (X < (c - a) * (Z - b) / (d - b) + a)
    return s


def genera():
    """dict(suelo, encima, edif) en la rejilla de trabajo: relieve, lo que hay encima (copas, cubiertas) y alto de los edificios del Catastro."""
    r = np.load(os.path.join(DERIVADOS, 'mp_calas_relieve.npz'))
    S, E = r['suelo'] * .002, r['encima'] * .02
    x0, z0 = float(r['x0']), float(r['z0'])
    i, j = (XX - x0) / .5, (ZZ - z0) / .5
    i0, j0 = np.floor(i).astype(int), np.floor(j).astype(int)
    f, g = i - i0, j - j0

    def bil(M):
        return (M[j0, i0] * (1 - f) + M[j0, i0 + 1] * f) * (1 - g) + (M[j0 + 1, i0] * (1 - f) + M[j0 + 1, i0 + 1] * f) * g
    C = json.load(open(os.path.join(DERIVADOS, 'mp_calas_catastro.json')))
    ed = np.zeros(XX.shape, np.float32)
    for p in C['partes']:
        if p['plantas'] < 1:
            continue
        m = np.zeros(XX.shape, bool)
        for a in p['anillos']:
            m ^= poli(a)
        ed[m] = np.maximum(ed[m], p['alto'][1] if p['alto'] else 3 * p['plantas'])
    return dict(suelo=bil(S).astype(np.float32), encima=bil(E).astype(np.float32), edif=ed)
