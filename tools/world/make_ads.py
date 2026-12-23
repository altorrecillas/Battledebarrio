"""Carteles de la marquesina del autobús (mupi retroiluminado) y franja de la parada. Todo inventado aquí:
marcas, textos y dibujos propios (sin imágenes de terceros).

  _gen/ads_albedo.png  2048 x 2048 RGB (matlib 'ads'; UV con v hacia arriba desde el pie de la imagen)
      A  x 0-1024,    y 0-1536     anuncio «Horchata La Huertana»       uv (0,0.25)-(0.5,1)
      B  x 1024-2048, y 0-1536     cartel de la verbena del barrio      uv (0.5,0.25)-(1,1)
      C  x 0-2048,    y 1536-1792  franja de la parada (líneas 14, 27, N3) uv (0,0.125)-(1,0.25)
      D  x 0-2048,    y 1792-2048  plano de líneas con horario           uv (0,0)-(1,0.125)

Run: python3 -P tools/world/make_textures.py ads
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, '_gen')
FONTS = {
    'script': '/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf',
    'bold': '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    'narrow': '/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Bold.otf',
    'serif': '/usr/share/fonts/opentype/urw-base35/P052-Bold.otf',
    'sans': '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    'cond': '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',
}


def F(key, size):
    return ImageFont.truetype(FONTS[key], int(size))


def fit(key, text, max_w, max_h):
    s = int(max_h)
    while s > 8:
        f = F(key, s)
        b = f.getbbox(text)
        if b[2] - b[0] <= max_w and b[3] - b[1] <= max_h:
            return f
        s -= 2
    return F(key, 8)


def text_c(d, box, text, f, fill, shadow=None, off=4):
    x0, y0, x1, y1 = box
    b = d.textbbox((0, 0), text, font=f)
    w, h = b[2] - b[0], b[3] - b[1]
    x = (x0 + x1 - w) / 2 - b[0]
    y = (y0 + y1 - h) / 2 - b[1]
    if shadow:
        d.text((x + off, y + off), text, font=f, fill=shadow)
    d.text((x, y), text, font=f, fill=fill)


def vgrad(w, h, top, bot):
    t = np.linspace(0.0, 1.0, h)[:, None, None]
    a = np.array(top, np.float64)[None, None, :] * (1 - t) + np.array(bot, np.float64)[None, None, :] * t
    return Image.fromarray(np.repeat(a, w, axis=1).astype(np.uint8), 'RGB')


def print_grain(img, rng, k=5.0):
    a = np.asarray(img).astype(np.float64)
    a += rng.normal(0.0, k, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGB')


# ------------------------------------------------------------------------------------------ A: horchata
def poster_horchata(rng):
    W, H = 1024, 1536
    img = vgrad(W, H, (248, 236, 211), (231, 132, 46))
    d = ImageDraw.Draw(img, 'RGBA')
    # sol de verano tras el vaso
    for r, a in ((430, 60), (360, 70), (300, 90)):
        d.ellipse((512 - r, 820 - r, 512 + r, 820 + r), fill=(255, 226, 150, a))
    # mesa
    d.rectangle((0, 1200, W, 1400), fill=(176, 92, 40))
    d.rectangle((0, 1200, W, 1212), fill=(205, 120, 60))
    # vaso alto: cuerpo de horchata con degradado y brillo
    top_y, bot_y, tw, bw = 470, 1190, 330, 250
    glass = Image.new('L', (W, H), 0)
    ImageDraw.Draw(glass).polygon([(512 - tw / 2, top_y), (512 + tw / 2, top_y), (512 + bw / 2, bot_y), (512 - bw / 2, bot_y)], fill=255)
    body = vgrad(W, H, (250, 246, 236), (228, 214, 186))
    img.paste(body, (0, 0), glass)
    d = ImageDraw.Draw(img, 'RGBA')
    d.polygon([(512 - tw / 2, top_y), (512 + tw / 2, top_y), (512 + tw / 2 - 8, top_y + 70), (512 - tw / 2 + 8, top_y + 70)],
              fill=(255, 255, 255, 120))                                  # espuma / borde
    d.polygon([(512 - tw / 2 + 34, top_y + 90), (512 - tw / 2 + 64, top_y + 90), (512 - bw / 2 + 58, bot_y - 40),
               (512 - bw / 2 + 32, bot_y - 40)], fill=(255, 255, 255, 110))  # brillo del cristal
    d.line([(512 - tw / 2, top_y), (512 - bw / 2, bot_y)], fill=(150, 120, 90, 160), width=5)
    d.line([(512 + tw / 2, top_y), (512 + bw / 2, bot_y)], fill=(150, 120, 90, 160), width=5)
    d.rectangle((512 - bw / 2, bot_y - 6, 512 + bw / 2, bot_y + 6), fill=(140, 110, 80, 200))
    # cubitos de hielo asomando
    for (cx, cy, s, ang) in ((450, 470, 70, 12), (540, 455, 64, -18), (600, 482, 54, 30)):
        pts = []
        for k in range(4):
            t = math.radians(ang + 45 + 90 * k)
            pts.append((cx + math.cos(t) * s * 0.7, cy + math.sin(t) * s * 0.7))
        d.polygon(pts, fill=(226, 240, 250, 210), outline=(180, 205, 225, 255))
    # pajita de rayas
    x0, y0, x1, y1 = 566, 428, 604, 700
    n = 14
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        a = (x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0)
        b = (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)
        d.line([a, b], fill=(214, 40, 40) if k % 2 == 0 else (250, 250, 250), width=26)
    # gotas de condensación
    for _ in range(70):
        t = rng.uniform(0.15, 0.95)
        y = top_y + (bot_y - top_y) * t
        half = (tw + (bw - tw) * t) / 2 - 12
        x = 512 + rng.uniform(-half, half)
        r = rng.uniform(2.5, 6.0)
        d.ellipse((x - r, y - r * 1.3, x + r, y + r * 1.3), fill=(255, 255, 255, 150))
    # chufas sobre la mesa
    for _ in range(30):
        x = rng.uniform(60, W - 60)
        y = rng.uniform(1230, 1380)
        if abs(x - 512) < bw / 2 + 20 and y < 1260:
            continue
        rx, ry = rng.uniform(16, 24), rng.uniform(12, 17)
        d.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(122, 78, 38), outline=(84, 50, 22))
        for k in range(3):
            yy = y - ry * 0.5 + k * ry * 0.5
            d.arc((x - rx * 0.9, yy - 4, x + rx * 0.9, yy + 4), 200, 340, fill=(92, 58, 26), width=2)
    # textos
    text_c(d, (60, 70, 964, 230), '¡Fresquita!', fit('script', '¡Fresquita!', 860, 170), (110, 50, 20), (255, 255, 255, 120), 3)
    text_c(d, (40, 230, 984, 360), 'LA HUERTANA', fit('serif', 'LA HUERTANA', 920, 120), (30, 92, 48), (255, 250, 235, 180), 4)
    text_c(d, (80, 360, 944, 420), 'Horchata de chufa natural · desde 1928',
           fit('sans', 'Horchata de chufa natural · desde 1928', 840, 40), (90, 50, 20))
    d.rectangle((0, 1400, W, H), fill=(30, 92, 48))
    text_c(d, (40, 1405, 984, 1530), 'Pídela en tu bar de siempre', fit('cond', 'Pídela en tu bar de siempre', 880, 64),
           (255, 248, 230))
    return print_grain(img.filter(ImageFilter.GaussianBlur(0.6)), rng, 3.0)


# ------------------------------------------------------------------------------------------ B: verbena
BUNT = [(200, 26, 20), (245, 189, 26), (26, 107, 51), (26, 69, 158), (235, 230, 214), (217, 92, 26)]


def poster_verbena(rng):
    W, H = 1024, 1536
    img = vgrad(W, H, (12, 26, 62), (40, 66, 112))
    d = ImageDraw.Draw(img, 'RGBA')
    # estrellas
    for _ in range(160):
        x, y = rng.uniform(0, W), rng.uniform(0, 800)
        r = rng.uniform(0.8, 2.2)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 230, int(rng.uniform(90, 220))))
    # fuegos artificiales: rayos de puntos
    for (cx, cy, R, col) in ((260, 300, 190, (255, 200, 80)), (760, 230, 230, (240, 70, 70)), (610, 560, 140, (200, 230, 255))):
        for k in range(48):
            t = 2 * math.pi * k / 48 + rng.uniform(-0.03, 0.03)
            rr = R * rng.uniform(0.75, 1.0)
            for j in range(10):
                f = (j + 1) / 10
                x, y = cx + math.cos(t) * rr * f, cy + math.sin(t) * rr * f + 18 * f * f
                s = 2.6 * (1.0 - 0.5 * f)
                d.ellipse((x - s, y - s, x + s, y + s), fill=col + (int(255 * (0.35 + 0.65 * f)),))
        d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=(255, 255, 240, 230))
    glow = img.filter(ImageFilter.GaussianBlur(9))
    img = Image.blend(img, glow, 0.35)
    d = ImageDraw.Draw(img, 'RGBA')
    # guirnalda de banderines
    for row, (ya, sag) in enumerate(((40, 120), (110, 90))):
        pts = [(x, ya + sag * 4 * (x / W) * (1 - x / W)) for x in range(-20, W + 40, 8)]
        d.line(pts, fill=(230, 230, 230), width=3)
        k = 0
        x = 14 + row * 30
        while x < W:
            y = ya + sag * 4 * (x / W) * (1 - x / W)
            c = BUNT[(k + row * 3) % len(BUNT)]
            d.polygon([(x - 26, y), (x + 26, y), (x, y + 62)], fill=c)
            k += 1
            x += 74
    # textos
    text_c(d, (30, 700, 994, 900), 'VERBENA', fit('cond', 'VERBENA', 940, 210), (245, 193, 78), (0, 0, 0, 140), 6)
    text_c(d, (60, 890, 964, 1010), 'de la Calle del Sol', fit('script', 'de la Calle del Sol', 860, 120), (255, 255, 255))
    d.rectangle((90, 1040, 934, 1046), fill=(245, 193, 78))
    text_c(d, (60, 1060, 964, 1150), '14 · 15 · 16 DE AGOSTO', fit('bold', '14 · 15 · 16 DE AGOSTO', 860, 72), (255, 255, 255))
    lines = ['Orquesta Los Pájaros del Sur', 'Paella popular · Campeonato de dominó', 'Fuegos artificiales a medianoche']
    for i, t in enumerate(lines):
        text_c(d, (70, 1175 + i * 62, 954, 1230 + i * 62), t, fit('sans', t, 840, 44), (225, 232, 245))
    d.rectangle((0, 1420, W, H), fill=(8, 18, 44))
    text_c(d, (40, 1430, 984, 1520), 'Organiza: Asociación de Vecinos Calle del Sol',
           fit('sans', 'Organiza: Asociación de Vecinos Calle del Sol', 900, 40), (170, 185, 210))
    return print_grain(img.filter(ImageFilter.GaussianBlur(0.5)), rng, 3.0)


# ------------------------------------------------------------------------------------------ C: franja de la parada
def route_strip(rng):
    W, H = 2048, 256
    img = Image.new('RGB', (W, H), (18, 58, 107))
    d = ImageDraw.Draw(img, 'RGBA')
    d.rectangle((0, 0, W, 10), fill=(240, 240, 240))
    d.rectangle((0, H - 10, W, H), fill=(240, 240, 240))
    # pictograma de autobús
    d.rounded_rectangle((40, 38, 220, 218), 26, fill=(255, 255, 255))
    d.rounded_rectangle((70, 70, 190, 170), 16, fill=(18, 58, 107))
    d.rectangle((82, 82, 178, 122), fill=(255, 255, 255))
    d.ellipse((84, 160, 108, 184), fill=(18, 58, 107))
    d.ellipse((152, 160, 176, 184), fill=(18, 58, 107))
    text_c(d, (250, 30, 900, 140), 'PARADA 1123', fit('cond', 'PARADA 1123', 640, 100), (255, 255, 255))
    text_c(d, (250, 140, 900, 225), 'Avenida · Calle del Sol', fit('sans', 'Avenida · Calle del Sol', 640, 64), (210, 225, 245))
    for i, (num, col, fg) in enumerate((('14', (200, 30, 40), (255, 255, 255)), ('27', (30, 140, 70), (255, 255, 255)),
                                         ('N3', (12, 22, 50), (250, 205, 40)))):
        cx = 1250 + i * 260
        d.ellipse((cx - 100, 28, cx + 100, 228), fill=col, outline=(255, 255, 255), width=8)
        text_c(d, (cx - 80, 50, cx + 80, 206), num, fit('cond', num, 150, 120), fg)
    return img


# ------------------------------------------------------------------------------------------ D: plano de líneas
def line_map(rng):
    W, H = 2048, 256
    img = Image.new('RGB', (W, H), (238, 236, 228))
    d = ImageDraw.Draw(img, 'RGBA')
    d.rectangle((0, 0, W, 44), fill=(18, 58, 107))
    text_c(d, (20, 4, 1000, 42), 'Líneas y horarios · Frecuencia aproximada',
           fit('bold', 'Líneas y horarios · Frecuencia aproximada', 960, 32), (255, 255, 255))
    stops = ['Estación', 'Mercado', 'Plaza Mayor', 'Calle del Sol', 'Avenida', 'Puerto', 'Hospital']
    for li, (col, y) in enumerate((((200, 30, 40), 92), ((30, 140, 70), 150), ((12, 22, 50), 208))):
        d.line([(120, y), (1880, y)], fill=col, width=14)
        for k in range(len(stops)):
            x = 120 + k * (1760 / (len(stops) - 1))
            big = stops[k] == 'Avenida'
            r = 17 if big else 11
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255), outline=col, width=6)
            if li == 0:
                f = F('sans', 22)
                text_c(d, (x - 120, 52, x + 120, 76), stops[k], f, (40, 40, 40))
        text_c(d, (1900, y - 22, 2040, y + 22), ('7 min', '12 min', '30 min')[li], F('bold', 26), (40, 40, 40))
    return print_grain(img, rng, 2.0)


def build():
    rng = np.random.default_rng(23)
    out = Image.new('RGB', (2048, 2048), (40, 40, 40))
    out.paste(poster_horchata(rng), (0, 0))
    out.paste(poster_verbena(rng), (1024, 0))
    out.paste(route_strip(rng), (0, 1536))
    out.paste(line_map(rng), (0, 1792))
    out = print_grain(out, rng, 1.5)
    os.makedirs(GEN, exist_ok=True)
    out.save(os.path.join(GEN, 'ads_albedo.png'))
    print('ads: 2048x2048')


if __name__ == '__main__':
    build()
