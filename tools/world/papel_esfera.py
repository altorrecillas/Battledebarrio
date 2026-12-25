#!/usr/bin/env python3
"""Impresos de la Esfera (oficina de turismo inventada): plano dibujado, carteles, folletos, rótulos, pantalla y felpudo.

  nice -n 10 python3 -P tools/world/papel_esfera.py

Salida (borrador): assets/env/textures/mp_esfera_papel/albedo.webp (2048²). Todo dibujado aquí: ni marcas, ni nombres de comercios.
El plano sale de los datos abiertos del mapa (plantas del Catastro y trazado del suelo de lvl_costa/datos.py).
CELDAS: nombre → (x0, y0, x1, y1) en píxeles; las lee también lvl_costa/esfera.py, que las calcula igual sin necesitar PIL.
"""
import math
import os
import sys

LADO = 2048
CELDAS = {
    'plano': (0, 0, 1408, 704), 'banda': (0, 712, 1216, 820), 'horario': (1226, 712, 1406, 936), 'i': (1416, 0, 1672, 256), 'panel': (1680, 0, 2040, 540),
    'pantalla': (1416, 264, 1672, 424), 'teclado': (1416, 432, 1672, 520), 'felpudo': (1416, 548, 2040, 912), 'vinilo': (0, 828, 1216, 900),
}
for _k in range(6):
    CELDAS[f'cartel{_k}'] = (4 + _k * 340, 944, 4 + _k * 340 + 332, 944 + 468)
for _k in range(24):
    CELDAS[f'folleto{_k}'] = (4 + (_k % 18) * 113, 1420 + (_k // 18) * 236, 4 + (_k % 18) * 113 + 107, 1420 + (_k // 18) * 236 + 228)
for _k in range(20):
    CELDAS[f'lomo{_k}'] = (700 + _k * 46, 1660, 700 + _k * 46 + 42, 1660 + 220)
CELDAS['taco'] = (1640, 1660, 1850, 1880)
CELDAS['papel'] = (1860, 1660, 2044, 1880)
CELDAS['puesto0'], CELDAS['puesto1'] = (4, 1892, 1020, 2044), (1028, 1892, 2044, 2044)          # rótulos de los puestos de la verbena


def uv(nombre, m=1.0):
    """(u0, v0, u1, v1) con v hacia arriba (convención de Blender), m píxeles hacia dentro."""
    x0, y0, x1, y1 = CELDAS[nombre]
    return (x0 + m) / LADO, 1 - (y1 - m) / LADO, (x1 - m) / LADO, 1 - (y0 + m) / LADO


CREMA, TINTA, AZUL, MAR, ROSA, ARENA, PINO, SOL = '#f3e8d2', '#24333c', '#1f4e6b', '#3f93a8', '#c9826a', '#e3cfa9', '#5c7a4d', '#e0a13c'


def main():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    raiz = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
    borr = os.environ.get('BDB_BORRADOR') or os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte/borrador')
    sys.path.insert(0, os.path.join(raiz, 'tools', 'world', 'blender'))
    SS = 2
    r = np.random.default_rng(12)
    A = Image.new('RGB', (LADO, LADO), CREMA)
    F = {'n': '/usr/share/fonts/extra/Quicksand_Bold.otf', 'g': '/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf', 'l': '/usr/share/fonts/opentype/urw-base35/URWGothic-Book.otf',
         's': '/usr/share/fonts/opentype/urw-base35/NimbusSansNarrow-Regular.otf'}
    fu = lambda n, t: ImageFont.truetype(F[n], int(t * SS))  # noqa: E731

    def lienzo(nombre, fondo):
        x0, y0, x1, y1 = CELDAS[nombre]
        im = Image.new('RGB', ((x1 - x0) * SS, (y1 - y0) * SS), fondo)
        return im, ImageDraw.Draw(im), im.size[0], im.size[1]

    def pon(nombre, im, sangra=3):
        x0, y0, x1, y1 = CELDAS[nombre]
        im = im.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        A.paste(im.resize((x1 - x0 + 2 * sangra, y1 - y0 + 2 * sangra)), (x0 - sangra, y0 - sangra))
        A.paste(im, (x0, y0))

    def texto(d, x, y, t, f, c, ancla='la', esp=0):
        if esp:
            w = sum(d.textlength(q, font=f) + esp * SS for q in t) - esp * SS
            x -= w / 2 if ancla[0] == 'm' else w if ancla[0] == 'r' else 0
            for q in t:
                d.text((x, y), q, font=f, fill=c, anchor='l' + ancla[1])
                x += d.textlength(q, font=f) + esp * SS
        else:
            d.text((x, y), t, font=f, fill=c, anchor=ancla)

    def esfera(d, cx, cy, R, c, w, relleno=None):
        """Dibujo de la geodésica en alzado."""
        from lvl_costa.esfera_piezas import aristas, geodesica
        N, T = geodesica(4)
        g = math.radians(14)
        P = [(x * math.cos(g) - z * math.sin(g), y, x * math.sin(g) + z * math.cos(g)) for x, y, z in N]
        q = [(cx + p[0] * R, cy - p[1] * R) for p in P]
        if relleno:
            for k, t in enumerate(T):
                if sum(P[i][2] for i in t) > -.05:
                    d.polygon([q[i] for i in t], fill=relleno(k, sum(P[i][1] for i in t) / 3, sum(P[i][0] for i in t) / 3))
        for a, b in aristas(T):
            if P[a][2] > -.02 and P[b][2] > -.02:
                d.line([q[a], q[b]], fill=c, width=max(1, int(w * SS)))

    # ------------------------------------------------------------------------------------------ rótulos de los puestos de la verbena
    for nombre, tit, fondo, letra, adorno in (('puesto0', 'XURRERIA', '#f1e2c4', '#b23a2c', '#d99a3a'), ('puesto1', 'TÓMBOLA', '#1f4e6b', '#f6e7c8', '#e6ad3f')):
        im, d, w, h = lienzo(nombre, fondo)
        d.rounded_rectangle([10 * SS, 10 * SS, w - 10 * SS, h - 10 * SS], 16 * SS, outline=letra, width=5 * SS)
        texto(d, w / 2, h / 2 + (2 if nombre == 'puesto0' else 9) * SS, tit, fu('g', 92 if nombre == 'puesto0' else 80), letra, 'mm', 12)
        for lado in (-1, 1):
            for k in range(3):
                x, y = w / 2 + lado * (330 + 56 * k) * SS, h / 2
                if nombre == 'puesto0':                                    # lazos de masa frita
                    g = (k - 1) * .45 * lado
                    P = [(17 * math.sin(t) * math.sin(t / 2) ** 1.5, 34 - 68 * math.sin(t / 2) ** 1.0) for t in np.linspace(0, 2 * math.pi, 80)]
                    P = [(-14, 44)] + P[4:-4] + [(14, 44)]
                    P = [(x + (a * math.cos(g) - b * math.sin(g)) * 1.15 * SS, y + (a * math.sin(g) + b * math.cos(g)) * SS) for a, b in P]
                    for c, an in ((letra, 15), (adorno, 11), ('#f0c877', 3)):
                        d.line(P, fill=c, width=an * SS, joint='curve')
                        if an > 3:
                            for q_ in (P[0], P[-1]):
                                d.ellipse([q_[0] - an * SS / 2, q_[1] - an * SS / 2, q_[0] + an * SS / 2, q_[1] + an * SS / 2], fill=c)
                else:                                                      # estrellas y una bola con número
                    if k == 1:
                        d.ellipse([x - 27 * SS, y - 27 * SS, x + 27 * SS, y + 27 * SS], fill=letra)
                        texto(d, x, y, '7' if lado < 0 else '15', fu('g', 30), fondo, 'mm')
                    else:
                        d.polygon([(x + (24 if i % 2 == 0 else 10) * SS * math.sin(i * math.pi / 5), y - (24 if i % 2 == 0 else 10) * SS * math.cos(i * math.pi / 5)) for i in range(10)], fill=adorno)
        q = np.asarray(im, float)                                          # pintura mate con roces
        n = np.kron(r.normal(0, 1, (h // 24 + 1, w // 24 + 1)), np.ones((24, 24)))[:h, :w]
        n = np.asarray(Image.fromarray(np.uint8(np.clip(128 + 26 * n, 0, 255))).filter(ImageFilter.GaussianBlur(14 * SS)), float) - 128
        pon(nombre, Image.fromarray(np.uint8(np.clip(q * (1 + n[..., None] / 340) - 4, 0, 255))))

    # ------------------------------------------------------------------------------------------ el plano
    from lvl_costa import datos as D
    im, d, W, H = lienzo('plano', '#f6efdf')
    esc = W / 194.0                                                       # 194 × 97 m; la cartela tapa los 45 primeros
    x0, z0 = -107.0, -124.0
    f = lambda p: ((p[0] - x0) * esc, (p[1] - z0) * esc)  # noqa: E731
    COL = dict(mp_losa='#efe3cb', mp_panot='#eadcc0', mp_rojo='#dba08a', mp_asfalto_viejo='#fffaf0', mp_asfalto_parche='#fffaf0', mp_tierra='#dfe3bd', mp_cesped='#c4d6a0', mp_rosada='#eebfae')
    T = D.trazado('mp_plaza')
    for c in T['capas']:
        if c['id'].startswith('parcela'):
            continue
        capa = Image.new('L', im.size, 0)
        ImageDraw.Draw(capa).polygon([f(p) for p in c['anillo']], fill=255)
        im.paste(Image.new('RGB', im.size, COL.get(c['mat'], '#efe3cb')), (0, 0), capa)
    d = ImageDraw.Draw(im)
    for b in T['bordillos']:
        L = [f(p) for p in b['linea']]
        d.line(L + ([L[0]] if b['cerrado'] else []), fill='#b9a98a', width=int(1.2 * SS))
    for p in D.catastro('mp_plaza')['partes']:
        q = [f(v) for v in p['anillos'][0]]
        d.polygon([(a + 3 * SS, b + 3 * SS) for a, b in q], fill='#cdbd9f')
    for p in D.catastro('mp_plaza')['partes']:
        q = [f(v) for v in p['anillos'][0]]
        d.polygon(q, fill='#d9a98f' if (len(q) * 7) % 5 < 2 else '#dcb79a', outline='#a87c63', width=SS)
    # árboles: medialuna y aceras
    rr = np.random.default_rng(3)
    for _ in range(900):
        a, q = rr.uniform(0, 360), rr.uniform(10, 34)
        x, z = D.polar(a, q)
        s, t = (x - 20) * .9744 + (z + 67.2) * .2250, (x - 20) * .2250 - (z + 67.2) * .9744
        if not (16.5 < t < 33 or -33 < t < -14) or math.hypot(x - 13.95, z + 90.3) < 7.2:
            continue
        if rr.random() < .80:
            continue
        X, Y = f((x, z))
        R = rr.uniform(1.2, 2.4) * esc
        d.ellipse((X - R + 2 * SS, Y - R + 3 * SS, X + R + 2 * SS, Y + R + 3 * SS), fill='#aebd8b')
        d.ellipse((X - R, Y - R, X + R, Y + R), fill=PINO, outline='#47623b')
        d.ellipse((X - R * .5, Y - R * .6, X + R * .2, Y + R * .1), fill='#7d9a69')
    X, Y = f((13.95, -90.3))
    R = 5.6 * esc
    d.ellipse((X - R, Y - R, X + R, Y + R), fill='#f3e8d2', outline='#b9a98a', width=SS)
    from lvl_costa.esfera_piezas import aristas, geodesica
    N, G = geodesica(4)
    R = 3.4 * esc
    d.ellipse((X - R, Y - R, X + R, Y + R), fill='#f4c66a')
    for a, b in aristas(G):
        d.line([(X + N[a][0] * R, Y + N[a][2] * R), (X + N[b][0] * R, Y + N[b][2] * R)], fill=TINTA, width=SS)
    R = 9.5 * esc
    d.ellipse((X - R, Y - R, X + R, Y + R), outline='#c2452d', width=int(3 * SS))
    d.line([(X + R * .7, Y - R * .7), (X + 17 * esc, Y - 17 * esc)], fill='#c2452d', width=int(3 * SS))
    d.rounded_rectangle((X + 14 * esc, Y - 23.5 * esc, X + 38 * esc, Y - 16.5 * esc), 1.2 * esc, fill='#c2452d')
    texto(d, X + 26 * esc, Y - 20 * esc, 'SOU AQUÍ', fu('g', 26), '#fff6e2', 'mm')
    for x, z, t, g, s in ((72, -61, 'cap a les cales', 14, 20), (-44, -84.5, 'avinguda', 14, 20), (20.5, -114.5, 'a la muntanya', 90, 15), (20, -66, 'plaça', 13, 34), (31, -80.8, 'passeig', 13, 17)):
        capa = Image.new('RGBA', (int(70 * esc), int(8 * esc)), (0, 0, 0, 0))
        ImageDraw.Draw(capa).text((capa.size[0] // 2, capa.size[1] // 2), t, font=fu('n', s), fill='#5b4a3a', anchor='mm')
        capa = capa.rotate(-g, expand=True, resample=Image.BICUBIC)
        q = f((x, z))
        im.paste(capa, (int(q[0] - capa.size[0] / 2), int(q[1] - capa.size[1] / 2)), capa)
    d = ImageDraw.Draw(im)
    for k, (x, z) in enumerate(((-8, -73.5), (33, -41), (44, -107), (-24, -92), (-4, -107), (50, -88), (3, -44))):      # números de la leyenda
        q = f((x, z))
        d.ellipse((q[0] - 14 * SS, q[1] - 14 * SS, q[0] + 14 * SS, q[1] + 14 * SS), fill=AZUL, outline='#fff6e2', width=2 * SS)
        texto(d, *q, str(k + 1), fu('n', 17), '#fff6e2', 'mm')
    # cartela
    d.rectangle((0, 0, 330 * SS, H), fill=AZUL)
    texto(d, 24 * SS, 26 * SS, 'LA PLAÇA', fu('g', 44), CREMA)
    texto(d, 26 * SS, 80 * SS, 'i els seus racons', fu('l', 24), '#bcd6da')
    esfera(d, 165 * SS, 262 * SS, 104 * SS, '#1f4e6b', 1.6, lambda k, y, x: '#f4d28a' if (k * 7 + 3) % 11 else MAR)
    d.line((24 * SS, 268 * SS, 306 * SS, 268 * SS), fill=CREMA, width=2 * SS)
    for k, t in enumerate(('Aparcament i mercat', 'Font i ombra de pins', 'Parada d\'autobús', 'Terrasses', 'Botigues', 'Camí de ronda', 'Mirador del mar')):
        y = (300 + k * 40) * SS
        d.ellipse((24 * SS, y, 50 * SS, y + 26 * SS), fill=CREMA)
        texto(d, 37 * SS, y + 13 * SS, str(k + 1), fu('n', 16), AZUL, 'mm')
        texto(d, 62 * SS, y + 13 * SS, t, fu('n', 20), CREMA, 'lm')
    d.line((24 * SS, 640 * SS, 24 * SS + 25 * esc, 640 * SS), fill=CREMA, width=4 * SS)
    texto(d, 24 * SS, 652 * SS, '0', fu('n', 15), CREMA)
    texto(d, 24 * SS + 25 * esc, 652 * SS, '25 m', fu('n', 15), CREMA, 'ra')
    # rosa: el norte cae a 56,3° de −z
    cx, cy, g = W - 78 * SS, 82 * SS, math.radians(56.3)
    d.ellipse((cx - 50 * SS, cy - 50 * SS, cx + 50 * SS, cy + 50 * SS), fill='#f6efdf', outline=AZUL, width=2 * SS)
    for k in range(4):
        a = g + k * math.pi / 2
        p = (cx + 44 * SS * math.sin(a), cy - 44 * SS * math.cos(a))
        for s, c in ((1, AZUL), (-1, '#d9a98f')):
            d.polygon([p, (cx, cy), (cx + 10 * SS * math.sin(a + s * .785), cy - 10 * SS * math.cos(a + s * .785))], fill=c)
    texto(d, cx + 62 * SS * math.sin(g), cy - 62 * SS * math.cos(g), 'N', fu('g', 18), AZUL, 'mm')
    pon('plano', im)

    # ------------------------------------------------------------------------------------------ rótulos
    im, d, W, H = lienzo('banda', AZUL)
    esfera(d, 74 * SS, 86 * SS, 62 * SS, CREMA, 1.5)
    texto(d, 160 * SS, H / 2, 'l\'esfera', fu('n', 78), CREMA, 'lm')
    texto(d, W - 40 * SS, H / 2 + 6 * SS, 'PUNT D\'INFORMACIÓ', fu('g', 40), '#f4c66a', 'rm', 3)
    pon('banda', im)
    im, d, W, H = lienzo('vinilo', AZUL)                                   # cenefa de triángulos
    n = 38
    for k in range(n + 1):
        x = k * W / n
        d.polygon([(x, H), (x + W / n, H), (x + W / n / 2, 0)], fill=[CREMA, '#f4c66a', MAR, ROSA][(k * 7 + k // 5) % 4])
    pon('vinilo', im)
    im, d, W, H = lienzo('i', AZUL)
    d.ellipse((16 * SS, 16 * SS, W - 16 * SS, H - 16 * SS), outline=CREMA, width=9 * SS)
    d.ellipse((W / 2 - 19 * SS, 50 * SS, W / 2 + 19 * SS, 88 * SS), fill=CREMA)
    d.rounded_rectangle((W / 2 - 17 * SS, 102 * SS, W / 2 + 17 * SS, 206 * SS), 8 * SS, fill=CREMA)
    pon('i', im)
    im, d, W, H = lienzo('horario', '#f8f1e2')
    d.rectangle((0, 0, W, 54 * SS), fill=AZUL)
    texto(d, W / 2, 28 * SS, 'HORARI', fu('g', 25), CREMA, 'mm', 2)
    for k, (a, b) in enumerate((('dl – dv', '9 – 14 h'), ('', '16 – 19 h'), ('ds', '10 – 14 h'), ('dg', 'tancat'), ('', ''), ('estiu', 'fins a les 21 h'))):
        texto(d, 14 * SS, (72 + k * 23) * SS, a, fu('n', 17), TINTA)
        texto(d, W - 14 * SS, (72 + k * 23) * SS, b, fu('s', 18), TINTA, 'ra')
    pon('horario', im)
    im, d, W, H = lienzo('panel', '#f6efdf')                                # tótem de fuera
    d.rectangle((0, 0, W, 150 * SS), fill=AZUL)
    esfera(d, W / 2, 128 * SS, 100 * SS, AZUL, 1.4, lambda k, y, x: '#f4d28a' if (k * 5 + 1) % 9 else MAR)
    texto(d, W / 2, 178 * SS, 'l\'esfera', fu('n', 46), AZUL, 'mm')
    texto(d, W / 2, 216 * SS, 'punt d\'informació', fu('l', 20), TINTA, 'mm')
    for k, t in enumerate(('mapes i rutes a peu', 'estat de les platges', 'agenda de la festa major', 'lavabos a 80 m')):
        y = (256 + k * 46) * SS
        d.rounded_rectangle((34 * SS, y, 66 * SS, y + 32 * SS), 6 * SS, fill=[MAR, ROSA, SOL, PINO][k])
        texto(d, 82 * SS, y + 16 * SS, t, fu('n', 20), TINTA, 'lm')
    for k in range(9):
        x = k * W / 8
        d.polygon([(x - W / 16, H), (x + W / 16, H), (x, H - 54 * SS)], fill=[AZUL, '#f4c66a', MAR, ROSA][k % 4])
    pon('panel', im)

    # ------------------------------------------------------------------------------------------ carteles y folletos
    def sierra(d, W, y, amp, c, sem, base):
        q = np.random.default_rng(sem)
        k = q.uniform(1, 5, 5)
        g = q.uniform(0, 6, 5)
        P = [(x, y + amp * sum(math.sin(x / W * 3.1 * a + b) for a, b in zip(k, g)) / 3) for x in range(0, W + 9, 8)]
        d.polygon(P + [(W, base), (0, base)], fill=c)

    def pino(d, x, y, h, c, c2):
        d.line([(x, y), (x + h * .07, y - h * .55), (x + h * .02, y - h * .8)], fill=c2, width=max(2, int(h * .045)))
        for a, b, w in ((-.02, -.86, .40), (-.26, -.74, .24), (.27, -.76, .26), (.05, -1.0, .27)):
            d.ellipse((x + h * (a - w), y + h * (b - w * .33), x + h * (a + w), y + h * (b + w * .33)), fill=c)

    def cala(d, W, H, cielo, sol, mar, roca, arena, sem):
        d.rectangle((0, 0, W, H), fill=cielo)
        d.ellipse((W * .60, H * .13, W * .82, H * .13 + W * .22), fill=sol)
        d.rectangle((0, H * .44, W, H), fill=mar)
        q = np.random.default_rng(sem)
        for k in range(26):
            y = H * (.46 + .34 * (k / 26) ** 1.3)
            x, L = q.uniform(0, W), q.uniform(.05, .22) * W
            d.line((x, y, x + L, y), fill=sol if q.random() < .35 else cielo, width=max(1, int(1.6 * SS)))
        d.polygon([(0, H * .30), (W * .22, H * .33), (W * .34, H * .46), (W * .30, H * .60), (W * .12, H * .78), (0, H * .84)], fill=roca)
        d.polygon([(0, H * .52), (W * .14, H * .56), (W * .20, H * .68), (0, H * .80)], fill=arena)
        d.polygon([(W, H * .38), (W * .80, H * .45), (W * .74, H * .58), (W * .86, H * .72), (W, H * .74)], fill=roca)
        pino(d, W * .16, H * .34, H * .22, PINO, TINTA)
        pino(d, W * .92, H * .42, H * .15, PINO, TINTA)
        d.polygon([(0, H), (0, H * .86), (W * .5, H * .78), (W, H * .84), (W, H)], fill=arena)

    def cartel(d, W, H, k, titulo, sub):
        if k == 0:
            cala(d, W, H, '#f3d9b0', '#e88f4e', MAR, ROSA, ARENA, 4)
        elif k == 1:                                                        # festa major: bombillas sobre la plaza
            d.rectangle((0, 0, W, H), fill='#1b2747')
            for i in range(5):
                a, b = (0, H * (.10 + .10 * i)), (W, H * (.04 + .13 * i))
                for j in range(13):
                    t = j / 12
                    x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + 4 * H * .05 * t * (1 - t)
                    R = 5.5 * SS
                    d.ellipse((x - 2.2 * R, y - 2.2 * R, x + 2.2 * R, y + 2.2 * R), fill='#33406a')
                    d.ellipse((x - R, y - R, x + R, y + R), fill=[SOL, '#f4d28a', '#f4d28a'][j % 3])
            esfera(d, W * .5, H * .80, W * .30, '#1b2747', 1.2, lambda q, y, x: '#f4c66a' if y > .1 else '#e8a650')
            d.rectangle((0, H * .80, W, H), fill='#c2452d')
        elif k == 2:                                                        # camí de ronda
            d.rectangle((0, 0, W, H), fill='#bfe0e2')
            sierra(d, W, H * .40, H * .05, '#8fbcc4', 2, H)
            sierra(d, W, H * .52, H * .05, PINO, 5, H)
            sierra(d, W, H * .66, H * .04, ROSA, 9, H)
            d.line([(W * .5 + W * .30 * math.sin(t * 7) * (1 - t), H * (.95 - .36 * t)) for t in np.linspace(0, 1, 40)], fill=CREMA, width=5 * SS)
            pino(d, W * .22, H * .72, H * .34, '#496639', TINTA)
            pino(d, W * .82, H * .66, H * .22, PINO, TINTA)
        elif k == 3:                                                        # cel fosc
            d.rectangle((0, 0, W, H), fill='#101a33')
            q = np.random.default_rng(6)
            for _ in range(260):
                x, y, s = q.uniform(0, W), q.uniform(0, H * .75), q.uniform(.5, 1.8) * SS
                d.ellipse((x - s, y - s, x + s, y + s), fill=['#fff6e2', '#bcd6da', '#f4d28a'][int(q.integers(0, 3))])
            d.arc((W * .1, H * .05, W * 1.5, H * .95), 140, 250, fill='#3a4a78', width=16 * SS)
            sierra(d, W, H * .74, H * .04, '#060a16', 3, H)
            pino(d, W * .28, H * .76, H * .22, '#060a16', '#060a16')
        elif k == 4:                                                        # la geodésica
            d.rectangle((0, 0, W, H), fill=SOL)
            esfera(d, W * .5, H * .62, W * .42, TINTA, 2.2, lambda q, y, x: CREMA if (q * 7 + 2) % 9 else AZUL)
            d.rectangle((0, H * .62, W, H), fill=AZUL)
        else:                                                               # peix
            d.rectangle((0, 0, W, H), fill=MAR)
            q = np.random.default_rng(8)
            for i in range(15):
                x, y, s = W * (.18 + .30 * (i % 3) + .06 * (i // 3 % 2)), H * (.12 + .125 * (i // 3)), W * .075
                c = [CREMA, '#f4c66a', ROSA][int(q.integers(0, 3))]
                d.ellipse((x - s, y - s * .42, x + s, y + s * .42), fill=c)
                d.polygon([(x + s * .8, y), (x + s * 1.5, y - s * .45), (x + s * 1.5, y + s * .45)], fill=c)
                d.ellipse((x - s * .66, y - s * .14, x - s * .46, y + s * .06), fill=TINTA)
        c = TINTA if k in (0, 2) else CREMA
        y = H * (.86 if k != 1 else .87)
        t = W / 12.5 / SS
        while d.textlength(titulo, font=fu('g', t * 1.5)) > W * .88:
            t *= .95
        texto(d, W * .5, y, titulo, fu('g', t * 1.5), c, 'mm')
        texto(d, W * .5, y + t * 1.45 * SS, sub, fu('n', t * .72), c, 'mm')

    TIT = [('CALES', 'cinc quilòmetres d\'aigua clara'), ('FESTA MAJOR', 'ball, llums i sopar a la fresca'), ('CAMÍ DE RONDA', 'a peu, de cala en cala'), ('CEL FOSC', 'nits d\'estels a la muntanya'),
           ('L\'ESFERA', 'el punt de trobada'), ('DEL MAR', 'cuina de barca')]
    for k in range(6):
        im, d, W, H = lienzo(f'cartel{k}', CREMA)
        cartel(d, W, H, k, *TIT[k])
        pon(f'cartel{k}', im)
    NOM = ['Mapa', 'Rutes', 'Cales', 'Agenda', 'Ocells', 'En bici', 'Pins', 'Mercat', 'Vins', 'Història', 'Platges', 'Família']
    PAL = [(AZUL, CREMA), (ROSA, CREMA), (CREMA, AZUL), (SOL, TINTA), (PINO, CREMA), (MAR, CREMA), (TINTA, '#f4c66a'), ('#f6efdf', '#c2452d')]
    for k in range(24):
        a, b = PAL[(k * 5 + k // 8) % 8]
        im, d, W, H = lienzo(f'folleto{k}', a)
        m = k % 6
        y0 = int(H * .30)
        if m == 0:
            sub = Image.new('RGB', (W, H - y0))
            cala(ImageDraw.Draw(sub), W, H - y0, '#f3d9b0', '#e88f4e', MAR, ROSA, ARENA, k)
            im.paste(sub, (0, y0))
        elif m == 1:
            for i in range(4):
                sierra(d, W, H * (.45 + .13 * i), H * .03, [MAR, '#8fbcc4', PINO, ROSA][(i + k) % 4], k + i, H)
        elif m == 2:
            esfera(d, W / 2, H * .82, W * .40, a, 1, lambda q, y, x: b if (q * 7 + k) % 8 else ROSA)
        elif m == 3:
            for i in range(9):
                for j in range(5):
                    d.polygon([(W * (j / 5), H * (.32 + .076 * i)), (W * ((j + 1) / 5), H * (.32 + .076 * i)), (W * ((j + .5) / 5), H * (.32 + .076 * (i + .9)))], fill=[b, MAR, SOL, ROSA][(i * 3 + j + k) % 4])
        elif m == 4:
            pino(d, W * .5, H * .93, H * .52, PINO if a != PINO else '#8fb07a', TINTA)
        else:
            for i in range(6):
                d.arc((W * (-.3 + .1 * i), H * (.35 + .07 * i), W * (1.3 - .1 * i), H * (1.2 - .02 * i)), 180, 360, fill=b, width=3 * SS)
        d.rectangle((0, 0, W, y0), fill=a)
        t = 23
        while d.textlength(NOM[k % 12], font=fu('g', t)) > W * .86:
            t *= .94
        texto(d, W * .08, H * .055, NOM[k % 12], fu('g', t), b)
        d.rectangle((W * .08, H * .185, W * .34, H * .197), fill=b)
        texto(d, W * .08, H * .215, 'l\'esfera', fu('n', 10), b)
        pon(f'folleto{k}', im, 2)
    for k in range(20):
        a, b = PAL[(k * 3 + 1) % 8]
        im, d, W, H = lienzo(f'lomo{k}', a)
        d.rectangle((0, H * .1, W, H * .115), fill=b)
        d.rectangle((0, H * .86, W, H * .875), fill=b)
        s = Image.new('RGB', (int(H * .6), W), a)
        ImageDraw.Draw(s).text((s.size[0] / 2, W / 2), ['Arxiu', 'Rutes', 'Plànols', 'Costa', 'Fotografies', 'Flora', 'Agenda'][k % 7], font=fu('g', 17), fill=b, anchor='mm')
        im.paste(s.rotate(90, expand=True), (0, int(H * .2)))
        pon(f'lomo{k}', im, 2)
    im, d, W, H = lienzo('taco', '#efe6d4')
    for y in range(0, H, 5):
        d.line((0, y, W, y), fill='#d8ccb4' if y % 15 else '#c4b699', width=2)
    pon('taco', im)
    im, d, W, H = lienzo('papel', '#fbf6ea')
    for k in range(9):
        d.line((W * .1, H * (.12 + .085 * k), W * (.88 if k % 3 else .6), H * (.12 + .085 * k)), fill='#8a8577', width=2 * SS)
    pon('papel', im)
    # pantalla y teclado
    im, d, W, H = lienzo('pantalla', '#dfeef0')
    d.rectangle((0, 0, W, 22 * SS), fill=AZUL)
    im.paste(A.crop((340, 100, 1300, 640)).resize((int(W * .62), int(H * .74))), (8 * SS, 30 * SS))
    d.rectangle((W * .68, 30 * SS, W - 8 * SS, 74 * SS), fill='#ffffff')
    for k in range(6):
        d.rectangle((W * .68, (82 + k * 12) * SS, W * (.95 if k % 2 else .86), (87 + k * 12) * SS), fill='#8fb0b8')
    pon('pantalla', im)
    im, d, W, H = lienzo('teclado', '#2b2d30')
    for i in range(5):
        x = 6 * SS + (i % 3) * 3 * SS
        while x < W - 16 * SS:
            w = (15 if not (i == 4 and x > W * .25 and x < W * .4) else 90) * SS
            d.rounded_rectangle((x, (6 + i * 16) * SS, x + w - 2 * SS, (20 + i * 16) * SS), 2 * SS, fill='#45484c')
            x += w
    pon('teclado', im)
    # felpudo de fibra con cenefa
    x0_, y0_, x1_, y1_ = CELDAS['felpudo']
    w, h = x1_ - x0_, y1_ - y0_
    ru = np.clip(r.normal(0, 1, (h, w, 1)), -2.5, 2.5) * 11 + r.normal(0, 1, (h // 4 + 1, w // 4 + 1, 1)).repeat(4, 0).repeat(4, 1)[:h, :w] * 5
    im, d, W, H = lienzo('felpudo', '#75593a')
    d.rectangle((26 * SS, 26 * SS, W - 26 * SS, H - 26 * SS), outline='#2f2a26', width=10 * SS)
    esfera(d, W / 2, H * .70, W * .20, '#2f2a26', 5)
    a = np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) + ru
    a[:14] *= .45
    a[-14:] *= .45
    a[:, :14] *= .45
    a[:, -14:] *= .45
    A.paste(Image.fromarray(np.clip(a, 0, 255).astype('uint8')), (x0_, y0_))
    # grano de imprenta y uso
    a = np.asarray(A).astype(np.float32)
    g = r.normal(0, 1, (LADO, LADO, 1)) * 1.6
    m = np.asarray(Image.fromarray(r.normal(128, 40, (64, 64)).clip(0, 255).astype('uint8')).resize((LADO, LADO), Image.BICUBIC).filter(ImageFilter.GaussianBlur(8))).astype(np.float32)[..., None]
    a = np.clip(a * (1 + (m - 128) / 128 * .05) + g, 0, 255)
    d_ = os.path.join(borr, 'assets', 'env', 'textures', 'mp_esfera_papel')
    os.makedirs(d_, exist_ok=True)
    f = os.path.join(d_, 'albedo.webp')
    Image.fromarray(a.astype('uint8')).save(f + '.tmp~', format='WEBP', quality=90, method=6)
    os.replace(f + '.tmp~', f)
    lin = (a / 255) ** 2.2
    print(f, os.path.getsize(f) // 1024, 'KB; media lineal', [round(float(v), 4) for v in lin.mean((0, 1))])


if __name__ == '__main__':
    main()
