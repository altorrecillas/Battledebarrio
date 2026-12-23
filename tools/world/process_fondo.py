#!/usr/bin/env python3
"""Fondo de cielo fotografiado (8K) para un mapa: solo lo que se ve; la luz sigue saliendo de <mapa>_sky_2k.hdr.

    python3 -P tools/world/process_fondo.py --map albanchez --hdri kloofendal_38d_partly_cloudy_puresky

Entrada: tools/world/_cache/hdri/fondos/<hdri>_8k.hdr (Poly Haven, CC0) y public/assets/env/hdri/<mapa>_sky.{json,_2k.hdr}
Salida:  public/assets/env/hdri/<mapa>_fondo_8k.jpg (log2 por canal, de +90° a -2° de elevación) y la clave "fondo" de <mapa>_sky.json

- El sol de la foto se lleva al azimut y a la elevación del sol del mapa. La elevación se remapea con una curva suave (0° y 90° no se mueven).
- El disco se recorta a `TOPE`: el sol y su halo los dibuja sky.js encima, en la dirección exacta de la luz.
- La ganancia iguala la irradiancia horizontal con la del cielo que ilumina el mapa; el tono, solo en parte (`--tono`), para no teñir las nubes.
- 8 bits en logaritmo: un código es un 2,3 %. Se añade ruido de menos de un código para que el azul liso no haga bandas.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from hdrio import read_hdr  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
HDRI = os.path.join(ROOT, 'public', 'assets', 'env', 'hdri')


def _arg(k, d):
    return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d


MAPA, FOTO = _arg('--map', 'calle_del_sol'), _arg('--hdri', 'table_mountain_1_puresky')
TONO, GAN = float(_arg('--tono', 0.35)), float(_arg('--ganancia', 1.0))
CALIDAD = int(_arg('--calidad', 95))
LO, HI, BAJO, TOPE = -5.0, 3.5, 2.0, 10.0
LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)


def irradiancia(im):
    """Irradiancia horizontal del hemisferio de arriba, sin el sol."""
    h, w, _ = im.shape
    el = (0.5 - (np.arange(h) + 0.5) / h) * math.pi
    k = np.clip(np.sin(el), 0, 1) * np.cos(el) * (math.pi / h) * (2 * math.pi / w)
    return (np.minimum(im, TOPE).sum(1) * k[:, None]).sum(0)


def muestrea(im, fila, col):
    """Bilineal, periódica en columnas. fila: (H,), col: (W,) en píxeles de `im`."""
    h, w, _ = im.shape
    f0 = np.clip(np.floor(fila).astype(int), 0, h - 2)
    tf = np.clip(fila - f0, 0, 1)[:, None, None].astype(np.float32)
    c0 = np.floor(col).astype(int)
    tc = (col - c0)[None, :, None].astype(np.float32)
    c1, c0 = (c0 + 1) % w, c0 % w
    A = im[f0] * (1 - tf) + im[f0 + 1] * tf
    return A[:, c0] * (1 - tc) + A[:, c1] * tc


def main():
    ruta = os.path.join(HDRI, f'{MAPA}_sky.json')
    info = json.load(open(ruta))
    cache = os.path.join(HERE, '_cache', 'hdri', 'fondos', FOTO + '_8k')
    if os.path.exists(cache + '.npy'):
        im = np.load(cache + '.npy').astype(np.float32)
    else:
        im = read_hdr(cache + '.hdr').astype(np.float32)
        np.save(cache + '.npy', np.minimum(im, 6e4).astype(np.float16))
    h, w, _ = im.shape
    # el sol de la foto: centro de lo más brillante de una copia pequeña
    k = 8
    p = im.reshape(h // k, k, w // k, k, 3).mean((1, 3)) @ LUM
    y, x = np.nonzero(p > p.max() * 0.4)
    q = p[y, x]
    sy, sx = ((y + 0.5) * q).sum() / q.sum() * k, ((x + 0.5) * q).sum() / q.sum() * k
    el_foto, u_foto = 90 - sy / h * 180, sx / w
    d = info['sunDirection']
    el_mapa, u_mapa = info['sunElevationDeg'], 0.5 + math.atan2(d[2], d[0]) / (2 * math.pi)
    # curva de elevación: e·(a + (1-a)·(e/90)^b); a = pendiente en el horizonte
    r = el_foto / el_mapa
    a = max(0.45, 1 - 1.25 * (1 - r)) if r < 1 else min(1.8, 1 + 1.25 * (r - 1))
    b = math.log((r - a) / (1 - a)) / math.log(el_mapa / 90) if abs(r - 1) > 0.01 else 1.0
    H = int(round((90 + BAJO) / 180 * h / 4)) * 4
    el = 90 - (np.arange(H) + 0.5) / H * (90 + BAJO)
    e0 = np.maximum(el, 0)
    src = np.where(el > 0, e0 * (a + (1 - a) * (e0 / 90) ** b), 0.05)      # bajo el horizonte, la última fila
    fila = (90 - np.maximum(src, 0.05)) / 180 * h - 0.5
    col = ((np.arange(w) + 0.5) / w - u_mapa + u_foto) * w - 0.5
    out = np.minimum(muestrea(im, fila, col), TOPE)
    # ganancia y tono
    ref = np.array(info['skyIrradianceHorizontal'], np.float32)
    e = np.zeros((h, w // 16, 3), np.float32)
    e[: h // 2] = out[np.clip(((90 - (90 - (np.arange(h // 2) + 0.5) / h * 180)) / (90 + BAJO) * H).astype(int), 0, H - 1)][:, ::16]
    mia = irradiancia(e)
    g = float((ref @ LUM) / (mia @ LUM)) * GAN
    t = (ref / (ref @ LUM)) / (mia / (mia @ LUM))
    out *= g * t ** TONO
    v = np.clip((np.log2(np.maximum(out, 1e-6)) - LO) / (HI - LO), 0, 1) * 255
    rng = np.random.default_rng(7)
    v += (rng.random(v.shape[:2] + (1,), np.float32) - rng.random(v.shape[:2] + (1,), np.float32)) * 0.5
    nombre = f'{MAPA}_fondo_8k.jpg'
    sal = os.path.join(HDRI, nombre)
    Image.fromarray(np.clip(v + 0.5, 0, 255).astype(np.uint8)).save(sal + '.tmp', 'JPEG', quality=CALIDAD, subsampling=0, optimize=True)
    os.replace(sal + '.tmp', sal)
    info['fondo'] = {'source': f'Poly Haven {FOTO} (CC0)', 'file': nombre, 'log2': [LO, HI], 'bajo': BAJO, 'ganancia': round(g, 3)}
    json.dump(info, open(ruta + '.tmp', 'w'), indent=1)
    os.replace(ruta + '.tmp', ruta)
    print(f'{nombre} {w}x{H} {os.path.getsize(sal) / 1e6:.1f} MB · sol de la foto a {el_foto:.1f}°, del mapa a {el_mapa:.1f}° (a {a:.2f} b {b:.2f})'
          f' · ganancia {g:.2f} · tono {np.round(t, 2)} · fuera de rango {float((out < 2 ** LO).mean()):.4f} / {float((out > 2 ** HI).mean()):.4f}')


main()
