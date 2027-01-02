#!/usr/bin/env python3
"""mar.py: lo que la ortofoto del ICGC (25 cm, 2025, CC BY 4.0) dice del mar de las calas, ya derivado: por dónde va la orilla y dónde hay pradera de fanerógamas.
Ni un píxel de la foto entra en el juego: sale una línea y un campo suave cuyo cero es el borde de las manchas. Lo lee lvl_costa/cl_mar.py.
  python3 tools/world/miami_platja/calas/mar.py            → derived/mp_calas_mar.npz
  orilla (n,)     x de la orilla cada 4 m desde z0 (NaN donde no llega la foto)
  pradera (h, w)  int8, en centésimas: > 0 dentro de la mancha; 2 m por casilla desde (x0, z0)
"""
import glob
import math
import os

import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
FUENTES = os.path.join(AQUI, '..')
CENTRO, GIRO, M = (327463.0, 4542290.0), math.radians(127.0), 2.0
X0, Z0, X1, Z1 = -60.0, -900.0, 420.0, 1000.0


def foto():
    """Media de cada casilla de 2 m, en ejes de juego (NaN sin foto)."""
    Image.MAX_IMAGE_PIXELS = None
    f = 2                                                    # submuestras por lado, además de la reducción a 1 m
    X, Z = np.meshgrid(X0 + (np.arange(int((X1 - X0) / M) * f) + .5) * M / f, Z0 + (np.arange(int((Z1 - Z0) / M) * f) + .5) * M / f)
    E = CENTRO[0] + X * math.sin(GIRO) + Z * math.cos(GIRO)
    n = CENTRO[1] + X * math.cos(GIRO) - Z * math.sin(GIRO)
    o = np.full(X.shape + (3,), np.nan, np.float32)
    for p in glob.glob(os.path.join(FUENTES, 'raw', 'icgc', 'orto', '*.jpg')):
        e0, n0 = (int(q) for q in p[:-4].split('_')[-2:])
        im = Image.open(p)
        lado = im.width * .25
        k = (E >= e0) & (E < e0 + lado) & (n >= n0) & (n < n0 + lado)
        if not k.any():
            continue
        a = np.asarray(im.convert('RGB').reduce(4), np.float32)
        r, c = np.clip((n0 + lado - n[k]).astype(int), 0, a.shape[0] - 1), np.clip((E[k] - e0).astype(int), 0, a.shape[1] - 1)
        o[k] = a[r, c]
    o[(o.sum(-1) < 6) | (o.sum(-1) > 759)] = np.nan              # fuera del vuelo: negro o blanco
    return np.nanmean(o.reshape(X.shape[0] // f, f, X.shape[1] // f, f, 3), axis=(1, 3))


def gauss(a, s, ejes=(0, 1)):
    """Media gaussiana de s casillas, con los bordes repetidos."""
    r = int(3 * s + 1)
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    for e in ejes:
        p = np.pad(a, [(r, r) if i == e else (0, 0) for i in range(a.ndim)], mode='edge')
        a = sum(w * np.take(p, np.arange(i, i + a.shape[e]), e) for i, w in enumerate(k))
    return a


def suave(a, s):
    m = np.isfinite(a)
    return gauss(np.where(m, a, 0), s) / np.maximum(gauss(m.astype(np.float32), s), 1e-3)


def sin_motas(d, casillas):
    """Fuera las manchas de menos de esas casillas."""
    et = np.where(d > 0, np.arange(d.size).reshape(d.shape) + 1, 0)
    while True:                                                    # cada casilla toma el número mayor de su mancha
        p = np.pad(et, 1)
        n = np.where(et > 0, np.maximum.reduce([et, p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]), 0)
        if (n == et).all():
            break
        et = n
    tam = np.bincount(et.ravel())
    return np.where((d > 0) & (tam[et] < casillas), -.05, d)


def main():
    F = foto()
    R, G, B = (suave(F[..., i], 1.0) for i in range(3))
    hay = np.isfinite(F[..., 0])
    agua = hay & (R < B + 10) & (R < G + 8) & (G < 150)
    # orilla: desde mar adentro hacia tierra, la primera casilla que deja de ser agua durante 8 m (un barco o una mancha no la cortan)
    nz, nx = agua.shape
    o = np.full(nz, np.nan)
    for j in range(nz):
        if hay[j, nx // 2:].mean() < .5 or not agua[j, nx // 2:].any():
            continue
        t = np.convolve(~agua[j], np.ones(4), 'valid') == 4       # 8 m seguidos de no agua que empiezan en i
        i = np.nonzero(t & hay[j, :len(t)])[0]
        if len(i):
            o[j] = X0 + (i.max() + 4) * M
    ok = np.isfinite(o)
    v = np.interp(np.arange(nz), np.nonzero(ok)[0], o[ok])
    v = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(v, 4, mode='edge'), 9), -1)
    v = gauss(v, 1.5, (0,))
    v[~ok] = np.nan
    # pradera: más oscura que el agua de alrededor a la misma distancia de la orilla
    L = .35 * R + .65 * G
    lej = np.arange(nx)[None] * M + X0 - np.where(np.isfinite(v), v, 1e6)[:, None]       # metros mar adentro
    mar = hay & agua & (lej > 14)
    L2 = np.where(mar, L, np.nan)
    L2 = suave(L2, 1.2)
    ref = np.full(L.shape, np.nan)
    for a in range(14, 480, 4):                                    # mediana por franjas de 4 m mar adentro y 240 m de costa
        k = mar & (lej >= a - 6) & (lej < a + 10)
        for j0 in range(0, nz, 20):
            s = (slice(max(0, j0 - 60), j0 + 80))
            q = L2[s][k[s]]
            if len(q) > 60:
                m = (lej >= a) & (lej < a + 4)
                m[:j0] = m[j0 + 20:] = False
                ref[m] = np.percentile(q, 62)
    ref = suave(ref, 4)
    c = np.where(mar & np.isfinite(ref), (ref - L2) / np.maximum(ref, 1), -1)
    c = np.where(np.isfinite(c), c, -1)
    d = sin_motas(gauss(np.clip((c - .085) * 6, -1, 1), 1.0), 12)     # las de menos de 50 m² son brillos
    d = np.where(lej > 330, np.minimum(d, -.3), d)
    np.savez_compressed(os.path.join(FUENTES, 'derived', 'mp_calas_mar.npz'), orilla=v[::2].astype(np.float32), pradera=np.clip(d * 100, -100, 100).astype(np.int8), x0=X0, z0=Z0, paso=M)
    print('pradera', round(float((d > 0).sum() * M * M)), 'm²; orilla', np.nanmin(v), np.nanmax(v))
    return F, v, d


if __name__ == '__main__':
    import sys
    F, v, d = main()
    if len(sys.argv) > 1:                                              # comprobación a ojo
        im = np.nan_to_num(F).astype(np.uint8)
        q = np.pad(d > 0, 1)
        b = (d > 0) & ~(q[:-2, 1:-1] & q[2:, 1:-1] & q[1:-1, :-2] & q[1:-1, 2:])
        im[b] = (255, 60, 60)
        for j, x in enumerate(v):
            if np.isfinite(x):
                im[j, int(np.clip((x - X0) / M, 0, im.shape[1] - 1))] = (255, 255, 0)
        Image.fromarray(im[250:900]).save(sys.argv[1])
