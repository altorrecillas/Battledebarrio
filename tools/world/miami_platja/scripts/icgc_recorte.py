#!/usr/bin/env python3
"""Recorta un GeoTIFF enorme del ICGC (CC BY 4.0) por trozos HTTP, sin bajarlo entero.
Uso: python3 -I icgc_recorte.py <url.tif> <salida.npz> <xmin> <ymin> <xmax> <ymax>   (EPSG:25831)
Guarda «z» (float32, fila 0 = norte, NaN = sin dato), «x0» e «y0» (esquina noroeste) y «paso» en metros."""
import sys, os
sys.path.append(os.path.expanduser('~/.local/lib/python%d.%d/site-packages' % sys.version_info[:2]))
import struct, zlib, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
url, sal = sys.argv[1:3]; X0, Y0, X1, Y1 = map(float, sys.argv[3:7]); bajado = [0]

def lee(a, n):
    for k in range(5):
        try:
            q = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'asset-pipeline/1.0', 'Range': f'bytes={a}-{a+n-1}'}), timeout=60)
            if q.status != 206: raise RuntimeError('el servidor no admite trozos')
            d = q.read(); assert len(d) == n; bajado[0] += n; return d
        except Exception:
            if k == 4: raise
            time.sleep(1 + k)

T = {1: 'B', 2: 'c', 3: 'H', 4: 'I', 5: 'II', 11: 'f', 12: 'd', 13: 'I', 16: 'Q', 17: 'q', 18: 'Q'}
h = lee(0, 16); e = '<' if h[:2] == b'II' else '>'; big = struct.unpack(e + 'H', h[2:4])[0] == 43
ifd = struct.unpack(e + 'Q', h[8:16])[0] if big else struct.unpack(e + 'I', h[4:8])[0]
d = lee(ifd, 2048); n = struct.unpack(e + ('Q' if big else 'H'), d[:8 if big else 2])[0]; p = 8 if big else 2; tag = {}
for i in range(n):
    k, t, c = struct.unpack(e + ('HHQ' if big else 'HHI'), d[p:p + (12 if big else 8)]); v = d[p + (12 if big else 8):p + (20 if big else 12)]; p += 20 if big else 12
    tag[k] = (t, c, v)
def val(k, ini=0, cuantos=None):
    t, c, v = tag[k]; f = T[t]; s = struct.calcsize(e + f); cuantos = cuantos or c
    if c * s <= len(v): b = v[ini * s:(ini + cuantos) * s]
    else: b = lee(struct.unpack(e + ('Q' if big else 'I'), v)[0] + ini * s, cuantos * s)
    return struct.unpack(e + f * cuantos, b)
W, H, comp, tw, th = (val(k)[0] for k in (256, 257, 259, 322, 323)); pred = val(317)[0] if 317 in tag else 1; bits = val(258)[0]
assert comp == 8 and bits == 32 and pred in (1, 2, 3), (comp, bits, pred)
sx, sy = val(33550)[:2]; ti = val(33922); ox, oy = ti[3] - ti[0] * sx, ti[4] + ti[1] * sy
c0, c1 = max(0, int((X0 - ox) // sx)), min(W, int(np.ceil((X1 - ox) / sx))); f0, f1 = max(0, int((oy - Y1) // sy)), min(H, int(np.ceil((oy - Y0) / sy)))
por = -(-W // tw); A = np.full((f1 - f0, c1 - c0), np.nan, np.float32); tareas = []
for r in range(f0 // th, (f1 - 1) // th + 1):
    a, b = c0 // tw, (c1 - 1) // tw + 1; of = val(324, r * por + a, b - a); by = val(325, r * por + a, b - a)
    tareas += [(r, a + i, o, l) for i, (o, l) in enumerate(zip(of, by)) if l]
def tes(q):
    r, c, o, l = q; b = np.frombuffer(zlib.decompress(lee(o, l)), np.uint8)
    if pred == 3:
        b = np.cumsum(b.reshape(th, tw * 4), axis=1, dtype=np.uint8).reshape(th, 4, tw); z = b.transpose(0, 2, 1).copy().view('>f4')[:, :, 0].astype(np.float32)
    elif pred == 2: z = np.cumsum(b.view(e + 'u4').reshape(th, tw), axis=1, dtype=np.uint32).view(np.float32)
    else: z = b.view(e + 'f4').reshape(th, tw).astype(np.float32)
    return r * th - f0, c * tw - c0, z
with ThreadPoolExecutor(4) as ex:
    for f, c, z in ex.map(tes, tareas):
        a, b = max(f, 0), max(c, 0); q = z[a - f:min(A.shape[0], f + th) - f, b - c:min(A.shape[1], c + tw) - c]; A[a:a + q.shape[0], b:b + q.shape[1]] = q
A[(A < -500) | (A > 5000)] = np.nan
np.savez_compressed(sal + '.tmp~.npz', z=A, x0=ox + c0 * sx, y0=oy - f0 * sy, paso=sx); os.replace(sal + '.tmp~.npz', sal)
print(f'{os.path.basename(url)}\n   {A.shape} a {sx} m · bajados {bajado[0]/1e6:.1f} MB · con dato {np.isfinite(A).mean():.0%} · alturas {np.nanmin(A) if np.isfinite(A).any() else None}…{np.nanmax(A) if np.isfinite(A).any() else None}')
