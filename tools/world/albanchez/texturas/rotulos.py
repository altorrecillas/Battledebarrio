#!/usr/bin/env python3
"""Rótulos de Albanchez: atlas `alb_rotulos` dibujado entero por este programa (numpy + Pillow). Reparto: tools/world/signs_albanchez.py.

    nice -n 10 python3 -P tools/world/albanchez/texturas/rotulos.py                  los dos atlas: rótulos y calcas (calcas.py)
    nice -n 10 python3 -P tools/world/albanchez/texturas/rotulos.py rotulos          solo los rótulos      (… calcas: solo las calcas)
      --ver carpeta     además, el atlas en pequeño para echarle un vistazo

Cada celda lleva su relieve en METROS (letra grabada, esmalte saltado, clavos, papel arrugado): de ahí sale la normal a escala real.
Las fotos del pueblo se han mirado para copiar medidas, letra y colores; no hay ni un píxel suyo. Letra: Noto, Liberation y Carlito (OFL).

Salida: tools/world/_cache/tex4k/alb_src_rotulos/*_4k.jpg, que recoge process_textures.py.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
MUNDO = os.path.abspath(os.path.join(AQUI, '..', '..'))
sys.path[:0] = [MUNDO, AQUI]
import signs_albanchez as SA  # noqa: E402

SALIDA = os.path.join(MUNDO, '_cache', 'tex4k', 'alb_src_rotulos')
K = 2                                                     # se dibuja al doble y process_textures.py lo reduce
F = np.float32
_N, _L, _C = ('/usr/share/fonts/truetype/' + d for d in ('noto/', 'liberation/', 'crosextra/'))
LETRA = {
    'placa': _N + 'NotoSerifDisplay-Bold.ttf', 'fina': _N + 'NotoSerifDisplay-Regular.ttf', 'cursiva': _N + 'NotoSerifDisplay-BoldItalic.ttf',
    'serif': _N + 'NotoSerif-Bold.ttf', 'serifn': _N + 'NotoSerif-Regular.ttf', 'romana': _L + 'LiberationSerif-Bold.ttf',
    'sans': _L + 'LiberationSans-Bold.ttf', 'sansn': _L + 'LiberationSans-Regular.ttf', 'palo': _C + 'Carlito-Bold.ttf', 'palon': _C + 'Carlito-Regular.ttf',
    'maquina': _L + 'LiberationMono-Regular.ttf',
}


# ------------------------------------------------------------------------------------------------ herramientas comunes
def lin(c):
    """'#rrggbb' o (r, g, b) en 0-255, en sRGB → lineal."""
    if isinstance(c, str):
        c = [int(c.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    c = np.asarray(c, F) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)


def srgb8(a):
    a = np.clip(a, 0, 1)
    a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 1e-8), 1 / 2.4) - 0.055)
    return (a * 255 + 0.5).astype(np.uint8)


def paso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ruido(h, w, lmin, lmax, semilla, beta=1.0, est=1.0, ang=0.0):
    """Ruido de banda periódico (longitudes de onda en píxeles), media 0 y desviación 1. est > 1 lo estira a lo largo de ang
    (0 = horizontal, pi/2 = vertical); beta: peso de lo grande frente a lo pequeño."""
    az = np.random.default_rng(semilla)
    ky, kx = np.fft.fftfreq(h).astype(F)[:, None], np.fft.rfftfreq(w).astype(F)[None, :]
    ca, sa = math.cos(ang), math.sin(ang)
    k = np.sqrt(((kx * ca + ky * sa) * est) ** 2 + (-kx * sa + ky * ca) ** 2)
    f = np.log2(np.maximum(k, 1e-6))
    lo, hi = math.log2(1 / lmax), math.log2(1 / lmin)
    g = np.exp(-np.square(np.maximum(lo - f, 0) / 0.35) - np.square(np.maximum(f - hi, 0) / 0.35)) * np.exp2(-beta * (f - lo))
    g[0, 0] = 0
    s = az.standard_normal(k.shape, dtype=F) + 1j * az.standard_normal(k.shape, dtype=F)
    r = np.fft.irfft2(s * g, s=(h, w)).astype(F)
    return (r - r.mean()) / max(r.std(), 1e-9)


def difumina(a, s):
    """Desenfoque gaussiano de s píxeles (bordes repetidos, sin dar la vuelta)."""
    if s <= 0:
        return a
    r = int(math.ceil(3 * s))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2).astype(F)
    k /= k.sum()
    for eje in (0, 1):
        n = a.shape[eje]
        p = np.pad(a, [(r, r) if e == eje else (0, 0) for e in (0, 1)], mode='edge')
        q = np.fft.irfft(np.fft.rfft(p, axis=eje) * np.fft.rfft(np.concatenate([k[r:], np.zeros(n + 2 * r - len(k), F), k[:r]]))[(slice(None), None) if eje == 0 else (None, slice(None))],
                         n=n + 2 * r, axis=eje)
        a = np.take(q, np.arange(r, r + n), axis=eje).astype(F)
    return a


def linea0(n, ancho):
    """Trazo fino donde el ruido cruza cero: vetas, grietas y craquelado de grosor parejo (ancho en píxeles)."""
    gy, gx = np.gradient(n)
    return 1 - paso(ancho * 0.5, ancho * 0.5 + 1.0, np.abs(n) / (np.sqrt(gx * gx + gy * gy) + 1e-4))


def mueve(a, dx, dy):
    """Muestrea a en (x + dx, y + dy), bilineal con bordes repetidos."""
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(F)
    x, y = np.clip(x + dx, 0, w - 1.001), np.clip(y + dy, 0, h - 1.001)
    i, j = y.astype(int), x.astype(int)
    fy, fx = y - i, x - j
    if a.ndim == 3:
        fy, fx = fy[..., None], fx[..., None]
    return ((a[i, j] * (1 - fx) + a[i, j + 1] * fx) * (1 - fy) + (a[i + 1, j] * (1 - fx) + a[i + 1, j + 1] * fx) * fy).astype(F)


def pulso(m, amp, lam, semilla):
    """Mano alzada: deforma una máscara con un temblor de amp píxeles y longitud de onda lam."""
    h, w = m.shape
    return mueve(m, ruido(h, w, lam, lam * 3, semilla) * amp, ruido(h, w, lam, lam * 3, semilla + 1) * amp)


_FUENTES = {}


def fuente(letra, cuerpo):
    k = (letra, int(cuerpo))
    if k not in _FUENTES:
        _FUENTES[k] = ImageFont.truetype(LETRA[letra], k[1])
    return _FUENTES[k]


class Celda:
    """Una pieza del atlas: color lineal, cobertura, rugosidad, metal y relieve en metros."""

    def __init__(self, w, h, ancho_m, base='#ffffff', rug=0.6, metal=0.0, a=1.0):
        self.w, self.h, self.ppm = w, h, w / ancho_m
        self.c = np.broadcast_to(lin(base), (h, w, 3)).copy()
        self.a = np.full((h, w), a, F)
        self.r = np.full((h, w), rug, F)
        self.t = np.full((h, w), metal, F)
        self.z = np.zeros((h, w), F)
        self.y, self.x = np.mgrid[0:h, 0:w].astype(F)
        self.y, self.x = (self.y + 0.5) / self.ppm, (self.x + 0.5) / self.ppm                # metros desde arriba a la izquierda
        self.W, self.H = w / self.ppm, h / self.ppm

    def ruido(self, lmin, lmax, semilla, **k):
        """Como ruido(), con las longitudes de onda en metros."""
        return ruido(self.h, self.w, max(2.0, lmin * self.ppm), lmax * self.ppm, semilla, **k)

    def canto(self):
        """Distancia al borde de la celda, en metros."""
        return np.minimum(np.minimum(self.x, self.W - self.x), np.minimum(self.y, self.H - self.y))

    def pinta(self, m, color, rug=None, metal=None, sube=0.0):
        """Capa opaca de color con máscara m (0-1) sobre lo que hay; sube: relieve que añade (m)."""
        m = np.clip(m, 0, 1).astype(F)
        c = lin(color) if isinstance(color, (str, tuple)) else np.asarray(color, F)
        self.c += (c - self.c) * m[..., None]
        if rug is not None:
            self.r += (rug - self.r) * m
        if metal is not None:
            self.t += (metal - self.t) * m
        if sube:
            self.z += m * sube
        return self

    def tine(self, m, k):
        """Multiplica el color por k (número o rgb) donde m."""
        self.c *= 1 + np.clip(m, 0, 1)[..., None] * (np.asarray(k, F) - 1)
        return self

    def letras(self, txt, letra, alto, cx, cy, xs=1.0, maximo=None, gordo=0.0, sep=0.0, giro=0.0):
        """Máscara de un renglón: alto = altura de las mayúsculas en metros; (cx, cy) su centro; xs estrecha; maximo: ancho tope."""
        px = alto * self.ppm
        f = fuente(letra, 200)
        caja = f.getbbox('H')
        cap = caja[3] - caja[1]
        if sep:
            xx, partes = 0.0, []
            for ch in txt:
                partes.append((ch, xx))
                xx += f.getlength(ch) + sep * cap
            largo = xx - sep * cap
        else:
            partes, largo = [(txt, 0.0)], f.getlength(txt)
        im = Image.new('L', (int(largo) + 160, 480), 0)
        d = ImageDraw.Draw(im)
        for ch, x in partes:
            d.text((80 + x, 100), ch, font=f, fill=255, stroke_width=int(round(gordo * cap)))
        k = px / cap
        kx = k * xs
        if maximo and largo * kx > maximo * self.ppm:
            kx = maximo * self.ppm / largo
        n = 2 if giro else 1
        im = im.resize((max(1, int(round(im.width * kx * n))), max(1, int(round(im.height * k * n)))), Image.LANCZOS)
        ox, oy = (80 + largo / 2) * kx * n, (100 + caja[1] + cap / 2) * k * n
        if giro:
            q = Image.new('L', (im.width * 2, im.width * 2), 0)
            q.paste(im, (int(im.width - ox), int(im.width - oy)))
            im = q.rotate(giro, Image.BICUBIC).resize((q.width // 2, q.height // 2), Image.LANCZOS)
            ox, oy = im.width / 2, im.height / 2
        lienzo = Image.new('L', (self.w, self.h), 0)
        lienzo.paste(im, (int(round(cx * self.ppm - ox)), int(round(cy * self.ppm - oy))))
        return np.asarray(lienzo, F) / 255

    def trazo(self, fn, ss=2):
        """Máscara dibujada con ImageDraw en metros: fn(d, k), con k = píxeles por metro del lienzo de dibujo."""
        im = Image.new('L', (self.w * ss, self.h * ss), 0)
        fn(ImageDraw.Draw(im), self.ppm * ss)
        return np.asarray(im.resize((self.w, self.h), Image.LANCZOS), F) / 255

    def redondo(self, x, y, r, borde=1.0):
        return paso(borde / 2, -borde / 2, (np.hypot(self.x - x, self.y - y) - r) * self.ppm)

    def marco(self, x0, y0, x1, y1, r=0.0, borde=1.0):
        """Rectángulo de esquinas redondeadas (metros)."""
        dx, dy = np.abs(self.x - (x0 + x1) / 2) - (x1 - x0) / 2 + r, np.abs(self.y - (y0 + y1) / 2) - (y1 - y0) / 2 + r
        d = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r
        return paso(borde / 2, -borde / 2, d * self.ppm)

    def tornillo(self, x, y, r=0.007, color='#3a3835', oxido=0.5, semilla=0):
        m = self.redondo(x, y, r)
        self.pinta(m, color, 0.5, 0.6)
        d = np.hypot(self.x - x, self.y - y)
        self.z += 0.0022 * np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1))
        self.tine(paso(r * 1.7, r * 0.9, d) * (1 - m), 0.6)
        if oxido:                                             # lágrima de óxido hacia abajo
            t = (self.y - y) / (0.045 + 0.04 * random.Random(semilla).random())
            g = np.exp(-((self.x - x) / (r * (0.75 - 0.35 * np.clip(t, 0, 1)))) ** 2) * (t > 0) * np.clip(1 - t, 0, 1) ** 1.4
            self.tine(g * oxido, (0.62, 0.36, 0.19))

    def polvo(self, semilla, k=1.0, arriba=1.0):
        """Mugre de intemperie: velo desigual, chorreo que baja del canto de arriba y borde más sucio."""
        n = self.ruido(self.W * 0.08, self.W * 0.8, semilla)
        self.tine(paso(-0.6, 2.4, n) * 0.30 * k, (0.80, 0.74, 0.64))
        v = self.ruido(self.W * 0.012, self.W * 0.10, semilla + 1, est=14, ang=math.pi / 2, beta=0.4)
        self.tine(paso(0.5, 2.2, v) * np.clip(1 - self.y / (self.H * 0.75), 0, 1) * 0.35 * k * arriba, (0.66, 0.60, 0.51))
        e = np.exp(-self.canto() / (0.012 * self.W / 0.3))
        self.tine(e * paso(-0.8, 1.2, n) * 0.45 * k, (0.60, 0.54, 0.46))
        self.r += 0.10 * k * paso(-0.5, 2.0, n)

    def imagen(self, im, sube=0.0):
        """Estampa una imagen dibujada con Pillow (sRGB) del tamaño de la celda."""
        self.c = lin(np.asarray(im.convert('RGB').resize((self.w, self.h), Image.LANCZOS), F))
        return self

    def papel(self, semilla, sol=0.35, arruga=1.0, mancha=1.0):
        """Papel que lleva tiempo al sol: amarillea, se arruga, se despega y coge gotas de lluvia."""
        n = self.ruido(0.03, 0.3, semilla)
        self.c += (self.c.mean(-1, keepdims=True) * np.array([1.05, 1.0, 0.90], F) * 0.85 + 0.09 - self.c) * F(sol)
        self.tine(paso(0.0, 2.2, n) * 0.35 * mancha, (0.86, 0.76, 0.58))
        w = self.ruido(0.008, 0.10, semilla + 1, beta=1.3)
        cr = np.abs(self.ruido(0.05, 0.20, semilla + 2))                                     # pliegues: aristas vivas
        self.z += (w * 0.00030 - np.minimum(cr, 0.5) * 0.0016) * arruga
        self.tine((1 - paso(0.0, 0.05, cr)) * 0.35 * arruga, 0.80)
        b = paso(1.2, 1.9, self.ruido(0.006, 0.02, semilla + 3))
        self.tine(b * 0.18 * mancha, (0.80, 0.72, 0.58))
        self.tine(np.exp(-self.canto() / 0.006) * 0.35, (0.80, 0.72, 0.60))

    def relieve(self, ao=1.0):
        """→ (normal OpenGL 0-1, oclusión 0-1) a partir del relieve en metros."""
        gy, gx = np.gradient(self.z * self.ppm)
        n = np.stack([-gx, gy, np.ones_like(gx)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        o = 0.0
        for s in (2.5, 7.0):
            o = o + np.clip((difumina(self.z, s) - self.z) * self.ppm / s, 0, 1.2)
        return n * 0.5 + 0.5, np.clip(1 - 0.55 * ao * o, 0.25, 1)


# ------------------------------------------------------------------------------------------------ números y placas
def azulejo(c, n):
    """Azulejo crema con marco macizo pardo rojizo, pintado a mano, y cifra de trazo grueso y fino (fotos 025, 028 y 030)."""
    s = 1000 + n * 17
    r = random.Random(s)
    pardo = '#7d371b'
    c.c[:] = lin('#e9dcc0') * F(r.uniform(0.92, 1.03))
    c.tine(paso(-1.5, 2, c.ruido(0.02, 0.12, s)) * 0.5, (0.90, 0.86, 0.76))
    d = c.canto() + c.ruido(0.020, 0.09, s + 1, beta=1.5) * 0.00045                          # marco de casi un centímetro, a pincel: el pigmento se amontona en los bordes
    c.pinta(paso(0.0106, 0.0100, d) * (0.86 + 0.14 * paso(-1.2, 1.2, c.ruido(0.004, 0.05, s + 9))), pardo, 0.30)
    c.tine((np.exp(-((d - 0.0098) / 0.0007) ** 2) + np.exp(-(d / 0.0012) ** 2)) * 0.45, 0.62)
    t = str(n)
    alto = 0.078 if len(t) == 1 else 0.070
    m = c.letras(t, 'placa', alto, c.W / 2 + r.uniform(-1, 1) * 0.0015, c.H / 2 + r.uniform(-1, 1) * 0.002, xs=0.92 if len(t) == 1 else 0.74, maximo=0.080, gordo=0.022)
    m = pulso(m, 0.45, 24, s + 2)
    agua = paso(-2.5, 1.0, c.ruido(0.006, 0.05, s + 3))                                      # el pigmento se aclara a corros bajo el vidriado
    c.pinta(m * (0.88 + 0.12 * agua), pardo, 0.28)
    c.z += difumina(m, 1.5) * 0.00012 - 0.0011 * np.exp(-c.canto() / 0.0022) + c.ruido(0.012, 0.06, s + 4) * 0.00010
    c.tine(linea0(c.ruido(0.012, 0.035, s + 5), 0.6) * 0.16, (0.60, 0.50, 0.38))             # craquelado
    c.r[:] = np.clip(0.25 + 0.05 * c.ruido(0.01, 0.05, s + 6), 0.15, 0.5)
    if r.random() < 0.35:                                                                    # desportillado: barro rojo en un canto
        a, b = r.choice([(0, r.random()), (1, r.random()), (r.random(), 0), (r.random(), 1)])
        q = np.hypot(c.x - a * c.W, c.y - b * c.H) + c.ruido(0.003, 0.02, s + 7) * 0.0018
        m = paso(0.0105, 0.0092, q - r.uniform(0, 0.004))
        c.pinta(m, '#b9724e', 0.92, sube=-0.0011)
    c.polvo(s + 8, 0.55)


def baraja(n, tope=60):
    """Número que se pinta en la celda n. Los números de portal del juego no son los de las casas de verdad: cada uno se cambia por
    otro de sus mismas cifras y de su misma acera (par o impar), siempre el mismo."""
    def grupo(k):
        return [x for x in (range(1, 10) if k < 10 else range(10, tope + 1)) if x % 2 == k % 2]
    g = grupo(n)
    o = sorted(g, key=lambda x: (x * 7919 + 4177) % 104729 % 97)         # orden revuelto y repetible
    return o[(o.index(n) + 1 + len(o) // 3) % len(o)]


def chapa(c, n):
    """Chapa esmaltada azul, abombada, con filete y cifra blancos y el esmalte saltado en los cantos."""
    s = 3000 + n * 13
    r = random.Random(s)
    azul, blanco = '#1f3f7d', '#e6e6e0'
    c.c[:] = lin(azul) * F(r.uniform(0.85, 1.2))
    c.r[:] = 0.22
    c.pinta(paso(0.0009, 0.0003, np.abs(c.canto() - 0.0066) - 0.0010), blanco)
    m = c.letras(str(n), 'sans', 0.082, c.W / 2, c.H / 2, xs=0.86, maximo=0.082, gordo=0.0)
    c.pinta(m, blanco, sube=0.00010)
    bx, by = (c.x / c.W * 2 - 1), (c.y / c.H * 2 - 1)
    c.z += 0.0045 * (1 - bx ** 4) * (1 - by ** 4) + c.ruido(0.02, 0.08, s) * 0.00006
    for (x, y) in ((c.W / 2, 0.0145), (c.W / 2, c.H - 0.0145)):
        q = np.hypot(c.x - x, c.y - y) + c.ruido(0.003, 0.02, s + int(y * 1e4)) * 0.0017
        c.pinta(paso(0.0068, 0.0055, q - r.uniform(-0.002, 0.003)), '#4a2a1c', 0.85, 0.2, -0.0003)
        c.tornillo(x, y, 0.0042, '#6a645c', 0.9, s + int(y * 1e4))
    q = c.canto() + c.ruido(0.004, 0.05, s + 3) * 0.0016
    c.pinta(paso(0.0012, 0.0004, q - r.uniform(-0.0008, 0.0012)), '#50301f', 0.88, 0.15, -0.0003)
    c.polvo(s + 5, 0.7)


def marmol(c, s, tono='#d6d7d3'):
    """Mármol blanco de la zona: aguas grises muy flojas, poro cerrado y brillo matado por la intemperie."""
    c.c[:] = lin(tono)
    v = c.ruido(0.05, 0.5, s, beta=1.4, est=2.2, ang=0.5)
    c.tine(paso(0.2, 2.2, v) * 0.45, (0.86, 0.87, 0.88))
    c.tine((1 - paso(0, 0.10, np.abs(v + 0.25 * c.ruido(0.01, 0.06, s + 1)))) * 0.22, (0.72, 0.74, 0.77))
    c.r[:] = np.clip(0.52 + 0.06 * c.ruido(0.01, 0.1, s + 2), 0.35, 0.8)
    c.z += c.ruido(0.003, 0.02, s + 3) * 0.00004
    c.z -= 0.0010 * np.exp(-c.canto() / 0.0016)


def graba(c, m, s, color='#1c1b1a', hondo=0.0008, falta=0.05):
    """Letra grabada y pintada, con algo de pintura perdida."""
    f = paso(1.3, 2.4, c.ruido(0.004, 0.05, s)) * falta * 8
    c.pinta(m * np.clip(1 - f, 0, 1), color, 0.80)
    c.z -= difumina(m, 0.8) * hondo


def placa_calle(c, clave):
    """Placa de calle: mármol blanco satinado, tres renglones en versales negras estrechas (025, 039, 054), con sus cuatro tornillos."""
    R = SA.CALLES[clave]
    s = 5000 + list(SA.CALLES).index(clave) * 31
    r = random.Random(s)
    marmol(c, s, r.choice(['#d6d7d4', '#d3d5d4', '#dbd8d0', '#cfd1d1']))
    paso_, alto = (0.084, 0.053) if len(R) == 3 else (0.100, 0.060)
    y0 = c.H / 2 - paso_ * (len(R) - 1) / 2
    m = np.zeros((c.h, c.w), F)
    for i, t in enumerate(R):
        m = np.maximum(m, c.letras(t, 'placa', alto, c.W / 2, y0 + i * paso_, xs=0.70, maximo=0.41, sep=0.06, gordo=0.020))
    graba(c, m, s + 5)
    for i, (x, y) in enumerate(((0.017, 0.017), (c.W - 0.017, 0.017), (0.017, c.H - 0.017), (c.W - 0.017, c.H - 0.017))):
        c.tornillo(x + r.gauss(0, 0.001), y + r.gauss(0, 0.001), 0.0068, r.choice(['#35322f', '#3f3a35', '#4a3a30']), r.uniform(0.2, 0.8) * (1 if i < 2 else 0.5), s + 40 + i)
    c.polvo(s + 8, 0.9)


def ceramica(c, s, nx, ny, base='#eee9db'):
    """Panel de azulejos: junta, abombado de cada pieza y vidriado."""
    lx, ly = c.W / nx, c.H / ny
    u, v = c.x / lx, c.y / ly
    d = np.minimum(np.minimum(u % 1, 1 - u % 1) * lx, np.minimum(v % 1, 1 - v % 1) * ly)
    g = np.random.default_rng(s).uniform(0.93, 1.03, (ny, nx)).astype(F)[np.minimum(v.astype(int), ny - 1), np.minimum(u.astype(int), nx - 1)]
    c.c[:] = lin(base) * g[..., None]
    c.r[:] = np.clip(0.16 + 0.04 * c.ruido(0.02, 0.1, s), 0.1, 0.4)
    c.z += c.ruido(0.04, 0.2, s + 1) * 0.00012 - 0.0012 * np.exp(-d / 0.0022)
    return d


def junta(c, d, s):
    m = paso(0.0016, 0.0008, d + c.ruido(0.004, 0.02, s) * 0.0002)
    c.pinta(m, '#a39a8a', 0.9, sube=-0.0006)
    c.tine(linea0(c.ruido(0.014, 0.05, s + 1), 0.6) * 0.14, (0.62, 0.54, 0.44))
    c.polvo(s + 2, 0.5)


def cenefa(c, m0, m1, color, s):
    """Cenefa de roleos sencilla entre dos distancias al borde (m)."""
    e = c.canto()
    c.pinta(paso(0.0008, 0.0002, np.abs(e - m0) - 0.0012), color)
    c.pinta(paso(0.0008, 0.0002, np.abs(e - m1) - 0.0012), color)
    p = (m1 - m0) * 1.55
    a = (m0 + m1) / 2
    lado = np.where(np.minimum(c.y, c.H - c.y) < np.minimum(c.x, c.W - c.x), c.x - c.W / 2, c.y - c.H / 2)
    onda = np.sin(lado / p * math.pi) * (m1 - m0) * 0.24
    c.pinta(paso(0.0010, 0.0002, np.abs(e - a - onda) - 0.0016) * (e > m0) * (e < m1), color)
    q = np.hypot((lado / p + 0.5) % 1 * p - p / 2, e - a + np.where(np.cos(lado / p * math.pi + 0) > 0, 0, 0) - 0)
    c.pinta(paso(0.0046, 0.0038, q) * (e > m0) * (e < m1), color)


def panel_plaza(c):
    """PLAZA DE ESPAÑA en azulejo, seis por tres."""
    s = 7000
    d = ceramica(c, s, 6, 3)
    azul = '#23407f'
    c.pinta(paso(0.028, 0.0275, c.canto()), '#d7a94b')
    cenefa(c, 0.030, 0.062, azul, s)
    m = np.maximum(c.letras('PLAZA', 'placa', 0.066, c.W / 2, 0.145, xs=0.95, sep=0.10, gordo=0.03), c.letras('DE ESPAÑA', 'placa', 0.092, c.W / 2, 0.285, xs=0.86, sep=0.05, maximo=0.70, gordo=0.03))
    m = pulso(m, 0.7, 24, s + 3)
    c.pinta(m * (0.86 + 0.14 * paso(-2, 1, c.ruido(0.01, 0.06, s + 4))), azul)
    junta(c, d, s + 5)


def placa_grande(c, clave):
    """Placas de los edificios: mármol grabado, o azulejo en la fuente y el lavadero."""
    s = 7300 + sum(map(ord, clave))
    if clave in ('fuente', 'lavadero'):
        d = ceramica(c, s, 4, 2)
        tinta = '#23407f' if clave == 'fuente' else '#2f6a4a'
        c.pinta(paso(0.0165, 0.016, c.canto()), tinta)
        c.pinta(paso(0.0008, 0.0002, np.abs(c.canto() - 0.026) - 0.0014), '#c98f35')
        R = (('FUENTE', 0.066, 0.115), ('DE LOS CAÑOS', 0.066, 0.225), ('AÑO 1880', 0.034, 0.312)) if clave == 'fuente' else \
            (('LAVADERO', 0.082, 0.150), ('DEL PUEBLO', 0.052, 0.262))
        m = np.zeros((c.h, c.w), F)
        for t, a, y in R:
            m = np.maximum(m, c.letras(t, 'placa', a, c.W / 2, y, xs=0.9, maximo=0.66, sep=0.06, gordo=0.03))
        c.pinta(pulso(m, 0.7, 24, s + 3), tinta)
        junta(c, d, s + 5)
        return
    marmol(c, s)
    R = (('CASA', 0.070, 0.125), ('CONSISTORIAL', 0.070, 0.245)) if clave == 'consistorial' else (('CONSULTORIO', 0.062, 0.130), ('MÉDICO', 0.062, 0.240))
    m = np.zeros((c.h, c.w), F)
    for t, a, y in R:
        m = np.maximum(m, c.letras(t, 'placa', a, c.W / 2, y, xs=0.86, maximo=0.68, sep=0.08, gordo=0.024))
    c.pinta(paso(0.0009, 0.0002, np.abs(c.canto() - 0.022) - 0.0010), '#2a2927', sube=-0.0005)
    graba(c, m, s + 5, hondo=0.0011)
    for i, (x, y) in enumerate(((0.04, 0.04), (c.W - 0.04, 0.04), (0.04, c.H - 0.04), (c.W - 0.04, c.H - 0.04))):
        c.tornillo(x, y, 0.008, '#8d8a82', 0.55, s + i)
    c.polvo(s + 8, 0.8)


def placa_ayuntamiento(c):
    """Chapa lacada blanca con un escudo genérico (torre y ondas: no es el oficial) y el rótulo en serif."""
    s = 7600
    c.c[:] = lin('#d8d9d6')
    c.r[:] = 0.34
    e = c.canto()
    c.pinta(paso(0.0009, 0.0002, np.abs(e - 0.012) - 0.0010), '#6f1f24')
    x0, y0, L = 0.115, 0.185, 0.115                            # escudo
    u, v = (c.x - x0) / L, (c.y - y0) / L
    borde = np.maximum(np.abs(u) - 0.5, np.maximum(-v - 0.62, v - 0.62 + 0.62 * np.clip((np.abs(u) / 0.5), 0, 1) ** 2.2 * 0.55))
    esc = paso(0.5, -0.5, borde * L * c.ppm)
    c.pinta(esc, '#6f1f24')
    den = paso(0.5, -0.5, (borde + 0.035) * L * c.ppm)
    c.pinta(den, '#d9d3c0')
    torre = ((np.abs(u) < 0.13) & (v > -0.38) & (v < 0.18)) | ((np.abs(u) < 0.18) & (v > -0.42) & (v < -0.32) & ((u * 14 + 20) % 2 > 0.8))
    c.pinta(difumina(torre.astype(F), 0.7) * den, '#8a6a3a')
    c.pinta(difumina(((np.hypot(u, (v + 0.12) * 0.8) < 0.055) | ((np.abs(u) < 0.05) & (v > 0.02) & (v < 0.18))).astype(F), 0.6) * den, '#2b241c')
    for i in range(3):
        c.pinta(paso(0.030, 0.018, np.abs(v - 0.27 - i * 0.095 - 0.018 * np.sin(u * 19 + i))) * den, '#2f5f8f')
    m = np.zeros((c.h, c.w), F)
    for t, a, y in (('AYUNTAMIENTO', 0.045, 0.125), ('DE', 0.026, 0.192), ('ALBANCHEZ', 0.052, 0.264)):
        m = np.maximum(m, c.letras(t, 'romana', a, 0.385, y, xs=0.86, maximo=0.355, sep=0.04))
    c.pinta(m, '#1d1c1b', sube=0.0002)
    c.z += c.ruido(0.05, 0.4, s) * 0.00035
    for i, (x, y) in enumerate(((0.022, 0.022), (c.W - 0.022, 0.022), (0.022, c.H - 0.022), (c.W - 0.022, c.H - 0.022))):
        c.tornillo(x, y, 0.006, '#8d8a82', 0.6, s + i)
    c.polvo(s + 1, 0.8)


def aviso_plaza(c):
    """Aviso municipal de chapa blanca con letra roja, como el de la fachada del ayuntamiento (046), sin escudo."""
    s = 7700
    c.c[:] = lin('#d5d6d3')
    c.r[:] = 0.36
    for t, l, a, y, col in (('AYUNTAMIENTO DE ALBANCHEZ', 'romana', 0.0155, 0.062, '#232220'), ('PROHIBIDO', 'sans', 0.039, 0.150, '#b3231f'),
                            ('JUGAR AL BALÓN', 'sans', 0.032, 0.222, '#b3231f'), ('EN LA PLAZA', 'sans', 0.032, 0.290, '#b3231f')):
        c.pinta(c.letras(t, l, a, c.W / 2, y, xs=0.86, maximo=0.335) * (0.93 if l == 'sans' else 1), col)
    c.pinta(c.marco(0.06, 0.092, c.W - 0.06, 0.0935), '#b3231f')
    c.pinta(c.letras('Gracias por su colaboración', 'serifn', 0.0125, c.W / 2, 0.352, maximo=0.3), '#232220')
    c.z += c.ruido(0.05, 0.4, s) * 0.0004 - 0.0008 * np.exp(-c.canto() / 0.002)
    for i, (x, y) in enumerate(((0.018, 0.018), (c.W - 0.018, 0.018), (0.018, c.H - 0.018), (c.W - 0.018, c.H - 0.018))):
        c.tornillo(x, y, 0.005, '#7b766c', 0.9, s + i)
    c.c += (c.c.mean(-1, keepdims=True) - c.c) * F(0.14)       # el rojo se come con el sol
    c.polvo(s + 1, 1.0)


def azulejo_sendero(c):
    """Azulejo del sendero, hecho a mano: fondo barro claro, canto negro y letra gruesa (043)."""
    s = 7800
    c.c[:] = lin('#c29f7e')
    c.tine(paso(-1.5, 2, c.ruido(0.02, 0.15, s)) * 0.5, (0.90, 0.85, 0.80))
    d = c.canto() + c.ruido(0.020, 0.12, s + 1, beta=1.4) * 0.0005
    c.pinta(paso(0.0072, 0.0065, d), '#20242c', sube=0.0006)
    m = pulso(c.letras('PR- A355', 'palo', 0.044, c.W / 2, 0.050, xs=1.0, maximo=0.232, gordo=0.045, sep=0.05), 1.4, 26, s + 2)
    c.pinta(m, '#22262e', sube=0.0005)
    for y, col in ((0.120, '#dcd9d0'), (0.180, '#d3a312')):
        q = pulso(c.marco(0.066, y - 0.0215, c.W - 0.066, y + 0.0215, 0.002), 0.6, 40, s + int(y * 1e3))
        c.pinta(q, '#5a4632', sube=0.0)
        c.pinta(pulso(c.marco(0.0685, y - 0.019, c.W - 0.0685, y + 0.019, 0.002), 0.6, 40, s + int(y * 1e3)), col, sube=0.0005)
    c.z += c.ruido(0.010, 0.06, s + 5) * 0.00009 - 0.0010 * np.exp(-c.canto() / 0.002)
    c.r[:] = np.clip(0.24 + 0.05 * c.ruido(0.01, 0.06, s + 6), 0.14, 0.5)
    c.polvo(s + 7, 0.5)


# ------------------------------------------------------------------------------------------------ reloj y señales
def reloj(c):
    """Esfera de la torre (001, 002): blanca, minutos de puntos, cifras arábigas derechas y agujas anchas. Marca las cinco y siete, que es la
    hora que da el sol del mapa."""
    s = 8000
    x, y = c.x - c.W / 2, c.y - c.H / 2
    d, a = np.hypot(x, y), np.arctan2(x, -y)
    c.c[:] = lin('#e6e5e0')
    c.r[:] = 0.42
    for i in range(60):
        t = i * math.pi / 30
        c.pinta(c.redondo(c.W / 2 + math.sin(t) * 0.462, c.H / 2 - math.cos(t) * 0.462, 0.0098 if i % 5 else 0.0140), '#1a1a1a')
    for i in range(1, 13):
        t = i * math.pi / 6
        c.pinta(c.letras(str(i), 'sansn', 0.098, c.W / 2 + math.sin(t) * 0.376, c.H / 2 - math.cos(t) * 0.376, xs=0.84, gordo=0.018), '#161616')
    c.z += 0.006 * (1 - (d / 0.52) ** 2)

    def aguja(ang, largo, cola, ancho, punta):
        ca, sa = math.sin(ang), -math.cos(ang)
        u, v = x * ca + y * sa, -x * sa + y * ca
        an = np.where(u > largo * punta, ancho * np.clip((largo - u) / (largo * (1 - punta)), 0, 1), ancho * (0.62 + 0.38 * np.clip(u / (largo * punta), 0, 1)))
        an = np.where(u < 0, ancho * (0.62 + 0.9 * np.clip(-u / cola, 0, 1)), an)
        return paso(0.6, -0.6, np.maximum(np.maximum(np.abs(v) - an, u - largo), -u - cola) * c.ppm)
    for ang, lo, co, an, pu in ((math.radians(153.5), 0.255, 0.075, 0.025, 0.55), (math.radians(42), 0.41, 0.095, 0.016, 0.72)):
        m = aguja(ang, lo, co, an, pu)
        c.tine(mueve(difumina(m, 5), -8, -9) * (1 - m) * 0.45, 0.45)                        # sombra corta sobre la esfera
        c.pinta(m, '#141414', 0.35, sube=0.004)
    c.pinta(c.redondo(c.W / 2, c.H / 2, 0.028), '#1c1c1c', 0.3, sube=0.003)
    c.polvo(s + 1, 0.6)
    v = c.ruido(0.015, 0.09, s + 2, est=10, ang=math.pi / 2, beta=0.4)
    c.tine(paso(0.6, 2.2, v) * paso(-0.1, 0.45, y) * 0.35, (0.72, 0.64, 0.52))
    c.pinta(paso(0.4985, 0.5015, d), '#161616', 0.45, sube=0.012)


def flecha(d, k, p, ancho, punta, col=255):
    """Polilínea con punta de flecha al final."""
    q = [(x * k, y * k) for x, y in p]
    (xa, ya), (xb, yb) = q[-2], q[-1]
    L = math.hypot(xb - xa, yb - ya)
    ux, uy = (xb - xa) / L, (yb - ya) / L
    t = punta * k
    base = (xb - ux * t, yb - uy * t)
    d.line(q[:-1] + [(base[0] + ux * 2, base[1] + uy * 2)], fill=col, width=int(ancho * k), joint='curve')
    d.polygon([(xb, yb), (base[0] - uy * t * 0.62, base[1] + ux * t * 0.62), (base[0] + uy * t * 0.62, base[1] - ux * t * 0.62)], fill=col)


def senal(c, cual):
    """Señales de catálogo, algo comidas por el sol, con la trama del reflectante."""
    s = 8200 + list(SA.SENALES).index(cual) * 29
    forma = SA.SENALES[cual][0]
    rojo, azul, blanco, negro = '#b01e22', '#17498f', '#dcdcd6', '#171717'
    L, m0 = c.W, c.W / 2
    x, y = c.x - m0, c.y - m0
    d = np.hypot(x, y)
    disco = lambda r: paso(0.6, -0.6, (d - r * L) * c.ppm)     # noqa: E731
    if forma.startswith('triangulo'):
        V, rr = SA.vertices(forma)
        q = np.array([(vx * L, -vy * L) for vx, vy in V], F)

        def tri(mete):
            f = None
            for i in range(3):
                a, b = q[i], q[(i + 1) % 3]
                n = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a)
                if n @ (q.mean(0) - a) > 0:
                    n = -n
                e = (x - a[0]) * n[0] + (y - a[1]) * n[1]
                f = e if f is None else np.maximum(f, e)
            return paso(0.6, -0.6, (f - rr * L + mete) * c.ppm)
        c.c[:] = lin(rojo)
        c.pinta(tri(0.066), blanco)
        if cual == 'calzada_estrecha':
            def f(g, k):
                for t in (-1, 1):
                    P = [(m0 + t * 0.098, 0.545), (m0 + t * 0.098, 0.445), (m0 + t * 0.047, 0.385), (m0 + t * 0.047, 0.275)]
                    g.line([(a * k, b * k) for a, b in P], fill=255, width=int(0.034 * k), joint='curve')
            c.pinta(c.trazo(f) * tri(0.072), negro)
    elif cual == 'entrada_prohibida':
        c.c[:] = lin(rojo)
        c.pinta(paso(0.0025, 0.001, np.abs(d - 0.478 * L) - 0.002), blanco)
        c.pinta(c.marco(m0 - 0.205, m0 - 0.05, m0 + 0.205, m0 + 0.05), blanco)
    elif cual == 'prohibido_aparcar':
        c.c[:] = lin(rojo)
        c.pinta(disco(0.405), azul)
        c.pinta(paso(0.6, -0.6, (np.abs((x - y) / math.sqrt(2)) - 0.028) * c.ppm) * disco(0.41), rojo)
    elif cual in ('max_20', 'anchura_2m'):
        c.c[:] = lin(rojo)
        c.pinta(disco(0.395), blanco)
        if cual == 'max_20':
            c.pinta(c.letras('20', 'sans', 0.215, m0, m0, xs=0.88, maximo=0.33, gordo=0.005), negro)
        else:
            c.pinta(c.letras('2 m', 'sans', 0.135, m0, m0, xs=0.86, maximo=0.215), negro)
            c.pinta(c.trazo(lambda g, k: [g.polygon([((m0 + t * 0.125) * k, m0 * k), ((m0 + t * 0.212) * k, (m0 - 0.058) * k), ((m0 + t * 0.212) * k, (m0 + 0.058) * k)], fill=255)
                                         for t in (-1, 1)]) * disco(0.385), negro)
    elif cual == 'glorieta':
        c.c[:] = lin(azul)

        def f(g, k):
            for i in range(3):
                a0 = math.radians(120 * i - 75)
                P = [(m0 + 0.158 * math.cos(a0 - math.radians(82) * j / 14), m0 + 0.158 * math.sin(a0 - math.radians(82) * j / 14)) for j in range(15)]
                a1 = a0 - math.radians(82)
                P.append((P[-1][0] + 0.085 * math.sin(a1 - 0.18), P[-1][1] - 0.085 * math.cos(a1 - 0.18)))
                flecha(g, k, P, 0.046, 0.084)
        c.pinta(c.trazo(f), blanco)
        c.pinta(paso(0.0025, 0.001, np.abs(d - 0.478 * L) - 0.002), blanco)
    else:                                                       # dirección única
        c.c[:] = lin(azul)
        c.pinta(c.trazo(lambda g, k: flecha(g, k, [(m0, 0.50), (m0, 0.30), (m0, 0.085)], 0.088, 0.165)), blanco)
        c.pinta(paso(0.0022, 0.001, np.abs(c.canto() - 0.013) - 0.002), blanco)
    rojos = (c.c[..., 0] > 2.2 * c.c[..., 2]).astype(F)
    c.c += (np.array([0.42, 0.13, 0.11], F) - c.c) * (rojos * (0.10 + 0.20 * random.Random(s).random()))[..., None]   # el rojo se aclara
    c.r[:] = 0.40
    p = 0.0085                                                 # celdillas del reflectante
    h1 = np.minimum(np.abs((c.x / p) % 1 - 0.5), np.abs((c.y / p + (np.floor(c.x / p) % 2) * 0.5) % 1 - 0.5))
    c.tine(paso(0.05, 0.0, h1) * 0.10, 0.75)
    c.z += c.ruido(0.08, 0.5, s) * 0.00018
    q = c.ruido(0.004, 0.02, s + 2)
    c.pinta(paso(2.9, 3.2, q) * 0.8, '#6a5a4c', 0.8, sube=-0.0002)
    c.tine(linea0(c.ruido(0.04, 0.3, s + 4, est=5, ang=0.4), 0.7) * paso(0.6, 1.6, c.ruido(0.06, 0.3, s + 5)) * 0.5, 0.72)
    c.polvo(s + 6, 1.0)


def dorso(c, galva=False):
    s = 8600 + galva
    c.c[:] = lin('#8c8f90' if not galva else '#9da1a1')
    n = c.ruido(0.004, 0.03, s, beta=0.4) if galva else c.ruido(0.03, 0.2, s)
    c.tine(paso(-1.5, 1.8, n), 0.80 if galva else 0.88)
    c.t[:] = 0.75 if galva else 0.35
    c.r[:] = np.clip(0.46 + 0.07 * n, 0.25, 0.8)
    c.z += c.ruido(0.05, 0.3, s + 1) * 0.0003
    c.polvo(s + 2, 0.9)


# ------------------------------------------------------------------------------------------------ buzones y paneles
def buzon(c, color):
    """Frente de buzón de casa: chapa pintada, boca con visera, tarjetero y cerradura (026, 045, 051)."""
    s = 9000 + sum(map(ord, color))
    base = {'blanco': '#dedbd3', 'negro': '#212121', 'rojo': '#74291f'}[color]
    c.c[:] = lin(base)
    c.r[:] = 0.42
    W, H = c.W, c.H
    c.z += c.ruido(0.04, 0.2, s) * 0.0003 - 0.0025 * np.exp(-c.canto() / 0.004)
    v = c.marco(0.028, 0.045, W - 0.028, 0.098, 0.006)          # visera de la boca
    c.z += v * 0.007 * np.clip((c.y - 0.040) / 0.055, 0, 1)
    c.tine(np.exp(-np.abs(c.y - 0.101) / 0.0028) * (c.x > 0.028) * (c.x < W - 0.028), 0.18)
    c.pinta(c.marco(0.036, 0.0965, W - 0.036, 0.1035), '#060606', 0.9)
    p = c.marco(0.016, 0.125, W - 0.016, H - 0.018, 0.004)      # portezuela
    e = p - c.marco(0.0185, 0.1275, W - 0.0185, H - 0.0205, 0.004)
    c.tine(e, 0.35)
    c.z += p * 0.0015
    t = c.marco(W / 2 - 0.048, 0.155, W / 2 + 0.048, 0.187, 0.002)
    c.pinta(t, '#8e8f8d', 0.35, 0.7, 0.0012)
    c.pinta(c.marco(W / 2 - 0.044, 0.159, W / 2 + 0.044, 0.183), '#d8d0b8', 0.7, 0)
    c.pinta(c.trazo(lambda g, k: [g.line([((W / 2 - 0.036) * k, y * k), ((W / 2 + (0.03 if y < 0.17 else 0.012)) * k, (y + 0.0008) * k)], fill=255, width=int(0.0022 * k)) for y in (0.167, 0.175)]) * 0.75, '#3a4460')
    c.pinta(c.redondo(W / 2, 0.262, 0.0088), '#a5a49e', 0.3, 0.85, 0.002)
    c.pinta(c.marco(W / 2 - 0.0008, 0.257, W / 2 + 0.0008, 0.267), '#0c0c0c', 0.8, 0)
    q = c.canto() + c.ruido(0.004, 0.05, s + 1) * 0.0022
    c.pinta(paso(0.0016, 0.0006, q), '#5a3524', 0.9, 0.1, -0.0002)
    m = paso(2.7, 3.1, c.ruido(0.005, 0.04, s + 2))
    c.pinta(m * 0.85, '#6b4028', 0.9, 0.1, -0.0002)
    c.tine(mueve(difumina(m, 3), 0, -10) * 0.5, (0.75, 0.55, 0.40))
    c.polvo(s + 3, 1.0)


def buzon_amarillo(c):
    """Buzón público amarillo del ayuntamiento (046, 051): sin emblema ni marca; la palabra BUZÓN y un sobre."""
    s = 9100
    W, H = c.W, c.H
    c.c[:] = lin('#d9a51b')
    c.r[:] = 0.40
    c.z += -0.004 * np.exp(-c.canto() / 0.006) + c.ruido(0.05, 0.3, s) * 0.0003
    c.z += c.marco(0.028, 0.055, W - 0.028, H - 0.028, 0.006) * 0.003
    c.tine((c.marco(0.024, 0.051, W - 0.024, H - 0.024, 0.006) - c.marco(0.028, 0.055, W - 0.028, H - 0.028, 0.006)), 0.42)
    v = c.marco(0.10, 0.090, W - 0.10, 0.152, 0.004)
    c.z += v * 0.009 * np.clip((c.y - 0.085) / 0.065, 0, 1)
    c.pinta(c.marco(0.108, 0.150, W - 0.108, 0.160), '#0a0906', 0.9)
    c.pinta(c.letras('CARTAS', 'palo', 0.018, W / 2, 0.118, sep=0.18), '#1c1a14')
    c.pinta(c.letras('BUZÓN', 'palo', 0.052, W / 2, 0.232, sep=0.12, maximo=0.34), '#1c1a14')
    x0, y0, x1, y1 = W / 2 - 0.062, 0.290, W / 2 + 0.062, 0.374
    c.pinta(c.marco(x0, y0, x1, y1, 0.004), '#1c1a14')
    c.pinta(c.marco(x0 + 0.005, y0 + 0.005, x1 - 0.005, y1 - 0.005, 0.002), '#d9a51b')
    c.pinta(c.trazo(lambda g, k: g.line([((x0 + 0.004) * k, (y0 + 0.004) * k), (W / 2 * k, (y0 + 0.050) * k), ((x1 - 0.004) * k, (y0 + 0.004) * k)], fill=255, width=int(0.005 * k), joint='curve')), '#1c1a14')
    c.pinta(c.marco(0.115, 0.425, W - 0.115, 0.520, 0.002), '#dcd9ce', 0.35, sube=0.0006)
    for t, a, y in (('RECOGIDA', 0.0125, 0.446), ('Lunes a viernes', 0.0095, 0.472), ('9:30 h', 0.0125, 0.496)):
        c.pinta(c.letras(t, 'palo', a, W / 2, y, maximo=0.24), '#2a2a2a')
    c.pinta(c.redondo(W - 0.060, 0.33, 0.012), '#a5a49e', 0.3, 0.85, 0.002)
    c.pinta(c.marco(W - 0.061, 0.324, W - 0.059, 0.336), '#0c0c0c', 0.8, 0)
    m = paso(2.8, 3.2, c.ruido(0.005, 0.04, s + 2))
    c.pinta(m * 0.85, '#6b4a28', 0.9, 0.1, -0.0002)
    c.c += (c.c.mean(-1, keepdims=True) * np.array([1.25, 1.0, 0.45], F) - c.c) * F(0.16)
    c.polvo(s + 3, 0.9)


def vineta(d, x, y, w, h, tema, az):
    """Estampitas del panel, dibujadas aquí: acueducto, fuente, almendros y sierra."""
    d.rectangle([x, y, x + w, y + h], fill=(150, 178, 190))
    M = [(x, y + h * 0.62)] + [(x + w * i / 8, y + h * (0.32 + 0.22 * az.random())) for i in range(9)] + [(x + w, y + h), (x, y + h)]
    d.polygon(M, fill=(120, 118, 98))
    d.polygon([(x, y + h)] + [(x + w * i / 8, y + h * (0.62 + 0.10 * az.random())) for i in range(9)] + [(x + w, y + h)], fill=(168, 142, 98))
    if tema == 'arcos':
        d.rectangle([x + w * 0.06, y + h * 0.36, x + w * 0.94, y + h * 0.46], fill=(188, 158, 112))
        for i in range(6):
            xx = x + w * (0.06 + 0.148 * i)
            d.rectangle([xx, y + h * 0.46, xx + w * 0.045, y + h * 0.82], fill=(176, 146, 102))
            d.pieslice([xx + w * 0.045, y + h * 0.42, xx + w * 0.148, y + h * 0.70], 180, 360, fill=(116, 116, 98))
    elif tema == 'fuente':
        d.rectangle([x + w * 0.12, y + h * 0.40, x + w * 0.88, y + h * 0.84], fill=(222, 216, 202))
        d.pieslice([x + w * 0.34, y + h * 0.16, x + w * 0.66, y + h * 0.66], 180, 360, fill=(236, 233, 224))
        d.rectangle([x + w * 0.34, y + h * 0.40, x + w * 0.66, y + h * 0.66], fill=(236, 233, 224))
        for i in range(4):
            d.ellipse([x + w * (0.18 + 0.17 * i), y + h * 0.74, x + w * (0.29 + 0.17 * i), y + h * 0.84], fill=(70, 74, 70))
    elif tema == 'pueblo':
        for _ in range(46):
            a, b = x + w * az.uniform(0.12, 0.84), y + h * az.uniform(0.40, 0.74)
            k = az.randint(205, 242)
            d.rectangle([a, b, a + w * az.uniform(0.05, 0.10), b + h * 0.10], fill=(k, k - 3, k - 12))
        d.rectangle([x + w * 0.46, y + h * 0.24, x + w * 0.53, y + h * 0.52], fill=(190, 158, 122))
    else:
        for _ in range(16):
            a, b, r = x + w * az.uniform(0.05, 0.92), y + h * az.uniform(0.58, 0.88), w * az.uniform(0.03, 0.06)
            d.ellipse([a - r, b - r * 1.3, a + r, b + r * 0.6], fill=(98 + az.randint(0, 30), 112 + az.randint(0, 20), 70))


def panel_sendero(c):
    """Panel del sendero de las aguas: textos, plano y perfil inventados aquí (no sirven de guía), sin escudos ni logotipos; lámina agrietada y comida por el sol (009)."""
    s = 9300
    az = random.Random(s)
    W, H = c.w * 2, c.h * 2
    im = Image.new('RGB', (W, H), (229, 220, 180))
    d = ImageDraw.Draw(im)
    u = W / 1000.0
    T = lambda x, y, t, l, a, col=(52, 58, 74): d.text((x * u, y * u), t, font=fuente(l, a * u), fill=col)   # noqa: E731
    d.rectangle([28 * u, 34 * u, 132 * u, 132 * u], fill=(222, 196, 58))
    T(40, 44, 'PR-A', 'palo', 34, (244, 240, 222))
    T(48, 82, '355', 'palo', 40, (244, 240, 222))
    T(168, 44, 'Sendero de las Aguas', 'palo', 66)
    T(170, 112, 'Albanchez · Sierra de los Filabres', 'palon', 26, (90, 92, 96))
    for i, t in enumerate(('Sendero de pequeño recorrido', 'Salida: Fuente de los Caños', 'Paso: Acueducto de Los Arcos', 'Marcas: blanca y amarilla', 'Lleve agua, gorra y buen calzado', 'Mejor época: otoño y primavera')):
        T(168, 158 + i * 19, t, 'palo', 17)
    parr = ['El camino sale de la Fuente de los Caños, cruza el', 'pueblo por sus calles en cuesta y pasa junto a la', 'iglesia antes de bajar a la Rambla del Pozo.', '',
            'Entre almendros y bancales de piedra seca se llega', 'al Acueducto de Los Arcos, que llevaba el agua a las', 'huertas. Desde allí la pista sube despacio, con la', 'sierra siempre a la vista.', '',
            'La vuelta sigue el cauce, a la sombra de los álamos.']
    for i, t in enumerate(parr):
        T(168, 292 + i * 21.5, t, 'palon', 19)
    for i, (tema, pie) in enumerate((('arcos', 'Los Arcos'), ('almendros', 'Almendros'), ('fuente', 'Fuente de los Caños'), ('pueblo', 'El pueblo'))):
        vineta(d, 28 * u, (160 + i * 128) * u, 116 * u, 88 * u, tema, az)
        T(30, 250 + i * 128, pie, 'palon', 14)
    # plano: curvas de nivel, rambla, carretera y recorrido
    x0, y0, x1, y1 = 602 * u, 158 * u, 972 * u, 520 * u
    pw, ph = int(x1 - x0), int(y1 - y0)
    n = ruido(ph, pw, 60 * u, 300 * u, s + 1)
    P = np.empty((ph, pw, 3), F)
    P[:] = np.array([214, 196, 160], F)
    P += (np.clip(n, -2, 2) * 10)[..., None]
    P -= (sum(linea0(n - 0.35 * k, 1.2) for k in range(-5, 6)) * 26)[..., None] * np.array([0.6, 0.9, 1.2], F)
    im.paste(Image.fromarray(np.clip(P, 0, 255).astype(np.uint8)), (int(x0), int(y0)))
    R = lambda L: [(x0 + a * pw, y0 + b * ph) for a, b in L]    # noqa: E731
    d.line(R([(0.95, 0.02), (0.72, 0.16), (0.60, 0.12), (0.44, 0.24), (0.30, 0.44), (0.22, 0.70), (0.05, 0.96)]), fill=(96, 136, 164), width=int(4 * u), joint='curve')
    d.line(R([(0.02, 0.20), (0.24, 0.16), (0.46, 0.14), (0.66, 0.24), (0.86, 0.22), (0.99, 0.30)]), fill=(120, 116, 110), width=int(5 * u), joint='curve')
    d.line(R([(0.46, 0.15), (0.40, 0.30), (0.52, 0.42), (0.70, 0.46), (0.84, 0.62), (0.80, 0.82), (0.62, 0.90), (0.46, 0.80), (0.34, 0.84), (0.26, 0.66), (0.33, 0.46), (0.38, 0.28), (0.46, 0.15)]),
           fill=(186, 52, 92), width=int(4 * u), joint='curve')
    for a, b, t in ((0.46, 0.15, 'Fuente de los Caños'), (0.36, 0.235, 'Albanchez'), (0.70, 0.46, 'Los Arcos'), (0.62, 0.90, 'Mirador'), (0.26, 0.66, 'Rambla del Pozo')):
        q = R([(a, b)])[0]
        d.ellipse([q[0] - 5 * u, q[1] - 5 * u, q[0] + 5 * u, q[1] + 5 * u], fill=(186, 52, 92))
        d.text((q[0] + 9 * u, q[1] - 9 * u), t, font=fuente('palo', 15 * u), fill=(46, 44, 40))
    d.rectangle([x0, y0, x1, y1], outline=(120, 110, 90), width=int(2 * u))
    # perfil
    X0, Y0, X1, Y1 = 168 * u, 548 * u, 560 * u, 662 * u
    d.rectangle([X0, Y0, X1, Y1], fill=(238, 232, 206), outline=(110, 104, 90), width=int(2 * u))
    al = [0.30, 0.42, 0.36, 0.34, 0.46, 0.56, 0.70, 0.86, 0.80, 0.92, 0.72, 0.60, 0.50, 0.40, 0.36, 0.30]
    d.polygon([(X0, Y1)] + [(X0 + (X1 - X0) * i / 15, Y1 - (Y1 - Y0) * 0.92 * v) for i, v in enumerate(al)] + [(X1, Y1)], fill=(126, 146, 170))
    T(172, 526, 'Perfil del recorrido', 'palo', 15)
    for i, t in enumerate(('En caso de emergencia: 112', 'Respete las plantas, los animales y los cultivos.', 'Lleve los perros atados.')):
        T(598, 540 + i * 24, t, 'palo' if i == 0 else 'palon', 18, (150, 40, 40) if i == 0 else (52, 58, 74))
    c.imagen(im)
    c.c += (np.array([0.80, 0.72, 0.46], F) - c.c) * F(0.09)    # la tinta se va
    c.r[:] = 0.22
    g = c.ruido(0.05, 0.5, s + 4, est=3, ang=math.pi / 2 - 0.15)                             # grietas de la lámina y bolsas de aire
    m = linea0(g, 1.0) * paso(-0.2, 0.9, c.ruido(0.1, 0.6, s + 5))
    c.pinta(m * 0.55, '#efe9d2', 0.5, sube=0.0002)
    b = paso(0.9, 1.05, c.ruido(0.04, 0.30, s + 6))
    c.pinta(b * 0.20, '#f3eedb')
    c.z += difumina(b, 3) * 0.0010 + c.ruido(0.05, 0.4, s + 7) * 0.0004
    c.polvo(s + 8, 0.8)


def totem(c):
    """Chapa del tótem de acero corten: mosaico gris arriba y abajo, y el nombre (010)."""
    s = 9400
    c.c[:] = lin('#dcd8cc')
    x, y = c.x / c.W, c.y / c.H
    az = np.random.default_rng(s)
    P = az.random((70, 2)) * [1, 1.875]
    q = np.stack([np.hypot(x - a, y * 1.875 - b) for a, b in P])
    o = np.sort(q, 0)
    mal = 1 - paso(0.008, 0.020, o[1] - o[0])
    tono = az.random(70).astype(F)[q.argmin(0)]
    ban = np.maximum(paso(0.215, 0.205, y), paso(0.80, 0.81, y))
    c.pinta(ban, '#5d6066')
    c.tine(ban, (0.75 + 0.6 * tono)[..., None])
    c.pinta(mal * ban, '#c9c5b9')
    c.pinta(mal * (1 - ban) * 0.35, '#c98f4a')
    for t, l, a, yy in (('Acueducto', 'palo', 0.024, 0.40), ('de Los Arcos', 'palo', 0.024, 0.475), ('Sendero de las Aguas', 'palon', 0.0125, 0.565), ('Albanchez', 'palon', 0.0125, 0.62)):
        c.pinta(c.letras(t, l, a, c.W / 2, yy * c.H, maximo=0.235), '#26282c')
    c.pinta(c.trazo(lambda g, k: flecha(g, k, [(0.10, 0.375), (0.14, 0.375), (0.185, 0.375)], 0.008, 0.020)), '#26282c')
    c.r[:] = 0.3
    c.polvo(s + 1, 0.9)


# ------------------------------------------------------------------------------------------------ papeles
def lienzo(c, fondo):
    im = Image.new('RGB', (c.w * 2, c.h * 2), fondo)
    return im, ImageDraw.Draw(im), c.w * 2 / 100.0             # medidas en centésimas del ancho


def centro(d, u, y, t, letra, alto, col, x=50, maximo=92):
    """Renglón centrado que se encoge hasta caber."""
    k = alto
    while fuente(letra, k * u).getlength(t) > maximo * u:
        k *= 0.96
    f = fuente(letra, k * u)
    d.text((x * u - f.getlength(t) / 2, y * u), t, font=f, fill=col)


def renglones(d, u, x0, x1, y, n, paso_, col, az, alto=0.9):
    """Texto menudo que no llega a leerse: palabras sueltas."""
    for i in range(n):
        x = x0
        fin = x1 if i < n - 1 else x0 + (x1 - x0) * az.uniform(0.3, 0.8)
        while x < fin:
            L = az.uniform(1.6, 6.5)
            d.rounded_rectangle([x * u, (y + i * paso_) * u, min(x + L, fin) * u, (y + i * paso_ + alto) * u], alto * u * 0.35, fill=col)
            x += L + 1.0


def cartel_fiestas(c):
    az = random.Random(9501)
    im, d, u = lienzo(c, (24, 62, 118))
    H = c.h * 2 / u
    for i in range(60):                                        # noche sobre el pueblo, con cohetes
        t = i / 60
        d.rectangle([0, H * t * u, 100 * u, H * (t + 0.02) * u], fill=tuple(int(a + (b - a) * t ** 1.4) for a, b in zip((20, 40, 92), (206, 96, 60))))
    for cx, cy, r, col in ((14, 74, 13, (250, 206, 92)), (84, 78, 14, (244, 120, 92)), (70, 70, 8, (240, 234, 214)), (30, 84, 7, (240, 234, 214))):
        for i in range(26):
            a = i * 2 * math.pi / 26
            for j in range(4, 11):
                q = r * j / 10
                e = 0.55 * j / 10
                X, Y = cx + q * math.cos(a), cy + q * math.sin(a) + 0.02 * q * q * 0.4
                d.ellipse([(X - e) * u, (Y - e) * u, (X + e) * u, (Y + e) * u], fill=col)
    M = [(0, H)]
    for i in range(23):
        M.append((i * 100 / 22, 92 + 5 * math.sin(i * 0.7) + az.uniform(-1.5, 1.5)))
    d.polygon([(x * u, y * u) for x, y in M + [(100, H)]], fill=(58, 40, 62))
    casas = sorted(((az.uniform(-4, 98), az.uniform(94, 118), az.uniform(7, 13), az.uniform(7, 11)) for _ in range(54)), key=lambda q: q[1])
    for x, y, w, h in casas:
        k = az.uniform(0.62, 1.0)
        d.rectangle([x * u, y * u, (x + w) * u, (y + h) * u], fill=tuple(int(v * k) for v in (250, 232, 214)))
        d.rectangle([(x - 0.4) * u, (y - 1.1) * u, (x + w + 0.4) * u, y * u], fill=(168, 88, 62))
        for q in range(2):
            d.rectangle([(x + w * (0.22 + 0.42 * q)) * u, (y + h * 0.3) * u, (x + w * (0.38 + 0.42 * q)) * u, (y + h * 0.62) * u], fill=az.choice([(60, 52, 60), (250, 206, 92)]))
    d.rectangle([44 * u, 72 * u, 54 * u, 101 * u], fill=(206, 152, 118))
    d.polygon([(42.5 * u, 72 * u), (49 * u, 66 * u), (55.5 * u, 72 * u)], fill=(150, 76, 54))
    d.rectangle([47.3 * u, 75 * u, 50.7 * u, 81 * u], fill=(52, 40, 50))
    d.ellipse([46.6 * u, 84 * u, 51.4 * u, 88.8 * u], fill=(240, 236, 226))
    for fila, y0 in ((0, 2.5), (1, 11.5)):                     # banderines
        for i in range(17):
            x = i * 6.1 + fila * 3 - 2
            y = y0 + 2.2 * math.sin((x + fila * 20) / 100 * math.pi)
            d.polygon([(x * u, y * u), ((x + 4.6) * u, (y + 0.3) * u), ((x + 2.3) * u, (y + 6) * u)], fill=[(214, 52, 48), (246, 200, 70), (240, 236, 224), (60, 140, 112)][(i + fila) % 4])
    centro(d, u, 17, 'Fiestas', 'cursiva', 30, (250, 238, 208), maximo=84)
    centro(d, u, 48, 'de agosto', 'cursiva', 19, (250, 206, 92), maximo=70)
    d.rectangle([0, 119 * u, 100 * u, H * u], fill=(150, 34, 40))
    centro(d, u, 119.5, 'DEL 14 AL 17', 'sans', 11.5, (250, 238, 208), maximo=86)
    centro(d, u, 132, 'Albanchez', 'cursiva', 7.5, (250, 206, 92))
    c.imagen(im)
    c.r[:] = 0.42
    c.papel(9502, 0.20)
    chinchetas(c, 9503)


def cartel_verbena(c):
    az = random.Random(9601)
    im, d, u = lienzo(c, (238, 190, 60))
    H = c.h * 2 / u
    for i in range(24):                                        # rayos
        a0, a1 = i * math.pi / 12, (i + 0.5) * math.pi / 12
        d.polygon([(50 * u, 66 * u), ((50 + 160 * math.cos(a0)) * u, (66 + 160 * math.sin(a0)) * u), ((50 + 160 * math.cos(a1)) * u, (66 + 160 * math.sin(a1)) * u)], fill=(232, 158, 44))
    d.ellipse([22 * u, 38 * u, 78 * u, 94 * u], fill=(174, 40, 44))
    for s_, x in ((1, 38), (-1, 62)):                          # pareja bailando, en silueta
        d.ellipse([(x - 3.4) * u, 46 * u, (x + 3.4) * u, 53.5 * u], fill=(34, 28, 40))
        d.polygon([((x - 4.5) * u, 54 * u), ((x + 4.5) * u, 54 * u), ((x + 3.5) * u, 68 * u), ((x - 3.5) * u, 68 * u)], fill=(34, 28, 40))
        d.line([((x + s_ * 3) * u, 56 * u), ((x + s_ * 9) * u, (62 if s_ > 0 else 60) * u), (50 * u, 57 * u)], fill=(34, 28, 40), width=int(2.4 * u), joint='curve')
        d.line([((x + 1.5) * u, 68 * u), ((x + 1.5 + s_ * 2) * u, 78 * u), ((x + 2 - s_) * u, 88 * u)], fill=(34, 28, 40), width=int(2.6 * u), joint='curve')
        d.line([((x - 1.5) * u, 68 * u), ((x - 2.5) * u, 78 * u), ((x - 4) * u, 87 * u)], fill=(34, 28, 40), width=int(2.6 * u), joint='curve')
    d.polygon([(58 * u, 66 * u), (66 * u, 66 * u), (74 * u, 84 * u), (52 * u, 84 * u)], fill=(244, 222, 180))
    centro(d, u, 3, 'GRAN VERBENA', 'sans', 15, (120, 24, 34), maximo=93)
    centro(d, u, 21, 'Plaza de España', 'cursiva', 11.5, (40, 32, 44), maximo=80)
    d.rectangle([0, 98 * u, 100 * u, 126 * u], fill=(34, 28, 40))
    centro(d, u, 99.5, 'SÁBADO · 22:30', 'sans', 10.5, (246, 214, 120), maximo=90)
    centro(d, u, 112, 'orquesta y baile', 'cursiva', 8.8, (244, 236, 214))
    centro(d, u, 128.5, 'Entrada libre · Chocolate con churros', 'palo', 6.2, (90, 24, 30))
    c.imagen(im)
    c.r[:] = 0.5
    c.papel(9602, 0.32, 1.2)
    chinchetas(c, 9603)


def chinchetas(c, s, cinta=True):
    """Cinta adhesiva amarillenta en las esquinas."""
    r = random.Random(s)
    for x, y, g in ((0.02, 0.02, 45), (c.W - 0.02, 0.02, -45), (0.02, c.H - 0.02, -45), (c.W - 0.02, c.H - 0.02, 45)):
        if r.random() < 0.2:
            continue
        a = math.radians(g + r.uniform(-14, 14))
        u, v = (c.x - x) * math.cos(a) + (c.y - y) * math.sin(a), -(c.x - x) * math.sin(a) + (c.y - y) * math.cos(a)
        m = paso(0.0095, 0.0090, np.abs(u)) * paso(0.032, 0.0315, np.abs(v))
        c.c += (np.array([0.62, 0.52, 0.32], F) - c.c) * (m * 0.38)[..., None]
        c.r += (0.25 - c.r) * m
        c.z += m * 0.00008


def bando(c):
    az = random.Random(9701)
    im, d, u = lienzo(c, (240, 236, 222))
    H = c.h * 2 / u
    d.rectangle([5 * u, 5 * u, 95 * u, (H - 5) * u], outline=(40, 40, 44), width=int(0.6 * u))
    d.rectangle([6.4 * u, 6.4 * u, 93.6 * u, (H - 6.4) * u], outline=(40, 40, 44), width=int(0.25 * u))
    centro(d, u, 8.5, 'AYUNTAMIENTO DE ALBANCHEZ', 'serif', 5.2, (30, 30, 34), maximo=80)
    centro(d, u, 17, 'BANDO', 'placa', 21, (24, 24, 28), maximo=70)
    y = 46
    for t in ('SE HACE SABER a los vecinos que el', 'próximo martes se cortará el agua en', 'las calles altas, de 9 a 13 horas, por', 'el arreglo de la tubería general.', '',
              'Se ruega guarden la necesaria para', 'la casa y no laven coches ni patios', 'mientras dure la obra.', '', 'La fuente seguirá con agua.'):
        d.text((11 * u, y * u), t, font=fuente('serifn', 4.55 * u), fill=(34, 34, 38))
        y += 6.3
    centro(d, u, 113, 'El Alcalde', 'serifn', 4.8, (34, 34, 38), x=68)
    P = [(56 + i * 1.35, 124 + 3.4 * math.sin(i * 1.9) * (1 - i / 24) - i * 0.1) for i in range(20)]
    d.line([(a * u, b * u) for a, b in P], fill=(40, 60, 140), width=int(0.55 * u), joint='curve')
    q = Image.new('L', im.size, 0)                             # tampón morado, ilegible
    e = ImageDraw.Draw(q)
    e.ellipse([16 * u, 110 * u, 40 * u, 134 * u], outline=200, width=int(0.8 * u))
    e.ellipse([20.5 * u, 114.5 * u, 35.5 * u, 129.5 * u], outline=170, width=int(0.4 * u))
    for i in range(22):
        a = i * 2 * math.pi / 22
        e.line([((28 + 8.6 * math.cos(a)) * u, (122 + 8.6 * math.sin(a)) * u), ((28 + 10.6 * math.cos(a)) * u, (122 + 10.6 * math.sin(a)) * u)], fill=170, width=int(0.8 * u))
    q = Image.fromarray((np.asarray(q, F) * paso(-0.8, 0.8, ruido(im.height, im.width, 4, 60, 9702)) * 0.7).astype(np.uint8))
    im.paste((98, 62, 132), (0, 0), q)
    c.imagen(im)
    c.r[:] = 0.85
    c.papel(9703, 0.16)
    chinchetas(c, 9704)


def se_vende(c):
    im, d, u = lienzo(c, (250, 106, 26))
    d.rectangle([3 * u, 3 * u, 97 * u, (c.h * 2 / u - 3) * u], outline=(20, 18, 16), width=int(1.1 * u))
    centro(d, u, 5, 'SE VENDE', 'sans', 21, (18, 16, 14), maximo=88)
    d.rectangle([8 * u, 32.5 * u, 92 * u, 60 * u], fill=(246, 236, 214))
    q = Celda(c.w * 2, c.h * 2, 1.0)                           # lo de dentro, a rotulador
    m = np.maximum(q.letras('RAZÓN AQUÍ,', 'palon', 0.078, 0.5, 0.405, gordo=0.045), q.letras('la puerta verde', 'palon', 0.066, 0.5, 0.520, gordo=0.045))
    im.paste((24, 28, 60), (0, 0), Image.fromarray((pulso(m, 2.6, 70, 9801) * 255).astype(np.uint8)))
    c.imagen(im)
    c.r[:] = 0.45
    c.c += (np.array([0.86, 0.33, 0.12], F) - c.c) * (0.45 * paso(0.25, 0.6, c.c[..., 0]) * (c.c[..., 2] < 0.3))[..., None]
    c.papel(9802, 0.06, 0.6)
    chinchetas(c, 9803)


def hoja(c, i):
    """Folios sueltos: avisos inventados, sin nombres ni teléfonos."""
    az = random.Random(9900 + i)
    im, d, u = lienzo(c, [(240, 239, 232), (246, 240, 170), (240, 239, 232), (206, 226, 240), (240, 239, 232)][i])
    tinta = (34, 34, 40)
    if i == 0:
        centro(d, u, 10, 'AVISO', 'sans', 15, tinta)
        y = 38
        for t in ('El camión de la basura', 'pasa a las once de la', 'noche. Rogamos no', 'bajar las bolsas antes', 'de esa hora.', '', 'Los muebles viejos,', 'el primer lunes de', 'cada mes.'):
            d.text((12 * u, y * u), t, font=fuente('serifn', 7.0 * u), fill=tinta)
            y += 9.4
        centro(d, u, 127, 'El Ayuntamiento', 'serifn', 5.6, tinta, x=64)
    elif i == 1:
        centro(d, u, 9, 'SE HA', 'sans', 15, (160, 26, 30))
        centro(d, u, 25, 'PERDIDO', 'sans', 15, (160, 26, 30))
        X, Y = 50, 72                                          # gato tumbado
        d.ellipse([(X - 26) * u, (Y - 9) * u, (X + 18) * u, (Y + 15) * u], fill=(70, 62, 56))
        d.ellipse([(X + 8) * u, (Y - 20) * u, (X + 30) * u, (Y + 1) * u], fill=(70, 62, 56))
        for s_ in (10, 22):
            d.polygon([((X + s_) * u, (Y - 14) * u), ((X + s_ + 3) * u, (Y - 27) * u), ((X + s_ + 7) * u, (Y - 16) * u)], fill=(70, 62, 56))
        for s_ in (15, 23):
            d.ellipse([(X + s_ - 1.6) * u, (Y - 12) * u, (X + s_ + 1.6) * u, (Y - 8.4) * u], fill=(214, 200, 60))
        d.arc([(X - 40) * u, (Y - 16) * u, (X - 14) * u, (Y + 14) * u], 60, 250, fill=(70, 62, 56), width=int(4 * u))
        for k, t in enumerate(('Gato gris, manso.', 'Atiende por Pimentón.', 'Se gratificará.')):
            centro(d, u, 97 + k * 11, t, 'serifn', 7.6, tinta)
    elif i == 2:
        centro(d, u, 9, 'LAVADERO', 'sans', 13, tinta)
        for k, (a, b) in enumerate((('Lunes a viernes', '8 a 20 h'), ('Sábados', '9 a 14 h'), ('Domingos', 'cerrado'))):
            d.text((10 * u, (34 + k * 13) * u), a, font=fuente('palon', 8 * u), fill=tinta)
            d.text((66 * u, (34 + k * 13) * u), b, font=fuente('palo', 8 * u), fill=tinta)
            d.line([(10 * u, (44.5 + k * 13) * u), (92 * u, (44.5 + k * 13) * u)], fill=(150, 150, 150), width=int(0.4 * u))
        renglones(d, u, 10, 90, 82, 6, 6.5, (110, 110, 114), az, 2.2)
    elif i == 3:
        centro(d, u, 8, 'CURSO DE', 'palo', 12, (24, 60, 120))
        centro(d, u, 20, 'ENCAJE', 'palo', 18, (24, 60, 120))
        for a in range(14):
            for r_ in (14, 20, 26):
                t = a * 2 * math.pi / 14
                d.ellipse([(50 + r_ * math.cos(t) - 3.4) * u, (72 + r_ * math.sin(t) - 3.4) * u, (50 + r_ * math.cos(t) + 3.4) * u, (72 + r_ * math.sin(t) + 3.4) * u], outline=(240, 240, 240), width=int(0.9 * u))
        centro(d, u, 108, 'Martes y jueves', 'palon', 9, (24, 60, 120))
        centro(d, u, 119, 'Casa de la Cultura', 'palon', 9, (24, 60, 120))
    else:
        centro(d, u, 9, 'AYUNTAMIENTO', 'serif', 7.5, tinta)
        d.line([(10 * u, 21 * u), (90 * u, 21 * u)], fill=tinta, width=int(0.5 * u))
        renglones(d, u, 10, 90, 27, 13, 6.4, (96, 96, 102), az, 2.0)
        renglones(d, u, 52, 88, 122, 1, 6, (96, 96, 102), az, 2.0)
    c.imagen(im)
    c.r[:] = 0.88
    c.papel(9910 + i * 7, 0.10 + 0.05 * i, 0.8)
    chinchetas(c, 9950 + i)


def tablon(c):
    """Tablón de anuncios del ayuntamiento: marco de aluminio, corcho y folios (046)."""
    s = 9990
    az = random.Random(s)
    c.c[:] = lin('#a77a48')
    n = c.ruido(0.003, 0.015, s, beta=0.3)
    c.tine(paso(0.3, 1.8, n), 0.55)
    c.pinta(paso(1.3, 2.0, -n) * 0.6, '#c79a62')
    c.r[:] = 0.95
    c.z += n * 0.00012
    x, fila = 0.06, 0
    y = 0.07
    while y < c.H - 0.2:                                      # folios en dos filas, torcidos y pisándose
        while x < c.W - 0.16:
            an, al = az.choice([(0.21, 0.297), (0.21, 0.297), (0.297, 0.21), (0.148, 0.21)])
            g = az.uniform(-0.045, 0.045)
            cx, cy = x + an / 2, y + al / 2 + az.uniform(-0.02, 0.02)
            u, v = (c.x - cx) * math.cos(g) + (c.y - cy) * math.sin(g), -(c.x - cx) * math.sin(g) + (c.y - cy) * math.cos(g)
            m = paso(0.5, -0.5, (np.maximum(np.abs(u) - an / 2, np.abs(v) - al / 2)) * c.ppm)
            if cx + an / 2 < c.W - 0.045 and cy + al / 2 < c.H - 0.045 and az.random() < 0.88:
                c.tine(mueve(difumina(m, 4), -3, -5) * (1 - m) * 0.55, 0.45)
                c.pinta(m, az.choice(['#e6e4dc', '#e4e2da', '#dedcd2', '#e6e4dc', '#e2dfd2', '#e8dfae', '#cfdbe2']), 0.86, sube=0.0006)
                t = np.zeros_like(m)
                yy = -al / 2 + 0.026
                b = paso(0.6, -0.6, np.maximum(np.abs(v - yy) - 0.0048, np.abs(u) - an * az.uniform(0.18, 0.36)) * c.ppm)
                t = np.maximum(t, b)
                yy += 0.022
                r1 = c.ruido(0.004, 0.02, s + int(cx * 999), beta=0.2, est=3) > -0.35
                while yy < al / 2 - 0.04:
                    fin = an / 2 - 0.02 if az.random() < 0.8 else az.uniform(-0.02, an / 2 - 0.03)
                    t = np.maximum(t, paso(0.6, -0.6, np.maximum(np.abs(v - yy) - 0.0014, np.maximum(-an / 2 + 0.02 - u, u - fin)) * c.ppm) * r1)
                    yy += 0.0085
                c.pinta(t * m * 0.72, '#3a3a40')
                for q in (-1, 1):
                    c.pinta(c.redondo(cx + q * (an / 2 - 0.012), cy - al / 2 + 0.012, 0.0045), az.choice(['#b3231f', '#1f4f9a', '#d9a51b', '#2b2b2b']), 0.3, sube=0.004)
            x += an + az.uniform(0.005, 0.05)
        x = 0.05 + az.uniform(0, 0.05)
        y += 0.315
        fila += 1
        if fila > 2:
            break
    e = c.canto()
    c.tine(np.exp(-np.clip(e - 0.030, 0, 1) / 0.012), 0.55)
    m = paso(0.5, -0.5, (e - 0.030) * c.ppm)
    c.pinta(m, '#a9abab', 0.38, 0.85)
    c.z += m * (0.012 - 0.004 * np.abs(e / 0.030 - 0.5))
    esq = np.abs(np.minimum(c.x, c.W - c.x) - np.minimum(c.y, c.H - c.y)) * m
    c.tine((esq < 0.0012) * m, 0.4)
    c.polvo(s + 3, 0.4)


# ------------------------------------------------------------------------------------------------ atlas
def dibuja(nombre):
    x0, y0, x1, y1 = SA.RECTS[nombre]
    c = Celda((x1 - x0) * K, (y1 - y0) * K, SA.TAM[nombre][0])
    t, _, q = nombre.partition('_')
    random.seed(nombre)
    if t in ('num', 'chapa'):
        q = baraja(int(q))
    if t == 'num':
        azulejo(c, int(q))
    elif t == 'chapa':
        chapa(c, int(q))
    elif t == 'calle':
        placa_calle(c, q)
    elif t == 'senal':
        senal(c, q)
    elif t == 'hoja':
        hoja(c, int(q))
    elif nombre in ('dorso', 'pletina'):
        dorso(c, nombre == 'pletina')
    elif t == 'buzon' and q != 'amarillo':
        buzon(c, q)
    elif t == 'placa' and q != 'ayuntamiento':
        placa_grande(c, q)
    else:
        globals()[nombre](c)
    return c


def rotulos(ver=None):
    N = SA.ATLAS * K
    dif = np.full((N, N, 3), 110, np.uint8)
    nor = np.full((N, N, 3), (128, 128, 255), np.uint8)
    arm = np.full((N, N, 3), (255, 150, 0), np.uint8)
    for nombre, (x0, y0, x1, y1) in SA.RECTS.items():
        c = dibuja(nombre)
        n, ao = c.relieve()
        z = np.s_[y0 * K:y1 * K, x0 * K:x1 * K]
        dif[z] = srgb8(np.minimum(c.c, 0.80))
        nor[z] = (n * 255 + 0.5).astype(np.uint8)
        arm[z] = (np.clip(np.stack([ao, np.clip(c.r, 0.08, 1), c.t], -1), 0, 1) * 255 + 0.5).astype(np.uint8)
    os.makedirs(SALIDA, exist_ok=True)
    for k, a in (('diff', dif), ('nor_gl', nor), ('arm', arm)):
        Image.fromarray(a).save(os.path.join(SALIDA, f'alb_src_rotulos_{k}_4k.jpg'), quality=95, subsampling=0)
    if ver:
        Image.fromarray(dif).resize((2048, 2048), Image.LANCZOS).save(os.path.join(ver, 'rotulos.jpg'), quality=92)
        Image.fromarray(nor).resize((2048, 2048), Image.LANCZOS).save(os.path.join(ver, 'rotulos_nor.jpg'), quality=92)
    print('rótulos →', SALIDA)


if __name__ == '__main__':
    a = sys.argv[1:]
    v = a[a.index('--ver') + 1] if '--ver' in a else None
    if v:
        os.makedirs(v, exist_ok=True)
    que = [k for k in a if k in ('rotulos', 'calcas')] or ['rotulos', 'calcas']
    if 'rotulos' in que:
        rotulos(v)
    if 'calcas' in que:
        import calcas
        calcas.construye(v)
