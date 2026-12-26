#!/usr/bin/env python3
"""Materiales de la fase 2 de la plaza (mp_*): lo que faltaba para no hacerlo todo de hormigón y chapa oxidada. Original, por cálculo; las de
LIGERAS salen de texturas CC0 que ya usa el proyecto. Sin descargas.

    OMP_NUM_THREADS=3 nice -n 10 python3 -P tools/world/miami_platja/texturas/fase2.py [tabla ondulada ligeras ventanas detalle] [--rapido] [--salida carpeta]
    … fase2.py --ficha          solo las fichas

Deja en el borrador del corte los archivos y `materials.mas.zfase2.json`. Las fichas `de=` no tienen imágenes suyas: leen las de otro material con otros ajustes (0 MB).
También cambia, en materials.mas.texturas.json y esfera.json, la textura de detalle de los mp_* por una de 512 px (`detail/mp_*.jpg`): si se vuelve a pasar procesa.py, hay que
volver a pasar este.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lienzo import F, FUENTE, LUMA, TALLER, TAU, Lienzo, guarda, lin, mezcla, paso, srgb  # noqa: E402
from muros import chorretones  # noqa: E402

C = lambda *v: np.array(v, F)  # noqa: E731
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..'))
PUB = os.path.join(ROOT, 'public', 'assets', 'env', 'textures')
SAL = sys.argv[sys.argv.index('--salida') + 1] if '--salida' in sys.argv else os.path.join(TALLER, 'borrador', 'assets', 'env', 'textures')
RGB = dict(subsampling=0, optimize=True, progressive=True, keep_rgb=True)
FAMILIAS = ('asphalt', 'concrete', 'clay', 'stone', 'wood', 'plaster', 'lona')

FICHAS = {
    # tabla machihembrada de 12,5 cm pintada y vieja. La veta y las juntas corren por U. Teñible: el tinte es la pintura
    'mp_tabla': dict(antitile=[1, 12], tile=1.5, surface='wood', tint=True, rough=1.0, normal=1.0, like='wood', detail='mp_wood', detailTile=0.5, detailStrength=0.35, ormB='height'),
    # chapa ondulada (o minionda) pintada: 13 ondas por metro, la onda corre por V (de arriba abajo). No es metal: de noche un metal sin nada que reflejar sale negro
    'mp_ondulada': dict(tile=1.0, surface='metal', tint=True, rough=1.0, normal=1.0, like='metal_paint', ormB='height'),
    # las del proyecto (Poly Haven, CC0) a menos resolución, con los ajustes de las grandes: pesaban 6,2 MB entre las cuatro
    'mp_teja': dict(pub='roof_tiles', detail='mp_clay'), 'mp_rasilla': dict(pub='terrace', detail='mp_clay'), 'mp_persiana': dict(pub='shutter_metal'), 'mp_grava': dict(pub='gravel'),
    # 16 ventanas con la luz dada: atlas de 4 × 4; el alfa y COLOR_0.a dan la luz, y encima refleja como un cristal
    'mp_ventanas': dict(tile=1.0, surface='glass', tint=True, rough=1.0, normal=1.0, like='mp_ventanas', alfa='emision', avgRough=0.06, avgMetal=0),
    # variantes: las imágenes de otro material con otros ajustes
    'mp_chapa': dict(de='mp_metal_pintado', antitile=True, tile=2.3, surface='metal', tint=True, rough=0.78, normal=0.45, like='metal_paint', contrast=0.22),
    'mp_cesped_pisado': dict(de='mp_cesped', antitile=True, tile=2.0, surface='grass', ground=True, tint=True, rough=1.0, normal=1.0, like='gravel', wear=dict(dirt=0.4, wet=0.8),
                             detail='mp_stone', detailTile=0.38, detailStrength=0.35),
}


def tabla(k):
    L = Lienzo(1.5, 1024 * k, 6101)
    a, n = 0.125, 12
    j = np.floor(L.y / a).astype(np.int32) % n
    q = np.broadcast_to(j, (L.n, L.n))
    v = np.broadcast_to(L.y - (np.floor(L.y / a) + .5) * a, (L.n, L.n)).astype(F)
    borde = a / 2 - np.abs(v)                                              # metros hasta la junta
    P = lambda c: L.por_pieza(q, c, n)  # noqa: E731
    veta = P(L.ruido(0.003, 0.04, 1.0, 0.0, 30.0))
    fib = P(L.ruido(0.0022, 0.006, 0.4, 0.0, 34.0))
    med, fina = L.ruido(0.012, 0.12, 1.7), L.ruido(0.0022, 0.008, 0.5)
    nudo = P(paso(3.0, 3.5, L.ruido(0.02, 0.05, 1.2, 0.0, 1.5)))
    tono = L.az.normal(0, .045, n).astype(F)[q]
    # pintura que falta: manchas largas en el sentido de la veta, más en los cantos, junto a los nudos y en unas tablas más que en otras
    dc = P(L.ruido(0.008, 0.10, 1.3, 0.0, 5.0)) + .55 * L.ruido(0.10, 0.7, 1.9) + .22 * veta + 1.5 * nudo + .9 * paso(.016, .003, borde) + L.az.normal(0, .30, n).astype(F)[q]
    u = float(np.quantile(dc[::4, ::4], .925))
    falta = L.corte(dc, u, .0010)
    fisura = paso(2.0, 2.7, P(L.ruido(0.0024, 0.02, 0.9, 0.0, 40.0))) * paso(-.6, .9, dc)
    falta = np.maximum(falta, fisura * .85)
    canto = L.corte(dc, u - .22, .0012) * (1 - falta)                       # la mano de debajo, alrededor
    junta = paso(.0032, .0012, borde)
    clavo = np.zeros((L.n, L.n), F)
    for i in range(n):
        for x in (.11, .61, 1.11):
            for s in (-1, 1):
                ix, X, Y = L.ventana(x + L.az.normal(0, .004), (i + .5) * a + s * .034 + L.az.normal(0, .002), .008)
                clavo[ix] = np.maximum(clavo[ix], paso(.0036, .0026, np.hypot(X, Y)))
    h = (-.0035 * paso(.007, 0, borde) ** 1.5 - .0030 * junta + .00022 * veta * (.35 + falta) + .00006 * fib - .00030 * falta - .0004 * fisura - .0005 * clavo + .0006 * L.ruido(.1, .7, 2.1)).astype(F)
    col = C(.760, .755, .735) * (1 + tono + .014 * med + .012 * fina + .02 * veta)[..., None]
    sucio = L.rango(L.ruido(0.05, 0.7, 1.8) + .3 * med)
    col = mezcla(col, C(.400, .365, .310), .22 * paso(.45, 1, sucio) + .30 * paso(.020, .002, borde))
    col = mezcla(col, C(.330, .290, .235), chorretones(L, 26, (.10, .6), (.003, .016)) * .30)
    col = mezcla(col, C(.560, .540, .500), canto * .7)
    ma = mezcla(C(.330, .285, .230), C(.205, .165, .125), paso(-.8, 1.2, veta)) * (1 + .10 * fib)[..., None]
    col = mezcla(col, ma, falta)
    col = mezcla(col, C(.150, .115, .085), np.maximum(nudo * .5 * falta, clavo * .8))
    col = mezcla(col, C(.055, .048, .040), junta * .92)
    rug = mezcla(.50 + .03 * fina + .12 * paso(.4, 1, sucio), .86, np.maximum(falta, junta))
    guarda('mp_tabla', L, 1024, h, col, rug, suave=.45, cielo=.010)


def ondulada(k):
    L = Lienzo(1.0, 1024 * k, 6202)
    ond = .5 + .5 * np.cos(TAU * 13 * L.x)                                   # 1 cresta, 0 valle
    ond = np.broadcast_to(ond, (L.n, L.n)).astype(F)
    med, fina = L.ruido(0.012, 0.10, 1.7), L.ruido(0.003, 0.009, 0.5)
    h = (.0095 * ond + .0006 * L.ruido(.15, .6, 2.1)).astype(F)
    col = C(.745, .742, .730) * (1 + .014 * med + .008 * fina)[..., None]
    sucio = L.rango(L.ruido(0.04, 0.6, 1.8, np.pi / 2, 3.0) + .3 * med)
    col = mezcla(col, C(.380, .345, .290), (.12 + .34 * paso(.35, 1, sucio)) * paso(.75, .05, ond))
    ch = chorretones(L, 34, (.15, .8), (.004, .016))
    col = mezcla(col, C(.340, .270, .200), ch * .30)
    oxi = np.zeros((L.n, L.n), F)
    for y in (.23, .73):                                                     # tornillos en una cresta de cada tres, con su reguero
        for i in range(0, 13, 3):
            ix, X, Y = L.ventana(i / 13, y + L.az.normal(0, .002), .016, .10)
            c = paso(.0080, .0062, np.hypot(X, Y))
            h[ix] += .0030 * c
            col[ix] = mezcla(col[ix], C(.42, .40, .37), c * .6)
            r = L.az.uniform(.1, .7) * np.exp(-(X / .0045) ** 2) * paso(.004, .012, Y) * np.clip(1 - Y / .095, 0, 1)
            oxi[ix] = np.maximum(oxi[ix], r)
    col = mezcla(col, C(.300, .150, .070), oxi * .7)
    rug = .46 + .02 * fina + .16 * paso(.4, 1, sucio) + .15 * ch + .2 * oxi
    guarda('mp_ondulada', L, 512, h, col, rug, suave=.4, cielo=.03)


# ------------------------------------------------------------------------------------------------ ventanas encendidas
def _pliegues(w, h, az, claro, oscuro, n):
    """tela con pliegues verticales, w × h"""
    x = np.linspace(0, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]
    f = az.uniform(0, 6, 3)
    p = np.sin(x * n * TAU + 1.3 * np.sin(x * 9 + f[0]) + .25 * np.sin(y * 4 + f[1])) * .5 + .5
    p = .7 * p + .3 * (np.sin(x * n * 2.3 * TAU + f[2]) * .5 + .5)
    return np.asarray(oscuro)[None, None] + (np.asarray(claro) - np.asarray(oscuro))[None, None] * p[..., None]


def _celda(i, az, N=768):
    """una ventana (sRGB 0..1) y su alfa (cuánta luz da)"""
    im = Image.new('RGB', (N, N))
    d = ImageDraw.Draw(im)
    H = lambda s: tuple(int(s[k:k + 2], 16) for k in (1, 3, 5))  # noqa: E731
    e = lambda *q: [int(v * N) for v in q]  # noqa: E731

    def cuarto(pared, techo, lado, suelo, fx=(.12, .88), fy=(.16, .80)):
        d.rectangle(e(0, 0, 1, 1), fill=H(pared))
        d.polygon(e(0, 0, 1, 0, fx[1], fy[0], fx[0], fy[0]), fill=H(techo))
        d.polygon(e(0, 0, fx[0], fy[0], fx[0], fy[1], 0, 1), fill=H(lado))
        d.polygon(e(1, 0, fx[1], fy[0], fx[1], fy[1], 1, 1), fill=H(lado))
        d.polygon(e(0, 1, 1, 1, fx[1], fy[1], fx[0], fy[1]), fill=H(suelo))

    def lampara(x, y, r, col='#fff3d2', cable=True):
        if cable:
            d.line(e(x, 0, x, y - r * .6), fill=H('#6a5238'), width=5)
        d.polygon(e(x - r * .55, y - r * .6, x + r * .55, y - r * .6, x + r, y + r * .5, x - r, y + r * .5), fill=H(col))
    luz, foco, fuera, tela = (.5, .2), .75, 1.0, None
    if i == 0:                                                                # visillo corrido
        tela = [(0, 1, '#f0d9a8', '#b98f58', 11)]
        cuarto('#d9b878', '#c9a868', '#b89458', '#8a6a42')
    elif i == 1:                                                              # visillo y una planta detrás
        cuarto('#e2c388', '#d2b278', '#b89458', '#8a6a42')
        for k in range(26):
            a = az.uniform(-2.7, -.4)
            r = az.uniform(.18, .42)
            x, y = .30 + r * np.cos(a), .92 + r * np.sin(a) * 1.3
            d.line(e(.30, .95, x, y), fill=H('#5c4a2a'), width=9)
            d.ellipse(e(x - .05, y - .028, x + .05, y + .028), fill=H('#5c4a2a'))
        tela = [(0, 1, '#ecd5a4', '#c09a62', 9)]
        fuera = .9
    elif i in (2, 5, 12):                                                     # salón o dormitorio con las cortinas a los lados
        cuarto(*{2: ('#d8b67c', '#c3a26c', '#b08c58', '#7d5c3a'), 5: ('#cfa983', '#bb9a74', '#a07c58', '#6d4e36'), 12: ('#c9b793', '#b8a684', '#9c8a68', '#75603f')}[i])
        if i == 2:
            d.rectangle(e(.30, .56, .78, .80), fill=H('#6f4a38'))
            d.rectangle(e(.27, .62, .33, .84), fill=H('#5c3c2e'))
            d.rectangle(e(.76, .62, .82, .84), fill=H('#5c3c2e'))
            d.rectangle(e(.38, .26, .60, .43), fill=H('#7a5a3a'))
            d.rectangle(e(.40, .28, .58, .41), fill=H('#b9a684'))
            lampara(.70, .24, .085)
            luz = (.70, .26)
        elif i == 5:
            d.rectangle(e(.16, .30, .40, .80), fill=H('#6a4a30'))
            for r in range(5):
                x = .175
                while x < .375:
                    w = az.uniform(.012, .026)
                    d.rectangle(e(x, .32 + r * .095 + az.uniform(0, .02), x + w * .85, .395 + r * .095), fill=H(('#8c4a34', '#b08a4e', '#5f6a58', '#c9b48a', '#74405a')[az.integers(5)]))
                    x += w
            d.rectangle(e(.52, .60, .86, .80), fill=H('#50604a'))
            lampara(.62, .47, .07, cable=False)
            d.line(e(.62, .5, .62, .78), fill=H('#4a3a2a'), width=7)
            luz = (.62, .47)
        else:
            d.rectangle(e(.24, .50, .80, .72), fill=H('#7c5a3c'))
            d.rectangle(e(.22, .68, .82, .86), fill=H('#d8cdb4'))
            lampara(.18, .52, .055, cable=False)
            luz, foco = (.18, .52), .55
        c = {2: ('#c9a070', '#8a6440'), 5: ('#b86a4a', '#6e3826'), 12: ('#a8a890', '#6c6c58')}[i]
        tela = [(0, .20, *c, 3), (.82 if i != 5 else .70, 1, *c, 3)]
    elif i == 3:                                                              # veneciana
        cuarto('#ecd09a', '#dcbf88', '#c0a068', '#a07c50')
        lampara(.5, .22, .09)
        for k in range(26):
            y = k / 26
            d.rectangle(e(0, y, 1, y + .021), fill=H('#8d7752'))
            d.rectangle(e(0, y, 1, y + .006), fill=H('#c7ad7c'))
        for x in (.2, .8):
            d.line(e(x, 0, x, 1), fill=H('#7a6546'), width=4)
    elif i == 4:                                                              # estor a media altura
        cuarto('#d6b98a', '#c0a478', '#a88a5e', '#6e553a')
        d.rectangle(e(.20, .62, .55, .86), fill=H('#74553a'))
        lampara(.40, .52, .06, cable=False)
        d.rectangle(e(0, 0, 1, .46), fill=H('#e9cd98'))
        d.rectangle(e(0, .44, 1, .47), fill=H('#a07f50'))
        luz = (.40, .46)
    elif i == 6:                                                              # cocina
        cuarto('#dcd9c4', '#e6e2cc', '#c8c4ac', '#8f8a78')
        for x in np.arange(.12, .88, .048):
            d.line(e(x, .40, x, .60), fill=H('#c2beaa'), width=2)
        for y in np.arange(.40, .61, .05):
            d.line(e(.12, y, .88, y), fill=H('#c2beaa'), width=2)
        for x in (.13, .29, .61, .75):
            d.rectangle(e(x, .17, x + .145, .39), fill=H('#a3713f'))
            d.rectangle(e(x + .012, .185, x + .133, .375), fill=H('#b27f4a'))
        d.polygon(e(.45, .22, .60, .22, .60, .36, .45, .36), fill=H('#98989a'))
        d.rectangle(e(.10, .60, .90, .64), fill=H('#6c6860'))
        d.rectangle(e(.12, .64, .88, .84), fill=H('#a3713f'))
        for x, c in ((.2, '#b8432e'), (.27, '#d8d4c0'), (.68, '#4d6b46'), (.74, '#c79a3c')):
            d.rectangle(e(x, .53, x + .035, .60), fill=H(c))
        luz, foco = (.5, .12), 1.1
    elif i == 7:                                                              # solo la tele
        cuarto('#5a6f96', '#465a80', '#3c4c70', '#28324c')
        d.rectangle(e(.22, .60, .70, .86), fill=H('#1c2234'))
        d.ellipse(e(.40, .47, .50, .62), fill=H('#1c2234'))
        tela = [(0, .16, '#54668c', '#2c3854', 3)]
        luz, foco, fuera = (.86, .55), .5, .55
    elif i == 8:                                                              # biblioteca
        cuarto('#c8a06a', '#b08c5c', '#94703f', '#6b4c2e')
        for r in range(6):
            y = .16 + r * .125
            d.rectangle(e(.14, y + .105, .86, y + .12), fill=H('#6b4527'))
            x = .15
            while x < .84:
                w, a = az.uniform(.012, .030), az.uniform(.055, .098)
                if az.random() < .9:
                    d.rectangle(e(x, y + .105 - a, x + w * .88, y + .105), fill=H(('#8a3b2c', '#b98d46', '#4f6354', '#d0bd92', '#6b3f55', '#3f5570', '#a86a3a')[az.integers(7)]))
                x += w
        for x in (.14, .38, .62, .86):
            d.rectangle(e(x - .006, .16, x + .006, .88), fill=H('#6b4527'))
    elif i == 9:                                                              # cortina gruesa con una rendija
        cuarto('#efd49c', '#e0c48c', '#c0a068', '#a07c50')
        tela = [(0, .46, '#a4533a', '#5a2418', 6), (.53, 1, '#a4533a', '#5a2418', 6)]
        fuera = .55
    elif i == 10:                                                             # pasillo con la puerta del fondo
        cuarto('#b99a70', '#c9aa7c', '#a08058', '#6a5036', (.28, .72), (.24, .74))
        d.rectangle(e(.41, .34, .59, .74), fill=H('#f2dcae'))
        d.rectangle(e(.43, .36, .57, .74), fill=H('#e2c68e'))
        d.rectangle(e(.06, .44, .14, .60), fill=H('#7a5a3a'))
        luz, foco = (.5, .5), .4
    elif i == 11:                                                             # baño, cristal esmerilado
        cuarto('#dfe6dc', '#d6ded6', '#c2ccc4', '#a4b0aa')
        d.ellipse(e(.30, .40, .62, .95), fill=H('#a8b8b6'))
        luz, foco, fuera = (.55, .2), 1.0, .8
    elif i == 13:                                                             # oficina con tubos
        cuarto('#cfd6d4', '#dde2dd', '#b4bcba', '#80867f')
        for x in (.30, .56):
            d.polygon(e(x, .04, x + .14, .04, x + .11, .13, x + .03, .13), fill=H('#ffffff'))
        d.rectangle(e(.16, .44, .40, .80), fill=H('#8d9694'))
        for y in (.53, .62, .71):
            d.line(e(.16, y, .40, y), fill=H('#6d7674'), width=4)
        d.rectangle(e(.50, .60, .88, .63), fill=H('#8a6a48'))
        d.rectangle(e(.62, .46, .76, .58), fill=H('#30363a'))
        luz, foco = (.5, .06), 1.2
    elif i == 14:                                                             # hueco de la escalera
        cuarto('#d4c094', '#c8b488', '#b09c70', '#857250')
        for k in range(9):
            x, y = .06 + k * .095, .92 - k * .085
            d.rectangle(e(x, y, x + .10, 1), fill=H('#94805a'))
            d.line(e(x + .05, y - .22, x + .05, y), fill=H('#4c4438'), width=5)
        d.line(e(.08, .70, .92, -.05), fill=H('#4c4438'), width=11)
        d.ellipse(e(.62, .10, .74, .16), fill=H('#fff6da'))
        luz = (.68, .13)
    else:                                                                     # casi a oscuras: la luz viene de otra habitación
        cuarto('#6a5236', '#54422c', '#443422', '#2e2318')
        d.polygon(e(.60, .26, .78, .30, .78, .84, .60, .80), fill=H('#eccb8c'))
        d.rectangle(e(.16, .56, .46, .82), fill=H('#33261a'))
        luz, foco, fuera = (.69, .55), .35, .7
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(N / 230)), F) / 255
    y, x = np.mgrid[0:N, 0:N].astype(F) / N
    r = np.hypot(x - luz[0], (y - luz[1]) * 1.1)
    a = a * np.clip(1.22 * np.exp(-(r / foco) ** 2 * .9) + .28, 0, 1.25)[..., None]
    for x0, x1, claro, oscuro, n in tela or ():
        i0, i1 = int(x0 * N), int(x1 * N)
        t = _pliegues(i1 - i0, N, az, np.array(H(claro)) / 255, np.array(H(oscuro)) / 255, n)
        lo = np.clip(1.15 * np.exp(-(np.hypot(x[:, i0:i1] - luz[0], y[:, i0:i1] - luz[1] - .15) / .9) ** 2) + .25, 0, 1.15)[..., None]
        k = .80 if (x0, x1) == (0, 1) else 1.0                                # el visillo deja ver algo de lo de detrás
        a[:, i0:i1] = a[:, i0:i1] * (1 - k) + t * lo * k
        if x0 > 0:
            a[:, i0:i0 + 6] *= .55
        if x1 < 1:
            a[:, i1 - 6:i1] *= .55
    m = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))               # sombra del marco y del dintel
    a *= (.55 + .45 * paso(0, .05, m))[..., None] * (.72 + .28 * paso(0, .16, y))[..., None]
    a = a / np.maximum(1, a.max(-1, keepdims=True) * .30 + .76)       # lo más claro no llega a blanco: conserva su color
    return np.clip(a, 0, 1), np.clip(fuera * np.ones((N, N), F), 0, 1)


def ventanas(k):
    R = np.zeros((1024, 1024, 4), np.uint8)
    for i in range(16):
        a, m = _celda(i, np.random.default_rng(6300 + i))
        c = Image.fromarray((np.dstack([a, m]) * 255 + .5).astype(np.uint8), 'RGBA').resize((256, 256), Image.LANCZOS)
        R[(i // 4) * 256:(i // 4 + 1) * 256, (i % 4) * 256:(i % 4 + 1) * 256] = np.asarray(c)
    im = Image.fromarray(R, 'RGBA')
    escribe('mp_ventanas/albedo.webp', webp(im, 84))
    c = lin_(np.asarray(im, F)[..., :3] / 255)
    print('mp_ventanas: media', c.mean((0, 1)))


def lin_(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


LIGERAS = {   # nueva: (de cuál sale, lado del color, de la normal y del orm, calidades, saturación, luminancia media o None)
    'mp_teja': ('roof_tiles', 1024, 768, 384, 80, 74, 74, .72, None), 'mp_rasilla': ('terrace', 1024, 1024, 512, 74, 68, 70, 1, None),
    'mp_persiana': ('shutter_metal', 768, 768, 256, 80, 76, 74, 1, None), 'mp_grava': ('gravel', 768, 640, 256, 66, 62, 66, 1, None),
}


def ligeras(k):
    """Las grandes que solo se ven en cubiertas, cierres y balasto, con los píxeles que hacen falta."""
    for m, (de, ra, rn, ro, qa, qn, qo, sat, lum) in LIGERAS.items():
        a = np.asarray(Image.open(os.path.join(PUB, de, 'albedo.webp')).convert('RGB').resize((ra, ra), Image.LANCZOS), F) / 255
        if sat != 1:                                                            # la teja de la foto era naranja viva; la de aquí tira a paja y a gris
            c = lin_(a)
            y = (c @ LUMA)[..., None]
            a = srgb(np.clip(y + (c - y) * sat, 0, 1))
        escribe(f'{m}/albedo.webp', webp(Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)), qa))
        n = np.asarray(Image.open(os.path.join(PUB, de, 'normal.jpg')).convert('RGB').resize((rn, rn), Image.LANCZOS)).copy()
        n[..., 2] = 255
        escribe(f'{m}/normal.jpg', jpg(Image.fromarray(n), qn))
        escribe(f'{m}/orm.jpg', jpg(Image.open(os.path.join(PUB, de, 'orm.jpg')).convert('RGB').resize((ro, ro), Image.BOX), qo))


def detalle(k):
    """Las texturas de detalle, a 512 px solo para los mp_*: se repiten cada 45 cm (1.100 px/m) y a menos de 2 m el motor suma otra octava a 3.600 px/m."""
    for f in FAMILIAS:
        o = next(p for p in (os.path.join(SAL, 'detail', f + '.jpg'), os.path.join(PUB, 'detail', f + '.jpg')) if os.path.exists(p))
        a = np.asarray(Image.open(o).convert('RGB'), F)
        b = np.asarray(Image.open(o).convert('RGB').resize((512, 512), Image.LANCZOS), F)
        g = np.clip(a.std((0, 1)) / np.maximum(b.std((0, 1)), 1e-3), 1, 1.6)       # al reducir se pierde el grano más fino: se le devuelve la fuerza al que queda
        b = np.clip((b - b.mean((0, 1))) * g + a.mean((0, 1)), 0, 255)
        escribe(f'detail/mp_{f}.jpg', jpg(Image.fromarray((b + .5).astype(np.uint8)), 84))


def webp(im, q):
    s = io.BytesIO()
    im.save(s, 'WEBP', quality=q, method=6, exact=True, alpha_quality=60)
    return s.getvalue()


def jpg(im, q):
    s = io.BytesIO()
    im.save(s, 'JPEG', quality=q, **RGB)
    return s.getvalue()


def escribe(ruta, datos):
    p = os.path.join(SAL, ruta)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp~', 'wb') as f:
        f.write(datos)
    os.replace(p + '.tmp~', p)
    print(f'  {ruta}: {len(datos) / 1e3:.0f} KB', flush=True)


def comprime(mat, qa, qn, qo, orm):
    f = lambda k: os.path.join(FUENTE, f'{mat}_{k}.png')  # noqa: E731
    n = np.asarray(Image.open(f('nor')).convert('RGB')).copy()
    n[..., 2] = 255                                                             # la Z la rehace el motor
    escribe(f'{mat}/albedo.webp', webp(Image.open(f('diff')), qa))
    escribe(f'{mat}/normal.jpg', jpg(Image.fromarray(n), qn))
    escribe(f'{mat}/orm.jpg', jpg(Image.open(f('orm')).resize((orm, orm), Image.BOX), qo))


def fichas():
    publicas, otros = json.load(open(os.path.join(PUB, 'materials.json'))), {}
    publicas = publicas.get('materials', publicas)
    for a in ('texturas', 'esfera'):
        p = os.path.join(SAL, f'materials.mas.{a}.json')
        if not os.path.exists(p):
            continue
        j = json.load(open(p))
        for v in j.values():
            if v.get('detail') in FAMILIAS:
                v['detail'] = 'mp_' + v['detail']
        with open(p + '.tmp~', 'w') as f:
            json.dump(j, f, indent=1, ensure_ascii=False)
        os.replace(p + '.tmp~', p)
        otros.update(j)
    out = {}
    for k, v in FICHAS.items():
        v = dict(v, fase2=True)
        de, pub = v.pop('de', None), v.pop('pub', None)
        if pub:
            v = {**{q: x for q, x in publicas[pub].items() if q not in ('albedoGain', 'src', 'res')}, **v, 'like': pub}
        if de:
            o = otros[de]
            v.update({q: o[q] for q in ('avg', 'avgRough', 'avgMetal', 'maps', 'ormB', 'src', 'res') if q in o}, files={q: f'../{de}/{n}' for q, n in o['files'].items()})
        else:
            fs = {q: next((n for n in (f'{q}.webp', f'{q}.jpg') if os.path.exists(os.path.join(SAL, k, n))), None) for q in ('albedo', 'normal', 'orm')}
            fs = {q: n for q, n in fs.items() if n}
            if not fs:
                continue
            im = Image.open(os.path.join(SAL, k, fs['albedo'])).convert('RGB')
            c = lin_(np.asarray(im.resize((256, 256), Image.BOX), np.float64) / 255)
            v.update(avg=[round(float(q), 4) for q in c.mean((0, 1))], maps=list(fs), files=fs, src=publicas[pub]['src'] if pub else 'propio', res=im.size[0])
            if 'orm' in fs:
                m = np.asarray(Image.open(os.path.join(SAL, k, fs['orm'])).convert('RGB'), F) / 255
                v.update(avgRough=round(float(m[..., 1].mean()), 3), avgMetal=round(float(m[..., 2].mean()), 3) if v.get('ormB') == 'metal' else 0)
        out[k] = v
    p = os.path.join(SAL, 'materials.mas.zfase2.json')
    with open(p + '.tmp~', 'w') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    os.replace(p + '.tmp~', p)
    print(f'materials.mas.zfase2.json: {", ".join(out)}')


if __name__ == '__main__':
    TODO = dict(tabla=tabla, ondulada=ondulada, ligeras=ligeras, ventanas=ventanas, detalle=detalle)
    a = [v for v in sys.argv[1:] if v in TODO]
    if '--ficha' not in sys.argv:
        for v in a or TODO:
            TODO[v](1 if '--rapido' in sys.argv else 2)
            if v == 'tabla':
                comprime('mp_tabla', 82, 72, 72, 512)
            elif v == 'ondulada':
                comprime('mp_ondulada', 84, 84, 80, 256)
    fichas()
