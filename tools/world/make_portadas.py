"""18 portadas de revista y tebeo inventadas para el quiosco: franja del pie del atlas «estancias» (atlas_interiores.uv_portada).

pinta(img) las dibuja sobre el atlas ya pintado; make_interiores.py la llama al terminar.
Suelto (repinta solo la franja): python3 -P tools/world/make_portadas.py
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_interiores as AI  # noqa: E402

GEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_gen')
FT = {'negra': '/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf', 'estrecha': '/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Bold.otf',
      'serif': '/usr/share/fonts/opentype/urw-base35/P052-Bold.otf', 'letra': '/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf',
      'texto': '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'}
K = 6                                     # se dibuja a 6x y se reduce

# título, letra, color del título, fondo (arriba, abajo), dibujo, titulares
T = [
    ('BARRIO', 'negra', '#d8241c', ('#cfe0ea', '#f3e6cf'), 'cara', ('Las fiestas, día a día', 'Hablan los vecinos', '¿Y el ascensor?')),
    ('RUEDAS', 'estrecha', '#ffffff', ('#1d2b44', '#8a96a5'), 'coche', ('Prueba: el nuevo familiar', '12 frenos a examen', 'Cambiar el aceite')),
    ('Fogones', 'letra', '#7a1f16', ('#f4e4c1', '#e2b877'), 'plato', ('30 guisos de cuchara', 'El arroz, en su punto', 'Postres sin horno')),
    ('RUMBO SUR', 'negra', '#ffffff', ('#3f86bd', '#e8d9b0'), 'mar', ('Calas sin coche', 'Dormir en un faro', 'Tres rutas a pie')),
    ('PROBETA', 'estrecha', '#e7f04a', ('#141a2c', '#2c4f7c'), 'atomo', ('¿Hay alguien ahí?', 'El cerebro dormido', 'Así ve una abeja')),
    ('percha', 'serif', '#1a1a1a', ('#ead9d6', '#c9a9a6'), 'cara', ('Vuelve el lino', 'Un armario, diez días', 'Botas de siempre')),
    ('Dedal', 'letra', '#3a5a40', ('#f6efe2', '#d9c7b8'), 'ovillo', ('Patrones incluidos', 'Colcha paso a paso', 'Punto de arroz')),
    ('CANTERA', 'negra', '#ffe14a', ('#0f5d34', '#6fae5a'), 'balon', ('El derbi del barrio', 'Entrevista al utillero', 'Póster central')),
    ('CRUCES', 'negra', '#111111', ('#ffffff', '#e9e9e4'), 'rejilla', ('120 pasatiempos', 'Letra grande', 'Soluciones dentro')),
    ('PARCELA', 'serif', '#ffffff', ('#5f8f3f', '#c7cf7a'), 'casa', ('El huerto en enero', 'Podar sin miedo', 'Una pérgola fácil')),
    ('ANZUELO', 'estrecha', '#ffffff', ('#0f4c6b', '#5fa7b8'), 'pez', ('Lubinas al amanecer', 'Nudos que aguantan', 'Cebos caseros')),
    ('MONTE', 'negra', '#f7f3e6', ('#7da3c7', '#4c6246'), 'monte', ('Primera nieve', 'Botas a prueba', 'El refugio perdido')),
    ('Antaño', 'serif', '#5a2d0c', ('#d9c39a', '#b08f5c'), 'torre', ('La Vía de la Plata', 'Oficios que se van', 'Un castillo en venta')),
    ('TEBEÍN', 'negra', '#e3262e', ('#ffd83a', '#ffb52e'), 'bicho', ('¡Aventura completa!', 'Con pegatinas', 'Nº extra')),
    ('SOPAS', 'negra', '#0b4fa0', ('#fff7d1', '#ffe9a0'), 'rejilla', ('Palabras escondidas', '80 páginas', 'Nivel fácil')),
    ('SANO', 'estrecha', '#ffffff', ('#c8452f', '#f0b08a'), 'fruta', ('Dormir de un tirón', 'La espalda, sin dolor', 'Andar cada día')),
    ('ESTANCIA', 'serif', '#2b2b2b', ('#efe9df', '#c9bda9'), 'sillon', ('Salones pequeños', 'Pintar una puerta', 'Luz para leer')),
    ('QUINCENA', 'negra', '#ffffff', ('#9a1420', '#3b0b10'), 'cara', ('Lo que nadie contó', 'La boda del año', 'Horóscopo')),
]


def _dibujo(d, img, q, W, H, r):
    """Ilustración de la portada (q) en la mitad central; formas grandes: a este tamaño solo se lee la mancha."""
    cx, cy, s = W * r.uniform(.44, .56), H * .56, W / 100
    e = lambda x, y, a, b, c: d.ellipse((cx + (x - a) * s, cy + (y - b) * s, cx + (x + a) * s, cy + (y + b) * s), fill=c)
    p = lambda pts, c: d.polygon([(cx + x * s, cy + y * s) for x, y in pts], fill=c)
    b = lambda x0, y0, x1, y1, c, k=0: d.rounded_rectangle((cx + x0 * s, cy + y0 * s, cx + x1 * s, cy + y1 * s), k * s, fill=c)
    if q == 'cara':
        piel, pelo, ropa = r.choice(('#d9a887', '#b98260', '#e6bd9c')), r.choice(('#2c1c14', '#5b3a22', '#a9712f')), r.choice(('#24506e', '#8c2f39', '#e8e2d4', '#33513a'))
        e(0, -6, 25, 32, pelo); p([(-44, 62), (-30, 34), (-9, 26), (9, 26), (30, 34), (44, 62)], ropa); b(-8, 14, 8, 32, piel); e(0, -4, 18, 23, piel)
        p([(-20, -10), (-14, -28), (6, -30), (20, -12), (12, -20), (-8, -18)], pelo)
        for x in (-7, 7):
            e(x, -5, 3, 1.6, '#f4efe8'); e(x, -5, 1.5, 1.5, '#241a14'); b(x - 4, -10, x + 4, -8.8, pelo)
        p([(-6, 9), (6, 9), (0, 13)], '#a8453f')
    elif q == 'coche':
        c = r.choice(('#b3231d', '#d8dadd'))
        b(-44, 4, 44, 24, c, 6); p([(-26, 5), (-16, -12), (18, -12), (32, 5)], c); p([(-21, 4), (-13, -8), (0, -8), (0, 4)], '#26323d'); p([(3, 4), (3, -8), (16, -8), (26, 4)], '#26323d')
        for x in (-26, 26):
            e(x, 24, 9, 9, '#15161a'); e(x, 24, 5, 5, '#a9adb3')
    elif q in ('plato', 'fruta'):
        e(0, 8, 42, 34, '#f4f1ea'); e(0, 8, 32, 25, '#e2ded4' if q == 'plato' else '#f6e9d8')
        cs = ('#c65a1e', '#8f2f16', '#e0a03a', '#4e7a2c') if q == 'plato' else ('#e2571f', '#f0a21f', '#7fa83a', '#c42a35')
        for _ in range(26):
            a, m = r.uniform(0, 6.28), r.uniform(0, 1) ** .5
            e(27 * m * math.cos(a), 8 + 20 * m * math.sin(a), *(r.uniform(3, 7),) * 2, r.choice(cs))
    elif q == 'mar':
        b(-70, 6, 70, 40, '#1f6f94'); p([(-70, 40), (70, 26), (70, 90), (-70, 90)], '#e4cf9c'); p([(-10, 6), (-10, -30), (18, 6)], '#f7f5ee'); p([(-22, 8), (22, 8), (14, 15), (-14, 15)], '#8a2b22')
    elif q == 'atomo':
        for k in range(3):
            t = Image.new('RGBA', img.size); td = ImageDraw.Draw(t)
            td.ellipse((cx - 42 * s, cy - 15 * s, cx + 42 * s, cy + 15 * s), outline='#9fe0ff', width=int(2 * s)); t = t.rotate(60 * k, center=(cx, cy)); img.paste(t, (0, 0), t)
        e(0, 0, 9, 9, '#ff8a3c')
    elif q == 'ovillo':
        e(0, 8, 32, 32, '#b5525c')
        for k in range(16):
            a = k * .42
            d.arc((cx - 32 * s, cy + (8 - 32 * abs(math.cos(a))) * s, cx + 32 * s, cy + (8 + 32 * abs(math.cos(a))) * s), 20 * k, 20 * k + 170, fill='#d98a90', width=int(s))
        d.line((cx - 40 * s, cy - 24 * s, cx + 30 * s, cy + 36 * s), fill='#d9c08a', width=int(3 * s))
    elif q == 'balon':
        b(-70, 34, 70, 90, '#3f7d38'); e(4, 10, 24, 24, '#f2f0ea')
        for x, y in ((4, 10), (-14, -2), (20, -4), (-8, 28), (22, 24)):
            p([(x + 7 * math.cos(k * 1.257), y + 7 * math.sin(k * 1.257)) for k in range(5)], '#1b1b1b')
    elif q == 'rejilla':
        n = 9
        for i in range(n):
            for j in range(n):
                x, y = -36 + i * 8, -24 + j * 8
                b(x, y, x + 7.2, y + 7.2, '#111' if r.random() < .2 else '#fdfcf6')
    elif q == 'casa':
        b(-28, -4, 28, 32, '#f3ead6'); p([(-36, -2), (0, -28), (36, -2)], '#a5482b'); b(-6, 12, 6, 32, '#4d331e')
        for _ in range(30):
            e(r.uniform(-55, 55), r.uniform(28, 42), 5, 4, r.choice(('#3d6b2c', '#5b8b35', '#d9536a')))
    elif q == 'pez':
        e(-4, 6, 34, 15, '#aab9c0'); p([(26, 6), (46, -10), (46, 22)], '#8a9ba5'); e(-26, 2, 2.5, 2.5, '#111'); p([(-14, -8), (8, -20), (16, -6)], '#7c8d97')
    elif q == 'monte':
        p([(-70, 40), (-30, -18), (-6, 14), (16, -30), (70, 40)], '#5a6470'); p([(4, -8), (16, -30), (32, -8), (22, -12), (14, -4)], '#f4f7fa'); p([(-40, -4), (-30, -18), (-20, -5), (-30, -9)], '#f4f7fa')
        p([(-70, 40), (70, 30), (70, 90), (-70, 90)], '#33482f')
    elif q == 'torre':
        b(-16, -26, 16, 40, '#8c6b44'); [b(x, -34, x + 7, -24, '#8c6b44') for x in (-18, -5, 9)]; b(-5, 18, 5, 40, '#3a2614'); b(-2, -10, 2, 0, '#3a2614')
    elif q == 'bicho':
        e(0, 8, 30, 30, '#3fa34d')
        for x in (-10, 11):
            e(x, -4, 9, 11, '#fff'); e(x + 2, -2, 3.5, 4.5, '#111')
        d.arc((cx - 16 * s, cy + 2 * s, cx + 16 * s, cy + 28 * s), 10, 170, fill='#111', width=int(2.5 * s)); b(-2, -40, 2, -20, '#3fa34d'); e(0, -42, 5, 5, '#e3262e')
    else:
        b(-30, -2, 30, 28, '#7a8f6a', 7); b(-24, -26, 24, 12, '#8ba17a', 8); b(-38, 4, -26, 30, '#6d815e', 5); b(26, 4, 38, 30, '#6d815e', 5); b(40, -34, 42, 34, '#3a2d22'); p([(30, -34), (52, -34), (47, -50), (35, -50)], '#f3dfae')


def _portada(i):
    t, letra, ct, (f0, f1), q, tit = T[i]
    r = random.Random(1000 + i)
    w, h = AI.PORTADA_PX
    W, H = w * K, h * K
    c = lambda x: np.array([int(x[j:j + 2], 16) for j in (1, 3, 5)], float)
    g = np.linspace(0, 1, H)[:, None, None]
    im = Image.fromarray(np.uint8(np.broadcast_to(c(f0) * (1 - g) + c(f1) * g, (H, W, 3)))).convert('RGB')
    d = ImageDraw.Draw(im)
    _dibujo(d, im, q, W, H, r)
    im = im.filter(ImageFilter.GaussianBlur(K * .5))
    d = ImageDraw.Draw(im)
    n = 40 * K
    while ImageFont.truetype(FT[letra], n).getlength(t) > W * .92:
        n -= 2
    f = ImageFont.truetype(FT[letra], n)
    x0, y0, x1, y1 = f.getbbox(t)
    d.text(((W - x1 - x0) / 2, H * .035 - y0), t, font=f, fill=ct)
    lum = (c(f1) @ (.3, .59, .11)) / 255
    y = H * .74
    for k, l in enumerate(tit):
        fl = ImageFont.truetype(FT['texto'], int((8.4 if k == 0 else 6.2) * K))
        while fl.getlength(l) > W * .88:
            fl = ImageFont.truetype(FT['texto'], fl.size - 1)
        x = W * .05
        if k == 0:
            d.rectangle((x - 3 * K, y - K, x + fl.getlength(l) + 3 * K, y + fl.size * 1.15 + K), fill=ct if ct != '#ffffff' else '#c3201f')
        d.text((x, y), l, font=fl, fill='#ffffff' if (k == 0 and ct not in ('#ffe14a', '#e7f04a', '#f7f3e6')) or (k and lum < .55) else '#161616')
        y += fl.size * 1.45
    d.rectangle((W * .74, H * .885, W * .95, H * .965), fill='#ffffff')
    for k in range(22):
        if r.random() < .6:
            d.rectangle((W * (.76 + k * .008), H * .895, W * (.76 + k * .008) + r.choice((2, 3, 4)), H * .955), fill='#111')
    a = np.asarray(im.resize((w, h), Image.LANCZOS), float)
    z = np.random.default_rng(i)
    a = a * (1 + z.normal(0, .018, (h, w, 1)))
    a = 255 * (.045 + .87 * a / 255)                                   # tinta sobre papel: ni negro ni blanco puros
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


def pinta(img):
    """Dibuja la franja sobre el atlas (PIL RGB de 2048²) y devuelve el mismo objeto."""
    w, h = AI.PORTADA_PX
    G = AI.HUECO
    for i in range(AI.PORTADAS):
        p = _portada(i)
        x = G + i * (w + G)
        img.paste(p.resize((w + G, h + G)), (x - G // 2, AI.PORTADA_Y - G // 2))
        img.paste(p, (x, AI.PORTADA_Y))
    return img


if __name__ == '__main__':
    f = os.path.join(GEN, 'estancias_albedo.png')
    pinta(Image.open(f).convert('RGB')).save(f)
    print('portadas en', f)
