#!/usr/bin/env python3
"""Qué hay de vegetación en el suelo de alrededor: derived/verdor.json, una letra por casilla de 1,5 m en ±249 m.

    nice -n 10 python3 -P tools/world/albanchez/scripts/verdor.py [--lamina <jpg>]

  '.' tierra o construido   ',' hierba seca o mata rala   'o' matorral   'O' vegetación cerrada (zarzas, higueras, cañas, copas)
Sale del color de la ortofoto (índice de verde y oscuridad, con las sombras azuladas de las casas fuera); lvl_albanchez/entorno_arboles.py la
usa para sembrar donde de verdad hay matas. La imagen no se usa en el juego.
Obra derivada de PNOA 2022 CC-BY 4.0 scne.es.
"""
import glob
import json
import os
import re
import site
import sys

sys.path.append(site.getusersitepackages())
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI]
from malla_sierra import DERIVADOS, E0, N0  # noqa: E402

CARPETA = os.path.join(AQUI, '..', 'raw', 'pnoa', 'pnoa_025m_500m')
PASO, MEDIO = 1.5, 249.0


def main():
    fs = sorted(glob.glob(os.path.join(CARPETA, '*.png')))
    rc = [tuple(map(int, m.groups())) if (m := re.search(r'r(\d+)_c(\d+)', f)) else (0, 0) for f in fs]
    w, h = Image.open(fs[0]).size
    im = Image.new('RGB', ((max(c for _, c in rc) + 1) * w, (max(r for r, _ in rc) + 1) * h))
    for f, (r, c) in zip(fs, rc):
        im.paste(Image.open(f).convert('RGB'), (c * w, r * h))
    p = sorted(glob.glob(os.path.join(CARPETA, '*.pgw')))[0]
    g = [float(v) for v in open(p).read().split()]
    k, x0, z0 = g[0], g[4] - g[0] / 2 - E0, N0 - (g[5] + g[0] / 2)
    n = int(2 * MEDIO / PASO)
    a = [(-MEDIO - x0) / k, (-MEDIO - z0) / k]
    im = im.transform((n * 6, n * 6), Image.EXTENT, (a[0], a[1], a[0] + 2 * MEDIO / k, a[1] + 2 * MEDIO / k), Image.BILINEAR)
    A = np.asarray(im).astype(float)
    R, G, B = A[..., 0], A[..., 1], A[..., 2]
    s = A.sum(2) + 1
    verde = (2 * G - R - B) / s                                              # exceso de verde
    luz = s / 3
    veg = (verde > .022) & (G >= R * .985) & (luz < 150) | (verde > .055)
    osc = veg & (luz < 105)
    q = lambda m: m.reshape(n, 6, n, 6).mean((1, 3))  # noqa: E731
    v, o = q(veg.astype(float)), q(osc.astype(float))
    M = np.full((n, n), '.')
    M[v > .16] = ','
    M[(v > .36) | (o > .25)] = 'o'
    M[(v > .62) & (o > .35)] = 'O'
    out = dict(paso=PASO, medio=MEDIO, n=n, filas=[''.join(f) for f in M],
               nota='fila 0 al norte, columna 0 al oeste; derivado de PNOA 2022 CC-BY 4.0 scne.es')
    r = os.path.join(DERIVADOS, 'verdor.json')
    with open(r + '.tmp~', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(r + '.tmp~', r)
    print({c: round(float((M == c).mean()), 3) for c in '.,oO'})
    if '--lamina' in sys.argv:
        c = {'.': (0, 0, 0), ',': (190, 170, 60), 'o': (90, 200, 60), 'O': (0, 120, 255)}
        L = np.array([[c[v] for v in f] for f in M], np.uint8)
        L = np.asarray(Image.fromarray(L).resize((n * 6, n * 6), 0)).astype(float)
        m = L.sum(2) > 0
        D = A.copy()
        D[m] = D[m] * .55 + L[m] * .45
        Image.fromarray(np.concatenate([A, D], 1).astype(np.uint8)[500:1500]).save(sys.argv[sys.argv.index('--lamina') + 1], quality=88)


main()
