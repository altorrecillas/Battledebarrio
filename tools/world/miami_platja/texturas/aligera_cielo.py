#!/usr/bin/env python3
"""Aligera el cielo de un mapa: el fondo 8K a JPEG 4:2:0 progresivo y la luz (.hdr) a 1024 × 512 por media de 2 × 2.
La luz solo alimenta el entorno (un cubo de 256 por cara) y lo que queda bajo el horizonte: con 1024 de ancho iguala esa definición.

    python3 -P tools/world/miami_platja/texturas/aligera_cielo.py <carpeta hdri> <carpeta de salida> [mapa, mp_jaen] [calidad, 86]"""
import io, os, sys
import numpy as np
from PIL import Image, ImageFile

Image.MAX_IMAGE_PIXELS = None
ImageFile.MAXBLOCK = 1 << 27


def lee(f):
    """RGBE con RLE por canales: (alto, ancho, 4)."""
    b = open(f, 'rb').read()
    i = b.index(b'\n\n') + 2
    j = b.index(b'\n', i)
    t = b[i:j].split()
    h, w, p = int(t[1]), int(t[3]), j + 1
    o = np.empty((h, 4, w), np.uint8)
    for y in range(h):
        p += 4
        for c in range(4):
            x = 0
            while x < w:
                k = b[p]
                p += 1
                if k > 128:
                    o[y, c, x:x + k - 128] = b[p]
                    p, x = p + 1, x + k - 128
                else:
                    o[y, c, x:x + k] = np.frombuffer(b, np.uint8, k, p)
                    p, x = p + k, x + k
    return o.transpose(0, 2, 1)


def rgbe(a):
    m = a.max(-1)
    e = np.ceil(np.log2(np.maximum(m, 1e-32)))
    e = np.where(m / 2.0 ** e * 256 >= 255.5, e + 1, e)
    o = np.empty(a.shape[:2] + (4,), np.uint8)
    o[..., :3] = np.clip(np.floor(a * (2.0 ** (-e) * 256)[..., None]), 0, 255)
    o[..., 3] = np.where(m < 1e-32, 0, e + 128)
    return o


def rle(l):
    o, i, n = bytearray(), 0, len(l)
    while i < n:
        j = i
        while j < n and j - i < 127 and l[j] == l[i]:
            j += 1
        if j - i >= 3:
            o += bytes((128 + j - i, l[i]))
            i = j
            continue
        j = i
        while j < n and j - i < 128 and not (j + 2 < n and l[j] == l[j + 1] == l[j + 2]):
            j += 1
        o += bytes((j - i,)) + bytes(l[i:j])
        i = j
    return o


def codifica(a):
    h, w = a.shape[:2]
    e = rgbe(a)
    b = bytearray(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n' % (h, w))
    for y in range(h):
        b += bytes((2, 2, w >> 8, w & 255))
        for c in range(4):
            b += rle(e[y, :, c].tobytes())
    return b


def guarda(f, datos):
    with open(f + '.tmp~', 'wb') as h:
        h.write(datos)
    os.replace(f + '.tmp~', f)
    print(f'{os.path.basename(f)} {len(datos) / 1e3:.0f} kB')


def main():
    de, a = sys.argv[1:3]
    mapa = sys.argv[3] if len(sys.argv) > 3 else 'mp_jaen'
    q = int(sys.argv[4]) if len(sys.argv) > 4 else 86
    f = f'{mapa}_sky_2k.hdr'
    r = lee(os.path.join(de, f)).astype(np.float64)
    h, w = r.shape[:2]
    if w > 1024:
        l = (r[..., :3] + .5) * 2.0 ** (r[..., 3:] - 136) * (r[..., 3:] > 0)
        guarda(os.path.join(a, f), codifica(l.reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))))
    f = f'{mapa}_fondo_8k.jpg'
    b = io.BytesIO()
    Image.open(os.path.join(de, f)).convert('RGB').save(b, 'JPEG', quality=q, subsampling=2, optimize=True, progressive=True)
    guarda(os.path.join(a, f), b.getvalue())


if __name__ == '__main__':
    main()
