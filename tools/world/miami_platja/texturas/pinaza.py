#!/usr/bin/env python3
"""Pinaza que arrastró el agua en el barrio (mp_pinaza): calca original, hecha por cálculo, aguja a aguja. Va plana sobre la goma y la losa.

    python3 -P tools/world/miami_platja/texturas/pinaza.py      escribe mp_pinaza/albedo.webp y su ficha en materials.mas.2.json
      MP_TEX_SALIDA=<borrador>/assets/env/textures

Atlas de 1536 × 1024 px a 700 px/m. El alfa es la cobertura: una aguja mide un píxel de ancho, así que de lejos se funde en una mancha
suave en vez de parpadear. Las celdas (CELDAS: u0, v0, u1, v1, largo y ancho en metros) las usa lvl_costa/ja_plaza.py:
  veta_a, veta_b   cordón que deja el agua al retirarse: agujas tendidas a lo largo, más espeso en el centro, cabos deshechos
  rincon           amontonada contra un canto: espesa en v = 1 y abierta hacia v = 0
  suelta           cuatro agujas desperdigadas
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

W, H, PPM, S = 1536, 1024, 700, 3
FILAS = {'veta_a': (0, 0, 1536, 392), 'veta_b': (0, 392, 1536, 392), 'rincon': (0, 784, 768, 240), 'suelta': (768, 784, 768, 240)}
CELDAS = {k: (x / W, 1 - (y + h) / H, (x + w) / W, 1 - y / H, w / PPM, h / PPM) for k, (x, y, w, h) in FILAS.items()}
FICHA = dict(tile=1, surface='dirt', tint=True, rough=0.86, normal=1.0, like='decals', avg=[0.20, 0.13, 0.07], avgRough=0.86, avgMetal=0, maps=['albedo'], files=dict(albedo='albedo.webp'),
             alpha=True, src='propio', res=1536, fase2=True)


def ruido1(rng, n, paso):
    k = rng.normal(0, 1, int(n / paso) + 3)
    x = np.arange(n) / paso
    i = x.astype(int)
    t = x - i
    t = t * t * (3 - 2 * t)
    return k[i] * (1 - t) + k[i + 1] * t


def dibuja():
    rng = np.random.default_rng(2114)
    col, al = Image.new('RGB', (W * S, H * S), (104, 78, 50)), Image.new('L', (W * S, H * S), 0)
    dc, da = ImageDraw.Draw(col), ImageDraw.Draw(al)
    limo = np.zeros((H, W), np.float32)
    TONOS = [(180, 138, 90), (158, 116, 72), (198, 162, 112), (138, 102, 66), (124, 96, 68), (186, 150, 104), (152, 126, 90), (104, 80, 56), (148, 142, 92)]
    px = PPM * S / 1000                                                # píxeles por milímetro

    def aguja(x, y, a, largo, luz, caja):
        """Pareja de agujas unidas por la vaina; algo curvas. Lo que se sale de la celda no se pinta."""
        x0, y0, w, h = (v * S for v in caja)
        t = TONOS[rng.integers(len(TONOS))]
        c = tuple(int(min(255, v * luz)) for v in t)
        ab = rng.uniform(.02, .30) if rng.random() < .8 else 0
        for s in ((-1, 1) if ab else (1,)):
            g, k, l_ = a + s * ab / 2, rng.normal(0, .5), largo * px * rng.uniform(.88, 1.06)
            P = [(x, y)]
            for _ in range(6):
                g += k / 6
                P.append((P[-1][0] + math.cos(g) * l_ / 6, P[-1][1] + math.sin(g) * l_ / 6))
            if any(not (x0 + 5 < p[0] < x0 + w - 5 and y0 + 5 < p[1] < y0 + h - 5) for p in P):
                continue
            g_ = max(2, round(1.45 * px * rng.uniform(.8, 1.2)))
            dc.line([(p[0] + .6 * px, p[1] + .7 * px) for p in P], fill=tuple(int(v * .36) for v in c), width=g_ + 1)     # su sombra, en la de abajo
            dc.line(P, fill=c, width=g_)
            da.line(P, fill=255, width=g_)
        if ab and x0 + 9 < x < x0 + w - 9 and y0 + 9 < y < y0 + h - 9:
            e = (x + math.cos(a) * 5 * px, y + math.sin(a) * 5 * px)
            for d, f in ((dc, (78, 52, 34)), (da, 255)):
                d.line([(x, y), e], fill=f, width=max(3, round(1.9 * px)))

    def resto(x, y, r, caja):
        """Escama de piña, trocito de corteza o de ramilla."""
        x0, y0, w, h = (v * S for v in caja)
        if not (x0 + r < x < x0 + w - r and y0 + r < y < y0 + h - r):
            return
        n, g, e = rng.integers(5, 9), rng.uniform(0, 6.28), rng.uniform(.35, .8)
        P = [(x + r * rng.uniform(.7, 1) * (math.cos(t) * math.cos(g) - e * math.sin(t) * math.sin(g)), y + r * rng.uniform(.7, 1) * (math.cos(t) * math.sin(g) + e * math.sin(t) * math.cos(g))) for t in np.arange(n) * 2 * math.pi / n]
        t = ((92, 62, 42), (122, 88, 62), (74, 54, 42), (150, 116, 84))[rng.integers(4)]
        dc.polygon([(a + 1.2 * px, b + 1.4 * px) for a, b in P], fill=tuple(int(v * .35) for v in t))
        dc.polygon(P, fill=t)
        da.polygon(P, fill=255)

    for nombre, caja in FILAS.items():
        x0, y0, w, h = caja
        cx, cy = (x0 + w / 2) * S, (y0 + h / 2) * S
        xs = np.arange(w)
        if nombre.startswith('veta'):
            eje = h * (.5 + .055 * ruido1(rng, w, 420) + .025 * ruido1(rng, w, 110))
            grosor = h * .125 * np.clip(1 + .55 * ruido1(rng, w, 130), .30, 1.9)
            cabo = np.clip(np.minimum(xs, w - 1 - xs) / (w * .24), 0, 1) ** .9
            n = 7000
            for i in range(n):
                luz = .50 + .64 * (i / n) * rng.uniform(.8, 1.15)
                k = int(rng.integers(w))
                if rng.random() > cabo[k] * np.clip(grosor[k] / (h * .125), .3, 1.3):
                    continue
                abierta = rng.random() < .13                            # unas cuantas, sueltas lejos del cordón
                y = eje[k] + rng.normal(0, 1) * grosor[k] * (2.2 if abierta else 1)
                pend = math.atan2(float(eje[min(w - 1, k + 12)] - eje[max(0, k - 12)]), 24)
                a = pend + rng.normal(0, .95 if abierta else .55) + (math.pi if rng.random() < .5 else 0)
                aguja((x0 + k) * S, (y0 + y) * S, a, rng.uniform(52, 92), luz, caja)
            for _ in range(60):
                k = int(rng.integers(w * .08, w * .92))
                resto((x0 + k) * S, (y0 + eje[k] + rng.normal(0, 1) * grosor[k]) * S, rng.uniform(1.5, 6.5) * px, caja)
            yy = np.arange(h)[:, None]
            g = np.exp(-((yy - eje[None] - h * .01) / (grosor[None] * 1.25 + 6)) ** 2) * cabo[None]
            limo[y0:y0 + h, x0:x0 + w] = np.clip(g * 1.35, 0, 1)
        elif nombre == 'rincon':
            esp = h * .27 * np.clip(1 + .5 * ruido1(rng, w, 90), .35, 1.9)
            cabo = np.clip(np.minimum(xs, w - 1 - xs) / (w * .22), 0, 1) ** .8
            n = 3000
            for i in range(n):
                k = int(rng.integers(w))
                if rng.random() > cabo[k]:
                    continue
                y = abs(rng.normal(0, 1)) * esp[k] + 3                   # v = 1 es la fila de arriba: el canto
                a = rng.normal(0, .62) + (math.pi if rng.random() < .5 else 0)
                aguja((x0 + k) * S, (y0 + y) * S, a, rng.uniform(48, 88), .50 + .64 * (i / n) * rng.uniform(.8, 1.15), caja)
            for _ in range(34):
                k = int(rng.integers(w * .1, w * .9))
                resto((x0 + k) * S, (y0 + 5 + abs(rng.normal(0, .8)) * esp[k]) * S, rng.uniform(1.5, 6) * px, caja)
            yy = np.arange(h)[:, None]
            limo[y0:y0 + h, x0:x0 + w] = np.clip(np.exp(-(yy / (esp[None] * 1.1 + 5)) ** 2) * cabo[None] * 1.35, 0, 1)
        else:
            for i in range(330):
                r, a = (rng.random() ** .8) * .47, rng.uniform(0, 6.283)
                aguja(cx + w * S * r * math.cos(a), cy + h * S * r * math.sin(a), rng.uniform(0, 6.283), rng.uniform(50, 92), rng.uniform(.72, 1.12), caja)
            for _ in range(16):
                r, a = math.sqrt(rng.random()) * .42, rng.uniform(0, 6.283)
                resto(cx + w * S * r * math.cos(a), cy + h * S * r * math.sin(a), rng.uniform(1.2, 5) * px, caja)
    c = np.asarray(col.resize((W, H), Image.BOX), np.float32) / 255
    a = np.asarray(al.resize((W, H), Image.BOX), np.float32) / 255
    # limo fino que queda entre las agujas: a rodales, del color de la tierra mojada
    gr = np.random.default_rng(7)
    f = np.fft.rfftfreq(W)[None, :] ** 2 + np.fft.fftfreq(H)[:, None] ** 2
    man = np.zeros((H, W))
    for p, k in ((90, 1.0), (30, .7), (7, .55), (2.5, .5)):
        n = np.fft.irfft2(np.fft.rfft2(gr.standard_normal((H, W))) * np.exp(-f * (p * 2.4) ** 2), s=(H, W))
        man += n / n.std() * k
    man = np.clip(.5 + .38 * man / man.std(), 0, 1)
    l_ = np.clip(limo * (.55 + .75 * man), 0, .95)
    borde = np.ones((H, W))                                            # nada toca el borde de la celda, salvo el canto del rincón
    for n, (x0, y0, w, h) in FILAS.items():
        X, Y = np.meshgrid(np.arange(w), np.arange(h))
        d = np.minimum(np.minimum(X, w - 1 - X), h - 1 - Y)
        if n != 'rincon':
            d = np.minimum(d, Y)
        borde[y0:y0 + h, x0:x0 + w] = np.clip(d / 9, 0, 1)
    l_ *= borde
    tierra = np.array((112, 86, 60), np.float32) / 255 * (.66 + .62 * man[..., None])
    A = a + l_ * (1 - a)
    C = np.where(A[..., None] > 1e-3, (c * a[..., None] + tierra * (l_ * (1 - a))[..., None]) / np.maximum(A, 1e-3)[..., None], tierra)
    return np.concatenate([C, A[..., None]], -1)


if __name__ == '__main__':
    sal = os.environ.get('MP_TEX_SALIDA') or sys.exit(__doc__)
    d = os.path.join(sal, 'mp_pinaza')
    os.makedirs(d, exist_ok=True)
    im = dibuja()
    f = os.path.join(d, 'albedo.webp')
    Image.fromarray((np.clip(im, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(f + '.tmp~', 'WEBP', quality=84, method=6, exact=True)
    os.replace(f + '.tmp~', f)
    m = os.path.join(sal, 'materials.mas.2.json')
    j = json.load(open(m)) if os.path.exists(m) else {}
    lin = np.where(im[..., :3] <= .04045, im[..., :3] / 12.92, ((im[..., :3] + .055) / 1.055) ** 2.4)
    avg = (lin * im[..., 3:]).sum((0, 1)) / im[..., 3].sum()
    j['mp_pinaza'] = dict(FICHA, avg=[round(float(v), 4) for v in avg])
    with open(m + '.tmp~', 'w') as h:
        json.dump(j, h, indent=1, ensure_ascii=False)
    os.replace(m + '.tmp~', m)
    print('mp_pinaza', os.path.getsize(f) // 1024, 'KB, cobertura media', round(float(im[..., 3].mean()), 3), 'color', np.round(avg, 3))
