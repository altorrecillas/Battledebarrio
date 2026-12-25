#!/usr/bin/env python3
"""Empaqueta las texturas propias de costa y escribe su ficha, con el mismo formato que process_textures.py.

    python3 -P tools/world/miami_platja/texturas/procesa.py [mp_panot …]      (sin nada: todas las que tengan fuente)
      --salida carpeta   por defecto, el borrador del corte (…/borrador/assets/env/textures). Nunca public/ sin que lo pida el coordinador
      --ficha            solo la ficha (ajustes de matlib_mp_*.py), sin volver a comprimir

Fuente: los PNG que dejan suelos.py y muros.py (lienzo.FUENTE). Salida por material: albedo.webp, normal.jpg y orm.jpg (JPEG con los
canales sin mezclar: el WebP con pérdida submuestrea el croma y tuerce las normales 9° en vez de 5°) y materials.mas.texturas.json, que el servidor de pruebas funde
encima de materials.json. La calidad baja sola hasta que el material cabe en su presupuesto (1,3 MB a 1536; 0,55 a 1024)."""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.abspath(os.path.join(AQUI, '..', '..'))]
from lienzo import FUENTE, TALLER  # noqa: E402
import matlib_mp_muros  # noqa: E402
import matlib_mp_suelos  # noqa: E402

MATERIALS = {**matlib_mp_suelos.MATERIALS, **matlib_mp_muros.MATERIALS}
BORRADOR = os.path.join(TALLER, 'borrador', 'assets', 'env', 'textures')
ImageFile.MAXBLOCK = 1 << 26   # el JPEG progresivo de una imagen grande no cabe en el búfer de serie de Pillow
NO_FICHA = ('src', 'res', 'lum', 'pom', 'tope')
TOPE = {1536: 1.30e6, 1024: 0.55e6}
# (albedo, normal, orm): se prueba de mejor a peor hasta que cabe
ESCALA = [(92, 90, 88), (90, 86, 85), (88, 82, 82), (86, 78, 78), (84, 74, 74), (82, 70, 70), (79, 65, 66), (76, 60, 62), (73, 55, 58), (70, 50, 55)]
RGB = dict(subsampling=0, optimize=True, progressive=True, keep_rgb=True)   # canales sueltos, sin pasar a YCbCr: un tercio menos a igual error


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def codifica(im, formato, **k):
    b = io.BytesIO()
    im.save(b, formato, **k)
    return b.getvalue()


def escribe(ruta, datos):
    with open(ruta + '.tmp~', 'wb') as f:
        f.write(datos)
    os.replace(ruta + '.tmp~', ruta)


def ficha(mat, m, info, diff, orm):
    a = np.asarray(diff.convert('RGBA').resize((256, 256), Image.BOX), np.float64) / 255
    w = a[..., 3:4]
    o = np.asarray(orm.resize((256, 256), Image.BOX), np.float64) / 255
    f = {k: v for k, v in m.items() if k not in NO_FICHA}
    f['avg'] = [round(float(v), 4) for v in (lin(a[..., :3]) * w).sum((0, 1)) / w.sum()]
    f['avgRough'] = round(float(o[..., 1].mean()), 3)
    f['avgMetal'] = round(float(o[..., 2].mean()), 3) if info['ormB'] == 'metal' else 0
    f['maps'] = ['albedo', 'normal', 'orm']
    f['files'] = dict(albedo='albedo.webp', normal='normal.jpg', orm='orm.jpg')
    f['ormB'] = m.get('ormB', info['ormB'])
    if info['alfa']:
        f['alpha'] = True
    if m.get('pom') and info['ormB'] == 'height':
        f['pom'] = m['pom']
    f['src'], f['res'] = 'propio', m['res']
    return f


def main():
    a = sys.argv[1:]
    salida = BORRADOR
    if '--salida' in a:
        i = a.index('--salida')
        salida = os.path.abspath(a[i + 1])
        del a[i:i + 2]
    solo = '--ficha' in a
    quiero = [v for v in a if not v.startswith('--')] or list(MATERIALS)
    os.makedirs(salida, exist_ok=True)
    json_ = os.path.join(salida, 'materials.mas.texturas.json')
    lib = {}
    if os.path.exists(json_):
        with open(json_) as f:
            lib = json.load(f)
    lib = {k: v for k, v in lib.items() if k in MATERIALS}
    for mat in MATERIALS:
        if mat not in quiero and not (solo and mat in lib):
            continue
        ruta = lambda k: os.path.join(FUENTE, f'{mat}_{k}')
        if not os.path.exists(ruta('info.json')):
            print(f'  {mat}: sin fuente todavía')
            continue
        m = MATERIALS[mat]
        with open(ruta('info.json')) as f:
            info = json.load(f)
        if info['lado'] != m['tile'] or info['res'] != m['res']:
            sys.exit(f'{mat}: la ficha dice {m["tile"]} m a {m["res"]} y la fuente mide {info["lado"]} m a {info["res"]}')
        diff, nor, orm = (Image.open(ruta(f'{k}.png')) for k in ('diff', 'nor', 'orm'))
        lib[mat] = ficha(mat, m, info, diff, orm)
        if solo:
            continue
        # la Z no viaja: el motor la rehace (BC5) o normaliza; con el canal constante el JPEG solo gasta en X e Y
        nor = np.asarray(nor.convert('RGB')).copy()
        nor[..., 2] = 255
        nor = Image.fromarray(nor)
        o2 = orm.resize((max(512, m.get('orm_res', m['res'] // 2)),) * 2, Image.BOX)
        for qa, qn, qo in ESCALA:
            d = dict(albedo=codifica(diff, 'WEBP', quality=qa, method=6, exact=True, alpha_quality=50),
                     normal=codifica(nor, 'JPEG', quality=qn, **RGB),
                     orm=codifica(o2, 'JPEG', quality=qo, **RGB))
            n = sum(map(len, d.values()))
            if n <= m.get('tope', TOPE[m['res']]):
                break
        os.makedirs(os.path.join(salida, mat), exist_ok=True)
        for k, v in d.items():
            escribe(os.path.join(salida, mat, lib[mat]['files'][k]), v)
        nn = np.asarray(Image.open(io.BytesIO(d['normal'])), np.float32) / 127.5 - 1
        n0 = np.asarray(nor, np.float32) / 127.5 - 1
        err = np.degrees(np.arcsin(np.clip(np.linalg.norm((nn - n0)[..., :2], axis=-1), 0, 1)))
        print(f'  {mat}: {n / 1e6:.2f} MB (color {len(d["albedo"]) / 1e6:.2f}, normal {len(d["normal"]) / 1e6:.2f}, orm {len(d["orm"]) / 1e6:.2f}) '
              f'calidad {qa}/{qn}/{qo}, error de normal p99 {np.percentile(err, 99):.1f}°', flush=True)
    escribe(json_, json.dumps(lib, indent=1, ensure_ascii=False).encode())
    t = sum(os.path.getsize(os.path.join(salida, m, f)) for m in lib for f in lib[m]['files'].values() if os.path.exists(os.path.join(salida, m, f)))
    print(f'materials.mas.texturas.json: {len(lib)} materiales, {t / 1e6:.1f} MB en total → {salida}')


if __name__ == '__main__':
    main()
