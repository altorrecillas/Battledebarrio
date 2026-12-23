#!/usr/bin/env python3
"""Mapa de desgaste del mapa (<map>_wear.webp) desde la caché del último horneado, sin volver a hornear.

El horneado (tools/world/blender/bake.py) guarda la posición y la normal de cada texel del atlas UV1 en
tools/world/_cache/build/<map>/lm0_pos.npy (cm, int16), lm0_nrm.npy (int8) y lm0_wvalid.npy, y llama a este
script.
Los rasgos (dónde hay chorretones, humedad, charcos...) salen del generador en Python puro (lvl/wear.py), así que
se pueden retocar y regenerar en segundos mientras la geometría (y por tanto el UV1) no cambie.

    python3 -P tools/world/make_wear.py [--map calle_del_sol] [--level lvl.level] [--out dir] [--nojson]
                                        [--preview archivo.png]
  --nojson   no toca el JSON del mapa (el horneado escribe bake.wear él mismo)
  --preview  guarda además una vista ampliada de los tres canales (depuración)
"""
import importlib
import json
import os
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, 'blender'))
sys.path.insert(0, HERE)
import wearmask  # noqa: E402


def main():
    argv = sys.argv[1:]
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d   # noqa: E731
    map_id = opt('--map', 'calle_del_sol')
    out_dir = opt('--out', os.path.join(ROOT, 'public', 'assets', 'env', 'maps'))
    cache = os.path.join(HERE, '_cache', 'build', map_id)
    t0 = time.time()
    pos = np.load(os.path.join(cache, 'lm0_pos.npy')).astype(np.float32) / 100.0
    nrm = np.load(os.path.join(cache, 'lm0_nrm.npy')).astype(np.float32) / 127.0
    valid = np.load(os.path.join(cache, 'lm0_wvalid.npy'))
    # texel de una isla = normal horneada unitaria (fuera de las islas el horneado deja (-1,-1,-1): |n| = 1,73)
    valid &= np.abs(np.linalg.norm(nrm, axis=-1) - 1.0) < 0.25
    level = importlib.import_module(opt('--level', 'lvl.level'))
    B, ctx, lots = level.build()
    LY = getattr(level, 'LY', None) or importlib.import_module('lvl.layout')
    feats = B.wear
    print(f'[wear] {len(feats)} rasgos, atlas {valid.shape[1]}x{valid.shape[0]} ({valid.mean() * 100:.0f} % útil) '
          f'en {time.time() - t0:.1f}s')
    img = wearmask.build(pos, nrm, valid, feats, LY.ground_zones(), log=lambda m: print('[wear]', m))
    img = np.ascontiguousarray(np.flipud(img))          # filas de Blender (abajo arriba) -> archivo (arriba abajo)
    name = f'{map_id}_wear.webp'
    path = os.path.join(out_dir, name)
    tmp = path + '.tmp.webp'
    Image.fromarray(img, 'RGB').save(tmp, lossless=True, quality=100, method=6, exact=True)
    os.replace(tmp, path)
    print(f'[wear] {os.path.relpath(path, ROOT)} {img.shape[1]}x{img.shape[0]} {os.path.getsize(path) / 1e6:.2f} MB '
          f'en {time.time() - t0:.1f}s; media R {img[..., 0].mean():.1f} G {img[..., 1].mean():.1f} B {img[..., 2].mean():.1f}')
    if '--preview' in argv:
        Image.fromarray(img, 'RGB').save(opt('--preview', 'wear_preview.png'))
    if '--nojson' not in argv:
        jp = os.path.join(out_dir, f'{map_id}.json')
        data = json.load(open(jp))
        if data.get('bake'):
            data['bake']['wear'] = dict(file=name, size=img.shape[0])
            with open(jp + '.tmp', 'w') as f:
                json.dump(data, f, separators=(',', ':'))
            os.replace(jp + '.tmp', jp)
            print('[wear] bake.wear en', os.path.relpath(jp, ROOT))


if __name__ == '__main__':
    main()
