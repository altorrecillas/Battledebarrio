#!/usr/bin/env python3
"""Dibuja los atlas de tools/world/signs_mp.py (mp_rotulos, mp_calcas y mp_bazar) y los deja en el borrador del corte.

    nice -n 10 python3 -P tools/world/signs_mp_dibujo.py                       los tres
    nice -n 10 python3 -P tools/world/signs_mp_dibujo.py mp_rotulos [celda…]   solo ese atlas (con celdas: solo se redibujan esas, sobre lo guardado)
      --ver carpeta    además, el atlas en pequeño sobre gris para echarle un vistazo

Todo sale de este programa (numpy y Pillow) y de letras libres que ya están en el sistema: ni fotos, ni marcas, ni comercios, ni teléfonos.
Las herramientas de dibujo (Celda, ruido, papel…) son las de Albanchez. Cada celda lleva el relieve en metros y de ahí sale la normal.
Las calcas están en signs_mp_calcas.py y el género del bazar en signs_mp_bazar.py.
"""
import importlib
import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(AQUI, 'albanchez', 'texturas')]
import signs_mp as S  # noqa: E402
from rotulos import LETRA, Celda, F, difumina, fuente, lin, mueve, paso, pulso, ruido, srgb8  # noqa: E402,F401

SALIDA = os.environ.get('MP_BORRADOR', os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte/borrador'))
K = 2                                                      # se dibuja al doble y se reduce
_U, _X = '/usr/share/fonts/opentype/urw-base35/', '/usr/share/fonts/extra/'
LETRA.update({
    'gotica': _U + 'URWGothic-Demi.otf', 'goticaf': _U + 'URWGothic-Book.otf', 'mano': _U + 'Z003-MediumItalic.otf', 'libro': _U + 'URWBookman-DemiItalic.otf',
    'siglo': _U + 'C059-BdIta.otf', 'estrecha': _U + 'NimbusSansNarrow-Bold.otf', 'redonda': _X + 'Quicksand_Bold.otf', 'tecnica': _X + 'Dinreg_Regular.ttf',
    'hilo': _X + 'Existence-Light.otf',
})


# ------------------------------------------------------------------------------------------------ herramientas propias
class Pieza(Celda):
    """Celda con luz propia (e: 0-1, va al alfa en mp_rotulos) y dibujo con Pillow en metros."""

    def __init__(self, atlas, nombre, base='#ffffff', rug=0.6, metal=0.0, a=1.0):
        w, h, m = atlas.celdas[nombre]
        super().__init__(w * K, h * K, m, base, rug, metal, a)
        self.n, self.e = nombre, np.zeros((self.h, self.w), F)
        self.s = 1000 + sum(ord(ch) * (i + 3) for i, ch in enumerate(nombre)) * 13
        self.az = random.Random(self.s)

    def echa(self, m, color, rug=0.9, metal=0.0, sube=0.0):
        """Capa con cobertura propia, para las calcas (la celda empieza vacía)."""
        m = np.clip(m, 0, 1).astype(F)
        c = lin(color) if isinstance(color, (str, tuple)) else np.asarray(color, F)
        na = m + self.a * (1 - m)
        k = np.where(na > 1e-5, m / np.maximum(na, 1e-5), 0)
        self.c += (c - self.c) * k[..., None]
        self.r += (rug - self.r) * k
        self.t += (metal - self.t) * k
        self.a = na
        if sube:
            self.z += m * sube
        return self

    def luz(self, m, k=1.0):
        self.e += (k - self.e) * np.clip(m, 0, 1)
        return self

    def estampa(self, fn, m=None, ss=2, fondo=None):
        """Ilustración: fn(D) dibuja en metros con un Lapiz sobre lo que ya hay (o sobre `fondo`)."""
        if fondo is None:
            im = Image.fromarray(srgb8(self.c)).resize((self.w * ss, self.h * ss), Image.BILINEAR)
        else:
            im = Image.new('RGB', (self.w * ss, self.h * ss), fondo)
        fn(Lapiz(im, self.ppm * ss, self.s))
        n = lin(np.asarray(im.resize((self.w, self.h), Image.LANCZOS), F))
        self.c = n if m is None else self.c + (n - self.c) * np.clip(m, 0, 1)[..., None]
        return self

    def letras(self, txt, letra, *a, **k):
        if letra == 'redonda' and '€' in txt:              # a Quicksand le faltan el euro y el punto volado
            letra = 'gotica'
        return super().letras(txt.replace('·', '•') if letra == 'redonda' else txt, letra, *a, **k)

    def texto(self, txt, letra, alto, cx, cy, color, **k):
        rug, luz, sube = k.pop('rug', None), k.pop('luz', None), k.pop('sube', 0.0)
        m = self.letras(txt, letra, alto, cx, cy, **k)
        self.pinta(m, color, rug, sube=sube)
        if luz is not None:
            self.luz(m, luz)
        return m


class Lapiz:
    """ImageDraw en metros, con color sRGB."""

    def __init__(self, im, k, s=0):
        self.im, self.d, self.k, self.az = im, ImageDraw.Draw(im), k, random.Random(s)
        self.W, self.H = im.width / k, im.height / k

    def _p(self, P):
        return [(x * self.k, y * self.k) for x, y in P]

    def poli(self, P, color):
        self.d.polygon(self._p(P), fill=color)

    def linea(self, P, color, an):
        self.d.line(self._p(P), fill=color, width=max(1, int(round(an * self.k))), joint='curve')
        r = an / 2
        if an * self.k > 3:
            for x, y in (P[0], P[-1]):
                self.elipse(x, y, r, r, color)

    def caja(self, x0, y0, x1, y1, color, r=0.0):
        self.d.rounded_rectangle([x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k], r * self.k, fill=color)

    def elipse(self, x, y, a, b=None, color='#000', giro=0.0):
        b = a if b is None else b
        self.poli([(x + a * math.cos(t) * math.cos(giro) - b * math.sin(t) * math.sin(giro), y + a * math.cos(t) * math.sin(giro) + b * math.sin(t) * math.cos(giro))
                   for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)], color)

    def onda(self, x0, x1, y, amp, lam, color, an, fase=0.0):
        n = max(8, int((x1 - x0) / lam * 16))
        self.linea([(x0 + (x1 - x0) * i / n, y + amp * math.sin(fase + 2 * math.pi * (x1 - x0) * i / n / lam)) for i in range(n + 1)], color, an)

    def degradado(self, x0, y0, x1, y1, a, b):
        ca, cb = (np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float) for c in (a, b))
        i0, i1 = int(y0 * self.k), int(math.ceil(y1 * self.k))
        for i in range(i0, i1):
            t = (i - i0) / max(1, i1 - i0 - 1)
            self.d.line([(x0 * self.k, i), (x1 * self.k, i)], fill=tuple(int(v) for v in ca + (cb - ca) * t))

    def texto(self, t, letra, alto, x, y, color, ancla='m', maximo=None, giro=0.0):
        """alto = altura de las mayúsculas; (x, y): centro (m), izquierda (i) o derecha (d) del renglón, a media altura."""
        f = fuente(letra, 200)
        b = f.getbbox('H')
        cap, L = b[3] - b[1], max(1.0, f.getlength(t))
        k = alto * self.k / cap
        kx = min(k, maximo * self.k / L) if maximo else k
        m = Image.new('L', (int(L) + 80, 440), 0)
        ImageDraw.Draw(m).text((40, 90), t, font=f, fill=255)
        m = m.resize((max(1, round(m.width * kx)), max(1, round(m.height * k))), Image.LANCZOS)
        ox, oy = (40 + {'m': L / 2, 'i': 0, 'd': L}[ancla]) * kx, (90 + b[1] + cap / 2) * k
        if giro:
            g = int(math.hypot(m.width, m.height)) + 4
            q = Image.new('L', (2 * g, 2 * g), 0)
            q.paste(m, (int(g - ox), int(g - oy)))
            m, ox, oy = q.rotate(giro, Image.BICUBIC), g, g
        self.im.paste(color, (int(round(x * self.k - ox)), int(round(y * self.k - oy))), m)
        return L * kx / self.k


def bezier(P, n=24):
    """Curva suave que pasa por los puntos (Catmull-Rom)."""
    Q = [P[0], *P, P[-1]]
    R = []
    for i in range(1, len(Q) - 2):
        a, b, c, d = (np.array(q, float) for q in Q[i - 1:i + 3])
        for t in np.linspace(0, 1, n, endpoint=False):
            R.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return R + [tuple(P[-1])]


def medusa(D, x, y, r, campana='#e9486a', claro='#ffd0d6', luces='#ffffff', pelo=None):
    """La medusa del bazar: campana con gajos y tentáculos ondulados."""
    pelo = pelo or campana
    for i, u in enumerate(np.linspace(-0.72, 0.72, 6)):
        largo = r * (1.35 if i % 2 else 1.75)
        D.linea([(x + u * r + 0.13 * r * math.sin(t * 7 + i * 1.3) * (0.4 + t), y + 0.10 * r + largo * t) for t in np.linspace(0, 1, 26)], pelo, r * 0.085)
    P = [(x + r * math.cos(t), y - r * 0.92 * math.sin(t)) for t in np.linspace(0, math.pi, 40)]
    for i in range(5):                                      # faldón a ondas
        x1 = x - r + 2 * r * i / 5
        P += [(x1 + 0.4 * r * u, y + 0.17 * r * math.sin(u * math.pi)) for u in np.linspace(0, 1, 8)]
    D.poli(P, campana)
    for u in (-0.55, 0.0, 0.55):
        D.elipse(x + u * r, y - r * (0.42 if u else 0.52), r * 0.13, r * (0.24 if u else 0.29), claro, giro=u * 0.7)
    D.elipse(x - 0.30 * r, y - 0.05 * r, r * 0.07, r * 0.09, '#2a2230')
    D.elipse(x + 0.30 * r, y - 0.05 * r, r * 0.07, r * 0.09, '#2a2230')
    D.linea([(x + 0.13 * r * math.cos(t), y + 0.02 * r + 0.07 * r * math.sin(t)) for t in np.linspace(0.2, math.pi - 0.2, 10)], '#2a2230', r * 0.035)
    D.elipse(x - 0.55 * r, y - 0.60 * r, r * 0.09, r * 0.05, luces, giro=-0.8)


def pelota(D, x, y, r, colores=('#e33b33', '#ffffff', '#2a78c8', '#ffffff', '#f5b81f', '#ffffff'), giro=0.5):
    """Pelota de playa: gajos que nacen de un polo algo girado."""
    n = len(colores)
    px, py = x - 0.35 * r, y - 0.40 * r
    D.elipse(x, y, r, r, colores[0])
    for i in range(n):
        a0, a1 = giro + 2 * math.pi * i / n, giro + 2 * math.pi * (i + 1) / n
        P = [(px, py)]
        for t in np.linspace(a0, a1, 12):
            P.append((x + r * math.cos(t), y + r * math.sin(t)))
        D.poli(P, colores[i])
    D.elipse(px, py, r * 0.16, r * 0.14, '#ffffff')


def cucurucho(D, x, y, h, bolas=('#f7a6b8', '#fff3d6'), capa=None):
    """Helado de cucurucho; (x, y) es la punta de abajo."""
    w = h * 0.22
    D.poli([(x, y), (x - w, y - h * 0.55), (x + w, y - h * 0.55)], '#d99a4e')
    for i in range(-3, 4):
        for s in (-1, 1):
            a, b = (x + i * w * 0.33, y - h * 0.55), (x + i * w * 0.33 + s * w * 0.9, y - h * 0.05)
            t = min(1.0, 0.98 * (1 - abs(i) / 4.0))
            D.linea([a, (a[0] + (b[0] - a[0]) * t * 0.55, a[1] + (b[1] - a[1]) * t)], '#b97a34', h * 0.006)
    for i, col in enumerate(bolas):
        yy = y - h * (0.60 + 0.20 * i)
        D.elipse(x, yy, w * (1.12 - 0.14 * i), h * 0.155, col)
        D.elipse(x - w * 0.35, yy - h * 0.05, w * 0.22, h * 0.03, '#ffffff', giro=-0.5)
    if capa:
        yy = y - h * (0.60 + 0.20 * (len(bolas) - 1))
        D.poli([(x - w * 0.95, yy)] + [(x + w * 0.95 * u, yy - h * 0.15 * math.sqrt(max(0, 1 - u * u)) - 0.004 * h) for u in np.linspace(-1, 1, 20)]
               + [(x + w * 0.95 - w * 1.9 * i / 6, yy + h * (0.035 if i % 2 else -0.02)) for i in range(7)], capa)


def polo(D, x, y, h, cuerpo='#e0453b', punta=None, mordido=True, giro=0.0):
    """Polo de palo; (x, y) es el centro del cuerpo."""
    w = h * 0.19
    g = lambda P: [(x + a * math.cos(giro) - b * math.sin(giro), y + a * math.sin(giro) + b * math.cos(giro)) for a, b in P]  # noqa: E731
    D.poli(g([(-w * 0.28, h * 0.2), (w * 0.28, h * 0.2), (w * 0.28, h * 0.52), (-w * 0.28, h * 0.52)]), '#e3c08a')
    arco = [(w * math.cos(t), -h * 0.24 - w * math.sin(t)) for t in np.linspace(0, math.pi, 20)]
    D.poli(g([(w, h * 0.30), *arco, (-w, h * 0.30)]), cuerpo)
    if punta:
        D.poli(g([(w, -h * 0.10), *arco, (-w, -h * 0.10)]), punta)
    for u in (-0.42, 0.42):
        D.poli(g([(w * (u - 0.09), -h * 0.24), (w * (u + 0.09), -h * 0.24), (w * (u + 0.09), h * 0.22), (w * (u - 0.09), h * 0.22)]), '#ffffff' if not punta else '#fbe9d0')
    if mordido:
        for a, b in ((0.95, -0.50), (0.55, -0.56), (1.15, -0.36)):
            D.elipse(*g([(w * a, h * (b + 0.10))])[0], w * 0.36, w * 0.36, D.fondo if hasattr(D, 'fondo') else '#ffffff')


def linea_tejido(c, p):
    """Punto o tela llana: trama de p metros, 0-1 (los huecos valen 1), con su relieve."""
    a, b = np.sin(c.x / p * 2 * math.pi), np.sin(c.y / p * 2 * math.pi)
    h = np.where((np.floor(c.x / p) + np.floor(c.y / p)) % 2 == 0, np.abs(a), np.abs(b)).astype(F)
    c.z += h * p * 0.08
    return paso(0.5, 0.0, h)


def cajon_luz(c, tubos=2, paneles=3, muerto=None, marco='#b9bcc0', grueso=0.016, k=0.85):
    """Cajón luminoso: cerco de aluminio, juntas del metacrilato, los tubos marcados por detrás y la mugre posada abajo."""
    u = np.zeros_like(c.x)
    for i in range(tubos):
        y0 = c.H * (i + 0.5) / tubos
        u += np.exp(-((c.y - y0) / (c.H / tubos * 0.36)) ** 2)
    largo = c.W / paneles
    x = (c.x / largo) % 1
    lum = (0.62 + 0.38 * np.clip(u, 0, 1.2)) * (0.80 + 0.20 * paso(0.0, 0.10, np.minimum(x, 1 - x))) * (1 + 0.05 * c.ruido(0.2, 1.5, c.s + 50))
    if muerto is not None:                                  # un tubo fundido
        lum *= 1 - 0.55 * paso(0.9, 0.25, np.abs(c.x - muerto) / (largo * 0.55))
    bich = np.zeros_like(c.x)                               # polvo y bichos en el fondo del cajón
    for _ in range(int(70 * c.W)):
        x0, r = c.az.uniform(0, c.W), c.az.uniform(0.0015, 0.0045)
        y0 = c.H - grueso - abs(c.az.gauss(0, 0.018))
        bich = np.maximum(bich, c.redondo(x0, y0, r))
    suc = np.exp(-(c.H - grueso - c.y) / 0.022) * paso(-1.0, 1.6, c.ruido(0.03, 0.5, c.s + 51))
    lum *= (1 - 0.55 * np.clip(suc, 0, 1)) * (1 - 0.7 * bich)
    c.tine(bich * 0.8, 0.3)
    c.tine(suc * 0.55, (0.55, 0.47, 0.36))
    for i in range(1, paneles):
        j = paso(0.0022, 0.0008, np.abs(c.x - largo * i))
        c.pinta(j, '#2a2622', 0.8, sube=-0.001)
        lum *= 1 - 0.8 * j
    b = paso(grueso, grueso - 0.0012, c.canto())
    c.e = np.maximum(c.e, 0) * np.clip(lum, 0, 1.15) * k * (1 - b)
    c.pinta(b, marco, 0.42, 0.7, 0.004)
    c.tine(paso(grueso + 0.006, grueso, c.canto()) * (1 - b) * 0.6, 0.55)
    c.polvo(c.s + 60, 0.55)


# ------------------------------------------------------------------------------------------------ letreros
def llum_groga(c):
    """Trozo liso del cajón amarillo: para alargar el del bazar lo que haga falta (se repite a lo ancho)."""
    c.c[:] = lin('#f5c417')
    c.e[:] = 1
    c.az = random.Random(5)
    g = 0.016
    yy = np.minimum(c.y, c.H - c.y)
    u = sum(np.exp(-((c.y - c.H * (i + 0.5) / 2) / (c.H / 2 * 0.36)) ** 2) for i in range(2))
    suc = np.exp(-(c.H - g - c.y) / 0.022) * 0.4
    b = paso(g, g - 0.0012, yy)
    c.e[:] = (0.62 + 0.38 * np.clip(u, 0, 1.2)) * 0.85 * (1 - 0.5 * suc) * (1 - b)
    c.tine(suc * 0.55, (0.55, 0.47, 0.36))
    c.pinta(b, '#b9bcc0', 0.42, 0.7, 0.004)
    c.r[:] = np.where(b > 0.5, 0.42, 0.30)


def _medusa_fondo(c):
    c.c[:] = lin('#f5c417')
    c.r[:] = 0.30
    c.e[:] = 1
    c.estampa(lambda D: [D.onda(-0.1, D.W + 0.1, D.H - 0.075 + 0.030 * i, 0.011, 0.36, col, 0.034, i * 1.4) for i, col in enumerate(('#2f9fd6', '#1c6fb4', '#164f92'))])


def _medusa_letrero(c):
    _medusa_fondo(c)
    c.estampa(lambda D: (medusa(D, 0.36, 0.245, 0.155), pelota(D, D.W - 0.34, 0.30, 0.175)))
    m = c.letras('BASAR LA MEDUSA', 'redonda', 0.225, c.W / 2 + 0.02, 0.235, gordo=0.045, maximo=3.75, sep=0.02)
    b = np.clip(difumina(m, 0.016 * c.ppm) * 3.2, 0, 1)
    c.pinta(paso(0.3, 0.7, b), '#ffffff')
    c.pinta(m, '#d8232a')
    c.luz(m, 0.80)
    m = c.letras('TOT PER A LA PLATJA  ·  TODO PARA LA PLAYA', 'redonda', 0.058, c.W / 2, 0.462, gordo=0.02, maximo=3.6, sep=0.05)
    c.pinta(m, '#17468c')
    c.luz(m, 0.55)
    cajon_luz(c, 2, 3, muerto=4.35)


def _medusa_b_letrero(c):
    _medusa_fondo(c)
    def dib(D):
        for x, col in ((0.36, '#e33b33'), (0.92, '#2a78c8')):       # aro salvavidas y flotador
            D.elipse(x, 0.27, 0.165, 0.165, '#ffffff')
            for i in range(4):
                a = 0.4 + i * math.pi / 2
                D.poli([(x + 0.165 * math.cos(t), 0.27 + 0.165 * math.sin(t)) for t in np.linspace(a, a + 0.75, 10)] + [(x, 0.27)], col)
            D.elipse(x, 0.27, 0.085, 0.085, '#f5c417')
        x = D.W - 0.62                                             # sombrilla y cubo
        for i in range(6):
            a0, a1 = math.pi + i * math.pi / 6, math.pi + (i + 1) * math.pi / 6
            D.poli([(x, 0.31)] + [(x + 0.24 * math.cos(t), 0.31 + 0.24 * math.sin(t)) for t in np.linspace(a0, a1, 8)], ('#e33b33', '#ffffff')[i % 2])
        D.linea([(x, 0.10), (x + 0.02, 0.52)], '#6a5038', 0.016)
        D.poli([(x + 0.30, 0.34), (x + 0.47, 0.34), (x + 0.445, 0.52), (x + 0.325, 0.52)], '#2a78c8')
        D.linea([(x + 0.30 + 0.085 + 0.085 * math.cos(t), 0.34 - 0.10 * math.sin(t)) for t in np.linspace(0, math.pi, 16)], '#ffffff', 0.012)
    c.estampa(dib)
    for t, al, y, col, an in (('FLOTADORS · TOVALLOLES · BARRETS', 0.128, 0.165, '#d8232a', 2.75), ('CUBOS · SOMBRILLAS · RECUERDOS', 0.105, 0.36, '#17468c', 2.45)):
        m = c.letras(t, 'redonda', al, c.W / 2 + 0.02, y, gordo=0.035, maximo=an)
        c.pinta(paso(0.3, 0.7, np.clip(difumina(m, 0.010 * c.ppm) * 3, 0, 1)), '#fff6d8')
        c.pinta(m, col)
        c.luz(m, 0.75)
    cajon_luz(c, 2, 3)


def _medusa_canto(c):
    """Banderola de dos caras."""
    c.c[:] = lin('#f7f4ea')
    c.r[:] = 0.3
    c.e[:] = 1
    def dib(D):
        D.elipse(D.W / 2, D.H / 2, 0.375, 0.375, '#2f9fd6')
        D.elipse(D.W / 2, D.H / 2, 0.345, 0.345, '#bfe6f2')
        medusa(D, D.W / 2, 0.36, 0.165)
    c.estampa(dib)
    m = c.letras('BASAR', 'redonda', 0.085, c.W / 2, 0.715, gordo=0.05)
    c.pinta(paso(0.3, 0.7, np.clip(difumina(m, 0.012 * c.ppm) * 3, 0, 1)), '#ffffff')
    c.pinta(m, '#d8232a')
    cajon_luz(c, 2, 1, grueso=0.020)


def _gavina(c):
    """Tablero de madera pintada: se alumbra desde fuera, no luce."""
    c.c[:] = lin('#1d4a45')
    c.r[:] = 0.55
    v = c.ruido(0.006, 0.05, c.s, est=22, beta=0.5)
    c.tine(paso(-0.5, 2.0, v) * 0.35, 0.80)
    c.z += v * 0.00012
    for i in (1, 2):
        j = paso(0.0025, 0.0008, np.abs(c.y - c.H * i / 3))
        c.tine(j * 0.8, 0.35)
        c.z -= j * 0.0018
    def ave(D):
        for x, s in ((0.42, 1), (D.W - 0.42, -1)):                 # gaviota sobre una pata: la coja
            P = lambda q: [(x + s * a * 0.40, 0.27 + b * 0.40) for a, b in q]  # noqa: E731
            D.poli(P(bezier([(-.52, .02), (-.30, -.10), (-.02, -.20), (.16, -.34), (.27, -.44), (.38, -.42), (.42, -.33), (.36, -.24), (.33, -.10), (.22, .10), (.02, .20), (-.22, .14), (-.52, .02)], 8)), '#f1ead8')
            D.poli(P(bezier([(-.62, .06), (-.30, -.08), (.02, -.12), (.16, .02), (-.04, .10), (-.34, .10), (-.62, .06)], 8)), '#8fa3a4')
            D.poli(P([(.40, -.37), (.56, -.33), (.40, -.30)]), '#eaa52c')
            D.elipse(*P([(.335, -.355)])[0], 0.009, 0.009, '#1a1a1a')
            D.linea(P([(.04, .18), (.05, .46)]), '#eaa52c', 0.012)
            D.linea(P([(-.05, .46), (.17, .46)]), '#eaa52c', 0.012)
            D.linea(P([(.12, .14), (.20, .27)]), '#eaa52c', 0.012)
            D.linea(P([(.13, .25), (.24, .22)]), '#f1ead8', 0.020)       # el vendaje
    c.estampa(ave)
    m = c.letras('La Gavina Coixa', 'siglo', 0.215, c.W / 2, 0.235, maximo=2.95)
    c.pinta(np.clip(mueve(m, -0.006 * c.ppm, -0.006 * c.ppm), 0, 1), '#0d2422')
    c.pinta(m, '#f3e3bb', 0.5, sube=0.0004)
    m = c.letras('ARROSSOS  ·  PEIX DE LLOTJA  ·  TAPES', 'romana', 0.048, c.W / 2, 0.468, sep=0.16, maximo=2.7)
    c.pinta(m, '#d9b765', 0.5)
    q = c.canto()
    c.pinta(paso(0.0022, 0.0010, np.abs(q - 0.030)), '#d9b765', 0.5)
    c.pinta(paso(0.012, 0.010, q), '#143632', 0.5, sube=0.004)
    f = paso(2.2, 2.5, c.ruido(0.004, 0.14, c.s + 9, beta=1.3) + 1.1 * np.exp(-q / 0.014))         # pintura saltada
    c.pinta(f, '#8b7a63', 0.9, sube=-0.0003)
    c.polvo(c.s + 20, 0.8)


def _logo_garbi(c, x, y, r, color, luz=1.0):
    """Tres rachas de viento que se enroscan."""
    def f(d, k):
        for i, (dy, L, g) in enumerate(((-0.52, 1.35, 0.30), (0.0, 1.75, 0.38), (0.50, 1.15, 0.26))):
            x0, x1, y0 = x - r, x - r + L * r, y + dy * r
            P = [(x0, y0), (x1, y0)] + [(x1 + g * r * math.sin(t) * (1 - t / 9), y0 - g * r * (1 - math.cos(t)) * (1 - t / 12)) for t in np.linspace(0, 4.4, 26)]
            d.line([(a * k, b * k) for a, b in P], fill=255, width=int(r * 0.23 * k), joint='curve')
            for a, b in (P[0], P[-1]):
                q = r * 0.115
                d.ellipse([(a - q) * k, (b - q) * k, (a + q) * k, (b + q) * k], fill=255)
    m = c.trazo(f, 2)
    c.pinta(m, color)
    c.luz(m, luz)


def _banc(c):
    c.c[:] = lin('#17427f')
    c.r[:] = 0.32
    c.e[:] = 0.16
    x = (c.x / c.W - 0.5) * 2
    c.tine(np.clip(1 - np.abs(x), 0, 1) * 0.35, 1.25)
    _logo_garbi(c, 0.62, 0.285, 0.155, '#ffffff')
    c.texto('banc garbí', 'gotica', 0.205, 1.95, 0.278, '#ffffff', luz=1.0, maximo=1.75)
    c.texto('oficina 24 h', 'goticaf', 0.075, c.W - 0.62, 0.285, '#bcd4f2', luz=0.8)
    c.pinta(paso(0.0035, 0.0015, np.abs(c.x - (c.W - 1.05))) * (np.abs(c.y - c.H / 2) < 0.12), '#7fa3d2')
    cajon_luz(c, 2, 2, grueso=0.014, k=0.95)


def banc_liso(c):
    c.c[:] = lin('#17427f')
    g = 0.014
    b = paso(g, g - 0.0012, np.minimum(c.y, c.H - c.y))
    c.e[:] = 0.14 * (1 - b)
    c.pinta(b, '#b9bcc0', 0.42, 0.7, 0.004)
    c.r[:] = np.where(b > 0.5, 0.42, 0.32)


def hora_sub(c):
    c.c[:] = lin('#15130f')
    c.r[:] = 0.35
    c.texto('RELLOTGES  ·  JOIES D’ARGENT  ·  REGALS', 'romana', 0.050, c.W / 2, c.H / 2, '#c89f4a', sep=0.22, maximo=1.46, rug=0.35)
    c.tine(paso(-0.5, 2.5, c.ruido(0.01, 0.3, c.s)) * 0.3, 1.5)


def _caixer(c):
    c.c[:] = lin('#17427f')
    c.r[:] = 0.3
    c.e[:] = 0.35
    _logo_garbi(c, 0.115, 0.135, 0.060, '#ffffff')
    c.texto('Caixer · Cajero', 'gotica', 0.062, 0.55, 0.105, '#ffffff', luz=1.0, maximo=0.68)
    c.texto('OBERT 24 HORES', 'goticaf', 0.028, 0.55, 0.198, '#cfe2fb', luz=0.9, sep=0.12)
    cajon_luz(c, 1, 1, grueso=0.008, k=1.0)


def _caixer_frontal(c):
    """Frontal de cajero: chapa, pantalla encendida, teclado, ranuras. (0,0) arriba a la izquierda."""
    c.c[:] = lin('#aab0b5')
    c.r[:], c.t[:] = 0.42, 0.55
    b = c.ruido(0.0015, 0.02, c.s, est=30)
    c.tine(paso(-1, 2, b) * 0.2, 0.85)
    W, H = c.W, c.H
    caja = lambda x0, y0, x1, y1, r=0.006: c.marco(x0, y0, x1, y1, r)  # noqa: E731
    c.pinta(caja(0.02, 0.02, W - 0.02, 0.115), '#17427f', 0.35, 0.0)
    c.texto('banc garbí', 'gotica', 0.036, W / 2, 0.066, '#ffffff', luz=0.0)
    m = caja(0.09, 0.15, 0.52, 0.47, 0.012)                       # marco de la pantalla
    c.pinta(m, '#23272b', 0.5, 0.1, -0.004)
    p = caja(0.115, 0.175, 0.495, 0.445, 0.004)
    c.pinta(p, '#1a5fa8', 0.12, 0.0, -0.004)
    c.tine(p * paso(0.44, 0.18, c.y) * 0.8, 1.7)
    c.luz(p, 0.55)
    c.texto('Benvinguts · Bienvenidos', 'goticaf', 0.019, 0.305, 0.215, '#ffffff', luz=1.0, maximo=0.33)
    c.texto('Introduïu la targeta', 'gotica', 0.021, 0.305, 0.285, '#ffffff', luz=1.0, maximo=0.33)
    for x, t in ((0.135, 'Català'), (0.375, 'Castellano')):
        q = caja(x, 0.385, x + 0.10, 0.425, 0.006)
        c.pinta(q, '#f2f6fb')
        c.luz(q, 0.9)
        c.texto(t, 'gotica', 0.012, x + 0.05, 0.405, '#17427f', maximo=0.085, luz=0.3)
    for i in range(4):                                             # teclas a los lados
        for x in (0.045, 0.535):
            q = caja(x, 0.20 + i * 0.062, x + 0.034, 0.232 + i * 0.062, 0.004)
            c.pinta(q, '#d2d6d9', 0.3, 0.8, 0.003)
    q = caja(0.60, 0.17, 0.71, 0.27, 0.008)                        # tarjeta: boca verde
    c.pinta(q, '#2d3236', 0.45, 0.0, 0.006)
    q = caja(0.615, 0.212, 0.695, 0.222, 0.002)
    c.pinta(q, '#66ff8a', 0.4, 0.0)
    c.luz(caja(0.608, 0.200, 0.702, 0.234, 0.004), 0.5)
    c.pinta(caja(0.622, 0.2155, 0.688, 0.2185, 0.001), '#0b0d0d')
    q = caja(0.60, 0.32, 0.71, 0.40, 0.008)                        # recibo
    c.pinta(q, '#2d3236', 0.45, 0.0, 0.004)
    c.pinta(caja(0.615, 0.352, 0.695, 0.360, 0.001), '#0b0d0d')
    c.texto('REBUT', 'tecnica', 0.010, 0.655, 0.338, '#e6e9eb')
    q = caja(0.15, 0.52, 0.47, 0.80, 0.010)                        # repisa y teclado
    c.pinta(q, '#8b9196', 0.4, 0.7, -0.012)
    for f in range(4):
        for k, t in enumerate(('1', '2', '3', '✕') if f == 0 else ('4', '5', '6', '') if f == 1 else ('7', '8', '9', '') if f == 2 else ('', '0', '', '✓')):
            x, y = 0.175 + k * 0.070, 0.545 + f * 0.060
            col = '#d2d6d9' if k < 3 else ('#c8302c', '#e2b21f', '#8b9196', '#2f9a4a')[f]
            q = caja(x, y, x + 0.056, y + 0.046, 0.005)
            c.pinta(q, col, 0.32, 0.7 if k < 3 else 0.1, 0.004)
            c.tine(np.clip(difumina(q, 5) - q, 0, 1) * 0.8, 0.4)
            if t and t in '0123456789':
                c.texto(t, 'sans', 0.021, x + 0.028, y + 0.023, '#20252a')
    q = caja(0.12, 0.88, 0.62, 0.985, 0.012)                       # billetes
    c.pinta(q, '#2d3236', 0.4, 0.2, 0.006)
    c.pinta(caja(0.16, 0.925, 0.58, 0.945, 0.004), '#0b0d0d', 0.6, 0.0, -0.01)
    c.texto('BITLLETS · BILLETES', 'tecnica', 0.012, 0.37, 0.902, '#e6e9eb')
    c.pinta(caja(0.56, 0.57, 0.70, 0.76, 0.004), '#f4f4ef', 0.5, 0.0, 0.0004)      # pegatina de aviso
    for i, t in enumerate(('Tapeu el', 'teclat amb', 'la mà')):
        c.texto(t, 'sans', 0.014, 0.63, 0.61 + i * 0.032, '#b3261f', maximo=0.12)
    c.pinta(paso(0.006, 0.003, np.abs(c.canto() - 0.008)), '#7d8388', 0.4, 0.8, -0.003)
    for x in (0.03, W - 0.03):
        for y in (0.135, H - 0.03):
            c.tornillo(x, y, 0.006, '#8b9196', 0.0)
    man = np.exp(-(((c.x - 0.31) / 0.16) ** 2 + ((c.y - 0.68) / 0.13) ** 2)) * paso(-0.5, 1.5, c.ruido(0.01, 0.08, c.s + 4))
    c.tine(man * 0.4, (0.62, 0.55, 0.46))
    c.polvo(c.s + 9, 0.6)


# ------------------------------------------------------------------------------------------------ aparatos
def _pantalla(c, claro):
    """Monitor de oficina: hoja de cálculo o correo; se ve desde la calle, basta el dibujo."""
    c.c[:] = lin('#f1f4f7' if claro else '#23314a')
    c.r[:] = 0.15
    c.e[:] = 0.55 if claro else 0.45
    def dib(D):
        if claro:
            D.caja(0, 0, D.W, 0.030, '#2c6e49')
            for i in range(9):
                D.linea([(0, 0.045 + i * 0.027), (D.W, 0.045 + i * 0.027)], '#c9d2d9', 0.0015)
                for k in range(6):
                    if D.az.random() < 0.8:
                        D.caja(0.02 + k * 0.083, 0.052 + i * 0.027, 0.02 + k * 0.083 + D.az.uniform(0.02, 0.06), 0.062 + i * 0.027, D.az.choice(('#5a6b78', '#5a6b78', '#c0392b', '#2c6e49')))
        else:
            D.degradado(0, 0, D.W, D.H, '#2b4a7a', '#101d33')
            D.caja(0.14, 0.09, 0.38, 0.21, '#e9eef5', 0.006)
            D.caja(0.16, 0.115, 0.36, 0.135, '#9fb2ca')
            D.caja(0.16, 0.155, 0.28, 0.175, '#3d7edb')
    c.estampa(dib)


def pantalla_a(c):
    _pantalla(c, True)


def pantalla_b(c):
    _pantalla(c, False)


def _nevera_capcal(c):
    c.c[:] = lin('#1aa0c9')
    c.r[:] = 0.3
    c.e[:] = 0.8
    def dib(D):
        D.degradado(0, 0, D.W, D.H, '#38c4e2', '#0f74ad')
        for i in range(26):
            D.elipse(D.az.uniform(0, D.W), D.az.uniform(0, D.H), D.az.uniform(0.003, 0.011), None, D.az.choice(('#7fe0f2', '#5accea', '#a9eef8')))
        for x in (0.07, D.W - 0.07):
            for i in range(3):
                a = i * math.pi / 3
                D.linea([(x - 0.045 * math.cos(a), 0.09 - 0.045 * math.sin(a)), (x + 0.045 * math.cos(a), 0.09 + 0.045 * math.sin(a))], '#ffffff', 0.007)
    c.estampa(dib)
    c.texto('BEN FRESCA', 'redonda', 0.066, c.W / 2, 0.075, '#ffffff', luz=1.0, gordo=0.05, maximo=0.42)
    c.texto('aigua · refrescos · orxata', 'redonda', 0.020, c.W / 2, 0.145, '#eafaff', luz=1.0, maximo=0.40)


def _congelador(c):
    """Frente del arcón de helados inventados «Fredolics»."""
    c.c[:] = lin('#f4f7f8')
    c.r[:] = 0.28
    def dib(D):
        D.fondo = '#ffffff'
        D.degradado(0, 0, D.W, D.H, '#ffffff', '#cfeaf5')
        D.poli([(0, D.H * 0.62)] + [(x, D.H * 0.62 + 0.04 * math.sin(x * 7)) for x in np.linspace(0, D.W, 60)] + [(D.W, D.H), (0, D.H)], '#ef5a8a')
        D.poli([(0, D.H * 0.74)] + [(x, D.H * 0.74 + 0.035 * math.sin(x * 7 + 1.0)) for x in np.linspace(0, D.W, 60)] + [(D.W, D.H), (0, D.H)], '#24508f')
        cucurucho(D, 0.13, 0.56, 0.44, ('#f7a6b8', '#fff3d6', '#9fd8b8'))
        D.fondo = '#eef6f9'
        polo(D, D.W - 0.27, 0.30, 0.42, '#e0453b', '#f7a03c', True, 0.22)
        polo(D, D.W - 0.11, 0.31, 0.40, '#5a3320', None, False, -0.15)
    c.estampa(dib)
    for t, al, y in (('Gelats', 0.060, 0.115), ('FREDOLICS', 0.115, 0.255)):
        m = c.letras(t, 'libro' if t == 'Gelats' else 'redonda', al, 0.555, y, gordo=0.05 if t != 'Gelats' else 0.0, maximo=0.56)
        c.pinta(paso(0.3, 0.7, np.clip(difumina(m, 0.010 * c.ppm) * 3, 0, 1)), '#ffffff')
        c.pinta(m, '#24508f' if t == 'Gelats' else '#ef5a8a')
    c.texto('des de 1,20 €', 'redonda', 0.040, 0.555, 0.535, '#ffffff')
    q = c.canto() + c.ruido(0.004, 0.05, c.s) * 0.004
    c.pinta(paso(0.006, 0.001, q) * 0.8, '#8d6a4c', 0.9)
    c.tine(paso(0.10, 0.0, c.H - c.y) * paso(-1, 1.5, c.ruido(0.01, 0.2, c.s + 1)) * 0.6, (0.62, 0.55, 0.45))
    for i in range(16):                                            # roces de los pies
        x, y = c.az.uniform(0.1, 1.1), c.H - c.az.uniform(0.03, 0.16)
        m = np.exp(-((c.y - y - 0.1 * (c.x - x)) / 0.0015) ** 2) * paso(0.05, 0.0, np.abs(c.x - x))
        c.tine(m * 0.5, 0.35)


def _interfon(c):
    c.c[:] = lin('#9a9da0')
    c.r[:], c.t[:] = 0.38, 0.8
    c.tine(paso(-1, 2, c.ruido(0.001, 0.01, c.s, est=30, ang=math.pi / 2)) * 0.3, 0.8)
    for i in range(6):
        c.pinta(c.marco(0.035, 0.022 + i * 0.008, 0.095, 0.0255 + i * 0.008, 0.001), '#131415', 0.8, 0.0, -0.002)
    for i, t in enumerate(('1r A', '1r B', '1r C', '1r D', '2n A', '2n B')):
        y = 0.095 + i * 0.027
        q = c.marco(0.014, y, 0.082, y + 0.019, 0.002)
        c.pinta(q, '#efe7cf', 0.4, 0.0)
        c.luz(q, 0.5)
        if i not in (3,):
            c.texto(('Gestoria', 'Assegurances', 'Arquitectura', '', 'Estudi', 'Lloguers')[i], 'tecnica', 0.0075, 0.048, y + 0.0095, '#3a3f55', maximo=0.056)
        c.pinta(c.redondo(0.103, y + 0.0095, 0.0085), '#d5d8da', 0.25, 0.9, 0.003)
        c.texto(t, 'tecnica', 0.004, 0.103, y - 0.001 + 0.024, '#33363a')
    for x in (0.008, c.W - 0.008):
        for y in (0.008, c.H - 0.008):
            c.tornillo(x, y, 0.003, '#6d7072', 0.0)


def _bustia(c):
    """Seis buzones de portal en dos filas."""
    c.c[:] = lin('#7a1f28')
    c.r[:] = 0.4
    for i in range(3):
        for j in range(2):
            x0, y0 = 0.012 + i * 0.294, 0.012 + j * 0.316
            m = c.marco(x0, y0, x0 + 0.288, y0 + 0.310, 0.005)
            c.pinta(1 - np.clip(m + (c.x < x0) + (c.x > x0 + 0.288) + (c.y < y0) + (c.y > y0 + 0.310), 0, 1), '#1c0a0c')
            c.pinta(m, ('#8a2530', '#83212b', '#8f2832')[(i + j) % 3], 0.38, 0.0, 0.004)
            c.pinta(c.marco(x0 + 0.030, y0 + 0.045, x0 + 0.258, y0 + 0.078, 0.004), '#0d0607', 0.8, 0.0, -0.004)
            c.pinta(c.marco(x0 + 0.030, y0 + 0.034, x0 + 0.258, y0 + 0.050, 0.004), '#a8353f', 0.3, 0.0, 0.004)
            q = c.marco(x0 + 0.074, y0 + 0.120, x0 + 0.214, y0 + 0.155, 0.002)
            c.pinta(q, '#ece6d4', 0.5)
            c.texto(('GESTORIA', 'ASSEGURANCES', 'ARQUITECTURA', 'ESTUDI', '', 'LLOGUERS')[i + 3 * j], 'tecnica', 0.011, x0 + 0.144, y0 + 0.1375, '#2b2b30', maximo=0.12)
            c.tornillo(x0 + 0.262, y0 + 0.215, 0.009, '#c9ccce', 0.0)
            if (i, j) in ((1, 0), (2, 1)):                          # correo que asoma
                c.pinta(c.marco(x0 + 0.07, y0 + 0.052, x0 + 0.22, y0 + 0.090, 0.001), '#efece2', 0.8, 0.0, 0.004)
    c.polvo(c.s, 0.4)


def sortida(c):
    c.c[:] = lin('#0e8f4c')
    c.r[:] = 0.35
    c.e[:] = 0.75
    def dib(D):
        b, H = '#ffffff', D.H
        D.caja(0.035, 0.03, 0.085, H - 0.03, b)
        D.elipse(0.135, 0.040, 0.0105, None, b)
        D.linea([(0.130, 0.060), (0.120, 0.095)], b, 0.018)
        D.linea([(0.120, 0.095), (0.140, 0.112), (0.132, 0.136)], b, 0.011)
        D.linea([(0.120, 0.095), (0.108, 0.116), (0.088, 0.116)], b, 0.011)
        D.linea([(0.130, 0.062), (0.152, 0.075), (0.166, 0.066)], b, 0.009)
        D.linea([(0.130, 0.062), (0.110, 0.068), (0.103, 0.084)], b, 0.009)
        D.linea([(0.285, 0.08), (0.205, 0.08)], b, 0.014)
        D.poli([(0.185, 0.08), (0.218, 0.052), (0.218, 0.108)], b)
    c.estampa(dib)
    c.luz(paso(0.6, 0.9, c.c.mean(-1)), 1.0)
    c.pinta(paso(0.005, 0.004, c.canto()), '#e9ece9')


def obert_led(c):
    """Letrero de leds: puntos rojos y azules sobre negro."""
    c.c[:] = lin('#0b0b0e')
    c.r[:] = 0.35
    p = 0.0085
    gx, gy = (c.x / p) % 1 - 0.5, (c.y / p) % 1 - 0.5
    punto = paso(0.42, 0.24, np.hypot(gx, gy))
    m = c.letras('OBERT', 'gotica', 0.088, c.W / 2, c.H / 2, gordo=0.03, maximo=0.42)
    ix, iy = np.clip(((np.floor(c.x / p) + 0.5) * p * c.ppm).astype(int), 0, c.w - 1), np.clip(((np.floor(c.y / p) + 0.5) * p * c.ppm).astype(int), 0, c.h - 1)
    L = (m[iy, ix] > 0.5) * punto
    q = c.canto()[iy, ix]
    M = ((q > 0.016) & (q < 0.0255)) * punto
    c.pinta(punto * 0.6, '#3a2226')
    c.pinta(L, '#ff4a38')
    c.pinta(M, '#4a8dff')
    c.luz(np.maximum(L, M), 1.0)
    c.luz(np.clip(difumina(np.maximum(L, 0).astype(F), 5), 0, 1) * (1 - np.maximum(L, M)) * 0.25, 0.2)


# ------------------------------------------------------------------------------------------------ carteles rígidos
def _gelats(c):
    c.c[:] = lin('#fdf6e4')
    c.r[:] = 0.35
    def dib(D):
        D.fondo = '#fdf6e4'
        D.caja(0, 0, D.W, 0.155, '#ef5a8a')
        D.onda(-0.02, D.W + 0.02, 0.155, 0.008, 0.075, '#ef5a8a', 0.022)
        D.texto('Gelats', 'libro', 0.026, D.W / 2, 0.038, '#ffffff')
        D.texto('FREDOLICS', 'redonda', 0.050, D.W / 2, 0.100, '#ffffff', maximo=0.46)
        F_ = [(cucurucho, dict(bolas=('#f7a6b8', '#fff3d6')), 'Doble bola', '1,80'), (cucurucho, dict(bolas=('#fff3d6',), capa='#5a3320'), 'Con xocolata', '2,00'),
              (polo, dict(cuerpo='#e0453b', punta='#f7a03c'), 'Pol tricolor', '1,20'), (polo, dict(cuerpo='#5a3320', mordido=True), 'Bombó ametlla', '2,20'),
              (polo, dict(cuerpo='#7ac943', punta='#ffffff', mordido=False), 'Llima gelada', '1,20'), (cucurucho, dict(bolas=('#9fd8b8', '#5a3320')), 'Menta i xoco', '1,80')]
        for i, (f, k, t, p) in enumerate(F_):
            x, y = 0.115 + 0.185 * (i % 3), 0.275 + 0.255 * (i // 3)
            f(D, x, y + (0.09 if f is cucurucho else 0), 0.17, **k)
            D.texto(t, 'palo', 0.0145, x, y + 0.112, '#24508f', maximo=0.165)
            D.elipse(x + 0.055, y - 0.075, 0.034, None, '#ffd23c')
            D.texto(p + ' €', 'palo', 0.0165, x + 0.055, y - 0.075, '#b3261f', maximo=0.058)
        D.caja(0, D.H - 0.115, D.W, D.H, '#24508f')
        D.texto('Per llepar-se els dits', 'mano', 0.030, D.W / 2, D.H - 0.077, '#ffffff', maximo=0.5)
        D.texto('Consulteu els al·lèrgens · Consulte los alérgenos', 'palon', 0.0095, D.W / 2, D.H - 0.026, '#cfe2fb', maximo=0.5)
    c.estampa(dib)
    c.c = lin(srgb8(c.c).astype(F)) * 0.93 + 0.03                  # el sol se ha comido algo de color
    c.polvo(c.s, 0.5)


def _menu(c):
    c.c[:] = lin('#f3ead2')
    c.r[:] = 0.7
    def dib(D):
        D.texto('La Gavina Coixa', 'siglo', 0.027, D.W / 2, 0.055, '#1d4a45', maximo=0.46)
        D.linea([(0.08, 0.092), (D.W - 0.08, 0.092)], '#c89f4a', 0.0025)
        y = 0.125
        for cab, L in (('Per compartir', (('Amanida de tomàquet i ventresca', '9,50'), ('Esqueixada de bacallà', '11,00'), ('Musclos al vapor', '9,00'), ('Calamars a la romana', '12,50'))),
                       ('Arrossos (mínim 2 pers.)', (('Paella de peix i marisc', '18,50'), ('Arròs negre amb allioli', '17,00'), ('Fideuà del pescador', '16,50'))),
                       ('Peix i carn', (('Llobarro a la sal', '21,00'), ('Sípia a la planxa', '15,50'), ('Entrecot amb patates', '18,00'))), ('Postres', (('Crema catalana', '5,50'), ('Gelat artesà', '5,00')))):
            D.texto(cab, 'mano', 0.021, 0.055, y, '#a4312a', 'i')
            y += 0.036
            for t, p in L:
                w = D.texto(t, 'serifn', 0.0108, 0.055, y, '#2b2620', 'i', maximo=0.40)
                D.texto(p, 'serifn', 0.0108, D.W - 0.055, y, '#2b2620', 'd')
                for q in np.arange(0.055 + w + 0.008, D.W - 0.112, 0.0085):
                    D.elipse(q, y + 0.004, 0.0009, None, '#7b7264')
                y += 0.0285
            y += 0.020
        D.texto('Pa i servei 1,50 € · IVA inclòs', 'serifn', 0.0090, D.W / 2, D.H - 0.045, '#5b5346')
    c.estampa(dib)
    c.papel(c.s, 0.25, 0.4)
    c.pinta(paso(0.016, 0.0145, c.canto()), '#3b2a1c', 0.5, 0.0, 0.006)


def _pissarra(c):
    """Pizarra de tijera: tiza sobre negro, borrones de ayer y marco de madera."""
    c.c[:] = lin('#232726')
    c.r[:] = 0.85
    n = c.ruido(0.02, 0.3, c.s, est=3, ang=0.4)
    c.pinta(paso(-0.6, 2.4, n) * 0.22, '#8d938f')
    tiza = paso(-1.7, 0.4, c.ruido(0.0010, 0.004, c.s + 1, beta=0.2))
    def t(txt, al, y, col='#f0efe8', letra='mano', x=None, giro=0.0, an=0.46):
        m = pulso(c.letras(txt, letra, al, x or c.W / 2, y, maximo=an, giro=giro), 1.2, 26, c.s + int(y * 1000))
        c.pinta(m * tiza, col, 0.95)
    t('Avui', 0.062, 0.095, '#ffd76a')
    t('Paella de la barca', 0.036, 0.215)
    t('Gaspatxo · Sardines', 0.032, 0.295)
    t('Síndria ben freda', 0.032, 0.370, '#ff9aa0')
    t('14 €', 0.070, 0.500, '#ffd76a')
    t('Tancat dilluns', 0.024, 0.625, '#a8d8e0')
    d = c.trazo(lambda d, k: [d.line([(a * k, b * k) for a, b in L], fill=255, width=int(0.004 * k)) for L in
                              ([(0.13, 0.155), (0.42, 0.150)], [(0.10, 0.440), (0.45, 0.436)], [(0.08, 0.50), (0.13, 0.49), (0.10, 0.52), (0.15, 0.51)], [(0.40, 0.50), (0.45, 0.49), (0.42, 0.52), (0.47, 0.51)])])
    c.pinta(d * tiza, '#f0efe8', 0.95)
    q = c.canto()
    m = paso(0.032, 0.0305, q)
    v = c.ruido(0.002, 0.012, c.s + 5, est=12, ang=math.pi / 2)
    c.pinta(m, '#7c5530', 0.6, 0.0, 0.008)
    c.tine(m * paso(-0.5, 2, v) * 0.5, 0.7)
    c.tine(paso(0.040, 0.032, q) * (1 - m) * 0.7, 0.45)
    c.polvo(c.s + 7, 0.5)


def _directori(c):
    c.c[:] = lin('#2a2d30')
    c.r[:], c.t[:] = 0.35, 0.3
    c.texto('OFICINES', 'tecnica', 0.020, c.W / 2, 0.042, '#e8eaec', sep=0.25)
    for i, (a, t) in enumerate((('1r A', 'Gestoria del Port'), ('1r B', 'Assegurances Tramuntana'), ('1r C', 'Arquitectura Sal'), ('1r D', ''), ('2n A', 'Estudi de fotografia'), ('2n B', 'Lloguers de temporada'))):
        y = 0.085 + i * 0.073
        q = c.marco(0.022, y, c.W - 0.022, y + 0.060, 0.003)
        c.pinta(q, '#c9cdd0' if t else '#8f9498', 0.35, 0.7, 0.002)
        c.texto(a, 'tecnica', 0.015, 0.062, y + 0.030, '#7a1f28')
        if t:
            c.texto(t, 'tecnica', 0.0135, 0.245, y + 0.030, '#1c2024', maximo=0.27)
    c.texto('Porter automàtic a la dreta', 'tecnica', 0.0085, c.W / 2, c.H - 0.022, '#b8bcc0')
    c.polvo(c.s, 0.4)


def _lona_anuncio(c, fondo, letra, titulo, sub, lineas):
    c.c[:] = lin(fondo)
    c.r[:] = 0.5
    m = c.letras(titulo, 'estrecha', 0.115, c.W / 2, 0.110, maximo=0.60)
    c.pinta(m, letra)
    c.texto(sub, 'estrecha', 0.068, c.W / 2, 0.225, letra, maximo=0.60)
    y = 0.315
    for t in lineas:
        c.texto(t, 'sansn', 0.024, c.W / 2, y, letra, maximo=0.60)
        y += 0.052
    w = c.ruido(0.05, 0.4, c.s, beta=1.6)
    c.z += w * 0.0012
    c.papel(c.s + 1, 0.30, 0.5)
    for x in (0.022, c.W - 0.022):
        for y in (0.022, c.H - 0.022):
            c.pinta(c.redondo(x, y, 0.009), '#b9bcbe', 0.3, 0.8, 0.001)
            c.pinta(c.redondo(x, y, 0.004), '#15110e', 0.9)
    c.polvo(c.s + 2, 0.7)


def _lloguer(c):
    _lona_anuncio(c, '#f28a1c', '#1a1712', 'ES LLOGA', 'SE ALQUILA', ('Local comercial · 85 m² · gran aparador', 'Raó a les oficines del primer pis'))


def _traspas(c):
    _lona_anuncio(c, '#f5f2e6', '#b3261f', 'ES TRASPASSA', 'SE TRASPASA', ('Per jubilació · per jubilación', 'Pregunteu al bar del costat'))


def _platja_avis(c):
    c.c[:] = lin('#1c5f9e')
    c.r[:] = 0.35
    def dib(D):
        D.texto('LA PLATJA', 'gotica', 0.030, D.W / 2, 0.050, '#ffffff', maximo=0.36)
        D.texto('és de tothom · es de todos', 'goticaf', 0.0125, D.W / 2, 0.088, '#cfe2fb', maximo=0.34)
        for i, (col, t, u) in enumerate((('#2f9a4a', 'Bandera verda: bany permès', 'Bandera verde: baño permitido'), ('#e8c21f', 'Bandera groga: precaució', 'Bandera amarilla: precaución'), ('#c8302c', 'Bandera vermella: prohibit', 'Bandera roja: prohibido bañarse'))):
            y = 0.135 + i * 0.075
            D.caja(0.028, y, D.W - 0.028, y + 0.064, '#ffffff', 0.004)
            D.linea([(0.050, y + 0.010), (0.050, y + 0.054)], '#5a5f64', 0.003)
            D.poli([(0.051, y + 0.010), (0.098, y + 0.018), (0.051, y + 0.036)], col)
            D.texto(t, 'sans', 0.0098, 0.112, y + 0.022, '#1c2024', 'i', maximo=0.27)
            D.texto(u, 'sansn', 0.0088, 0.112, y + 0.044, '#1c2024', 'i', maximo=0.27)
        for i, f in enumerate(range(4)):
            x, y = 0.075 + i * 0.090, 0.430
            D.elipse(x, y, 0.036, None, '#ffffff')
            if i == 0:                                               # gos
                D.poli([(x - .020, y - .004), (x + .010, y - .004), (x + .014, y - .014), (x + .024, y - .010), (x + .018, y + .002), (x + .014, y + .018), (x + .009, y + .018), (x + .007, y + .006), (x - .012, y + .006), (x - .014, y + .018), (x - .019, y + .018)], '#1c2024')
            elif i == 1:                                             # foc
                D.poli(bezier([(x, y - .024), (x + .016, y + .002), (x + .010, y + .018), (x, y + .021), (x - .012, y + .017), (x - .014, y), (x - .005, y - .008), (x, y - .024)], 6), '#1c2024')
            elif i == 2:                                             # tenda
                D.poli([(x - .024, y + .015), (x, y - .018), (x + .024, y + .015)], '#1c2024')
                D.poli([(x - .006, y + .015), (x, y - .002), (x + .006, y + .015)], '#ffffff')
            else:                                                    # ampolla
                D.poli([(x - .007, y + .021), (x + .007, y + .021), (x + .007, y - .004), (x + .003, y - .010), (x + .003, y - .022), (x - .003, y - .022), (x - .003, y - .010), (x - .007, y - .004)], '#1c2024')
            D.linea([(x + 0.033 * math.cos(t), y + 0.033 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 40)], '#c8302c', 0.0062)
            D.linea([(x - 0.023, y - 0.023), (x + 0.023, y + 0.023)], '#c8302c', 0.0062)
        D.texto('Emporteu-vos les deixalles · Llévese su basura', 'sansn', 0.0092, D.W / 2, D.H - 0.050, '#ffffff', maximo=0.37)
        D.texto('Socorristes de l’1 de juny al 15 de setembre', 'sansn', 0.0092, D.W / 2, D.H - 0.028, '#cfe2fb', maximo=0.37)
    c.estampa(dib)
    for x in (0.013, c.W - 0.013):
        for y in (0.013, c.H - 0.013):
            c.tornillo(x, y, 0.0045, '#8b9196', 0.8, int(x * 1e3))
    c.polvo(c.s, 0.7)


def orari(c):
    c.c[:] = lin('#f7f4ea')
    c.r[:] = 0.4
    def dib(D):
        D.caja(0, 0, D.W, 0.055, '#17468c')
        D.texto('HORARI · HORARIO', 'gotica', 0.0145, D.W / 2, 0.028, '#ffffff', maximo=0.25)
        for i, (a, b) in enumerate((('Dll – Dv', '9.30 – 14.00'), ('', '17.00 – 21.30'), ('Ds', '10.00 – 22.00'), ('Dg', '10.00 – 14.30'))):
            y = 0.085 + i * 0.036
            D.texto(a, 'gotica', 0.013, 0.020, y, '#1c2024', 'i')
            D.texto(b, 'goticaf', 0.013, D.W - 0.020, y, '#1c2024', 'd')
        D.linea([(0.02, 0.228), (D.W - 0.02, 0.228)], '#d8232a', 0.002)
        for i, t in enumerate(('Nit de Sant Joan:', 'obert fins a la foguera', '24 de juny tancat')):
            D.texto(t, 'mano', 0.0165, D.W / 2, 0.258 + i * 0.036, '#d8232a', maximo=0.25)
    c.estampa(dib)
    c.papel(c.s, 0.15, 0.4)


def _colgante(c, fondo, a, b):
    c.c[:] = lin('#ffffff')
    c.r[:] = 0.35
    c.pinta(c.marco(0.004, 0.004, c.W - 0.004, c.H - 0.004, 0.012), fondo)
    c.pinta(paso(0.0018, 0.0008, np.abs(c.canto() - 0.012)), '#ffffff')
    c.texto(a, 'gotica', 0.042, c.W / 2, 0.075, '#ffffff', maximo=0.23)
    c.texto(b, 'goticaf', 0.022, c.W / 2, 0.137, '#ffffff', maximo=0.22)


def tancat(c):
    _colgante(c, '#b3261f', 'TANCAT', 'cerrado · closed')


def obert(c):
    _colgante(c, '#2c7d46', 'OBERT', 'abierto · open')


def _placa_puerta(c, a, b):
    c.c[:] = lin('#c3c7ca')
    c.r[:], c.t[:] = 0.35, 0.8
    c.texto(a, 'tecnica', 0.016, c.W / 2, 0.018, '#22262a', maximo=0.14)
    c.texto(b, 'tecnica', 0.011, c.W / 2, 0.041, '#22262a', maximo=0.13)


def empenyeu(c):
    _placa_puerta(c, 'EMPENYEU', 'EMPUJE')


def estireu(c):
    _placa_puerta(c, 'ESTIREU', 'TIRE')


def camera(c):
    c.c[:] = lin('#f5c417')
    c.r[:] = 0.5
    def dib(D):
        D.caja(0.045, 0.040, 0.110, 0.072, '#141414', 0.003)
        D.poli([(0.112, 0.052), (0.130, 0.042), (0.130, 0.070), (0.112, 0.060)], '#141414')
        D.linea([(0.075, 0.072), (0.060, 0.092)], '#141414', 0.006)
        D.texto('ZONA VIDEOVIGILADA', 'sans', 0.0105, D.W / 2, 0.112, '#141414', maximo=0.15)
        D.texto('càmeres en funcionament', 'sansn', 0.0068, D.W / 2, 0.134, '#141414', maximo=0.14)
    c.estampa(dib)
    c.polvo(c.s, 0.6)


def extintor(c):
    c.c[:] = lin('#c8251f')
    c.r[:] = 0.4
    def dib(D):
        b = '#ffffff'
        D.caja(0.060, 0.055, 0.095, 0.140, b, 0.010)
        D.caja(0.070, 0.036, 0.085, 0.056, b)
        D.linea([(0.062, 0.034), (0.100, 0.028)], b, 0.006)
        D.linea(bezier([(0.070, 0.044), (0.048, 0.050), (0.044, 0.085), (0.046, 0.112)], 8), b, 0.006)
        D.poli([(0.115, 0.140), (0.108, 0.118), (0.118, 0.100), (0.126, 0.080), (0.136, 0.104), (0.144, 0.120), (0.137, 0.140)], b)
    c.estampa(dib)


def risc(c):
    c.c[:] = lin('#f5c417')
    c.r[:] = 0.4
    c.estampa(lambda D: (D.poli([(0.06, 0.008), (0.112, 0.100), (0.008, 0.100)], '#141414'), D.poli([(0.06, 0.022), (0.100, 0.093), (0.020, 0.093)], '#f5c417'),
                         D.poli([(0.066, 0.038), (0.050, 0.067), (0.060, 0.067), (0.053, 0.088), (0.072, 0.060), (0.061, 0.060)], '#141414')))


def _oferta(c, i):
    """Cartón fosforito escrito a rotulador."""
    fondo, a, p, u = (('#fff200', 'FLOTADORS', '6,95 €', 'des de'), ('#ff7ac0', 'TOVALLOLES', '2 x 15 €', 'ofertón'), ('#b8f03a', 'CUBELL + PALA', '3,50 €', 'niños'),
                      ('#fff200', 'BARRETS', '5 €', 'palla'), ('#ffa92e', 'XANCLETES', '4,95 €', 'totes les talles'), ('#7fe3ff', 'IMANTS', '3 x 5 €', 'recuerdos'))[i]
    c.c[:] = lin(fondo)
    c.r[:] = 0.85
    r = c.az
    for t, al, y, col, an in ((a, 0.036, 0.040, '#1a1a1a', 0.26), (p, 0.070, 0.112, '#d01818', 0.27), (u, 0.022, 0.186, '#1a1a1a', 0.20)):
        m = pulso(c.letras(t, 'redonda', al, c.W / 2 + r.uniform(-0.006, 0.006), y, gordo=0.05, maximo=an, giro=r.uniform(-2.5, 3)), 1.4, 30, c.s + int(y * 900))
        c.pinta(m, col, 0.5)
    c.z += c.ruido(0.05, 0.3, c.s, beta=1.6) * 0.0006
    c.papel(c.s + 1, 0.10, 0.3, 0.4)


def _cartell_oficina_a(c):
    def dib(D):
        D.degradado(0, 0, D.W, D.H, '#d9ecfb', '#ffffff')
        D.elipse(D.W * 0.74, 0.20, 0.085, None, '#ffd23c')
        for i, col in enumerate(('#6fb3e0', '#3d86c6', '#17427f')):
            D.poli([(0, 0.36 + 0.06 * i)] + [(x, 0.36 + 0.06 * i + 0.018 * math.sin(x * 12 + i * 1.7)) for x in np.linspace(0, D.W, 50)] + [(D.W, D.H), (0, D.H)], col)
        D.poli([(0.17, 0.335), (0.27, 0.16), (0.28, 0.335)], '#ffffff')
        D.poli([(0.29, 0.335), (0.30, 0.19), (0.39, 0.335)], '#f2f2ee')
        D.poli([(0.13, 0.345), (0.43, 0.345), (0.37, 0.385), (0.19, 0.385)], '#b3261f')
        D.texto('La teva hipoteca,', 'gotica', 0.030, D.W / 2, 0.575, '#ffffff', maximo=0.50)
        D.texto('vent en popa', 'gotica', 0.036, D.W / 2, 0.635, '#ffd23c', maximo=0.46)
        D.texto('banc garbí', 'gotica', 0.022, D.W / 2, 0.760, '#ffffff')
        D.texto('Consulteu condicions a l’oficina', 'goticaf', 0.0095, D.W / 2, 0.800, '#cfe2fb')
    c.r[:] = 0.3
    c.estampa(dib, fondo='#ffffff')
    c.e[:] = 0.35


def _cartell_oficina_b(c):
    def dib(D):
        D.degradado(0, 0, D.W, D.H, '#ffd23c', '#f7a03c')
        D.elipse(0.30, 0.33, 0.17, 0.15, '#ef8fa5')                     # hucha
        D.elipse(0.435, 0.30, 0.055, 0.050, '#ef8fa5')
        D.elipse(0.475, 0.305, 0.022, 0.030, '#d96a86')
        for x in (0.20, 0.27, 0.34, 0.40):
            D.caja(x - 0.018, 0.44, x + 0.018, 0.50, '#d96a86', 0.006)
        D.poli([(0.35, 0.20), (0.40, 0.155), (0.415, 0.225)], '#d96a86')
        D.elipse(0.425, 0.275, 0.008, None, '#2a2230')
        D.caja(0.25, 0.178, 0.33, 0.187, '#7a3346')
        D.elipse(0.29, 0.120, 0.040, None, '#e8b21f')
        D.texto('€', 'sans', 0.040, 0.29, 0.120, '#8a5a10')
        D.texto('Estalvia sense', 'gotica', 0.036, D.W / 2, 0.590, '#17427f', maximo=0.50)
        D.texto('adonar-te’n', 'gotica', 0.036, D.W / 2, 0.650, '#17427f', maximo=0.44)
        D.texto('banc garbí', 'gotica', 0.022, D.W / 2, 0.765, '#17427f')
    c.r[:] = 0.3
    c.estampa(dib, fondo='#ffffff')
    c.e[:] = 0.35


def calendari(c):
    def dib(D):
        D.caja(0, 0, D.W, D.H, '#fbfaf5')
        D.degradado(0.012, 0.012, D.W - 0.012, 0.205, '#8fd0ee', '#f7d9b0')
        D.poli([(0.012, 0.205), (0.012, 0.165)] + [(x, 0.165 - 0.018 * math.sin(x * 22)) for x in np.linspace(0.012, D.W - 0.012, 30)] + [(D.W - 0.012, 0.205)], '#2f7fae')
        D.texto('JUNY', 'gotica', 0.018, D.W / 2, 0.232, '#b3261f')
        for i in range(35):
            x, y = 0.034 + (i % 7) * 0.042, 0.268 + (i // 7) * 0.033
            if 2 <= i < 32:
                D.texto(str(i - 1), 'sans' if i % 7 == 6 else 'sansn', 0.0105, x, y, '#b3261f' if i % 7 == 6 or i == 25 else '#2b2b30')
        x, y = 0.034 + (24 % 7) * 0.042, 0.268 + (24 // 7) * 0.033
        D.linea([(x + 0.017 * math.cos(t), y + 0.014 * math.sin(t)) for t in np.linspace(0, 6.6, 26)], '#17468c', 0.0026)
    c.r[:] = 0.75
    c.estampa(dib, fondo='#fbfaf5')
    c.papel(c.s, 0.1, 0.4)


def mapa_costa(c):
    """Mapa turístico de una costa inventada."""
    def dib(D):
        D.caja(0, 0, D.W, D.H, '#9fd3e8')
        P = bezier([(-0.02, 0.62), (0.12, 0.58), (0.20, 0.50), (0.30, 0.52), (0.38, 0.45), (0.47, 0.47), (0.55, 0.40), (0.66, 0.41), (0.74, 0.33), (0.86, 0.34), (0.95, 0.27), (1.07, 0.25)], 14)
        D.poli([(-0.02, -0.02), *P, (1.07, -0.02)], '#f0dfae')
        D.poli([(-0.02, -0.02), *[(x, y - 0.022) for x, y in P], (1.07, -0.02)], '#cfe0a6')
        for i in range(90):
            x, y = D.az.uniform(0, 1.05), D.az.uniform(0.02, 0.5)
            if y < np.interp(x, [p[0] for p in P], [p[1] for p in P]) - 0.07:
                D.elipse(x, y, D.az.uniform(0.006, 0.014), None, D.az.choice(('#7fae5e', '#8fbb6a', '#6f9d52')))
        for d, col, an in ((0.05, '#ffffff', 0.011), (0.05, '#e8742a', 0.007), (0.16, '#ffffff', 0.016), (0.16, '#d8b72a', 0.011)):
            D.linea([(x, y - d + 0.02 * math.sin(x * 9)) for x, y in P], col, an)
        for i, (x, y, t) in enumerate(((0.17, 0.50, 'Cala del Pop'), (0.43, 0.42, 'Platja Gran'), (0.70, 0.31, 'Cala Fonda'), (0.92, 0.25, 'Punta del Garbí'))):
            D.elipse(x, y, 0.013, None, '#ffffff')
            D.elipse(x, y, 0.009, None, '#c8302c')
            D.texto(t, 'palo', 0.015, x + 0.01, y + 0.105, '#17427f')
        D.texto('LA COSTA, PAM A PAM', 'gotica', 0.026, 0.30, 0.685, '#17427f', maximo=0.5)
        x, y = 0.94, 0.60
        for i in range(8):
            a = i * math.pi / 4
            r = 0.062 if i % 2 == 0 else 0.036
            D.poli([(x + r * math.sin(a), y - r * math.cos(a)), (x + 0.011 * math.sin(a + 0.8), y - 0.011 * math.cos(a + 0.8)), (x, y)], '#17427f')
            D.poli([(x + r * math.sin(a), y - r * math.cos(a)), (x + 0.011 * math.sin(a - 0.8), y - 0.011 * math.cos(a - 0.8)), (x, y)], '#ffffff')
        D.texto('N', 'gotica', 0.018, x, y - 0.080, '#17427f')
    c.r[:] = 0.3
    c.estampa(dib, fondo='#9fd3e8')
    c.pinta(paso(0.013, 0.012, c.canto()), '#e9e6da', 0.4)


def xapa(c):
    """Dorso de los letreros: chapa lacada blanca con roña."""
    c.c[:] = lin('#c9c8c2')
    c.r[:] = 0.5
    c.tine(paso(-1, 2, c.ruido(0.02, 0.3, c.s)) * 0.5, (0.78, 0.72, 0.62))


def galva(c):
    c.c[:] = lin('#9ba0a2')
    c.r[:], c.t[:] = 0.5, 0.7
    c.tine(paso(-1, 1.5, c.ruido(0.01, 0.05, c.s, beta=0.6)) * 0.4, 0.8)


FRANJAS = dict(f_forn=('#6d2f22', 'La Pessigolla', 'forn de pa · coques', 'siglo', '#f6e6c4', '#e0a94a'), f_ones=('#e9e4da', 'ones', 'perruqueria', 'gotica', '#1f3f55', '#c8573f'),
               f_sindria=('#23683f', 'CAN SÍNDRIA', 'fruita i verdura', 'romana', '#fff4dc', '#ff8f7a'), f_roda=('#1e4f7d', 'La Roda Coixa', 'lloguer de bicicletes', 'gotica', '#ffffff', '#ffc93c'),
               f_farmacia=('#e6ebe8', 'FARMÀCIA', '', 'gotica', '#1c7a45', '#1c7a45'), f_salobre=('#d8cdb6', 'SALOBRE', 'finques i lloguers', 'romana', '#5a3d23', '#8a6a3c'))


def _franja(c, fondo, txt, sub, letra, tinta, tinta2):
    """Rótulo pintado de una tienda de barrio: fondo, nombre y oficio, con el sol y la lluvia encima."""
    c.c[:] = lin(fondo)
    c.r[:] = 0.42
    v = c.ruido(0.02, 0.6, c.s, beta=1.2)
    c.tine(paso(-0.5, 2.2, v) * 0.35, 0.78)
    m = c.letras(txt, letra, 0.21, 0.97 if sub else c.W / 2, 0.225, maximo=1.52)
    c.pinta(m, tinta, 0.4, sube=0.002)
    c.luz(m, 0.9)
    if sub:
        m = c.letras(sub, 'gotica', 0.080, c.W - 0.68, 0.235, maximo=1.08)
        c.pinta(m, tinta2, 0.4)
        c.luz(m, 0.7)
        c.pinta(paso(0.004, 0.002, np.abs(c.x - (c.W - 1.36))) * (np.abs(c.y - c.H / 2) < 0.12), tinta2)
    else:                                                    # la cruz a los dos lados
        for x in (0.42, c.W - 0.42):
            q = np.maximum(c.marco(x - 0.105, 0.195, x + 0.105, 0.265), c.marco(x - 0.035, 0.125, x + 0.035, 0.335))
            c.pinta(q, tinta2)
            c.luz(q, 1.0)
    q = c.canto()
    c.pinta(paso(0.020, 0.018, q), '#6b6a66', 0.4, 0.4, 0.003)
    c.polvo(c.s + 20, 1.0)


ROTULOS = dict(
    medusa=_medusa_letrero, medusa_b=_medusa_b_letrero, gavina=_gavina, banc=_banc, hora_sub=hora_sub, banc_liso=banc_liso, llum_groga=llum_groga, caixer=_caixer,
    medusa_canto=_medusa_canto, caixer_frontal=_caixer_frontal, pantalla_a=pantalla_a, pantalla_b=pantalla_b, nevera_capcal=_nevera_capcal, congelador=_congelador,
    interfon=_interfon, bustia=_bustia, sortida=sortida, obert_led=obert_led, gelats=_gelats, menu=_menu, pissarra=_pissarra, directori=_directori, lloguer=_lloguer,
    traspas=_traspas, platja_avis=_platja_avis, orari=orari, tancat=tancat, obert=obert, empenyeu=empenyeu, estireu=estireu, camera=camera, extintor=extintor, risc=risc,
    cartell_oficina_a=_cartell_oficina_a, cartell_oficina_b=_cartell_oficina_b, calendari=calendari, mapa_costa=mapa_costa, xapa=xapa, galva=galva,
    **{n: (lambda c, q=q: _franja(c, *q)) for n, q in FRANJAS.items()}, **{f'oferta_{i}': (lambda c, i=i: _oferta(c, i)) for i in range(6)})


# ------------------------------------------------------------------------------------------------ montaje
def reduce(a, k=K):
    h, w = a.shape[0] // k, a.shape[1] // k
    return a.reshape(h, k, w, k, *a.shape[2:]).mean((1, 3))


def sangra(c, a, pasos=6):
    """Bajo lo transparente, el color de alrededor: que al reducir no salga un borde oscuro."""
    w = a[..., None].copy()
    q = c * w
    for i in range(pasos):
        s = 2.0 ** i
        f = lambda x: np.stack([difumina(x[..., j], s) for j in range(x.shape[-1])], -1)  # noqa: E731
        qq, ww = f(q), f(w)
        falta = np.clip(1 - w * 4, 0, 1)
        q, w = q + qq * falta, w + ww * falta
    return np.where(a[..., None] > 0.25, c, q / np.maximum(w, 1e-6))


def monta(atlas, dibujos, solo=(), ver=None):
    H, W = atlas.H, atlas.W
    carpeta = os.path.join(SALIDA, 'assets', 'env', 'textures', atlas.material)
    os.makedirs(carpeta, exist_ok=True)
    cruda = os.path.join(os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte/edificio'), atlas.material + '.npz')
    calca, emite = atlas.material == 'mp_calcas', atlas.material == 'mp_rotulos'
    if solo and os.path.exists(cruda):
        with np.load(cruda) as z:
            C, N, O = z['C'], z['N'], z['O']
    else:
        solo = ()
        C = np.zeros((H, W, 4), np.uint8)
        N = np.zeros((H, W, 3), np.uint8)
        N[:] = (128, 128, 255)
        O = np.zeros((H, W, 3), np.uint8)
        O[:] = (255, 200, 0)
    faltan = set(atlas.celdas) ^ set(dibujos)
    if faltan:
        raise SystemExit(f'{atlas.material}: sin dibujo o sin celda: {sorted(faltan)}')
    for n in solo or atlas.celdas:
        x, y, w, h = atlas.rect[n]
        c = Pieza(atlas, n, a=0.0 if calca else 1.0)
        dibujos[n](c)
        nor, ao = c.relieve()
        a = reduce(np.clip(c.e if emite else c.a, 0, 1))
        col = reduce(np.clip(c.c, 0.0025, 0.92))
        if calca:
            col = sangra(reduce(np.clip(c.c, 0.0025, 0.92) * c.a[..., None]) / np.maximum(a, 1e-4)[..., None], a)
        nor = reduce(nor)
        orm = np.stack([reduce(ao), np.clip(reduce(c.r), 0.06, 1), np.clip(reduce(c.t), 0, 1)], -1)
        P = [np.concatenate([srgb8(col), (a * 255 + 0.5).astype(np.uint8)[..., None]], -1), (np.clip(nor, 0, 1) * 255 + 0.5).astype(np.uint8), (np.clip(orm, 0, 1) * 255 + 0.5).astype(np.uint8)]
        m = atlas.hueco // 2                                  # el borde se repite en el hueco: los mipmaps no cogen al vecino
        for D, p in zip((C, N, O), P):
            D[y - m:y + h + m, x - m:x + w + m] = np.pad(p, [(m, m), (m, m), (0, 0)], mode='edge')
    np.savez(cruda + '.tmp~.npz', C=C, N=N, O=O)
    os.replace(cruda + '.tmp~.npz', cruda)

    def guarda(nombre, A, **k):
        t = os.path.join(carpeta, nombre + '.tmp~')
        Image.fromarray(A).save(t, 'WEBP', method=6, **k)
        os.replace(t, os.path.join(carpeta, nombre))
        return os.path.getsize(os.path.join(carpeta, nombre))
    color = C if (calca or emite) else C[..., :3]
    B = [guarda('albedo.webp', color, quality=91, alpha_quality=95, exact=True), guarda('normal.webp', N, quality=88), guarda('orm.webp', O, quality=84)]
    ficha = dict(S.MATERIALS[atlas.material])
    L = lin(C[..., :3].reshape(-1, 3)[::7].astype(F))
    p = C[..., 3].reshape(-1)[::7].astype(F) / 255 if calca else np.ones(len(L), F)
    ficha.update(avg=[round(float(v), 4) for v in (L * p[:, None]).sum(0) / p.sum()], avgRough=round(float(O[..., 1].mean() / 255), 3), maps=['albedo', 'normal', 'orm'],
                 files=dict(albedo='albedo.webp', normal='normal.webp', orm='orm.webp'), ormB='metal', bytes=sum(B))
    ficha.pop('emite', None)
    if emite:
        ficha['alfa'] = 'emision'
    if calca:
        ficha['alpha'] = True
    ruta = os.path.join(SALIDA, 'assets', 'env', 'textures', 'materials.mas.edificio.json')
    M = json.load(open(ruta)) if os.path.exists(ruta) else {}
    M[atlas.material] = ficha
    with open(ruta + '.tmp~', 'w') as f:
        json.dump(M, f, ensure_ascii=False, indent=1)
    os.replace(ruta + '.tmp~', ruta)
    print(atlas.material, W, '×', H, 'KB:', [b // 1024 for b in B], 'media', ficha['avg'])
    if ver:
        im = Image.fromarray(C[..., :3])
        if calca:
            im = Image.composite(im, Image.new('RGB', im.size, '#b9ae9c'), Image.fromarray(C[..., 3]))
        im.save(os.path.join(ver, atlas.material + '.png'))
        if emite:
            e = (C[..., :3].astype(F) * (C[..., 3:4] / 255.0)).astype(np.uint8)
            Image.fromarray(e).resize((W // 2, H // 2), Image.LANCZOS).save(os.path.join(ver, atlas.material + '_luz.png'))
        Image.fromarray(N).resize((W // 2, H // 2), Image.LANCZOS).save(os.path.join(ver, atlas.material + '_n.png'))


if __name__ == '__main__':
    sys.modules['signs_mp_dibujo'] = sys.modules['__main__']
    A = sys.argv[1:]
    ver = A.pop(A.index('--ver') + 1) if '--ver' in A else None
    A = [a for a in A if a != '--ver']
    todos = dict(mp_rotulos=(S.ROTULOS, lambda: ROTULOS), mp_calcas=(S.CALCAS, lambda: importlib.import_module('signs_mp_calcas').CALCAS), mp_bazar=(S.BAZAR, lambda: importlib.import_module('signs_mp_bazar').BAZAR))
    for m in ([A[0]] if A else todos):
        monta(todos[m][0], todos[m][1](), A[1:], ver)
