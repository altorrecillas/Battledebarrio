#!/usr/bin/env python3
"""Tono del tejado de las casas de fuera de la zona de juego: derived/tejados_lejanos.json = {id de parte del Catastro: [r, g, b]}.

    nice -n 10 python3 -P tools/world/albanchez/scripts/tejados_lejanos.py

Es la mediana (0-255) de los píxeles de la ortofoto que caen dentro de cada parte, sin el tercio más oscuro (la vertiente en sombra). Con ella
lvl_albanchez/entorno_casas.py decide si lleva teja, terraza o chapa. La imagen en sí no se usa.
Obra derivada de PNOA 2022 CC-BY 4.0 scne.es · Dirección General del Catastro.
"""
import glob
import json
import os
import re
import site
import sys

sys.path.append(site.getusersitepackages())
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI]
from malla_sierra import DERIVADOS, E0, N0  # noqa: E402

CARPETA = os.path.join(AQUI, '..', 'raw', 'pnoa', 'pnoa_050m_2400m')


def main():
    fs = sorted(glob.glob(os.path.join(CARPETA, '*.png')))
    rc = [tuple(map(int, re.search(r'r(\d+)_c(\d+)', f).groups())) for f in fs]
    w, h = Image.open(fs[0]).size
    im = Image.new('RGB', ((max(c for _, c in rc) + 1) * w, (max(r for r, _ in rc) + 1) * h))
    for f, (r, c) in zip(fs, rc):
        im.paste(Image.open(f).convert('RGB'), (c * w, r * h))
    g = [float(v) for v in open(glob.glob(os.path.join(CARPETA, '*r0_c0.pgw'))[0]).read().split()]
    k, x0, y1 = g[0], g[4] - g[0] / 2, g[5] + g[0] / 2
    A = np.asarray(im)
    out = {}
    for f in json.load(open(os.path.join(DERIVADOS, 'catastro_partes.geojson'), encoding='utf-8'))['features']:
        q = f['geometry']
        T = []
        for pol in (q['coordinates'] if q['type'] == 'MultiPolygon' else [q['coordinates']]):
            p = np.array([((v[0] - x0) / k, (y1 - v[1]) / k) for v in pol[0]])
            a, b = np.floor(p.min(0)).astype(int) - 1, np.ceil(p.max(0)).astype(int) + 1
            if (a < 0).any() or b[0] >= im.width or b[1] >= im.height:
                continue
            m = Image.new('L', tuple(int(v) for v in b - a))
            ImageDraw.Draw(m).polygon([tuple(v) for v in p - a], fill=255)
            T.append(A[a[1]:b[1], a[0]:b[0]][np.asarray(m) > 0])
        T = np.concatenate(T).astype(float) if T else np.zeros((0, 3))
        if len(T) >= 8:
            s = T.sum(1)
            out[f['properties']['id']] = [int(v) for v in np.median(T[s >= np.percentile(s, 33)], 0)]
    r = os.path.join(DERIVADOS, 'tejados_lejanos.json')
    with open(r + '.tmp~', 'w') as f:
        json.dump(out, f, separators=(',', ':'), sort_keys=True)
    os.replace(r + '.tmp~', r)
    print(len(out), 'partes')


main()
