#!/usr/bin/env python3
"""Descarga las versiones 4K (CC0, Poly Haven) de las superficies que más se ven de cerca.

    python3 -I tools/world/fetch_hires.py [id ...]

Cada textura va a su propio directorio nuevo: tools/world/_cache/tex4k/<id>/ (difuso, normal GL,
ARM = AO/rugosidad/metal y desplazamiento, todo en JPG 4K) + info.json con autores y licencia.
process_textures.py las prefiere a las de _cache/tex cuando existen (matlib: hires=True).
Solo se aceptan URL de dl.polyhaven.org (origen oficial). No se reescribe nada ya descargado.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '_cache', 'tex4k')
UA = {'User-Agent': 'bdb-level-pipeline/1.0'}
RES = '4k'
MAPS = {'Diffuse': 'diff', 'nor_gl': 'nor_gl', 'arm': 'arm', 'Displacement': 'disp'}

HIRES = [
    'cobblestone_square', 'concrete_pavers_02', 'square_concrete_pavers', 'asphalt_01',
    'white_stucco', 'damaged_plaster', 'sandstone_blocks_05', 'sandstone_blocks_04', 'red_brick',
    'checkered_pavement_tiles', 'worn_tile_floor', 'wooden_garage_door', 'granite_tile_03',
    'concrete_wall_008', 'concrete_floor_worn_001', 'park_dirt', 'terracotta_floor_tiles',
]


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def download(url, dst):
    host = urllib.parse.urlparse(url).hostname or ''
    if host != 'dl.polyhaven.org':
        raise SystemExit(f'origen no oficial, se ignora: {url}')
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return
    tmp = dst + '.part'
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r, open(tmp, 'wb') as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, dst)
    print('  descargado', os.path.relpath(dst, HERE), f'{os.path.getsize(dst) / 1e6:.1f} MB', flush=True)


def main():
    ids = sys.argv[1:] or HIRES
    meta = get_json('https://api.polyhaven.com/assets?t=textures')
    os.makedirs(CACHE, exist_ok=True)
    for tid in ids:
        if tid not in meta:
            print('  (no existe en Poly Haven:', tid, ')')
            continue
        d = os.path.join(CACHE, tid)
        os.makedirs(d, exist_ok=True)
        files = get_json(f'https://api.polyhaven.com/files/{tid}')
        for key, short in MAPS.items():
            ent = files.get(key, {}).get(RES, {}).get('jpg')
            if not ent:
                print('  (falta', key, RES, 'de', tid, ')')
                continue
            download(ent['url'], os.path.join(d, f'{tid}_{short}_{RES}.jpg'))
        m = meta[tid]
        with open(os.path.join(d, 'info.json'), 'w') as f:
            json.dump({'id': tid, 'type': 'texture', 'name': m.get('name'), 'authors': m.get('authors'),
                       'dimensions_mm': m.get('dimensions'), 'license': 'CC0', 'res': RES,
                       'source': f'https://polyhaven.com/a/{tid}'}, f, indent=1)
    print('hecho')


if __name__ == '__main__':
    main()
