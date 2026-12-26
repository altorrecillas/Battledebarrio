#!/usr/bin/env python3
"""Dibuja el atlas mp_super (género del supermercado, carteles y fondos de tienda). Original, por cálculo; sin descargas.
    nice -n 10 python3 -P tools/world/miami_platja/texturas/super_dibujo.py [--salida carpeta]
Deja en el borrador del corte mp_super/albedo.webp y materials.mas.zfase2_super.json."""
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
from lienzo import TALLER  # noqa: E402
from super_celdas import FRENTES, FRUITA, SUPER  # noqa: E402

SAL = sys.argv[sys.argv.index('--salida') + 1] if '--salida' in sys.argv else os.path.join(TALLER, 'borrador', 'assets', 'env', 'textures')
_U = '/usr/share/fonts/opentype/urw-base35/'
FUENTE = {'gotica': _U + 'URWGothic-Demi.otf', 'mano': _U + 'Z003-MediumItalic.otf', 'libro': _U + 'URWBookman-DemiItalic.otf', 'estrecha': _U + 'NimbusSansNarrow-Bold.otf', 'tecnica': _U + 'NimbusMonoPS-Bold.otf'}
S = 3                                                          # sobremuestreo
AZUL, MAR, ARENA, ROJO, VERDE, GROC = '#1d4c8c', '#2f8fa8', '#efe3c8', '#c0392f', '#3d7d4e', '#e2ae35'


def fnt(n, px):
    return ImageFont.truetype(FUENTE[n], max(4, int(px)))


def rgb(c):
    c = c.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def tono(c, k):
    r = rgb(c) if isinstance(c, str) else c
    return tuple(int(max(0, min(255, v * k))) for v in r)


def mez(a, c, t):
    a, c = rgb(a) if isinstance(a, str) else a, rgb(c) if isinstance(c, str) else c
    return tuple(int(x + (y - x) * t) for x, y in zip(a, c))


def lien(n, fondo='#ffffff'):
    w, h, _ = SUPER.celdas[n]
    im = Image.new('RGB', (w * S, h * S), fondo)
    return im, ImageDraw.Draw(im), w * S, h * S, random.Random(zlib.crc32(n.encode()))


def texto(d, x, y, t, f, px, col, ancho=None, anc='mm'):
    q = fnt(f, px)
    if ancho:
        w = d.textlength(t, font=q)
        if w > ancho:
            q = fnt(f, px * ancho / w)
    d.text((x, y), t, font=q, fill=col, anchor=anc)


def luz(im, caja, k):
    """Sombreado horizontal de un cuerpo redondo o plano: k(s) multiplica, s de −1 a 1."""
    x0, y0, x1, y1 = (int(round(v)) for v in caja)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    a = np.asarray(im.crop((x0, y0, x1, y1)), np.float32)
    s = np.linspace(-1, 1, a.shape[1])
    im.paste(Image.fromarray(np.clip(a * k(s)[None, :, None], 0, 255).astype(np.uint8)), (x0, y0))


RED = lambda s: .50 + .62 * np.sqrt(np.clip(1 - s * s, 0, 1)) + .30 * np.exp(-((s + .38) / .13) ** 2)  # noqa: E731  lata, botella
PLA = lambda s: 1.02 - .10 * np.abs(s) ** 6 - .16 * (s > .93) + .06 * (s < -.94)  # noqa: E731               caja
BOL = lambda s: .80 + .30 * np.cos(s * 1.3) * (1 + .10 * np.sin(s * 9))  # noqa: E731                           bolsa


# ------------------------------------------------------------------------------------------------ envases (x centro, y del suelo de la balda)
def caixa(im, d, r, x, y, w, h, col, t, dib=0, sub=''):
    c = [x - w / 2, y - h, x + w / 2, y]
    d.rectangle(c, fill=col)
    clar = sum(rgb(col)) > 420
    tin = '#22252b' if clar else '#fbf7ec'
    ac = mez(col, '#ffffff' if not clar else '#1b2b46', .35)
    if dib == 0:                                               # cuenco con espigas
        d.pieslice([x - w * .36, y - h * .46, x + w * .36, y - h * .04], 0, 180, fill=ac)
        d.ellipse([x - w * .36, y - h * .31, x + w * .36, y - h * .19], fill=mez(ac, '#e8c983', .7))
        for _ in range(9):
            a, b_ = x + r.uniform(-.28, .28) * w, y - h * r.uniform(.21, .29)
            d.ellipse([a - w * .05, b_ - w * .04, a + w * .05, b_ + w * .04], fill=r.choice(('#c98f3c', '#e3b45f', '#a56a2a')))
    elif dib == 1:                                             # galletas
        for k in range(3):
            a, b_ = x + (k - 1) * w * .23, y - h * (.24 + .05 * (k % 2))
            q = min(w * .19, h * .17)
            d.ellipse([a - q, b_ - q, a + q, b_ + q], fill='#c58b47', outline='#8d5a24', width=S)
            for _ in range(5):
                e, f = a + r.uniform(-.6, .6) * q, b_ + r.uniform(-.6, .6) * q
                d.ellipse([e - S, f - S, e + S, f + S], fill='#4b2a14')
    elif dib == 2:                                             # onda
        for k in range(3):
            P = [(c[0] + w * i / 14, y - h * (.12 + .10 * k) - math.sin(i * .75 + k) * h * .03) for i in range(15)]
            d.polygon(P + [(c[2], y - h * (.03 + .10 * k)), (c[0], y - h * (.03 + .10 * k))], fill=mez(col, ac, .4 + .3 * k))
    else:                                                      # fruta partida
        q = min(w * .3, h * .2)
        d.ellipse([x - q, y - h * .26 - q, x + q, y - h * .26 + q], fill=ac)
        d.ellipse([x - q * .8, y - h * .26 - q * .8, x + q * .8, y - h * .26 + q * .8], fill=mez(ac, '#ffffff', .45))
        for k in range(8):
            a = k * math.pi / 4
            d.line([x, y - h * .26, x + math.cos(a) * q * .75, y - h * .26 + math.sin(a) * q * .75], fill=ac, width=S)
    d.rectangle([c[0], y - h, c[2], y - h * .93], fill=ac)
    texto(d, x, y - h * .73, t, 'estrecha', h * .20, tin, w * .86)
    if sub:
        texto(d, x, y - h * .56, sub, 'gotica', h * .085, tin, w * .8)
    luz(im, c, PLA)


def llauna(im, d, r, x, y, w, h, col, t, tapa='#c9ccce'):
    c = [x - w / 2, y - h, x + w / 2, y]
    d.rectangle(c, fill=tapa)
    d.rectangle([c[0], y - h * .90, c[2], y - h * .08], fill=col)
    clar = sum(rgb(col)) > 420
    d.rectangle([c[0], y - h * .62, c[2], y - h * .34], fill=mez(col, '#fff6e0' if not clar else '#20304a', .82))
    texto(d, x, y - h * .48, t, 'estrecha', h * .20, '#fbf7ec' if clar else '#22252b', w * .88)
    q = h * .10
    d.ellipse([x - q, y - h * .76 - q, x + q, y - h * .76 + q], fill=mez(col, '#ffffff', .55))
    luz(im, c, RED)


def ampolla(im, d, r, x, y, w, h, col, eti, t, tap='#d9d3c0', coll=.34, cul=None):
    b_ = y - h * (1 - coll)
    d.rectangle([x - w * .17, y - h, x + w * .17, b_], fill=col)
    d.rectangle([x - w * .19, y - h, x + w * .19, y - h * .92], fill=tap)
    d.polygon([(x - w * .17, y - h * (1 - coll * .55)), (x + w * .17, y - h * (1 - coll * .55)), (x + w / 2, b_ + h * .03), (x - w / 2, b_ + h * .03)], fill=col)
    d.rounded_rectangle([x - w / 2, b_, x + w / 2, y], S * 2, fill=col)
    d.rectangle([x - w * .47, y - h * .47, x + w * .47, y - h * .13], fill=eti)
    texto(d, x, y - h * .33, t, 'estrecha', h * .10, '#22252b' if sum(rgb(eti)) > 420 else '#fbf7ec', w * .84)
    d.rectangle([x - w * .47, y - h * .20, x + w * .47, y - h * .17], fill=mez(eti, col, .6))
    luz(im, [x - w / 2, y - h, x + w / 2, y], RED)


def bossa(im, d, r, x, y, w, h, col, t, dib='#e6c078', vent=False):
    P = [(x - w * .46, y), (x + w * .46, y), (x + w * .5, y - h * .5), (x + w * .45, y - h), (x - w * .45, y - h), (x - w * .5, y - h * .5)]
    d.polygon(P, fill=col)
    d.rectangle([x - w * .45, y - h, x + w * .45, y - h * .93], fill=tono(col, .8))
    if vent:
        d.rounded_rectangle([x - w * .32, y - h * .46, x + w * .32, y - h * .08], S * 3, fill=dib)
        for _ in range(40):
            a, b_ = x + r.uniform(-.29, .29) * w, y - h * r.uniform(.11, .43)
            d.line([a, b_, a + r.uniform(-4, 4) * S, b_ + r.uniform(-3, 3) * S], fill=tono(dib, r.uniform(.72, 1.12)), width=S)
    else:
        for _ in range(5):
            a, b_, q = x + r.uniform(-.22, .22) * w, y - h * r.uniform(.14, .36), w * .13
            d.ellipse([a - q, b_ - q * .7, a + q, b_ + q * .7], fill=tono(dib, r.uniform(.85, 1.1)), outline=tono(dib, .65), width=max(1, S // 2))
    texto(d, x, y - h * .67, t, 'estrecha', h * .19, '#22252b' if sum(rgb(col)) > 430 else '#fff8e6', w * .82)
    luz(im, [x - w / 2, y - h, x + w / 2, y], BOL)


def bric(im, d, r, x, y, w, h, col, t):
    c = [x - w / 2, y - h, x + w / 2, y]
    d.rectangle(c, fill='#f3efe4')
    d.polygon([(c[0], y - h * .55), (c[2], y - h * .72), (c[2], y), (c[0], y)], fill=col)
    q = w * .24
    d.ellipse([x - q, y - h * .30 - q, x + q, y - h * .30 + q], fill=mez(col, '#ffffff', .5))
    texto(d, x, y - h * .82, t, 'estrecha', h * .13, tono(col, .7), w * .86)
    d.ellipse([x + w * .10, y - h - S * 2, x + w * .34, y - h + S * 2], fill=col)
    luz(im, c, PLA)


def balda(n, piezas, dos=False):
    """Un metro de balda. piezas: [(ancho m, alto m, función(im, d, r, x, y, w, h))]; cada producto se repite varias caras."""
    im, d, W, H, r = lien(n, '#1b1a19')
    m = W / 1.0
    for y in range(H):                                          # fondo de la balda: chapa en sombra
        k = .34 + .18 * (y / H) ** 1.4
        d.line([0, y, W, y], fill=tuple(int(255 * k * q) for q in (1, .98, .94)))
    fila, total, i = [], 0.0, 0                                 # primero se reparte y luego se ajusta al metro justo, sin cabos
    while total < .97:
        w, h, f = piezas[i % len(piezas)]
        i += 1
        for _ in range(r.randint(2, 4) if w < .13 else r.randint(1, 3)):
            if total + w < 1.04:
                fila.append((w, h, f))
                total += w
        if i > 60:
            break
    u, e = 0.0, .996 / total
    for w, h, f in fila:
        w *= e
        falta = r.random() < .035
        for k in range(0 if falta else 2 if dos and h < .15 else 1):
            if k and r.random() < .12:
                continue
            x, y = (u + w / 2) * m + r.uniform(-.6, .6) * S, H - 1 - k * h * m
            f(im, d, r, x, y, w * m * .965, h * m)
            if r.random() < .5:                                  # unos más atrás que otros: algo más oscuros
                luz(im, [x - w * m / 2, y - h * m, x + w * m / 2, y], lambda s, q=r.uniform(.84, .97): np.full_like(s, q))
        u += w
    a = np.asarray(im, np.float32)
    y = np.linspace(0, 1, H)[:, None, None]
    a *= .55 + .45 * np.clip(y / .30, 0, 1) ** .8                # sombra de la balda de arriba
    a *= 1 - .45 * np.exp(-((1 - y) / .02) ** 2)                 # apoyo
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def frentes():
    X = lambda f, *a, **k: (lambda im, d, r, x, y, w, h: f(im, d, r, x, y, w, h, *a, **k))  # noqa: E731
    T = dict(
        cereals=[(.19, .29, X(caixa, '#d9a441', 'BLAT I MEL', 0, 'cruixent')), (.17, .28, X(caixa, '#5b2f24', 'XOCO', 0, 'boles de cacau')), (.18, .30, X(caixa, '#3f7a56', 'FIBRA', 2, 'flocs integrals')),
                 (.19, .27, X(caixa, '#e8e2d2', 'CIVADA', 0, 'gra sencer')), (.16, .29, X(caixa, '#b23a32', 'FRUITA', 3, 'muesli vermell'))],
        galetes=[(.22, .15, X(caixa, '#c9572c', 'GALETES', 1, 'mantega')), (.16, .21, X(caixa, '#29517f', 'TORRADES', 2, 'sense sal')), (.20, .13, X(caixa, '#e6cf8e', 'MARIA', 1, '3 paquets')), (.15, .20, X(caixa, '#6b3a5e', 'NEULES', 3, 'avellana'))],
        conserves=[(.075, .11, X(llauna, '#b5362d', 'TOMÀQUET')), (.085, .10, X(llauna, '#d8b04a', 'BLAT MORO')), (.10, .065, X(llauna, '#2d5f8d', 'TONYINA')), (.075, .11, X(llauna, '#4a7a45', 'PÈSOLS')), (.080, .12, X(llauna, '#c78a4e', 'CIGRONS')),
                   (.10, .06, X(llauna, '#1f3f55', 'MUSCLOS')), (.07, .10, X(llauna, '#7d8d3d', 'OLIVES'))],
        olis=[(.085, .30, X(ampolla, '#8b8a2c', '#efe7c6', "OLI D'OLIVA", '#2d3b1d', .26)), (.080, .29, X(ampolla, '#d9b53d', '#f4f0df', 'GIRA-SOL', '#c9302a', .26)), (.065, .25, X(ampolla, '#5a2230', '#f0e6d2', 'VINAGRE', '#22201e', .36)),
              (.075, .20, X(ampolla, '#c13a2a', '#f7f2e6', 'SALSA', '#f2f0ea', .28)), (.070, .19, X(ampolla, '#ead9a0', '#33608c', 'MAIONESA', '#2b5587', .20))],
        pasta=[(.14, .22, X(bossa, '#2f5d8f', 'MACARRONS', '#e6bd6a', True)), (.13, .20, X(bossa, '#b23b30', 'FIDEUS', '#efcf86', True)), (.11, .17, X(bossa, '#f0e8d6', 'ARRÒS', '#f7f2e4', True)), (.12, .19, X(bossa, '#3f7a4d', 'LLENTIES', '#7d5a35', True)),
               (.12, .18, X(bossa, '#e1b23c', 'FARINA', '#fbf7ee', True))],
        sucs=[(.075, .235, X(bric, '#e07a24', 'TARONJA')), (.075, .235, X(bric, '#c43b4c', 'PRÉSSEC')), (.075, .235, X(bric, '#6a9a3b', 'POMA')), (.075, .235, X(bric, '#2f6aa3', 'LLET')), (.075, .235, X(bric, '#8a5a34', 'CIVADA')), (.075, .235, X(bric, '#7a3b74', 'RAÏM'))],
        vins=[(.078, .315, X(ampolla, '#2a1a1c', '#efe4c8', 'VI NEGRE', '#7a1f28', .38)), (.078, .315, X(ampolla, '#9aa14e', '#f6f1e0', 'VI BLANC', '#c9b25a', .38)), (.085, .32, X(ampolla, '#1f3a2a', '#d9b45a', 'CAVA', '#c9a13c', .40)),
              (.078, .315, X(ampolla, '#c9767a', '#f7efe6', 'ROSAT', '#d8d2c6', .38)), (.080, .28, X(ampolla, '#7a3b1c', '#2a2622', 'VERMUT', '#c9302a', .34))],
        neteja=[(.17, .27, X(ampolla, '#2f6fb0', '#f3d24a', 'DETERGENT', '#e8542c', .22)), (.15, .28, X(ampolla, '#e9e7df', '#2f8f5a', 'LLEIXIU', '#2b5fa0', .24)), (.14, .26, X(ampolla, '#c9a8d8', '#fdf7ff', 'SUAVITZANT', '#7a4aa0', .22)), (.16, .27, X(ampolla, '#3f9f6a', '#f7f4e8', 'SABÓ', '#f3efe4', .22))],
        sprais=[(.085, .27, X(ampolla, '#3aa3c8', '#f4f7f8', 'VIDRES', '#e0453b', .36)), (.085, .27, X(ampolla, '#e39a2c', '#fff7e6', 'CUINA', '#2c5f95', .36)), (.075, .24, X(ampolla, '#5fae5a', '#f5f9f0', 'PI', '#f2f0ea', .30)), (.065, .22, X(llauna, '#d0d3d6', 'INSECTES')),
                (.12, .13, X(caixa, '#e8c23c', 'FREGALLS', 2))],
        paper=[(.30, .25, X(caixa, '#dfe8ee', 'PAPER', 2, '12 rotlles')), (.24, .26, X(caixa, '#e7f0e2', 'CUINA', 2, '4 rotlles')), (.20, .12, X(caixa, '#cfe0ee', 'MOCADORS', 2)), (.22, .13, X(caixa, '#f1dfe4', 'TOVALLONS', 2))],
        xips=[(.17, .27, X(bossa, '#d8a52a', 'XIPS')), (.16, .26, X(bossa, '#b9342c', 'PEBRE')), (.16, .26, X(bossa, '#2f6f4c', 'OLIVA')), (.15, .24, X(bossa, '#26476f', 'SAL MARINA')), (.14, .22, X(bossa, '#7a3f22', 'FRUITS SECS', '#b97a3f'))],
        lactis=[(.13, .075, X(caixa, '#e9eef2', 'IOGURT', 3)), (.13, .075, X(caixa, '#e58a9a', 'MADUIXA', 3)), (.13, .075, X(caixa, '#7db6d9', 'NATURAL', 2)), (.075, .19, X(bric, '#2f6aa3', 'LLET')), (.13, .075, X(caixa, '#e8c65a', 'LLIMONA', 3)), (.10, .12, X(ampolla, '#f2efe6', '#5a8f4a', 'QUEFIR', '#3f7a4d', .24))],
        embotits=[(.15, .20, X(caixa, '#c9675a', 'PERNIL', 2)), (.15, .19, X(caixa, '#e6b94a', 'FORMATGE', 2)), (.14, .20, X(caixa, '#8a2f2a', 'FUET', 2)), (.15, .18, X(caixa, '#d99a8a', 'GALL DINDI', 2)), (.14, .19, X(caixa, '#4a7a55', 'VEGETAL', 3))],
        refrescos=[(.09, .31, X(ampolla, '#4a1a12', '#c9302a', 'COLA', '#c9302a', .26)), (.09, .31, X(ampolla, '#e8862a', '#fff3da', 'TARONJA', '#2f7fc0', .26)), (.09, .31, X(ampolla, '#d6e6ec', '#2f7fc0', 'AIGUA', '#2f7fc0', .26)), (.09, .31, X(ampolla, '#d9dc6a', '#3f8a4a', 'LLIMONA', '#3f8a4a', .26)),
                   (.07, .12, X(llauna, '#d0a030', 'CERVESA')), (.07, .12, X(llauna, '#b9302a', 'COLA'))],
    )
    return {'g_' + k: balda('g_' + k, T[k], True) for k in FRENTES}


# ------------------------------------------------------------------------------------------------ mostradores vistos desde arriba
def sombra(im, k=2):
    return im.filter(ImageFilter.GaussianBlur(k * S))


def monton(n, forma, cols, q, fondo='#3a2a1c', cuantas=0, borde='#a9793f'):
    im, d, W, H, r = lien(n, fondo)
    q *= S
    N = cuantas or int(W * H / (q * q * 1.25))
    filas = max(2, int(H / (q * 1.55)))
    for j in range(filas + 1):
        for i in range(int(W / (q * 1.7)) + 2):
            x, y = (i + .5 * (j % 2)) * q * 1.75 + r.uniform(-.16, .16) * q, j * q * 1.62 + r.uniform(-.16, .16) * q
            forma(im, d, r, x, y, q * r.uniform(.93, 1.08), r.choice(cols))
    del N
    g = int(5 * S)
    for c in ([0, 0, W, g], [0, H - g, W, H], [0, 0, g, H], [W - g, 0, W, H]):
        d.rectangle(c, fill=tono(borde, r.uniform(.85, 1.1)))
    return im


def bola(im, d, r, x, y, q, col, raya=None):
    d.ellipse([x - q, y - q, x + q, y + q], fill=tono(col, .52))
    for k, t in ((.90, .80), (.74, 1.0), (.52, 1.12)):
        d.ellipse([x - q * k - q * .06, y - q * k - q * .08, x + q * k - q * .06, y + q * k - q * .08], fill=tono(col, t))
    d.ellipse([x - q * .42, y - q * .48, x - q * .18, y - q * .26], fill=mez(col, '#ffffff', .6))
    if raya:
        d.ellipse([x + q * .05, y + q * .05, x + q * .22, y + q * .22], fill=raya)


def tomaq(im, d, r, x, y, q, col):
    bola(im, d, r, x, y, q, col)
    for k in range(5):
        a = k * 1.257 + r.uniform(0, 1)
        d.line([x, y, x + math.cos(a) * q * .42, y + math.sin(a) * q * .42], fill='#3f6a2c', width=S)


def enciam(im, d, r, x, y, q, col):
    for k in range(26):
        a, e = r.uniform(0, 6.3), q * (1 - k / 28)
        c = tono(col, .55 + .75 * k / 26)
        p, s = x + math.cos(a) * e * .55, y + math.sin(a) * e * .55
        w = q * .42 * (1 - k / 45)
        d.ellipse([p - w, s - w * .8, p + w, s + w * .8], fill=c, outline=tono(c, .72), width=max(1, S // 2))


def pebrot(im, d, r, x, y, q, col):
    a = r.uniform(-.5, .5)
    for k in (-1, 0, 1):
        p, s = x + math.cos(a) * k * q * .42, y + math.sin(a) * k * q * .42
        d.ellipse([p - q * .55, s - q * .9, p + q * .55, s + q * .9], fill=tono(col, .70 + .22 * (1 - abs(k))))
        d.ellipse([p - q * .22, s - q * .6, p - q * .05, s + q * .1], fill=mez(col, '#ffffff', .4))
    d.ellipse([x - q * .16, y - q * .16, x + q * .16, y + q * .16], fill='#4a6b2a')


def llarg(im, d, r, x, y, q, col):
    a = r.uniform(-.35, .35)
    P = [(x + math.cos(a) * q * 1.1 * math.cos(t) - math.sin(a) * q * .52 * math.sin(t), y + math.sin(a) * q * 1.1 * math.cos(t) + math.cos(a) * q * .52 * math.sin(t)) for t in np.linspace(0, 6.28, 18)]
    d.polygon(P, fill=tono(col, .8), outline=tono(col, .45))
    d.line([x - q * .6 * math.cos(a), y - q * .16 - q * .6 * math.sin(a), x + q * .5 * math.cos(a), y - q * .16 + q * .5 * math.sin(a)], fill=mez(col, '#ffffff', .38), width=S * 2)


def fruita():
    return {'f_taronges': monton('f_taronges', bola, ('#d9781c', '#e08a2a', '#cf6c18'), 9.5), 'f_tomaquets': monton('f_tomaquets', tomaq, ('#b52a1e', '#c23a26', '#a82418'), 9.0), 'f_enciams': monton('f_enciams', enciam, ('#7da23c', '#6b9434', '#8caf4a'), 20, '#22301a'),
            'f_pebrots': monton('f_pebrots', pebrot, ('#a8241c', '#3f7a2e', '#d2a02a', '#3f7a2e'), 12.0), 'f_llimones': monton('f_llimones', llarg, ('#e2c23a', '#d9b72e'), 9.5), 'f_pomes': monton('f_pomes', bola, ('#8f2a26', '#a5b04a', '#8a9f3c', '#9c3a2a'), 9.0),
            'f_patates': monton('f_patates', llarg, ('#b08a58', '#a27c4c', '#bd9866'), 9.5), 'f_alberginies': monton('f_alberginies', llarg, ('#3a2238', '#472a44', '#31203a'), 12.0)}


def gel(im, r):
    a = np.asarray(im, np.float32)
    rg = np.random.default_rng(7)
    z = rg.random((a.shape[0] // 6 + 1, a.shape[1] // 6 + 1)).astype(np.float32)
    z = np.asarray(Image.fromarray((z * 255).astype(np.uint8)).resize((a.shape[1], a.shape[0]), Image.BICUBIC), np.float32) / 255
    return Image.fromarray(np.clip(a * (.82 + .36 * z[..., None]), 0, 255).astype(np.uint8))


def m_peix():
    im, d, W, H, r = lien('m_peix', '#c9d6da')
    im = gel(im, r)
    d = ImageDraw.Draw(im)
    for j in range(4):
        cols, k = (('#8fa3ad', '#5b6f7c'), ('#c98a72', '#a5604c'), ('#7f98a5', '#4a606e'), ('#b9c0c2', '#7e8a90'))[j], 0
        x = W * .04
        while x < W * .95:
            y, L, g = H * (.14 + .24 * j) + r.uniform(-3, 3) * S, W * .15, H * .055
            a = r.uniform(-.12, .12)
            P = [(x + L * t, y + a * L * t + s * g * math.sin(math.pi * min(1, t * 1.1)) ** .7) for s, T in ((-1, np.linspace(0, .9, 9)), (1, np.linspace(.9, 0, 9))) for t in T]
            d.polygon([(p + 2 * S, q + 3 * S) for p, q in P], fill='#93a5ac')
            d.polygon(P, fill=cols[0], outline=cols[1])
            d.polygon([(x + L * .86, y + a * L), (x + L * 1.04, y - g * 1.1 + a * L), (x + L * .97, y + a * L), (x + L * 1.04, y + g * 1.1 + a * L)], fill=cols[1])
            d.line([(x + L * .1, y - g * .35), (x + L * .8, y - g * .30 + a * L)], fill=mez(cols[0], '#ffffff', .55), width=S)
            d.ellipse([x + L * .08 - S, y - 2 * S, x + L * .08 + 2 * S, y + S], fill='#15181a')
            x += L * r.uniform(.95, 1.08)
            k += 1
        for i in range(7):                                       # perejil y cartelitos
            if i % 3 == 0:
                e = W * (.1 + .13 * i)
                d.rectangle([e, H * (.24 + .24 * j), e + 26 * S, H * (.24 + .24 * j) + 11 * S], fill='#f6f2e2')
                texto(d, e + 13 * S, H * (.24 + .24 * j) + 5.5 * S, f'{r.randint(4, 19)},{r.choice((50, 90, 95))}', 'estrecha', 9 * S, '#1b3f73')
    return im


def m_carn():
    im, d, W, H, r = lien('m_carn', '#e4e6e4')
    for j in range(3):
        for i in range(5):
            x0, y0, x1, y1 = W * (.01 + .198 * i), H * (.02 + .33 * j), W * (.195 + .198 * i), H * (.32 + .33 * j)
            d.rounded_rectangle([x0, y0, x1, y1], 4 * S, fill='#b9bdbd')
            d.rounded_rectangle([x0 + 2 * S, y0 + 2 * S, x1 - 2 * S, y1 - 2 * S], 4 * S, fill='#f2f2ee')
            tipo = (i + j * 2) % 4
            for _ in range(7 if tipo != 3 else 12):
                x, y, q = r.uniform(x0 + 14 * S, x1 - 14 * S), r.uniform(y0 + 12 * S, y1 - 12 * S), r.uniform(9, 13) * S
                if tipo == 0:                                     # filete con grasa
                    d.ellipse([x - q, y - q * .7, x + q, y + q * .7], fill='#ecd6c6')
                    d.ellipse([x - q * .85, y - q * .55, x + q * .85, y + q * .5], fill=r.choice(('#9c2c28', '#a83a32')))
                    d.line([x - q * .5, y, x + q * .5, y - q * .2], fill='#d9a090', width=S)
                elif tipo == 1:                                   # pollo
                    d.ellipse([x - q, y - q * .6, x + q, y + q * .6], fill=r.choice(('#e3b48c', '#dba67c')), outline='#b9804f', width=S)
                elif tipo == 2:                                   # carne picada
                    for _ in range(26):
                        a, e = x + r.uniform(-q, q), y + r.uniform(-q, q)
                        d.line([a, e, a + r.uniform(-6, 6) * S, e + r.uniform(-4, 4) * S], fill=r.choice(('#a63a34', '#c4665a', '#8c2c28')), width=2 * S)
                else:                                             # salchichas
                    d.rounded_rectangle([x - q * 1.3, y - 4 * S, x + q * 1.3, y + 4 * S], 4 * S, fill=r.choice(('#b5574a', '#a84c40')), outline='#7d342c', width=S)
            d.rectangle([x0 + 8 * S, y1 - 12 * S, x0 + 36 * S, y1 - 2 * S], fill='#fbf8ec')
            texto(d, x0 + 22 * S, y1 - 7 * S, f'{r.randint(5, 16)},{r.choice((25, 50, 95))}', 'estrecha', 8 * S, '#a3271f')
    return im


def m_congelats():
    im, d, W, H, r = lien('m_congelats', '#dfe7ea')
    im = gel(im, r)
    d = ImageDraw.Draw(im)
    N = (('PÈSOLS', '#3f8a4a'), ('PIZZA', '#b5382c'), ('GAMBES', '#e39a8a'), ('PATATES', '#e0b33a'), ('ESPINACS', '#2d6b3f'), ('CROQUETES', '#c98a3c'), ('GELAT', '#6fa9d6'), ('LLUÇ', '#2b5f95'))
    for i in range(8):
        for j in range(3):
            n, c = N[(i + (j // 2) * 3) % 8]
            x, y = W * (.063 + .125 * i) + r.uniform(-2, 2) * S, H * (.17 + .33 * j) + r.uniform(-3, 3) * S
            w, h = W * .118, H * .30
            d.rounded_rectangle([x - w / 2 + 3 * S, y - h / 2 + 3 * S, x + w / 2 + 3 * S, y + h / 2 + 3 * S], 3 * S, fill='#8fa0a8')
            d.rounded_rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2], 3 * S, fill=tono(c, r.uniform(.88, 1.05)))
            d.ellipse([x - w * .34, y - h * .06, x + w * .34, y + h * .40], fill=mez(c, '#ffffff', .72))
            for _ in range(6):
                a, e = x + r.uniform(-.2, .2) * w, y + h * r.uniform(.04, .30)
                d.ellipse([a - 4 * S, e - 3 * S, a + 4 * S, e + 3 * S], fill=tono(c, r.uniform(.7, 1.2)))
            texto(d, x, y - h * .28, n, 'estrecha', h * .20, '#fffdf4', w * .88)
            luz(im, [x - w / 2, y - h / 2, x + w / 2, y + h / 2], BOL)
    return im


# ------------------------------------------------------------------------------------------------ carteles
def onda(d, W, y, a, col, H):
    d.polygon([(W * i / 40, y + math.sin(i * .5) * a) for i in range(41)] + [(W, H), (0, H)], fill=col)


def pasillo(i):
    im, d, W, H, r = lien(f'r_{i}', AZUL)
    onda(d, W, H * .84, H * .05, MAR, H)
    d.ellipse([H * .12, H * .16, H * .72, H * .76], fill='#f6f3ea')
    texto(d, H * .42, H * .47, str(i), 'estrecha', H * .5, AZUL)
    a, c = (('ESMORZAR', 'cereals · galetes · cafè'), ('REBOST', 'pasta · conserves · oli'), ('NETEJA', 'sabó · paper · llar'), ('BEGUDES', 'aigua · sucs · vins'))[i - 1]
    texto(d, H * .88, H * .33, a, 'estrecha', H * .36, '#ffffff', W - H, 'lm')
    texto(d, H * .88, H * .63, c, 'gotica', H * .15, '#dbe7ef', W - H, 'lm')
    return im


def oferta(n, fondo, tit, preu, uni, dib):
    im, d, W, H, r = lien(n, fondo)
    d.rectangle([0, 0, W, H * .13], fill=AZUL)
    texto(d, W / 2, H * .067, 'GREGAL', 'gotica', H * .075, '#ffffff')
    dib(im, d, r, W, H)
    texto(d, W / 2, H * .22, tit, 'estrecha', H * .12, '#1c2c44', W * .9)
    d.rounded_rectangle([W * .10, H * .70, W * .90, H * .92], 8 * S, fill=ROJO)
    texto(d, W * .46, H * .81, preu, 'estrecha', H * .19, '#fff6dc', W * .5)
    texto(d, W * .77, H * .85, uni, 'gotica', H * .05, '#fff6dc')
    return im


def d_sindria(im, d, r, W, H):
    d.pieslice([W * .12, H * .20, W * .88, H * .76], 0, 180, fill='#2f6b3a')
    d.pieslice([W * .16, H * .23, W * .84, H * .73], 0, 180, fill='#e6efcf')
    d.pieslice([W * .19, H * .25, W * .81, H * .705], 0, 180, fill='#d1392f')
    for _ in range(14):
        a, t = r.uniform(.3, 2.8), r.uniform(.12, .26)
        x, y = W * .5 + math.cos(a) * W * t, H * .478 + math.sin(a) * H * t * .75
        d.ellipse([x - 2 * S, y - 3 * S, x + 2 * S, y + 3 * S], fill='#23150f')


def d_estiu(im, d, r, W, H):
    d.ellipse([W * .56, H * .30, W * .84, H * .50], fill='#f2c33c')
    onda(d, W, H * .56, H * .012, '#3f9fc0', H * .70)
    onda(d, W, H * .62, H * .012, '#2a7fa8', H * .70)
    d.polygon([(W * .20, H * .56), (W * .40, H * .30), (W * .40, H * .56)], fill='#ffffff')
    d.polygon([(W * .43, H * .56), (W * .43, H * .34), (W * .56, H * .56)], fill='#f0e2c4')
    d.polygon([(W * .16, H * .575), (W * .60, H * .575), (W * .53, H * .62), (W * .23, H * .62)], fill='#a8352b')


def d_peix(im, d, r, W, H):
    for k, y in enumerate((.36, .48, .60)):
        x, L, g = W * (.18 + .08 * (k % 2)), W * .5, H * .045
        d.ellipse([x, H * y - g, x + L, H * y + g], fill=('#6f94a8', '#c98a6a', '#7f9fae')[k])
        d.polygon([(x + L * .93, H * y), (x + L * 1.15, H * y - g), (x + L * 1.15, H * y + g)], fill=('#4a7086', '#a5644a', '#587a8c')[k])
        d.ellipse([x + L * .08, H * y - 3 * S, x + L * .08 + 4 * S, H * y + S], fill='#15181a')


def carteles():
    O = {f'r_{i}': pasillo(i) for i in (1, 2, 3, 4)}
    O['o_sindria'] = oferta('o_sindria', '#f3ecd6', 'SÍNDRIA', '0,59', '€/kg', d_sindria)
    O['o_estiu'] = oferta('o_estiu', '#f6d9a8', "SETMANA DE L'ESTIU", '2 × 1', '', d_estiu)
    O['o_peix'] = oferta('o_peix', '#dfeaee', 'PEIX DE LLOTJA', '6,95', '€/kg', d_peix)
    im, d, W, H, r = lien('horari', '#f4f5f3')
    d.rectangle([0, 0, W, H * .2], fill=AZUL)
    texto(d, W / 2, H * .10, 'HORARI', 'gotica', H * .10, '#fff')
    for i, (a, c) in enumerate((('dl – ds', '9 – 21:30'), ('diumenge', '9 – 15'), ('revetlla', '9 – 23'))):
        texto(d, W * .08, H * (.36 + .19 * i), a, 'gotica', H * .075, '#28384e', None, 'lm')
        texto(d, W * .92, H * (.36 + .19 * i), c, 'estrecha', H * .10, '#28384e', None, 'rm')
        d.line([W * .08, H * (.45 + .19 * i), W * .92, H * (.45 + .19 * i)], fill='#c3cad0', width=S)
    O['horari'] = im
    im, d, W, H, r = lien('s_clients', AZUL)
    d.rounded_rectangle([3 * S, 3 * S, W - 3 * S, H - 3 * S], 8 * S, outline='#eef2f4', width=3 * S)
    texto(d, W / 2, H * .33, 'P', 'estrecha', H * .52, '#fff')
    texto(d, W / 2, H * .66, 'NOMÉS CLIENTS', 'estrecha', H * .10, '#fff', W * .84)
    texto(d, W / 2, H * .76, 'màxim 90 minuts', 'gotica', H * .055, '#dbe5ec', W * .8)
    texto(d, W / 2, H * .89, 'GREGAL', 'gotica', H * .075, '#f2c65a')
    O['s_clients'] = im
    im, d, W, H, r = lien('s_alcada', '#9ea3a5')
    d.ellipse([2 * S, 2 * S, W - 2 * S, H - 2 * S], fill='#b92f2a')
    d.ellipse([W * .15, H * .15, W * .85, H * .85], fill='#f4f3ee')
    texto(d, W / 2, H / 2, '3,1 m', 'estrecha', H * .27, '#1b1b1d')
    d.polygon([(W * .42, H * .18), (W * .58, H * .18), (W * .5, H * .28)], fill='#1b1b1d')
    d.polygon([(W * .42, H * .82), (W * .58, H * .82), (W * .5, H * .72)], fill='#1b1b1d')
    O['s_alcada'] = im
    im, d, W, H, r = lien('s_carros', '#f3f3ee')
    d.rectangle([0, 0, W, H * .22], fill=AZUL)
    texto(d, W / 2, H * .115, 'CARROS', 'gotica', H * .13, '#fff')
    g = 5 * S
    d.line([(W * .24, H * .38), (W * .32, H * .38), (W * .40, H * .72), (W * .66, H * .72)], fill=AZUL, width=g)
    d.polygon([(W * .34, H * .44), (W * .74, H * .44), (W * .68, H * .64), (W * .385, H * .64)], outline=AZUL, width=g)
    for k in (.44, .52, .60):
        d.line([W * k, H * .44, W * (k + .01), H * .64], fill=AZUL, width=2 * S)
    for x in (.44, .62):
        d.ellipse([W * x - 6 * S, H * .82 - 6 * S, W * x + 6 * S, H * .82 + 6 * S], fill=AZUL)
    O['s_carros'] = im
    im, d, W, H, r = lien('s_carrega', '#e9b52c')
    d.rectangle([4 * S, 4 * S, W - 4 * S, H - 4 * S], outline='#1d1d1f', width=3 * S)
    texto(d, W / 2, H * .33, 'CÀRREGA I', 'estrecha', H * .24, '#1d1d1f', W * .86)
    texto(d, W / 2, H * .57, 'DESCÀRREGA', 'estrecha', H * .24, '#1d1d1f', W * .86)
    texto(d, W / 2, H * .80, 'no aparqueu', 'gotica', H * .12, '#1d1d1f')
    O['s_carrega'] = im
    im, d, W, H, r = lien('s_reservat', AZUL)
    d.rounded_rectangle([3 * S, 3 * S, W - 3 * S, H - 3 * S], 6 * S, outline='#eef2f4', width=2 * S)
    c = '#ffffff'
    d.ellipse([W * .40, H * .12, W * .52, H * .21], fill=c)
    d.line([(W * .46, H * .22), (W * .47, H * .46), (W * .64, H * .46), (W * .72, H * .66)], fill=c, width=6 * S)
    d.arc([W * .24, H * .34, W * .64, H * .70], 60, 270, fill=c, width=5 * S)
    texto(d, W / 2, H * .85, 'RESERVAT', 'estrecha', H * .11, c, W * .82)
    O['s_reservat'] = im
    im, d, W, H, r = lien('menu_forn', '#26241f')
    for _ in range(60):
        x, y = r.uniform(0, W), r.uniform(0, H)
        d.line([x, y, x + r.uniform(-40, 40) * S, y + r.uniform(-8, 8) * S], fill='#2c2a25', width=3 * S)
    d.rectangle([0, 0, W - 1, H - 1], outline='#8a5a30', width=6 * S)
    texto(d, W / 2, H * .12, 'Forn de Sal', 'mano', H * .12, '#f1e3bd', W * .8)
    for i, (a, c) in enumerate((('marinera', '8,5'), ('escalivada', '9'), ('quatre formatges', '10'), ('de botifarra', '10,5'), ('coca de recapte', '6'), ('coca de Sant Joan', '14'), ('vermut de la casa', '3'))):
        y = H * (.26 + .098 * i)
        texto(d, W * .10, y, a, 'libro', H * .052, '#efe9d8', W * .60, 'lm')
        texto(d, W * .90, y, c, 'libro', H * .056, '#e3b45a', None, 'rm')
    O['menu_forn'] = im
    return O


# ------------------------------------------------------------------------------------------------ fondos de las tiendas y varios
def pared(im, col, lado=.55):
    W, H = im.size
    X, Y = np.meshgrid(np.linspace(-1, 1, W), np.linspace(0, 1, H))
    k = .62 + .50 * np.exp(-((np.abs(X) - lado) / .55) ** 2) * np.exp(-(Y / .8) ** 2)
    a = np.array(rgb(col), np.float32)[None, None] * k[..., None]
    im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))


def fondos():
    O = {}
    im, d, W, H, r = lien('b_perruqueria')
    pared(im, '#d9dedb')
    d.rectangle([0, H * .93, W, H], fill='#6b6358')
    for i in range(3):
        x = W * (.18 + .32 * i)
        d.rounded_rectangle([x - W * .105, H * .10, x + W * .105, H * .62], 10 * S, fill='#fff3d8')
        for y in range(int(H * .125), int(H * .60)):
            t = (y / H - .125) / .475
            d.line([x - W * .092, y, x + W * .092, y], fill=mez('#8fa3ab', '#3f4a50', t))
        d.polygon([(x - W * .05, H * .13), (x - W * .01, H * .13), (x - W * .07, H * .58), (x - W * .092, H * .58), (x - W * .092, H * .40)], fill='#a9bac0')
        d.rectangle([x - W * .12, H * .655, x + W * .12, H * .685], fill='#b98a5c')
        for k in range(7):
            a = x - W * .10 + k * W * .031
            h = r.uniform(.045, .085) * H
            d.rounded_rectangle([a, H * .655 - h, a + W * .018, H * .655], S * 2, fill=r.choice(('#c94b5c', '#2f7f8f', '#f2efe6', '#2a2a2c', '#d9a441')))
        d.rounded_rectangle([x - W * .055, H * .70, x + W * .055, H * .86], 8 * S, fill='#1e2022')
        d.rounded_rectangle([x - W * .062, H * .82, x + W * .062, H * .88], 5 * S, fill='#2c2f33')
        d.rectangle([x - 3 * S, H * .88, x + 3 * S, H * .955], fill='#9aa0a4')
        d.ellipse([x - W * .045, H * .945, x + W * .045, H * .975], fill='#7f858a')
    O['b_perruqueria'] = im
    im, d, W, H, r = lien('b_bicis')
    pared(im, '#b9b09c')
    for y in range(4):
        d.rectangle([0, H * (.06 + .10 * y), W, H * (.065 + .10 * y)], fill='#8f8673')
    for i, (x, y, c) in enumerate(((.20, .30, '#b5382c'), (.52, .24, '#2f6f8f'), (.83, .32, '#e2ae35'), (.34, .74, '#3f7d57'), (.70, .74, '#2a2b2e'))):
        X, Y, R = W * x, H * y, H * .115
        for s in (-1, 1):
            d.ellipse([X + s * R * 1.25 - R, Y - R, X + s * R * 1.25 + R, Y + R], outline='#17181a', width=3 * S)
            for k in range(10):
                a = k * math.pi / 10 + .2
                d.line([X + s * R * 1.25 - math.cos(a) * R, Y - math.sin(a) * R, X + s * R * 1.25 + math.cos(a) * R, Y + math.sin(a) * R], fill='#7f8488', width=max(1, S // 2))
        P = [(X - R * 1.25, Y), (X - R * .45, Y - R * 1.05), (X + R * .85, Y - R * 1.10), (X - R * .10, Y + R * .10), (X - R * 1.25, Y)]
        d.line(P, fill=c, width=3 * S)
        d.line([(X - R * .10, Y + R * .1), (X - R * .55, Y - R * 1.3)], fill=c, width=3 * S)
        d.line([(X + R * 1.25, Y), (X + R * .80, Y - R * 1.35), (X + R * 1.12, Y - R * 1.5)], fill=c, width=3 * S)
        d.line([(X - R * .8, Y - R * 1.32), (X - R * .3, Y - R * 1.32)], fill='#1b1b1d', width=5 * S)
        d.ellipse([X - R * .28, Y - R * .08, X + R * .08, Y + R * .28], outline='#c9ccce', width=2 * S)
    d.rectangle([0, H * .93, W, H], fill='#5a5248')
    for k in range(6):                                             # cubiertas apiladas
        y = H * (.90 - .022 * k)
        d.rounded_rectangle([W * .46, y, W * .56, y + H * .020], 3 * S, fill='#1c1d1f' if k % 2 else '#2a2b2e')
    O['b_bicis'] = im
    im, d, W, H, r = lien('b_fruiteria')
    pared(im, '#c9c6a4')
    d.rectangle([0, 0, W, H * .10], fill='#2e6b45')
    F_ = fruita()
    for j in range(3):
        for i in range(6):
            x0, y0 = W * (.008 + .165 * i), H * (.30 + .225 * j)
            q = F_['f_' + FRUITA[(i * 3 + j * 5) % 8]].resize((int(W * .158), int(H * .165)))
            im.paste(q, (int(x0), int(y0)))
            d.rectangle([x0, y0 + H * .165, x0 + W * .158, y0 + H * .205], fill=tono('#a9793f', r.uniform(.7, 1)))
            d.rectangle([x0 + W * .05, y0 + H * .12, x0 + W * .115, y0 + H * .185], fill='#1f2a22')
            texto(d, x0 + W * .083, y0 + H * .152, f'{r.randint(0, 3)},{r.choice((49, 95, 80, 60))}', 'mano', H * .055, '#f6f2e2')
    for i in range(9):                                             # ristras colgadas
        x = W * (.07 + .11 * i)
        for k in range(5):
            y = H * (.115 + .030 * k)
            q = 4 * S
            c = '#e0cfae' if i % 2 else '#a5342a'
            d.ellipse([x - q + r.uniform(-3, 3) * S, y - q, x + q, y + q], fill=tono(c, r.uniform(.75, 1.05)))
    O['b_fruiteria'] = im
    im, d, W, H, r = lien('b_finques')
    pared(im, '#e4ded0')
    for j in range(3):
        for i in range(6):
            x0, y0 = W * (.02 + .163 * i), H * (.04 + .32 * j)
            w, h = W * .145, H * .285
            d.rectangle([x0, y0, x0 + w, y0 + h], fill='#fbfaf5')
            cel, casa = r.choice(('#9cc3dc', '#c9dbe2', '#e9c9a4')), r.choice(('#efe8d8', '#e0b48a', '#d7dfe0', '#f4f1ea'))
            d.rectangle([x0 + 4 * S, y0 + 4 * S, x0 + w - 4 * S, y0 + h * .58], fill=cel)
            a, e = x0 + w * r.uniform(.14, .26), x0 + w * r.uniform(.70, .86)
            t = y0 + h * r.uniform(.18, .30)
            d.rectangle([a, t, e, y0 + h * .52], fill=casa)
            if r.random() < .6:
                d.polygon([(a - 4 * S, t), (e + 4 * S, t), ((a + e) / 2, t - h * .12)], fill='#a8583c')
            for k in range(3):
                g = a + (e - a) * (.14 + .28 * k)
                d.rectangle([g, t + h * .08, g + w * .09, t + h * .18], fill='#3f5563')
            d.rectangle([x0 + 4 * S, y0 + h * .52, x0 + w - 4 * S, y0 + h * .58], fill='#6f8f4a' if r.random() < .6 else '#4f9ab5')
            texto(d, x0 + w * .5, y0 + h * .69, r.choice(('casa', 'pis', 'àtic', 'local', 'xalet')), 'gotica', h * .11, '#5a3a20')
            texto(d, x0 + w * .5, y0 + h * .85, f'{r.randint(89, 480)}.000 €' if r.random() < .6 else f'{r.randint(5, 14) * 50} €/mes', 'estrecha', h * .14, '#a3271f', w * .9)
    O['b_finques'] = im
    im, d, W, H, r = lien('comptadors', '#c6c5bd')
    for i in range(4):
        x0 = W * (.03 + .24 * i)
        d.rectangle([x0, H * .04, x0 + W * .22, H * .96], fill='#d9d8d0', outline='#8f8e86', width=2 * S)
        d.rounded_rectangle([x0 + W * .03, H * .10, x0 + W * .19, H * .42], 4 * S, fill='#46535a')
        d.rounded_rectangle([x0 + W * .05, H * .15, x0 + W * .17, H * .25], 2 * S, fill='#a9b7a4')
        texto(d, x0 + W * .11, H * .20, f'{r.randint(1000, 98000):05d}', 'tecnica', H * .042, '#1c211c')
        d.rectangle([x0 + W * .05, H * .29, x0 + W * .17, H * .36], fill='#d7d9d5')
        d.ellipse([x0 + W * .10, H * .62, x0 + W * .13, H * .66], fill='#4a4a48')
        d.polygon([(x0 + W * .11, H * .70), (x0 + W * .15, H * .82), (x0 + W * .07, H * .82)], fill='#e3b62f', outline='#1d1d1f')
    a = np.asarray(im, np.float32) * (1 - .28 * np.linspace(0, 1, H)[:, None, None] ** 3)
    O['comptadors'] = Image.fromarray(a.astype(np.uint8))
    im, d, W, H, r = lien('aigua', '#a9c6d4')
    for j in range(3):
        for i in range(6):
            for k in range(2):
                x, y, w, h = W * (.042 + .1667 * i + .083 * k), H * (.325 + .333 * j), W * .080, H * .31
                ampolla(im, d, r, x, y, w, h, '#b9d3de', '#2f78b0', 'AIGUA', '#2f6fb0', .28)
        for i in range(6):
            x = W * .1667 * i
            d.rectangle([x, H * .333 * j, x + S, H * .333 * (j + 1)], fill='#e9f3f7')
        d.rectangle([0, H * .333 * j, W, H * .333 * j + 3 * S], fill='#6b8796')
    O['aigua'] = im
    im, d, W, H, r = lien('caixa_gregal', '#a8814f')
    for _ in range(90):
        y = r.uniform(0, H)
        d.line([0, y, W, y], fill=tono('#a8814f', r.uniform(.93, 1.05)), width=1)
    d.rectangle([0, H * .46, W, H * .54], fill='#c2a06c')
    texto(d, W * .5, H * .26, 'GREGAL', 'gotica', H * .17, '#3f4f6b')
    for k in range(3):
        x = W * (.72 + .08 * k)
        d.polygon([(x, H * .66), (x + W * .025, H * .74), (x - W * .025, H * .74)], fill='#3f4f6b')
        d.rectangle([x - W * .006, H * .74, x + W * .006, H * .84], fill='#3f4f6b')
    texto(d, W * .28, H * .76, 'fràgil', 'gotica', H * .13, '#3f4f6b')
    O['caixa_gregal'] = im
    return O


def main():
    C = {**frentes(), **fruita(), 'm_peix': m_peix(), 'm_carn': m_carn(), 'm_congelats': m_congelats(), **carteles(), **fondos()}
    falta = set(SUPER.celdas) - set(C)
    assert not falta, falta
    at = Image.new('RGB', (SUPER.W, SUPER.H), (90, 88, 84))
    g = SUPER.hueco // 2
    for n, im in C.items():
        x, y, w, h = SUPER.rect[n]
        q = im.resize((w, h), Image.LANCZOS)
        at.paste(q.resize((w + 2 * g, h + 2 * g)), (x - g, y - g))          # sangrado
        at.paste(q, (x, y))
    a = np.asarray(at, np.float32) / 255
    lin = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4).mean((0, 1))
    b = io.BytesIO()
    at.save(b, 'WEBP', quality=80, method=6)
    d = os.path.join(SAL, 'mp_super')
    os.makedirs(d, exist_ok=True)
    f = dict(tile=1.0, surface='wood', tint=True, rough=1.0, normal=1.0, like='estancias', fase2=True, avg=[round(float(v), 4) for v in lin], avgRough=.6, avgMetal=0, maps=['albedo'], files={'albedo': 'albedo.webp'}, src='propio', res=2048)
    for ruta, datos in ((os.path.join(d, 'albedo.webp'), b.getvalue()), (os.path.join(SAL, 'materials.mas.zfase2_super.json'), json.dumps({'mp_super': f}, indent=1).encode())):
        with open(ruta + '.tmp~', 'wb') as s:
            s.write(datos)
        os.replace(ruta + '.tmp~', ruta)
    print(f'mp_super: {SUPER.W} × {SUPER.H}, {len(b.getvalue()) / 1e6:.2f} MB, media {f["avg"]}, ocupado {sum(w * h for w, h, _ in SUPER.celdas.values()) / SUPER.W / SUPER.H:.0%}')
    if '--ver' in sys.argv:
        at.save(sys.argv[sys.argv.index('--ver') + 1])


main()
