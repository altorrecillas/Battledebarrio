#!/usr/bin/env python3
"""Dibuja el atlas mp_feria (letreros, mostradores pintados y género de la feria). Original, por cálculo; sin descargas.
    nice -n 10 python3 -P tools/world/miami_platja/texturas/feria_dibujo.py [--salida carpeta] [--ver hoja.png]
Deja en el borrador del corte mp_feria/albedo.webp y materials.mas.zfase2_feria.json."""
import io
import json
import math
import os
import random
import sys
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(AQUI, '..', '..')]
from feria_celdas import FERIA, LLETRES  # noqa: E402
from lienzo import TALLER  # noqa: E402

SAL = sys.argv[sys.argv.index('--salida') + 1] if '--salida' in sys.argv else os.path.join(TALLER, 'borrador', 'assets', 'env', 'textures')
_U = '/usr/share/fonts/opentype/urw-base35/'
FUENTE = {'gotica': _U + 'URWGothic-Demi.otf', 'libro': _U + 'URWBookman-DemiItalic.otf', 'romana': _U + 'C059-Bold.otf', 'mano': _U + 'Z003-MediumItalic.otf', 'estrecha': _U + 'NimbusSansNarrow-Bold.otf'}
S = 3
ROJO, CREMA, AZUL, ORO, VERDE, TEJA, VINO, MAR = '#a8322a', '#efe2c4', '#24506f', '#d9a83a', '#3f7050', '#b9632f', '#6d2238', '#2f7f86'
DULCE = ('#d8463c', '#f0b93a', '#6faa4c', '#e77ba0', '#f07f35', '#7a4fa0', '#efe6d0', '#4a96b8', '#6a3a22', '#c42a4b')
PIEL = ('#8a5a36', '#c79a62', '#e9dcc4', '#5d4433', '#d98fa5', '#7f9fb5', '#e0b04a', '#9a9a98')


def rgb(c):
    c = c.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def tono(c, k):
    return tuple(int(max(0, min(255, v * k))) for v in (rgb(c) if isinstance(c, str) else c))


def mez(a, c, t):
    a, c = rgb(a) if isinstance(a, str) else a, rgb(c) if isinstance(c, str) else c
    return tuple(int(x + (y - x) * t) for x, y in zip(a, c))


def lien(n, fondo):
    w, h, _ = FERIA.celdas[n]
    im = Image.new('RGB', (w * S, h * S), fondo)
    return im, ImageDraw.Draw(im), w * S, h * S, random.Random(zlib.crc32(n.encode()))


def texto(im, x, y, t, f, px, col, ancho=None, sombra=None, dx=.05, borde=None):
    """Renglón centrado y ajustado al ancho, con su sombra pintada (volumen de rotulista)."""
    d = ImageDraw.Draw(im)
    q = ImageFont.truetype(FUENTE[f], int(px))
    if ancho and d.textlength(t, font=q) > ancho:
        q = ImageFont.truetype(FUENTE[f], int(px * ancho / d.textlength(t, font=q)))
    e = max(1, int(px * dx))
    if sombra:
        for k in range(e, 0, -1):
            d.text((x + k, y + k), t, font=q, fill=sombra, anchor='mm')
    if borde:
        d.text((x, y), t, font=q, fill=col, anchor='mm', stroke_width=max(1, int(px * .035)), stroke_fill=borde)
    d.text((x, y), t, font=q, fill=col, anchor='mm')


def estrella(d, x, y, R, col, n=5, r=.42, g=-math.pi / 2):
    d.polygon([(x + (R if k % 2 == 0 else R * r) * math.cos(g + math.pi * k / n), y + (R if k % 2 == 0 else R * r) * math.sin(g + math.pi * k / n)) for k in range(2 * n)], fill=col)


def rayos(im, x, y, a, b, n=24, g=0.0):
    d = ImageDraw.Draw(im)
    R = im.width + im.height
    d.rectangle([0, 0, *im.size], fill=a)
    for k in range(n):
        t0, t1 = g + math.tau * k / n, g + math.tau * (k + .5) / n
        d.polygon([(x, y), (x + R * math.cos(t0), y + R * math.sin(t0)), (x + R * math.cos(t1), y + R * math.sin(t1))], fill=b)


def voluta(d, x, y, R, col, an, s=1, v=1):
    """Roleo de fileteado: una espiral que se abre con su hoja."""
    P = [(x + s * R * (1 - t * .8) * math.cos(t * 5.2), y + v * R * (1 - t * .8) * math.sin(t * 5.2)) for t in np.linspace(0, 1, 40)]
    for (p, q), t in zip(zip(P, P[1:]), np.linspace(1, .35, 40)):
        d.line([p, q], fill=col, width=max(1, int(an * t)))
        d.ellipse([q[0] - an * t / 2, q[1] - an * t / 2, q[0] + an * t / 2, q[1] + an * t / 2], fill=col)


def gasta(im, r, k=.10, cantos=.35):
    """Pintura vieja al aire libre: aguas de color, desconchones pequeños por los cantos y polvo abajo."""
    W, H = im.size
    a = np.asarray(im, np.float32)
    g = np.random.default_rng(r.randrange(1 << 30))
    n = np.asarray(Image.fromarray((g.random((9, 17)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255 - .5
    f = np.asarray(Image.fromarray((g.random((H // 5 + 1, W // 5 + 1)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
    y, x = np.mgrid[0:H, 0:W]
    borde = np.exp(-np.minimum(np.minimum(x, W - x), np.minimum(y, H - y)) / (.03 * H))
    m = (f + cantos * borde > 1.02)[..., None]
    a = a * (1 + 2 * k * n)[..., None] * (1 - .14 * (y / H) ** 4)[..., None]
    return Image.fromarray(np.clip(np.where(m, a * .55 + np.array([128, 112, 92]) * .45, a), 0, 255).astype(np.uint8))


def sombra_v(im, a=1.0, b=.62):
    H = im.height
    q = np.asarray(im, np.float32) * np.linspace(a, b, H)[:, None, None]
    return Image.fromarray(np.clip(q, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------------------------------------ letreros
def letreros():
    O, A = {}, {}
    for j, (k, (t, fondo, letra, som)) in enumerate(LLETRES.items()):
        n = 'l_' + k
        im, d, W, H, r = lien(n, fondo)
        if j % 3 == 1:
            rayos(im, W / 2, H * 1.2, fondo, mez(fondo, letra, .13), 44)
            d = ImageDraw.Draw(im)
        m = int(H * .055)
        d.rectangle([m, m, W - m, H - m], outline=letra, width=max(2, int(H * .028)))
        d.rectangle([m * 1.9, m * 1.9, W - m * 1.9, H - m * 1.9], outline=mez(fondo, letra, .55), width=max(1, int(H * .012)))
        x0 = W * .13
        for s in (-1, 1):
            x = W / 2 + s * (W / 2 - x0 * .60)
            if j % 3 == 2:
                estrella(d, x, H * .5, H * .25, letra)
                estrella(d, x - s * H * .36, H * .30, H * .10, mez(fondo, letra, .7))
                estrella(d, x - s * H * .36, H * .70, H * .10, mez(fondo, letra, .7))
            else:
                voluta(d, x, H * .36, H * .19, mez(fondo, letra, .85), H * .055, s, 1)
                voluta(d, x, H * .66, H * .15, mez(fondo, letra, .85), H * .045, s, -1)
        an = im.copy()
        texto(im, W / 2, H * .515, t, ('romana', 'libro', 'gotica')[j % 3], H * .60, letra, W - 2 * x0 * 1.05, som, .07)
        dif = np.abs(np.asarray(im, np.float32) - np.asarray(an, np.float32)).sum(2) > 40
        cerca = np.abs(np.asarray(im, np.float32) - np.array(rgb(letra))).sum(2) < 60
        A[n] = Image.fromarray(np.where(cerca, 255, np.where(dif, 30, 46)).astype(np.uint8))
        O[n] = gasta(im, r, .07, .22)
    im, d, W, H, r = lien('taquilla', '#8c1f1c')
    d.rectangle([H * .08, H * .08, W - H * .08, H * .92], outline='#ffe08a', width=S * 2)
    texto(im, W / 2, H * .52, 'TAQUILLA', 'romana', H * .62, '#ffe08a', W * .84, '#3f0b0a', .07)
    A['taquilla'] = Image.fromarray(np.where(np.abs(np.asarray(im, np.float32) - np.array(rgb('#ffe08a'))).sum(2) < 60, 255, 46).astype(np.uint8))
    O['taquilla'] = im
    return O, A


# ------------------------------------------------------------------------------------------------ mostradores, murales y noria
def pintura():
    O, A = {}, {}
    for n, (f, a, b_) in enumerate(((VINO, ORO, CREMA), (CREMA, ROJO, AZUL), (AZUL, CREMA, ORO), (VERDE, ORO, CREMA))):
        k = f'plafo_{n}'
        im, d, W, H, r = lien(k, f)
        for i in range(2):                                                          # dos cuarterones por paño
            x0, x1 = W * (i * .5 + .03), W * (i * .5 + .47)
            y0, y1 = H * .09, H * .90
            d.rectangle([x0, y0, x1, y1], fill=tono(f, .90 if n != 1 else .95), outline=tono(f, .55), width=S)
            d.line([x0, y1, x1, y1], fill=mez(f, '#ffffff', .30), width=S)
            d.line([x1, y0, x1, y1], fill=mez(f, '#ffffff', .30), width=S)
            c = 6 * S
            d.rectangle([x0 + c, y0 + c, x1 - c, y1 - c], outline=a, width=int(1.7 * S))
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            if n in (0, 3):
                d.polygon([(x, y - H * .27), (x + W * .15, y), (x, y + H * .27), (x - W * .15, y)], outline=b_, fill=tono(f, .72), width=S * 2)
                estrella(d, x, y, H * .17, a)
            elif n == 1:
                rr = H * .24
                for q in range(16):
                    t0 = 360 * q / 16
                    d.pieslice([x - rr, y - rr, x + rr, y + rr], t0, t0 + 360 / 16, fill=a if q % 2 else b_)
                d.ellipse([x - rr * .35, y - rr * .35, x + rr * .35, y + rr * .35], fill=ORO)
            else:
                for s in (-1, 1):
                    voluta(d, x + s * W * .085, y, H * .17, a, H * .045, s, 1)
                    voluta(d, x + s * W * .085, y, H * .10, b_, H * .03, -s, -1)
                estrella(d, x, y - H * .02, H * .09, b_, 4, .3)
            for sx in (x0 + c * 1.9, x1 - c * 1.9):
                for sy in (y0 + c * 1.9, y1 - c * 1.9):
                    d.ellipse([sx - S * 2.2, sy - S * 2.2, sx + S * 2.2, sy + S * 2.2], fill=b_)
        O[k] = gasta(im, r, .10, .30)
    for k, (f, a, b_, t1, t2) in dict(mural_a=(ROJO, '#c4483a', CREMA, 'ATRACCIONS', 'fira i festa major'), mural_b=(CREMA, '#e3cd9c', AZUL, 'LA RODA', 'la noria de la verbena'),
                                      mural_c=('#2c4d63', '#355a72', ORO, 'XURROS', 'patates · xocolata · bunyols')).items():
        im, d, W, H, r = lien(k, f)
        rayos(im, W * .5, H * 1.15, f, a, 40)
        d = ImageDraw.Draw(im)
        d.rectangle([H * .05, H * .05, W - H * .05, H * .95], outline=b_, width=int(H * .018))
        for s in (-1, 1):
            voluta(d, W / 2 + s * W * .40, H * .74, H * .12, b_, H * .03, s, 1)
            estrella(d, W / 2 + s * W * .425, H * .26, H * .085, b_)
        texto(im, W / 2, H * .43, t1, 'romana', H * .43, b_, W * .74, tono(f, .45), .07)
        texto(im, W / 2, H * .77, t2, 'libro', H * .15, b_, W * .62)
        O[k] = gasta(im, r, .12, .40)
    im, d, W, H, r = lien('cabina', CREMA)
    d.rectangle([0, H * .06, W, H * .13], fill=ROJO)
    d.rectangle([0, H * .84, W, H * .93], fill=ROJO)
    for q in range(4):
        x = W * (q + .5) / 4
        d.polygon([(x, H * .22), (x + W * .09, H * .48), (x, H * .74), (x - W * .09, H * .48)], fill=(AZUL, ORO)[q % 2])
        estrella(d, x, H * .48, H * .085, CREMA)
    O['cabina'] = gasta(im, r, .06, .2)
    im, d, W, H, r = lien('sol', ROJO)
    rayos(im, W / 2, H / 2, ROJO, ORO, 16)
    d = ImageDraw.Draw(im)
    for q, c in ((.40, AZUL), (.35, CREMA), (.31, AZUL)):
        d.ellipse([W * (.5 - q), H * (.5 - q), W * (.5 + q), H * (.5 + q)], fill=c)
    estrella(d, W / 2, H / 2, W * .27, ORO, 8, .55)
    estrella(d, W / 2, H / 2, W * .16, CREMA, 5)
    O['sol'] = im
    A['sol'] = Image.fromarray(np.where(np.asarray(im.convert('L')) > 140, 200, 60).astype(np.uint8))
    return O, A


# ------------------------------------------------------------------------------------------------ género
def oso(im, x, y, h, c, r, gorro=False):
    """Muñeco de peluche sentado, de frente: h, alto en píxeles."""
    d = ImageDraw.Draw(im)
    osc, cla = tono(c, .62), mez(c, '#fff4e0', .55)
    E = lambda cx, cy, a, b_, col: d.ellipse([x + (cx - a) * h, y + (cy - b_) * h, x + (cx + a) * h, y + (cy + b_) * h], fill=col)  # noqa: E731
    E(0, .97, .36, .05, tono('#201812', 1))
    for s in (-1, 1):
        E(s * .235, .84, .135, .13, tono(c, .84))
        E(s * .235, .85, .085, .085, cla)
        E(s * .27, .56, .085, .17, tono(c, .80))
        E(s * .185, .075, .095, .095, tono(c, .86))
        E(s * .185, .080, .055, .055, cla)
    E(0, .66, .245, .27, c)
    E(0, .69, .16, .19, cla)
    E(0, .275, .235, .215, c)
    E(-.04, .22, .13, .09, mez(c, '#ffffff', .16))
    E(0, .345, .105, .080, cla)
    E(0, .312, .036, .026, '#1a1210')
    for s in (-1, 1):
        E(s * .092, .235, .025, .029, '#120d0b')
        E(s * .092 - .008, .226, .008, .009, '#f4f0ea')
    d.arc([x - .05 * h, y + .31 * h, x + .05 * h, y + .385 * h], 20, 160, fill=osc, width=max(1, int(h * .012)))
    if gorro:
        E(0, .475, .17, .035, r.choice((ROJO, AZUL, ORO)))
        for s in (-1, 1):
            d.polygon([(x, y + .475 * h), (x + s * .11 * h, y + .43 * h), (x + s * .11 * h, y + .54 * h)], fill=r.choice((ROJO, AZUL, ORO)))


def genero():
    O, A = {}, {}
    # cubetas de golosinas, vistas de frente y algo desde arriba
    im, d, W, H, r = lien('g_dolcos', '#6d6a64')
    n, m = 6, 2
    for j in range(m):
        for i in range(n):
            x0, y0, x1, y1 = W * i / n + 2 * S, H * j / m + 2 * S, W * (i + 1) / n - 2 * S, H * (j + 1) / m - 3 * S
            d.rectangle([x0 - S, y0 - S, x1 + S, y1 + 2 * S], fill='#dcd9d0')
            d.rectangle([x0, y0, x1, y1], fill='#3a241c')
            c, tipo = r.sample(DULCE, 2), (i + j * 3) % 5
            for q in range(260 if tipo != 3 else 34):
                t = q / (260 if tipo != 3 else 34)
                x, y = r.uniform(x0, x1), y0 + (y1 - y0) * (t ** .9)
                R = W * .0072 * r.uniform(.85, 1.2)
                k = mez(r.choice(c), '#000000', .30 * (1 - t) * r.random())
                if tipo == 0:
                    d.ellipse([x - R, y - R * .85, x + R, y + R * .85], fill=k)
                    d.ellipse([x - R * .5, y - R * .55, x, y - R * .15], fill=mez(k, '#ffffff', .55))
                elif tipo == 1:
                    g = r.uniform(0, 3.1)
                    d.line([x - 2.2 * R * math.cos(g), y - 1.6 * R * math.sin(g), x + 2.2 * R * math.cos(g), y + 1.6 * R * math.sin(g)], fill=k, width=int(R * 1.2))
                    d.line([x - 2.0 * R * math.cos(g), y - 1.6 * R * math.sin(g) - R * .3, x + 2.0 * R * math.cos(g), y + 1.6 * R * math.sin(g) - R * .3], fill=mez(k, '#ffffff', .40), width=max(1, int(R * .3)))
                elif tipo == 2:
                    d.rounded_rectangle([x - R * 1.3, y - R, x + R * 1.3, y + R], R * .4, fill=k)
                    d.rectangle([x - R * 1.3, y - R * .2, x + R * 1.3, y + R * .25], fill=mez(k, '#fff6e2', .75))
                elif tipo == 3:
                    R *= 3.0
                    for z in range(6, 0, -1):
                        d.ellipse([x - R * z / 6, y - R * z / 6, x + R * z / 6, y + R * z / 6], fill=c[z % 2])
                else:
                    d.arc([x - 1.5 * R, y - 1.5 * R, x + 1.5 * R, y + 1.5 * R], 200, 480, fill=k, width=int(R * .9))
            d.rectangle([(x0 + x1) / 2 - W * .032, y1 - H * .085, (x0 + x1) / 2 + W * .032, y1 + S], fill='#f6f0dc')
            texto(im, (x0 + x1) / 2, y1 - H * .038, r.choice(('1 €', '1,20', '0,90', '1,50')), 'estrecha', H * .068, '#a8322a')
    O['g_dolcos'] = im
    # bolsas de algodón de azúcar y de palomitas colgadas
    im, d, W, H, r = lien('g_bosses', '#3b2f2b')
    for j in range(2):
        d.rectangle([0, H * (.5 * j + .015), W, H * (.5 * j + .035)], fill='#a9a7a0')
        for i in range(9):
            x, y0, y1, w = W * (i + .5 + .5 * (j % 2) * 0) / 9 + r.uniform(-2, 2) * S, H * (.5 * j + .05), H * (.5 * j + .49), W * .048
            c = ('#ec9db9', '#9fcfe4', '#f3e6c0', '#ec9db9', '#cfe39a')[(i + j * 2) % 5]
            d.rounded_rectangle([x - w, y0, x + w, y1], w * .35, fill=tono(c, .80))
            for q in range(60):
                a, b_, R = x + r.uniform(-.75, .75) * w, r.uniform(y0 + H * .07, y1 - H * .03), w * r.uniform(.16, .36)
                d.ellipse([a - R, b_ - R, a + R, b_ + R], fill=tono(c, r.uniform(.82, 1.06)))
            d.polygon([(x - w * .5, y0), (x + w * .5, y0), (x + w * .18, y0 + H * .06), (x - w * .18, y0 + H * .06)], fill=mez(c, '#ffffff', .45))
            d.rectangle([x - w * .34, y0 + H * .045, x + w * .34, y0 + H * .062], fill=ROJO)
            d.line([x - w * .72, y0 + H * .09, x - w * .80, y1 - H * .06], fill=mez(c, '#ffffff', .75), width=S * 2)
    O['g_bosses'] = im
    # peluches en grada
    im, d, W, H, r = lien('g_peluix', '#4a2a2e')
    for j in range(2):
        d.rectangle([0, H * (.5 * j + .455), W, H * (.5 * j + .5)], fill='#a77c4c')
        d.rectangle([0, H * (.5 * j + .485), W, H * (.5 * j + .5)], fill='#5d4128')
        for i in range(7):
            h = H * r.uniform(.40, .46)
            oso(im, W * (i + .5) / 7 + r.uniform(-3, 3) * S, H * (.5 * j + .462) - h, h, PIEL[(i * 3 + j * 5) % 8], r, r.random() < .6)
    O['g_peluix'] = im
    # juguetes en blíster, colgados
    im, d, W, H, r = lien('g_joguines', '#cfc6b4')
    for y in range(0, H, int(H * .05)):
        d.line([0, y, W, y], fill='#a79d8b', width=S)
    for j in range(2):
        for i in range(8):
            c = ('#e2b33a', '#c8433a', '#2d6f9a', '#4d9a5d', '#e07f35', '#7b4c8e')[(i * 5 + j * 2) % 6]
            x0, y0, x1, y1 = W * (i + .06) / 8, H * (.5 * j + .03), W * (i + .94) / 8, H * (.5 * j + .475)
            d.rectangle([x0 + S, y0 + S, x1 + 2 * S, y1 + 2 * S], fill='#7a7060')
            d.rectangle([x0, y0, x1, y1], fill=c)
            d.polygon([(x0, y0 + H * .10), (x1, y0 + H * .05), (x1, y0 + H * .13), (x0, y0 + H * .16)], fill=mez(c, '#ffffff', .75))
            d.ellipse([(x0 + x1) / 2 - 2 * S, y0 + S, (x0 + x1) / 2 + 2 * S, y0 + 5 * S], fill='#4c4538')
            bx0, by0, bx1, by1 = x0 + W * .012, y0 + H * .165, x1 - W * .012, y1 - H * .03
            d.rounded_rectangle([bx0, by0, bx1, by1], 4 * S, fill=mez(c, '#eef4f4', .72), outline='#f6f8f6', width=S)
            x, y, q = (bx0 + bx1) / 2, (by0 + by1) / 2, (i * 3 + j) % 6
            e = (bx1 - bx0) / 2
            if q == 0:                                                               # coche
                d.rounded_rectangle([x - e * .75, y - e * .10, x + e * .75, y + e * .42], e * .15, fill=ROJO)
                d.pieslice([x - e * .45, y - e * .52, x + e * .45, y + e * .35], 180, 360, fill='#274455')
                for s in (-1, 1):
                    d.ellipse([x + s * e * .42 - e * .2, y + e * .22, x + s * e * .42 + e * .2, y + e * .62], fill='#17181a')
            elif q == 1:                                                             # espada
                d.line([x, by0 + 6 * S, x, by1 - e * .7], fill='#c9ced0', width=int(e * .26))
                d.rectangle([x - e * .5, by1 - e * .8, x + e * .5, by1 - e * .6], fill=ORO)
                d.line([x, by1 - e * .6, x, by1 - 4 * S], fill='#5b3420', width=int(e * .22))
            elif q == 2:                                                             # muñeca
                d.polygon([(x, y - e * .1), (x + e * .65, y + e * .95), (x - e * .65, y + e * .95)], fill='#d9668c')
                d.ellipse([x - e * .42, y - e * .95, x + e * .42, y - e * .05], fill='#6a3a20')
                d.ellipse([x - e * .28, y - e * .78, x + e * .28, y - e * .14], fill='#eac3a0')
            elif q == 3:                                                             # pelota
                for z, k in enumerate((ROJO, CREMA, AZUL, CREMA, ORO, CREMA)):
                    d.pieslice([x - e * .7, y - e * .7, x + e * .7, y + e * .7], z * 60, z * 60 + 60, fill=k)
            elif q == 4:                                                             # pistola de agua
                d.rounded_rectangle([x - e * .8, y - e * .40, x + e * .8, y + e * .02], e * .12, fill='#3c9a6d')
                d.polygon([(x - e * .5, y), (x - e * .1, y), (x - e * .2, y + e * .8), (x - e * .65, y + e * .8)], fill='#2c7450')
                d.rounded_rectangle([x - e * .1, y - e * .85, x + e * .5, y - e * .38], e * .12, fill='#f08a35')
            else:                                                                    # dinosaurio
                d.ellipse([x - e * .6, y - e * .1, x + e * .5, y + e * .65], fill='#5c9a45')
                d.polygon([(x + e * .2, y + e * .2), (x + e * .35, y - e * .8), (x + e * .75, y - e * .75), (x + e * .6, y + e * .3)], fill='#5c9a45')
                d.polygon([(x - e * .5, y + e * .1), (x - e * .85, y + e * .8), (x - e * .2, y + e * .5)], fill='#5c9a45')
            d.line([bx0 + 3 * S, by1 - 4 * S, bx0 + 3 * S, by0 + 6 * S], fill='#ffffff', width=S)
            texto(im, (x0 + x1) / 2, y0 + H * .105, r.choice(('NOU', 'JOC', 'SÚPER', 'TOP')), 'estrecha', H * .06, tono(c, .6), (x1 - x0) * .8)
    O['g_joguines'] = im
    # estantería de premios de la tómbola
    im, d, W, H, r = lien('g_premis', '#5a1f22')
    for j in range(3):
        y1 = H * (j + 1) / 3 - H * .022
        d.rectangle([0, y1, W, y1 + H * .022], fill='#d9b064')
        x = W * .02
        while x < W * .95:
            w, h, q = W * r.uniform(.055, .10), H * r.uniform(.17, .27), r.randrange(6)
            c = r.choice(DULCE)
            if q == 0:
                h = H * .27
                oso(im, x + w / 2, y1 - h, h, r.choice(PIEL), r, True)
            elif q == 1:                                                             # jarrón o copa dorada
                d.ellipse([x, y1 - h, x + w * .8, y1 - h * .35], fill=ORO)
                d.rectangle([x + w * .33, y1 - h * .4, x + w * .47, y1], fill=tono(ORO, .7))
                d.rectangle([x + w * .15, y1 - h * .1, x + w * .65, y1], fill='#3a2a1e')
                d.ellipse([x + w * .15, y1 - h * .9, x + w * .3, y1 - h * .6], fill='#fff0bc')
            elif q == 2:                                                             # caja con lazo
                d.rectangle([x, y1 - h * .8, x + w, y1], fill=c)
                d.rectangle([x + w * .42, y1 - h * .8, x + w * .58, y1], fill=CREMA)
                d.rectangle([x, y1 - h * .5, x + w, y1 - h * .40], fill=CREMA)
            elif q == 3:                                                             # reloj
                d.ellipse([x, y1 - w * 1.15, x + w * 1.1, y1 - w * .05], fill='#d6cdbc', outline=tono(c, .7), width=2 * S)
                d.line([x + w * .55, y1 - w * .6, x + w * .55, y1 - w * 1.0], fill='#1c1c1e', width=S)
                d.line([x + w * .55, y1 - w * .6, x + w * .85, y1 - w * .5], fill='#1c1c1e', width=S)
            elif q == 4:                                                             # pelota o muñeco redondo
                d.ellipse([x, y1 - w, x + w, y1], fill=c)
                d.ellipse([x + w * .2, y1 - w * .85, x + w * .5, y1 - w * .55], fill=mez(c, '#ffffff', .5))
            else:                                                                    # batería de cocina
                d.rectangle([x, y1 - h * .55, x + w, y1], fill='#aeb3b4')
                d.rectangle([x, y1 - h * .35, x + w, y1 - h * .2], fill=ROJO)
                d.rectangle([x - w * .02, y1 - h * .62, x + w * 1.02, y1 - h * .53], fill='#7d8386')
            x += w * 1.12
        a = np.asarray(im, np.float32)
        y0 = int(H * j / 3)
        k = np.ones(H)
        k[y0:y0 + int(H * .08)] = np.linspace(.50, 1, int(H * .08))
        im = Image.fromarray((a * k[:, None, None]).astype(np.uint8))
        d = ImageDraw.Draw(im)
    O['g_premis'] = im
    # panel de globos
    im, d, W, H, r = lien('g_globus', '#e0cda4')
    for j in range(6):
        for i in range(8):
            if r.random() < .13:
                x, y = W * (i + .5) / 8, H * (j + .5) / 6
                d.ellipse([x - 2 * S, y - 2 * S, x + 2 * S, y + 2 * S], fill='#6b5a3c')
                continue
            c, x, y, a = r.choice((ROJO, '#2d6f9a', '#e2b33a', '#4d9a5d', '#d96a94', '#e07f35')), W * (i + .5) / 8, H * (j + .47) / 6, W * .046
            d.ellipse([x - a + 2 * S, y - a * 1.2 + 3 * S, x + a + 2 * S, y + a * 1.2 + 3 * S], fill='#b29d72')
            d.ellipse([x - a, y - a * 1.2, x + a, y + a * 1.2], fill=tono(c, .85))
            d.ellipse([x - a * .85, y - a * 1.1, x + a * .6, y + a * .75], fill=c)
            d.ellipse([x - a * .5, y - a * .8, x - a * .1, y - a * .25], fill=mez(c, '#ffffff', .7))
            d.polygon([(x - a * .2, y + a * 1.4), (x + a * .2, y + a * 1.4), (x, y + a * 1.1)], fill=tono(c, .7))
    O['g_globus'] = im
    # patitos sobre el agua del canal
    im, d, W, H, r = lien('g_anecs', '#3f8fa6')
    for q in range(120):
        x, y = r.uniform(0, W), r.uniform(0, H)
        d.arc([x - 14 * S, y - 4 * S, x + 14 * S, y + 4 * S], 200, 340, fill=r.choice(('#7fc0cd', '#2c7389', '#c9e6ea')), width=S)
    O['g_anecs'] = im
    # bisutería: fieltros con collares y pulseras
    im, d, W, H, r = lien('g_bijuteria', '#2a2628')
    for i in range(5):
        x = W * (i + .5) / 5
        d.ellipse([x - W * .075, H * .05, x + W * .075, H * .62], fill='#4a3b40')
        for z in range(4):
            c, a, b_ = r.choice(('#d9b45a', '#d5d8da', '#b8433f', '#3f8f9c', '#e8dcc0')), W * (.030 + .010 * z), H * (.10 + .065 * z)
            for t in np.linspace(.1, math.pi - .1, 18 + z * 5):
                px, py = x + a * math.cos(t), H * .14 + b_ * math.sin(t)
                d.ellipse([px - 1.6 * S, py - 1.6 * S, px + 1.6 * S, py + 1.6 * S], fill=c)
        for z in range(6):
            for w in range(2):
                a, b_ = W * (i / 5 + .02 + z * .029), H * (.70 + .16 * w)
                d.ellipse([a, b_, a + W * .024, b_ + H * .09], outline=r.choice(('#d9b45a', '#d5d8da', '#c66', '#6ab', '#e8dcc0')), width=int(1.6 * S))
    O['g_bijuteria'] = im
    # bandejas de comida, desde arriba
    im, d, W, H, r = lien('g_xurros', '#8e9395')
    d.rectangle([W * .02, H * .04, W * .98, H * .96], fill='#6b7072')
    for q in range(74):
        x, y, L_, g = r.uniform(.12, .88) * W, r.uniform(.12, .88) * H, W * r.uniform(.08, .12), r.uniform(-.5, .5) + (1.57 if r.random() < .15 else 0)
        c = mez('#c98a3e', '#8a4d1c', r.random() * .8)
        for e, k in ((1.0, tono(c, .6)), (.75, c), (.22, mez(c, '#ffe2a8', .5))):
            d.line([x - L_ * math.cos(g), y - L_ * math.sin(g), x + L_ * math.cos(g), y + L_ * math.sin(g)], fill=k, width=int(W * .026 * e))
    O['g_xurros'] = im
    im, d, W, H, r = lien('g_gofres', '#8e9395')
    d.rectangle([W * .02, H * .04, W * .98, H * .96], fill='#d8d4ca')
    for j in range(2):
        for i in range(4):
            x0, y0, w = W * (.05 + .235 * i), H * (.09 + .45 * j), W * .20
            d.rounded_rectangle([x0, y0, x0 + w, y0 + H * .38], 5 * S, fill='#c58b3f')
            for q in range(1, 6):
                d.line([x0 + w * q / 6, y0 + 2 * S, x0 + w * q / 6, y0 + H * .37], fill='#8a5520', width=2 * S)
            for q in range(1, 5):
                d.line([x0 + 2 * S, y0 + H * .38 * q / 5, x0 + w - 2 * S, y0 + H * .38 * q / 5], fill='#8a5520', width=2 * S)
            if (i + j) % 2 == 0:
                P = [(x0 + w * t, y0 + H * .19 + H * .13 * math.sin(t * 22)) for t in np.linspace(.08, .92, 40)]
                d.line(P, fill=('#4a2412', '#b32b3a')[i % 2], width=3 * S)
            else:
                d.ellipse([x0 + w * .28, y0 + H * .08, x0 + w * .72, y0 + H * .30], fill='#fbf4e4')
    O['g_gofres'] = im
    im, d, W, H, r = lien('g_entrepans', '#8e9395')
    d.rectangle([W * .02, H * .04, W * .98, H * .96], fill='#c9b98f')
    for j in range(3):
        for i in range(4):
            x0, y0, w, h = W * (.045 + .235 * i), H * (.07 + .30 * j), W * .205, H * .24
            d.rounded_rectangle([x0, y0, x0 + w, y0 + h], h * .45, fill='#b97a36')
            d.rounded_rectangle([x0 + 2 * S, y0 + h * .34, x0 + w - 2 * S, y0 + h * .72], h * .15, fill=('#8e2f22', '#e3c14c', '#5d8a3a', '#d97b6a')[(i + j) % 4])
            d.rounded_rectangle([x0, y0, x0 + w, y0 + h * .46], h * .30, fill='#d69a50')
            d.line([x0 + w * .12, y0 + h * .13, x0 + w * .8, y0 + h * .13], fill='#edc07c', width=2 * S)
    O['g_entrepans'] = im
    # diana, lata, cartas y precios
    im, d, W, H, r = lien('diana', '#e6d9b8')
    for q, c in ((.47, '#1d1d1f'), (.39, CREMA), (.31, ROJO), (.22, CREMA), (.13, ROJO), (.05, ORO)):
        d.ellipse([W * (.5 - q), H * (.5 - q), W * (.5 + q), H * (.5 + q)], fill=c)
    for _ in range(26):
        x, y = W * r.gauss(.5, .16), H * r.gauss(.5, .16)
        d.ellipse([x - S * 1.5, y - S * 1.5, x + S * 1.5, y + S * 1.5], fill='#2b2420')
    O['diana'] = im
    im, d, W, H, r = lien('llauna', '#b9bcbc')
    d.rectangle([0, H * .10, W, H * .90], fill=ROJO)
    d.rectangle([0, H * .10, W, H * .20], fill=ORO)
    d.rectangle([0, H * .80, W, H * .90], fill=ORO)
    for x in (.25, .75):
        estrella(d, W * x, H * .50, H * .23, CREMA)
    a = np.asarray(im, np.float32) * (.80 + .35 * np.cos(np.linspace(0, 4 * math.pi, W)) ** 2)[None, :, None]
    O['llauna'] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    for k, f, l_, T in (('cartes', '#23262a', '#f1e6c8', ('BEGUDES', ('aigua', 1), ('cafè', 1.5), ('refresc', 2), ('cervesa', 2.5), ('sangria', 3.5), ('mojito', 6))),
                        ('carta_b', '#8a2f22', '#fff0cf', ('XURROS', ('6 xurros', 2.5), ('12 xurros', 4), ('xocolata', 2.5), ('patates', 3), ('bunyols', 3.5), ('gofra', 4)))):
        im, d, W, H, r = lien(k, f)
        d.rectangle([4 * S, 4 * S, W - 4 * S, H - 4 * S], outline=l_, width=S)
        texto(im, W / 2, H * .11, T[0], 'romana', H * .11, ORO if k == 'cartes' else l_, W * .82)
        q = ImageFont.truetype(FUENTE['estrecha'], int(H * .078))
        d = ImageDraw.Draw(im)
        for i, (t, p) in enumerate(T[1:]):
            y = H * (.26 + .125 * i)
            d.text((W * .09, y), t, font=q, fill=l_, anchor='lm')
            d.text((W * .91, y), f'{p:.2f}'.replace('.', ','), font=q, fill=l_, anchor='rm')
        O[k] = im
        A[k] = Image.fromarray(np.where(np.asarray(im.convert('L')) > 120, 235, 40).astype(np.uint8))
    for i, (f, c, t1, t2) in enumerate((('#f3d35a', '#a8322a', '3 €', '5 trets'), ('#f4efe2', '#24506f', '2 €', 'la partida'), ('#c23a30', '#fff3cf', 'SEMPRE', 'toca premi'), ('#f4efe2', '#a8322a', '1 €', 'la bossa'))):
        im, d, W, H, r = lien(f'preu_{i}', f)
        d.rectangle([2 * S, 2 * S, W - 2 * S, H - 2 * S], outline=c, width=2 * S)
        texto(im, W / 2, H * .38, t1, 'romana', H * .50, c, W * .84)
        texto(im, W / 2, H * .77, t2, 'estrecha', H * .22, c, W * .84)
        O[f'preu_{i}'] = im
    return O, A


def main():
    C, M = {}, {}
    for f in (letreros, pintura, genero):
        o, a = f()
        C.update(o)
        M.update(a)
    falta = set(FERIA.celdas) - set(C)
    assert not falta, falta
    at = Image.new('RGB', (FERIA.W, FERIA.H), (96, 84, 76))
    al = Image.new('L', (FERIA.W, FERIA.H), 40)
    g = FERIA.hueco // 2
    for n, im in C.items():
        x, y, w, h = FERIA.rect[n]
        q, m = im.resize((w, h), Image.LANCZOS), M.get(n, Image.new('L', im.size, 40)).resize((w, h), Image.LANCZOS)
        for lz, p in ((at, q), (al, m)):
            lz.paste(p.resize((w + 2 * g, h + 2 * g)), (x - g, y - g))          # sangrado
            lz.paste(p, (x, y))
    at = at.filter(ImageFilter.UnsharpMask(1.0, 45, 2))
    a = np.asarray(at, np.float32) / 255
    lin = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4).mean((0, 1))
    b = io.BytesIO()
    Image.merge('RGBA', (*at.split(), al)).save(b, 'WEBP', quality=80, alpha_quality=70, method=6, exact=True)
    d = os.path.join(SAL, 'mp_feria')
    os.makedirs(d, exist_ok=True)
    f = dict(tile=1.0, surface='wood', tint=True, rough=1.0, normal=1.0, like='signs', alfa='emision', fase2=True, avg=[round(float(v), 4) for v in lin], avgRough=.55, avgMetal=0, maps=['albedo'], files={'albedo': 'albedo.webp'}, src='propio', res=2048)
    for ruta, datos in ((os.path.join(d, 'albedo.webp'), b.getvalue()), (os.path.join(SAL, 'materials.mas.zfase2_feria.json'), json.dumps({'mp_feria': f}, indent=1).encode())):
        with open(ruta + '.tmp~', 'wb') as s:
            s.write(datos)
        os.replace(ruta + '.tmp~', ruta)
    print(f'mp_feria: {FERIA.W} × {FERIA.H}, {len(b.getvalue()) / 1e6:.2f} MB, media {f["avg"]}, ocupado {sum(w * h for w, h, _ in FERIA.celdas.values()) / FERIA.W / FERIA.H:.0%}')
    if '--ver' in sys.argv:
        at.save(sys.argv[sys.argv.index('--ver') + 1])


main()
