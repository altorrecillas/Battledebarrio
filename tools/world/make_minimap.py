#!/usr/bin/env python3
"""Top-down tactical minimap for the HUD: public/assets/env/maps/<map>_minimap.png

Image covers world x -60..60 (left→right) and z -76..84 (top→bottom, north up), the bounds exported by
src/world/gameplay.js (world.minimap.bounds). Drawn from the same layout data the Blender build uses.

    PYTHONPATH=tools/world:tools/world/blender python3 -P tools/world/make_minimap.py [--map calle_del_sol]
        [--level lvl.level]   (el módulo del generador debe exponer LY = su layout; por defecto lvl.layout)
"""
import importlib
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'blender'))
from lvl import props as PR           # noqa: E402

_arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d   # noqa: E731
MAP_ID = _arg('--map', 'calle_del_sol')
LV = importlib.import_module(_arg('--level', 'lvl.level'))
LY = getattr(LV, 'LY', None) or importlib.import_module('lvl.layout')
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'public', 'assets', 'env', 'maps', f'{MAP_ID}_minimap.png')
X0, Z0, X1, Z1 = getattr(LY, 'MINIMAP_BOUNDS', (-60.0, -76.0, 60.0, 84.0))
PPM = 6            # pixels per metre
SS = 2             # supersampling


def main():
    B, ctx, lots = LV.build()
    W, H = int((X1 - X0) * PPM), int((Z1 - Z0) * PPM)
    s = PPM * SS
    img = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def P(x, z):
        return ((x - X0) * s, (z - Z0) * s)

    def rect(r, fill, outline=None, width=1):
        a, b, c, e = r
        d.rectangle([*P(a, b), *P(c, e)], fill=fill, outline=outline, width=width)

    # ground zones (low priority first)
    col = {'cobble': (58, 60, 62, 235), 'paving': (74, 74, 72, 235), 'sidewalk': (84, 84, 82, 235),
           'asphalt': (46, 48, 51, 235), 'curb': (96, 96, 94, 235), 'gravel': (80, 74, 62, 235),
           'dirt': (78, 68, 54, 235), 'concrete_floor': (70, 70, 70, 235), 'tile_checker': (88, 80, 70, 235),
           'tile_floor': (88, 80, 70, 235)}
    for zn in sorted(LY.ground_zones(), key=lambda z: z.get('prio', 0)):
        m = zn.get('mat')
        if m is None:
            continue
        rect(zn['rect'], col.get(m, (60, 60, 60, 235)))
    # buildings: closed blocks light, enterable ones warm with an interior tone, accessible roofs hatched
    for L in lots:
        r = (L.x0, L.z0, L.x1, L.z1)
        if L.enter:
            rect(r, (150, 138, 118, 255), outline=(215, 205, 185, 255), width=SS * 2)
        else:
            rect(r, (196, 199, 201, 255), outline=(120, 124, 128, 255), width=SS)
        if L.extra.get('roof_access') or L.id in ('E2d',):
            a, b = P(L.x0, L.z0)
            c, e = P(L.x1, L.z1)
            step = 10 * SS
            for k in range(int(a - (e - b)), int(c), step):
                x0, y0 = k, e
                x1, y1 = k + (e - b), b
                d.line([(max(a, x0), y0 - max(0, a - x0)), (min(c, x1), y1 + max(0, x1 - c))],
                       fill=(222, 170, 70, 200), width=SS * 2)
    # market hall roof + metro
    rect((-28.0, -70.0, 8.0, -56.0), (150, 138, 118, 255), outline=(215, 205, 185, 255), width=SS * 2)
    rect(LY.METRO_PIT, (30, 30, 34, 255), outline=(220, 40, 40, 255), width=SS * 2)
    # trees, parasols, fountain
    for kind, c, r in PR.OBSTACLES:
        x, _, z = c
        cx, cz = P(x, z)
        rr = r * s * (0.8 if kind == 'tree' else 0.7)
        fill = (88, 128, 70, 230) if kind == 'tree' else (170, 120, 90, 200)
        d.ellipse([cx - rr, cz - rr, cx + rr, cz + rr], fill=fill)
    for snd, p, vol, rad in PR.AUDIO:
        if snd == 'amb.fountain':
            cx, cz = P(p[0], p[2])
            rr = 3.1 * s
            d.ellipse([cx - rr, cz - rr, cx + rr, cz + rr], fill=(150, 150, 146, 255))
            rr = 2.6 * s
            d.ellipse([cx - rr, cz - rr, cx + rr, cz + rr], fill=(70, 120, 150, 255))
    # playable bounds frame
    p = LY.PLAY
    rect((p['x0'], p['z0'], p['x1'], p['z1']), None, outline=(255, 255, 255, 60), width=SS)
    img = img.resize((W, H), Image.LANCZOS)
    img.save(OUT, optimize=True)
    print('minimap', OUT, img.size, os.path.getsize(OUT) // 1024, 'KB')


if __name__ == '__main__':
    main()
