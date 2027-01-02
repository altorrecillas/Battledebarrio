#!/usr/bin/env python3
"""definitivo.py: escribe derived/mp_jaen_trazado.json y .npz, lo que leen lvl_costa/ja_plano.py y los demás módulos ja_*. Con las mismas fuentes sale siempre lo mismo.
  python3 tools/world/miami_platja/barrio/definitivo.py

json  limite, salidas (A, B, F), bases, bocas, carriles, sitios [x, z(, cota), peso], piezas [dict(tipo, poli, alto, clase, x, z, rumbo, largo, fondo, nombre, base…)]
      (base: true, lo que sale del Catastro), coberturas [x, y, z, nx, nz, alto]
npz   la zona jugable a 0,5 m, en metros sobre el suelo: tapa (remate de lo que estorba), techo0 y techo1 (bajo y cima; 999 si no hay), y por dónde se anda: anda, anda_arriba, dentro"""
import collections
import json
import math
import os

import numpy as np

from base import AQUI, DERIVADOS, terreno
from plano import P
from trazo import hace


def retoca(p, R):
    """Las coberturas que en el mapa montado no servían (no cabía nadie, no tapaban nada): sueltas.json, «coberturas». Se señalan por su sitio calculado:
    quita [x, z], mueve [x, z, x nueva, z nueva, nx, nz], pon [x, z, nx, nz, alto]."""
    def cual(x, z):
        i = min(range(len(p.cob)), key=lambda k: math.hypot(p.cob[k][0] - x, p.cob[k][2] - z))
        if math.hypot(p.cob[i][0] - x, p.cob[i][2] - z) > .05:
            raise SystemExit(f'definitivo.py: ya no hay cobertura en ({x}, {z}); repasa «coberturas» en sueltas.json')
        return i
    for x, z, X, Z, nx, nz in R['mueve']:
        i = cual(x, z)
        p.cob[i] = (X, p.cob[i][1], Z, nx, nz, p.cob[i][5])
    for x, z in R['quita']:
        del p.cob[cual(x, z)]
    p.cob += [(x, round(float(terreno(x, z)), 2), z, nx, nz, h) for x, z, nx, nz, h in R['pon']]


def datos(p):
    p.rejilla()
    p.coberturas()
    with open(os.path.join(AQUI, 'sueltas.json')) as f:
        retoca(p, json.load(f)['coberturas'])
    E = [dict({k: v for k, v in e.items() if k not in ('huecos', 'base')}, huecos=e.get('huecos', []), base=bool(e.get('base'))) for e in p.E]
    c = collections.Counter(tuple(h) for h in p.sitios)
    sitios = [dict(p=[h[0], h[1]], w=2 * n, **({'y': h[2]} if len(h) > 2 else {})) for h, n in c.items()]
    return dict(id=p.id, fuentes='Dirección General del Catastro; ICGC (CC BY 4.0)', limite=p.limite, salidas=p.S, bases=p.bases, bocas=p.bocas, carriles=p.carriles, sitios=sitios, piezas=E, coberturas=p.cob)


def capas(p, margen=8):
    L, R = np.array(p.limite), p.R
    i0, j0 = (int(v) for v in np.floor((L.min(0) - margen - (p.X0, p.Z0)) / P))
    i1, j1 = (int(v) for v in np.ceil((L.max(0) + margen - (p.X0, p.Z0)) / P))
    v = (slice(j0, j1), slice(i0, i1))
    F, hay = R['F0'][v], R['LO'][v] < 1e8
    return dict(
        paso=P, x0=p.X0 + i0 * P, z0=p.Z0 + j0 * P, tapa=(R['T0'][v] - F).astype(np.float16), techo0=np.where(hay, R['LO'][v] - F, 999).astype(np.float16), techo1=np.where(hay, R['HI'][v] - F, 999).astype(np.float16),
        anda=R['W0'][v], anda_arriba=R['W1'][v], dentro=R['dentro'][v])


def guarda(ruta, escribe):
    t = ruta + '.tmp~'
    with open(t, 'wb') as f:
        escribe(f)
    os.replace(t, ruta)


if __name__ == '__main__':
    p = hace()
    J = datos(p)
    r = os.path.join(DERIVADOS, 'mp_jaen_trazado')
    guarda(r + '.json', lambda f: f.write(json.dumps(J, ensure_ascii=False, separators=(',', ':')).encode()))
    guarda(r + '.npz', lambda f: np.savez_compressed(f, **capas(p)))
    print('mp_jaen_trazado:', len(J['piezas']), 'piezas,', len(J['coberturas']), 'coberturas,', round(float(p.R['L0'].sum() * P * P)), 'm² de suelo')
