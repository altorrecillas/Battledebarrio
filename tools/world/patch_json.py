#!/usr/bin/env python3
"""Actualiza campos del JSON de un mapa desde el generador en Python puro, sin Blender ni rehorneado.

    python3 -P tools/world/patch_json.py [--map calle_del_sol] [--level lvl.level] [--fields rooms]

Solo para campos que no dependen de la geometría exportada en el GLB (hoy: rooms, name, minimap). Lo demás (props, colisores,
luces...) debe salir de build_map.py para que el JSON y el GLB sigan casando.
"""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, 'blender'))
sys.path.insert(0, HERE)

SAFE = {'rooms', 'name', 'minimap'}


def main():
    argv = sys.argv[1:]
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    map_id = opt('--map', 'calle_del_sol')
    level = importlib.import_module(opt('--level', 'lvl.level'))
    fields = opt('--fields', 'rooms').split(',')
    bad = [f for f in fields if f not in SAFE]
    if bad:
        raise SystemExit(f'campos no permitidos sin reconstruir el GLB: {bad}')
    B, ctx, lots = level.build()
    LY = getattr(level, 'LY', None) or importlib.import_module('lvl.layout')
    ctx.name = getattr(LY, 'NAME', map_id)
    ctx.minimap = dict(file=f'{map_id}_minimap.png', bounds=list(getattr(LY, 'MINIMAP_BOUNDS', (-60.0, -76.0, 60.0, 84.0))))
    path = os.path.join(ROOT, 'public', 'assets', 'env', 'maps', f'{map_id}.json')
    data = json.load(open(path))
    for f in fields:
        data[f] = getattr(ctx, f)
        print(f'  {f}: {len(data[f])} entradas')
    tmp = path + '.tmp'
    with open(tmp, 'w') as fh:
        json.dump(data, fh, separators=(',', ':'))
    os.replace(tmp, path)
    print('escrito', os.path.relpath(path, ROOT))


if __name__ == '__main__':
    main()
