#!/usr/bin/env python3
"""Pone cada captura <foto>_juego.png de `engine.mjs fotos` al lado de su foto y una mezcla al 50 % (el contorno casa o no).

    python3 -I tools/test/pares.py <carpeta de capturas> <carpeta(s) de fotos…> [--alto 700]

Escribe <foto>_par.jpg en la misma carpeta. Solo para comparar en local: las fotos no se usan en el juego."""
import glob
import os
import sys

from PIL import Image

a = sys.argv[1:]
H = int(a.pop(a.index('--alto') + 1)) if '--alto' in a else 700
a = [x for x in a if x != '--alto']
fotos = {}
for d in a[1:]:
    pre = 'L2-' if 'lote2' in d else ''
    for f in glob.glob(os.path.join(d, '*.jp*g')) + glob.glob(os.path.join(d, '*.png')):
        fotos[pre + os.path.basename(f).split('_')[0]] = f
for c in sorted(glob.glob(os.path.join(a[0], '*_juego.png'))):
    k = os.path.basename(c)[:-10]
    if k not in fotos:
        print('sin foto', k)
        continue
    j = Image.open(c).convert('RGB')
    f = Image.open(fotos[k]).convert('RGB').resize(j.size, Image.LANCZOS)
    w = round(j.width * H / j.height)
    im = Image.new('RGB', (w * 3 + 20, H), (20, 20, 20))
    for i, q in enumerate((f, j, Image.blend(f, j, 0.5))):
        im.paste(q.resize((w, H), Image.LANCZOS), (i * (w + 10), 0))
    im.save(c[:-10] + '_par.jpg', quality=90)
    print(k, '→', c[:-10] + '_par.jpg')
