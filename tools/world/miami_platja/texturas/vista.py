#!/usr/bin/env python3
"""Vista rápida (sin gráfica) de las texturas de costa: recorte de cerca y la tesela repetida, iluminadas con el sol del mapa de día.

    python3 -P vista.py carpeta_de_salida mp_panot [mp_rojo …] [--tinte 0.98,0.87,0.71] [--muro]

Es para corregir rápido; lo que vale es el banco del motor (tools/test/matshots.mjs con BDB_BORRADOR)."""
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lienzo import F, FUENTE, paso, srgb, u8  # noqa: E402


def lee(mat):
    f = lambda k: np.asarray(Image.open(os.path.join(FUENTE, f'{mat}_{k}.png')), F) / 255
    with open(os.path.join(FUENTE, f'{mat}_info.json')) as fh:
        return f('diff'), f('nor') * 2 - 1, f('orm'), json.load(fh)


def ilumina(mat, tinte=(1, 1, 1), muro=False, alza=28, rumbo=205, brillo=True):
    d, n, o, info = lee(mat)
    c = np.where(d[..., :3] <= 0.04045, d[..., :3] / 12.92, ((d[..., :3] + 0.055) / 1.055) ** 2.4) * np.array(tinte, F)
    if d.shape[-1] == 4:                                                 # sobre asfalto
        try:
            a = lee('mp_asfalto_parche')[0]
            k = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
        except FileNotFoundError:
            k = np.full_like(c, 0.09)
        # calcas con `umbral` (mp_pintura): el alfa es el orden en que se gasta; aquí, con el 85 % de la marca
        al = np.clip((d[..., 3:4] - (1 - 0.85 * 1.12)) / 0.12, 0, 1) if mat == 'mp_pintura' else d[..., 3:4]
        c = k + (c - k) * al
    h = o[..., 2] * info['relieve_mm'] / 1000 if info['ormB'] == 'height' else None
    a, r = np.radians(alza if not muro else 25), np.radians(rumbo)
    s = np.array([np.cos(a) * np.cos(r), np.cos(a) * np.sin(r), np.sin(a)])
    if muro:                                                             # sol alto y muy de lado
        s = np.array([-0.62, 0.64, 0.45])
    s /= np.linalg.norm(s)
    px = info['lado'] / info['res']
    som = np.ones(c.shape[:2], F)
    if h is not None:
        for i in range(1, 14):
            t = 1.4 ** i * px
            ox, oy = int(round(-s[0] / px * t)), int(round(s[1] / px * t))
            som = np.minimum(som, 1 - paso(0, 0.0006 + t * 0.05, np.roll(h, (oy, ox), (0, 1)) - h - s[2] * t))
    luz = 3.0 * np.maximum(n @ s, 0) * som
    amb = 0.55 * o[..., 0]
    im = c * (luz[..., None] * np.array([1.0, 0.94, 0.84]) + amb[..., None] * np.array([0.86, 1.0, 1.2]))
    if brillo:                                                           # reflejo sencillo, visto a 45°
        v = np.array([0, -0.7, 0.72])
        m = (s + v) / np.linalg.norm(s + v)
        al = np.maximum(o[..., 1], 0.05) ** 2
        nh = np.maximum(n @ m, 0)
        im = im + (0.04 * np.minimum(al ** 2 / (np.pi * (nh * nh * (al ** 2 - 1) + 1) ** 2) * 0.25, 6) * luz)[..., None]
    im = im * 0.55
    return u8(srgb(im * (2.51 * im + 0.03) / (im * (2.43 * im + 0.59) + 0.14))), info


def main():
    a = sys.argv[1:]
    muro = '--muro' in a and not a.remove('--muro')
    tinte = (1, 1, 1)
    if '--tinte' in a:
        i = a.index('--tinte')
        tinte = [float(v) for v in a[i + 1].split(',')]
        del a[i:i + 2]
    os.makedirs(a[0], exist_ok=True)
    for mat in a[1:]:
        im, info = ilumina(mat, tinte, muro)
        v = Image.fromarray(im)
        k = int(info['res'] * 0.75 / info['lado'])
        x = info['res'] // 3
        cer = Image.fromarray(np.roll(im, (-x, -x), (0, 1))[:k, :k]).resize((900, 900), Image.LANCZOS)
        ent = v.resize((900, 900), Image.LANCZOS)
        p = v.resize((300, 300), Image.LANCZOS)
        hoja = Image.new('RGB', (2710, 900), (20, 20, 20))
        hoja.paste(cer, (0, 0))
        hoja.paste(ent, (905, 0))
        for i in range(3):
            for j in range(3):
                hoja.paste(p, (1810 + i * 300, j * 300))
        hoja.save(os.path.join(a[0], f'{mat}.jpg'), quality=92)


if __name__ == '__main__':
    main()
