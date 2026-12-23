"""Re-encode the lightmap from the float cache of the last bake, without baking again.

The bake saves the final (filtered + denoised) irradiance to tools/world/_cache/build/<map>/lm0_E_div_lmmax.npy
(E / 6, float16, Blender bottom-up rows). This writes public/assets/env/maps/<map>_lm0.webp with the current
encoding of tools/world/blender/lmencode.py (log2 + TPDF dither, lossless WebP) and sets bake.lmEncoding in
the map JSON. Use it after changing lmencode.py; a normal bake already writes the same file.

  python3 -P tools/world/encode_lightmap.py [--map calle_del_sol] [--check]
  --check  only compare the shipped lightmap with a fresh encode (orientation and code differences)
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'world', 'blender'))
import lmencode  # noqa: E402

MAP_ID = sys.argv[sys.argv.index('--map') + 1] if '--map' in sys.argv else 'calle_del_sol'
CACHE = os.path.join(ROOT, 'tools', 'world', '_cache', 'build', MAP_ID, 'lm0_E_div_lmmax.npy')
OUT = os.path.join(ROOT, 'public', 'assets', 'env', 'maps', f'{MAP_ID}_lm0.webp')
JSON = os.path.join(ROOT, 'public', 'assets', 'env', 'maps', f'{MAP_ID}.json')
LM_MAX = 6.0


def main():
    E = np.load(CACHE).astype(np.float32) * LM_MAX
    codes = np.flipud(lmencode.encode_codes(E))        # Blender bottom-up rows -> file top-down
    if '--check' in sys.argv:
        cur = np.asarray(Image.open(OUT).convert('RGB'))
        d = np.abs(cur.astype(np.int16) - codes.astype(np.int16))
        print('shipped vs fresh encode: mean |diff|', round(float(d.mean()), 3), 'p99', np.percentile(d, 99), 'max', d.max())
        return
    Image.fromarray(np.ascontiguousarray(codes)).save(OUT, lossless=True, quality=100, method=4, exact=True)
    with open(OUT, 'rb') as f:
        assert f.read(16)[12:16] == b'VP8L'
    j = json.load(open(JSON))
    j['bake'].update(lmEncoding='log2', lmLogMin=lmencode.LOG_MIN, lmLogStops=lmencode.LOG_STOPS)
    with open(JSON, 'w') as f:
        json.dump(j, f, separators=(',', ':'))
    print('wrote', OUT, os.path.getsize(OUT), 'bytes; JSON bake =', j['bake'])


if __name__ == '__main__':
    main()
