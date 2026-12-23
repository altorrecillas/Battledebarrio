#!/usr/bin/env python3
"""Convert the cached Poly Haven PBR sets into runtime textures.

    python3 -I tools/world/process_textures.py [--force]

(-I: lee descargas; las rutas de paquetes del usuario se añaden a mano más abajo.)

Output: public/assets/env/textures/<material>/albedo.webp   sRGB, WebP con pérdida
                                              normal.jpg    normal OpenGL, JPEG 4:4:4 (sin submuestreo de
                                                            croma: el WebP con pérdida es 4:2:0 y emborrona)
                                              orm.jpg       R oclusión, G rugosidad, B metal — o ALTURA si el
                                                            material lleva relieve por parallax (matlib pom)
        public/assets/env/textures/materials.json   (tile, surface, avg albedo, files, pom, detail...)
Fuentes 4K (fetch_hires.py, _cache/tex4k) si existen; si no, las 1K/2K de _cache/tex.
"""
import fcntl
import json
import os
import site
import sys

sys.path.append(site.getusersitepackages())   # numpy/PIL del usuario (python3 -I no las ve)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from matlib import MATERIALS, FLAT  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
CACHE = os.path.join(HERE, '_cache', 'tex')
CACHE4K = os.path.join(HERE, '_cache', 'tex4k')
OUT = os.path.join(ROOT, 'public', 'assets', 'env', 'textures')
GEN = os.path.join(HERE, '_gen')  # procedural textures from make_textures.py
VERSION = 3   # cambia la firma: fuerza reescritura de los mapas de foto


def srgb_to_lin(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def relevel(img, target):
    """Scale an sRGB albedo so its mean linear luminance is `target` (soft shoulder above 0.8)."""
    a = srgb_to_lin(np.asarray(img).astype(np.float64) / 255.0)
    lum = float((a @ np.array([0.2126, 0.7152, 0.0722])).mean())
    g = target / max(lum, 1e-4)
    a = a * g
    k = 0.8
    a = np.where(a > k, k + (1 - k) * (1 - np.exp(-(a - k) / (1 - k))), a)
    out = Image.fromarray((lin_to_srgb(a) * 255 + 0.5).astype(np.uint8))
    return out, g


def save_webp(img, path, q):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, 'WEBP', quality=q, method=6)


# campos de matlib.py que pasan tal cual al juego
FICHA = ('tile', 'surface', 'tint', 'rough', 'normal', 'ground', 'like', 'wear', 'contrast', 'kind', 'antitile', 'sano')
AJUSTES = tuple(k for k in FICHA if k != 'tile') + ('pom', 'detail', 'detailTile', 'detailStrength')


def process(mid, m, force):
    src = m['src']
    res = m['res']
    info = {k: v for k, v in m.items() if k in FICHA}
    d = os.path.join(OUT, mid)
    if not src:
        gen = m.get('gen')
        info['maps'] = []
        if gen:
            for kind in ('albedo', 'normal', 'orm'):
                p = os.path.join(GEN, f'{gen}_{kind}.png')
                if os.path.exists(p):
                    im = Image.open(p)
                    has_alpha = im.mode == 'RGBA'
                    dst = os.path.join(d, f'{kind}.webp')
                    if force or not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(p):
                        if res and im.width > res:
                            im = im.resize((res, int(im.height * res / im.width)), Image.LANCZOS)
                        save_webp(im if has_alpha else im.convert('RGB'), dst, 92 if kind == 'normal' else 90)
                    info['maps'].append(kind)
                    if kind == 'albedo':
                        a = np.asarray(Image.open(p).convert('RGBA')).astype(np.float64) / 255.0
                        w = a[..., 3:4]
                        lin = srgb_to_lin(a[..., :3])
                        info['avg'] = [round(float(x), 4) for x in (lin * w).sum((0, 1)) / max(w.sum(), 1)]
                        info['alpha'] = bool(has_alpha)
        if 'avg' not in info:
            info['avg'] = list(FLAT.get(mid, (0.5, 0.5, 0.5)))
        info['files'] = {k: f'{k}.webp' for k in info['maps']}
        for k in ('detail', 'detailTile', 'detailStrength'):
            if k in m:
                info[k] = m[k]
        return info

    def pick(key):
        for base in (os.path.join(CACHE4K, src), os.path.join(CACHE, src)):
            if os.path.isdir(base):
                for f in sorted(os.listdir(base)):
                    if f'_{key}_' in f and f.endswith('.jpg'):
                        return os.path.join(base, f)
        return None

    p_diff, p_nor, p_arm, p_disp = pick('diff'), pick('nor_gl'), pick('arm'), pick('disp')
    pom = m.get('pom', 0)
    orm_res = m.get('orm_res', max(512, res // 2))
    nor_res = m.get('nor_res', res)
    files = {'albedo': 'albedo.webp', 'normal': 'normal.jpg', 'orm': 'orm.jpg'}
    sig = f'v{VERSION}|{p_diff}|{res}|{orm_res}|{m.get("lum")}|{pom}' + (f'|n{nor_res}' if nor_res != res else '')
    stamp = os.path.join(d, '.sig')
    prev = open(stamp).read().strip() if os.path.exists(stamp) else ''

    diff = Image.open(p_diff).convert('RGB')
    lum_t = m.get('lum')
    if lum_t:
        diff, g = relevel(diff, lum_t)
        info['albedoGain'] = round(g, 3)
    if force or prev != sig or not all(os.path.exists(os.path.join(d, f)) for f in files.values()):
        os.makedirs(d, exist_ok=True)
        save_webp(diff.resize((res, res), Image.LANCZOS) if diff.width != res else diff, os.path.join(d, files['albedo']), 90)
        nor = Image.open(p_nor).convert('RGB')
        nor = nor.resize((nor_res, nor_res), Image.LANCZOS) if nor.width != nor_res else nor
        nor.save(os.path.join(d, files['normal']), 'JPEG', quality=93, subsampling=0, optimize=True)
        arm = np.asarray(Image.open(p_arm).convert('RGB').resize((orm_res, orm_res), Image.LANCZOS)).copy()
        if pom and p_disp:
            # altura en B (estos materiales no son metálicos): normalizada por percentiles 0,5-99,5
            h = np.asarray(Image.open(p_disp).convert('F').resize((orm_res, orm_res), Image.LANCZOS), dtype=np.float64)
            lo, hi = np.percentile(h, [0.5, 99.5])
            arm[..., 2] = (np.clip((h - lo) / max(hi - lo, 1e-6), 0, 1) * 255 + 0.5).astype(np.uint8)
        Image.fromarray(arm).save(os.path.join(d, files['orm']), 'JPEG', quality=92, subsampling=0, optimize=True)
        for old in ('normal.webp', 'orm.webp', '.lum'):     # restos del formato anterior
            if os.path.exists(os.path.join(d, old)):
                os.remove(os.path.join(d, old))
        with open(stamp, 'w') as f:
            f.write(sig)
        print('  wrote', mid, res, 'orm', orm_res, '(4K)' if CACHE4K in p_diff else '', 'pom' if pom else '')
    a = np.asarray(diff.resize((256, 256), Image.BILINEAR)).astype(np.float64) / 255.0
    info['avg'] = [round(float(x), 4) for x in srgb_to_lin(a).mean((0, 1))]
    r = np.asarray(Image.open(p_arm).convert('RGB').resize((256, 256), Image.BILINEAR)).astype(np.float64) / 255.0
    info['avgRough'] = round(float(r[..., 1].mean()), 3)
    info['avgMetal'] = round(float(r[..., 2].mean()), 3)
    info['maps'] = ['albedo', 'normal', 'orm']
    info['files'] = files
    info['ormB'] = 'height' if (pom and p_disp) else 'metal'
    if pom and p_disp:
        info['pom'] = pom
    for k in ('detail', 'detailTile', 'detailStrength'):
        if k in m:
            info[k] = m[k]
    info['src'] = src
    info['res'] = res
    return info


def main():
    force = '--force' in sys.argv
    # un proceso a la vez: cada familia de materiales puede regenerarse en paralelo sin perder las entradas de las demás
    os.makedirs(GEN, exist_ok=True)
    turn = open(os.path.join(GEN, 'materials.lock'), 'a')
    fcntl.flock(turn, fcntl.LOCK_EX)
    # --only prefijo[,prefijo]: procesa solo esos materiales y deja los demás como estén en materials.json
    # (sin elementos vacíos: una coma al final valía por «todos»)
    only = tuple(p for p in sys.argv[sys.argv.index('--only') + 1].split(',') if p) if '--only' in sys.argv else None
    if only == ():
        sys.exit('--only sin ningún material')
    ficha = '--ficha' in sys.argv
    os.makedirs(OUT, exist_ok=True)
    dst = os.path.join(OUT, 'materials.json')
    old = {}
    if (only or ficha) and os.path.exists(dst):
        with open(dst) as f:
            old = json.load(f)
    lib = {}
    for mid, m in MATERIALS.items():
        keep = only and not mid.startswith(only) and mid in old
        if ficha and mid in old:   # --ficha: solo los ajustes que no cambian las imágenes (segundos)
            lib[mid] = {k: v for k, v in old[mid].items() if k not in AJUSTES} | {k: m[k] for k in AJUSTES if k in m}
            if not old[mid].get('pom'):
                lib[mid].pop('pom', None)   # el relieve necesita su mapa de altura: solo al procesar
        else:
            lib[mid] = old[mid] if keep else process(mid, m, force)
    # escritura atómica: varios agentes y el servidor de desarrollo leen este archivo a la vez
    with open(dst + '.tmp', 'w') as f:
        json.dump(lib, f, indent=1)
    os.replace(dst + '.tmp', dst)
    total = 0
    for dp, dn, fn in os.walk(OUT):
        total += sum(os.path.getsize(os.path.join(dp, x)) for x in fn if not x.startswith('.'))
    print(f'materials.json written ({len(lib)} materials), textures total {total / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
